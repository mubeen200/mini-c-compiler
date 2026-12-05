# Design: Textbook Plate

The Mini-C workbench is typeset like the compiler textbook it puts into practice. Chosen on 2026-12-05 from an Impeccable direction round (seed:9991a86b26f03b67); it replaced the earlier "Graphite" look. Product truth lives in `PRODUCT.md`.

## Principles

- **The compiler's output is the figure; the UI is the page around it.** No cards inside cards. Regions are separated by hairline rules, not boxes. A listing or table may have one frame; its section never adds another.
- **Every number is a measurement.** Live facts (token counts, instruction deltas, rewrites) are set in mono under the page title and in the pipeline rows, never as big-number KPI cards.
- **One accent, used for action and place.** Maroon fills the primary action (Run) and the current pipeline row only. Everything else is ink on paper.
- **Nothing decorative.** No gradients, glass, blur, glow rings, or coloured side stripes. Shadows only on things that float (dialogs, popovers, toasts).

## Type

- **Source Serif 4 Variable** (optical sizing on): all UI text, headings, buttons. Panel captions are *italic* serif, like figure captions.
- **Source Code Pro Variable**: code, data, measurements, file names, status bar.
- Scale (rem): 0.75 smallest · 0.78 · 0.875 · 0.9375 body · 1.0625 · 1.5 page title. Code 13px on a 22px line (`--code-line`), shared by every listing.
- Phase pages carry their pipeline number before the title in maroon old-style figures (`PageHeading number`). It is `aria-hidden`, so accessible names stay the plain title.

## Colour (tokens in `frontend/src/styles/tokens.css`)

| Role | Light | Dark |
|---|---|---|
| Chrome (title, sidebar, status) | `#f6f2e8` | `#121110` |
| Page | `#fdfcf8` | `#1a1917` |
| Listing surface | `#fffefb` | `#1f1e1b` |
| Rule / strong rule | `#e2dccd` / `#cdc4b0` | `#34312b` / `#48443b` |
| Ink / secondary / tertiary | `#1c1b19` / `#4f4a41` / `#635d52` | `#ede7da` / `#c4bcab` / `#aaa292` |
| Accent text (`--blue`) | `#7a1f2b` maroon | `#e3949e` |
| Accent fill (`--accent-gradient`, flat) | `#7a1f2b` | `#a3404d` |
| Success / error / warning / category | `#2c6a3a` / `#b02a22` / `#85560a` / `#1f4e79` | `#8cc495` / `#f08f82` / `#e2b866` / `#92b6dc` |

Every text colour is at least 4.7:1 on every surface in both themes. White on an accent fill: 10.2:1 light, 6.2:1 dark. Legacy token names are kept: `--blue*` means the accent, `--violet*` the navy category hue.

## Signature: the pipeline as numbered rows

The sidebar pipeline reads like a book's contents. Each phase is one ruled row: a square numbered node (green when passed, red when failed, dashed when not reached or stale), the phase name in serif, and its live measurement in mono on the right (`52 tok`, `20 instr`, `8 rewrites`, `line 2`, `not reached`). The current phase fills maroon.

## Components

- **Buttons**: 4px radius, 1px strong rule, serif label. Primary = flat accent fill. Ghost = no border. Toggle buttons show `aria-pressed` with an accent-well tint.
- **Segmented controls**: one ruled group, accent-well for the pressed segment.
- **Panels** (`.panel`): a top rule plus an italic caption; no background, no box. The table or listing inside carries the single frame.
- **Pills**: only for states that change. Counts are plain mono text (`.metadata`).
- **States**:
  - *Out of date*: the last build stays visible, dimmed, with an amber "Out of date" strip and a Recompile button. Downloads hide.
  - *Not reached*: says where the build stopped and offers Go to source.
- **Overlays**: flat veil, no blur; 5px radius sheets with a soft offset shadow.
- **Focus**: 2px accent outline, 2px offset, on every control, including the example picker and the editor surface.

## Motion

120–180 ms, ease-out `cubic-bezier(0.16, 1, 0.3, 1)`. Motion only marks state changes; reduced motion removes it.

## Files

- `frontend/src/styles/tokens.css`: the palette and scale.
- `frontend/src/styles/plate.css`: the world layer, loaded last. It holds the shell rules, pipeline rows, captions, stale states, docs tables.
- `layout.css`, `components.css`, `views.css`: structure and per-view styles, inherited from the previous system and restyled through tokens.
