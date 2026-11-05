# Mubeen — Project Context

## Purpose and maintenance

This file preserves Mubeen's local project context for future Codex sessions. Read it alongside `AGENTS.md`, `SPECIFICATIONS.md`, `plan.md`, and `TEST_PLAN.md` before continuing work. Update it whenever an agreed decision, milestone, blocker, or next action changes. Keep it concise; detailed requirements belong in the specifications and design documents.

Record confirmed facts separately from recommendations. Record direct approvals and decisions made under explicit user delegation, including their authority and rationale. Do not store credentials or authentication details here. This is a repository file and may be committed; “local context” does not imply it is private or automatically loaded by Codex.

## Confirmed context

- Owner: Mubeen. Partner: Ashar.
- Course: Compiler Construction Lab; semester project.
- Project title: **Mini C Compiler with Complete Compilation Phases**.
- The team intends to use Codex for implementation and testing rather than manually writing the code.
- Priorities: complete specified phases, extensive testing, understandable architecture, inspectable outputs, and viva preparation.
- Repository URL supplied by Mubeen: `https://github.com/mubeen200/mini-c-compiler.git`.
- Mubeen reported initializing Git. A clean Git status was observed during this task; remote push status was not checked.
- Mubeen authorized Codex to settle missing specification details and add them to `SPECIFICATIONS.md`, choosing manageable rules that can work end to end. Removing original required features or unrelated future scope expansion still needs permission.
- Mubeen requested this context file and ongoing maintenance of it.
- Commit preference: when a checkpoint is ready, supply a commit message; Mubeen will understand and commit manually. Do not commit or push on his behalf without authorization.

## Documents and current state

| Document | Role |
| --- | --- |
| `SPECIFICATIONS.md` | Approved feature scope and required deliverables |
| `plan.md` | Milestones, checkboxes, dependencies, work log |
| `TEST_PLAN.md` | Phase tests and acceptance gates |
| `docs/language_rules.md` | Accepted language contract revision 1; incorporated into specification section 6 |

M0 core foundation is implemented: grammar, package skeleton, shared source/token/diagnostic types, concrete AST, scoped symbols, typed TAC contracts, numeric primitives, and 29 tests. All 29 pass under unittest against both source and an installed wheel. No compilation phase or runtime/UI is implemented. M0 remains open only for selected tooling/environment checks: pytest installation and simulator versions/settings are unverified.

## Accepted decisions under user delegation

- Python, pytest, Streamlit, and MARS as the primary simulator; retain QtSPIM compatibility as required by the specification.
- Deterministic evaluation order, zero initialization, bounds checks, widening-only conversions, int32 wrapping, and binary32 floats; details in `docs/language_rules.md`.
- Integer-returning `input()`, scalar `print(expr)`, no string values or array parameters in the initial language contract.
- Fixed literal-size arrays, scalar parameters, one declarator per declaration, and documented allocation limits.
- Python 3.12.3 is available as `python3`; system `python` is unavailable. `.venv/` exists and the foundation wheel is installed there. System setuptools 68.1.2 built the wheel without downloads. pytest 8.3.5 is pinned but could not be obtained by pip. Java is available; MARS/QtSPIM versions are unverified.
- The owner/Ashar review-role assignment is still open; it does not block the language contract.

## Next action

Start M1 lexer implementation using `docs/grammar.md` and the shared contracts. Resolve pytest installation when package access is available; standard-library unittest runs the same foundation suite now. Verify simulator setup before MIPS integration. No further language-approval round is needed for revision 1.

## Session log

- Planning completed: `plan.md` and `TEST_PLAN.md` created.
- Previous task: created context and the language-rule draft.
- Latest task: Mubeen delegated missing scope choices to Codex. Finalized contract revision 1, added specification section 6, and aligned context/plans. No compiler implementation or tests executed. `AGENTS.md` remains unchanged.

- 2026-11-06: implemented M0 core foundation; 29/29 unittest tests pass from source and installed wheel; package build/install and CLI help/version pass. pytest installation unsuccessful; simulator validation not performed. Recorded manual-commit preference. Next implementation: M1 lexer.
