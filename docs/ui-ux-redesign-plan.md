# Mini-C Compiler — Flagship UI/UX Redesign Plan

This document tracks the seven-step roadmap to elevate the Mini-C Compiler React dashboard from its baseline prototype into a flagship, ready-to-deploy developer workbench. Each step is implemented and verified one at a time while preserving all Python compiler APIs, phase outputs, and out-of-scope boundaries.

## Progress Tracker

- [x] **Step 1** — Design System, Dual Theme Architecture & Frontend Modularization *(completed)*
- [x] **Step 2** — Unified Navigation Shell & Interactive Pipeline Rail *(completed)*
- [x] **Step 3** — Flagship Code Editor & Resizable Workbench *(completed)*
- [x] **Step 4** — Premium Phase Inspectors (Phases 1–6) *(completed)*
- [x] **Step 5** — Flagship Execution Console & Comparison View *(completed)*
- [x] **Step 6** — Power-User Ergonomics, Command Palette & Micro-Interactions *(completed)*
- [x] **Step 7** — Performance, Accessibility & End-to-End Verification *(completed)*

---

## Core Design Principles

1. **Precision Developer Craft:** Inspired by Linear, Compiler Explorer (Godbolt), and Vercel Geist—clean surface hierarchy, sharp tabular typography, hairline borders, calibrated elevation, and disciplined use of accent color.
2. **Dual-Theme Parity:** First-class **Light Studio** and **Precision Dark IDE** themes with WCAG AA/AAA contrast, synchronized CodeMirror 6 highlighting, theme-aware SVG graphs, and zero theme flash on load.
3. **Zero Context-Switching Friction:** Keep editing, compiling, inspecting, and running tightly connected without losing user state or forcing unnecessary round-trips.
4. **Compiler-Native Honesty:** Surface the real compiler artifacts (exact diagnostic column spans, lexical scope parent trees, structured TAC optimization diffs, live VM stdout/return values) without inventing fake metrics or violating documented project scope boundaries.
5. **Accessible & Motion-Respectful:** Full keyboard navigation, visible focus rings, screen-reader landmarks, and strict `prefers-reduced-motion` compliance.

---

## Step 1 — Design System, Dual Theme Architecture & Frontend Modularization

**Objective:** Build the visual foundation, dual theme engine, motion/elevation tokens, and clean modular file architecture.

### Deliverables
- **Theme Engine (`frontend/src/theme.js` + `frontend/index.html`):**
  - Support `light` and `dark` themes with `localStorage` persistence (`mini-c-theme`) and automatic `prefers-color-scheme` detection on first visit.
  - Pre-paint inline bootstrap script in `frontend/index.html` to set `data-theme` on `<html>` before first paint (eliminates theme flash).
  - Live synchronization of `<meta name="theme-color">` and `color-scheme` CSS property.
  - Header theme toggle button (`Sun` / `Moon`) with crisp tooltip and accessible label.
- **Flagship Design Tokens (`frontend/src/styles/tokens.css`):**
  - Layered surface tokens (`--canvas`, `--surface`, `--surface-elevated`, `--surface-subtle`, `--gutter`, `--popover`), hairline & emphasis borders, specular inner highlights, and subtle shadow elevation tiers (`--shadow-xs`, `--shadow-sm`, `--shadow-md`, `--shadow-lg`).
  - Calibrated semantic palettes (primary blue/indigo, emerald success, crimson error, amber warning, violet accents) tuned independently for Light Studio and Precision Dark IDE contrast.
  - Consistent radius scale (`--radius-sm: 6px`, `--radius-md: 10px`, `--radius-lg: 14px`), spacing tokens, typography tokens (`Inter` + `JetBrains Mono`, tighter heading tracking, tabular numerals), and restrained motion tokens (`--ease-out`, `--duration-fast`, `--duration-normal`) with `@media (prefers-reduced-motion: reduce)` override.
  - Synchronized CodeMirror 6 editor styling, syntax colors (keywords, types, numbers/booleans, strings/chars, comments, operators, invalid tokens), cursor/selection, active-line tint, and SVG graph palettes across both themes.
