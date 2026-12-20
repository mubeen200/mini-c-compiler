# Mini-C workbench flow

**Status — implemented.** The original flow describes the React dashboard at commit `e674e3f`. The unified workspace below is the implemented interaction model. The audience is a student writing a Mini-C program, inspecting its translation, and checking its behavior.

**Recommendation.** Give the student one workspace. Keep the source and input together. Make **Run** the primary action and let it compile automatically when the source has changed. Keep **Compile** as a secondary action because studying the six phases and downloading assembly are complete tasks on their own. A student should be able to compile an infinite loop, inspect its branches, and stop there.

## Original site flow

There are **11 hash destinations**. Settings is a dialog. The desktop header mixes destinations, example selection, settings, and compilation. A second row combines six phase links, downloads, and a button that alternates between Console and Run. On narrow screens the first navigation list moves into a disclosure while the phase buttons stay visible.

```mermaid
flowchart TD
    Start["Open app"] --> Example["Load Factorial and compile"]
    Example --> Home["Workspace by default, or requested hash"]
    Header["Shared header on every screen"] -->|Brand| Editor["Workspace: editor and stdin"]
    Header -->|Workbench| Bench["Same editor and artifact previews"]
    Header -->|Navigation| More["Diagnostics, AST Explorer, MIPS, Docs"]
    Header -->|Phase row| Phase["Tokens, Syntax, Semantics, TAC, Optimize, MIPS"]
    Bench -->|Open view| Detail["Full inspector or execution"]
    Editor -->|Run or Compare after successful build| Execution["Execution screen"]
    Bench -->|Run or Compare after successful build| Execution
    Phase -->|Run on successful idle build| Execution
    Phase -->|Run on failed build opens console only| Execution
    Execution -->|Go to source on a diagnostic| Editor
    Phase -->|Source jump where available| Editor
```

| Current destination | How students reach it | What makes the current flow difficult |
| --- | --- | --- |
| Workspace (`#workspace`, default) | Brand, example selection, source jumps | Holds the editable program input. Returning here from an inspector unmounts that inspector and can lose its search, selection, or graph position. |
| Workbench (`#workbench`) | Main navigation | Shares the editor and Run controls with Workspace. Replaces input with a preview rail. The Tokens preview also shows semantic symbols. Its Output preview can ask students to run again after a successful silent program. |
| Diagnostics (`#diagnostics`) | Main navigation or View diagnostics | Repeats phase statuses and the error already shown beside the editor. Selecting a status opens another screen. |
| Tokens, Syntax, Semantics (`#tokens`, `#syntax`, `#semantics`) | Phase row, diagnostic phase rows, some Workbench previews. AST also has a header shortcut | Valuable inspectors. AST has two names and entry points. Its “Code” tab opens a tree outline. Source jumps take the student out of the inspector. |
| TAC and Optimize (`#tac`, `#optimize`) | Phase row or status rows. TAC also has a preview | Both mount the same component under the heading “Three-address code”. On a full build both expose comparison, rules, quadruples, and a CFG. Their initial tabs differ. In optimized quadruples, “Download TAC” selects the original TAC file. |
| MIPS (`#mips`) | Header shortcut, phase row, status row, or Workbench preview | Several routes to the same assembly listing. A downstream phase blocked by an earlier error offers generic compile guidance. |
| Execution (`#execution`) | Console, a Run/Compare action, or Workbench Output → Open view | “Run” is both a view selector and a command. “Compare” can either select a view or execute two programs. The original/optimized runtime selector lives here while stdin lives on Workspace. |
| Docs (`#docs`) | Main navigation | The language reference is helpful, but it occupies a peer position with editing and still exposes the global Compile and conditional Run buttons. |

**Current triggers and side effects**

- Startup and selecting an example compile automatically. Opening a valid file or typing source clears the build and requires explicit compilation. An invalid upload clears the build before validation, even though the editor retains the old source. Reset reloads the selected example or falls back to the first example for an uploaded file.
- Compile (also Ctrl/Cmd+B) runs all six phases until the first error, clears the previous execution, and stays on the current screen. From Docs the result can be easy to miss. Successful upstream artifacts survive a later phase failure.
- Editor Run/Compare require a successful build and move to Execution. On Workspace, Workbench, and Execution the header's Console button only navigates. Elsewhere the same slot says Run, starting a job on a successful idle build and otherwise only opening Execution.
- Selecting a different input, runtime version, or limits retires the run. Editing source retires both build and run. Even applying the same limits can clear a result. The server separately tracks compilation and execution IDs.
- The six phases are directly reachable through the shared phase row. **The hard-to-find items are mainly controls and state within screens**: program input, runtime version, the CFG toggle, and the route back to a particular source line. A phase can also be reachable before its data exists.

## Implemented workspace

