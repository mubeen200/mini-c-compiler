# Mini C Compiler Test Plan

## Purpose and completion policy

Verify each compilation phase, its exported artifacts, and complete program behavior against `SPECIFICATIONS.md` and the approved language rules from M0 in `plan.md`. Language contract revision 1 is accepted under Mubeen's delegation and incorporated into specification section 6. The current suite contains 556 tests: the 524-test acceptance checkpoint plus 32 native SPIM unit/CLI/target methods. M4/M5 VM and MARS corpus gates pass; QtSPIM compatibility, manual browser/final acceptance, and coverage measurements remain pending; Streamlit 1.51.0 and pytest 8.3.5 are installed. See `tests/README.md` for the feature-to-suite map.

Selected runner: `pytest` (not available locally yet). Current tests use `unittest.TestCase` and also run without third-party packages via `PYTHONPATH=src python3 -m unittest discover -s tests -v`. Organize tests under `tests/unit/`, `tests/integration/`, and `tests/e2e/`, with input fixtures under `tests/fixtures/valid/` and `tests/fixtures/invalid/`. Use descriptive names such as `test_post_increment_preserves_old_value` and `invalid_assignment_target.c`. Keep expected stdout, diagnostics, input, and relevant artifacts beside fixtures or in explicit test data.

The README documents actual setup and fallback commands. Commands requiring pytest installation include `python -m pytest`, `python -m pytest tests/unit`, and `python -m pytest tests/e2e`. Mark simulator-dependent tests separately and document their prerequisites; a skipped simulator run is an outstanding gate, not a pass.

Every phase needs positive, negative, boundary, and integration cases. There is no mandated percentage coverage target. Require every supported feature and diagnostic rule to map to tests; use branch coverage to identify missed paths once tooling exists. Every bug fix must include a regression test. Run affected tests during development and the full available suite at milestone integration and final acceptance.

## Foundation and contract tests — M0

- Validate token values and source locations, AST node construction, nested scopes, stable symbol identities, and diagnostic formatting.
- Check JSON serialization, required table columns, deterministic ordering, and separation between source names and generated temporaries/labels.
- Test the chosen numeric model, conversions, and shared TAC operand/instruction schema.
- Build a feature-to-test matrix from the approved grammar and language decisions. Mark ambiguous cases blocked until their expected behavior is decided.

**Gate:** documented setup works from a clean environment; contracts and test discovery pass.

## Phase 1: lexical analysis — M1

- Cover every keyword, punctuation symbol, literal category, and supported operator; exercise adjacent operators and longest matches such as `i+++j`, `a+=1`, and `x<=y&&y!=0`.
- Check identifiers containing underscores/digits, keyword prefixes, empty input, EOF, tabs, blank lines, LF/CRLF, and exact token positions.
- Verify single/multiline comments, comments between tokens, and ignored directive lines preserve locations. Comment markers inside permitted literals must remain literal content.
- Reject `@`, `$`, `123abc`, `12.34.56`, unterminated comments/literals, and invalid escapes according to approved rules.
- Assert token table fields: type, lexeme, literal value, line, column; validate `[Lexical Error at Line X, Col Y]` and a useful message.

**Gate:** complete token fixtures match and invalid input yields diagnostics without raw tracebacks.

## Phase 2: syntax analysis — M2

- Test each grammar production: scalar/array declarations, functions/parameters, blocks, calls, returns, `if`/`else if`/`else`, `while`, and `for` including declaration-based initialization.
- Assert AST shape for `a + b * c`, parentheses, nested unary expressions, prefix/postfix binding, right-associative `a = b = c`, and compound assignment chains.
- Verify nearest-`if` attachment of `else`, nested loops, indexing, and calls inside expressions.
- Reject missing delimiters/semicolons/operands, unmatched braces, and malformed function declarations; cover EOF in each major construct.
- Test excluded constructs such as pointers, multidimensional arrays, `switch`, `break`, ternary, and bitwise operators. Assert the designated rejection phase; ignored directives are the specified exception.
- Compare AST JSON and visual-tree output for structural consistency. Assert exact expected/found syntax error format and position.