- **Modular Stylesheets (`frontend/src/styles/`):**
  - Split monolithic `frontend/src/styles.css` into clean architectural layers:
    - `frontend/src/styles/tokens.css` — Light & Dark design tokens, typography, elevation, motion.
    - `frontend/src/styles/base.css` — Reset, typography defaults, selection, custom scrollbars, focus states.
    - `frontend/src/styles/layout.css` — Shell, header, pipeline rail, split grids, responsive breakpoints.
    - `frontend/src/styles/components.css` — Buttons, segments, panels, tables, notices, dialogs, disclosures, inputs, pills.
    - `frontend/src/styles/views.css` — Editor, tokens, AST graph/outline, semantics, TAC/CFG, MIPS, execution terminal, docs.
  - Entry `frontend/src/styles.css` imports the layered modules in strict cascade order.
- **Modular View Architecture (`frontend/src/views/`):**
  - Split `frontend/src/Inspectors.jsx` into focused modules:
    - `frontend/src/views/shared.jsx` — Shared helpers (`valueText`, `ArtifactCode`, `instructionIndex`).
    - `frontend/src/views/TokensView.jsx` — `TokenChips` and `TokensView`.
    - `frontend/src/views/SemanticsView.jsx` — `SymbolTable` and `SemanticsView`.
    - `frontend/src/views/TacView.jsx` — `ControlFlow` and `TacView`.
    - `frontend/src/views/MipsView.jsx` — `MipsView`.
  - Keep `frontend/src/Inspectors.jsx` as a clean barrel re-export so existing imports stay spotless.

---

## Step 2 — Unified Navigation Shell & Interactive Pipeline Rail

**Objective:** Eliminate duplicated navigation, clarify primary vs. stage navigation, and upgrade the header chrome and artifacts menu.

### Deliverables
- **Single-Source Top Bar (`frontend/src/App.jsx`):**
  - Clean brand mark, example/file picker pill with status metadata, focused top-level views (`Workspace`, `Workbench`, `Execution`, `Diagnostics`, `Docs`) with zero overlap against the pipeline rail.
  - Clear utility cluster: Command Palette trigger placeholder/button, Theme toggle, Settings, and primary **Compile `⌘B`** CTA.
- **Connected 6-Phase Pipeline Stepper:**
  - `1 Tokens → 2 AST → 3 Semantics → 4 TAC → 5 Optimize → 6 MIPS` connected by subtle stage connectors, crisp status iconography (passed/failed/not-reached/compiling shimmer), and active indicator.
  - Predictable **Console** action (never silently morphing between Run and Console).
- **Accessible Grouped Artifacts Popover:**
  - Replace native `<details>` with a focus-managed popover that closes on click-outside and `Escape`, grouping downloadable artifacts by phase (Source, Front-End, IR & Optimization, MIPS) with a prominent **Download All (.zip)** CTA.

---

## Step 3 — Flagship Code Editor & Resizable Workbench

**Objective:** Deliver an IDE-grade editing and compile-run loop with exact diagnostic spans and resizable split panes.

### Deliverables
- **CodeMirror 6 Ergonomics (`frontend/src/WorkspaceView.jsx`):**
  - Exact column-span diagnostic squiggles (`span.start.column` → `span.end.column`), red gutter markers, and inline diagnostic callout.
  - Rich Mini-C highlighting (built-ins `input`/`print`, operators, bracket matching, indent guides).
  - Drag-and-drop `.c` / `.mc` / `.txt` file upload directly onto the editor canvas with an animated drop overlay.
  - Refined editor status footer (`UTF-8`, `Ln/Col`, document size meter vs. 128 KiB, compile state badge).
- **Resizable Split Panes & Self-Sufficient Workbench:**
  - Pointer-draggable split divider (double-click to reset, persisted width) across Workspace and Workbench modes.
  - Make **TAC Mode (`Optimized` / `Original`)** directly toggleable on the Workspace rail.
  - Keep **Program Input (`stdin`)** accessible inside Workbench mode and add an optional collapsible mini-output drawer so users can run without losing editor context.

---

## Step 4 — Premium Phase Inspectors (Phases 1–6)

**Objective:** Upgrade each of the six compiler phase views into a showcase interactive inspector.

