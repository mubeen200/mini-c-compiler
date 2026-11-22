# React dashboard verification

## Commands

From the repository root, after installing the prerequisites in the
[dashboard guide](dashboard.md):

```sh
npm ci --prefix frontend
npm run build --prefix frontend
python -m pytest -q
npx --prefix frontend playwright install chromium
npm test --prefix frontend
```

The browser tests start the Python dashboard on loopback port 8513. They can
use an existing Chromium-compatible browser by setting `MINI_C_BROWSER_PATH`
to its executable. The Python suite also supports `unittest` with `src` on
`PYTHONPATH`. External simulator test groups require MARS or native SPIM.

## Coverage

| Scenario | Expected result |
| --- | --- |
| Default Factorial example | Six phases pass. TAC Run prints `120` with input `5`. |
| Compare and input edits | Original and optimized results agree. A rerun with `4` prints `24`. |
| Tokens and AST | Token filtering and CSV export work. The graph zooms and the text outline can be searched. |
| Semantics, TAC, and MIPS | Scope filtering, optimization transformations, quadruples, assembly source mapping, and frame offsets use compiler artifacts. |
| Semantic error | The editor highlights the failing line, syntax artifacts remain available, and execution is disabled. |
| Division by zero | Console retains `7`. Runtime diagnostic links to the source line. |
| Source upload and downloads | Valid UTF-8 opens in the editor. ZIP and individual artifacts use the compiled snapshot. Invalid UTF-8 reports a file error. |
| VM limits and cancellation | The chosen instruction cap is applied. Worker tests verify cancellation and retained stdout. |
| Small screens | Source, input, and navigation remain accessible in a 390px viewport. |

## Verified in this checkout

- Vite produced the production bundle with Node.js 22.19.
- All 11 Playwright tests passed with headless Microsoft Edge, including real
  downloads and HTTP requests to the production dashboard server. The suite
  captured desktop and mobile workspace screenshots for visual review.
- The Python suite ran 539 tests. It passed 499 and skipped 40 that require
  the external MARS JAR or native SPIM executable. The focused dashboard and
  API suite passed all 36 tests after the final launcher changes.

## Hallmark design verification

The subsequent visual pass rebuilt the production bundle and passed all 11
Playwright cases again. Hallmark's unmodified source pass reported zero
findings across the frontend. The browser audit captured eight views,
including the editor, tokens, syntax, semantics, optimization, assembly, and
execution.

The upstream comparison treated regenerated artifact URLs as removed links
and reported text clipped inside scrollable panes as overlapping. A local
diagnostic copy of the audit accounted for the per-compilation IDs and the
scroll viewport edges. It reported zero failures and zero design warnings
that required a fix, with all 49 recorded links and all four recorded fields
preserved. Its remaining warning was the expected change in measured build
time between compilations. The audit comparison is in
`output/hallmark-review/.hallmark/compare.html`.
