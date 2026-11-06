"""Application execution/comparison APIs and command-line behavior."""

from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mini_c.constant_eval import ConstantValue
from mini_c.compiler_types import DataType, Phase
from mini_c.runner import ComparisonOutcome, compare_runs, run_source
from mini_c.tac_vm import ExecutionLimits, ExecutionStatus


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures"


class RunnerAPITests(unittest.TestCase):
    def test_runtime_is_separate_from_compilation_phases(self):
        result = run_source("int main(){print(2+3);return 7;}")
        self.assertTrue(result.succeeded)
        self.assertEqual(len(result.compilation.phases), 5)
        self.assertNotIn(Phase.RUNTIME, [p.phase for p in result.compilation.phases])
        self.assertEqual(result.execution.stdout, "5\n")
        data = json.loads(json.dumps(result.to_dict(), allow_nan=False))
        self.assertEqual(data["execution"]["return_value"]["value"], 7)

    def test_compile_failure_never_executes(self):
        for source, phase in [("@", Phase.LEXICAL), ("int main(){", Phase.SYNTAX),
                              ("int main(){missing=1;}", Phase.SEMANTIC)]:
            with self.subTest(phase=phase), patch("mini_c.runner.execute_tac") as execute:
                result = run_source(source)
                execute.assert_not_called()
                self.assertFalse(result.succeeded)
                self.assertIsNone(result.execution)
                self.assertEqual(result.diagnostics[0].phase, phase)

    def test_original_mode_skips_optimization(self):
        with patch("mini_c.runner.compile_optimized") as optimize:
            result = run_source("int main(){print(2+3);}", optimized=False)
        optimize.assert_not_called()
        self.assertTrue(result.succeeded)
        self.assertEqual(len(result.compilation.phases), 4)

    def test_runtime_failure_retains_successful_compilation_and_output(self):
        result = run_source("int main(){print(1);print(1/0);}")
        self.assertFalse(result.succeeded)
        self.assertTrue(result.compilation.succeeded)
        self.assertEqual(result.execution.stdout, "1\n")
        self.assertEqual(result.diagnostics[0].phase, Phase.RUNTIME)

    def test_comparison_compile_error_has_no_execution(self):
        with patch("mini_c.runner.execute_tac") as execute:
            result = compare_runs("int main(){return missing;}")
        execute.assert_not_called()
        self.assertEqual(result.outcome, ComparisonOutcome.COMPILE_ERROR)
        self.assertIsNone(result.original)
        self.assertIsNone(result.optimized)

    def test_comparison_does_not_confuse_matching_failures_with_completed_runs(self):
        result = compare_runs("int main(){print(1/0);}")
        self.assertTrue(result.succeeded)
        self.assertEqual(result.outcome, ComparisonOutcome.EQUIVALENT)
        self.assertFalse(result.original.succeeded)
        self.assertFalse(result.optimized.succeeded)

    def test_comparator_detects_output_return_and_consumption_mismatches(self):
        baseline = run_source("int main(){print(1);return 2;}").execution
        for changed in [replace(baseline, stdout="2\n"),
                        replace(baseline, return_value=ConstantValue(DataType.INT, 3)),
                        replace(baseline, input_consumed=1)]:
            with self.subTest(changed=changed), patch("mini_c.runner.execute_tac", side_effect=[baseline, changed]):
                self.assertEqual(compare_runs("int main(){}").outcome, ComparisonOutcome.DIFFERENT)

    def test_comparator_detects_diagnostic_mismatch(self):
        baseline = run_source("int main(){print(1/0);}").execution
        diagnostic = replace(baseline.diagnostics[0], message="Different failure")
        changed = replace(baseline, diagnostics=(diagnostic,))
        with patch("mini_c.runner.execute_tac", side_effect=[baseline, changed]):
            self.assertEqual(compare_runs("int main(){}").outcome, ComparisonOutcome.DIFFERENT)

    def test_resource_limited_comparison_is_inconclusive(self):
        result = compare_runs("int main(){print(2+3);}", limits=ExecutionLimits(max_steps=2))
        self.assertEqual(result.outcome, ComparisonOutcome.INCONCLUSIVE)
        self.assertEqual(result.original.status, ExecutionStatus.RESOURCE_LIMIT)
        self.assertEqual(result.optimized.status, ExecutionStatus.COMPLETED)

    def test_live_hooks_pass_through_source_runner(self):
        chunks = []
        result = run_source("int main(){print(1);print(2);}",
                            output=chunks.append, cancelled=lambda: bool(chunks))
        self.assertEqual(result.execution.status, ExecutionStatus.CANCELLED)
        self.assertEqual(chunks, ["1\n"])


