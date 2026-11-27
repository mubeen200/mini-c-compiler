"""Compiler artifacts and isolated execution through the dashboard's API service."""

import io
import json
import unittest
from zipfile import ZipFile

from mini_c.dashboard import DEFAULT_SOURCE
from mini_c.dashboard_server import DashboardAPI, RequestError


class DashboardAPITests(unittest.TestCase):
    def setUp(self):
        self.api = DashboardAPI()
        self.addCleanup(self.api.close)

    def execute(self, compilation, mode, stdin=""):
        result = self.api.start({"compilation_id": compilation["id"], "mode": mode, "input": stdin})
        job = self.api.execution(result["id"])
        job.join()
        return job.snapshot().result

    def test_real_compilation_includes_scope_records_and_byte_exact_artifact(self):
        source = DEFAULT_SOURCE.replace("\n", "\r\n")
        result = self.api.compile({"source": source})
        self.assertTrue(result["compilation"]["succeeded"])
        self.assertEqual(len(result["compilation"]["phases"]), 6)
        self.assertEqual(result["scopes"][0]["kind"], "global")
        self.assertEqual(result["scopes"][1]["parent_id"], 0)
        program = self.api.artifact(result["id"], "program.c")
        archive = self.api.artifact(result["id"], "artifacts.zip")
        self.assertEqual(program.data, source.encode("utf-8"))
        assembly = self.api.artifact(result["id"], "program.asm")
        self.assertEqual(result["compilation"]["phases"][-1]["artifact"], {"assembly": assembly.data.decode()})
        self.assertNotIn("mips_metadata.json", result["artifacts"])
        with ZipFile(io.BytesIO(archive.data)) as bundled:
            self.assertEqual(bundled.read("program.c"), program.data)
            self.assertEqual(bundled.read("program.asm"), assembly.data)
            self.assertEqual(json.loads(bundled.read("compilation.json")), result["compilation"])
            self.assertNotIn("mips_metadata.json", bundled.namelist())

    def test_compilation_failure_retains_earlier_artifacts_and_blocks_run(self):
        result = self.api.compile({"source": "int main(){return missing;}"})
        self.assertFalse(result["compilation"]["succeeded"])
        self.assertIn("ast.json", result["artifacts"])
        self.assertNotIn("program.asm", result["artifacts"])
        with self.assertRaisesRegex(ValueError, "Compile successfully"):
            self.api.start({"compilation_id": result["id"]})

    def test_compilations_and_runs_are_isolated(self):
        factorial = self.api.compile({"source": DEFAULT_SOURCE})
        simple = self.api.compile({"source": "int main(){print(9);}"})
        comparison = self.execute(factorial, "compare", "5\n")
        self.assertEqual(comparison.outcome, "equivalent")
        self.assertEqual(comparison.original.stdout, "120\n")
        self.assertEqual(comparison.optimized.stdout, "120\n")
        result = self.execute(simple, "original")
        self.assertEqual(result.stdout, "9\n")
        self.assertEqual(result.input_consumed, 0)

    def test_runtime_error_keeps_stdout_and_diagnostic_span(self):
        artifact = self.api.compile({"source": "int main(){print(7);print(1/input());}"})
        result = self.execute(artifact, "optimized", "0\n")
        self.assertEqual(result.status, "runtime_error")
        self.assertEqual(result.stdout, "7\n")
        self.assertEqual(result.diagnostics[0].span.start.line, 1)
        json.dumps(result.to_dict(), allow_nan=False)

    def test_unknown_handles_and_invalid_execution_limits_are_rejected(self):
        result = self.api.compile({"source": "int main(){}"})
        with self.assertRaises(RequestError):
            self.api.artifact("unknown", "program.c")
        with self.assertRaises(RequestError):
            self.api.execution("unknown")
        for limits in ({"missing": 0}, {"max_steps": True}, {"max_steps": 1_000_001}):
            with self.subTest(limits=limits), self.assertRaises(ValueError):
                self.api.start({"compilation_id": result["id"], "limits": limits})
