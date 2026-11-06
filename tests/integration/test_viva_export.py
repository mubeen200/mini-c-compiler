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
    def invoke(self, directory, output):
        return subprocess.run([sys.executable, str(ROOT / "scripts/export_viva.py"), "--output-dir", str(output)],
                              cwd=directory, env=dict(os.environ, PYTHONPATH=str(ROOT / "src")),
                              text=True, capture_output=True, check=False)

    def test_verified_bundle_has_exact_source_artifacts_and_expected_behavior(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "bundle"
            result = self.invoke(directory, output)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("separate check", result.stdout)
            source = (ROOT / "examples/viva_demo.c").read_bytes()
            self.assertEqual((output / "program.c").read_bytes(), source)
            verification = json.loads((output / "verification.json").read_text())
            self.assertEqual(verification["source_sha256"], hashlib.sha256(source).hexdigest())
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

    def test_invalid_output_directory_fails_without_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "file"
            target.write_text("keep")
            result = self.invoke(directory, target)
            self.assertEqual(result.returncode, 2)
            self.assertIn("[Acceptance Error]", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(target.read_text(), "keep")