**Gate:** grammar productions and precedence rules have tests; unsupported syntax cannot silently become valid programs.

## Phase 3: semantic analysis — M3

- Test globals, parameters, local variables, nested scopes, valid shadowing, and scope exit. Reject same-scope duplicates and undeclared names.
- Cover each type/operator combination, conversion rule, condition rule, and invalid use of `void`. Check integer-only operations such as remainder under approved rules.
- Accept assignment/increment to modifiable variables and indexed elements; reject `5++`, assignment to computed expressions, and invalid compound assignment targets.
- Test array size/index rules, function argument counts/types, recursion, visibility of later functions, invalid returns, and entry-point requirements.
- Check symbol table name, type, category, scope level, offset/size, and declaration line; verify consistent identifiers in annotated AST references.
- Check that semantic failure prevents TAC generation and produces source-positioned diagnostics.

**Gate:** positive programs annotate correctly; every semantic rule has rejection cases and the complete front-end pipeline passes.

## Phase 4: TAC generation — M4, execution completed in M6

- Inspect quadruples for unique temporary identities, definite assignment on every reachable path, resolvable labels, typed operands, argument order, calls, returns, arrays, and nested control flow. Logical merge temporaries may have multiple branch-local definitions; this TAC is not SSA.
- Verify `i = 3; x = i++;` ends with `x == 3`, `i == 4`; `i = 3; x = ++i;` ends with both equal to `4`. Add decrement equivalents and use inside larger expressions.
- Test compound assignments on scalars and indexed elements. For `a[i++] += f()`, assert approved evaluation order and that the index and function execute only once.
- Test logical operators with side effects and division-by-zero RHS expressions to verify approved short-circuit behavior.
- Compare TAC text and quadruples for the same operations; check deterministic temporary/label numbering and source mapping.

**Gate:** structural tests pass in M4; M6 additionally confirms execution results against independent expected values. Snapshots alone do not prove correct lowering.

## Phase 5: optimizer — M5, equivalence completed in M6

- Exercise each required rule with a case where it applies and a case where it must not apply. Verify optimization logs reference the actual transformation.
- Test propagation after reassignment, across branch joins, around loops, across calls that modify globals, and after array writes.
- Ensure unused call results do not remove calls, input consumption, printing, increments, or other observable effects.
- Preserve potentially trapping operations such as division by zero. Check float-specific restrictions, rounding, signed zero, and non-finite values if admitted by the numeric model; do not assume every integer identity is valid for floats.
- Verify unreachable-code removal preserves reachable labels and return behavior. Check dead temporary elimination against liveness across control flow.
- Run original and optimized TAC on identical input through the VM; compare output, return value, input consumption, and runtime failures. Use bounded, seeded generated programs in addition to hand-authored examples.

**Gate:** structural/log tests pass in M5; equivalence tests pass in M6. Shared VM execution does not replace independently calculated expected outputs.

## Phase 6: VM and MIPS — M6

- Execute arithmetic and comparison tests for each type, mixed conversions, negative integer division/remainder, float output, and numeric boundaries under approved rules.
- Test globals, local arrays, nested calls, multiple parameters, recursion (factorial and recursive local-state cases), and return values of every permitted type.
- Stress register pressure beyond ten live integer temporaries, nested calls with live values, frame restoration, and array storage/alignment. Inspect floating-point instructions and conversions where applicable.
- Test `print`/`input` for supported types, multiple inputs, malformed input, EOF, and deterministic output formatting.
- Test VM runtime diagnostics and limits with division by zero, invalid memory/index operations under approved rules, infinite loops, and excessive recursion. Ensure failures are controlled and do not freeze the application.
- Assemble and execute generated `.asm` in the chosen MARS/QtSPIM setup. Compare VM and simulator output/return behavior for portable test cases, using stated float tolerances and removing only documented simulator banners.
- Distinguish VM-only safety limits from target runtime guarantees; require target checks only where the language contract promises them.

**Gate:** expected outputs, original/optimized VM equivalence, and actual simulator runs pass. Assembly text inspection alone is insufficient.

## Dashboard and complete pipeline — M7–M8

