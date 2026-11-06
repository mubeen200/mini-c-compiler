"""Native simulator process boundaries, startup parsing, and failure statuses."""

import subprocess
import unittest
from unittest.mock import patch

from mini_c.mips_simulator import run_spim
from mini_c.pipeline import compile_optimized


BANNER = ("SPIM Version 8.0 of January 8, 2010\nCopyright 1990-2010, James R. Larus.\n"
          "All Rights Reserved.\nSee the file README for a full copyright notice.\n"
          "Loaded: /usr/lib/spim/exceptions.s\n")


class SPIMSimulatorTests(unittest.TestCase):
    def program(self):
        return compile_optimized("int main(){print(7);return 51;}").optimized_program

    def test_missing_executable_has_explicit_setup_status(self):
        with patch("mini_c.mips_simulator.shutil.which", return_value=None), patch(
            "mini_c.mips_simulator.subprocess.run"
        ) as execute:
            self.assertEqual(run_spim(self.program()).status, "unavailable")
            execute.assert_not_called()

    def test_timeout_must_be_positive_and_finite(self):
        for timeout in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                run_spim(self.program(), timeout=timeout)

    def test_command_and_report_keep_only_source_output(self):
        stdout = BANNER + "7\n\x1eMINIC_REPORT 51 0 1 -1\n"
        with patch("mini_c.mips_simulator.shutil.which", return_value="/usr/bin/spim"), patch(
            "mini_c.mips_simulator.subprocess.run", return_value=subprocess.CompletedProcess([], 0, stdout, "")
        ) as execute:
            result = run_spim(self.program(), "4\n")
        self.assertEqual((result.status, result.stdout, result.return_value, result.input_consumed),
                         ("completed", "7\n", 51, 1))
        command = execute.call_args.args[0]
        self.assertEqual(command[:4], ["/usr/bin/spim", "-asm", "-quiet", "-delayed_branches"])
        self.assertNotIn("-delayed_loads", command)
        self.assertEqual(execute.call_args.kwargs["input"], "4\n")
        self.assertFalse(execute.call_args.kwargs.get("shell", False))

    def test_zero_exit_without_report_is_not_success(self):
        with patch("mini_c.mips_simulator.shutil.which", return_value="/usr/bin/spim"), patch(
            "mini_c.mips_simulator.subprocess.run",
            return_value=subprocess.CompletedProcess([], 0, BANNER+"7\n", "syntax error")
        ):
            result = run_spim(self.program())
        self.assertEqual(result.status, "simulator_error")
        self.assertEqual(result.stdout, "7\n")
        self.assertEqual(result.simulator_stderr, "syntax error")

    def test_unknown_banner_and_nonzero_exit_are_not_success(self):
        report = "7\n\x1eMINIC_REPORT 51 0 0 -1\n"
        for stdout, returncode, stderr in [(report, 0, ""), (BANNER, 2, ""),
                                            (BANNER+report, 0, "parser error")]:
            with patch("mini_c.mips_simulator.shutil.which", return_value="/usr/bin/spim"), patch(
                "mini_c.mips_simulator.subprocess.run",
                return_value=subprocess.CompletedProcess([], returncode, stdout, stderr)
            ):
                self.assertEqual(run_spim(self.program()).status, "simulator_error")

    def test_wall_clock_timeout_has_resource_status(self):
        with patch("mini_c.mips_simulator.shutil.which", return_value="/usr/bin/spim"), patch(
            "mini_c.mips_simulator.subprocess.run", side_effect=subprocess.TimeoutExpired("spim", 1)
        ):
            self.assertEqual(run_spim(self.program()).status, "resource_limit")

    def test_launch_error_has_unavailable_status(self):
        with patch("mini_c.mips_simulator.shutil.which", return_value="/usr/bin/spim"), patch(
            "mini_c.mips_simulator.subprocess.run", side_effect=FileNotFoundError("spim")
        ):
            self.assertEqual(run_spim(self.program()).status, "unavailable")

    def test_reported_runtime_error_preserves_partial_output(self):
        stdout = BANNER + "7\n[Runtime Error at Line 1, Col 1]: Division by zero\n\x1eMINIC_REPORT 0 1 0 0\n"
        with patch("mini_c.mips_simulator.shutil.which", return_value="/usr/bin/spim"), patch(
            "mini_c.mips_simulator.subprocess.run", return_value=subprocess.CompletedProcess([], 0, stdout, "")
        ):
            result = run_spim(self.program(), delayed_branches=False)
        self.assertEqual((result.status, result.stdout), ("runtime_error", "7\n"))
        self.assertIn("Division by zero", result.diagnostic)
