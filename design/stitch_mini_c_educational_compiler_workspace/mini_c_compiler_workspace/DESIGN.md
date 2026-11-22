---
name: Mini-C Compiler Workspace
colors:
  surface: '#f7f9fb'
  surface-dim: '#d8dadc'
  surface-bright: '#f7f9fb'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f2f4f6'
  surface-container: '#eceef0'
  surface-container-high: '#e6e8ea'
  surface-container-highest: '#e0e3e5'
  on-surface: '#191c1e'
  on-surface-variant: '#434655'
  inverse-surface: '#2d3133'
  inverse-on-surface: '#eff1f3'
  outline: '#737686'
  outline-variant: '#c3c6d7'
  surface-tint: '#0053db'
  primary: '#004ac6'
  on-primary: '#ffffff'
  primary-container: '#2563eb'
  on-primary-container: '#eeefff'
  inverse-primary: '#b4c5ff'
  secondary: '#565e74'
  on-secondary: '#ffffff'
  secondary-container: '#dae2fd'
  on-secondary-container: '#5c647a'
  tertiary: '#46566c'
  on-tertiary: '#ffffff'
  tertiary-container: '#5e6e85'
  on-tertiary-container: '#e9f0ff'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#dbe1ff'
  primary-fixed-dim: '#b4c5ff'
  on-primary-fixed: '#00174b'
  on-primary-fixed-variant: '#003ea8'
  secondary-fixed: '#dae2fd'
  secondary-fixed-dim: '#bec6e0'
  on-secondary-fixed: '#131b2e'
  on-secondary-fixed-variant: '#3f465c'
  tertiary-fixed: '#d3e4fe'
  tertiary-fixed-dim: '#b7c8e1'
  on-tertiary-fixed: '#0b1c30'
  on-tertiary-fixed-variant: '#38485d'
  background: '#f7f9fb'
  on-background: '#191c1e'
  surface-variant: '#e0e3e5'
typography:
  headline-lg:
    fontFamily: Inter
    fontSize: 1.75rem
    fontWeight: '600'
    lineHeight: 2.25rem
    letterSpacing: -0.02em
  headline-md:
    fontFamily: Inter
    fontSize: 1.25rem
    fontWeight: '600'
    lineHeight: 1.75rem
    letterSpacing: -0.015em
  headline-sm:
    fontFamily: Inter
    fontSize: 1rem
    fontWeight: '600'
    lineHeight: 1.5rem
    letterSpacing: -0.01em
  body-lg:
    fontFamily: Inter
    fontSize: 0.9375rem
    fontWeight: '400'
    lineHeight: 1.5rem
    letterSpacing: -0.005em
  body-md:
    fontFamily: Inter
    fontSize: 0.875rem
    fontWeight: '400'
    lineHeight: 1.375rem
    letterSpacing: 0em
  body-sm:
    fontFamily: Inter
    fontSize: 0.8125rem
    fontWeight: '400'
    lineHeight: 1.25rem
    letterSpacing: 0em
  label-md:
    fontFamily: Inter
    fontSize: 0.75rem
    fontWeight: '600'
    lineHeight: 1rem
    letterSpacing: 0.02em
  label-sm:
    fontFamily: Inter
    fontSize: 0.6875rem
    fontWeight: '500'
    lineHeight: 0.875rem
    letterSpacing: 0.04em
  code-lg:
    fontFamily: JetBrains Mono
    fontSize: 0.875rem
    fontWeight: '400'
    lineHeight: 1.5rem
    letterSpacing: 0em
  code-md:
    fontFamily: JetBrains Mono
    fontSize: 0.8125rem
    fontWeight: '400'
    lineHeight: 1.375rem
    letterSpacing: 0em
  code-sm:
    fontFamily: JetBrains Mono
    fontSize: 0.75rem
    fontWeight: '400'
    lineHeight: 1.25rem
    letterSpacing: 0em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  gutter: 1rem
  gutter-compact: 0.5rem
  margin: 1rem
  margin-mobile: 0.75rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 0.75rem
  space-lg: 1rem
  space-xl: 1.5rem
  space-2xl: 2rem
---

## Brand & Style

This design system delivers an ultra-precise, developer-grade educational compiler environment tailored for Computer Science students and instructors. Drawing directly from the refined ergonomics of modern engineering utilities (Linear, Vercel, Raycast), the style prioritizes legibility, density control, spatial efficiency, and structural clarity. 