- Compile representative programs and verify all six phase views plus every specified export.
- Run fixtures covering arrays with loops, recursive functions, typed I/O, nested conditionals, compound assignments, and pre/post operators.
- Inject lexical, syntax, semantic, and runtime errors; verify understandable messages, retained successful upstream artifacts, and absence of misleading downstream output.
- Edit source after success, compile after failure, and compile multiple programs in one session; check stale results and symbol/temporary state do not leak.
- Exercise runtime input, empty source, repeated runs, execution cancellation/limits, and UI responsiveness. Automate pipeline tests and document any manual UI checks.
- Follow the README setup and demo instructions in a clean environment; record dependency and simulator versions.

**Gate:** all required functionality has evidence, failures display gracefully, and the owner/Ashar can reproduce the demonstration.

## Evidence and regression record

For each completed milestone, record date, implementation revision (or file snapshot if Git is unavailable), command, environment, counts of passed/failed/skipped tests, and outstanding limitations in the work log. Preserve minimal failing fixtures for regressions. Do not check a milestone complete while a required test is skipped or an unresolved failure remains.

| Suite | Status | Evidence |
| --- | --- | --- |
| Foundation | 29 passed via unittest | 2026-11-06; Python 3.12.3; source and installed-wheel runs; 0 failed/skipped |
| pytest runner | Passed | pytest 8.3.5; full 556/556 run in the isolated acceptance environment, 0 failures/skips; evidence below |
| M1 lexer and CLI | 44 passed via unittest | 2026-11-06; 34 lexer unit + 10 process-level CLI tests; no failures/skips |
| M2 parser and CLI | 52 passed via unittest | 2026-11-06; 39 parser unit + 13 CLI tests; no failures/skips |
| M3 semantics/front end | 67 passed via unittest | 2026-11-06; 49 semantic unit + 18 integration tests; no failures/skips |
| M4 TAC generation | Structural and VM corpus gates passed | Original TAC matches independent program outcomes/order/error cases |
| M5 local optimization | Structural and VM corpus gates passed | Original/optimized results match independent expectations and runtime diagnostics |
| M6 VM checkpoint | 94 new tests passed | 31 unit + 40 end-to-end + 23 integration; complete current suite 392/392 |
| M6 MIPS/MARS | Passed | 48 added methods: 20 unit + 10 CLI + 18 actual simulator methods |
| M7 dashboard | Automated gate passed | 27 state/worker + four launcher + twenty actual Streamlit AppTest methods |
| QtSPIM; manual browser; acceptance | Pending | Actual simulator compatibility, HTTP/browser smoke, and owner walkthrough remain open |

## Revision 1 contract regression checklist

Implement these expectations in the corresponding phases. Front-end, VM, and MARS execution checks exist for these rules; QtSPIM validation remains pending:

- Widening succeeds; narrowing and boolean/numeric assignment fail. Int/float increment succeeds; char/bool increment fails.
- Check int32 wrapping, `INT_MIN / -1`, signed remainder, binary32 rounding, signed zero, infinity/NaN behavior, and zero-division diagnostics.
- Check left-to-right captured values, short-circuit effects, and `i = 1; i += i++;` ending at `3` under the RHS-before-load rule.
- Check zero initialization on repeated block entry, scalar parameters, forward/mutual recursion, main fallthrough, and conservative return checks.
- Reject array parameters/initializers, comma declarations, strings, oversized arrays/local storage, and invalid constant indices. Check dynamic bounds in both engines.
- Check line-based signed-int input, whitespace, integer limits, fractional/malformed/overlong input and EOF. Compare boolean/character output exactly and floats numerically across simulators.
- Check directive lines preserve positions without macro expansion or conditional preprocessing.

### M1 validation record — 2026-11-06

Environment: Python 3.12.3; current uncommitted lexer/CLI snapshot.
`PYTHONPATH=src python3 -m unittest discover -s tests -v` passed all 73 tests,
with 0 failed and 0 skipped. The 44 new tests exercise source tokenization and
CLI stdout/stderr/exit status, including saved expectations independent of the
scanner. Seeded stress loops are subcases, not additional reported test counts.
No pytest or simulator result is implied. M1's required lexical scenarios and
artifact checks pass through the dependency-free runner.

