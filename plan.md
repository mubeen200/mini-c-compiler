# Mini C Compiler Implementation Plan

The dashboard implementation moved to React after the milestones recorded
here. See [React implementation notes](docs/react-dashboard-implementation.md)
for the design mapping and current dashboard checklist.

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
- [x] M4: Implement TAC generation; structural and VM execution corpus gates pass.
- [x] M5: Implement local optimization; structural and VM equivalence corpus gates pass.
- [x] M6 VM checkpoint: typed execution, runtime safety, and M4/M5 runtime corpus checks.
- [x] M6 MARS checkpoint: MIPS generation and real primary-simulator validation.
- [ ] M6 compatibility follow-up: actual QtSPIM runs (phase 6 compatibility gate remains open).
- [x] M7: Integrate dashboard and automated demonstration workflow; manual browser review remains M8.
- [ ] M8: Complete acceptance testing and handover.

The core foundation, all six compiler phases, and TAC VM are implemented. The
556-test suite includes the 524-test acceptance checkpoint plus 32 native
SPIM wrapper/CLI/target methods. MARS and SPIM are independently executed. MARS 4.5 validates original and optimized
assembly against independent outputs and VM behavior. Actual QtSPIM compatibility remains open. Streamlit 1.51.0 and pytest 8.3.5
are installed. Dashboard interaction tests pass; manual localhost/browser review
remains pending because this execution sandbox prohibits network sockets. Check an item only after its deliverable and corresponding
`TEST_PLAN.md` gate pass; record unavailable checks honestly.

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

Use one definition for each shared type; avoid duplicate AST or symbol classes and circular imports. Keep generated artifacts in an ignored output directory. Selected tooling: Python, `pytest`, Streamlit, an installable package, MARS as primary simulator, and QtSPIM compatibility checks. Python 3.12.3 is available via `python3`; pytest 8.3.5, Streamlit 1.51.0, and MARS 4.5 are verified; actual QtSPIM validation remains pending.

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
- [x] Handle whitespace, comments, and exact line/column tracking. Reject preprocessor directives.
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

- [x] Lower validated ASTs to typed TAC with deterministic temporaries, labels, and quadruples.
- [x] Implement branches, loops, approved short-circuit logic, calls, returns, arrays, and built-ins.
- [x] Preserve prefix/postfix values and compound assignment effects; evaluate array destinations once where required by the approved semantics.
- [x] Establish calling and storage conventions shared by the VM and MIPS generator.
- [x] Pass structural TAC and documented VM execution corpus gates.

## M5 — Optimization

- [x] Implement local constant folding/propagation, algebraic simplification/strength reduction, and dead/redundant code elimination.
- [x] Define basic-block boundaries and conservative behavior around branches, loops, calls, and array writes.
- [x] Preserve side effects, runtime errors, numeric semantics, and observable I/O. Apply each algebraic rule only when valid for the operand type.
- [x] Export original/optimized TAC and a deterministic rule log.
- [x] Pass structural/refusal tests and original/optimized VM equivalence against independent expected results.

## M6 — MIPS generation and TAC execution

- [x] Implement the TAC VM with typed values, arrays, call frames, recursion, built-ins, runtime diagnostics, limits, and cancellation.
- [x] Implement MIPS data/text output, labels, integer and floating-point operations, conversions, syscalls, and stack frames.
- [x] Preserve live values across calls and handle register pressure beyond `$t0`–`$t9`; use appropriate floating-point registers for float operations.
- [x] Execute both original and optimized TAC through the VM; pass the documented M4/M5 execution/equivalence corpus with independent expectations.
- [x] Assemble/run original and optimized code in MARS 4.5 against independent expectations and VM behavior.
- [ ] Validate actual QtSPIM compatibility; MARS results alone do not close this gate.
- [x] Pass the MARS target/VM and six-phase compilation gates, including recursion with local arrays.
- [ ] Close the remaining QtSPIM compatibility gate before declaring all M6 acceptance complete.

## M7 — Dashboard and integration

