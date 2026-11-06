"""Phase-5 orchestration and CLI exports; no runtime engine is used."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mini_c.compiler_types import CompilerError, Diagnostic, Phase, SourceLocation, SourceSpan
from mini_c.pipeline import compile_optimized


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures"


class OptimizationPipelineTests(unittest.TestCase):
    def test_five_phase_result_keeps_original_and_optimized_programs(self):
        result = compile_optimized("int main(){print(2+3);}")
        self.assertTrue(result.succeeded)
        self.assertEqual(len(result.phases), 5)
        self.assertEqual(result.phases[-1].phase, Phase.OPTIMIZATION)
        self.assertIs(result.tac_program, result.optimization_result.original)
        self.assertIs(result.optimized_program, result.optimization_result.optimized)
        self.assertLess(len(result.optimized_program.to_quadruples()), len(result.tac_program.to_quadruples()))
        self.assertEqual(result.phases[-1].artifact, result.optimization_result.to_dict())
        json.dumps(result.to_dict(), allow_nan=False)

    def test_frontend_errors_prevent_optimization_and_preserve_phase(self):
        for source, phase in [("@", Phase.LEXICAL), ("int main(){", Phase.SYNTAX),
                              ("int main(){return missing;}", Phase.SEMANTIC)]:
            with self.subTest(phase=phase), patch("mini_c.pipeline.optimize_tac") as optimizer:
                result = compile_optimized(source)
                optimizer.assert_not_called()
                self.assertFalse(result.succeeded)
                self.assertIsNone(result.optimized_program)
                self.assertEqual(result.diagnostics[0].phase, phase)

    def test_intermediate_error_prevents_optimization(self):
        point = SourceLocation(1, 1)
        diagnostic = Diagnostic(Phase.INTERMEDIATE, "Lowering failed", SourceSpan(point, point))
        with patch("mini_c.pipeline.generate_tac", side_effect=CompilerError(diagnostic)), patch("mini_c.pipeline.optimize_tac") as optimizer:
            result = compile_optimized("int main(){}")
        optimizer.assert_not_called()
        self.assertFalse(result.succeeded)
        self.assertEqual(result.diagnostics, (diagnostic,))

    def test_optimization_error_keeps_original_tac_and_upstream_artifacts(self):
        point = SourceLocation(1, 1)
        diagnostic = Diagnostic(Phase.OPTIMIZATION, "Optimization failed", SourceSpan(point, point))
        with patch("mini_c.pipeline.optimize_tac", side_effect=CompilerError(diagnostic)):
            result = compile_optimized("int main(){}")
        self.assertFalse(result.succeeded)
        self.assertIsNotNone(result.tac_program)
        self.assertIsNone(result.optimized_program)
        self.assertEqual(len(result.phases), 5)
        self.assertTrue(all(phase.succeeded for phase in result.phases[:-1]))
        self.assertEqual(result.diagnostics, (diagnostic,))

    def test_all_examples_pass_with_independent_repeated_runs(self):
        for path in sorted((ROOT / "examples").glob("*.c")):
            with self.subTest(path=path.name):
                first = compile_optimized(path.read_text())
                self.assertTrue(first.succeeded, first.diagnostics)
                self.assertEqual(first.to_dict(), compile_optimized(path.read_text()).to_dict())


class OptimizerCLITests(unittest.TestCase):
    def run_cli(self, *arguments, source=None):
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(ROOT / "src")
        return subprocess.run(
            [sys.executable, "-m", "mini_c", "optimize", *arguments], input=source,
            cwd=ROOT, env=environment, text=True, capture_output=True, timeout=10,
        )

    def test_optimized_text_matches_independent_fixture(self):
        path = FIXTURES / "valid" / "optimizer_basic.c"
        result = self.run_cli(str(path), "--format", "text")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout, path.with_suffix(".after.txt").read_text())

    def test_json_has_both_programs_independent_expected_rows_and_log(self):
        path = FIXTURES / "valid" / "optimizer_basic.c"
        result = self.run_cli(str(path), "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["after_quadruples"], json.loads(path.with_suffix(".after.json").read_text()))
        self.assertEqual(len(data["before_quadruples"]), 6)
        self.assertEqual(len(data["after_quadruples"]), 3)
        self.assertTrue(data["log"])
        self.assertEqual(data["log"][0]["rule"], "constant_folding")
        self.assertEqual(data["log"][0]["original_index"], 0)

    def test_default_comparison_and_human_log_include_concrete_changes(self):
        path = FIXTURES / "valid" / "optimizer_basic.c"
        result = self.run_cli(str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        for text in ["Before TAC", "After TAC", "Optimization log:", "constant_folding", "original index 0", "t0 = 2 + 3 -> t0 = 5"]:
            self.assertIn(text, result.stdout)

    def test_every_export_format_handles_demo_and_stdin(self):
        for output_format in ["comparison", "text", "json", "quadruples", "log"]:
            with self.subTest(output_format=output_format):
                result = self.run_cli("-", "--format", output_format,
                                      source=(ROOT / "examples" / "optimizer_demo.c").read_text())
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(result.stdout)
                self.assertEqual(result.stderr, "")

    def test_earlier_diagnostics_remain_exact_and_no_partial_output(self):
        for filename in ["lexer_invalid_character", "parser_missing_semicolon", "semantic_undeclared"]:
            with self.subTest(filename=filename):
                path = FIXTURES / "invalid" / (filename + ".c")
                result = self.run_cli(str(path), "--format", "json")
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, path.with_suffix(".error.txt").read_text())
                self.assertNotIn("Traceback", result.stderr)

    def test_computed_nan_and_infinity_export_as_strict_json(self):
        source = "int main(){print(3.0e38*2.0);print((3.0e38*2.0)*0.0);}"
        result = self.run_cli("-", "--format", "json", source=source)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        values = [row["arg1"]["value"] for row in data["after_quadruples"] if row["operator"] == "print"]
        self.assertEqual(values, [{"float_special": "inf"}, {"float_special": "nan"}])

    def test_unchanged_source_has_empty_log_and_clear_message(self):
        result = self.run_cli("-", "--format", "log", source="int main(){return 0;}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No optimizations applied", result.stdout)

    def test_input_errors_help_and_invalid_formats(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.c"
            missing = self.run_cli(str(path))
            path.write_bytes(b"\xff")
            invalid = self.run_cli(str(path))
        for result in [missing, invalid]:
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertIn("[Input Error]", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(self.run_cli("--help").returncode, 0)
        self.assertEqual(self.run_cli("-", "--format", "tree", source="").returncode, 2)


if __name__ == "__main__":
    unittest.main()