The M1 wheel built successfully using the no-download build command in
`plan.md` (wheel directory `/tmp/mini-c-m1-wheels`). Reinstalled it into `.venv`
with `--no-index --no-deps --force-reinstall`; the installed `mini-c lex`
matched the saved valid JSON fixture and invalid diagnostic fixture, including
exit codes and empty stdout on error. An installed-package lexer import also
passed. `git diff --check` passed. Package version remains 0.1.0 during development.

### M2 validation record — 2026-11-06

Snapshot: uncommitted M2 parser, AST rendering, CLI, and fixture files.
Python 3.12.3. `PYTHONPATH=src python3 -m unittest discover -s tests -q`:
125 passed, 0 failed, 0 skipped. The 52 new tests cover the approved grammar,
explicit precedence/associativity, source spans, semantic deferral, unsupported
syntax, independent AST/tree/error artifacts, CLI exits, lexical-error phase
preservation, and resource-limit diagnostics. The 300 seeded malformed token
sequences and optional-clause combinations are subcases, not extra test counts.
Pytest and simulator checks remain unavailable/unperformed and are not counted.

Packaging also passed: built the M2 wheel without downloads using system
setuptools and reinstalled it into `.venv` with `--no-index --no-deps
--force-reinstall`. `.venv/bin/python -m unittest discover -s tests -q` passed
125/125; unit tests imported the installed package while integration subprocesses
explicitly exercised the source tree. Separately, the installed `mini-c parse`
matched the hand-authored JSON/tree fixtures and exact syntax diagnostic/exit
status. Confirmed imports came from `.venv`. `git diff --check` passed.

### M3 validation record — 2026-11-06

Snapshot: uncommitted M3 analyzer, constant evaluator, pipeline, annotated
rendering, CLI, examples, and independent fixtures. Python 3.12.3.
`PYTHONPATH=src python3 -m unittest discover -s tests -q`: 192 passed,
0 failed, 0 skipped. The 67 new tests include complete scalar conversion and
binary-operator matrices (subcases, not extra test counts), lexical/syntax error
preservation, semantic rejection/annotation cases, stable IDs, all demo programs,
source-positioned errors, saved symbol-table expectations, global constants,
strict JSON for float special values, and independent repeated compilations.
Failures retain only successful upstream artifacts; semantic failures expose no
back-end handoff. Runtime safety and actual program output are not validated by
these front-end tests. Pytest and simulators remain unverified.

The M3 wheel built without downloads using system setuptools and was reinstalled
into `.venv` (`--no-index --no-deps --force-reinstall`).
`.venv/bin/python -m unittest discover -s tests -q`: 192 passed, 0 failed/skipped;
unit tests imported the installed package and CLI integration subprocesses
explicitly used the source tree. Separate installed `mini-c check` smoke tests
passed table/tree/JSON exports, saved symbol/global-value expectations, and the
exact semantic diagnostic/exit status. Confirmed installed module imports and
`git diff --check` passed. No pytest or simulator result is claimed.

### M4 validation record — 2026-11-06

Snapshot: uncommitted M4 lowering, TAC schema/validation/export, pipeline/CLI,
examples, and fixtures. Python 3.12.3. Full unittest run: 248 passed,
0 failed/skipped. New phase tests: 44 unit/validator + 12 integration = 56.
Saved TAC text and typed quadruple expectations were authored independently.
Tests check captured values and exact dependency order, generated CFG structure,
types/conversions, frame/argument metadata, side-effect/trap preservation, source
spans, and malformed-IR rejection, without implementing a test-only executor.
All 192 earlier tests remain passing.

Execution obligations remain open: actual pre/post/compound results, runtime
bounds/arithmetic errors, loops/calls/recursion, and original/optimized VM
comparison must pass M6. No M4 runtime gate, pytest result, or simulator success
is claimed. Optimizer tests must account for branch-defined merge temporaries.