- [x] Connect all phases through the orchestration layer with structured results and graceful errors.
- [x] Provide source editing/loading, compile/run, runtime input, and all specified phase views.
- [x] Display token tables, AST, symbols, TAC/quadruples, optimization comparison/log, assembly, and stdout; support artifact export.
- [x] Invalidate stale outputs after edits or failures and keep execution limits effective in the UI.
- [x] Pass dashboard and end-to-end tests; document startup and demonstration commands.

## M8 — Acceptance and viva handover

- [x] Run the full automated suite from a fresh isolated environment and record evidence.
- [ ] Complete actual QtSPIM and outstanding manual browser acceptance checks.
- [x] Deliver examples covering arithmetic/types, arrays, control flow, recursion, I/O, and operator side effects, plus invalid examples for each front-end phase.
- [x] Document installation, supported syntax, decisions, architecture, artifact interpretation, and limitations.
- [x] Prepare a walkthrough tracing one program through all six phases and explaining optimization safety and recursive stack frames.
- [ ] Obtain owner/Ashar review of the demo and unresolved limitations.

## Next action and work log

**Next:** complete the manual file upload/download checks in `docs/acceptance_checklist.md` and actual QtSPIM runs in `docs/qtspim_validation.md`, then rehearse `docs/viva_guide.md` and obtain owner/Ashar sign-off. The automated handover and fresh-environment gate pass; M8 stays open for those remaining checks. QtSPIM is installed but sandbox Windows invocation is blocked by socket policy.

| Work item | Status | Evidence / next step |
| --- | --- | --- |
| Planning documents | Complete | `plan.md`, `TEST_PLAN.md`; current foundation evidence below |
| Local context and language-rule draft | Complete | `mubeen.md`, `docs/language_rules.md`, specification section 6; finalized under user delegation |
| M0 core | Implemented and tested | Grammar, package, shared contracts, architecture, test map; 29/29 unittest tests pass |
| M0 environment | Partial | MARS 4.5, Streamlit 1.51.0, and pytest 8.3.5 verified; full pytest 556/556 passes with actual MARS/native SPIM; actual QtSPIM remains pending |
| M1 lexer | Complete | 34 lexer unit + 10 CLI integration tests pass, plus all 29 foundation tests |
| M2 parser | Complete | 39 parser unit + 13 parser CLI tests pass; M2 suite 125/125 |
| M3 semantics/front end | Complete | 49 semantic unit + 18 integration tests pass; M3 suite 192/192 |
| M4 TAC generation | Structural and VM corpus gates passed | Operator/order/control-flow execution has independent expected results |
| M5 local optimization | Structural and VM corpus gates passed | Original/optimized executions match independent outcomes, including errors/input use |
| M6 VM checkpoint | Passed | 31 unit + 40 end-to-end + 23 integration tests; full suite 392/392 |
| M6 MARS checkpoint | Passed | MIPS backend, target runtime, six-phase exports, actual original/optimized MARS runs |
| M6 QtSPIM compatibility | Pending | Simulator unavailable; no actual compatibility claim |
| M7 dashboard | Automated gate passed | Original dashboard checkpoint 491/491; user confirmed browser appearance |
| Post-review diagnostics | Passed | 27 new regression methods; full pytest 518/518, including 22 Streamlit interactions |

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

### M4 evidence — 2026-11-06

- Snapshot: current TAC schema/lowerer/validator/formatters, phase-4 pipeline/CLI, saved expected TAC artifacts, and tests; not yet committed. Python 3.12.3.
- `PYTHONPATH=src python3 -m unittest tests.unit.test_icg_tac tests.integration.test_tac_cli -q`: 56 passed (44 unit/validator, 12 integration).
- `PYTHONPATH=src python3 -m unittest discover -s tests -q`: 248 passed, 0 failed/skipped.
- Includes data-dependency/order assertions for pre/post and compound operators, captured binary/argument values, array-index single evaluation/check placement, explicit widening, branch/loop/call structure, recursion/frame metadata, typed globals, minimum integer, and source mappings.
- Validator mutation tests reject unresolved/duplicate labels, type mismatches, unknown/foreign storage, argument protocol errors, missing initializers, and path-dependent temporary use before definition.
- Independent saved text/quadruple fixtures and all CLI failure boundaries pass. Execution values, VM safety checks, and original/optimized equivalence are explicitly pending M6; no execution results are inferred from structural tests.
- Built wheel under `/tmp/mini-c-m4-wheels`; installed checks are recorded in `TEST_PLAN.md`. pytest and simulator setup remain open. No specification feature changes in M4.

