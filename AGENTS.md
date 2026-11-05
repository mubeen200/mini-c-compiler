# Repository Guidelines

## Project Structure & Module Organization

This workspace is currently a starting point for a mini C compiler: no source code, tests, build configuration, or assets are present. Use the following layout as a convention when adding the implementation:

- `src/`: compiler implementation, separated by compilation stage where useful.
- `include/`: shared headers if the implementation uses C or C++.
- `tests/`: input programs, expected outputs, and regression tests.
- `docs/`: supported language features and architecture notes.

Keep generated binaries and intermediate compiler output out of source directories and version control. Do not use the environment-managed `.agents/`, `.codex/`, or `.aws/` directories for project code.

## Build, Test, and Development Commands

No build, run, or test commands are configured yet. When introducing a build system, document its prerequisites and exact commands in `README.md`. Prefer a single documented entry point for each operation. If adopting Make, consider `make` for building, `make test` for tests, and `make clean` for generated artifacts; these commands are proposed conventions, not currently available targets.

## Coding Style & Naming Conventions

Follow the conventions established by the implementation language and nearby code. Until a formatter is configured, use four spaces for indentation, avoid tabs except where required by Makefiles, and keep naming consistent within each module. Prefer descriptive names such as `parse_expression` over abbreviations. Document token formats, syntax-tree structures, and interfaces between compilation stages. No formatter or linter is currently configured.

## Testing Guidelines

No testing framework or coverage threshold exists yet. Add regression cases with each supported language feature and bug fix. Use descriptive names such as `invalid_assignment` and `operator_precedence`. Include valid programs and invalid inputs, checking diagnostics and exit status as well as generated output. Document how to run the suite when it is introduced.

## Commit & Pull Request Guidelines

Git history is unavailable in this workspace, so no existing commit convention can be confirmed. Use short, imperative subjects such as `Add lexer tests for integer literals`. Keep changes focused. Pull requests should explain the change, reference relevant issues, and list validation performed or explain why validation could not run. Describe any changes to accepted syntax or compiler diagnostics.