The updated M4 wheel built without downloads and was reinstalled into `.venv`
with `--no-index --no-deps --force-reinstall`. The full unittest suite passed
again: 248 tests, 0 failures/skips (unit imports from installed package; CLI
integration subprocesses explicitly use source). Separate installed `mini-c tac`
checks passed text, JSON, and quadruple-table output, independent saved
artifacts, semantic-error propagation, and exit status. Confirmed installed
module imports. `git diff --check` passed; execution/pytest/simulator gates
remain unclaimed.

### M5 validation record — 2026-11-06

Snapshot: uncommitted optimizer, five-stage orchestration, CLI/export changes,
fixtures, and examples. Python 3.12.3. Full source unittest run: 298 passed,
0 failed/skipped. New optimizer tests: 37 unit + 13 integration = 50.
Each implemented rule has a firing case; refusal tests cover potential runtime
traps, I/O/calls, global mutation, loop/join boundaries, mutable merge temps,
array effects, and unknown float identities. Seeded subcases include 80
mathematically checked integer constant folds and 35 structurally validated
bounded programs. These are not interpreter runs or full equivalence evidence.

Independent optimized text/quadruple fixtures, concrete/provenance-rich logs,
all export formats, preserved original metadata/TAC, repeated-run determinism,
and failure propagation pass. M6 must still compare original/optimized behavior
on identical inputs and independently expected results, including runtime errors
and input consumption. No pytest, simulator, or runtime-equivalence success is
claimed by this record.

The M5 wheel built without downloads under `/tmp/mini-c-m5-wheels` and was
reinstalled into `.venv` with `--no-index --no-deps --force-reinstall`.
`.venv/bin/python -m unittest discover -s tests -q` passed all 298 tests again,
0 failed/skipped (unit imports from installed package; CLI integration
subprocesses explicitly use source). Separate installed `mini-c optimize` checks
passed all five formats, independent optimized text/quadruple fixtures, original
retention/log export, and exact prior-phase diagnostic/exit behavior. Installed
module imports and `git diff --check` passed. Runtime equivalence remains pending.

### M6 VM validation record — 2026-11-06

Snapshot: uncommitted VM, runner/comparison API and CLI, independent fixtures,
examples, and runtime tests. Python 3.12.3. Full source suite: 392 passed,
0 failed/skipped. New tests: 31 VM unit + 40 end-to-end + 23 runner integration
= 94. Earlier pending M4/M5 VM gates now pass on the documented corpus.

Expected-output cases cover all existing demos, type output/conversions,
pre/post and compound side effects, captured values, logical short-circuiting,
arrays and repeated local initialization, loops, recursion and private arrays,
many arguments, and function returns. Failures check exact source diagnostics,
prior stdout, and input consumption for zero division/remainder, dynamic bounds,
malformed/range input, and EOF. Array loads/stores enforce bounds even without
explicit check instructions. Independent seeded references cover 53 numeric
input pairs and 35 scalar/array/I/O state-machine programs. These are subcases,
not extra test-method counts. Shared numeric helpers make independent expected
outcomes necessary; a matching pair alone is not the only oracle used here.

Safety/control cases cover 1,200 recursive levels without Python recursion,
frame-memory reclamation, instruction/call/memory/output/input limits,
cancellation, live print chunks, and inconclusive limited comparisons. Matching
runtime failures count as equivalent behavior, not completed programs. Resource
counters differ legitimately after optimization and are excluded from language
observables. No MIPS execution, pytest result, or UI success is claimed. M6
remains open until real target generation/assembly/simulator checks pass.

The VM checkpoint wheel built without downloads under
`/tmp/mini-c-m6-vm-wheels` and was reinstalled into `.venv` with
`--no-index --no-deps --force-reinstall`. The full installed-package unittest
run passed all 392 tests, 0 failed/skipped (unit/end-to-end imports installed;
CLI integration subprocesses explicitly exercise source). Separate installed
CLI checks passed original/optimized execution of the saved runtime demo, typed
JSON return, equivalent comparison, and exact runtime diagnostic with retained
partial stdout. Installed module imports and `git diff --check` passed. No
MIPS, simulator, pytest, or UI success is implied by this VM checkpoint.

### M6 MIPS/MARS validation record — 2026-11-06

