"""Saved viva outcomes, including independent input-boundary expectations."""

import json
import os
from pathlib import Path
import unittest

from mini_c.pipeline import compile_mips
from mini_c.mips_simulator import run_mars
from mini_c.tac_vm import execute_tac


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "examples/viva_demo.c"
JAR = os.environ.get("MARS_JAR", "")


class VivaAcceptanceTests(unittest.TestCase):
    def check_behavior(self, source, inputs, expected):
        result = compile_mips(source)
        self.assertTrue(result.succeeded, result.diagnostics)
        self.assertEqual(len(result.phases), 6)
        self.assertTrue(result.optimization_result.changes)
        for program in (result.tac_program, result.optimized_program):
            execution = execute_tac(program, inputs)
            self.assertTrue(execution.succeeded, execution.diagnostics)
            self.assertEqual({"stdout": execution.stdout, "return_value": execution.return_value.value,
                              "input_consumed": execution.input_consumed}, expected)

    def test_saved_viva_fixture_matches_both_programs(self):
        self.check_behavior(SOURCE.read_text(), SOURCE.with_suffix(".input.txt").read_text(),
                            json.loads(SOURCE.with_suffix(".expected.json").read_text()))

    def test_viva_boundary_inputs_have_independent_expected_outputs(self):
        for inputs, stdout, returned in [
            ("-2\n", "0\n0\n5\n1.66666663\nfalse\nA\n", 5),
            ("0\n", "0\n3\n9\n3.0\ntrue\nA\n", 9),
            ("1\n", "1\n6\n15\n5.0\ntrue\nA\n", 15),
        ]:
            with self.subTest(inputs=inputs):
                self.check_behavior(SOURCE.read_text(), inputs,
                                    {"stdout": stdout, "return_value": returned, "input_consumed": 1})


@unittest.skipUnless(JAR and Path(JAR).is_file(), "Set MARS_JAR to run actual viva target validation")
class VivaMARSAcceptanceTests(unittest.TestCase):
    def test_viva_target_matches_independent_fixture_with_delay_modes(self):
        compilation = compile_mips(SOURCE.read_text())
        self.assertTrue(compilation.succeeded)
        expected = json.loads(SOURCE.with_suffix(".expected.json").read_text())
        inputs = SOURCE.with_suffix(".input.txt").read_text()
        for program in (compilation.tac_program, compilation.optimized_program):
            for delayed in (True, False):
                with self.subTest(optimized=program is compilation.optimized_program, delayed=delayed):
                    result = run_mars(program, inputs, jar_path=JAR, delayed_branches=delayed)
                    self.assertTrue(result.succeeded, result.to_dict())
                    self.assertEqual((result.stdout, result.return_value, result.input_consumed),
                                     (expected["stdout"], expected["return_value"], expected["input_consumed"]))
