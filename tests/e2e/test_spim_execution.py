"""Native SPIM runs are distinct from actual QtSPIM GUI validation."""

import json
import os
from pathlib import Path
import shutil
import unittest

from mini_c.codegen_mips import MIPSOptions
from mini_c.mips_simulator import run_spim
from mini_c.pipeline import compile_optimized
from tests.e2e.target_cases import TargetExecutionChecks


SPIM = shutil.which(os.environ.get("SPIM_EXECUTABLE", "spim"))
ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(SPIM, "Install native SPIM or set SPIM_EXECUTABLE for real simulator tests")
class SPIMExecutionTests(TargetExecutionChecks, unittest.TestCase):
    def run_target(self, program, inputs="", **kwargs):
        return run_spim(program, inputs, executable=SPIM, **kwargs)

    def test_target_limits_do_not_report_success(self):
        program = compile_optimized("int f(int n){return f(n+1);}int main(){return f(0);}").optimized_program
        result = self.run_target(program, options=MIPSOptions(max_stack_bytes=512))
        self.assertEqual(result.status, "resource_limit", result.to_dict())
        program = compile_optimized("int main(){while(true){}}").optimized_program
        result = self.run_target(program, timeout=0.2)
        self.assertEqual(result.status, "resource_limit", result.to_dict())
        program = compile_optimized("int main(){print(input());}").optimized_program
        result = self.run_target(program, "12345\n", options=MIPSOptions(max_input_line_length=4))
        self.assertEqual(result.status, "resource_limit", result.to_dict())

    def test_viva_fixture_matches_both_programs_and_branch_modes(self):
        source = ROOT / "examples/viva_demo.c"
        expected = json.loads(source.with_suffix(".expected.json").read_text())
        inputs = source.with_suffix(".input.txt").read_text()
        for delayed in (True, False):
            self.check_program(source.read_text(), expected["stdout"], expected["return_value"],
                               inputs, expected["input_consumed"], delayed=delayed)
