"""VM contracts, I/O, resource controls, and runtime failure boundaries."""

from dataclasses import replace
import json
from pathlib import Path
import unittest

from mini_c.compiler_types import DataType
from mini_c.pipeline import compile_optimized, compile_to_tac
from mini_c.tac import TACOp
from mini_c.tac_vm import ExecutionLimits, ExecutionStatus, execute_tac


def program(source):
    compilation = compile_to_tac(source)
    if not compilation.succeeded:
        raise AssertionError(compilation.diagnostics)
    return compilation.tac_program


def run(source, inputs="", **options):
    return execute_tac(program(source), inputs, **options)


class VMContractTests(unittest.TestCase):
    def test_empty_main_completes_with_typed_zero_return(self):
        result = run("int main(){}")
        self.assertTrue(result.succeeded)
        self.assertEqual((result.stdout, result.return_value.value, result.return_value.data_type), ("", 0, DataType.INT))
        self.assertEqual(result.steps, 1)
        self.assertEqual(result.max_call_depth, 1)

    def test_every_scalar_output_format_including_control_characters(self):
        result = run("int main(){print(2);print(1.5);print(1.0);print(-0.0);print(true);print(false);print('A');print('\\n');print('\\0');}")
        self.assertEqual(result.stdout, "2\n1.5\n1.0\n-0.0\ntrue\nfalse\nA\n\n\n\x00\n")
        self.assertTrue(result.succeeded)
        json.dumps(result.to_dict(), allow_nan=False)

    def test_nonfinite_output_is_canonical(self):
        result = run("int main(){float p=3.0e38*2.0;print(p);print(-p);print(p*0.0);}")
        self.assertEqual(result.stdout, "inf\n-inf\nnan\n")

    def test_nonzero_program_return_does_not_imply_vm_failure(self):
        result = run("int main(){return 17;}")
        self.assertTrue(result.succeeded)
        self.assertEqual(result.return_value.value, 17)

    def test_globals_and_frames_are_fresh_for_each_execution(self):
        code = program("int g=1;int main(){g++;print(g);return g;}")
        first, second = execute_tac(code), execute_tac(code)
        self.assertEqual(first.stdout, "2\n")
        self.assertEqual(first.to_dict(), second.to_dict())

    def test_global_initialization_executes_before_main(self):
        result = run("int x=2+3;int a[2];int main(){print(x);print(a[0]);}")
        self.assertEqual(result.stdout, "5\n0\n")

    def test_void_calls_and_early_returns_resume_caller(self):
        result = run("void f(int n){if(n)return;print(1);}int main(){f(1);f(0);print(2);}")
        self.assertEqual(result.stdout, "1\n2\n")

    def test_live_output_chunks_match_retained_stdout(self):
        chunks = []
        result = run("int main(){print(1);print('A');}", output=chunks.append)
        self.assertEqual(chunks, ["1\n", "A\n"])
        self.assertEqual("".join(chunks), result.stdout)

    def test_invalid_ir_is_a_programming_error_before_execution(self):
        code = replace(program("int main(){}"), entry_point=None)
        with self.assertRaises(ValueError):
            execute_tac(code)

    def test_uninitialized_scalar_and_array_ir_report_controlled_failures(self):
        for source, opcode in [("int main(){int x;return x;}", TACOp.MOVE),
                               ("int main(){int a[1];return a[0];}", TACOp.ZERO_ARRAY)]:
            with self.subTest(source=source):
                original = program(source)
                main = original.functions[0]
                index = next(index for index, i in enumerate(main.instructions) if i.operator is opcode)
                code = main.instructions[:index] + main.instructions[index + 1:]
                result = execute_tac(replace(original, functions=(replace(main, instructions=code),)))
                self.assertEqual(result.status, ExecutionStatus.RUNTIME_ERROR)
                self.assertEqual(result.diagnostics[0].code, "RUNTIME_UNINITIALIZED")