class RunnerCLITests(unittest.TestCase):
    def run_cli(self, command, *arguments, source=None):
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(ROOT / "src")
        return subprocess.run([sys.executable, "-m", "mini_c", command, *arguments],
                              cwd=ROOT, env=environment, input=source,
                              text=True, capture_output=True, timeout=15)

    def test_runtime_demo_text_and_json_match_saved_expectations(self):
        source = ROOT / "examples/runtime_demo.c"
        inputs = ROOT / "examples/runtime_demo.input.txt"
        expected = json.loads((FIXTURES / "valid/runtime_demo.expected.json").read_text())
        text = self.run_cli("run", str(source), "--input-file", str(inputs))
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertEqual(text.stdout, expected["stdout"])
        self.assertEqual(text.stderr, "")
        result = self.run_cli("run", str(source), "--input-file", str(inputs), "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["return_value"]["value"], expected["return_value"])
        self.assertEqual(data["stdout"], expected["stdout"])
        self.assertEqual(data["input_consumed"], expected["input_consumed"])

    def test_original_flag_preserves_behavior_and_reports_actual_steps(self):
        source = FIXTURES / "valid/optimizer_basic.c"
        original = self.run_cli("run", str(source), "--original", "--format", "json")
        optimized = self.run_cli("run", str(source), "--format", "json")
        self.assertEqual(original.returncode, 0, original.stderr)
        self.assertEqual(optimized.returncode, 0, optimized.stderr)
        a, b = json.loads(original.stdout), json.loads(optimized.stdout)
        self.assertEqual(a["stdout"], "5\n")
        self.assertEqual(a["stdout"], b["stdout"])
        self.assertGreater(a["steps"], b["steps"])

    def test_text_runtime_failure_keeps_partial_output_and_exact_diagnostic(self):
        source = FIXTURES / "invalid/runtime_division_zero.c"
        for options in [(), ("--original",)]:
            with self.subTest(options=options):
                result = self.run_cli("run", str(source), "--input-file", str(source.with_suffix(".input.txt")), *options)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "7\n")
                self.assertEqual(result.stderr, source.with_suffix(".error.txt").read_text())
                self.assertNotIn("Traceback", result.stderr)

    def test_json_runtime_failure_is_structured_and_retains_partial_stdout(self):
        source = FIXTURES / "invalid/runtime_division_zero.c"
        result = self.run_cli("run", str(source), "--input", "0", "--format", "json")
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertFalse(data["succeeded"])
        self.assertEqual(data["status"], "runtime_error")
        self.assertEqual(data["stdout"], "7\n")
        self.assertEqual(data["diagnostics"][0]["code"], "RUNTIME_DIVISION_BY_ZERO")
        self.assertEqual(result.stderr, source.with_suffix(".error.txt").read_text())

    def test_compile_failures_emit_no_execution_output(self):
        for command in ["run", "compare"]:
            for filename in ["lexer_invalid_character", "parser_missing_semicolon", "semantic_undeclared"]:
                with self.subTest(command=command, filename=filename):
                    source = FIXTURES / "invalid" / (filename + ".c")
                    result = self.run_cli(command, str(source), "--format", "json")
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(result.stderr, source.with_suffix(".error.txt").read_text())

    def test_source_stdin_and_runtime_stdin_are_supported_separately(self):
        source = "int main(){print(input());}"
        from_source_stdin = self.run_cli("run", "-", "--input", "5", source=source)
        self.assertEqual(from_source_stdin.returncode, 0, from_source_stdin.stderr)
        self.assertEqual(from_source_stdin.stdout, "5\n")
        path = ROOT / "examples/runtime_demo.c"
        runtime_stdin = self.run_cli("run", str(path), "--input-file", "-", source="5\n")
        self.assertEqual(runtime_stdin.returncode, 0, runtime_stdin.stderr)
        self.assertEqual(runtime_stdin.stdout, "120\n24\n6\n150\n")

    def test_missing_or_invalid_runtime_input_file_is_an_input_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inputs.txt"
            missing = self.run_cli("run", str(ROOT / "examples/runtime_demo.c"), "--input-file", str(path))
            path.write_bytes(b"\xff")
            invalid = self.run_cli("run", str(ROOT / "examples/runtime_demo.c"), "--input-file", str(path))
        for result in [missing, invalid]:
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("[Input Error]", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_invalid_limits_or_ambiguous_stdin_are_usage_errors(self):
        for arguments in [("-", "--max-steps", "0"), ("-", "--max-call-depth", "-1"),
                          ("-", "--input-file", "-"), ("-", "--input", "1", "--input-file", "x")]:
            with self.subTest(arguments=arguments):
                result = self.run_cli("run", *arguments, source="int main(){}")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)

    def test_runtime_limits_have_distinct_exit_status(self):
        cases = [
            ("int main(){for(;;);}", ["--max-steps", "10"], "VM_STEP_LIMIT"),
            ("int f(){return f();}int main(){return f();}", ["--max-call-depth", "2"], "VM_CALL_DEPTH_LIMIT"),
            ("int main(){int a[3];}", ["--max-memory-words", "2"], "VM_MEMORY_LIMIT"),
            ("int main(){print(1);}", ["--max-output-chars", "1"], "VM_OUTPUT_LIMIT"),
            ("int main(){input();}", ["--max-input-line-length", "3", "--input", "00005"], "VM_INPUT_LINE_LIMIT"),
        ]
        for source, arguments, code in cases:
            with self.subTest(code=code):
                result = self.run_cli("run", "-", "--format", "json", *arguments, source=source)
                self.assertEqual(result.returncode, 3)
                data = json.loads(result.stdout)
                self.assertEqual(data["status"], "resource_limit")
                self.assertEqual(data["diagnostics"][0]["code"], code)
                self.assertNotIn("Traceback", result.stderr)

    def test_comparison_formats_report_observables(self):
        source = FIXTURES / "valid/optimizer_basic.c"
        text = self.run_cli("compare", str(source))
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn("Comparison: equivalent", text.stdout)
        result = self.run_cli("compare", str(source), "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["outcome"], "equivalent")
        self.assertEqual(data["original"]["stdout"], "5\n")
        self.assertEqual(data["optimized"]["stdout"], "5\n")

    def test_matching_runtime_failures_count_as_equivalent_behavior(self):
        result = self.run_cli("compare", "-", "--format", "json", source="int main(){print(1/0);}")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["outcome"], "equivalent")
        self.assertEqual(data["original"]["status"], "runtime_error")

    def test_limited_comparison_is_inconclusive(self):
        result = self.run_cli("compare", "-", "--max-steps", "2", "--format", "json", source="int main(){print(2+3);}")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(json.loads(result.stdout)["outcome"], "inconclusive")

    def test_silent_nonzero_return_and_help(self):
        result = self.run_cli("run", "-", source="int main(){return 17;}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        for command in ["run", "compare"]:
            self.assertEqual(self.run_cli(command, "--help").returncode, 0)


if __name__ == "__main__":
    unittest.main()
