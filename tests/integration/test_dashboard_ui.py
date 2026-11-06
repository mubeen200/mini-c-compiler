"""Real Streamlit AppTest interactions; install the pinned ui extra to enable."""

import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from mini_c.dashboard import MAX_DOCUMENT_BYTES


HAS_STREAMLIT = importlib.util.find_spec("streamlit") is not None
if HAS_STREAMLIT:
    from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[2] / "src/mini_c/ui_dashboard.py"


@unittest.skipUnless(HAS_STREAMLIT, "Install .[ui] to run actual Streamlit AppTest checks")
class DashboardUITests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP), default_timeout=10).run()
        self.assertFalse(self.app.exception)

    def tearDown(self):
        self.app.session_state["workspace"].clear()

    def compile(self, source=None):
        if source is not None:
            self.app.text_area(key="source").set_value(source).run()
        self.app.button(key="compile").click().run()
        self.assertFalse(self.app.exception)
        return self.app.session_state["workspace"]

    def run_program(self, *, compare=False):
        self.app.button(key="compare" if compare else "run").click().run()
        workspace = self.app.session_state["workspace"]
        workspace.job.join()
        self.app.run()
        self.assertFalse(self.app.exception)
        return workspace.job.snapshot().result

    def test_initial_screen_has_six_phases_and_disabled_execution(self):
        self.assertEqual(self.app.title[0].value, "Mini-C Compiler")
        self.assertEqual(len(self.app.tabs), 7)
        self.assertTrue(self.app.button(key="run").disabled)
        self.assertTrue(self.app.button(key="stop").disabled)
        self.assertFalse(self.app.button(key="compile").disabled)
        self.assertIsNone(self.app.session_state["workspace"].compilation)

    def test_viva_fixture_runs_through_actual_dashboard(self):
        source = APP.parents[2] / "examples/viva_demo.c"
        self.compile(source.read_text())
        self.app.text_area(key="runtime_input").set_value("4\n").run()
        result = self.run_program()
        expected = json.loads(source.with_suffix(".expected.json").read_text())
        self.assertEqual(result.stdout, expected["stdout"])
        self.assertEqual(result.return_value.value, expected["return_value"])
        self.assertEqual(result.input_consumed, expected["input_consumed"])

    def test_compile_displays_all_six_artifacts(self):
        workspace = self.compile()
        self.assertTrue(workspace.compilation.succeeded)
        self.assertEqual([m.value for m in self.app.metric], ["Passed"]*6)
        self.assertGreaterEqual(len(self.app.dataframe), 4)
        self.assertTrue(any(".globl main" in block.value for block in self.app.code))
        self.assertFalse(self.app.button(key="run").disabled)
        self.assertEqual(self.app.selectbox(key="artifact").value, "program.c")

    def test_run_reports_expected_stdout_and_return(self):
        self.compile()
        result = self.run_program()
        self.assertEqual(result.stdout, "120\n")
        # Streamlit trims the terminal LF when rendering a code block; the
        # ExecutionResult above and export tests preserve exact stdout bytes.
        self.assertTrue(any(block.value == "120" for block in self.app.code))
        self.assertTrue(any(m.label == "Return value" and m.value == "0" for m in self.app.metric))
        self.assertFalse(self.app.button(key="run").disabled)
        self.assertTrue(self.app.button(key="stop").disabled)

    def test_edit_source_invalidates_results_and_downloads(self):
        self.compile()
        self.run_program()
        self.app.text_area(key="source").set_value("int main(){print(9);}").run()
        workspace = self.app.session_state["workspace"]
        self.assertIsNone(workspace.compilation)
        self.assertIsNone(workspace.job)
        self.assertEqual(workspace.downloads, ())
        self.assertEqual(len(self.app.metric), 0)
        self.assertTrue(self.app.button(key="run").disabled)
        self.assertFalse(any(".globl main" in block.value for block in self.app.code))

    def test_edit_input_preserves_compilation_and_clears_execution(self):
        workspace = self.compile()
        original = workspace.compilation
        self.run_program()
        self.app.text_area(key="runtime_input").set_value("4\n").run()
        self.assertIs(workspace.compilation, original)
        self.assertIsNone(workspace.job)
        self.assertEqual(self.run_program().stdout, "24\n")

    def test_switch_tac_version_clears_execution(self):
        workspace = self.compile()
        self.run_program()
        self.app.radio(key="mode").set_value("original").run()
        self.assertIsNone(workspace.job)
        self.assertEqual(self.run_program().stdout, "120\n")
        self.assertEqual(workspace.job.mode, "original")

    def test_limits_change_clears_runtime(self):
        workspace = self.compile()
        self.run_program()
        next(widget for widget in self.app.number_input if widget.label == "Instruction limit").set_value(10).run()
        self.assertIsNone(workspace.job)
        self.assertEqual(self.run_program().status.value, "resource_limit")
        self.assertTrue(any("resource limit" in item.value for item in self.app.warning))

    def test_load_example_replaces_source_and_input(self):
        workspace = self.compile()
        self.app.selectbox(key="example").select("Arrays and loops").run()
        self.app.button(key="load_example").click().run()
        self.assertIsNone(workspace.compilation)
        self.assertIn("values[5]", self.app.text_area(key="source").value)
        self.assertEqual(self.app.text_area(key="runtime_input").value, "")
        self.compile()
        self.assertEqual(self.run_program().stdout, "20\n")

    def test_semantic_failure_shows_diagnostic_and_retains_syntax(self):
        workspace = self.compile("int main(){return missing;}")
        self.assertFalse(workspace.compilation.succeeded)
        self.assertTrue(any("Semantic Error at Line 1" in e.value for e in self.app.error))
        self.assertTrue(any("Identifier name='missing'" in block.value for block in self.app.code))
        self.assertEqual([m.value for m in self.app.metric], ["Passed", "Passed", "Failed", "Not reached", "Not reached", "Not reached"])
        self.assertTrue(self.app.button(key="run").disabled)
        self.assertNotIn("program.asm", self.app.selectbox(key="artifact").options)

    def test_lexical_failure_has_no_stale_assembly(self):
        self.compile()
        workspace = self.compile("@")
        self.assertFalse(workspace.compilation.succeeded)
        self.assertTrue(any("Lexical Error" in e.value for e in self.app.error))
        self.assertFalse(any(".globl main" in block.value for block in self.app.code))
        self.assertEqual([m.value for m in self.app.metric], ["Failed"]+["Not reached"]*5)

    def test_syntax_failure_retains_tokens_and_stops_downstream(self):
        workspace = self.compile("int main(){print(1;}")
        self.assertFalse(workspace.compilation.succeeded)
        self.assertTrue(any("Syntax Error" in e.value for e in self.app.error))
        self.assertEqual([m.value for m in self.app.metric], ["Passed", "Failed"]+["Not reached"]*4)
        self.assertEqual(len(self.app.dataframe), 1)
        self.assertIn("tokens.json", self.app.selectbox(key="artifact").options)
        self.assertNotIn("ast.json", self.app.selectbox(key="artifact").options)

    def test_missing_call_parenthesis_reports_the_parenthesis_in_ui(self):
        self.compile("int main(){print 1);}")
        self.assertFalse(self.app.exception)
        self.assertTrue(any("Expected '(' after 'print'" in error.value for error in self.app.error))
        self.assertFalse(any("Expected ';'" in error.value for error in self.app.error))
        self.assertTrue(self.app.button(key="run").disabled)

    def test_keyword_typo_in_ui_points_to_the_keyword(self):
        self.compile("int main(){\n    retrun 0;\n}")
        self.assertFalse(self.app.exception)
        self.assertTrue(any("Line 2, Col 5" in error.value and "keyword 'return'" in error.value
                            for error in self.app.error))
        self.assertFalse(any("Expected ';'" in error.value for error in self.app.error))

    def test_source_edit_cancels_active_run_and_discards_output(self):
        self.compile("int main(){print(7);while(true){}}")
        next(widget for widget in self.app.number_input if widget.label == "Instruction limit").set_value(1_000_000).run()
        self.app.button(key="run").click().run()
        old_job = self.app.session_state["workspace"].job
        self.app.text_area(key="source").set_value("int main(){print(9);}").run()
        old_job.join()
        workspace = self.app.session_state["workspace"]
        self.assertIsNone(workspace.job)
        self.assertIsNone(workspace.compilation)
        self.assertEqual(old_job.snapshot().result.status.value, "cancelled")
        self.assertFalse(self.app.exception)

    def test_runtime_error_preserves_stdout_and_assembly(self):
        self.compile("int main(){print(7);print(1/input());}")
        self.app.text_area(key="runtime_input").set_value("0\n").run()
        result = self.run_program()
        self.assertEqual(result.stdout, "7\n")
        self.assertTrue(any("Division by zero" in e.value for e in self.app.error))
        self.assertTrue(any(".globl main" in block.value for block in self.app.code))

    def test_compare_displays_two_successful_runs(self):
        self.compile()
        result = self.run_program(compare=True)
        self.assertEqual(result.outcome.value, "equivalent")
        self.assertEqual(sum(block.value == "120" for block in self.app.code), 2)
        self.assertTrue(any("behavior match" in e.value for e in self.app.success))

    def test_matching_runtime_errors_are_not_displayed_as_completed_programs(self):
        self.compile("int main(){1/0;}")
        result = self.run_program(compare=True)
        self.assertEqual(result.outcome.value, "equivalent")
        self.assertEqual(sum("Division by zero" in e.value for e in self.app.error), 2)
        self.assertFalse(any(e.value == "Program completed" for e in self.app.success))

    def test_stop_cancels_running_program(self):
        self.compile("int main(){print(7);while(true){}}")
        next(widget for widget in self.app.number_input if widget.label == "Instruction limit").set_value(1_000_000).run()
        self.app.button(key="run").click().run()
        self.assertFalse(self.app.button(key="stop").disabled)
        workspace = self.app.session_state["workspace"]
        self.app.button(key="stop").click().run()
        workspace.job.join()
        self.app.run()
        self.assertFalse(self.app.exception)
        self.assertEqual(workspace.job.snapshot().result.status.value, "cancelled")
        self.assertTrue(any(e.value == "Execution stopped" for e in self.app.warning))

    def test_artifact_selection_does_not_recompile(self):
        workspace = self.compile()
        compilation = workspace.compilation
        with patch("mini_c.dashboard.compile_mips") as compile_again:
            self.app.selectbox(key="artifact").select("program.asm").run()
            self.app.run()
            compile_again.assert_not_called()
        self.assertIs(workspace.compilation, compilation)
        self.assertFalse(self.app.exception)

    def test_oversized_source_reports_error_without_traceback(self):
        self.compile()
        self.compile("x"*(MAX_DOCUMENT_BYTES+1))
        self.assertTrue(any("128 KiB" in e.value for e in self.app.error))
        self.assertIsNone(self.app.session_state["workspace"].compilation)
        self.assertTrue(self.app.button(key="run").disabled)

    def test_oversized_input_clears_old_runtime_and_disables_run(self):
        workspace = self.compile()
        self.run_program()
        self.app.text_area(key="runtime_input").set_value("x"*(MAX_DOCUMENT_BYTES+1)).run()
        self.assertFalse(self.app.exception)
        self.assertIsNone(workspace.job)
        self.assertTrue(self.app.button(key="run").disabled)
        self.assertTrue(any("128 KiB" in e.value for e in self.app.error))

    def test_independent_browser_sessions_do_not_share_results(self):
        self.compile()
        other = AppTest.from_file(str(APP), default_timeout=10).run()
        self.assertIsNone(other.session_state["workspace"].compilation)
        self.assertIsNot(self.app.session_state["workspace"], other.session_state["workspace"])
