# Mini-C Compiler — Frontend Context and Run Guide

## What this application is

Mini-C Compiler is a browser-based educational compiler workspace. Users edit a small C-like program, compile it, inspect six compilation stages, run it, compare original and optimized execution, and download generated artifacts.

The existing frontend is a **Python Streamlit application**. The interface and compiler run in the same Python server process. Widgets call the local Python implementation directly; there is no separate HTTP API to connect to. The repository contains the complete working compiler and dashboard.

## Requirements and exact startup commands

### Required

- The project repository, including `src/mini_c/` and `pyproject.toml`.
- Python **3.12 or newer**.
- Streamlit **1.51.0**, installed by the project's `ui` dependency extra.
- A browser and an available local port, normally `8501`.

Node.js, npm, a database, API keys, Java, and MIPS simulators are not required to launch the dashboard or run its programs. Dashboard execution uses the Python TAC virtual machine already included in the repository.

### Linux / WSL

Run these commands from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[ui,dev]'
python -m mini_c dashboard
```

### Windows PowerShell

Run these commands from the repository root:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e '.[ui,dev]'
python -m mini_c dashboard
```

Open **http://127.0.0.1:8501**. Keep the terminal process running while using the app. Stop the server with Ctrl+C.

The `dev` extra installs pytest; only the `ui` extra is required for normal dashboard use. Installation needs access to the Python packages or an existing local wheel cache.

After initial setup, the normal startup is:

```bash
source .venv/bin/activate
python -m mini_c dashboard
```

The installed equivalent is `mini-c dashboard`. A different port is selected with `python -m mini_c dashboard --port 8502`.

Launching from the repository root loads `.streamlit/config.toml`. The launcher starts Streamlit headlessly, binds to `127.0.0.1` by default, and disables Streamlit usage-stat collection.

## What the current screen looks like

This is a schematic of the actual component order from the source code, rather than a browser screenshot. The compilation banner, phase-status metrics, and artifact controls appear after a compile action.

```text
+-----------------------+----------------------------------------------------------+
| SIDEBAR               | Mini-C Compiler                                          |
|                       | Compiler Construction Lab · Mubeen & Ashar               |
| Workspace             | Six compilation phases                                   |
| Example [Factorial v] |                                                          |
| [Load example]        | Mini-C source                     Program input          |
|                       | +-------------------------------+ +--------------------+ |
| Load source file      | | int factorial(int n) {        | | 5                  | |
| [File uploader]       | |   ...                         | |                    | |
|                       | | }                             | +--------------------+ |
| --------------------- | | int main() { ... }            | Input/output hint      |
| Execution             | +-------------------------------+                        |
| TAC version           |                                                          |
| (o) optimized         | [Compile]       [Run]       [Compare]       [Stop]       |
| ( ) original          |                                                          |
|                       | Compilation success banner or diagnostic                 |
| > Execution limits    |                                                          |
|                       | Tokens | Syntax | Semantics | TAC | Optimization | MIPS |
| VM / Stop explanation | Passed | Passed | Passed    | ... | ...          | ...  |
|                       |                                                          |
|                       | Artifact [program.c v] [Download artifact] [Download all]|
|                       |                                                          |
|                       | TABS                                                     |
|                       | Tokens / Syntax tree / Semantics / TAC /                 |
|                       | Optimization / MIPS / Execution                          |
|                       |                                                          |
|                       | Selected tab: table, code, tree, JSON, or console         |
|                       |                                                          |
|                       | Workspace state explanation                              |
+-----------------------+----------------------------------------------------------+
```

### Existing appearance

- Streamlit's **wide** page layout, with a sidebar and a vertically arranged main workspace.
- Browser page title: **Mini-C Compiler**. Page icon: a gear, `⚙`.
- Main heading: **Mini-C Compiler**.
- Caption: **Compiler Construction Lab · Mubeen & Ashar · Six compilation phases**.
- A light theme with a white background, pale slate secondary surfaces, blue accent, and dark slate text.
- Global font setting: **monospace**.
- Standard Streamlit controls and containers; code and JSON use Streamlit's built-in renderers.
- The source editor is a multiline `st.text_area`, without a dedicated code-editor component or line-number gutter.
- No custom responsive breakpoints are declared; layout uses Streamlit's wide mode and columns.

| Theme setting | Value |
| --- | --- |
| Accent / primary | `#2563eb` |
| Background | `#ffffff` |
| Secondary background | `#f1f5f9` |
| Text | `#0f172a` |

