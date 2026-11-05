"""Local token inspection with graceful source/file diagnostics."""

import argparse
import json
from pathlib import Path
import sys

from mini_c import __version__
from mini_c.compiler_types import CompilerError
from mini_c.lexer import format_token_table, token_rows, tokenize


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mini-C token inspection; later compilation phases are not yet available."
    )
    parser.add_argument("--version", action="version", version=__version__)
    subparsers = parser.add_subparsers(dest="command")
    lex_parser = subparsers.add_parser("lex", help="Inspect a Mini-C source token stream")
    lex_parser.add_argument("source", help="UTF-8 source file, or - to read stdin")
    lex_parser.add_argument("--format", choices=("table", "json"), default="table")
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
        tokens = tokenize(source)
    except CompilerError as error:
        print(error, file=sys.stderr)
        return 1
    except (OSError, UnicodeError) as error:
        print(f"[Input Error]: {error}", file=sys.stderr)
        return 2
    if arguments.format == "json":
        print(json.dumps(token_rows(tokens), indent=2, allow_nan=False))
    else:
        print(format_token_table(tokens))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