### M5 evidence — 2026-11-06

- Snapshot: current optimizer, five-phase pipeline/CLI, before/after exporters, saved optimized fixtures, and tests; not yet committed. Python 3.12.3.
- `PYTHONPATH=src python3 -m unittest tests.unit.test_optimizer tests.integration.test_optimizer_cli -q`: 50 passed (37 unit, 13 integration).
- `PYTHONPATH=src python3 -m unittest discover -s tests -q`: 298 passed, 0 failed/skipped.
- Rule/refusal coverage includes typed folding, integer identities/strength reduction, reassignment, calls/globals, labels/loop headers, mutable merge temporaries, reachable traps/effects, float signed zero/specials, liveness, unreachable code, stable provenance, and fixed-point determinism.
- Seeded subcases validate 80 integer folds against independent mathematical wrapping and 35 bounded programs with control/memory/I/O effects against IR validation. These are not VM equivalence runs and are not counted as separate tests.
- Independent optimized text/quadruple fixtures and five-stage failure boundaries pass. The original TAC is preserved for M6 execution comparison; no runtime-equivalence gate is marked complete.
- Built updated wheel under `/tmp/mini-c-m5-wheels`; installed checks are recorded in `TEST_PLAN.md`. Pytest and simulators remain unverified. No specification changes in M5.

### M6 VM evidence — 2026-11-06

- Snapshot: current VM, runner/comparison APIs, run/compare CLI, independent runtime fixtures/examples, and tests; not yet committed. Python 3.12.3.
- `PYTHONPATH=src python3 -m unittest tests.unit.test_tac_vm tests.e2e.test_execution tests.integration.test_runner_cli -q`: 94 passed (31 unit, 40 end-to-end, 23 integration).
- `PYTHONPATH=src python3 -m unittest discover -s tests -q`: 392 passed, 0 failed/skipped. Subsequent targeted end-to-end run includes additional dynamic float/division and many-parameter subcases.
- Independent expected cases cover operator evaluation order, all scalar output, arrays/default initialization, shadowing, calls/returns, nested arguments, mutual/deep recursion, local-array isolation, input validation/consumption, and exact runtime diagnostics. All existing demo programs have independent stdout/return/input expectations for original and optimized TAC.
- Seeded runtime subcases: 53 input pairs for an independently modelled wrapping integer function, plus 35 effectful programs with independent scalar/array/input/output state models. Original and optimized executions match expectations; shared VM comparison is not the only oracle.
- Runtime safety tests include 1,200 finite recursive levels, call/step/memory/output/input limits, memory reclamation, cancellation/live-output hooks, and defensive array checks. Limited comparisons are inconclusive, not equivalence successes.
- Built VM checkpoint wheel under `/tmp/mini-c-m6-vm-wheels`; installed checks are recorded in `TEST_PLAN.md`. M6 stays open for MIPS/target validation. No specifications or original feature scope changed.

### M6 MIPS/MARS evidence — 2026-11-06

- Replaced the target placeholder with validated TAC-to-MIPS emission, deterministic
  frame/global allocation, integer/binary32 operations, typed calls/returns,
  explicit delay slots, source maps, and assembly/JSON exports.
- Added standalone input parsing, bounds/zero checks, source diagnostics, and
  target stack/input limits. Added six-phase `compile_mips`, `mips` export CLI,
  and bounded external `mars` execution with structured completion reports.
