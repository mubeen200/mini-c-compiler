"""Actual MARS execution of the shared independent target corpus."""

import os
from pathlib import Path
import unittest

from mini_c.mips_simulator import run_mars
from tests.e2e.target_cases import TargetExecutionChecks


JAR = os.environ.get("MARS_JAR", "")


@unittest.skipUnless(JAR and Path(JAR).is_file(), "Set MARS_JAR to enable real simulator tests")
class MARSExecutionTests(TargetExecutionChecks, unittest.TestCase):
    def run_target(self, program, inputs="", **kwargs):
        return run_mars(program, inputs, jar_path=JAR, **kwargs)
