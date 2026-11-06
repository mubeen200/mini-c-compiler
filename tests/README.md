# Test Map and Current Evidence

## Executable compiler and VM suites

Run `PYTHONPATH=src python3 -m unittest discover -s tests -v` from the root.
The same `unittest.TestCase` tests are compatible with `python -m pytest` once
the development dependency is installed. No separate reduced fallback suite
is used. Current suite: 440 tests (392 at the VM checkpoint,
20 MIPS unit, 10 target CLI, and 18 real-MARS methods),
including conversion matrices, invalid declarations, numeric sign combinations,
operand errors, scanner boundary cases, and process-level diagnostic checks.

`unit/test_foundation.py` covers source spans, error formatting, token table
contracts, phase-result state, type conversion rules, numeric boundaries, AST
JSON/tree export, nested scope resolution, storage accounting, and typed TAC
shapes. `unit/test_lexer.py` covers tokenization, numeric/character values,
longest match, malformed input, exact spans, newline/comment/directive handling,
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
QtSPIM and UI validation remain pending. See `docs/mips.md`.

## Feature-to-suite map

UI suite names below remain coverage obligations, not existing test files.
Detailed scenarios and acceptance gates live in `TEST_PLAN.md`.

| Requirement | Planned suites | Current status |
| --- | --- | --- |
| Types, literals, escapes, numeric limits | lexer, semantic, VM, MIPS | Numeric/type primitives, lexical literals, semantic typing/constant checks pass; VM expectations pass; MARS corpus passes; QtSPIM pending |
| Identifiers, comments, directives, positions | lexer | Scanner and source-position tests pass |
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
| All artifact tables, AST, logs, assembly | phase exports, integration, UI | Foundation exports tested; six-phase exports pass; UI pending |
| Excluded syntax and invalid source diagnostics | lexer, parser, semantic | All front-end rejection phases and diagnostic fixtures pass |
| Runtime safety and execution limits | VM, MIPS, UI | VM limits/cancellation/error preservation pass; MARS runtime checks pass; QtSPIM/UI pending |
| Phase transitions and original/optimized equivalence | integration, end-to-end | Phases 1–5, VM runs, and independent equivalence corpus pass; MARS comparison passes; QtSPIM pending |
| Dashboard loading, views, exports, stale state | UI | Pending |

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
