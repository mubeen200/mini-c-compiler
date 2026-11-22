# React dashboard implementation

The React dashboard uses the supplied Stitch reference screens in `design/`. The Python compiler keeps ownership of compilation, execution, diagnostics, and export bytes. React renders the workspace and consumes a same-origin JSON API served by the `mini-c dashboard` command.

## Screen coverage

| Stitch reference | Dashboard view |
| --- | --- |
| `workspace_home_passed`, `workspace_semantic_error_state` | Source and input workspace with successful and halted compilation states, editor diagnostics, and artifact downloads |
| `mini_c_compiler_workbench` | Split source and compiler artifact view with build diagnostics |
| `tokens_visual_view`, `tokens_table_view` | Source-grouped token stream and filterable token table with CSV export |
| `syntax_tree_graph_view`, `syntax_tree_code_view` | Interactive AST graph with node inspection and SVG export, collapsible text outline, and JSON |
| `semantics` | Symbol bindings, lexical scopes, and typed AST |
| `three_address_code_optimization` | Original TAC, original and optimized comparison, quadruples, control-flow graph, and rule log |
| `mips_assembly` | Generated assembly, source mapping, and frame layouts |
| `execution_run_view`, `execution_compare_view`, `execution_runtime_error_state` | TAC VM execution, side-by-side comparison, and runtime diagnostics with retained output |

Inter and JetBrains Mono follow the reference typography. The layout uses a
cool gray canvas, hairline dividers, and blue for primary actions and selection.
Check and error marks on the phase rail reflect the current compilation. The
input and execution settings share a compact rail beside the editor. Runtime
displays actual TAC VM metrics in a single row. Generated MIPS assembly can be
downloaded for the existing external simulator commands.

## Hallmark design pass

The review used [Hallmark 2.0](https://github.com/Nutlope/hallmark) in its app
scope. The skill was downloaded to the ignored `output/design-skills/hallmark/`
directory for this checkout. The design pass kept the provided split-pane
workbench and used the editor, compiler artifacts, and VM output as the
material.

1. Run the existing dashboard and capture the workspace, inspectors, and
   execution states. Start Hallmark with `--scope app --render --before` and
   pass the live route URLs so the report sees the rendered React interface.
2. Review the findings against what a student needs to do next. This pass
   strengthened field and syntax contrast, replaced status pills with text or
   meaningful marks, and reduced nested surfaces. The shared palette and
   typography live at the top of `frontend/src/styles.css`.
3. Build again. Run `sloplint` with `--kept` in the same review directory to
   compare the rendered interface and check that links and fields still exist.
   Run the Playwright suite to exercise the handlers against the real compiler.

For an install that the Codex CLI can discover in a project, Hallmark documents
`npx skills add Nutlope/hallmark --agent codex`. Then ask Codex to use
`$hallmark redesign frontend` and specify the scope you want, such as
“polish the compiler workbench and keep its layout and workflows.”
[Hallmark installation and invocation](https://github.com/Nutlope/hallmark#install)

## Request flow

The production launcher serves the React bundle and API from one origin. In
development Vite proxies the same paths to Python. The initial request loads
examples and limits, then compiles the default Factorial example.

| Request | Purpose |
| --- | --- |
| `GET /api/examples` | Examples, source and input limits, and execution defaults |
| `POST /api/compile` with `source` | Compilation handle, retained phase results, scope records, and available artifact names |
| `GET /api/compilations/{id}/artifacts/{name}` | Original bytes for an individual export or the artifact ZIP |
| `POST /api/execute` with `compilation_id`, `input`, `mode`, and `limits` | Start original, optimized, or comparison execution and return a job handle |
| `GET /api/executions/{id}` | Live stdout and the final execution or comparison |
| `POST /api/executions/{id}/stop` | Signal cancellation |

Compiler and runtime errors remain structured results with source spans. React
uses request generations to discard results superseded by edits. Python
retains recent compilations and jobs in memory. A server restart clears those
handles. A browser reload starts a new workspace.

The scope list uses semantic offsets. The assembly frame view uses actual
`$fp` offsets. The runtime displays return values, consumed lines, TAC steps,
call depth, and storage words. MIPS register snapshots and cycle measurements
in the design previews illustrate a target debugger beyond the existing
dashboard and simulator APIs.

## Implementation checklist

- [x] Carry all successful upstream artifacts into the UI when a phase fails.
- [x] Bind compile results to source and execution results to source, input, mode, and limits.
- [x] Keep execution cancellable and show retained stdout in the console.
- [x] Export compiler artifacts and a ZIP from the compiled source snapshot.
- [x] Serve production React assets and the API from the Python launcher.
- [x] Add desktop and small-screen browser checks and end-to-end compiler scenarios.