### Deliverables
- **Phase 1 — Tokens (`TokensView.jsx`):** Proportional category distribution bar, keyboard arrow navigation (`←`/`→`), sticky sortable table headers, and inline source-line preview inside the Token Inspector.
- **Phase 2 — Syntax Tree / AST (`AstView.jsx`):** Compact subtree layout, mouse-wheel zoom toward cursor, double-click to focus, direct on-canvas subtree expand/collapse with `+N` badges, interactive viewport minimap, parent breadcrumb trail + source snippet in Node Inspector, and theme-accurate color SVG export.
- **Phase 3 — Semantics (`SemanticsView.jsx`):** Hierarchical Lexical Scope Tree using `build.scopes[].parent_id`, syntax-colored type signatures, and first-class Annotated Typed AST tab with inline type badges.
- **Phase 4 & 5 — TAC & Optimization (`TacView.jsx`):** Synchronized side-by-side diff view with diff gutters, formatted human-readable Before → After TAC instruction diff cards (replacing raw JSON dumps, with optional Raw JSON disclosure), and a layered CFG with color-coded `true`/`false`/`jump`/loop edges and zoom controls.
- **Phase 6 — MIPS Assembly (`MipsView.jsx`):** Full MIPS32 syntax highlighting (opcodes, directives, labels, registers, immediates, comments), **interactive click-to-highlight register tracking** across the listing, section/function jump bar, and in-assembly search (strictly preserving scope boundaries—no out-of-scope frame layout cards).

---

## Step 5 — Flagship Execution Console & Comparison View

**Objective:** Make running, iterating on inputs, comparing TAC variants, and diagnosing runtime errors effortless.

### Deliverables
- **Inline Editable Stdin in Execution (`ExecutionView.jsx`):** Collapsible Standard Input panel directly in Execution view so users can tweak stdin and re-run without leaving the terminal.
- **Studio Terminal Surface:** Status beacon, typed return-value badge, Copy Output button, live streaming cursor while running, and crisp empty/stopped/limit states.
- **Comparison Upgrade:** Prominent verdict banner, aligned twin terminals with inline diff highlighting if outputs ever diverge, and quick navigation to Optimization diff.
- **Runtime Error Forensics:** Focused source-context card with monospaced column caret (`^`), clearly separated retained stdout, and one-click `Jump to source`.

---

## Step 6 — Power-User Ergonomics, Command Palette & Micro-Interactions

**Objective:** Add flagship keyboard-first navigation, feedback, and responsive polish.

### Deliverables
- **Command Palette (`⌘K` / `Ctrl+K`):** Fuzzy search over phases, examples, actions (Compile, Run, Compare, Toggle Theme, Settings, Download ZIP, Clear Console).
- **Keyboard Shortcuts & Cheat Sheet (`?`):** `⌘B` Compile, `⌘↵` Run, `⌘⇧↵` Compare, `⌘K` Palette, `Esc` dismiss.
- **Toast Notification System:** Subtle non-blocking toasts for copy, upload, compile, and download confirmations.
- **Responsive Mobile Drawer:** Slide-over mobile navigation, touch-safe `44px` controls, and zero overflow down to `360px`.

---

## Step 7 — Performance, Accessibility & End-to-End Verification

**Objective:** Harden for production deployment with full automated and visual proof.

### Deliverables
- **Performance:** Route-level lazy loading for heavy visualizers, memoized transformations, and verified Vite chunk budgets.
- **Accessibility Audit:** WCAG AA/AAA contrast check in both themes, keyboard-only navigation pass, focus trapping in dialogs/palette, ARIA live regions, and `prefers-reduced-motion` verification.
- **Verification Gate:** Production `npm run build --prefix frontend`, full Python test suite (`pytest`), and updated/expanded Playwright E2E suite (`frontend/tests/dashboard.spec.js`) covering both themes, all phases, interactive visualizations, and desktop/mobile screenshots.

---

## Final Verification Record

- **Production Bundle (`npm run build --prefix frontend`):** Passed cleanly in 4.60s with zero warnings. Initial app entry chunk reduced from `124.33 kB` to `85.69 kB` (`27.61 kB` gzipped) via lazy-loaded route chunks (`AstView`, `TacView`, `MipsView`, `ExecutionView`).
- **Python Test Suite (`unittest discover -s tests -q`):** `534` tests discovered — `494` passed, `0` failed (`40` skipped because optional external MARS/SPIM simulators were not configured in the Windows run).
- **Playwright Browser Suite (`npm test --prefix frontend`):** `15/15` passed in `17.1s`, covering all original compiler/upload/download/limit contracts plus Light/Dark theme persistence, Command Palette (`Ctrl+K`), MIPS register tracking, Keyboard Shortcuts modal, in-place Output drawer, inline Execution stdin editing, and the slide-over mobile drawer with zero overflow at `360px`.

