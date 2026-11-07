"""Standalone handover export works outside the repository working directory."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[2]


class VivaExportTests(unittest.TestCase):
    def invoke(self, directory, output, script=None):
        script = script or ROOT / "scripts/export_viva.py"
        return subprocess.run([sys.executable, str(script), "--output-dir", str(output)],
                              cwd=directory, env=dict(os.environ, PYTHONPATH=str(ROOT / "src")),
                              text=True, capture_output=True, check=False)

    def test_verified_bundle_has_exact_source_artifacts_and_expected_behavior(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "bundle"
            result = self.invoke(directory, output)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("separate check", result.stdout)
            source = (ROOT / "examples/viva_demo.c").read_bytes()
            inputs = (ROOT / "examples/viva_demo.input.txt").read_bytes()
            self.assertEqual((output / "program.c").read_bytes(), source)
            self.assertEqual((output / "input.txt").read_bytes(), inputs)
            verification = json.loads((output / "verification.json").read_text())
            self.assertEqual(verification["source_sha256"], hashlib.sha256(source).hexdigest())
            self.assertEqual(verification["input_sha256"], hashlib.sha256(inputs).hexdigest())
            expected = json.loads((ROOT / "examples/viva_demo.expected.json").read_text())
            for execution in verification["executions"].values():
                self.assertTrue(execution["succeeded"])
                self.assertEqual(execution["stdout"], expected["stdout"])
                self.assertEqual(execution["return_value"]["value"], expected["return_value"])
            compilation = json.loads((output / "compilation.json").read_text())
            self.assertEqual(len(compilation["phases"]), 6)
            with zipfile.ZipFile(output / "viva_bundle.zip") as archive:
                for name in archive.namelist():
                    self.assertEqual(archive.read(name), (output / name).read_bytes())
                self.assertTrue({"program.asm", "input.txt", "tokens.csv", "ast.json", "symbols.json",
                                 "tac.txt", "optimized_tac.txt", "verification.json"} <= set(archive.namelist()))

    def test_export_preserves_source_and_input_bytes_for_each_newline_style(self):
        source_lines = [b"int main() {", b"    int first = input();",
                        b"    int second = input();", b"    print(first + second);",
                        b"    return first + second;", b"}"]
        endings = {
            "lf": [b"\n"],
            "crlf": [b"\r\n"],
            "mixed": [b"\r\n", b"\n", b"\r"],
        }
        for name, newlines in endings.items():
            with self.subTest(newlines=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                scripts = root / "scripts"
                examples = root / "examples"
                scripts.mkdir()
                examples.mkdir()
                script = scripts / "export_viva.py"
                script.write_bytes((ROOT / "scripts/export_viva.py").read_bytes())
                source = b"".join(line + newlines[i % len(newlines)]
                                  for i, line in enumerate(source_lines))
                inputs = b"4" + newlines[0] + b"5" + newlines[-1]
                (examples / "viva_demo.c").write_bytes(source)
                (examples / "viva_demo.input.txt").write_bytes(inputs)
                expected = {"stdout": "9\n", "return_value": 9, "input_consumed": 2}
                (examples / "viva_demo.expected.json").write_text(json.dumps(expected), encoding="utf-8")
                output = root / "output"
                result = self.invoke(directory, output, script)
                self.assertEqual(result.returncode, 0, result.stderr)
                verification = json.loads((output / "verification.json").read_text())
                self.assertEqual(verification["source_sha256"], hashlib.sha256(source).hexdigest())
                self.assertEqual(verification["input_sha256"], hashlib.sha256(inputs).hexdigest())
                with zipfile.ZipFile(output / "viva_bundle.zip") as archive:
                    for filename, original in (("program.c", source), ("input.txt", inputs)):
                        self.assertEqual((output / filename).read_bytes(), original)
                        self.assertEqual(archive.read(filename), original)

    def test_invalid_output_directory_fails_without_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "file"
            target.write_text("keep")
            result = self.invoke(directory, target)
            self.assertEqual(result.returncode, 2)
            self.assertIn("[Acceptance Error]", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(target.read_text(), "keep")
