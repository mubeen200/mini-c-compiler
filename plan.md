# Mini C Compiler Implementation Plan

## Purpose and source of truth

Build **Mini C Compiler with Complete Compilation Phases** for the Compiler Construction Lab semester project. The team consists of the project owner and Ashar; Codex performs implementation and testing, while the team reviews decisions, demonstrations, and viva explanations.

`SPECIFICATIONS.md` defines the approved scope. Do not modify it or add/remove features without the project owner's permission. This plan orders that scope into deliverable milestones. Its directory layout and tooling choices are proposals until established in milestone M0. Mubeen delegated missing language choices to Codex; accepted contract revision 1 is recorded in specification section 6 and `docs/language_rules.md`. Original required features remain mandatory.

## Current status and tracking rules

- [x] Read the specification and repository guidelines.
- [x] Create implementation and phase-by-phase testing plans.
- [x] Create `mubeen.md` context and draft `docs/language_rules.md` and finalize revision 1 under Mubeen's delegation.
- [ ] M0: Resolve contracts and language decisions; establish project skeleton.
- [x] M1: Complete lexical analysis and its test gate.
- [x] M2: Complete syntax analysis and its test gate.
- [x] M3: Complete semantic analysis and front-end integration.
- [ ] M4–M6: Complete back-end phases and execution.
- [ ] M7: Integrate dashboard and demonstration workflow.
- [ ] M8: Complete acceptance testing and handover.

The M0 core foundation and complete M1–M3 front end are implemented, with 192 passing tests (125 earlier tests plus 49 semantic unit and 18 front-end/CLI integration tests). Later phase modules remain descriptive placeholders. The available suite passes via unittest; pytest installation and simulator environment checks remain outstanding. An unchecked item is pending, not partially complete. Check an item only after its deliverable exists and its corresponding `TEST_PLAN.md` gate passes. Record commands, results, and remaining limitations in the work log below. If blocked, record the blocker and continue only independent work. Do not claim unavailable simulator checks passed.

## Responsibilities and proposed organization

The specification groups Developer 1 with front-end modules and Developer 2 with back-end/UI modules for documentation only. Mubeen and Ashar may work on any module as time permits. These groups define module boundaries, not exclusive ownership or required review assignments. Codex may implement either workstream; the split does not require manual coding or autonomous parallel agents.

```text
src/mini_c/
    compiler_types.py   # shared contracts and diagnostics
    ast_nodes.py        # concrete AST nodes
    lexer.py
    parser.py
    semantic.py
    symbol_table.py
    icg_tac.py
    optimizer.py
    codegen_mips.py
    tac_vm.py
    ui_dashboard.py
    pipeline.py         # phase orchestration
    __main__.py         # local command entry point
tests/
    unit/
    integration/
    e2e/
    fixtures/valid/
    fixtures/invalid/
docs/
    grammar.md
    language_rules.md
    architecture.md
examples/
```

Use one definition for each shared type; avoid duplicate AST or symbol classes and circular imports. Keep generated artifacts in an ignored output directory. Selected tooling: Python, `pytest`, Streamlit, an installable package, MARS as primary simulator, and QtSPIM compatibility checks. Python 3.12.3 is available via `python3`; dependency and simulator setup remain pending.

## M0 — Decisions, grammar, and shared foundation

- [ ] Confirm Python version, dependency management, UI library, and supported MIPS simulator/version. Clarify whether compatibility must be demonstrated on both MARS and QtSPIM.
- [x] Record language rules with owner approval wherever they settle material ambiguity: numeric widths and overflow; float representation and conversions; character escapes; boolean literals and conditions; integer division/remainder; evaluation order and logical short-circuiting.
- [x] Decide array sizes, initialization, bounds behavior, array parameters, global initializers, and uninitialized-variable behavior. Do not silently introduce array features beyond the specification.
- [x] Define function visibility/forward calls, allowed `main` signature, return-path rules, and exact `print(expr)`/`input()` typing and behavior. Strings are mentioned in lexical diagnostics but not as a supported type: clarify accepted literals without adding a string type implicitly.
- [x] Define how preprocessor lines are ignored while retaining source locations. Confirm handling of omitted `for` clauses and unary `+`/`-` in the grammar.
- [x] Write the explicit CFG and precedence/associativity table, including assignment, compound assignment, prefix/postfix operators, calls, and indexing.
- [x] Create the directory skeleton, package setup, README commands, and test harness.
- [x] Implement shared tokens, source locations, diagnostics, AST hierarchy, scoped symbols, and phase-result contracts. Define typed TAC operations, calls, arrays, conversions, and serialization before back-end implementation.
- [x] Document target sizes/alignment and the distinction between semantic storage metadata and final stack layout. Validate contracts and exports with foundation tests.

**Exit gate:** language decisions are recorded, contracts have tests, and the empty project can run its documented checks. Do not treat the examples in this plan as already installed commands.

