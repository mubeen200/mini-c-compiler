"""Lexer-to-parser and process-level AST/diagnostic checks."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mini_c.ast_nodes import format_tree
from mini_c.parser import parse


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures"


class ParserCLITests(unittest.TestCase):
    def test_missing_call_parenthesis_has_actionable_stderr(self):
        result = self.run_cli("-", source="int main(){print 1);}")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "[Syntax Error at Line 1, Col 18]: Expected '(' after 'print' to start a function call but found '1'\n")

    def test_keyword_typo_has_keyword_location_and_no_partial_artifact(self):
        result = self.run_cli("-", source="int main(){\n    retrun 0;\n}")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Line 2, Col 5", result.stderr)
        self.assertIn("keyword 'return'", result.stderr)
        self.assertNotIn("Expected ';'", result.stderr)

    def run_cli(self, *arguments, source=None):
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(ROOT / "src")
        return subprocess.run(
            [sys.executable, "-m", "mini_c", "parse", *arguments], input=source,
            cwd=ROOT, env=environment, text=True, capture_output=True, timeout=10,
        )

    def test_json_matches_hand_authored_fixture(self):
        path = FIXTURES / "valid" / "parser_basic.c"
        expected = json.loads(path.with_suffix(".ast.json").read_text())
        result = self.run_cli(str(path), "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout), expected)
        self.assertEqual(parse(path.read_text()).to_dict(), expected)

    def test_default_tree_matches_hand_authored_fixture(self):
        path = FIXTURES / "valid" / "parser_basic.c"
        expected = path.with_suffix(".tree.txt").read_text()
        result = self.run_cli(str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, expected)
        self.assertEqual(result.stderr, "")

    def test_tree_and_json_have_same_node_count(self):
        path = ROOT / "examples" / "parser_demo.c"
        result = self.run_cli(str(path), "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        pending = [data]
        count = 0
        while pending:
            value = pending.pop()
            if isinstance(value, dict):
                count += "node" in value
                pending.extend(value.values())
            elif isinstance(value, list):
                pending.extend(value)
        tree = self.run_cli(str(path))
        self.assertEqual(tree.returncode, 0, tree.stderr)
        self.assertEqual(count, len(tree.stdout.splitlines()))

    def test_saved_syntax_diagnostic_is_exact_and_no_partial_output(self):
        path = FIXTURES / "invalid" / "parser_missing_semicolon.c"
        for output_format in ["tree", "json"]:
            with self.subTest(output_format=output_format):
                result = self.run_cli(str(path), "--format", output_format)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, path.with_suffix(".error.txt").read_text())
                self.assertNotIn("Traceback", result.stderr)

    def test_scanning_failure_keeps_lexical_phase(self):
        path = FIXTURES / "invalid" / "lexer_invalid_character.c"
        result = self.run_cli(str(path))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, path.with_suffix(".error.txt").read_text())

    def test_empty_stdin_parses_before_main_validation(self):
        result = self.run_cli("-", "--format", "json", source="")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["declarations"], [])

    def test_missing_file_and_invalid_encoding(self):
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

    def test_windows_source_positions_in_ast(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "windows.c"
            path.write_bytes(b"int main(){\r\n return 0;\r\n}\r\n")
            result = self.run_cli(str(path), "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        returned = data["declarations"][0]["body"]["statements"][0]
        self.assertEqual(returned["span"]["start"], {"line": 2, "column": 2})
        self.assertEqual(data["span"]["end"], {"line": 4, "column": 1})

    def test_demo_examples_parse_with_arrays_loops_and_recursion(self):
        for filename in ["lexer_demo.c", "parser_demo.c"]:
            with self.subTest(filename=filename):
                result = self.run_cli(str(ROOT / "examples" / filename))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("For", result.stdout)
                self.assertIn("array_size=3", result.stdout)
                self.assertIn("postfix=True", result.stdout)

    def test_help_and_invalid_output_format(self):
        self.assertEqual(self.run_cli("--help").returncode, 0)
        result = self.run_cli("-", "--format", "table", source="")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)

    def test_extreme_nesting_cannot_leak_tracebacks_in_either_export(self):
        for output_format in ["tree", "json"]:
            for expression in ["(" * 300 + "1" + ")" * 300, "+".join(["1"] * 2000)]:
                with self.subTest(output_format=output_format, expression=expression[:20]):
                    result = self.run_cli("-", "--format", output_format,
                                          source=f"int main(){{return {expression};}}")
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("[Syntax Error at Line", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)

    def test_accepted_large_expression_can_export_both_formats(self):
        source = "int main(){return " + "+".join(["1"] * 120) + ";}"
        for output_format in ["tree", "json"]:
            with self.subTest(output_format=output_format):
                result = self.run_cli("-", "--format", output_format, source=source)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(result.stdout)

    def test_repeated_parse_clears_previous_errors_and_state(self):
        bad = self.run_cli("-", source="int x=;")
        good = self.run_cli("-", source="int x=1;")
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertEqual(good.stderr, "")
        self.assertEqual(good.stdout, format_tree(parse("int x=1;")) + "\n")


if __name__ == "__main__":
    unittest.main()