class VMInputTests(unittest.TestCase):
    SOURCE = "int main(){int x=input();print(x);return x;}"

    def test_signed_decimal_lines_whitespace_and_no_final_newline(self):
        for text, expected in [("+12\n", 12), (" -0 \n", 0), ("00042", 42),
                               ("\t-2147483648\t\n", -2147483648), ("2147483647\r\n", 2147483647)]:
            with self.subTest(text=text):
                result = run(self.SOURCE, text)
                self.assertTrue(result.succeeded, result.diagnostics)
                self.assertEqual(result.stdout, f"{expected}\n")
                self.assertEqual(result.return_value.value, expected)
                self.assertEqual(result.input_consumed, 1)

    def test_each_input_call_consumes_one_physical_line(self):
        for newline in ["\n", "\r\n", "\r"]:
            with self.subTest(newline=repr(newline)):
                result = run("int main(){print(input()+input());}", "2" + newline + "3" + newline + "99")
                self.assertEqual(result.stdout, "5\n")
                self.assertEqual(result.input_consumed, 2)

    def test_multiple_values_or_fractional_input_on_a_line_are_rejected(self):
        for text in ["1 2\n", "1.5\n", "1e2\n", "0x10\n", "1_000\n", "++1\n", "\n", "١\n", "+\n"]:
            with self.subTest(text=text):
                result = run(self.SOURCE, text)
                self.assertEqual(result.status, ExecutionStatus.RUNTIME_ERROR)
                self.assertEqual(result.diagnostics[0].code, "RUNTIME_INPUT_INVALID")
                self.assertEqual(result.input_consumed, 1)
                self.assertEqual(result.stdout, "")

    def test_out_of_range_input_is_rejected(self):
        for text in ["2147483648\n", "-2147483649\n", "9" * 1000 + "\n"]:
            with self.subTest(text=text[:20]):
                result = run(self.SOURCE, text)
                self.assertEqual(result.diagnostics[0].code, "RUNTIME_INPUT_RANGE")
                self.assertEqual(result.input_consumed, 1)

    def test_eof_does_not_count_as_consumed_input(self):
        result = run("int main(){print(input());print(input());}", "3\n")
        self.assertEqual(result.stdout, "3\n")
        self.assertEqual(result.input_consumed, 1)
        self.assertEqual(result.diagnostics[0].code, "RUNTIME_INPUT_EOF")
        self.assertIsNone(result.return_value)

    def test_long_zero_padding_does_not_trigger_host_integer_limits(self):
        result = run(self.SOURCE, "0" * 10000 + "42\n", limits=ExecutionLimits(max_input_line_length=11000))
        self.assertTrue(result.succeeded, result.diagnostics)
        self.assertEqual(result.stdout, "42\n")

    def test_input_line_limit_is_a_resource_status(self):
        result = run(self.SOURCE, "0000001\n", limits=ExecutionLimits(max_input_line_length=5))
        self.assertEqual(result.status, ExecutionStatus.RESOURCE_LIMIT)
        self.assertEqual(result.diagnostics[0].code, "VM_INPUT_LINE_LIMIT")
        self.assertEqual(result.input_consumed, 1)


