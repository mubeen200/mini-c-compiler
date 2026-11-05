"""Command entry point; compiling source is introduced with phase integration."""

import argparse

from mini_c import __version__


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Mini-C compiler foundation; compilation is not yet available."
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.parse_args()
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
