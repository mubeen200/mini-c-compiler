# Test Map and Current Evidence

## Executable front-end, TAC, and optimizer suites

Run `PYTHONPATH=src python3 -m unittest discover -s tests -v` from the root.
The same `unittest.TestCase` tests are compatible with `python -m pytest` once
the development dependency is installed. No separate reduced fallback suite
is used. Current suite: 298 tests (the prior 248 tests plus 37 optimizer unit
and 13 optimizer pipeline/CLI tests),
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
optimized fixtures/exports. Program execution, MIPS, and UI remain pending.

## Feature-to-suite map

Later-phase suite names below are coverage obligations, not existing test files.
Detailed scenarios and acceptance gates live in `TEST_PLAN.md`.

| Requirement | Planned suites | Current status |
| --- | --- | --- |
| Types, literals, escapes, numeric limits | lexer, semantic, VM, MIPS | Numeric/type primitives, lexical literals, semantic typing/constant checks pass; runtime pending |
| Identifiers, comments, directives, positions | lexer | Scanner and source-position tests pass |
| All operators and longest match | lexer, parser | Scanning, maximal munch, precedence, and operator tree-shape tests pass |
| Precedence, associativity, nearest else | parser | Parser structure/binding tests pass |
| Globals, scalars, fixed 1D arrays | semantic, TAC, VM, MIPS | Declaration, storage, type, and static bounds checks pass; TAC structure validated; execution pending |
| Scopes, shadowing, duplicates, reserved names | semantic | Scoped traversal, shadowing, duplicates, reserved names, and lifetime tests pass |
| Assignment, compound assignment, pre/post effects | semantic, TAC, VM, optimizer, MIPS | Annotations and TAC dependency/order tests pass; execution pending |
| If/else-if/else, while, for, return | parser, semantic, TAC, VM, MIPS | Grammar, return coverage, types, and TAC CFG pass; execution pending |
| Signatures, forward calls, recursion, main | semantic, VM, MIPS | Front-end and TAC call/frame contracts pass; recursion execution pending |
| Widening, l-values, return-path checks | semantic | Complete conversion matrices and AST l-value/return-path checks pass |
| Input/output, invalid input, EOF | VM, MIPS, end-to-end | Pending |
| Zero initialization and bounds checks | semantic, TAC, VM, MIPS | Static bounds, limits, initialization/check placement tested; dynamic execution pending |
| Folding, propagation, algebra, dead code | optimizer, integration | Structural/rule/refusal tests pass; execution equivalence pending |
| Frame layout, register pressure, float operations | MIPS, simulator | Pending |
| All artifact tables, AST, logs, assembly | phase exports, integration, UI | Foundation exports tested; full artifacts pending |
| Excluded syntax and invalid source diagnostics | lexer, parser, semantic | All front-end rejection phases and diagnostic fixtures pass |
| Runtime safety and execution limits | VM, MIPS, UI | Pending |
| Phase transitions and original/optimized equivalence | integration, end-to-end | Phases 1–5 transitions pass; execution equivalence pending |
| Dashboard loading, views, exports, stale state | UI | Pending |

Keep valid/invalid fixtures minimal and name them after the behavior they prove.
Add expected results independent of the compiler implementation. Simulator
fixtures must record input, expected output, simulator version/settings, and
whether float comparison uses numeric tolerance. Do not classify a skipped
simulator or unavailable dependency as a passing check.

TAC tests are structural; they do not establish runtime values. VM execution
obligations remain in `TEST_PLAN.md` for M6. Logical merge temporaries are
mutable branch results, so verifier tests use definite assignment rather than
assuming SSA.

Optimizer tests preserve original IR and inspect transformed structure/effects;
they do not substitute for the original/optimized VM runs planned in M6. Seeded
constant-fold arithmetic and IR-validity subcases are included in existing test
counts; no runtime coverage percentage or equivalence result is claimed.
