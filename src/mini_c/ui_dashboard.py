"""Streamlit dashboard. Launch with ``mini-c dashboard`` or Streamlit directly."""

from mini_c.compiler_types import Phase
from mini_c.dashboard import (
    DEFAULT_SOURCE, EXAMPLES, DashboardSession, json_text, read_document, snapshot_tree,
)
from mini_c.runner import ComparisonOutcome, ExecutionComparison
from mini_c.tac_format import format_tac
from mini_c.tac_vm import ExecutionLimits, ExecutionStatus


PHASES = (
    (Phase.LEXICAL, "1 · Tokens"), (Phase.SYNTAX, "2 · Syntax tree"),
    (Phase.SEMANTIC, "3 · Semantics"), (Phase.INTERMEDIATE, "4 · TAC"),
    (Phase.OPTIMIZATION, "5 · Optimization"), (Phase.CODE_GENERATION, "6 · MIPS"),
)


def _quadruple_rows(rows):
    # Operands mix numbers, bools, names, and tagged nonfinite values. Keep
    # the presentation columns textual instead of relying on Arrow coercion.
    def operand_text(operand):
        if operand is None:
            return "—"
        value = operand["value"]
        if isinstance(value, dict):
            return value["float_special"]
        return str(value).lower() if isinstance(value, bool) else str(value)

    return [{**row, **{name: operand_text(row[name]) for name in ("arg1", "arg2", "result")}}
            for row in rows]


def _source_changed(st):
    st.session_state.workspace.set_source(st.session_state.source)
    st.session_state.load_error = None
    st.session_state.action_error = None


def _load_example(st):
    source, inputs = EXAMPLES[st.session_state.example]
    st.session_state.workspace.clear()
    st.session_state.workspace.set_source(source)
    st.session_state.source = source
    st.session_state.runtime_input = inputs
    st.session_state.load_error = None
    st.session_state.action_error = None


def _load_upload(st):
    uploaded = st.session_state.upload
    if uploaded is None:
        return
    st.session_state.workspace.clear()
    st.session_state.action_error = None
    try:
        source = read_document(uploaded.getvalue())
    except ValueError as error:
        st.session_state.load_error = str(error)
        return
    st.session_state.workspace.set_source(source)
    st.session_state.source = source
    st.session_state.load_error = None


def _phase_view(st, workspace, phase):
    compilation = workspace.compilation
    record = next((p for p in compilation.phases if p.phase is phase), None) if compilation else None
    if record is None:
        st.info("Compile a program to inspect this phase." if compilation is None else "This phase was not reached.")
        return
    if not record.succeeded:
        for diagnostic in record.diagnostics:
            st.error(str(diagnostic))
        return
    artifact = record.artifact
    if phase is Phase.LEXICAL:
        rows = [{**r, "literal_value": json_text(r["literal_value"]) if r["literal_value"] is not None else ""}
                for r in artifact]
        st.dataframe(rows, hide_index=True, width="stretch")
    elif phase is Phase.SYNTAX:
        st.code(snapshot_tree(artifact), language="text", height=420)
        with st.expander("AST JSON"):
            st.json(artifact, expanded=False)
    elif phase is Phase.SEMANTIC:
        st.dataframe(artifact["symbols"], hide_index=True, width="stretch")
        with st.expander("Annotated syntax tree"):
            st.code(snapshot_tree(artifact["ast"]), language="text")
        with st.expander("Annotated AST JSON"):
            st.json(artifact["ast"], expanded=False)
    elif phase is Phase.INTERMEDIATE:
        st.code(format_tac(compilation.tac_program), language="text")
        with st.expander("Quadruples", expanded=True):
            st.dataframe(_quadruple_rows(artifact["quadruples"]), hide_index=True, width="stretch")
    elif phase is Phase.OPTIMIZATION:
        before, after = st.columns(2)
        with before:
            st.caption("Original TAC")
            st.code(format_tac(compilation.tac_program), language="text", height=380)
        with after:
            st.caption("Optimized TAC")
            st.code(format_tac(compilation.optimized_program), language="text", height=380)
        changes = compilation.optimization_result.changes
        if changes:
            st.dataframe([{"Rule": c.rule, "Section": c.section, "TAC index": c.original_index,
                           "Pass": c.pass_number, "Explanation": c.explanation} for c in changes],
                         hide_index=True, width="stretch")
        else:
            st.info("No optimization rules fired for this program.")
        with st.expander("Optimized quadruples"):
            st.dataframe(_quadruple_rows(artifact["after_quadruples"]), hide_index=True, width="stretch")
    else:
        st.code(compilation.mips_artifact.assembly, language="text", height=460)
        with st.expander("Frame layout and source map"):
            st.json({"frames": artifact["frames"], "source_map": artifact["source_map"]}, expanded=False)
        st.caption("MARS 4.5 tested. Actual QtSPIM compatibility remains pending.")


