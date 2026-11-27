# Test Map and Current Evidence

The React browser suite lives in `frontend/tests/`. See
[dashboard verification](../docs/react-dashboard-verification.md) for current
commands and coverage. Streamlit results below describe historical checkpoints.

## Executable compiler and VM suites

Run `PYTHONPATH=src python3 -m unittest discover -s tests -v` from the root.
The same `unittest.TestCase` tests are compatible with `python -m pytest` once
the development dependency is installed. No separate reduced fallback suite
is used. Current suite: 557 tests (524 at the acceptance checkpoint plus
eight SPIM unit, five CLI, nineteen native-target methods, and one cross-platform
export regression),
including conversion matrices, invalid declarations, numeric sign combinations,
operand errors, scanner boundary cases, and process-level diagnostic checks.

The [2026-11-07 audit](../docs/test_audit.md) records 538 passed and 19 MARS-only
skips with Streamlit and native SPIM enabled, plus the export newline/hash fix
and the remaining manual checks.

`unit/test_foundation.py` covers source spans, error formatting, token table
contracts, phase-result state, type conversion rules, numeric boundaries, AST
JSON/tree export, nested scope resolution, storage accounting, and typed TAC
shapes. `unit/test_lexer.py` covers tokenization, numeric/character values,
longest match, malformed input, exact spans, newline/comment handling and directive rejection,
and exports. Seeded stress cases exercise termination and whitespace/comment
invariance. `integration/test_lexer_cli.py` checks saved independent token and
error fixtures, stdout/stderr, exit codes, file/stdin input, and input failures.
`unit/test_parser.py` asserts tree shapes, grammar categories, binding rules,
spans, invalid syntax, and resource bounds. `integration/test_parser_cli.py`
checks hand-authored AST/tree/error fixtures, source/CLI integration, and
export behavior near resource limits. `unit/test_semantic.py` covers scoped
AST validation and annotations, complete scalar conversion/operator matrices,
constant globals, calls/returns, l-values, arrays, and rejection rules.
`integration/test_frontend.py` checks failure boundaries, retained upstream
artifacts, CLI exports, independent fixtures, and repeated runs. `unit/test_icg_tac.py` asserts lowering order, typed instructions, CFG/frame
structure, and validator rejection of malformed IR. `integration/test_tac_cli.py`
checks independent TAC/quadruple fixtures and phase-4 CLI/pipeline boundaries.
`unit/test_optimizer.py` checks every rule and key refusal cases, typed constant
folds, mutable CFG merges, traps/effects, provenance, and idempotence.
`integration/test_optimizer_cli.py` covers five-stage boundaries and independent
optimized fixtures/exports. `unit/test_tac_vm.py` checks VM execution, I/O, failures, and resource/cancel
controls. `e2e/test_execution.py` compares original/optimized programs against
independent outputs and state models. `integration/test_runner_cli.py` checks
execution APIs, comparison outcomes, and CLI behavior. `unit/test_mips.py` and
`integration/test_mips_cli.py` cover target contracts and exports;
`e2e/test_mips_execution.py` executes original/optimized assembly in actual MARS.
Set `MARS_JAR` to enable its 18 methods; otherwise they explicitly skip.
Actual QtSPIM and manual browser validation remain pending; automated Streamlit
interactions pass with the UI extra installed. See `docs/mips.md`.

## Feature-to-suite map

The dashboard suites now exist; manual browser/final acceptance remains separate.
Detailed scenarios and acceptance gates live in `TEST_PLAN.md`.

| Requirement | Planned suites | Current status |
| --- | --- | --- |
| Types, literals, escapes, numeric limits | lexer, semantic, VM, MIPS | Numeric/type primitives, lexical literals, semantic typing/constant checks pass; VM expectations pass; MARS corpus passes; QtSPIM pending |
| Identifiers, comments, positions, directive rejection | lexer | Scanner and source-position tests pass |
| All operators and longest match | lexer, parser | Scanning, maximal munch, precedence, and operator tree-shape tests pass |
| Precedence, associativity, nearest else | parser | Parser structure/binding tests pass |
| Globals, scalars, fixed 1D arrays | semantic, TAC, VM, MIPS | Declaration, storage, type, and static bounds checks pass; TAC structure validated; VM execution corpus passes; MARS corpus passes; QtSPIM pending |
| Scopes, shadowing, duplicates, reserved names | semantic | Scoped traversal, shadowing, duplicates, reserved names, and lifetime tests pass |
| Assignment, compound assignment, pre/post effects | semantic, TAC, VM, optimizer, MIPS | Annotations and TAC dependency/order tests pass; VM execution corpus passes; MARS corpus passes; QtSPIM pending |
| If/else-if/else, while, for, return | parser, semantic, TAC, VM, MIPS | Grammar, return coverage, types, and TAC CFG pass; VM execution corpus passes; MARS corpus passes; QtSPIM pending |
| Signatures, forward calls, recursion, main | semantic, VM, MIPS | Front-end and TAC call/frame contracts pass; VM recursion corpus passes; MARS corpus passes; QtSPIM pending |
| Widening, l-values, return-path checks | semantic | Complete conversion matrices and AST l-value/return-path checks pass |
| Input/output, invalid input, EOF | VM, MIPS, end-to-end | VM I/O/runtime errors pass; MARS corpus passes; QtSPIM pending |
| Zero initialization and bounds checks | semantic, TAC, VM, MIPS | Static bounds, limits, initialization/check placement tested; VM dynamic bounds execution passes; MARS corpus passes; QtSPIM pending |
| Folding, propagation, algebra, dead code | optimizer, integration | Structural/rule/refusal and independent VM equivalence corpus pass; MARS corpus passes; QtSPIM pending |
| Frame layout, register pressure, float operations | MIPS, simulator | Actual MARS tests pass; QtSPIM pending |
| All artifact tables, AST, logs, assembly | phase exports, integration, UI | Foundation exports tested; six-phase exports and actual Streamlit interactions pass; manual browser review pending |
| Excluded syntax and invalid source diagnostics | lexer, parser, semantic | All front-end rejection phases and diagnostic fixtures pass |
| Runtime safety and execution limits | VM, MIPS, UI | VM limits/cancellation/error preservation pass; MARS runtime checks pass; QtSPIM/manual browser checks pending |
| Phase transitions and original/optimized equivalence | integration, end-to-end | Phases 1–5, VM runs, and independent equivalence corpus pass; MARS comparison passes; QtSPIM pending |
| Dashboard loading, views, exports, stale state | UI | State/worker and twenty real AppTest methods pass; manual browser review pending |

