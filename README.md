# Mini C Compiler with Complete Compilation Phases

Compiler Construction Lab semester project by Mubeen and Ashar. The goal is a
Mini-C compiler with inspectable lexical, syntax, semantic, TAC, optimization,
and MIPS outputs, plus a TAC interpreter and dashboard.

**Current status:** M0 core foundation and phases M1–M5 are implemented,
including typed TAC generation and deterministic local optimization. The
available suite has 298 passing unittest tests. M4/M5 structural gates pass;
execution and optimization-equivalence gates remain pending until the VM.
MIPS, execution, and the dashboard are not implemented yet.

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

## Generate three-address code

With the package installed:

```bash
mini-c tac examples/tac_demo.c
mini-c tac examples/tac_demo.c --format quadruples
mini-c tac examples/tac_demo.c --format json
```

Without installation:

```bash
PYTHONPATH=src python3 -m mini_c tac examples/tac_demo.c
PYTHONPATH=src python3 -m unittest tests.unit.test_icg_tac tests.integration.test_tac_cli -v
```

`tac` defaults to a numbered text listing. JSON contains a self-contained typed
`program` and a `quadruples` table. Program metadata includes symbols, entry
point, parameters, function locals, global initialization, and source spans.
Quadruple indices match text listing indices; sections identify globals or the
function ID. Use `tac -` for source on stdin, or redirect stdout to save output.
This command generates code only; it does not run input/print instructions.

Variable reads use captured temporaries to preserve evaluation order. Array
locations capture/check indices before evaluating assignment RHS expressions.
Loads/stores also require engine-side bounds checks. Compound assignment loads
the destination after the RHS; prefix/postfix operators yield updated/original
captured values. Calls evaluate all arguments before a contiguous argument
sequence, allowing nested calls and recursion. Widening uses explicit typed
conversion instructions; logical operators use branches for short-circuiting.

The IR validator checks types, labels, calls, frame ownership, reachable return
paths, and definite temporary assignment. These checks do not replace execution
tests. Original/optimized VM runs and MIPS comparison remain M6 acceptance work.
Errors retain the existing exit codes: `1` compiler diagnostic, `2` input/usage
error. Invalid source produces no partial TAC success artifact.

## Compare original and optimized TAC

With the package installed:

```bash
mini-c optimize examples/optimizer_demo.c
mini-c optimize examples/optimizer_demo.c --format json
mini-c optimize examples/optimizer_demo.c --format log
```

Without installation:

```bash
PYTHONPATH=src python3 -m mini_c optimize examples/optimizer_demo.c
PYTHONPATH=src python3 -m unittest tests.unit.test_optimizer tests.integration.test_optimizer_cli -v
```

The default comparison shows before/after TAC side by side, followed by a rule
log. Other formats are `text` (optimized TAC only), `quadruples` (optimized
table), `json`, and `log`. Use `optimize -` for source on stdin. JSON preserves
both `original` and `optimized` programs, before/after quadruples, and typed log
entries. Logs identify the function section, pass, original global TAC index,
source span, and concrete instruction replacement/removal. Optimized instruction
indices are renumbered; log indices always refer to the original listing.

Rules include typed constant folding, basic-block-local propagation, integer
identities/strength reduction, constant branches, unreachable code, and unused
non-trapping temporaries. Calls and memory writes invalidate symbol facts;
labels and control-flow boundaries reset facts. Unknown float identities are
left intact. Calls, I/O, memory operations, bounds checks, and possible division
traps are preserved on reachable paths. No array-content or interprocedural
propagation is attempted. Both input and output IR must pass validation.

Optimization does not execute the program. Original/optimized VM equivalence
remains an M6 gate, including output, return values, input consumption, and
runtime failures. Compile diagnostics still return `1` with stderr only;
file/encoding/usage errors return `2`. `compile_optimized(source)` provides the
structured five-phase result for application integration.

## Repository guide

- `src/mini_c/`: shared foundation, front end, TAC lowering/validation, local optimizer, and reserved execution/UI modules.
- `tests/unit/`: executable contract/regression tests.
- `tests/integration/`: CLI checks; `tests/fixtures/`: source/expected artifacts.
- `tests/e2e/`: reserved for full compilation/execution tests.
- `docs/grammar.md`: explicit syntax and precedence.
- `docs/language_rules.md`: accepted language semantics.
- `docs/architecture.md`: module, storage, and TAC contracts.
- `examples/*_demo.c`: token, parser, semantic, TAC, and optimization demonstrations; not executable yet.

Use `SPECIFICATIONS.md` for scope, `plan.md` for milestone status, and
`TEST_PLAN.md` for validation gates. Local Codex sessions also use ignored `mubeen.md` for personal context; it is
not required to build or contribute. Generated artifacts belong in ignored `output/`; `.venv/` is ignored.
MIPS simulators and Streamlit setup will be documented when those components
are introduced. No simulator or third-party runtime is needed for the current tests.