## M1 — Lexical analysis

- [x] Implement keywords, identifiers, literals, punctuation, and longest-match operators.
- [x] Handle whitespace, comments, ignored directives, and exact line/column tracking.
- [x] Reject malformed numbers, identifiers, literals, and unterminated comments with structured lexical diagnostics.
- [x] Export the specified token table and pass the lexical test gate.

## M2 — Syntax analysis

- [x] Implement the approved grammar using recursive descent with explicit expression precedence.
- [x] Parse declarations, arrays, functions, blocks, all required control flow, returns, calls, assignments, and pre/post increment/decrement.
- [x] Produce AST JSON and an indented tree or DOT representation.
- [x] Provide expected/found syntax diagnostics and pass the parser gate.

## M3 — Semantic analysis

- [x] Build global, function, and block scopes with stable symbol identities.
- [x] Check declarations, types, modifiable l-values, array use, calls, arguments, and returns according to approved rules.
- [x] Support recursion and validate the entry point.
- [x] Export the annotated AST and complete symbol table, including storage metadata.
- [x] Stop invalid programs before lowering; pass the semantic and front-end integration gates.

## M4 — Intermediate code generation

- [ ] Lower validated ASTs to typed TAC with deterministic temporaries, labels, and quadruples.
- [ ] Implement branches, loops, short-circuit logic if approved, calls, returns, arrays, and built-ins.
- [ ] Preserve prefix/postfix values and compound assignment effects; evaluate array destinations once where required by the approved semantics.
- [ ] Establish calling and storage conventions shared by the VM and MIPS generator.
- [ ] Pass structural TAC tests; mark execution-dependent cases pending until M6.

## M5 — Optimization

- [ ] Implement local constant folding/propagation, algebraic simplification/strength reduction, and dead/redundant code elimination.
- [ ] Define basic-block boundaries and conservative behavior around branches, loops, calls, and array writes.
- [ ] Preserve side effects, runtime errors, numeric semantics, and observable I/O. Apply each algebraic rule only when valid for the operand type.
- [ ] Export original/optimized TAC and a deterministic rule log.
- [ ] Pass structural optimizer tests; defer the final equivalence gate until the VM is available.

## M6 — MIPS generation and TAC execution

- [ ] Implement the TAC VM with typed values, arrays, call frames, recursion, built-ins, runtime diagnostics, and execution limits.
- [ ] Implement MIPS data/text output, labels, integer and floating-point operations, conversions, syscalls, and stack frames.
- [ ] Preserve live values across calls and handle register pressure beyond `$t0`–`$t9`; use appropriate floating-point registers for float operations.
- [ ] Execute both original and optimized TAC through the VM; close deferred M4/M5 execution gates.
- [ ] Assemble and run generated code using the selected simulator(s); compare with approved expectations and VM behavior.
- [ ] Pass the target/VM and full pipeline gates, including recursive calls with local arrays.

## M7 — Dashboard and integration

- [ ] Connect all phases through the orchestration layer with structured results and graceful errors.
- [ ] Provide source editing/loading, compile/run, runtime input, and all specified phase views.
- [ ] Display token tables, AST, symbols, TAC/quadruples, optimization comparison/log, assembly, and stdout; support artifact export.
- [ ] Invalidate stale outputs after edits or failures and keep execution limits effective in the UI.
- [ ] Pass dashboard and end-to-end tests; document startup and demonstration commands.

## M8 — Acceptance and viva handover

- [ ] Run all applicable tests in `TEST_PLAN.md` from a clean setup and record evidence.
- [ ] Deliver examples covering arithmetic/types, arrays, control flow, recursion, I/O, and operator side effects, plus invalid examples for each front-end phase.
- [ ] Document installation, supported syntax, decisions, architecture, artifact interpretation, and limitations.
- [ ] Prepare a walkthrough tracing one program through all six phases and explaining optimization safety and recursive stack frames.
- [ ] Obtain owner/Ashar review of the demo and unresolved limitations.

## Next action and work log

**Next:** implement M4 AST-to-TAC lowering using the validated annotated AST, symbol table, global values, and existing typed TAC schema. Preserve evaluation order, explicit widening, array checks, calls, and pre/post/compound side effects; add structural TAC tests before execution is available. M0 core deliverables are ready; pytest installation and simulator version/settings verification remain open environment tasks, independently of front-end development. Mubeen delegated the missing choices; no further approval round is needed for revision 1. The specified feature set is substantial, particularly float support across both execution engines, so avoid optional extensions.