Use a single editor and three persistent result tabs: **Phases**, **Output**, and **Problems**. Keep the result tabs visible before the first build. Place the labeled **Program input** field beside or directly below the editor. Put **Examples**, **Open file**, and file-specific actions beside the filename. Put **Language guide** and **Execution settings** in the workspace header. Keep a single **Downloads** menu for available compilation artifacts and the ZIP. A phase can also offer its own clearly named export.

On desktop, show the editor and selected result side by side. On mobile, stack the same regions with compact **Source / Results** navigation. A source jump reveals the editor, focuses the indicated line, and preserves the selected phase. Returning to Results restores the inspection position. Keyboard users can switch regions, select phases, dismiss Help or Settings, and return focus to the invoking control.

```mermaid
flowchart TD
    Draft["Choose example, open file, or edit source and input"] --> Intent{"Student action"}
    Intent -->|Compile| Build["Compile this source revision"]
    Intent -->|Run or Compare outputs| Check{"Successful build for this revision?"}
    Check -->|No| Build
    Check -->|Yes| VM["Execute selected TAC or compare both"]
    Build -->|Error| Problems["Problems: failed phase and source location"]
    Problems -->|Go to source| Draft
    Build -->|Compile succeeded| Phases["Phases: inspect or download"]
    Build -->|Run or Compare requested and compile succeeded| VM
    VM --> Output["Output: running, completed, stopped, limited, or runtime error"]
    Output -->|Change input and run again| Check
```

| Action or destination | Behavior |
| --- | --- |
| **Run** · primary | Execute optimized TAC by default. Compile first when needed. Open Output and show progress through compilation and execution. On a compile error, open Problems and focus the diagnostic. One click from edited source to output. |
| **Compile** · secondary | Produce phase artifacts without starting a VM job or consuming input. Open Phases on success, Problems on failure. Keep Ctrl/Cmd+B. |
| **Compare outputs** · beside Run, in its action menu | Compile if needed, then execute original and optimized TAC with the same input and limits. Show both outputs and the comparison outcome in Output. For a single original-TAC run, offer an explicit “Run original TAC” in the same menu. |
| **Stop** | Available during execution or comparison in the shared action area. Show “Stopping…” until the server confirms the outcome. Keep available stdout. Compile is synchronous on the server and has a distinct busy state. |
| **Phases** | One ordered selector with all six names and statuses. Tokens retains visual/table exploration. Syntax retains graph, outline, JSON, search, and zoom. Semantics owns symbols and annotations. TAC owns original instructions, quadruples, and original CFG. Optimization owns before/after TAC, rule log, optimized quadruples, and optimized CFG. MIPS owns generated assembly and its download. Label each export with its version. |
| **Output** | Opens the latest run or comparison without executing anything. Distinguish “Run a program to see output” from “Completed with no output”. A runtime error keeps preceding stdout and links to source. A comparison interrupted by a limit or Stop shows “Inconclusive”. |
| **Problems** | Show the failed phase or runtime diagnostic, location, and source jump. Earlier phase artifacts remain inspectable. Selecting an unreached phase explains which earlier phase failed and links to its diagnostic. |

**Retire or merge.** Merge Workspace and Workbench, remove the preview rail and “Open view” hop, and replace the standalone Diagnostics and Execution pages with Problems and Output. Remove the extra AST and MIPS header shortcuts. Put Docs in an accessible help panel. The phase numbers identify compilation order. Students may inspect available phases in any order.

**Navigation compatibility.** Resolve existing hashes on load and browser Back/Forward. Map Workspace and Workbench to the editor workspace, each phase hash to its selected phase, Diagnostics to Problems, Execution to Output, and Docs to Help. A location change selects a view only. Reload starts a fresh workspace as it does today. When a direct phase link has no build, keep that phase selected and offer Compile there.

## State and ownership

| Event | Build and artifacts | Execution and feedback |
| --- | --- | --- |
| First visit, example selection, valid upload | Populate the editor as a draft. Offer one consistent explicit Compile/Run path. Switching an example replaces its input with the example input. Reset restores the loaded source, including uploaded text. Protect edited source before replacing it. | Clear results when source is replaced. An invalid upload shows a file error and preserves the prior document, build, and output. |
| Edit source | Retire the prior build for this revision. Mark phases “Needs compilation” and disable old downloads. | Clear output tied to the prior program. Prevent a late build or run response from becoming current. |
| Edit only input, apply changed limits, or select another run variant | Reuse the successful build. | Mark prior output as belonging to earlier run settings or clear it. For the first implementation, clear it. Applying identical values preserves output. |
| Compile underway | Coalesce repeated commands for the same source. Keep the active source revision with the request. | A pending Run continues once after a successful compile for that revision. A source replacement cancels that intent. |
| VM job active | Allow inspection of this build. Keep source, input, limits, and file replacement read-only until the job finishes or Stop completes. | Disable duplicate Run/Compare requests. Navigation and downloads remain available. Distinguish runtime failure from connection failure. |
| Service unavailable, busy, or build handle expired | Preserve the draft. Offer Retry for connection/busy errors. For a confirmed expired build, recompile the current revision once on the next explicit action. | If a job start acknowledgement is lost, avoid automatically submitting a second execution. Retry status polling for a known job ID. |

