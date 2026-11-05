"""Process-level lexer tests; expected fixtures are written independently."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from mini_c.lexer import token_rows, tokenize


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures"


class LexerCLITests(unittest.TestCase):
    def run_cli(self, *arguments, source=None):
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(ROOT / "src")
        return subprocess.run(
            [sys.executable, "-m", "mini_c", *arguments], input=source,
            cwd=ROOT, env=environment, text=True, capture_output=True, timeout=10,
        )

    def test_json_fixture_matches_hand_authored_token_table(self):
        path = FIXTURES / "valid" / "lexer_basic.c"
        expected = json.loads(path.with_suffix(".tokens.json").read_text())
        process = self.run_cli("lex", str(path), "--format", "json")
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(process.stderr, "")
        self.assertEqual(json.loads(process.stdout), expected)
        self.assertEqual(token_rows(tokenize(path.read_text())), expected)

    def test_default_table_output_contains_headers_and_eof(self):
        process = self.run_cli("lex", "-", source="int x=2;")
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn("Token Type", process.stdout)
        self.assertIn("Literal Value", process.stdout)
        self.assertIn("EOF", process.stdout)
        self.assertEqual(process.stderr, "")

    def test_stdin_empty_source_and_boolean_json(self):
        for source, expected_count in [("", 1), ("true false", 3)]:
            with self.subTest(source=source):
                process = self.run_cli("lex", "-", "--format", "json", source=source)
                self.assertEqual(process.returncode, 0, process.stderr)
                rows = json.loads(process.stdout)
                self.assertEqual(len(rows), expected_count)
                self.assertEqual(rows[-1]["token_type"], "EOF")
                if source:
                    self.assertIs(rows[0]["literal_value"], True)
                    self.assertIs(rows[1]["literal_value"], False)

    def test_invalid_fixture_has_exact_diagnostic_no_traceback_or_partial_output(self):
        path = FIXTURES / "invalid" / "lexer_invalid_character.c"
        expected = path.with_suffix(".error.txt").read_text()
        process = self.run_cli("lex", str(path), "--format", "json")
        self.assertEqual(process.returncode, 1)
        self.assertEqual(process.stderr, expected)
        self.assertEqual(process.stdout, "")
        self.assertNotIn("Traceback", process.stderr)

    def test_malformed_input_never_emits_partial_json(self):
        for source in ["int x=12.34.56;", "int x=123abc;", "/* unclosed", '"unclosed']:
            with self.subTest(source=source):
                process = self.run_cli("lex", "-", "--format", "json", source=source)
                self.assertEqual(process.returncode, 1)
                self.assertEqual(process.stdout, "")
                self.assertNotIn("Traceback", process.stderr)
                self.assertIn("[Lexical Error at Line", process.stderr)

    def test_missing_file_is_an_input_error(self):
        with tempfile.TemporaryDirectory() as directory:
            process = self.run_cli("lex", str(Path(directory) / "missing.c"))
        self.assertEqual(process.returncode, 2)
        self.assertEqual(process.stdout, "")
        self.assertIn("[Input Error]", process.stderr)
        self.assertNotIn("Traceback", process.stderr)

    def test_invalid_utf8_is_an_input_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.c"
            path.write_bytes(b"\xff")
            process = self.run_cli("lex", str(path))
        self.assertEqual(process.returncode, 2)
        self.assertEqual(process.stdout, "")
        self.assertIn("[Input Error]", process.stderr)
        self.assertNotIn("Traceback", process.stderr)

    def test_file_crlf_preserves_positions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "windows.c"
            path.write_bytes(b"// comment\r\n\tx+=1;\r\n")
            process = self.run_cli("lex", str(path), "--format", "json")
        self.assertEqual(process.returncode, 0, process.stderr)
        rows = json.loads(process.stdout)
        self.assertEqual((rows[0]["line"], rows[0]["column"]), (2, 2))
        self.assertEqual((rows[-1]["line"], rows[-1]["column"]), (3, 1))

    def test_showcase_example_has_all_scalar_type_tokens(self):
        process = self.run_cli("lex", str(ROOT / "examples" / "lexer_demo.c"), "--format", "json")
        self.assertEqual(process.returncode, 0, process.stderr)
        kinds = {row["token_type"] for row in json.loads(process.stdout)}
        self.assertTrue({"INT", "FLOAT", "CHAR", "BOOL", "PLUS_PLUS", "PLUS_EQUAL", "AND_AND"} <= kinds)

    def test_help_version_and_invalid_command(self):
        for arguments in [(), ("--help",), ("--version",), ("lex", "--help")]:
            with self.subTest(arguments=arguments):
                self.assertEqual(self.run_cli(*arguments).returncode, 0)
        process = self.run_cli("compile", "anything.c")
        self.assertEqual(process.returncode, 2)
        self.assertNotIn("Traceback", process.stderr)


if __name__ == "__main__":
    unittest.main()