### Sizes and arrangement

- Source and runtime input occupy columns with a **3:1 width ratio**.
- Source textarea height: **290 px**.
- Runtime-input textarea height: **160 px**.
- The four main action buttons occupy equal-width columns and stretch to fill them.
- Compile is the primary, accented button.
- Phase status is shown using six equal-width Streamlit metrics.
- Artifact selection/download controls use a **2:1:1 column ratio**.
- Syntax-tree code block height: **420 px**.
- Original and optimized TAC appear in equal-width columns, with **380 px** code blocks.
- MIPS assembly code block height: **460 px**.
- Data tables stretch across their containers and hide their row indices.

## Sidebar and workspace controls

The sidebar example selector contains **Factorial**, **Arrays and loops**, **Types and functions**, **Optimization**, and **Runtime diagnostic**. Selecting an item alone does not load it; **Load example** replaces source and runtime input and clears prior results.

The file uploader accepts `.c` and `.txt` files encoded as UTF-8, with an optional byte-order mark, up to **128 KiB**. A valid upload replaces source and clears prior results. Invalid uploads produce a visible error.

The TAC-version radio selector has **optimized** and **original**, displayed horizontally. Optimized is selected by default.

The collapsed **Execution limits** expander contains:

| Control | Default | Accepted range |
| --- | --- | --- |
| Instruction limit | 100,000 | 1–1,000,000 |
| Call-depth limit | 256 | 1–2,000 |
| Memory limit, words | 262,144 | 1–1,048,576 |
| Output limit, characters | 100,000 | 0–1,000,000 |
| Input-line limit, characters | 4,096 | 1–65,536 |

The source and input documents each have a 128 KiB limit. Input is entered before Run, one signed decimal integer per line. There is no interactive stdin prompt during execution. The source textarea applies edits with Ctrl+Enter or when focus leaves the editor.

### Main actions and button states

| Action | Function | Enabled state |
| --- | --- | --- |
| Compile | Runs all six compilation phases; displays a `Compiling…` spinner | No active execution worker |
| Run | Executes selected TAC version and streams output | Successful compilation, valid input/settings, and no active worker |
| Compare | Runs both TAC versions with identical input and compares behavior | Same conditions as Run |
| Stop | Requests cancellation of the active run or comparison | Active worker |

Initially, Compile is enabled; Run, Compare, and Stop are disabled. Compilation is synchronous. Run and Compare use a background worker.

## Exactly what each tab contains

| Tab label | Existing content |
| --- | --- |
| **1 · Tokens** | Dataframe containing token type, lexeme, literal value, line, and column |
| **2 · Syntax tree** | Indented text AST and collapsed **AST JSON** expander |
| **3 · Semantics** | Symbol-table dataframe and collapsed **Annotated syntax tree** / **Annotated AST JSON** expanders |
| **4 · TAC** | Original intermediate-code listing and an expanded **Quadruples** table |
| **5 · Optimization** | Side-by-side original/optimized TAC; change table with Rule, Section, TAC index, Pass, and Explanation; collapsed **Optimized quadruples** expander |
| **6 · MIPS** | Assembly listing; collapsed **Frame layout and source map** JSON expander; simulator-compatibility caption |
| **Execution** | Live stdout, execution status, diagnostics, metrics, details, and runtime downloads; or original/optimized comparison columns |

AST means abstract syntax tree. TAC means three-address code: simple instructions using source variables, temporary values such as `t0`, and labels such as `L0`. MIPS is the assembly target. These are real outputs from the compiler.

Before compilation, phase tabs show **Compile a program to inspect this phase.** A failed phase displays its diagnostic. Later phases show **This phase was not reached.** Successful upstream artifacts remain inspectable.

On successful compilation, the main banner says **Compilation complete · all six phases passed**. Each phase metric displays **Passed**, **Failed**, or **Not reached**.

### Execution tab details

- Run streams stdout through a Streamlit fragment polling approximately every **250 ms** while active.
- Compare shows an activity message while running, then two result columns: **Original** and **Optimized**.
- Status messages distinguish completion, cancellation, resource exhaustion, and runtime errors.
- Each execution shows **Return value**, **Input lines consumed**, and **TAC instructions executed** metrics.
- A collapsed **Execution details** expander contains JSON, including call-depth and memory counters.
- **Download execution JSON** and **Download stdout** are available with results.
- Completed comparison also exposes **Download comparison JSON**.
- An empty console displays **(no output)**.
- Errors retain stdout already produced and include line/column diagnostics.
- Comparison outcomes are equivalent, different, or inconclusive. Identical runtime failures count as matching behavior; hitting limits or cancelling is inconclusive.

