"""Target contracts, resource checks, artifact maps, and simulator failures."""

from dataclasses import replace
import json
import subprocess
import unittest
from unittest.mock import patch

from mini_c.codegen_mips import MIPSOptions, generate_mips
from mini_c.compiler_types import CompilerError, Phase
from mini_c.mips_simulator import _decode_report, run_mars
from mini_c.pipeline import compile_mips, compile_optimized


class MIPSContractTests(unittest.TestCase):
    def program(self, source="int main(){print(input()+1);return 7;}"):
        result = compile_optimized(source)
        self.assertTrue(result.succeeded, result.diagnostics)
        return result.optimized_program

    def test_six_phases_and_json_export(self):
        result = compile_mips("int main(){return 3;}")
        self.assertTrue(result.succeeded)
        self.assertEqual(len(result.phases), 6)
        self.assertEqual(result.phases[-1].phase, Phase.CODE_GENERATION)
        json.dumps(result.to_dict(), allow_nan=False)
        self.assertIn(".globl main", result.mips_artifact.assembly)

    def test_frontend_failure_stops_target_generation(self):
        with patch("mini_c.pipeline.generate_mips") as generate:
            for source in ("@", "int main(){", "int main(){return missing;}"):
                self.assertFalse(compile_mips(source).succeeded)
            generate.assert_not_called()

    def test_codegen_failure_preserves_five_successful_phases(self):
        result = compile_mips("int main(){int a[10];return a[0];}", options=MIPSOptions(max_frame_bytes=8))
        self.assertFalse(result.succeeded)
        self.assertEqual(len(result.phases), 6)
        self.assertIsNotNone(result.optimization_result)
        self.assertEqual(result.diagnostics[0].code, "MIPS_STORAGE_LIMIT")

    def test_invalid_ir_rejected(self):
        with self.assertRaises(ValueError):
            generate_mips(replace(self.program(), entry_point="missing"))

    def test_options_reject_invalid_limits(self):
        for name in ("max_frame_bytes", "max_global_bytes", "max_stack_bytes", "max_input_line_length"):
            for value in (0, -1, True, 1.5, 2**31):
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    MIPSOptions(**{name: value})

    def test_global_storage_limit(self):
        with self.assertRaises(CompilerError):
            generate_mips(self.program("int a[10];int main(){return a[0];}"), options=MIPSOptions(max_global_bytes=8))

    def test_all_transfers_have_explicit_delay_slots(self):
        source = "int f(int n){if(n)return f(n-1);return 0;}int main(){print(f(input()));print(1.0<input());}"
        lines = generate_mips(self.program(source)).assembly.splitlines()
        for index, line in enumerate(lines):
            if line.split(" ")[0] in {"j", "jal", "jr", "beq", "bne", "bltz", "blez", "bc1t", "bc1f"}:
                self.assertEqual(lines[index+1], "nop", line)

    def test_source_map_covers_every_instruction_in_quadruple_order(self):
        program = self.program()
        artifact = generate_mips(program)
        rows = program.to_quadruples()
        self.assertEqual([r.tac_index for r in artifact.source_map], list(range(len(rows))))
        for row in artifact.source_map:
            self.assertLessEqual(row.assembly_start_line, row.assembly_end_line)
            self.assertIn(f"# TAC {row.tac_index}:", artifact.assembly.splitlines()[row.assembly_start_line-1])

    def test_frames_have_unique_aligned_slots_and_array_space(self):
        artifact = generate_mips(self.program("int f(int n){int a[4];a[0]=n;return a[0]+input();}int main(){return f(2);}"))
        for frame in artifact.frames:
            self.assertEqual(frame.local_bytes % 8, 0)
            offsets = list(frame.offsets.values())
            self.assertEqual(len(offsets), len(set(offsets)))
            self.assertTrue(all(-frame.local_bytes <= n < 0 and n % 4 == 0 for n in offsets))

    def test_large_offsets_use_full_width_address_materialization(self):
        arrays = "".join(f"int a{i}[1024];" for i in range(10))
        assembly = generate_mips(self.program("int main(){" + arrays + "int x=input();a0[0]=x;return a0[0];}" )).assembly
        self.assertIn("addu $t4, $fp, $t9", assembly)
        self.assertIn("li $t9, -", assembly)

    def test_ordinary_exports_do_not_emit_report(self):
        artifact = generate_mips(self.program())
        self.assertFalse(artifact.report_enabled)
        self.assertNotIn("li $a0, 30", artifact.assembly)
        self.assertIn("li $a0, 30", generate_mips(self.program(), options=MIPSOptions(report=True)).assembly)

    def test_deterministic_generation_does_not_mutate_tac(self):
        program = self.program()
        before = program.to_dict()
        self.assertEqual(generate_mips(program), generate_mips(program))
        self.assertEqual(before, program.to_dict())

    def test_missing_simulator_is_explicit(self):
        self.assertEqual(run_mars(self.program(), jar_path="/missing/mars.jar").status, "unavailable")

    def test_invalid_simulator_limits(self):
        for kwargs in ({"max_steps": 0}, {"timeout": 0}, {"timeout": float("nan")}, {"timeout": float("inf")}):
            with self.assertRaises(ValueError):
                run_mars(self.program(), **kwargs)

    def test_absent_report_cannot_count_as_success(self):
        artifact = generate_mips(self.program())
        self.assertEqual(_decode_report("7\n", "step limit", artifact).status, "inconclusive")

    def test_report_separates_partial_output_and_exact_source_span(self):
        artifact = generate_mips(self.program())
        result = _decode_report("7\n[Runtime Error at Line 1, Col 1]: Division by zero\n\x1eMINIC_REPORT 0 1 1 0\n", "", artifact)
        self.assertEqual((result.status, result.stdout, result.input_consumed), ("runtime_error", "7\n", 1))
        self.assertEqual(result.span, artifact.source_map[0].span)
        self.assertIsNone(result.return_value)

    def test_stack_report_is_resource_limit(self):
        artifact = generate_mips(self.program())
        result = _decode_report("[Runtime Error at Line 1, Col 1]: Target stack limit exceeded\n\x1eMINIC_REPORT 0 8 0 0\n", "", artifact)
        self.assertEqual(result.status, "resource_limit")

    def test_simulator_timeout_is_controlled(self):
        with patch("mini_c.mips_simulator.Path.is_file", return_value=True), patch(
            "mini_c.mips_simulator.subprocess.run", side_effect=subprocess.TimeoutExpired("java", 1)
        ):
            self.assertEqual(run_mars(self.program()).status, "resource_limit")

    def test_simulator_launch_failure_is_controlled(self):
        with patch("mini_c.mips_simulator.Path.is_file", return_value=True), patch(
            "mini_c.mips_simulator.subprocess.run", side_effect=FileNotFoundError("java")
        ):
            self.assertEqual(run_mars(self.program()).status, "unavailable")

    def test_assembler_errors_are_not_runtime_success(self):
        with patch("mini_c.mips_simulator.Path.is_file", return_value=True), patch(
            "mini_c.mips_simulator.subprocess.run", return_value=subprocess.CompletedProcess([], 2, "", "bad assembly")
        ):
            result = run_mars(self.program())
            self.assertEqual(result.status, "simulator_error")
            self.assertEqual(result.simulator_stderr, "bad assembly")
