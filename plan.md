# Mini C Compiler Implementation Plan

## Purpose and source of truth

Build **Mini C Compiler with Complete Compilation Phases** for the Compiler Construction Lab semester project. The team consists of the project owner and Ashar; Codex performs implementation and testing, while the team reviews decisions, demonstrations, and viva explanations.

`SPECIFICATIONS.md` defines the approved scope. Do not modify it or add/remove features without the project owner's permission. This plan orders that scope into deliverable milestones. Its directory layout and tooling choices are proposals until established in milestone M0. The specification's implementation instructions begin when implementation is requested; this task only creates planning documents.

## Current status and tracking rules

- [x] Read the specification and repository guidelines.
- [x] Create implementation and phase-by-phase testing plans.
- [ ] M0: Resolve contracts and language decisions; establish project skeleton.
- [ ] M1–M3: Complete front-end phases.
- [ ] M4–M6: Complete back-end phases and execution.
- [ ] M7: Integrate dashboard and demonstration workflow.
- [ ] M8: Complete acceptance testing and handover.

No compiler implementation or tests currently exist. An unchecked item is pending, not partially complete. Check an item only after its deliverable exists and its corresponding `TEST_PLAN.md` gate passes. Record commands, results, and remaining limitations in the work log below. If blocked, record the blocker and continue only independent work. Do not claim unavailable simulator checks passed.

## Responsibilities and proposed organization

The specification's Developer 1 owns front-end modules; Developer 2 owns back-end and UI modules. Assignment of these roles to the owner and Ashar remains open. Codex implements either workstream on request; the split establishes review ownership and module boundaries, not a requirement for manual coding or autonomous parallel agents.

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

Use one definition for each shared type; avoid duplicate AST or symbol classes and circular imports. Keep generated artifacts in an ignored output directory. Proposed tooling: Python, `pytest`, and an installable package with documented CLI commands; choose the dashboard library during M0.

## M0 — Decisions, grammar, and shared foundation

- [ ] Confirm Python version, dependency management, UI library, and supported MIPS simulator/version. Clarify whether compatibility must be demonstrated on both MARS and QtSPIM.
- [ ] Record language rules with owner approval wherever they settle material ambiguity: numeric widths and overflow; float representation and conversions; character escapes; boolean literals and conditions; integer division/remainder; evaluation order and logical short-circuiting.
- [ ] Decide array sizes, initialization, bounds behavior, array parameters, global initializers, and uninitialized-variable behavior. Do not silently introduce array features beyond the specification.
- [ ] Define function visibility/forward calls, allowed `main` signature, return-path rules, and exact `print(expr)`/`input()` typing and behavior. Strings are mentioned in lexical diagnostics but not as a supported type: clarify accepted literals without adding a string type implicitly.
- [ ] Define how preprocessor lines are ignored while retaining source locations. Confirm handling of omitted `for` clauses and unary `+`/`-` in the grammar.
- [ ] Write the explicit CFG and precedence/associativity table, including assignment, compound assignment, prefix/postfix operators, calls, and indexing.
- [ ] Create the directory skeleton, package setup, README commands, and test harness.
- [ ] Implement shared tokens, source locations, diagnostics, AST hierarchy, scoped symbols, and phase-result contracts. Define typed TAC operations, calls, arrays, conversions, and serialization before back-end implementation.
- [ ] Document target sizes/alignment and the distinction between semantic storage metadata and final stack layout. Validate contracts and exports with foundation tests.

**Exit gate:** language decisions are recorded, contracts have tests, and the empty project can run its documented checks. Do not treat the examples in this plan as already installed commands.

## M1 — Lexical analysis

- [ ] Implement keywords, identifiers, literals, punctuation, and longest-match operators.
- [ ] Handle whitespace, comments, ignored directives, and exact line/column tracking.
- [ ] Reject malformed numbers, identifiers, literals, and unterminated comments with structured lexical diagnostics.
- [ ] Export the specified token table and pass the lexical test gate.

## M2 — Syntax analysis

- [ ] Implement the approved grammar using recursive descent with explicit expression precedence.
- [ ] Parse declarations, arrays, functions, blocks, all required control flow, returns, calls, assignments, and pre/post increment/decrement.
- [ ] Produce AST JSON and an indented tree or DOT representation.
- [ ] Provide expected/found syntax diagnostics and pass the parser gate.

## M3 — Semantic analysis

- [ ] Build global, function, and block scopes with stable symbol identities.
- [ ] Check declarations, types, modifiable l-values, array use, calls, arguments, and returns according to approved rules.
- [ ] Support recursion and validate the entry point.
- [ ] Export the annotated AST and complete symbol table, including storage metadata.
- [ ] Stop invalid programs before lowering; pass the semantic and front-end integration gates.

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

**Next:** start M0 by resolving language decisions, then implement the grammar, skeleton, and shared structures. No scope changes are proposed as approved changes here; the specified feature set is substantial, particularly float support across both execution engines, so avoid optional extensions.

| Work item | Status | Evidence / next step |
| --- | --- | --- |
| Planning documents | Complete | `plan.md`, `TEST_PLAN.md`; implementation pending |
| M0 | Pending | Resolve documented decisions with the owner |
