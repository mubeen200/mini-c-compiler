"""Session state, real worker behavior, cancellation, and exported artifacts."""

import csv
from dataclasses import replace
import io
import json
import time
from types import SimpleNamespace
import unittest
import zipfile

from mini_c.compiler_types import Phase
from mini_c.dashboard import (
    DEFAULT_SOURCE, EXAMPLES, MAX_DOCUMENT_BYTES, DashboardSession, read_document, snapshot_tree,
)
from mini_c.runner import ComparisonOutcome
from mini_c.tac_vm import ExecutionLimits, ExecutionStatus
from mini_c.ui_dashboard import _load_upload


class DashboardTests(unittest.TestCase):
    def workspace(self, source=DEFAULT_SOURCE):
        workspace = DashboardSession(source)
        self.assertTrue(workspace.compile().succeeded)
        return workspace

    def wait(self, job):
        self.addCleanup(job.cancel)
        self.addCleanup(job.join)
        job.join()
        snapshot = job.snapshot()
        self.assertFalse(snapshot.running)
        self.assertIsNone(snapshot.error)
        return snapshot

    def test_six_phases_are_retained_without_executing(self):
        workspace = self.workspace()
        self.assertEqual(len(workspace.compilation.phases), 6)
        self.assertIsNone(workspace.job)
        self.assertIn("program.asm", [d.name for d in workspace.downloads])

    def test_source_edits_clear_all_artifacts_and_execution(self):
        workspace = self.workspace()
        self.wait(workspace.start())
        workspace.set_source("int main(){return 2;}")
        self.assertIsNone(workspace.compilation)
        self.assertIsNone(workspace.job)
        self.assertEqual(workspace.downloads, ())

    def test_unchanged_source_does_not_compile_or_clear(self):
        workspace = self.workspace()
        compilation = workspace.compilation
        workspace.set_source(workspace.source)
        self.assertIs(workspace.compilation, compilation)

    def test_input_change_clears_runtime_and_retains_compilation(self):
        workspace = self.workspace()
        self.wait(workspace.start())
        compilation = workspace.compilation
        workspace.configure_runtime("4\n", workspace.mode, workspace.limits)
        self.assertIsNone(workspace.job)
        self.assertIs(workspace.compilation, compilation)
        self.assertTrue(workspace.downloads)

    def test_mode_and_limits_changes_clear_results(self):
        workspace = self.workspace()
        self.wait(workspace.start())
        workspace.configure_runtime(workspace.input_text, "original", workspace.limits)
        self.assertIsNone(workspace.job)
        self.wait(workspace.start())
        workspace.configure_runtime(workspace.input_text, "original", replace(workspace.limits, max_steps=10))
        self.assertIsNone(workspace.job)

    def test_unchanged_runtime_settings_retain_results(self):
        workspace = self.workspace()
        job = workspace.start()
        self.wait(job)
        workspace.configure_runtime(workspace.input_text, workspace.mode, workspace.limits)
        self.assertIs(workspace.job, job)

    def test_bad_source_preserves_only_successful_upstream_artifacts(self):
        workspace = self.workspace()
        workspace.set_source("int main(){return missing;}")
        result = workspace.compile()
        self.assertFalse(result.succeeded)
        self.assertEqual(result.diagnostics[0].phase, Phase.SEMANTIC)
        names = {d.name for d in workspace.downloads}
        self.assertIn("ast.json", names)
        self.assertNotIn("program.asm", names)
        self.assertNotIn("symbols.json", names)
        self.assertIn("Program", next(d.data.decode() for d in workspace.downloads if d.name == "ast.txt"))
        with self.assertRaises(ValueError):
            workspace.start()

    def test_failed_recompile_cannot_leave_old_success(self):
        workspace = self.workspace()
        workspace.set_source("@")
        self.assertFalse(workspace.compile().succeeded)
        self.assertNotIn("ast.json", {d.name for d in workspace.downloads})
        self.assertNotIn("program.asm", {d.name for d in workspace.downloads})

    def test_run_both_tac_versions_with_expected_result(self):
        for mode in ("original", "optimized"):
            workspace = self.workspace()
            workspace.configure_runtime("5\n", mode, workspace.limits)
            snapshot = self.wait(workspace.start())
            self.assertEqual(snapshot.stdout, "120\n")
            self.assertEqual(snapshot.result.stdout, snapshot.stdout)
            self.assertEqual(snapshot.result.status, ExecutionStatus.COMPLETED)
            self.assertEqual(snapshot.result.input_consumed, 1)

    def test_run_twice_starts_fresh_globals_and_input(self):
        workspace = self.workspace("int g;int main(){g++;print(g);print(input());}")
        workspace.configure_runtime("7\n", "optimized", workspace.limits)
        for _ in range(2):
            snapshot = self.wait(workspace.start())
            self.assertEqual(snapshot.stdout, "1\n7\n")

    def test_runtime_error_retains_partial_stdout_and_compilation(self):
        workspace = self.workspace("int main(){print(7);print(1/input());}")
        workspace.configure_runtime("0\n", "optimized", workspace.limits)
        snapshot = self.wait(workspace.start())
        self.assertEqual(snapshot.stdout, "7\n")
        self.assertEqual(snapshot.result.status, ExecutionStatus.RUNTIME_ERROR)
        self.assertIn("Division by zero", str(snapshot.result.diagnostics[0]))
        self.assertTrue(workspace.compilation.succeeded)

    def test_background_output_is_available_before_completion_and_stop_works(self):
        workspace = self.workspace("int main(){print(7);while(true){}}")
        workspace.configure_runtime("", "original", ExecutionLimits(max_steps=10_000_000))
        job = workspace.start()
        self.addCleanup(job.cancel)
        self.addCleanup(job.join)
        deadline = time.monotonic() + 3
        while not job.snapshot().stdout and time.monotonic() < deadline:
            time.sleep(0.001)
        self.assertEqual(job.snapshot().stdout, "7\n")
        self.assertTrue(job.running)
        job.cancel()
        snapshot = self.wait(job)
        self.assertEqual(snapshot.result.status, ExecutionStatus.CANCELLED)

    def test_edits_cancel_active_job_without_publishing_its_result(self):
        workspace = self.workspace("int main(){while(true){}}")
        workspace.configure_runtime("", "original", ExecutionLimits(max_steps=10_000_000))
        old_job = workspace.start()
        workspace.set_source("int main(){print(9);}")
        self.assertIsNone(workspace.job)
        self.assertIsNone(workspace.compilation)
        self.assertEqual(self.wait(old_job).result.status, ExecutionStatus.CANCELLED)
        workspace.compile()
        self.assertEqual(self.wait(workspace.start()).stdout, "9\n")

    def test_resource_limit_is_controlled(self):
        workspace = self.workspace("int main(){while(true){}}")
        workspace.configure_runtime("", "optimized", ExecutionLimits(max_steps=10))
        result = self.wait(workspace.start()).result
        self.assertEqual(result.status, ExecutionStatus.RESOURCE_LIMIT)

    def test_comparison_preserves_matching_failure_as_equivalence(self):
        workspace = self.workspace("int main(){print(7);1/input();}")
        workspace.configure_runtime("0\n", "optimized", workspace.limits)
        result = self.wait(workspace.start(compare=True)).result
        self.assertEqual(result.outcome, ComparisonOutcome.EQUIVALENT)
        self.assertEqual(result.original.status, ExecutionStatus.RUNTIME_ERROR)
        self.assertEqual(result.optimized.stdout, "7\n")

    def test_comparison_can_be_cancelled(self):
        workspace = self.workspace("int main(){while(true){}}")
        workspace.configure_runtime("", "original", ExecutionLimits(max_steps=10_000_000))
        job = workspace.start(compare=True)
        job.cancel()
        result = self.wait(job).result
        self.assertEqual(result.outcome, ComparisonOutcome.INCONCLUSIVE)
        self.assertEqual(result.original.status, ExecutionStatus.CANCELLED)
        self.assertEqual(result.optimized.status, ExecutionStatus.CANCELLED)

    def test_cannot_start_overlapping_jobs(self):
        workspace = self.workspace("int main(){while(true){}}")
        workspace.configure_runtime("", "original", ExecutionLimits(max_steps=10_000_000))
        job = workspace.start()
        with self.assertRaises(ValueError):
            workspace.start()
        job.cancel()
        self.wait(job)

    def test_sessions_are_isolated(self):
        first, second = self.workspace(), self.workspace()
        first.set_source("@")
        self.assertTrue(second.compilation.succeeded)
        self.assertEqual(self.wait(second.start()).stdout, "120\n")

    def test_upload_utf8_bom_size_and_invalid_encoding(self):
        self.assertEqual(read_document(b"\xef\xbb\xbfint main(){}"), "int main(){}")
        for data in (b"\xff", b"a"*(MAX_DOCUMENT_BYTES+1)):
            with self.assertRaises(ValueError):
                read_document(data)

    def test_oversized_source_clears_prior_artifacts(self):
        workspace = self.workspace()
        workspace.set_source("a"*(MAX_DOCUMENT_BYTES+1))
        with self.assertRaises(ValueError):
            workspace.compile()
        self.assertIsNone(workspace.compilation)
        self.assertEqual(workspace.downloads, ())

    def test_oversized_input_and_invalid_mode_are_rejected(self):
        workspace = self.workspace()
        with self.assertRaises(ValueError):
            workspace.configure_runtime("x"*(MAX_DOCUMENT_BYTES+1), "original", workspace.limits)
        with self.assertRaises(ValueError):
            workspace.configure_runtime("", "missing", workspace.limits)

    def test_download_archive_matches_individual_artifacts(self):
        workspace = self.workspace()
        downloads = {item.name: item for item in workspace.downloads}
        archive = zipfile.ZipFile(io.BytesIO(downloads["artifacts.zip"].data))
        self.assertEqual(set(archive.namelist()), set(downloads)-{"artifacts.zip"})
        for name in archive.namelist():
            self.assertEqual(archive.read(name), downloads[name].data)
        self.assertEqual(downloads["program.asm"].data.decode(), workspace.compilation.mips_artifact.assembly)
        self.assertEqual(downloads["program.c"].data.decode(), workspace.source)
        tokens = list(csv.DictReader(io.StringIO(downloads["tokens.csv"].data.decode())))
        self.assertEqual(tokens[0]["token_type"], "INT")
        self.assertEqual(json.loads(downloads["compilation.json"].data)["succeeded"], True)
        self.assertIn("inferred_type='int'", snapshot_tree(workspace.compilation.phases[2].artifact["ast"]))

    def test_all_built_in_examples_have_independent_outputs(self):
        expected = {"Factorial": "120\n", "Arrays and loops": "20\n", "Types and functions": "66.5\ntrue\nC\n",
                    "Optimization": "4\n8\n5\n", "Runtime diagnostic": "7\n"}
        for name, (source, inputs) in EXAMPLES.items():
            workspace = self.workspace(source)
            workspace.configure_runtime(inputs, "optimized", workspace.limits)
            result = self.wait(workspace.start()).result
            self.assertEqual(result.stdout, expected[name], name)
            self.assertEqual(result.status, ExecutionStatus.RUNTIME_ERROR if name == "Runtime diagnostic" else ExecutionStatus.COMPLETED)

    def test_download_json_accepts_folded_nonfinite_values(self):
        workspace = self.workspace("int main(){float p=3.0e38*2.0;print(p);print(p*0.0);}")
        for item in workspace.downloads:
            if item.mime == "application/json":
                json.loads(item.data)

    def test_upload_callback_replaces_editor_and_invalidates_artifacts(self):
        workspace = self.workspace()
        state = SimpleNamespace(workspace=workspace, upload=io.BytesIO(b"int main(){return 9;}"),
                                source=workspace.source, load_error=None, action_error=None)
        _load_upload(SimpleNamespace(session_state=state))
        self.assertEqual(state.source, "int main(){return 9;}")
        self.assertEqual(workspace.source, state.source)
        self.assertIsNone(workspace.compilation)
        self.assertEqual(workspace.downloads, ())
        self.assertIsNone(state.load_error)

    def test_bad_upload_clears_artifacts_and_preserves_editable_source(self):
        workspace = self.workspace()
        state = SimpleNamespace(workspace=workspace, upload=io.BytesIO(b"\xff"),
                                source=workspace.source, load_error=None, action_error=None)
        _load_upload(SimpleNamespace(session_state=state))
        self.assertEqual(state.source, DEFAULT_SOURCE)
        self.assertIsNone(workspace.compilation)
        self.assertEqual(workspace.downloads, ())
        self.assertIn("UTF-8", state.load_error)

    def test_snapshot_tree_distinguishes_pre_post_and_array_size(self):
        workspace = self.workspace("int main(){int a[2];int i=0;print(i++);print(++i);}")
        tree = snapshot_tree(workspace.compilation.phases[1].artifact)
        self.assertIn("postfix=True", tree)
        self.assertIn("postfix=False", tree)
        self.assertIn("array_size=2", tree)
