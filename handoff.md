# Session Handoff — Mini-C Compiler Workbench

Use this file to resume work in **Claude Code** with full project, architecture, environment, and workflow context.

> **Note on Git:** Like `mubeen.md`, treat `handoff.md` as a local migration file and do not stage or commit it unless Mubeen explicitly asks.

---

## 1. Project Snapshot

- **Project:** **Mini C Compiler with Complete Compilation Phases** (university Compiler Construction Lab semester project by **Mubeen & Ashar**).
- **Repository:** `D:\mubeen\mini C compiler` (`https://github.com/mubeen200/mini-c-compiler.git`).
- **Architecture:**
  - **Compiler Core & API (`src/mini_c/`):** Pure Python 3.12+ (`mini-c-compiler` v0.1.0, zero third-party runtime dependencies). Implements all six compilation phases (Lexer, Parser/AST, Semantic Analyzer, Typed TAC + Validator, Local Optimizer, MIPS32 Codegen), a built-in TAC VM (`tac_vm.py`), MARS 4.5 & native SPIM 8.0 adapters (`mips_simulator.py`), CLI (`mini-c`), and same-origin HTTP server (`dashboard_server.py`).
  - **Frontend (`frontend/`):** React 19 + Vite 7 + CodeMirror 6 + Lucide icons. Production builds emit into ignored `src/mini_c/dashboard_static/`, served by `python -m mini_c dashboard` at `http://127.0.0.1:8501`.

---

## 2. User Preferences & Hard Rules (MUST FOLLOW)

1. **Manual Commits Only:** Never `git commit` or `git push` without explicit authorization. After every completed step/checkpoint, provide a ready-to-paste imperative commit message (Mubeen reviews and commits manually).
2. **Incremental Execution:** For multi-step work, execute **one step per prompt** and track progress in markdown.
3. **Personal Context Files:** Keep `/mubeen.md` (already in `.gitignore`) and `handoff.md` untracked/uncommitted.
4. **Scope Guardrails (Enforced by Playwright Tests):** Do **not** re-introduce previously removed out-of-scope UI features:
   - No `Frame layout` button/card in MIPS view (`dashboard.spec.js` asserts count `0`).
   - No `TAC instructions executed` label or `Download comparison report` button in Execution/Comparison view (`dashboard.spec.js` asserts count `0`).
   - Keep `getByText('Compilation halted')` uniquely matching the Workspace diagnostic banner (avoid duplicating `"Compilation halted"` in toasts or `sr-only` live regions).
   - Keep `<pre aria-label="Program output">` containing only raw stdout (or `'No output'`) so exact Playwright text assertions (`'120'`, `'24'`, `'7'`, `'No output'`) pass.
5. **Repo Guidelines:** Follow `AGENTS.md` (4-space indentation, descriptive names, keep generated artifacts in ignored `output/` or `src/mini_c/dashboard_static/`).

---

## 3. Current Git State & Completed Work

- **Working Tree:** Clean (`git status -s` empty before creating this `handoff.md`).
- **HEAD:** `e90b818` — all **7 steps** of the flagship UI/UX redesign (`docs/ui-ux-redesign-plan.md`) are **completed, verified, and committed**:

| Commit | Step | Summary |
| --- | --- | --- |
| `c6369dc` | Step 1 | Dual-theme design system (Light Studio + Precision Dark IDE with pre-paint bootstrap & CodeMirror sync), layered CSS modules (`frontend/src/styles/`), modular view split (`frontend/src/views/`) |
| `94cbed2` | Step 2 | Unified single-source navigation shell (`Workspace`, `Workbench`, `Execution`, `Diagnostics`, `Docs`), connected 6-phase pipeline stepper with status summary/connectors, accessible grouped Artifacts popover |
| `f7f4f52` | Steps 3 & 4 | CodeMirror 6 exact column-span wavy diagnostic underlines, error gutter dots, Error Lens callouts, Mini-C built-ins (`input`/`print`), font/wrap controls, drag-and-drop upload, resizable split panes, Workbench stdin & Output drawer + all 6 upgraded phase inspectors (Tokens distribution bar/sort/source snippet; AST on-canvas `+N` expand/collapse, Ctrl+wheel zoom, interactive minimap, breadcrumbs, color SVG; Semantics hierarchical scope tree & Typed AST tab; TAC formatted Before→After diff cards, sync scroll, layered CFG with loop back-edges; MIPS syntax, landmarks, search, click-to-track register highlighting) |
| `b48a419` | Step 5 | Execution inline stdin panel, studio terminal beacons/return chips/copy/streaming cursor, Comparison optimization diff shortcut & divergence line diff, runtime caret (`^~~~`) forensics |
| `98d7466` | Step 6 | Fuzzy `⌘K`/`Ctrl+K` Command Palette, global shortcuts (`⌘B`, `⌘↵`, `⌘⇧↵`, `1–6`, `?` modal), non-blocking Toast notification stack, touch-safe slide-over mobile drawer |
| `e90b818` | Step 7 | Route-level `React.lazy` splitting (`AstView`, `TacView`, `MipsView`, `ExecutionView`; initial entry bundle reduced 31% to `85.69 kB` with 0 Vite warnings), extracted `astOutline.jsx`, WCAG AA dark/light contrast polish, mobile-drawer focus trap & scroll lock, `aria-live` announcements, `ViewErrorBoundary`, expanded Playwright suite (11 → 15 tests) |

---

## 4. Current Frontend Architecture Map

```text
frontend/
├── index.html                  # Pre-paint theme bootstrap script + meta theme-color
├── vite.config.js              # Builds to ../src/mini_c/dashboard_static/, manual chunks
├── playwright.config.js        # Spawns Python dashboard on :8513; supports MINI_C_BROWSER_PATH
├── tests/dashboard.spec.js     # 15 Playwright E2E tests (all passing)
└── src/
    ├── main.jsx                # Entry point + Inter & JetBrains Mono font imports
    ├── theme.js                # useTheme() hook (light/dark, localStorage, system sync)
    ├── workspace.js            # API client, compilation/execution state & polling
    ├── App.jsx                 # Shell, Header, connected Pipeline Stepper, Artifacts popover,
    │                           # lazy routes, ViewErrorBoundary, mobile drawer focus trap, shortcuts
    ├── CommandPalette.jsx      # Fuzzy Cmd/Ctrl+K CommandPalette + ShortcutsDialog (?)
    ├── Toast.jsx               # pushToast() bus + ToastViewport
    ├── ui.jsx                  # Shared primitives (Button, Segments, Panel, CodeBlock, Diagnostic, etc.)
    ├── WorkspaceView.jsx       # CodeMirror 6 editor, ResizableSplit, InputPanel, OutputDrawer, BuildStatus
    ├── AstView.jsx             # Lazy-loaded interactive AST SVG graph, minimap, zoom, SVG export
    ├── ExecutionView.jsx       # Lazy-loaded Execution console, InlineStdinPanel, ForensicsContext, Comparison
    ├── Inspectors.jsx          # Barrel re-export for views/*
    ├── views/
    │   ├── shared.jsx          # valueText, instructionIndex, ArtifactCode, SourceSnippet
    │   ├── astOutline.jsx      # astTree, flattenAst, astLabel, astCategory, AstOutline
    │   ├── TokensView.jsx      # TokenChips, TokensView (distribution bar, arrow stepping, sortable table)
    │   ├── SemanticsView.jsx   # SymbolTable, SemanticsView (nested scope tree, Typed AST tab)
    │   ├── TacView.jsx         # Lazy-loaded TacView (sync diff, formatted change cards, layered CFG)
    │   └── MipsView.jsx        # Lazy-loaded MipsView (MIPS32 syntax, landmarks, search, register tracking)
    ├── styles.css              # Layer import entry
    └── styles/
        ├── tokens.css          # Light Studio & Precision Dark IDE variables, shadows, radii, motion
        ├── base.css            # Reset, typography, scrollbars, sr-only, keyframes
        ├── layout.css          # Sticky frosted shell, pipeline stepper, resizable split, responsive rules
        ├── components.css      # Buttons, panels, tables, notices, modals, palette, toasts, mobile drawer
        └── views.css           # Editor/Error Lens, Tokens, AST, Semantics, TAC/CFG, MIPS, Execution
```

---

## 5. Local Environment & Commands (Windows PowerShell)