- MARS 4.5 runs through Java headlessly. Real tests exercise both TAC variants,
  all demos, recursive local arrays, 20 live arguments, side-effect ordering,
  float subnormals/NaNs/infinities/signed zero, integer limits, malformed/range/EOF
  input, CR/LF/CRLF, large offsets, buffer boundaries, and resource failures.
- Commands and simulator settings are documented in `docs/mips.md`; JARs stay
  outside the repository. MARS results do not imply QtSPIM acceptance.
- Specifications and AGENTS.md are unchanged. No commit/push performed by Codex.

- Final full source run: **440/440 passed, 0 failures/skips** (97.331 seconds)
  with real MARS enabled. Wheel build/reinstallation and separate installed
  six-phase API, assembly/original/JSON export, MARS success, and exact runtime
  failure checks passed. Git whitespace/ignore/tracking audit passed.

### M7 dashboard implementation — 2026-11-06

- User selected Streamlit after discussing React tradeoffs. Added optional UI
  dependency, localhost launcher, six phase tabs, source/examples/uploads,
  runtime input/limits, Run/Compare/Stop, and individual/ZIP artifact exports.
- State and worker logic remains independent of Streamlit. Actual VM workers
  support live output, cooperative cancellation, separate sessions, and
  source/input/settings invalidation. Syntax snapshots retain original ASTs.
- 27 dashboard unit/state/export tests and four launcher tests pass. Twenty
  actual Streamlit AppTest methods pass after Mubeen installed Streamlit 1.51.0
  and pytest 8.3.5 into WSL. Local HTTP smoke check is blocked by socket policy.
- Existing runner API gained optional comparison cancellation; its 23 existing
  integration checks pass. Compiler/specification behavior is unchanged.
- Usage, limits, expected demo outputs, and manual browser checks are documented
  in `docs/dashboard.md`. Do not claim skipped UI tests passed.

- Final M7 validation: `MARS_JAR=/absolute/path/to/Mars4_5.jar PYTHONPATH=src
  .venv/bin/python -m pytest -q` passed **491/491**, no failures/skips, in
  123.06 seconds. This closes the previously unavailable pytest-runner check.
- Rebuilt and installed `/tmp/mini-c-m7-wheels/mini_c_compiler-0.1.0-py3-none-any.whl`.
  Separate installed-package AppTest passed six-phase compilation, Run, Compare,
  ZIP/assembly export, and failed-source invalidation. Installed launcher help
  and existing runtime CLI also passed.
- `git diff --check` and ignore/tracking audit pass. New project files, including
  `.streamlit/config.toml`, are not ignored. `mubeen.md` remains ignored.
  No specifications/AGENTS changes or commits/pushes performed by Codex.
- M7 automated gate is complete; M8 browser/manual acceptance and actual QtSPIM
  compatibility remain open. The socket restriction prevents claiming HTTP or
  browser visual validation in this environment.

### Browser-review follow-up: contextual diagnostics — 2026-11-06

- Mubeen reported pushing M7, opening/reviewing the dashboard, and liking its
  appearance. He found misleading expected-semicolon messages after removing
  `(` or misspelling a keyword. This confirms user-side browser/appearance
  review, not all upload/download or final acceptance checks.
- Reproduced missing opening parentheses in main/built-in calls and misspelled
  return/type/control keywords. Added context-sensitive delimiter messages and
  deterministic conservative spelling hints, including unresolved built-ins and
  boolean literals. No automatic correction, new reserved words, or grammar
  acceptance changes. Existing genuine-semicolon/error fixtures are retained.
- Added 23 unit, two CLI, and two actual Streamlit regression methods. Targeted
  parser/semantic/diagnostic run: 111 passed. Diagnostic/CLI/UI run: 60 passed.
  Full 518-method source run and updated wheel checks are in progress.
- Specifications and AGENTS.md unchanged; M8/viva and actual QtSPIM follow-up
  remain open. Normal browser review found this fix before final acceptance.

