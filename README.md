# Mini C Compiler with Complete Compilation Phases

Compiler Construction Lab semester project by Mubeen and Ashar. The goal is a
Mini-C compiler with inspectable lexical, syntax, semantic, TAC, optimization,
and MIPS outputs, plus a TAC interpreter and dashboard.

**Current status:** M0 core foundation and M1 lexical analysis are implemented.
The lexer exports token tables/JSON and source-positioned diagnostics. Parsing,
semantic analysis, later compilation phases, execution, and the dashboard are
not implemented yet. The full available suite has 73 passing unittest tests.

## Setup and commands

Use Python 3.12 or newer. From the repository root on Linux/WSL:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest
mini-c --help
mini-c --version
```

On Windows PowerShell, use `py -3.12 -m venv .venv` and
`.venv\Scripts\Activate.ps1`, then run the same pip/test commands.

If dependencies cannot be downloaded, the implemented components work without installing:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m mini_c --help
PYTHONPATH=src python3 -m mini_c --version
```

The fallback runs the same tests with unittest. It does not verify pytest
installation or editable packaging.

## Inspect source tokens

With the package installed:

```bash
mini-c lex examples/lexer_demo.c
mini-c lex examples/lexer_demo.c --format json
```

Without installation, use the source directly:

```bash
PYTHONPATH=src python3 -m mini_c lex examples/lexer_demo.c
PYTHONPATH=src python3 -m mini_c lex examples/lexer_demo.c --format json
PYTHONPATH=src python3 -m unittest tests.unit.test_lexer tests.integration.test_lexer_cli -v
```

Use `lex -` to read stdin. Redirect stdout to a file to save an artifact, for
example `mini-c lex examples/lexer_demo.c --format json > tokens.json`.
The table contains token type, original lexeme, decoded literal value, line,
and column, followed by EOF. JSON uses the same values and positions. Char
literal values are ASCII codes; float values are rounded to binary32.

Exit codes: `0` success, `1` lexical diagnostic, `2` file/encoding/usage error.
Errors go to stderr; failed scanning emits no partial success table or JSON.
A token stream does not establish syntactic or semantic validity. In particular,
integer magnitude 2147483648 is temporarily accepted for later semantic handling
of `-2147483648`. No source execution command is available yet.

## Repository guide

- `src/mini_c/`: shared foundation, lexer, and reserved later-phase modules.
- `tests/unit/`: executable contract/regression tests.
- `tests/integration/`: CLI checks; `tests/fixtures/`: source/expected artifacts.
- `tests/e2e/`: reserved for full compilation/execution tests.
- `docs/grammar.md`: explicit syntax and precedence.
- `docs/language_rules.md`: accepted language semantics.
- `docs/architecture.md`: module, storage, and TAC contracts.
- `examples/lexer_demo.c`: source sample for token inspection; not executable yet.

Use `SPECIFICATIONS.md` for scope, `plan.md` for milestone status, and
`TEST_PLAN.md` for validation gates. Read `mubeen.md` for continuing-session
context. Generated artifacts belong in ignored `output/`; `.venv/` is ignored.
MIPS simulators and Streamlit setup will be documented when those components
are introduced. No simulator or third-party runtime is needed for the current tests.
