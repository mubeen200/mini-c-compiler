"""Local token/AST inspection with graceful source/file diagnostics."""

import argparse
import json
from pathlib import Path
import sys

from mini_c import __version__
from mini_c.ast_nodes import format_tree
from mini_c.compiler_types import CompilerError
from mini_c.lexer import format_token_table, token_rows, tokenize
from mini_c.parser import parse_tokens
from mini_c.pipeline import compile_frontend, compile_optimized, compile_to_tac
from mini_c.semantic import format_symbol_table
from mini_c.tac_format import format_quadruples, format_tac
from mini_c.optimizer import format_optimization, format_optimization_log


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mini-C front end, TAC, and optimization inspection; execution is not yet available."
    )
    parser.add_argument("--version", action="version", version=__version__)
    subparsers = parser.add_subparsers(dest="command")
    for command, description, formats in (
        ("lex", "Inspect a Mini-C source token stream", ("table", "json")),
        ("parse", "Inspect a Mini-C abstract syntax tree", ("tree", "json")),
        ("check", "Validate semantics and inspect annotated AST/symbols", ("table", "json", "tree")),
        ("tac", "Generate typed three-address code", ("text", "json", "quadruples")),
        ("optimize", "Compare original/optimized TAC and rule logs", ("comparison", "json", "text", "quadruples", "log")),
    ):
        command_parser = subparsers.add_parser(command, help=description)
        command_parser.add_argument("source", help="UTF-8 source file, or - to read stdin")
        command_parser.add_argument("--format", choices=formats, default=formats[0])
    arguments = parser.parse_args(argv)
    if arguments.command is None:
        parser.print_help()
        return 0
    try:
        # Disable universal newline translation: scanner positions/spans should
        # refer to the exact input, including the original CRLF spelling.
        if arguments.source == "-":
            source = sys.stdin.read()
        else:
            with Path(arguments.source).open(encoding="utf-8", newline="") as stream:
                source = stream.read()
        if arguments.command == "optimize":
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