def _execution_result(st, result, key):
    if result.status is ExecutionStatus.COMPLETED:
        st.success("Program completed")
    elif result.status is ExecutionStatus.CANCELLED:
        st.warning("Execution stopped")
    elif result.status is ExecutionStatus.RESOURCE_LIMIT:
        st.warning("Execution reached a resource limit")
    else:
        st.error("Program stopped with a runtime error")
    for diagnostic in result.diagnostics:
        st.error(str(diagnostic))
    return_value = result.return_value.value if result.return_value is not None else "—"
    a, b, c = st.columns(3)
    a.metric("Return value", str(return_value))
    b.metric("Input lines consumed", result.input_consumed)
    c.metric("TAC instructions executed", result.steps)
    with st.expander("Execution details"):
        st.json(result.to_dict(), expanded=False)
    st.download_button("Download execution JSON", json_text(result.to_dict()),
                       file_name=f"{key}_execution.json", mime="application/json", key=f"{key}_json",
                       on_click="ignore")
    st.download_button("Download stdout", result.stdout, file_name=f"{key}_stdout.txt",
                       mime="text/plain", key=f"{key}_stdout", on_click="ignore")


def _console(st, workspace):
    """Poll a worker without rerunning compilation or writing UI from threads."""
    job = workspace.job
    was_running = job is not None and job.running

    @st.fragment(run_every=0.25 if was_running else None)
    def display():
        if job is None:
            st.info("Compile, then select Run or Compare. Runtime is separate from the six compilation phases.")
            return
        snapshot = job.snapshot()
        if was_running and not snapshot.running:
            st.rerun()
        if snapshot.error:
            st.error(snapshot.error)
            return
        if isinstance(snapshot.result, ExecutionComparison):
            result = snapshot.result
            if result.outcome is ComparisonOutcome.EQUIVALENT:
                st.success("Original and optimized behavior match")
                st.caption("Matching runtime failures are equivalent behavior; check each run's status below.")
            elif result.outcome is ComparisonOutcome.INCONCLUSIVE:
                st.warning("Comparison inconclusive: execution was stopped or reached a limit")
            else:
                st.error("Original and optimized behavior differ")
            for column, label, execution in zip(st.columns(2), ("Original", "Optimized"),
                                                 (result.original, result.optimized)):
                with column:
                    st.subheader(label)
                    if execution is not None:
                        st.code(execution.stdout or "(no output)", language="text")
                        _execution_result(st, execution, label.lower())
            st.download_button("Download comparison JSON", json_text(result.to_dict()),
                               file_name="comparison.json", mime="application/json", on_click="ignore")
            return
        if snapshot.running:
            st.info("Comparing original and optimized TAC…" if job.mode == "compare" else "Program running…")
        st.code(snapshot.stdout or "(no output)", language="text")
        if snapshot.result is not None:
            _execution_result(st, snapshot.result, job.mode)

    display()