- Primary simulator: MARS 4.5; Java headless invocation, pseudo instructions
  enabled, explicit `nop` delay slots. Both enabled and disabled delayed-branch
  settings execute successfully. `docs/mips.md` records exact invocations.
- `unit/test_mips.py`: 20 methods validate six-phase artifacts/failure retention,
  deterministic maps/frame offsets, large addressing, storage limits, invalid
  IR/options, delay slots, and simulator report/error/timeout handling.
- `integration/test_mips_cli.py`: 10 methods cover assembly/JSON/file/original
  exports, failure preservation, missing setup, stdin conflicts, invalid limits,
  and file errors.
- `e2e/test_mips_execution.py`: 18 methods assemble and execute original and
  optimized programs in actual MARS. Expected stdout, return values, consumed
  input, fatal diagnostics, and source spans are independently checked and
  compared with VM results. Includes all demos, recursion/local arrays, 20
  arguments, typed returns, side effects, signed division/overflow, dynamic
  floats and NaN comparisons, signed zero/subnormals, buffer boundaries, input
  errors, large frames, and distinct resource/inconclusive statuses.
- Float comparison parses decimal output and rounds to binary32, requiring equal
  bits (zero ULP tolerance), including zero signs. Canonical NaN/infinity text
  and integer/bool/character output remain exact. No broad absolute tolerance
  hides underflow or zero errors.
- Full command: `MARS_JAR=/absolute/path/to/Mars4_5.jar PYTHONPATH=src python3 -m unittest discover -s tests -q`.
  Without the JAR, 18 simulator methods skip and target acceptance is unproven.
- Actual QtSPIM runs remain pending. No coverage percentage, pytest execution,
  or UI success is claimed. No original specifications were changed.

- Final full source run: **440/440 passed, 0 failed, 0 skipped** in 97.331
  seconds, with `MARS_JAR` set. Environment: Python 3.12.3, OpenJDK 1.8.0_504,
  MARS 4.5.
- Built the wheel offline under `/tmp/mini-c-m6-mips-wheels`, reinstalled into
  `.venv`, and confirmed imports resolve to installed `site-packages`. Installed
  CLI checks passed six-phase API, assembly/JSON/original exports, actual MARS
  demo output/return/input counts, and exact division-error stderr/partial stdout.
- `git diff --check` passes. No required project files are ignored; personal
  context, generated output, virtual environment, and simulator JARs stay out
  of tracked changes. `AGENTS.md` and `SPECIFICATIONS.md` are unchanged.

### M7 dashboard validation — automated gate passed, 2026-11-06

- `unit/test_dashboard.py`: 27 passing methods using the actual compiler/VM
  for six-phase state, both TAC versions, independent example outputs, partial
  stdout/errors, background chunks, cancellation, comparison, session isolation,
  repeated runs, source/input/mode/limit invalidation, UTF-8 upload callbacks,
  document limits, tree distinctions, and exact ZIP/individual export contents.
- `integration/test_dashboard_cli.py`: four passing launcher checks for missing
  setup, current-interpreter/installed-path launch, valid ports, and interrupt.
- `integration/test_dashboard_ui.py`: twenty AppTest methods cover real Streamlit
  rendering/interactions, six phase statuses/artifacts, examples, run/comparison,
  lexical/syntax/semantic/runtime errors, Stop, active-source edits, settings,
  download selection, oversized documents, and isolated sessions. These are
  passing after Streamlit 1.51.0 installation; no longer skipped.
- Streamlit 1.51.0 and pytest 8.3.5 are installed in `.venv`, verified by import.
  Mubeen installed the packages through WSL after the Codex installer could not
  obtain them. Targeted Streamlit suite: 20/20 passed in 14.90 seconds.
- `docs/dashboard.md` records launch, interaction steps, independent demo
  outcomes, finite limits, and manual upload/download/visual walkthrough checks.
  Actual browser appearance and final owner review remain M8 obligations.

- The initial UI test run exposed mixed typed operands in Arrow tables; the UI
  now formats operands as readable text without changing typed exports. Streamlit
  code blocks trim the terminal newline for display; actual execution results
  and download bytes retain it exactly. Tests check both layers accordingly.
