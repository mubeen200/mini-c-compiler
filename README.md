# Mini C Compiler with Complete Compilation Phases

Compiler Construction Lab semester project by Mubeen and Ashar. The goal is a
Mini-C compiler with inspectable lexical, syntax, semantic, TAC, optimization,
and MIPS outputs, plus a TAC interpreter and dashboard.

**Current status:** all six compilation phases and the TAC VM are implemented.
MIPS runs in MARS 4.5 and native SPIM 8.0, with original/optimized output checked against
independent expectations and VM behavior. A Streamlit dashboard now connects
all six phases, live TAC execution, comparisons, and artifact downloads. Twenty-three
actual Streamlit interaction tests pass. The suite contains 557 methods; real
MARS checks require `MARS_JAR` and UI checks require the optional UI extra.
QtSPIM compatibility and manual browser/final acceptance remain pending.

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
of `-2147483648`. Use `check` or `run` for later stages.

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
targets, and return-path errors are deferred to semantic analysis. `parse` does not execute the source. Parser resource guards limit recursive
source constructs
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
errors; the VM checks dynamic bounds, input validity, and local division by zero
when running the program.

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
tests. VM comparison is available with `compare`; the real-MARS corpus also compares both TAC variants.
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

Optimization does not execute the program. Use `compare` to check original/optimized behavior for supplied input, including
output, return values, consumed input, and runtime failures. The VM test corpus
passes this gate; actual the real-MARS corpus also compares both TAC variants. Compile diagnostics still return `1` with stderr only;
file/encoding/usage errors return `2`. `compile_optimized(source)` provides the
structured five-phase result for application integration.

## Execute and compare programs

With the package installed:

```bash
mini-c run examples/runtime_demo.c --input-file examples/runtime_demo.input.txt
mini-c run examples/runtime_demo.c --input-file examples/runtime_demo.input.txt --original
mini-c compare examples/runtime_demo.c --input-file examples/runtime_demo.input.txt
```

Without installation:

```bash
PYTHONPATH=src python3 -m mini_c run examples/runtime_demo.c --input-file examples/runtime_demo.input.txt
PYTHONPATH=src python3 -m mini_c compare examples/runtime_demo.c --input-file examples/runtime_demo.input.txt
PYTHONPATH=src python3 -m unittest tests.unit.test_tac_vm tests.e2e.test_execution tests.integration.test_runner_cli -v
```

The demo prints `120`, `24`, `6`, and `150`, one per line, and returns 150.
`run` uses optimized TAC by default; `--original` skips optimization. Text
output contains program stdout only. `--format json` reports status, typed main
return value, stdout, consumed input lines, step/depth/memory counters, and
diagnostics. Normal completion exits the CLI with 0 even if main returns a
nonzero value; inspect JSON for the program return value.

Runtime input is buffered, one signed decimal integer per line. Use `--input 5`
for one value or `--input-file path` for multiple lines. `--input-file -` reads
runtime data from stdin when source is a file; source `-` reads source from
stdin and requires runtime input through another option. Both cannot use stdin
at once. No interactive prompt is issued. Floats print nine significant digits
with a decimal/exponent marker, booleans print true/false, and every print adds a
newline. Special floats print inf/-inf/nan; character printing preserves ASCII.

On runtime failure, earlier stdout is retained and diagnostics go to stderr.
JSON remains a structured failed execution result and also retains that stdout.
Compile failure produces stderr only and never starts execution. Exit codes:
0 normal completion; 1 compiler/runtime failure; 2 input/usage error; 3 resource
limit or cancellation. Run JSON status distinguishes completed, runtime_error,
resource_limit, and cancelled.

`compare` starts both versions with fresh globals/frames and identical input.
It compares stdout, typed return values, input consumption, and full runtime
diagnostics; execution counters are excluded. Matching runtime failures are
reported as equivalent behavior, not completed programs. A resource-limited run
is inconclusive. Comparison exits 0 for equivalent, 1 for different/compile
failure, 2 for input/usage error, and 3 for inconclusive. Use `--format json` for
both execution records. Independent expected outputs remain part of the tests.

Resource options are `--max-steps` (100000), `--max-call-depth` (256),
`--max-memory-words` (262144), `--max-output-chars` (1000000), and
`--max-input-line-length` (4096). Output limit zero is allowed for silent runs.
VM storage accounting uses four-byte logical slots, including temporaries and
incoming arguments; it is not a Python heap limit. Compilation, validation, and
buffered source/input text are outside those execution budgets. The API also
supports cooperative cancellation and live stdout callbacks for later UI use.

## Repository guide

