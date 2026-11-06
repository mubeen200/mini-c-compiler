"""Phase-4 pipeline boundaries and independently authored TAC artifacts."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mini_c.compiler_types import CompilerError, Diagnostic, Phase, SourceLocation, SourceSpan
from mini_c.pipeline import compile_to_tac
from mini_c.tac_format import format_tac


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures"


class TACPipelineTests(unittest.TestCase):
    def test_success_has_four_stages_and_self_contained_program(self):
        result = compile_to_tac("int main(){}")
        self.assertTrue(result.succeeded)
        self.assertEqual([phase.phase for phase in result.phases],
                         [Phase.LEXICAL, Phase.SYNTAX, Phase.SEMANTIC, Phase.INTERMEDIATE])
        self.assertIsNotNone(result.semantic_result)
        self.assertEqual(result.phases[-1].artifact["program"], result.tac_program.to_dict())
        json.dumps(result.to_dict(), allow_nan=False)

    def test_prior_errors_do_not_invoke_lowering(self):
        for source, phase in [("@", Phase.LEXICAL), ("int main(){", Phase.SYNTAX),
                              ("int main(){missing=1;}", Phase.SEMANTIC)]:
            with self.subTest(phase=phase), patch("mini_c.pipeline.generate_tac") as lowerer:
                result = compile_to_tac(source)
                lowerer.assert_not_called()
                self.assertFalse(result.succeeded)
                self.assertIsNone(result.tac_program)
                self.assertEqual(result.diagnostics[0].phase, phase)
                self.assertNotIn(Phase.INTERMEDIATE, [r.phase for r in result.phases])

    def test_lowering_diagnostic_keeps_successful_frontend_artifacts(self):
        point = SourceLocation(1, 1)
        diagnostic = Diagnostic(Phase.INTERMEDIATE, "Cannot lower source", SourceSpan(point, point))
        with patch("mini_c.pipeline.generate_tac", side_effect=CompilerError(diagnostic)):
            result = compile_to_tac("int main(){}")
        self.assertFalse(result.succeeded)
        self.assertIsNone(result.tac_program)
        self.assertIsNotNone(result.semantic_result)
        self.assertEqual(len(result.phases), 4)
        self.assertTrue(all(r.succeeded for r in result.phases[:3]))
        self.assertEqual(result.diagnostics, (diagnostic,))
        self.assertIsNone(result.phases[-1].artifact)

    def test_repeated_lowering_resets_labels_and_temporaries(self):
        source = "int main(){int i=0;while(i<2)i++;return i;}"
        first = compile_to_tac(source).tac_program.to_dict()
        compile_to_tac("int main(){return input();}")
        self.assertEqual(compile_to_tac(source).tac_program.to_dict(), first)

    def test_long_accepted_expression_lowers_and_exports(self):
        source = "int main(){return " + "+".join(["1"] * 120) + ";}"
        result = compile_to_tac(source)
        self.assertTrue(result.succeeded, result.diagnostics)
        json.dumps(result.to_dict(), allow_nan=False)
        self.assertEqual(sum(row["operator"] == "+" for row in result.tac_program.to_quadruples()), 119)


class TACCLITests(unittest.TestCase):
    def run_cli(self, *arguments, source=None):
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(ROOT / "src")
        return subprocess.run(
            [sys.executable, "-m", "mini_c", "tac", *arguments], input=source,
            cwd=ROOT, env=environment, text=True, capture_output=True, timeout=10,
        )

    def test_default_text_matches_independent_fixture(self):
        path = FIXTURES / "valid" / "tac_basic.c"
        result = self.run_cli(str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, path.with_suffix(".tac.txt").read_text())
        self.assertEqual(result.stderr, "")
        self.assertEqual(format_tac(compile_to_tac(path.read_text()).tac_program) + "\n", result.stdout)

    def test_json_quadruples_match_independent_fixture(self):
        path = FIXTURES / "valid" / "tac_basic.c"
        result = self.run_cli(str(path), "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        data = json.loads(result.stdout)
        self.assertEqual(data["quadruples"], json.loads(path.with_suffix(".quadruples.json").read_text()))
        self.assertEqual(data["program"]["entry_point"], "s0")
        self.assertEqual(data["program"]["functions"][0]["local_ids"], ["s1", "s2"])

    def test_quadruple_table_has_required_columns_and_instruction_rows(self):
        result = self.run_cli("-", "--format", "quadruples", source="int main(){return 0;}")
        self.assertEqual(result.returncode, 0, result.stderr)
        for heading in ["Index", "Operator", "Arg1", "Arg2", "Result"]:
            self.assertIn(heading, result.stdout.splitlines()[0])
        self.assertEqual(len(result.stdout.splitlines()), 3)

    def test_all_prior_phase_diagnostics_remain_exact_with_no_output(self):
        for filename in ["lexer_invalid_character", "parser_missing_semicolon", "semantic_undeclared"]:
            for output_format in ["text", "json", "quadruples"]:
                with self.subTest(filename=filename, output_format=output_format):
                    path = FIXTURES / "invalid" / (filename + ".c")
                    result = self.run_cli(str(path), "--format", output_format)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(result.stderr, path.with_suffix(".error.txt").read_text())
                    self.assertNotIn("Traceback", result.stderr)

    def test_tac_demo_exports_every_format(self):
        for output_format in ["text", "json", "quadruples"]:
            with self.subTest(output_format=output_format):
                result = self.run_cli(str(ROOT / "examples" / "tac_demo.c"), "--format", output_format)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(result.stdout)

    def test_global_float_special_values_are_strict_json(self):
        result = self.run_cli("-", "--format", "json", source="float g=3.0e38*2.0;int main(){print(g);}")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["quadruples"][0]["arg1"]["value"], {"float_special": "inf"})

    def test_missing_file_encoding_and_usage_errors(self):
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