class VMFailureAndLimitTests(unittest.TestCase):
    def test_division_and_remainder_zero_diagnostics_preserve_prior_output(self):
        for expression, code in [("3/x", "RUNTIME_DIVISION_BY_ZERO"), ("3%x", "RUNTIME_REMAINDER_BY_ZERO"),
                                 ("1.0/(-0.0)", "RUNTIME_DIVISION_BY_ZERO")]:
            with self.subTest(expression=expression):
                result = run(f"int main(){{int x=input();print(7);print({expression});}}", "0\n")
                self.assertEqual(result.status, ExecutionStatus.RUNTIME_ERROR)
                self.assertEqual(result.stdout, "7\n")
                self.assertEqual(result.diagnostics[0].code, code)
                self.assertEqual(result.input_consumed, 1)

    def test_dynamic_bounds_are_checked_before_assignment_rhs_input(self):
        result = run("int main(){int a[1];int i=1;print(7);a[i]=input();}", "9\n")
        self.assertEqual(result.stdout, "7\n")
        self.assertEqual(result.input_consumed, 0)
        self.assertEqual(result.diagnostics[0].code, "RUNTIME_ARRAY_BOUNDS")

    def test_negative_bounds_and_unused_array_read_still_fail(self):
        result = run("int main(){int a[2];int i=input();a[i];}", "-1\n")
        self.assertEqual(result.status, ExecutionStatus.RUNTIME_ERROR)
        self.assertIn("index -1", result.diagnostics[0].message)

    def test_load_and_store_enforce_bounds_without_explicit_check_instruction(self):
        for statement in ["print(a[i]);", "a[i]=7;"]:
            with self.subTest(statement=statement):
                original = program("int main(){int a[1];int i=1;" + statement + "}")
                main = original.functions[0]
                code = tuple(i for i in main.instructions if i.operator is not TACOp.BOUNDS_CHECK)
                result = execute_tac(replace(original, functions=(replace(main, instructions=code),)))
                self.assertEqual(result.diagnostics[0].code, "RUNTIME_ARRAY_BOUNDS")

    def test_bounds_checks_on_load_store_and_compound_update(self):
        for statement in ["print(a[i]);", "a[i]=1;", "a[i]+=1;", "++a[i];"]:
            with self.subTest(statement=statement):
                result = run("int main(){int a[2];int i=2;" + statement + "}")
                self.assertEqual(result.diagnostics[0].code, "RUNTIME_ARRAY_BOUNDS")

    def test_instruction_limit_stops_infinite_loop(self):
        result = run("int main(){for(;;);}", limits=ExecutionLimits(max_steps=20))
        self.assertEqual(result.status, ExecutionStatus.RESOURCE_LIMIT)
        self.assertEqual(result.steps, 20)
        self.assertEqual(result.diagnostics[0].code, "VM_STEP_LIMIT")

    def test_call_depth_limit_is_separate_from_host_recursion(self):
        result = run("int f(){return f();}int main(){return f();}", limits=ExecutionLimits(max_call_depth=8))
        self.assertEqual(result.status, ExecutionStatus.RESOURCE_LIMIT)
        self.assertEqual(result.max_call_depth, 8)
        self.assertEqual(result.diagnostics[0].code, "VM_CALL_DEPTH_LIMIT")

    def test_deep_finite_recursion_uses_an_explicit_frame_stack(self):
        result = run("int f(int n){if(n==0)return 0;return 1+f(n-1);}int main(){return f(1200);}",
                     limits=ExecutionLimits(max_call_depth=1500))
        self.assertTrue(result.succeeded, result.diagnostics)
        self.assertEqual(result.return_value.value, 1200)
        self.assertEqual(result.max_call_depth, 1202)

    def test_memory_limits_cover_globals_and_activation_arrays(self):
        for source in ["int a[10];int main(){}", "int main(){int a[10];}"]:
            with self.subTest(source=source):
                result = run(source, limits=ExecutionLimits(max_memory_words=5))
                self.assertEqual(result.status, ExecutionStatus.RESOURCE_LIMIT)
                self.assertEqual(result.diagnostics[0].code, "VM_MEMORY_LIMIT")

    def test_memory_is_reclaimed_between_sequential_calls(self):
        result = run("int f(){int a[1000];return 1;}int main(){for(int i=0;i<50;i++)f();}",
                     limits=ExecutionLimits(max_memory_words=1100))
        self.assertTrue(result.succeeded, result.diagnostics)
        self.assertLessEqual(result.peak_memory_words, 1100)
        self.assertEqual(result.max_call_depth, 2)

    def test_output_limit_preserves_only_complete_previous_prints(self):
        result = run("int main(){print(1);print(22);}", limits=ExecutionLimits(max_output_chars=3))
        self.assertEqual(result.status, ExecutionStatus.RESOURCE_LIMIT)
        self.assertEqual(result.stdout, "1\n")
        self.assertEqual(result.diagnostics[0].code, "VM_OUTPUT_LIMIT")

    def test_zero_output_budget_allows_silent_program(self):
        self.assertTrue(run("int main(){}", limits=ExecutionLimits(max_output_chars=0)).succeeded)

    def test_cancellation_before_start_and_after_live_output(self):
        initial = run("int main(){for(;;);}", cancelled=lambda: True)
        self.assertEqual(initial.status, ExecutionStatus.CANCELLED)
        self.assertEqual(initial.steps, 0)
        state = {"cancelled": False}
        chunks = []

        def output(chunk):
            chunks.append(chunk)
            state["cancelled"] = True

        result = run("int main(){print(1);print(2);}", cancelled=lambda: state["cancelled"], output=output)
        self.assertEqual(result.status, ExecutionStatus.CANCELLED)
        self.assertEqual(result.stdout, "1\n")
        self.assertEqual(chunks, ["1\n"])

    def test_limit_configuration_rejects_invalid_values(self):
        for options in [{"max_steps": 0}, {"max_steps": True}, {"max_call_depth": -1},
                        {"max_memory_words": 0}, {"max_output_chars": -1}, {"max_input_line_length": 0}]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                ExecutionLimits(**options)


if __name__ == "__main__":
    unittest.main()
