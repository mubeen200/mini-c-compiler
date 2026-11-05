# Mini C Compiler with Complete Compilation Phases

Compiler Construction Lab semester project by Mubeen and Ashar. The goal is a
Mini-C compiler with inspectable lexical, syntax, semantic, TAC, optimization,
and MIPS outputs, plus a TAC interpreter and dashboard.

**Current status:** M0 foundation only. Grammar, shared data structures, and
contract tests exist. Lexing, parsing, compilation, execution, and the dashboard
are not implemented yet.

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

If dependencies cannot be downloaded, the foundation works without installing:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m mini_c --help
PYTHONPATH=src python3 -m mini_c --version
```

The fallback runs the same foundation tests with unittest. It does not verify
pytest installation or editable packaging. CLI help/version are the only
implemented commands; source files are not accepted for compilation yet.

## Repository guide

- `src/mini_c/`: shared foundation and reserved phase modules.
- `tests/unit/`: executable contract/regression tests.
- `tests/integration/`, `tests/e2e/`, `tests/fixtures/`: reserved for later phases.
- `docs/grammar.md`: explicit syntax and precedence.
- `docs/language_rules.md`: accepted language semantics.
- `docs/architecture.md`: module, storage, and TAC contracts.
- `examples/`: reserved for runnable Mini-C demonstrations.

Use `SPECIFICATIONS.md` for scope, `plan.md` for milestone status, and
`TEST_PLAN.md` for validation gates. Read `mubeen.md` for continuing-session
context. Generated artifacts belong in ignored `output/`; `.venv/` is ignored.
MIPS simulators and Streamlit setup will be documented when those components
are introduced. No simulator or third-party runtime is needed for foundation tests.
