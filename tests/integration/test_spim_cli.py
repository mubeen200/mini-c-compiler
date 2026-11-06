"""Native target CLI setup/usage and actual SPIM execution."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
SPIM = shutil.which(os.environ.get("SPIM_EXECUTABLE", "spim"))


class SPIMCLITests(unittest.TestCase):
    def invoke(self, *args, source="int main(){print(7);return 51;}"):
        return subprocess.run([sys.executable, "-m", "mini_c", "spim", *args],
                              cwd=ROOT, env=dict(os.environ, PYTHONPATH=str(ROOT/"src")),
                              input=source, text=True, capture_output=True, check=False)

    def test_missing_executable_is_setup_error(self):
        result = self.invoke("-", "--executable", "/missing/spim", "--format", "json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "unavailable")
        self.assertIn("SPIM_EXECUTABLE", result.stderr)

    def test_invalid_usage_and_limits(self):
        for args in [("--input-file", "-"), ("--timeout", "0"), ("--timeout", "nan"),
                     ("--timeout", "inf"), ("--max-steps", "100")]:
            result = self.invoke("-", *args)
            self.assertEqual(result.returncode, 2, result.stderr)

    def test_compile_failure_prevents_simulator(self):
        result = self.invoke("-", "--executable", "/missing/spim", source="@")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Lexical Error", result.stderr)

    @unittest.skipUnless(SPIM, "Install native SPIM for actual CLI execution")
    def test_viva_json_original_and_optimized(self):
        for flags in [[], ["--original", "--no-delayed-branches"]]:
            result = self.invoke("examples/viva_demo.c", "--input", "4", "--format", "json", *flags)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual((data["status"], data["return_value"], data["input_consumed"]), ("completed", 51, 1))
            lines = data["stdout"].splitlines()
            self.assertEqual(lines[:3], ["10", "21", "51"])
            self.assertEqual(float(lines[3]), 17.0)
            self.assertEqual(lines[4:], ["true", "A"])
            self.assertNotIn("SPIM Version", data["stdout"])

    @unittest.skipUnless(SPIM, "Install native SPIM for actual CLI execution")
    def test_runtime_failure_has_exact_stderr_and_prior_stdout(self):
        result = self.invoke("tests/fixtures/invalid/runtime_division_zero.c", "--input", "0")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "7\n")
        expected = (ROOT/"tests/fixtures/invalid/runtime_division_zero.error.txt").read_text()
        self.assertEqual(result.stderr, expected)
