"""Local compiler artifacts and bounded TAC execution."""

import argparse
import importlib.util
import json
import math
import subprocess
from pathlib import Path
import sys

from mini_c import __version__
from mini_c.ast_nodes import format_tree
from mini_c.compiler_types import CompilerError
from mini_c.lexer import format_token_table, token_rows, tokenize
from mini_c.parser import parse_tokens
from mini_c.pipeline import compile_frontend, compile_mips, compile_optimized, compile_to_tac
from mini_c.codegen_mips import generate_mips
from mini_c.mips_simulator import run_mars, run_spim
from mini_c.semantic import format_symbol_table
from mini_c.tac_format import format_quadruples, format_tac
from mini_c.optimizer import format_optimization, format_optimization_log
from mini_c.runner import ComparisonOutcome, compare_runs, format_comparison, run_source
from mini_c.tac_vm import ExecutionLimits, ExecutionStatus


def _read_text(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    # Retain physical source newlines for scanner spans; runtime input is
    # normalized separately by the VM's line reader.
    with Path(path).open(encoding="utf-8", newline="") as stream:
        return stream.read()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mini-C compilation, bounded TAC execution, and optional MARS/SPIM execution."
    )
    parser.add_argument("--version", action="version", version=__version__)
    subparsers = parser.add_subparsers(dest="command")
    dashboard_parser = subparsers.add_parser("dashboard", help="Launch the Streamlit dashboard")
    dashboard_parser.add_argument("--host", default="127.0.0.1")
    dashboard_parser.add_argument("--port", type=int, default=8501)
    for command, description, formats in (
        ("lex", "Inspect a Mini-C source token stream", ("table", "json")),
        ("parse", "Inspect a Mini-C abstract syntax tree", ("tree", "json")),
        ("check", "Validate semantics and inspect annotated AST/symbols", ("table", "json", "tree")),
        ("tac", "Generate typed three-address code", ("text", "json", "quadruples")),
        ("optimize", "Compare original/optimized TAC and rule logs", ("comparison", "json", "text", "quadruples", "log")),
        ("run", "Execute original or optimized TAC", ("text", "json")),
        ("compare", "Compare original/optimized execution on identical input", ("text", "json")),
        ("mips", "Export MIPS assembly or target metadata", ("asm", "json")),
        ("mars", "Execute generated MIPS in an external MARS JAR", ("text", "json")),
        ("spim", "Execute generated MIPS in native command-line SPIM", ("text", "json")),
    ):
        command_parser = subparsers.add_parser(command, help=description)
        command_parser.add_argument("source", help="UTF-8 source file, or - to read stdin")
        command_parser.add_argument("--format", choices=formats, default=formats[0])
        if command in {"mips", "mars", "spim"}:
            command_parser.add_argument("--original", action="store_true", help="Generate from original TAC")
        if command == "mips":
            command_parser.add_argument("--output", help="Write artifact to this file instead of stdout")
        if command in {"mars", "spim"}:
            inputs = command_parser.add_mutually_exclusive_group()
            inputs.add_argument("--input", help="Buffered integer input text")
            inputs.add_argument("--input-file", help="Runtime input file, or - for stdin")
            if command == "mars":
                command_parser.add_argument("--mars-jar", help="MARS JAR path (defaults to MARS_JAR)")
                command_parser.add_argument("--max-steps", type=int, default=2_000_000)
            else:
                command_parser.add_argument("--executable", help="SPIM path (defaults to SPIM_EXECUTABLE or spim)")
            command_parser.add_argument("--timeout", type=float, default=15)
            command_parser.add_argument("--no-delayed-branches", action="store_true")
        if command in {"run", "compare"}:
            inputs = command_parser.add_mutually_exclusive_group()
            inputs.add_argument("--input", help="Buffered runtime input text (one integer per line)")
            inputs.add_argument("--input-file", help="UTF-8 runtime input file, or - for stdin")
            defaults = ExecutionLimits()
            for name in ("max_steps", "max_call_depth", "max_memory_words", "max_output_chars", "max_input_line_length"):
                command_parser.add_argument("--" + name.replace("_", "-"), type=int, default=getattr(defaults, name))
            if command == "run":
                command_parser.add_argument("--original", action="store_true", help="Run TAC before optimization")
    arguments = parser.parse_args(argv)
    if arguments.command is None:
        parser.print_help()
        return 0
    if arguments.command == "dashboard":
        if not 1 <= arguments.port <= 65535:
            parser.error("Dashboard port must be between 1 and 65535")
        if importlib.util.find_spec("streamlit") is None:
            print("[Setup Error]: Install the dashboard with: python -m pip install '.[ui]'", file=sys.stderr)
            return 2
        command = [sys.executable, "-m", "streamlit", "run", str(Path(__file__).with_name("ui_dashboard.py")),
                   "--server.address", arguments.host, "--server.port", str(arguments.port),
                   "--server.headless", "true", "--browser.gatherUsageStats", "false"]
        try:
            return subprocess.run(command, check=False).returncode
        except KeyboardInterrupt:
            return 0
    if arguments.command in {"mars", "spim"}:
        if arguments.source == "-" and arguments.input_file == "-":
            parser.error("Source and runtime input cannot both read stdin")
        if not math.isfinite(arguments.timeout) or arguments.timeout <= 0:
            parser.error("Simulator timeout must be positive and finite")
        if arguments.command == "mars" and arguments.max_steps <= 0:
            parser.error("Simulator step limit must be positive")
    if arguments.command in {"run", "compare"}:
        if arguments.source == "-" and arguments.input_file == "-":
            parser.error("Source and runtime input cannot both read stdin")
        try:
            limits = ExecutionLimits(**{name: getattr(arguments, name) for name in (
                "max_steps", "max_call_depth", "max_memory_words", "max_output_chars", "max_input_line_length")})
        except ValueError as error:
            parser.error(str(error))
    try:
        source = _read_text(arguments.source)
        if arguments.command in {"mips", "mars", "spim"}:
            compilation = compile_to_tac(source) if arguments.original else compile_mips(source)
            if not compilation.succeeded:
                raise CompilerError(compilation.diagnostics[0])
            program = compilation.tac_program if arguments.original else compilation.optimized_program
            if arguments.command in {"mars", "spim"}:
                input_text = _read_text(arguments.input_file) if arguments.input_file is not None else (arguments.input or "")
                if arguments.command == "mars":
                    result = run_mars(program, input_text, jar_path=arguments.mars_jar,
                                      max_steps=arguments.max_steps, timeout=arguments.timeout,
                                      delayed_branches=not arguments.no_delayed_branches)
                else:
                    result = run_spim(program, input_text, executable=arguments.executable,
                                      timeout=arguments.timeout,
                                      delayed_branches=not arguments.no_delayed_branches)
                if arguments.format == "json":
                    print(json.dumps(result.to_dict(), indent=2, allow_nan=False))
                else:
                    sys.stdout.write(result.stdout)
                if result.diagnostic:
                    print(result.diagnostic, file=sys.stderr)
                if result.status == "simulator_error":
                    sys.stderr.write(result.simulator_stderr)
                return (0 if result.succeeded else 2 if result.status == "unavailable" else
                        3 if result.status in {"resource_limit", "inconclusive"} else 1)
            artifact = generate_mips(program) if arguments.original else compilation.mips_artifact
            output = artifact.assembly if arguments.format == "asm" else json.dumps(artifact.to_dict(), indent=2)
            if arguments.output:
                Path(arguments.output).write_text(output, encoding="utf-8")
                return 0
        elif arguments.command in {"run", "compare"}:
            input_text = _read_text(arguments.input_file) if arguments.input_file is not None else (arguments.input or "")
            if arguments.command == "compare":
                comparison = compare_runs(source, input_text, limits=limits)
                if not comparison.compilation.succeeded:
                    raise CompilerError(comparison.compilation.diagnostics[0])
                print(json.dumps(comparison.to_dict(), indent=2, allow_nan=False)
                      if arguments.format == "json" else format_comparison(comparison))
                return (0 if comparison.outcome is ComparisonOutcome.EQUIVALENT else
                        3 if comparison.outcome is ComparisonOutcome.INCONCLUSIVE else 1)
            report = run_source(source, input_text, optimized=not arguments.original, limits=limits)
            if not report.compilation.succeeded:
                raise CompilerError(report.compilation.diagnostics[0])
            execution = report.execution
            if arguments.format == "json":
                print(json.dumps(execution.to_dict(), indent=2, allow_nan=False))
            else:
                sys.stdout.write(execution.stdout)
            for diagnostic in execution.diagnostics:
                print(diagnostic, file=sys.stderr)
            return (0 if execution.succeeded else
                    3 if execution.status in {ExecutionStatus.RESOURCE_LIMIT, ExecutionStatus.CANCELLED} else 1)
        elif arguments.command == "optimize":
            compilation = compile_optimized(source)
            if not compilation.succeeded:
                raise CompilerError(compilation.diagnostics[0])
            result = compilation.optimization_result
            if arguments.format == "json":
                output = json.dumps(result.to_dict(), indent=2, allow_nan=False)
            elif arguments.format == "text":
                output = format_tac(result.optimized)
            elif arguments.format == "quadruples":
                output = format_quadruples(result.optimized)
            elif arguments.format == "log":
                output = format_optimization_log(result)
            else:
                output = format_optimization(result)
        elif arguments.command == "tac":
            compilation = compile_to_tac(source)
            if not compilation.succeeded:
                raise CompilerError(compilation.diagnostics[0])
            program = compilation.tac_program
            if arguments.format == "json":
                output = json.dumps({"program": program.to_dict(), "quadruples": program.to_quadruples()},
                                    indent=2, allow_nan=False)
            elif arguments.format == "quadruples":
                output = format_quadruples(program)
            else:
                output = format_tac(program)
        elif arguments.command == "check":
            front = compile_frontend(source)
            if not front.succeeded:
                raise CompilerError(front.diagnostics[0])
            result = front.semantic_result
            if arguments.format == "json":
                output = json.dumps(result.to_dict(), indent=2, allow_nan=False)
            elif arguments.format == "tree":
                output = format_tree(result.program)
            else:
                output = format_symbol_table(result.symbol_table)
        elif arguments.command == "lex":
            tokens = tokenize(source)
            output = (json.dumps(token_rows(tokens), indent=2, allow_nan=False)
                      if arguments.format == "json" else format_token_table(tokens))
        else:
            tokens = tokenize(source)
            program = parse_tokens(tokens)
            output = (json.dumps(program.to_dict(), indent=2, allow_nan=False)
                      if arguments.format == "json" else format_tree(program))
    except CompilerError as error:
        print(error, file=sys.stderr)
        return 1
    except (OSError, UnicodeError) as error:
        print(f"[Input Error]: {error}", file=sys.stderr)
        return 2
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