The aesthetic is built upon crisp micro-interactions, subtle borders, disciplined typographic contrast, and deliberate color signifiers. The interface replaces heavy academic cruft with low-friction, responsive tooling: AST visualizers, Lexer/Parser token streams, Three-Address Code (TAC) representations, and MIPS assembly inspectors feel like production software rather than an outdated laboratory exercise. The design evokes technical confidence, rigor, focus, and speed.

## Colors

The palette is engineered around high foreground-to-background contrast while preserving optical comfort during long coding and debugging sessions.

### Core Canvas & Structure
- **Base Canvas (`neutral_color_hex`):** `#F8FAFC` (Slate 50) — A calm, cool canvas that keeps panels distinct.
- **Card & Surface (`surface-primary`):** `#FFFFFF` — True white for editor panes, token inspectors, and code viewports.
- **Surface Muted (`surface-muted`):** `#F1F5F9` (Slate 100) — Well headers, read-only gutter strips, and inactive tabs.
- **Border Default (`border-default`):** `#E2E8F0` (Slate 200) — Precise 1px structural framing.
- **Border Strong (`border-strong`):** `#CBD5E1` (Slate 300) — Dividers between split-panes and focused container strokes.

### Typography
- **Primary Text (`text-primary`):** `#0F172A` (Slate 900) — Utmost readability for UI copy, labels, and base code tokens.
- **Secondary Text (`text-secondary`):** `#64748B` (Slate 500) — Metadata, assembly offsets, line numbers, and passive labels.
- **Tertiary/Muted Text (`text-muted`):** `#94A3B8` (Slate 400) — Placeholders, inactive state icons, and empty hints.

### Accents & Compilation Status Tokens
- **Brand Primary Accent (`primary_color_hex`):** `#2563EB` (Blue 600) — Active tabs, execution calls, run triggers, focus rings, and selection indicators.
- **Success (`status-passed`):** `#16A34A` (Green 600) — Compilation passed, test assertions met, valid parse trees.
- **Error (`status-failed`):** `#DC2626` (Red 600) — Syntax errors, type mismatches, rejected tokens, broken builds.
- **Warning (`status-warning`):** `#D97706` (Amber 600) — Deprecations, unreachable code, uninitialized variable warnings.
- **Neutral / Idle (`status-inactive`):** `#94A3B8` (Slate 400) — Pipeline stages not yet executed, dormant AST passes.

## Typography

The typographic hierarchy distinguishes interface control elements from analytical data.
- **Interface Layer (`Inter`):** Applied systematically to navigation tabs, panel labels, control triggers, diagnostics, and documentation. Tighter tracking (`-0.01em` to `-0.02em`) gives headlines a crisp, modern tool feel.
- **Code & Intermediate Representation Layer (`JetBrains Mono`):** Applied to the source code editor, lexical token streams, AST nodes, Three-Address Code (TAC), register allocations, and MIPS instructions. Features monospace tabular alignment, zero-crossings, and distinct punctuation glyphs for unambiguous compilation review.

## Layout & Spacing

The workspace uses a dense, responsive multi-pane layout model optimized for desktop programming monitors with adaptive collapsing for smaller form factors.

- **Desktop (>= 1280px):** A 3- or 4-column workbench utilizing resizable panes with `0.5rem` or `1rem` gutters. The left pane holds the file/test explorer and compile pipeline status, the center holds the primary Mini-C editor, and the right holds split views for AST/TAC/MIPS output and the diagnostics console below.
- **Tablet (768px – 1279px):** Collapses into a dual-pane layout. Code input on the left; tabbed compiler stage outputs on the right.
- **Mobile (< 768px):** Single-column stacked mode with segmented control switches between "Source", "Pipeline Steps", "Output", and "Console".

### Spacing Philosophy
Adheres strictly to an 8px base rhythm with 4px sub-grid subdivisions for dense toolbars, code gutters, and status pill badges. Content within cards and inspect panels utilizes compact paddings (`space-md` or `space-lg`) to maximize functional workspace area.

## Elevation & Depth

This design system avoids heavy drop shadows, instead using crisp borders, surface layering, and micro-diffused ambient depth.

