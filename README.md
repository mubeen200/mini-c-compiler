# Mini C Compiler with Complete Compilation Phases

Compiler Construction Lab semester project by Mubeen and Ashar. The goal is a
Mini-C compiler with inspectable lexical, syntax, semantic, TAC, optimization,
and MIPS outputs, plus a TAC interpreter and dashboard.

**Current status:** M0 core foundation and the complete front end (M1 lexer,
M2 parser, M3 semantic analyzer) are implemented. The CLI exports token tables,
AST JSON/trees, annotated ASTs, and scoped symbol tables with source-positioned
diagnostics. TAC generation, optimization, MIPS, execution, and the dashboard
remain pending. The available suite has 192 passing unittest tests.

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

## Inspect an abstract syntax tree

With the package installed:

```bash
mini-c parse examples/parser_demo.c
mini-c parse examples/parser_demo.c --format json
```

Without installation:

```bash
PYTHONPATH=src python3 -m mini_c parse examples/parser_demo.c
PYTHONPATH=src python3 -m mini_c parse examples/parser_demo.c --format json
PYTHONPATH=src python3 -m unittest tests.unit.test_parser tests.integration.test_parser_cli -v
```

`parse` defaults to an indented tree; use `--format tree` explicitly if desired.
Use `parse -` to read stdin, and redirect stdout to save either AST format.
Both formats preserve node structure; JSON includes source spans and empty
semantic annotations. The tree distinguishes prefix/postfix increment and
shows declaration types, array sizes, and function return types.

Syntax/lexical failures return `1` with a diagnostic on stderr and no partial
AST output. File/encoding/usage failures return `2`. Parsing validates grammar
only: undeclared identifiers, wrong types, missing `main`, invalid assignment
targets, and return-path errors are deferred to semantic analysis. No program
execution is available. Parser resource guards limit recursive source constructs
to 40 and AST depth to 128, reporting a syntax diagnostic on excessive input.

## Validate semantics and inspect symbols

With the package installed:

```bash
mini-c check examples/semantic_demo.c
mini-c check examples/semantic_demo.c --format json
mini-c check examples/semantic_demo.c --format tree
```

Without installation:

```bash
PYTHONPATH=src python3 -m mini_c check examples/semantic_demo.c
PYTHONPATH=src python3 -m unittest tests.unit.test_semantic tests.integration.test_frontend -v
```

`check` defaults to a symbol table. JSON includes the annotated `ast`, `symbols`,
typed scalar `global_values`, and `builtins` metadata. Tree output displays type,
symbol-ID, and scope annotations. Semantic offsets are logical storage slots;
they are not final MIPS stack addresses. Arrays are tracked by their declared
size and will be zero-filled by the later execution engines.

The command checks scopes, redeclarations, types, modifiable destinations,
array sizes/constant indices, calls, argument/return conversions, conservative
return coverage, and `int main()`. Global initializers must use only literals
and operators. Computed global constants use int32/binary32 semantics; non-finite
computed floats are represented by JSON tags rather than invalid JSON numbers.

Use `check -` for stdin. Exit `1` indicates a lexical, syntax, or semantic error;
exit `2` indicates a file/encoding/usage error. Errors produce no partial success
output. `compile_frontend(source)` in `mini_c.pipeline` instead returns structured
phase results, retaining successful upstream artifacts and stopping on failure.
A successful check does not execute the source or prove it free of runtime
errors; dynamic bounds, input validity, and local division-by-zero checks belong
to later execution phases.

## Repository guide

- `src/mini_c/`: shared foundation, implemented front end, and reserved back-end modules.
- `tests/unit/`: executable contract/regression tests.
- `tests/integration/`: CLI checks; `tests/fixtures/`: source/expected artifacts.
- `tests/e2e/`: reserved for full compilation/execution tests.
- `docs/grammar.md`: explicit syntax and precedence.
- `docs/language_rules.md`: accepted language semantics.
- `docs/architecture.md`: module, storage, and TAC contracts.
- `examples/lexer_demo.c`, `examples/parser_demo.c`, `examples/semantic_demo.c`: front-end demonstrations; not executable yet.

Use `SPECIFICATIONS.md` for scope, `plan.md` for milestone status, and
`TEST_PLAN.md` for validation gates. Local Codex sessions also use ignored `mubeen.md` for personal context; it is
not required to build or contribute. Generated artifacts belong in ignored `output/`; `.venv/` is ignored.
MIPS simulators and Streamlit setup will be documented when those components
are introduced. No simulator or third-party runtime is needed for the current tests.