- Final diagnostic follow-up: full pytest **518/518 passed**, no failures/skips,
  in 124.57 seconds. Updated wheel installed and separate installed CLI/AppTest
  checks pass exact improved messages, positions, failure guards, and normal
  execution. Restart a running dashboard to load refreshed modules.
- Whitespace/ignore/tracking checks pass; personal context remains ignored,
  specifications/AGENTS unchanged, no commit/push performed by Codex.

### M8 engineering handover — 2026-11-06

- Mubeen reported the diagnostic checkpoint pushed. Prepared
  `docs/viva_guide.md`, `docs/acceptance_checklist.md`, and
  `docs/qtspim_validation.md`; M8 final acceptance is not yet complete.
- Added a readable viva fixture with independent expected output/main result,
  a verified 20-file artifact/ZIP exporter, and tested dependency constraints.
  Added six acceptance/export/actual UI/MARS methods; targeted run 6/6 passed.
- Created a fresh isolated venv under `/tmp/mini-c-clean-acceptance`, installed
  39 original dependency wheels recovered from local pip cache without changing
  their archive contents, and installed the rebuilt compiler wheel. `pip check`
  passes. Full source suite: **524/524**, 0 failures/skips (117.67 s).
- Exact walkthrough figures are checked against actual artifacts: 150 tokens,
  75 original/70 optimized TAC instructions, 19 optimization changes, frame
  local areas 32/144 bytes, optimized input-4 return 51/stdout fixture.
- User explicitly has not checked source upload and browser individual/ZIP
  downloads yet. QtSPIM installation is observed at its Windows default x86
  path, but invocation fails on WSL socket permissions; user-side actual run
  evidence remains pending. No target compatibility pass is inferred.
- Specifications and AGENTS.md are unchanged; generated artifacts, dependency
  wheels, clean venv, and private context stay outside Git. No commit/push by Codex.

### Native SPIM automation and portability fix — 2026-11-06

- User installed command-line SPIM in WSL after Windows QtSPIM execution was
  blocked by sandbox socket policy. Verified SPIM 8.0, Ubuntu `8.0+dfsg-7`.
- The viva target runs in SPIM. Real tests exposed fixed `%.8f` syscall-2
  formatting that printed the smallest binary32 subnormal as zero. Fixed by
  exact widening to double solely for syscall-3 output; source types, arithmetic,
  storage, and accepted language remain binary32/unchanged.
- Added bounded `run_spim`, generic result with compatible MARS alias, and
  `mini-c spim` source/input/original/text/JSON controls. Strict startup/report/
  stderr checks prevent false passes; SPIM uses timeout, not a fake step budget.
- Shared the independent target corpus between distinct MARS and SPIM drivers.
  Added 19 real SPIM methods plus eight unit/five CLI checks. Targeted 73 checks
  passed, including actual updated MARS and SPIM; total source methods now 556.
- Refreshed viva/QtSPIM generated assembly and documented setup/limits/float
  display. Actual Windows QtSPIM GUI and browser file checks remain open.
  Specifications/AGENTS unchanged; no commit/push by Codex.

- Full source verification in the isolated acceptance venv passed **556/556**,
  0 failures/skips, in 122.84 s. Updated generated bundles use the corrected
  numeric output path. Actual QtSPIM and browser file checks remain pending;
  no M8 final sign-off is inferred from native SPIM results.

- Rebuilt `/tmp/mini-c-spim-wheels/mini_c_compiler-0.1.0-py3-none-any.whl`
  and reinstalled it into both development and isolated acceptance venvs.
  Separate installed checks verified byte-identical current modules, native
  CLI execution outside repository cwd, viva return/input results, exact
  subnormal/zero/0.1 float round-trips in real SPIM and MARS, saved runtime
  diagnostics, the compatible MARS result alias, and unchanged VM output.
- Whitespace and Git ignore/tracking audits pass. No required new files are
  ignored; generated assembly and personal context remain excluded. No
  specifications/AGENTS edits, commits, or pushes were performed by Codex.