def main():
    import streamlit as st

    st.set_page_config(page_title="Mini-C Compiler", page_icon="⚙", layout="wide")
    if "workspace" not in st.session_state:
        st.session_state.workspace = DashboardSession()
        st.session_state.source = DEFAULT_SOURCE
        st.session_state.runtime_input = "5\n"
        st.session_state.load_error = None
        st.session_state.action_error = None
    workspace = st.session_state.workspace
    st.title("Mini-C Compiler")
    st.caption("Compiler Construction Lab · Mubeen & Ashar · Six compilation phases")

    with st.sidebar:
        st.header("Workspace")
        st.selectbox("Example", list(EXAMPLES), key="example")
        st.button("Load example", key="load_example", on_click=_load_example, args=(st,), width="stretch")
        st.file_uploader("Load source file", type=["c", "txt"], key="upload", on_change=_load_upload, args=(st,),
                         help="UTF-8 source, up to 128 KiB. Loading replaces the editor.")
        st.divider()
        st.subheader("Execution")
        mode = st.radio("TAC version", ["optimized", "original"], key="mode", horizontal=True)
        with st.expander("Execution limits"):
            steps = st.number_input("Instruction limit", min_value=1, max_value=1_000_000, value=100_000, step=1000)
            depth = st.number_input("Call-depth limit", min_value=1, max_value=2000, value=256)
            words = st.number_input("Memory limit (words)", min_value=1, max_value=1_048_576, value=262_144)
            output = st.number_input("Output limit (characters)", min_value=0, max_value=1_000_000, value=100_000)
            line = st.number_input("Input line limit", min_value=1, max_value=65_536, value=4096)
        st.caption("Execution uses the built-in TAC VM. Stop cancels the active run or comparison.")

    left, right = st.columns([3, 1])
    with left:
        st.text_area("Mini-C source", key="source", height=290, on_change=_source_changed, args=(st,),
                     help="Apply edits with Ctrl+Enter or by leaving the editor. Source limit: 128 KiB.")
    with right:
        st.text_area("Program input", key="runtime_input", height=160,
                     help="One signed decimal integer per line. Input is buffered before running.")
        st.caption("input() reads an integer. print(value) appends a newline.")
    workspace.set_source(st.session_state.source)
    limits = ExecutionLimits(int(steps), int(depth), int(words), int(output), int(line))
    runtime_valid = True
    try:
        workspace.configure_runtime(st.session_state.runtime_input, mode, limits)
    except ValueError as error:
        workspace.clear_execution()
        runtime_valid = False
        st.error(str(error))
    if st.session_state.load_error:
        st.error(st.session_state.load_error)
    if st.session_state.action_error:
        st.error(st.session_state.action_error)

    active = workspace.job is not None and workspace.job.running
    compiled = workspace.compilation is not None and workspace.compilation.succeeded
    compile_col, run_col, compare_col, stop_col = st.columns([1, 1, 1, 1])
    compile_clicked = compile_col.button("Compile", type="primary", key="compile", disabled=active, width="stretch")
    run_clicked = run_col.button("Run", key="run", disabled=active or not compiled or not runtime_valid, width="stretch")
    compare_clicked = compare_col.button("Compare", key="compare", disabled=active or not compiled or not runtime_valid,
                                         help="Run both TAC versions on the same input.", width="stretch")
    stop_clicked = stop_col.button("Stop", key="stop", disabled=not active, width="stretch")
    if compile_clicked:
        st.session_state.action_error = None
        try:
            with st.spinner("Compiling…"):
                workspace.compile()
        except ValueError as error:
            st.session_state.action_error = str(error)
        st.rerun()
    if run_clicked or compare_clicked:
        try:
            if runtime_valid:
                workspace.start(compare=compare_clicked)
        except ValueError as error:
            st.session_state.action_error = str(error)
        st.rerun()
    if stop_clicked:
        if workspace.job is not None:
            workspace.job.cancel()
        st.rerun()

    compilation = workspace.compilation
    if compilation is not None:
        if compilation.succeeded:
            st.success("Compilation complete · all six phases passed")
        else:
            for diagnostic in compilation.diagnostics:
                st.error(str(diagnostic))
        records = {p.phase: p for p in compilation.phases}
        columns = st.columns(6)
        for column, (phase, label) in zip(columns, PHASES):
            record = records.get(phase)
            column.metric(label, "Passed" if record and record.succeeded else "Failed" if record else "Not reached")
        downloads = {item.name: item for item in workspace.downloads}
        selection_col, download_col, bundle_col = st.columns([2, 1, 1])
        name = selection_col.selectbox("Artifact", [n for n in downloads if n != "artifacts.zip"], key="artifact")
        item = downloads[name]
        download_col.download_button("Download artifact", item.data, file_name=item.name, mime=item.mime,
                                     on_click="ignore", width="stretch")
        bundle = downloads["artifacts.zip"]
        bundle_col.download_button("Download all", bundle.data, file_name=bundle.name, mime=bundle.mime,
                                   on_click="ignore", width="stretch")

    tabs = st.tabs([label for _, label in PHASES] + ["Execution"])
    for tab, (phase, _) in zip(tabs, PHASES):
        with tab:
            _phase_view(st, workspace, phase)
    with tabs[-1]:
        _console(st, workspace)
    st.caption("Edit source to clear compilation and execution. Edit input or execution settings to clear runtime results.")


if __name__ == "__main__":
    main()