- `src/mini_c/`: shared foundation, front end, TAC lowering/validation, local optimizer, TAC VM, MIPS backend/runtime, runner APIs, and Streamlit presentation/state modules.
- `tests/unit/`: executable contract/regression tests.
- `tests/integration/`: CLI checks; `tests/fixtures/`: source/expected artifacts.
- `tests/e2e/`: independently expected source execution and optimization-equivalence tests.
- `docs/grammar.md`: explicit syntax and precedence.
- `docs/language_rules.md`: accepted language semantics.
- `docs/architecture.md`: module, storage, and TAC contracts.
- `examples/*_demo.c`: token, parser, semantic, TAC, optimizer, and execution demos; runtime input varies by example.

Use `SPECIFICATIONS.md` for scope, `plan.md` for milestone status, and
`TEST_PLAN.md` for validation gates. Local Codex sessions also use ignored `mubeen.md` for personal context; it is
not required to build or contribute. Generated artifacts belong in ignored `output/`; `.venv/` is ignored.
See [MIPS setup and execution](docs/mips.md) for assembly exports, MARS commands,
and target validation. Tests without `MARS_JAR` skip the 19 simulator methods;
they do not prove target acceptance. Streamlit setup is documented below.

## MIPS example

```bash
export MARS_JAR=/absolute/path/to/Mars4_5.jar
PYTHONPATH=src python3 -m mini_c mars examples/runtime_demo.c --input 5
mkdir -p output
PYTHONPATH=src python3 -m mini_c mips examples/runtime_demo.c --output output/runtime_demo.asm
MARS_JAR="$MARS_JAR" PYTHONPATH=src python3 -m unittest discover -s tests -q
```

Expected stdout is `120`, `24`, `6`, and `150`, each on its own line. Use
`--format json` with `mars` to inspect return value `150` and one consumed input
line. The JAR belongs outside version control.

## Streamlit dashboard

```bash
source .venv/bin/activate
python -m pip install -e '.[ui,dev]'
python -m mini_c dashboard
```

Open **http://127.0.0.1:8501**. Load an example or UTF-8 source file, select
**Compile**, inspect the six phase tabs, then **Run** or **Compare**. Supply
runtime integers in the input box; **Stop** cancels active execution. Downloads
include individual artifacts, an all-artifact ZIP, stdout, and execution JSON.
Source/input/settings changes invalidate outdated results.

The UI extra pins Streamlit 1.51.0; compiler commands still work without it.
Use `PYTHONPATH=src .venv/bin/python -m mini_c dashboard` to run directly from
source after installing the UI dependency. See [dashboard usage and limits](docs/dashboard.md).

## Editing mistakes and diagnostics

Compiler diagnostics include the phase and one-based line/column. Common editing
mistakes now receive contextual messages: `print 1);` requests `(` after `print`,
`retrun 0;` suggests `return` at the misspelled word, and unmatched `)`/`]`
messages ask you to check missing/extra delimiters. Misspelled built-ins and
boolean literals may receive semantic suggestions.

Suggestions are conservative and never alter source or reserve new identifiers.
The parser reports the first detected error; correct it and compile again. Genuine
missing semicolons keep their usual diagnostics. Restart a running dashboard
after updating the installed compiler so imported modules use the new version.

## Acceptance and viva handover

- [Viva guide](docs/viva_guide.md): a six-phase walkthrough, exact expected
  outputs, stack-frame explanation, failure demonstrations, and practice questions.
- [Acceptance checklist](docs/acceptance_checklist.md): automated evidence and
  outstanding manual browser/team checks.
- [QtSPIM validation](docs/qtspim_validation.md): settings, generated files, and
  a run matrix; actual QtSPIM behavior remains unverified.

```bash
python -m pip install -e '.[ui,dev]' -c requirements-tested.txt
python -m pip check
python scripts/export_viva.py
python -m mini_c compare examples/viva_demo.c --input-file examples/viva_demo.input.txt
```

The exporter verifies both VM programs against a committed expected fixture
before writing `output/viva/viva_bundle.zip`. Input `4` prints `10`, `21`, `51`,
`17.0`, `true`, and `A`; Mini-C main returns `51`. The bundle includes source,
input, expected results, all phase artifacts, assembly, and verification hashes.
Generated output stays ignored. Actual target execution is verified separately.

A fresh isolated environment with the tested dependencies passes the full
automated suite. `requirements-tested.txt` records the observed Linux/WSL Python
dependency versions; it is a reproducibility aid, not a claim of cross-platform
validation. Final sign-off still requires the open manual and QtSPIM checks.

## Native SPIM execution

With command-line SPIM installed in WSL/Linux:

```bash
.venv/bin/python -m mini_c spim examples/viva_demo.c --input 4 --format json
```

This command runs the actual simulator without a Windows GUI or WSL Windows
interoperability. Input `4` produces the expected viva values and main return
`51`; SPIM may render the float as `17` rather than `17.0`. A portability fix
uses exact widening only for output so small floats are not rounded to zero
by SPIM's fixed-decimal printer. Arithmetic/storage remain binary32.

See [native SPIM setup, limits, and evidence](docs/spim.md). Actual QtSPIM GUI
compatibility remains unverified; native SPIM results are not relabeled as QtSPIM.