- A localhost HTTP smoke attempt was blocked before server launch: creating a
  network socket raised `PermissionError: [Errno 1] Operation not permitted`.
  This is an execution sandbox restriction, not a passing server check. No
  server was left running. Manual browser startup/upload/download/visual review
  remains open; use the documented launcher in a normal WSL terminal.

- Final source command: `MARS_JAR=/absolute/path/to/Mars4_5.jar PYTHONPATH=src
  .venv/bin/python -m pytest -q`: **491 passed in 123.06 seconds**, 0 failed,
  0 skipped. Includes actual MARS and Streamlit suites; Python 3.12.3,
  Streamlit 1.51.0, pytest 8.3.5, OpenJDK 1.8.0_504, MARS 4.5.
- Updated wheel built offline in `/tmp/mini-c-m7-wheels` and reinstalled into
  `.venv`. Separate installed-package AppTest verified imports from
  `site-packages`, six-phase compilation, Run/Compare output, ZIP/assembly
  equality, failed-source invalidation, launcher help, and existing runtime CLI.
- Whitespace and Git tracking/ignore audits pass; no required source, tests,
  docs, or `.streamlit/config.toml` are ignored. Personal context, caches, build
  output, and virtual environment remain excluded. Specifications/AGENTS unchanged.
- Automated M7 gate passes. Actual HTTP/browser startup, file-picker/download
  clicks, appearance, owner/Ashar review, and QtSPIM compatibility remain open.

### Browser-review diagnostic regression follow-up — 2026-11-06

- User reported dashboard appearance/browser review and misleading semicolon
  diagnostics for missing `(` and misspelled keywords. Reproduced these cases
  through the actual compiler before changing diagnostics.
- `unit/test_diagnostic_hints.py`: 23 new methods cover global/function/built-in
  delimiter context; missing/extra parentheses/brackets; type, return, control,
  built-in, boolean, and case mistakes; exact suspect-word spans; call-context
  disambiguation; ambiguous/unrelated names; preserved semicolon/for diagnostics;
  and accepted keyword/built-in lookalike declarations.
- Two parser CLI regressions assert exact stderr, exit 1, and empty stdout. Two
  actual Streamlit AppTest regressions assert the improved messages/locations
  and disabled execution after failure. Total actual Streamlit methods: 22.
- Targeted parser/semantic/diagnostic suite: 111 passed. Targeted diagnostic,
  parser CLI, and actual Streamlit suite: 60 passed. Full source and installed
  wheel follow-up evidence will be recorded below.
- No token rewriting, source repair, language extension, specification edit,
  or changed old fixture expectation. First-error behavior and nesting guards
  remain in force. Suggestions indicate possible corrections, not certainty.

- Final source command: `MARS_JAR=/absolute/path/to/Mars4_5.jar PYTHONPATH=src
  .venv/bin/python -m pytest -q`: **518 passed in 124.57 seconds**, no failures
  or skips. Includes actual MARS runs and all 22 actual Streamlit methods.
- Rebuilt `/tmp/mini-c-diagnostics-wheels/mini_c_compiler-0.1.0-py3-none-any.whl`
  and reinstalled in `.venv`. Separate installed-package CLI and actual AppTest
  checks pass improved messages/positions, failed-phase execution/export guards,
  legal lookalike identifiers, and existing runtime-demo output.
- `git diff --check` and ignore/tracking audit pass. Specifications/AGENTS are
  unchanged; local context remains ignored. User should restart an existing
  dashboard process to load the refreshed installed parser/semantic modules.

### M8 fresh-environment and viva evidence — 2026-11-06

- Added `examples/viva_demo.c`, input `4`, and independent expected JSON. Both
  VM forms print `10`, `21`, `51`, `17.0`, `true`, `A`, returning 51 after one
  input. Boundary inputs -2, 0, and 1 have separately calculated expectations.
- Six added methods: two VM acceptance, one actual MARS test with both TAC forms
  and both branch-delay settings, two exporter integration, and one actual
  Streamlit viva run. Targeted result: 6/6 passed. Totals: 19 actual MARS and
  23 actual Streamlit methods.