Keep valid/invalid fixtures minimal and name them after the behavior they prove.
Add expected results independent of the compiler implementation. Simulator
fixtures must record input, expected output, simulator version/settings, and
whether float comparison uses numeric tolerance. Do not classify a skipped
simulator or unavailable dependency as a passing check.

TAC unit tests establish structure; end-to-end VM tests supply independent
runtime expectations. Logical merge temporaries are mutable branch results, so
verifier tests use definite assignment rather than assuming SSA.

Optimizer tests preserve original IR and inspect transformed structure/effects;
the original/optimized VM corpus now supplies execution evidence too. Seeded
constant-fold arithmetic, IR-validity, and runtime reference-model subcases are
included in existing method counts; no coverage percentage is claimed.

M6 VM checkpoint: 94 tests add actual source execution and independent
original/optimized expectations, including saved fixtures, all demo outputs,
53 seeded/boundary input pairs and 35 effectful state-model programs. Runtime
limits have distinct statuses; resource-limited comparisons are inconclusive.
The current VM gates pass for this corpus. Actual MARS assembly/comparison passes in the MIPS checkpoint; QtSPIM remains open.

## Dashboard suites

`unit/test_dashboard.py` has 27 tests for real compiler/VM-backed state,
workers, cancellation, upload callbacks, limits, examples, and exact exports.
`integration/test_dashboard_cli.py` has four launcher tests.
`integration/test_dashboard_ui.py` has twenty-three actual Streamlit AppTest tests;
install `.[ui,dev]` in the test interpreter to enable them. Dependency absence
explicitly skips those methods and does not close the UI acceptance gate.

```bash
PYTHONPATH=src .venv/bin/python -m unittest tests.unit.test_dashboard tests.integration.test_dashboard_cli tests.integration.test_dashboard_ui -v
```

There are 556 methods including the native SPIM follow-up. Real MARS requires
`MARS_JAR` independently of the UI dependency. Manual browser file-picker,
download, layout, and viva walkthrough checks remain distinct from AppTest.

M7 final source evidence: `.venv/bin/python -m pytest -q` with `MARS_JAR` set
and the UI extra installed passed **491/491**, no failures/skips (123.06 s).
Separate installed-wheel AppTest and CLI checks also pass. The localhost smoke
attempt was blocked before launch by sandbox socket permissions; no real HTTP
or manual browser/file-picker/download/appearance success is claimed.

Diagnostic follow-up: `unit/test_diagnostic_hints.py` adds 23 methods for missing
call/declaration parentheses, unmatched delimiters, keyword/type/built-in/boolean
typos, correct word locations, call-context ambiguity, ordinary semicolons/for
separators, and valid lookalike identifiers. Two parser CLI and two actual
Streamlit regressions verify the same messages reach users without partial
artifacts or stale output. Language acceptance and existing fixtures are retained.

Diagnostic follow-up final evidence: full source pytest with MARS and Streamlit
enabled passed **518/518**, 0 failures/skips (124.57 s). Updated installed-wheel
CLI and AppTest checks also passed messages/positions, phase-failure guards,
valid lookalike names, and ordinary runtime behavior.

Acceptance follow-up adds two viva VM tests with independent boundary outputs,
one actual MARS method covering both TAC variants and both delay modes, two
standalone exporter checks, and one actual Streamlit demo run. Full suite in a
fresh venv with 39 original cached dependency wheels and rebuilt compiler wheel:
**524/524**, 0 failures/skips (117.67 s). `pip check` passes. There are now 19
real-MARS and 23 actual Streamlit methods; absent dependencies still skip
explicitly and do not establish their acceptance gates.

Native SPIM follow-up: `e2e/target_cases.py` holds the unchanged common
independent expectations; separate MARS and SPIM drivers use actual binaries.
`e2e/test_spim_execution.py` has 19 native target methods;
`unit/test_spim_simulator.py` has eight process/report failure checks;
`integration/test_spim_cli.py` has five command checks, two invoking real SPIM.
Together, a targeted 73-method MIPS/MARS/SPIM/acceptance run passed. Float output
requires exact binary32 round trips, including subnormals and signed zeros.
QtSPIM remains a separate manual/GUI gate.

Native SPIM full verification: 556/556 source tests passed in the isolated
acceptance environment, 0 failures/skips (122.84 s), with MARS/native SPIM/UI
enabled. The shared expectations execute separately on each real target.

Separate updated-wheel checks pass installed native CLI/API execution outside
source imports, actual SPIM/MARS float boundary round trips, exact saved runtime
diagnostics, MARS result-name compatibility, and original VM output.