## Downloads and state behavior

After compilation, the **Artifact** selector lists the available source, JSON, CSV, text, and assembly outputs. **Download artifact** saves the selected file. **Download all** saves `artifacts.zip`.

Typical artifacts include `program.c`, `compilation.json`, `tokens.json`, `tokens.csv`, `ast.json`, `ast.txt`, `annotated_ast.json`, `symbols.json`, `tac.txt`, `quadruples.json`, `optimization.json`, `optimized_tac.txt`, `optimization_log.txt`, `program.asm`, and `mips_metadata.json`. Only successfully generated phase outputs are included. Execution downloads are separate from the compilation ZIP.

Current state rules:

- Source changes clear compilation, downloads, and execution results.
- Runtime-input, TAC-version, or limit changes clear execution results but retain compilation.
- Loading an example also loads its associated input.
- Workspace changes cancel and retire any current execution job.
- Workers keep their own result objects, so an old worker cannot replace the active workspace's results.
- Tab browsing and downloads do not trigger compilation or execution.
- Stop is cooperative and checked between VM instructions.
- Browser sessions have separate in-memory workspaces. There is no saved-project library, account system, or database.

## Files that implement the frontend

| Path | What it contains |
| --- | --- |
| `src/mini_c/ui_dashboard.py` | Complete page layout, sidebar, widgets, tabs, phase renderers, console fragment, status displays, and download buttons |
| `src/mini_c/dashboard.py` | Default source/examples, document checks, artifact generation, `DashboardSession`, and threaded `ExecutionJob` |
| `.streamlit/config.toml` | Current theme and Streamlit server/browser defaults |
| `src/mini_c/__main__.py` | `dashboard` command, dependency check, host/port options, and Streamlit launch |
| `pyproject.toml` | Python requirement, Streamlit version, install extras, and CLI entry point |
| `src/mini_c/pipeline.py` | `compile_mips(source)` and retained artifacts for all six phases |
| `src/mini_c/tac_vm.py` | Actual execution, live-output/cancellation callbacks, limits, and result structures |
| `src/mini_c/runner.py` | Original/optimized execution comparison |
| `tests/unit/test_dashboard.py` | Workspace, worker, state, and export tests |
| `tests/integration/test_dashboard_ui.py` | Streamlit AppTest interactions with the real interface |
| `tests/integration/test_dashboard_cli.py` | Dashboard-launcher tests |

The UI imports existing Python components directly. `DashboardSession` exposes `set_source`, `configure_runtime`, `compile`, `start`, `clear_execution`, and `clear`. `ExecutionJob` exposes `snapshot`, `cancel`, and `join`.

The principal Streamlit state keys are `workspace`, `source`, `runtime_input`, `example`, `upload`, `mode`, `load_error`, and `action_error`. Action buttons use the keys `compile`, `run`, `compare`, and `stop`; the artifact selector uses `artifact`.

Compilation records expose per-phase artifacts, diagnostics, and success states. Job snapshots expose running status, captured stdout, result, and worker error. The current UI consumes these structures without a network request layer.

## Quick walkthrough of the running UI

1. Open the app. The default source is recursive factorial, runtime input is `5`, and optimized TAC is selected.
2. Press **Compile**. Six phase metrics display Passed; artifact controls become available.
3. Inspect Tokens, Syntax tree, Semantics, TAC, Optimization, and MIPS.
4. Open Execution and press **Run**. The program prints `120`, returns `0`, and consumes one input line.
5. Press **Compare**. Both versions produce the same behavior, displayed in two columns.
6. Select `program.asm` and use **Download artifact**, or use **Download all** for compilation artifacts.
7. Load **Runtime diagnostic**, compile, and run with its input `0`. The console retains `7` and displays division by zero as a runtime error.

The default editor content is:

```c
int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}

int main() {
    int n = input();
    print(factorial(n));
    return 0;
}
```

The interface tests run in the same activated environment with:

```bash
python -m unittest tests.unit.test_dashboard tests.integration.test_dashboard_cli tests.integration.test_dashboard_ui -v
```

The Streamlit AppTest methods require the `ui` extra. The layout description above is derived from the implementation; it does not represent a newly captured browser screenshot.
