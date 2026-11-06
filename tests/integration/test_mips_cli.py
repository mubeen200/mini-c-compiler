"""Assembly export and real-target command boundaries without a required JAR."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


class MIPSCLITests(unittest.TestCase):
    def invoke(self, *args, source="int main(){print(2+3);return 7;}"):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
        return subprocess.run([sys.executable, "-m", "mini_c", *args], input=source,
                              text=True, capture_output=True, cwd=ROOT, env=env, check=False)

    def test_assembly_stdout(self):
        result = self.invoke("mips", "-")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(".globl main", result.stdout)
        self.assertNotIn("li $a0, 30", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_json_metadata(self):
        result = self.invoke("mips", "-", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["source_map"])
        self.assertTrue(data["frames"])
        self.assertFalse(data["report_enabled"])

    def test_original_and_optimized_exports_differ(self):
        before = self.invoke("mips", "-", "--original")
        after = self.invoke("mips", "-")
        self.assertEqual((before.returncode, after.returncode), (0, 0))
        self.assertNotEqual(before.stdout, after.stdout)

    def test_saved_export(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "program.asm"
            result = self.invoke("mips", "-", "--output", str(target))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertIn(".globl main", target.read_text())

    def test_failed_compile_does_not_replace_existing_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "program.asm"
            target.write_text("keep")
            result = self.invoke("mips", "-", "--output", str(target), source="int main(){missing=1;}")
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, "")
            self.assertEqual(target.read_text(), "keep")

    def test_failed_compile_stops_before_simulator(self):
        result = self.invoke("mars", "-", "--mars-jar", "/missing.jar", source="@")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Lexical Error", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_missing_jar_is_setup_error(self):
        result = self.invoke("mars", "-", "--mars-jar", "/missing.jar", "--format", "json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "unavailable")
        self.assertIn("MARS_JAR", result.stderr)

    def test_conflicting_stdin(self):
        result = self.invoke("mars", "-", "--input-file", "-")
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot both read stdin", result.stderr)

    def test_invalid_limits(self):
        for args in [("--max-steps", "0"), ("--timeout", "-1"), ("--timeout", "nan"), ("--timeout", "inf")]:
            result = self.invoke("mars", "-", *args)
            self.assertEqual(result.returncode, 2)

    def test_missing_source_and_output_directory(self):
        self.assertEqual(self.invoke("mips", "/missing-source.c").returncode, 2)
        self.assertEqual(self.invoke("mips", "-", "--output", "/missing-directory/program.asm").returncode, 2)