- `scripts/export_viva.py` verifies VM behavior before writing the twenty-file
  bundle; checks include exact ZIP/disk/source bytes, expected results, source
  hash, six retained artifacts, operation outside repository cwd, and controlled
  output-directory errors. Target execution is explicitly not claimed by export.
- Built wheel in `/tmp/mini-c-m8-wheels`, created a new venv with system packages
  disabled, and installed 39 original cached dependency wheels offline. Archive
  bytes were unchanged; compatible filenames use the original WHEEL tag metadata.
  Installed compiler wheel and ran `pip check`: no broken requirements.
- Clean command: `MARS_JAR=/absolute/path/to/Mars4_5.jar
  /tmp/mini-c-clean-acceptance/bin/python -m pytest -q`. Result:
  **524 passed in 117.67 seconds**, 0 failures/skips. pytest's source path
  configuration tests current source against the clean installed dependencies.
- Installed-wheel smoke separately checks import origin, byte-identical compiler
  modules, exact guide figures, actual Streamlit viva execution, and bundle
  export from outside repository cwd. No dev site-packages reuse is claimed.
- User confirms general browser appearance but explicitly has not checked
  source upload or individual/ZIP downloads. Their manual checklist stays open.
- QtSPIM executable is present, but invoking it fails on WSL socket access
  before application startup. The user is asked to run the concrete generated
  viva target manually. QtSPIM version/settings/behavior and M8 sign-off remain
  pending. `docs/qtspim_validation.md` records the minimum run matrix.

### Native SPIM follow-up — 2026-11-06

- Verified `/usr/bin/spim` identifies itself as SPIM 8.0; Ubuntu package version
  `8.0+dfsg-7`. Its unsupported `-version` flag prints usage; startup banner
  supplies the version. Actual command-line SPIM execution needs no Windows GUI.
- Shared independent target cases with separate actual MARS/SPIM drivers.
  Nineteen native target methods cover both TAC forms, delay modes, demos/viva,
  calls/recursion/live values, all scalar types, arrays/checks, float special/
  subnormal/zero semantics, integer limits, input/range/EOF, buffers, frames, and
  stack/input/timeout resources. Eight unit and five CLI checks cover wrappers.
- Exposed actual syscall-2 output loss: raw minimum binary32 printed
  `0.00000000`. Exact widening plus syscall 3 prints
  `1.40129846432481707e-45`, which round-trips to the original bits. Single
  precision arithmetic/storage remain unchanged. Nonfinite strings and zero
  signs remain tested. Ordinary SPIM float text may be `17` rather than `17.0`.
- Targeted run: 73/73 passed, including updated actual MARS and native SPIM.
  Wrapper checks reject unknown banners, host errors/stderr, and absent reports,
  and distinguish missing setup/runtime errors/timeouts. SPIM has no enforced
  instruction-count option; the wrapper uses a finite wall-clock timeout.
- `docs/spim.md` records commands/semantics. Actual QtSPIM GUI/input/settings
  checks remain unverified, despite native SPIM evidence.

- Full source command: `MARS_JAR=/absolute/path/to/Mars4_5.jar
  /tmp/mini-c-clean-acceptance/bin/python -m pytest -q`: **556 passed in
  122.84 seconds**, no failures/skips, including 19 MARS, 19 native SPIM target,
  and 23 actual Streamlit methods. SPIM remains installed independently of
  Python dependencies; the isolated venv uses the previously clean-installed
  dependency snapshot. Windows QtSPIM GUI behavior remains unverified.

- Rebuilt `/tmp/mini-c-spim-wheels/mini_c_compiler-0.1.0-py3-none-any.whl`
  and reinstalled it into both development and isolated acceptance venvs.
  Separate installed checks verified byte-identical current modules, native
  CLI execution outside repository cwd, viva return/input results, exact
  subnormal/zero/0.1 float round-trips in real SPIM and MARS, saved runtime
  diagnostics, the compatible MARS result alias, and unchanged VM output.
- Whitespace and Git ignore/tracking audits pass. No required new files are
  ignored; generated assembly and personal context remain excluded. No
  specifications/AGENTS edits, commits, or pushes were performed by Codex.