| Work item | Status | Evidence / next step |
| --- | --- | --- |
| Planning documents | Complete | `plan.md`, `TEST_PLAN.md`; current foundation evidence below |
| Local context and language-rule draft | Complete | `mubeen.md`, `docs/language_rules.md`, specification section 6; finalized under user delegation |
| M0 core | Implemented and tested | Grammar, package, shared contracts, architecture, test map; 29/29 unittest tests pass |
| M0 environment | Pending | pytest install could not obtain package; MARS/QtSPIM versions/settings not verified |
| M1 lexer | Complete | 34 lexer unit + 10 CLI integration tests pass, plus all 29 foundation tests |
| M2 parser | Complete | 39 parser unit + 13 parser CLI tests pass; M2 suite 125/125 |
| M3 semantics/front end | Complete | 49 semantic unit + 18 integration tests pass; current full suite 192/192 |

### Foundation evidence — 2026-11-06

- Environment: Python 3.12.3, system setuptools 68.1.2; working tree snapshot described by the new foundation files (not yet committed).
- `PYTHONPATH=src python3 -m unittest discover -s tests -v`: 29 passed, 0 failures, 0 skipped.
- `python3 -m pip wheel --no-cache-dir --no-build-isolation --no-deps --wheel-dir /tmp/mini-c-foundation-wheels .`: built `mini_c_compiler-0.1.0-py3-none-any.whl`.
- Installed that wheel into `.venv` with `--no-index --no-deps`; `.venv/bin/python -m unittest discover -s tests -v`: 29 passed, 0 failures, 0 skipped against installed code.
- Source and installed CLI `--help`/`--version` passed; reports version 0.1.0 and does not claim compilation support.
- pytest 8.3.5 installation failed with no matching distribution available from the configured installer; no pytest result is claimed. Java exists, `spim` was not found on PATH, and neither simulator was run. See `README.md` for the dependency-free test command.
- `git diff --check` passed. M0 stays unchecked until outstanding tooling checks are resolved; these do not prevent independent lexer work.

### M1 evidence — 2026-11-06

- Snapshot: working tree for lexer/CLI, source fixtures, expected JSON/diagnostic files, and updated docs; not yet committed. Python 3.12.3.
- `PYTHONPATH=src python3 -m unittest tests.unit.test_lexer -v`: 34 passed.
- `PYTHONPATH=src python3 -m unittest discover -s tests -v`: 73 passed, 0 failures, 0 skipped (29 foundation, 34 lexer, 10 process-level integration tests).
- Includes every supported keyword/operator/literal category, exact positions, newline styles, numeric boundaries, long malformed inputs, saved expected artifacts, and seeded stress cases (50 comment/whitespace variants and 300 arbitrary-input cases).
- Built the updated wheel offline with system setuptools; installed CLI verification is recorded in `TEST_PLAN.md`.
- pytest and simulators remain unverified; no results are claimed for them. These environment tasks do not block M1's unittest gate or M2 development.

### M2 evidence — 2026-11-06

- Snapshot: current parser/AST rendering/CLI worktree and independent AST/tree/error fixtures; not yet committed. Python 3.12.3.
- `PYTHONPATH=src python3 -m unittest tests.unit.test_parser -v`: 39 passed.
- `PYTHONPATH=src python3 -m unittest discover -s tests -q`: 125 passed, 0 failed/skipped; includes 13 new parser integration tests and all 73 earlier tests.
- Tests assert exact AST structure for precedence/associativity, prefix/postfix operators, every grammar category, optional for-loop clauses, nearest else through loops, exact spans, EOF errors, excluded syntax, and semantic deferral.
- Independent saved AST JSON/tree and syntax-error fixtures pass. Seeded malformed token sequences and bounded/deep source test controlled failure and export behavior; no Python tracebacks on tested invalid source.
- Build/install verification uses the updated wheel under `/tmp/mini-c-m2-wheels`; final installed-package results are recorded in `TEST_PLAN.md`.
- M0 environment tasks remain open; no pytest or MIPS simulator result is claimed. Specifications are unchanged in M2.

### M3 evidence — 2026-11-06

- Snapshot: current semantic analyzer, typed constant evaluator, front-end orchestration, annotated rendering/CLI, independent symbol/error fixtures, and tests; not yet committed. Python 3.12.3.
- `PYTHONPATH=src python3 -m unittest tests.unit.test_semantic tests.integration.test_frontend -q`: 67 passed (49 unit, 18 integration).
- `PYTHONPATH=src python3 -m unittest discover -s tests -q`: 192 passed, 0 failures/skips, including all prior phase tests.
- Includes complete scalar assignment/argument/return conversion matrices, scalar-pair binary operator matrices, l-values, scopes, for lifetimes, arrays, resource limits, built-ins, recursion/returns, integer boundaries, typed constant globals, and exact diagnostics.
- Front-end integration tests verify stopping at failures, preserving unannotated syntax snapshots, repeatable runs, all demo programs, and JSON exports near parser depth limits. No runtime execution is claimed.
- Built updated wheel under `/tmp/mini-c-m3-wheels`; installation verification is recorded in `TEST_PLAN.md`.
- pytest and simulator environment tasks remain open. `SPECIFICATIONS.md` and `AGENTS.md` are unchanged by M3.