- **Level 0 (Canvas):** Flat `#F8FAFC`, non-elevated ground.
- **Level 1 (Panels & Cards):** Pure `#FFFFFF` surface bounded by a continuous 1px `#E2E8F0` border and an ambient shadow: `0 1px 3px 0 rgba(15, 23, 42, 0.04), 0 1px 2px -1px rgba(15, 23, 42, 0.03)`.
- **Level 2 (Active/Hover/Floating Overlays):** Used for hover-states, dropdown menus, autocomplete popovers, and quick-search command palettes (Raycast style). Bounded by 1px `#CBD5E1` border with a shadow: `0 10px 15px -3px rgba(15, 23, 42, 0.06), 0 4px 6px -4px rgba(15, 23, 42, 0.04)`.
- **Level 3 (Modal Dialogs & System Overlays):** Centered dialogs with high z-index. Shadow: `0 20px 25px -5px rgba(15, 23, 42, 0.08), 0 8px 10px -6px rgba(15, 23, 42, 0.04)`.

## Shapes

The geometric identity is defined by precision and control:
- **Workspace Cards & Inspector Panes:** Bound strictly by a `12px` (`0.75rem`) border radius, balancing friendly modern ergonomics with efficient rectangular canvas division.
- **Buttons, Form Inputs, & Tab Segments:** Styled with `6px` or `8px` (`0.375rem` to `0.5rem`) corner rounding to maintain tight alignment within panels.
- **Status Badges & Token Pills:** Styled with full pill rounding (`9999px`) or `4px` subtle radius depending on context (e.g., token tags vs status indicators).

## Components

### Buttons
- **Primary:** Solid `#2563EB` fill, `#FFFFFF` text, subtle `0 1px 2px rgba(37, 99, 235, 0.2)` shadow. On hover, background transitions to `#1D4ED8`. Focus-visible shows a 2px offset ring with `#2563EB`.
- **Secondary / Ghost:** Transparent or `#FFFFFF` fill with 1px `#E2E8F0` border, `#0F172A` text. Hover transitions to `#F1F5F9`.
- **Action Run/Compile:** Primary button styled with leading play icon and dedicated keyboard shortcut hint (e.g., `⌘Enter`) rendered in a muted monospace pill.

### Cards & Workbench Panels
- Formed with pure `#FFFFFF` background, `12px` border radius, and 1px `#E2E8F0` border.
- Header sections feature a `2.5rem` height bar with 1px bottom border, hosting pane title (`label-md` uppercase), stage step counter, and quick-action icon controls.

### Pipeline Status Badges & Chips
- **Passed:** Background `#DCFCE7`, text `#16A34A`, border `#BBF7D0`. Accompanied by a 6px solid green dot.
- **Failed:** Background `#FEE2E2`, text `#DC2626`, border `#FECACA`. Accompanied by a 6px solid red dot.
- **Warning:** Background `#FEF3C7`, text `#D97706`, border `#FDE68A`. Accompanied by a 6px solid amber dot.
- **Not Reached / Inactive:** Background `#F1F5F9`, text `#94A3B8`, border `#E2E8F0`.

### Editor & Monospace Inspectors
- **Code Panes (C / TAC / MIPS):** Background `#FFFFFF`, line number gutter in `#64748B` with divider line. Syntax highlighting adheres to a restrained palette: keywords in `#2563EB`, variables in `#0F172A`, strings in `#16A34A`, and register assignments in `#7C3AED`.
- **Token Grid View:** Displays lexeme, token kind, line number, and column formatted in an alternating `#FFFFFF` and `#F8FAFC` row list with hover highlighting.

### Navigation & Segmented Tabs
- Container uses `#F1F5F9` padding with `4px`.
- Active item uses `#FFFFFF` fill, `#0F172A` text, 1px `#E2E8F0` border, and subtle shadow (`0 1px 2px rgba(0,0,0,0.04)`).
- Inactive items use transparent backgrounds with `#64748B` text, shifting to `#0F172A` on hover.

### Inputs & Command Palette
- Single-line inputs: 1px `#E2E8F0` border, `#FFFFFF` background, 8px radius, height 36px. Focused state uses 1px `#2563EB` border and 2px `#DBEAFE` spread ring.
- Quick command input (Raycast inspired): Floating centered box with prominent search input, displaying keyboard shortcuts (`K`, `Esc`) in rounded `#F1F5F9` chips.