## Implementation notes

1. **Unify the shell.** In `App.jsx` and `WorkspaceView.jsx`, give one parent ownership of the editor, input, active result tab, and selected phase. Mount each inspector once per build or store its selection in the parent. Reset inspector state when the underlying build changes. Use one route mapping for desktop, mobile, and keyboard navigation.
2. **Unify the commands.** In `workspace.js`, separate navigation from Compile, Run, Compare outputs, and Stop. Make compilation return the accepted build and pass that exact ID to execution. The current `start()` reads React state, so simply awaiting the existing `compile()` and then calling `start()` can read the preceding render's build. Capture the source revision and run inputs at invocation and discard superseded responses.
3. **Reuse the Python API.** Load examples and limit caps with `GET /api/examples`. Compile via `POST /api/compile`. For Run or Compare, send the returned compilation ID, input, mode, and limits to `POST /api/execute`. Poll `GET /api/executions/{id}`, stop via `POST /api/executions/{id}/stop`, and download via the existing compilation artifact URLs. The core flow needs no new endpoint. If start retries become automatic, first add server-side deduplication for job creation. Keep MARS/native SPIM execution in the CLI.
4. **Move existing views and update tests.** Reuse the token, AST, CFG, assembly, and console components. Give TAC and Optimization distinct content, fix the export/version mismatch, and update the browser scenarios that currently assume startup auto-compilation or a separate Workbench page.

## Acceptance walkthrough

- Open Factorial, leave input at 5, choose Run once. Exactly one compile and one execution produce 120. Change only input to 4 and run again. Expect 24 with the same build ID.
- Choose Compile on a program containing an infinite loop. Inspect all six stages and download assembly. The server receives zero execution requests.
- Introduce an undeclared variable and choose Run. The server receives zero execution requests. Problems points to the identifier's line. Tokens and Syntax are available, and MIPS explains the semantic failure. Fix the source and run once.
- Open the original CFG, select a block, jump to source where a source action is available, and return to inspection. Preserve context within the same build. Verify both CFG variants and the actual contents of original and optimized TAC downloads.
- Compare outputs, switch tabs, and return to Output. The comparison remains visible and navigation starts zero jobs. Run a silent program, a division-by-zero case with prior output, and a stopped or limited run. Each has a distinguishable outcome.
- Upload invalid UTF-8 while viewing a good build. Confirm the prior source, input, artifacts, and output survive. Exercise a late response after a source edit, an expired server handle, and double activation of Run.
- At phone width and by keyboard alone, reach source, stdin, every phase, output, diagnostics, and Stop. Follow an old phase hash and use browser Back. Navigation must never consume input or launch execution.

## Design skills by project stage

| Resource | Where it fits this project |
| --- | --- |
| [Impeccable](https://github.com/pbakaus/impeccable) | Planning and review. Use its critique vocabulary to challenge competing actions, unclear hierarchy, and misleading labels. Revisit the critique on the built workspace. |
| [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | Planning and implementation. Its UX and design-system guidance can help review feedback states, keyboard access, and responsive controls. |
| [Taste Skill](https://github.com/Leonxlnx/taste-skill) | Visual implementation. Art direction, references, and a browser check can guide the look once the command behavior is settled. |
| [Taste Skill Classics](https://github.com/Leonxlnx/taste-skill-classics) | Optional visual implementation. Earlier, named styles such as minimalist or brutalist are useful when the team has picked that direction. |
| [Awesome Copilot](https://github.com/github/awesome-copilot) | A catalog of agents, instructions, and skills. Evaluate an individual entry against a specific need, such as reviewing accessibility or authoring tests. |
| [Ilm-Alan Frontend Design](https://github.com/Ilm-Alan/frontend-design) | Visual implementation. Its aesthetic presets specify palette, typography, and texture, useful when translating an agreed look into CSS. |

## Evidence

The original route map and state transitions come from the baseline source. A Chromium walkthrough also confirmed default Factorial initialization without execution, the missing stdin field on Workbench, and both behaviors of the header Run button. The walkthrough covered those paths. The browser suite exercises the unified workspace and its request flow.

- [Current router and header](../frontend/src/App.jsx), [workspace and previews](../frontend/src/WorkspaceView.jsx), [request and state handling](../frontend/src/workspace.js)
- [Phase inspectors](../frontend/src/Inspectors.jsx), [AST explorer](../frontend/src/AstView.jsx), [execution view](../frontend/src/ExecutionView.jsx)
- [Python API](../src/mini_c/dashboard_server.py), [existing browser coverage](../frontend/tests/dashboard.spec.js), [project proposal](Compiler%20Lab%20Project%20Proposal.pdf)
