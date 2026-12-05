# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- Primary: Mubeen and Ashar, the two students who built the compiler. They use the dashboard to develop and debug Mini-C programs, and above all to demonstrate every compilation phase live during the Compiler Construction Lab viva (oral exam), shown on Mubeen's laptop screen (not a projector), probably in the light theme.
- Secondary: the course examiner/instructor, who watches the demo, asks "show me the parse tree / the TAC / what this optimization did", and judges whether each phase is real and understood.

## Product Purpose

A Mini-C compiler workbench that makes all six compilation phases inspectable from one window: lexical tokens, AST, semantic analysis (scopes, symbols, types), three-address code, optimization, and MIPS32 code generation, plus a TAC virtual machine that runs the program with stdin and compares original vs optimized behaviour. Success means a student can type or load a program, compile it, and walk an examiner through each phase's real output in seconds without the tool getting in the way.

## Positioning

Unlike a generic online compiler or Compiler Explorer, every phase of this specific Mini-C pipeline is first-class and linked: a diagnostic in one phase jumps to the exact source line, tokens map back to source, TAC transformations show the rule that produced them, and the VM proves the optimized program behaves identically to the original.

## Operating Context

- Served locally by `python -m mini_c dashboard` (default http://127.0.0.1:8501); the React frontend is a static bundle under `src/mini_c/dashboard_static/`.
- Used on a laptop during development and shown on the same laptop screen during the viva, with the examiner looking on beside the presenter; light theme is the likely viva theme, dark is fully supported.
- Demo material lives in `examples/` (notably `examples/viva_demo.c`) and `docs/viva_guide.md`.
- Artifacts (tokens, AST, TAC, MIPS `.asm`, bundle ZIP) are downloaded and run in MARS 4.5 / SPIM.

## Capabilities and Constraints

- The Python compiler core in `src/mini_c/` is out of scope for UI work.
- Out of scope: a MIPS frame-layout card, a "TAC instructions executed" metric, a "Download comparison report" button.
- 15 Playwright end-to-end tests in `frontend/tests/dashboard.spec.js` define required accessible names and behaviours; raw program stdout must stay alone inside `<pre aria-label="Program output">`.
- Stack: React 19 + Vite 7 + CodeMirror 6 + lucide-react.

## Brand Commitments

- Name: "Mini-C Compiler". Credit: Mubeen & Ashar, Compiler Construction Lab.
- No logo or brand assets exist beyond the app's own mark.

## Evidence on Hand

- Real example programs in `examples/`; real compiler output generated live. No users, testimonials or benchmarks exist and none may be invented.

## Product Principles

1. The compiler's real output is the hero; chrome stays out of its way.
2. Every phase is one keystroke away and tells the truth about its state (passed, failed, not reached, stale).
3. Errors point at the exact source location and say how to recover.
4. Demo-safe: nothing the presenter does by accident should destroy work or blank the screen.
5. Legible to an examiner looking on beside the presenter at a laptop screen.

## Accessibility & Inclusion

WCAG 2.1 AA contrast in both themes; full keyboard operation; visible focus; reduced-motion respected.
