# Streamlit dashboard

## Install and start

From the repository root, use Python 3.12 or newer:

```bash
source .venv/bin/activate
python -m pip install -e '.[ui,dev]'
python -m mini_c dashboard
```

Open **http://127.0.0.1:8501**. The launcher binds to the local machine by
default. Use `--port 8502` if the port is occupied. Without installing the
project package, set `PYTHONPATH=src` before the Python command; Streamlit
and its dependencies must still be installed in that interpreter. Windows
PowerShell uses `.venv\Scripts\Activate.ps1` instead of `source`.

The UI extra pins Streamlit 1.51.0. Compiler CLI commands, state/export tests,
and the TAC VM still work without installing Streamlit. The launcher reports
an actionable setup error if the optional extra is absent. The project theme
in `.streamlit/config.toml` is used when starting from the repository root.

## Demonstration workflow

1. Keep the default factorial source, load a built-in example, or upload a UTF-8
   `.c`/`.txt` file. Loading replaces the editor and clears previous results.
2. Edit the source. Press Ctrl+Enter or leave the editor to apply the edit.
   Supply runtime input separately: one signed decimal integer per line.
3. Select **Compile**. Inspect six phase statuses and the corresponding tabs:
   tokens; syntax tree/JSON; symbols/annotated AST; original TAC/quadruples;
   before/after optimization and rule log; final MIPS/frame/source maps.
4. Select **Run** to execute the chosen original/optimized TAC. The execution
   console updates while running. **Stop** requests cooperative cancellation.
   Runtime errors preserve earlier stdout and show source coordinates.
5. Select **Compare** to execute both TAC versions with the same buffered input
   and limits. Inspect separate stdout, return values, counters, and statuses.
   Matching runtime failures mean equivalent behavior, not completed programs.
6. Download an artifact or the ZIP bundle. The bundle includes the exact compiled
   source and only successfully produced phase artifacts. Execution/comparison
   JSON and stdout downloads appear separately after their corresponding runs.

The default factorial program with input `5` prints `120` and returns `0`.
The arrays example prints/returns `20`; types/functions prints `66.5`, `true`,
`C`; optimization with input `4` prints `4`, `8`, `5`. The runtime diagnostic
example with input `0` prints `7` before reporting division by zero.

## State and execution behavior

Source edits clear compilation, downloads, and execution; input/TAC-version/
limit changes clear execution while preserving compilation. Edits cancel any
active worker. A retired worker cannot publish into the replacement workspace.
A failed phase retains successful upstream artifacts and prevents downstream
execution. Browsing tabs or choosing downloads does not recompile or rerun.

Each browser session owns its workspace and one background worker. Workers use
VM callbacks/events and never call Streamlit; a fragment polls output every
250 ms while active. Run and Compare require successful six-phase compilation.
Compare shows its two outputs on completion; Run streams output during execution.
Stop is cooperative and checked between VM instructions; compilation itself is
synchronous. Execution is buffered: it does not prompt interactively for input.

UI source and input each have a 128 KiB UTF-8 limit. Default VM limits are
100,000 instructions, call depth 256, 262,144 memory words, 100,000 output
characters, and 4096 characters per input line. Controls allow finite changes
up to one million instructions/output characters, depth 2000, 1,048,576 words,
and 65,536 characters per line. Resource limits and cancellation are displayed
separately from language/runtime errors. Closing a browser is not a cancellation
API; active workers remain bounded by these limits.

The dashboard executes TAC. Download assembly and use the existing `mars` CLI
for actual target execution; see [MIPS setup](mips.md). No simulator is required
to run the dashboard. QtSPIM compatibility remains a separate pending gate.

## Tests and validation

```bash
python -m unittest tests.unit.test_dashboard tests.integration.test_dashboard_cli tests.integration.test_dashboard_ui -v
python -m pytest
```

The state/worker tests use the actual compiler and VM, including live chunks,
cancellation, settings/source invalidation, session isolation, repeated runs,
input/file limits, and ZIP contents. Real Streamlit `AppTest` checks initial
state, six artifacts, examples, runs/comparisons, diagnostics, settings, Stop,
download selection, and stale-output removal. These tests explicitly skip if
Streamlit is absent; that does not establish UI acceptance. Browser appearance,
actual upload selection/download clicks, and a viva walkthrough also need manual
review. No screenshot or browser visual approval is implied by AppTest.

Implementation references: [Streamlit fragments](https://docs.streamlit.io/1.51.0/develop/api-reference/execution-flow/st.fragment),
[AppTest](https://docs.streamlit.io/1.51.0/develop/api-reference/app-testing/st.testing.v1.apptest),
and [download behavior](https://docs.streamlit.io/1.51.0/develop/api-reference/widgets/st.download_button).

Current automated evidence: 556 full-suite tests pass in the isolated acceptance environment
with the UI dependency and real MARS enabled, including 23 AppTest methods. Installed-wheel
AppTest/CLI checks pass too. A localhost HTTP smoke attempt was blocked before
server launch by sandbox socket permissions. Start the documented command in a
normal terminal to complete browser/file-picker/download/visual acceptance.

Mubeen has confirmed that the dashboard opens and its appearance looks good.
Source upload and actual browser artifact/ZIP download checks have not yet
been confirmed. Use [the acceptance checklist](acceptance_checklist.md) to record
those outcomes; automated byte/export tests do not replace browser clicks.
