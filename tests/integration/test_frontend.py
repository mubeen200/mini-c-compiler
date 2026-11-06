"""Phase transitions, independent artifacts, and semantic CLI boundaries."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mini_c.compiler_types import Phase
from mini_c.pipeline import compile_frontend


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures"


class FrontEndPipelineTests(unittest.TestCase):
    def test_success_has_three_phases_and_typed_backend_contract(self):
        result = compile_frontend("int main(){return 0;}")
        self.assertTrue(result.succeeded)
        self.assertEqual([r.phase for r in result.phases], [Phase.LEXICAL, Phase.SYNTAX, Phase.SEMANTIC])
        self.assertEqual(result.diagnostics, ())
        self.assertIsNotNone(result.semantic_result.symbol_table.resolve("main"))
        self.assertTrue(json.loads(json.dumps(result.to_dict(), allow_nan=False))["succeeded"])

    def test_lexical_failure_runs_no_later_phase(self):
        result = compile_frontend("int main(){@}")
        self.assertFalse(result.succeeded)
        self.assertEqual(len(result.phases), 1)
        self.assertEqual(result.diagnostics[0].phase, Phase.LEXICAL)
        self.assertIsNone(result.semantic_result)

    def test_syntax_failure_retains_only_successful_token_artifact(self):
        result = compile_frontend("int main(){return 0}")
        self.assertFalse(result.succeeded)
        self.assertEqual(len(result.phases), 2)
        self.assertTrue(result.phases[0].succeeded)
        self.assertIsNone(result.phases[1].artifact)
        self.assertEqual(result.diagnostics[0].phase, Phase.SYNTAX)

    def test_semantic_failure_preserves_unannotated_successful_ast(self):
        result = compile_frontend("int main(){int x=1;missing=x;}")
        self.assertFalse(result.succeeded)
        self.assertEqual(len(result.phases), 3)
        self.assertIsNone(result.semantic_result)
        syntax = result.phases[1].artifact
        function = syntax["declarations"][0]
        self.assertIsNone(function["symbol_id"])
        self.assertIsNone(function["body"]["scope_id"])
        self.assertIsNone(function["body"]["statements"][0]["symbol_id"])
        self.assertEqual(result.diagnostics[0].phase, Phase.SEMANTIC)

    def test_success_also_keeps_syntax_snapshot_separate_from_annotations(self):
        result = compile_frontend("int main(){int x=1;return x;}")
        syntax = result.phases[1].artifact["declarations"][0]
        semantic = result.phases[2].artifact["ast"]["declarations"][0]
        self.assertIsNone(syntax["symbol_id"])
        self.assertEqual(semantic["symbol_id"], "s0")

    def test_repeated_runs_do_not_leak_names_or_errors(self):
        valid = "int g;int main(){return g;}"
        first = compile_frontend(valid).to_dict()
        self.assertFalse(compile_frontend("int main(){return g;}").succeeded)
        self.assertEqual(compile_frontend(valid).to_dict(), first)

    def test_all_examples_pass_the_complete_frontend(self):
        for path in sorted((ROOT / "examples").glob("*.c")):
            with self.subTest(path=path.name):
                result = compile_frontend(path.read_text())
                self.assertTrue(result.succeeded, result.diagnostics)

    def test_long_accepted_expression_handles_all_three_phases_and_exports(self):
        source = "int g=" + "+".join(["1"] * 120) + ";int main(){return g;}"
        result = compile_frontend(source)
        self.assertTrue(result.succeeded, result.diagnostics)
        json.dumps(result.to_dict(), allow_nan=False)
        self.assertEqual(result.semantic_result.global_values["s0"].value, 120)

    def test_invalid_constant_types_are_diagnostics_not_host_exceptions(self):
        for expression in ["true+1", "true%2", "!print(1)", "false+false", "true<false"]:
            with self.subTest(expression=expression):
                result = compile_frontend(f"int g={expression};int main(){{}}")
                self.assertFalse(result.succeeded)
                self.assertEqual(result.diagnostics[0].phase, Phase.SEMANTIC)


class SemanticCLITests(unittest.TestCase):
    def run_cli(self, *arguments, source=None):
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(ROOT / "src")
        return subprocess.run(
            [sys.executable, "-m", "mini_c", "check", *arguments], input=source,
            cwd=ROOT, env=environment, text=True, capture_output=True, timeout=10,
        )

    def test_json_has_hand_authored_symbols_globals_and_annotations(self):
        path = FIXTURES / "valid" / "semantic_basic.c"
        result = self.run_cli(str(path), "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        data = json.loads(result.stdout)
        self.assertEqual(data["symbols"], json.loads(path.with_suffix(".symbols.json").read_text()))
        self.assertEqual(data["global_values"], {"s0": {"data_type": "int", "value": 5}})
        reference = data["ast"]["declarations"][1]["body"]["statements"][0]["initializer"]
        self.assertEqual((reference["symbol_id"], reference["inferred_type"]), ("s0", "int"))

    def test_symbol_table_is_default_and_tree_is_annotated(self):
        source = "int main(){int x=1;return x;}"
        table = self.run_cli("-", source=source)
        tree = self.run_cli("-", "--format", "tree", source=source)
        self.assertEqual(table.returncode, 0, table.stderr)
        self.assertIn("Identifier Name", table.stdout)
        self.assertIn("Memory Offset", table.stdout)
        self.assertEqual(tree.returncode, 0, tree.stderr)
        self.assertIn("inferred_type=int", tree.stdout)
        self.assertIn("symbol_id=s1", tree.stdout)
        self.assertIn("scope_id=1", tree.stdout)

    def test_exact_semantic_error_and_no_partial_success_artifact(self):
        path = FIXTURES / "invalid" / "semantic_undeclared.c"
        for output_format in ["table", "json", "tree"]:
            with self.subTest(output_format=output_format):
                result = self.run_cli(str(path), "--format", output_format)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, path.with_suffix(".error.txt").read_text())
                self.assertNotIn("Traceback", result.stderr)

    def test_prior_phase_error_identity_is_preserved(self):
        for filename in ["lexer_invalid_character", "parser_missing_semicolon"]:
            with self.subTest(filename=filename):
                path = FIXTURES / "invalid" / (filename + ".c")
                result = self.run_cli(str(path))
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, path.with_suffix(".error.txt").read_text())

    def test_global_float_special_values_are_exported_as_strict_json(self):
        result = self.run_cli("-", "--format", "json", source="float g=3.0e38*2.0;int main(){}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["global_values"]["s0"]["value"], {"float_special": "inf"})

    def test_bad_initializers_report_errors_without_tracebacks(self):
        for initializer in ["true+1", "1/0", "2147483648", "input()"]:
            with self.subTest(initializer=initializer):
                result = self.run_cli("-", source=f"int x={initializer};int main(){{}}")
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("[Semantic Error at Line", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_empty_source_fails_main_validation(self):
        result = self.run_cli("-", source="")
        self.assertEqual(result.returncode, 1)
        self.assertIn("main()", result.stderr)

    def test_file_errors_and_help(self):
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

    def test_semantic_demo_passes_every_export_format(self):
        for output_format in ["table", "tree", "json"]:
            with self.subTest(output_format=output_format):
                result = self.run_cli(str(ROOT / "examples" / "semantic_demo.c"), "--format", output_format)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(result.stdout)


if __name__ == "__main__":
    unittest.main()