- **Windows Python:** `C:\Users\TECHISTICS\AppData\Local\Python\bin\python.exe` (Python `3.14.4`). Note: `py.exe` has no registered Pythons, and `.venv/` at repo root is a **WSL Linux venv** (`.venv/bin/python`), not Windows.
- **Node.js / npm:** Node `v24.21.0`, npm `11.19.0`. `frontend/node_modules/` is already installed.
- **Browser for Playwright:** Microsoft Edge at `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`.
- **External Simulators (WSL / Windows):**
  - MARS 4.5 JAR noted in `mubeen.md`: `/mnt/c/Users/TECHISTICS/Downloads/Mars4_5.jar` (never commit JARs).
  - Native SPIM 8.0 installed in WSL at `/usr/bin/spim`.
  - Windows QtSPIM installed at `C:\Program Files (x86)\QtSpim\QtSpim.exe` (manual GUI validation still pending).

### Essential Commands (PowerShell from repo root)

```powershell
# 1. Build React production bundle into src/mini_c/dashboard_static/
npm run build --prefix frontend

# 2. Run the dashboard server locally (http://127.0.0.1:8501)
$env:PYTHONPATH = 'src'
& 'C:\Users\TECHISTICS\AppData\Local\Python\bin\python.exe' -m mini_c dashboard

# 3. Run the full Python test suite
$env:PYTHONPATH = 'src'
& 'C:\Users\TECHISTICS\AppData\Local\Python\bin\python.exe' -m unittest discover -s tests -q

# 4. Run the full 15-test Playwright E2E browser suite
$env:PATH = "C:\Users\TECHISTICS\AppData\Local\Python\bin;" + $env:PATH
$env:MINI_C_BROWSER_PATH = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
npm test --prefix frontend
```

> **Note:** A background dashboard server process may have been running on `http://127.0.0.1:8501` in the prior Antigravity session; when migrating to Claude Code, start a fresh one if port `8501` is not listening.

---

## 6. Latest Verified Test Results (on `HEAD` `e90b818`)

- **Vite Production Build:** Passed in `4.60s`, **0 warnings**.
  - Entry chunk: `index-*.js` = `85.69 kB` (`27.61 kB` gz).
  - Lazy chunks: `MipsView` (`5.95 kB`), `ExecutionView` (`9.84 kB`), `AstView` (`12.91 kB`), `TacView` (`15.16 kB`).
- **Python Test Suite (`unittest`):** `534` tests discovered — **494 passed, 0 failed**, 40 skipped (external MARS/SPIM simulators not enabled in Windows PowerShell).
- **Playwright Browser Suite:** **15/15 passed** in `17.1s` (zero console/page errors, zero horizontal overflow at `390px` and `360px`).

---

## 7. Open Project Items & Suggested Next Steps

The 7-step UI/UX redesign is complete. Remaining project/coursework items (see `docs/acceptance_checklist.md` and `mubeen.md`):

1. **Documentation Sync (Optional Quick Win):** Update `FRONTEND_CONTEXT.md`, `docs/react-dashboard-implementation.md`, and `docs/react-dashboard-verification.md` to document the newly added modules (`theme.js`, `CommandPalette.jsx`, `Toast.jsx`, `views/*`, `styles/*`) and the expanded 15-test Playwright suite.
2. **Windows QtSPIM Manual Validation (`docs/qtspim_validation.md`):** Walk Mubeen through running `output/viva/program.asm` (input `4`, expected output `10, 21, 51, 17.0, true, A`) in QtSPIM GUI and recording results in the Q1–Q6 matrix.
3. **Final Viva Preparation & M8 Sign-Off:** Rehearse the 6-phase demo using `docs/viva_guide.md` and `examples/viva_demo.c`, verify deployment/packaging (`python -m pip install -e '.[dev]'` in WSL if building a wheel with the new `dashboard_static/` assets), and complete final team sign-off in `docs/acceptance_checklist.md`.

---

## 8. Key Reference Files

- `docs/ui-ux-redesign-plan.md` — Complete 7-step redesign roadmap (all steps checked off) & verification record
- `AGENTS.md` — Repository style and testing guidelines
- `SPECIFICATIONS.md`, `plan.md`, `TEST_PLAN.md` — Project scope, milestones, and validation gates
- `docs/dashboard.md`, `docs/viva_guide.md`, `docs/acceptance_checklist.md`, `docs/qtspim_validation.md`
- `mubeen.md` — Personal local project context (gitignored)
