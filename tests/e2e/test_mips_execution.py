"""Actual MARS runs; enable with MARS_JAR=/absolute/path/to/Mars.jar.

Every normal case checks independent expectations and both VM programs. Float
comparison permits different decimal renderings only when parsing and rounding
both strings to binary32 yields the same value, including the signed-zero sign.
"""

import math
import os
import struct
from pathlib import Path
import unittest

from mini_c.codegen_mips import MIPSOptions
from mini_c.mips_simulator import run_mars
from mini_c.pipeline import compile_optimized
from mini_c.tac_vm import execute_tac


ROOT = Path(__file__).resolve().parents[2]
JAR = os.environ.get("MARS_JAR", "")


@unittest.skipUnless(JAR and Path(JAR).is_file(), "Set MARS_JAR to enable real simulator tests")
class MARSExecutionTests(unittest.TestCase):
    def assert_output(self, actual, expected):
        actual_lines, expected_lines = actual.split("\n"), expected.split("\n")
        self.assertEqual(len(actual_lines), len(expected_lines), (actual, expected))
        for observed, wanted in zip(actual_lines, expected_lines):
            if any(c in wanted for c in ".eE") and wanted not in {"true", "false"}:
                try:
                    value, reference = float(observed), float(wanted)
                except ValueError:
                    self.assertEqual(observed, wanted)
                    continue
                self.assertEqual(struct.pack("!f", value), struct.pack("!f", reference), (observed, wanted))
                if reference == 0:
                    self.assertEqual(math.copysign(1, value), math.copysign(1, reference))
            else:
                self.assertEqual(observed, wanted)

    def check_program(self, source, expected, returned=0, inputs="", consumed=0, delayed=True):
        compilation = compile_optimized(source)
        self.assertTrue(compilation.succeeded, compilation.diagnostics)
        for program in (compilation.tac_program, compilation.optimized_program):
            with self.subTest(optimized=program is compilation.optimized_program):
                target = run_mars(program, inputs, jar_path=JAR, delayed_branches=delayed)
                vm = execute_tac(program, inputs)
                self.assertTrue(target.succeeded, target.to_dict())
                self.assertTrue(vm.succeeded, vm.diagnostics)
                self.assertEqual((target.return_value, target.input_consumed), (returned, consumed))
                self.assertEqual((vm.return_value.value, vm.input_consumed), (returned, consumed))
                self.assert_output(target.stdout, expected)
                self.assert_output(target.stdout, vm.stdout)

    def check_failure(self, source, inputs, expected_message, consumed, stdout=""):
        compilation = compile_optimized(source)
        self.assertTrue(compilation.succeeded, compilation.diagnostics)
        for program in (compilation.tac_program, compilation.optimized_program):
            target = run_mars(program, inputs, jar_path=JAR)
            vm = execute_tac(program, inputs)
            self.assertEqual(target.status, "runtime_error", target.to_dict())
            self.assertEqual(vm.status.value, "runtime_error")
            self.assertEqual(target.stdout, stdout)
            self.assertEqual(target.stdout, vm.stdout)
            self.assertEqual(target.input_consumed, consumed)
            self.assertEqual(target.input_consumed, vm.input_consumed)
            self.assertIn(expected_message, target.diagnostic)
            self.assertEqual(target.diagnostic, str(vm.diagnostics[0]))
            self.assertEqual(target.span, vm.diagnostics[0].span)

    def test_all_saved_demonstrations(self):
        cases = [("lexer_demo", "", "A\n1.5\n", 0, 0),
                 ("parser_demo", "", "7\n3\nA\n", 0, 0),
                 ("semantic_demo", "4\n", "4.0\n6.0\n7.5\n9.0\n", 0, 1),
                 ("tac_demo", "2\n99\n", "4\nfalse\n", 2, 1),
                 ("optimizer_demo", "4\n", "14\n4\n8\n7\n4\n0\n1\n", 0, 1),
                 ("runtime_demo", "5\n", "120\n24\n6\n150\n", 150, 1)]
        for name, inputs, stdout, returned, consumed in cases:
            with self.subTest(name=name):
                self.check_program((ROOT / "examples" / f"{name}.c").read_text(), stdout, returned, inputs, consumed)

    def test_recursion_keeps_arrays_and_live_captures(self):
        self.check_program("int f(int n){int a[2];a[0]=n;if(n==0)return a[0];return a[0]+f(n-1)+a[1];}int main(){print(f(10));return f(3);}", "55\n", 6)

    def test_many_live_arguments_and_nested_calls(self):
        params = ",".join(f"int p{i}" for i in range(20))
        args = ",".join(f"id({i})" for i in range(20))
        expr = "+".join(f"p{i}" for i in range(20))
        self.check_program(f"int id(int x){{return x;}}int sum({params}){{return {expr};}}int main(){{print(sum({args}));}}", "190\n")

    def test_mutual_recursion_and_all_scalar_return_types(self):
        self.check_program("bool even(int n){if(n==0)return true;return odd(n-1);}bool odd(int n){if(n==0)return false;return even(n-1);}char c(){return 'A';}float f(char x,float n){return x+n;}void p(){print(even(8));}int main(){p();print(odd(8));print(c());print(f(c(),1.5));}", "true\nfalse\nA\n66.5\n")

    def test_globals_side_effects_captured_reads_and_compound_load_order(self):
        self.check_program("int g=1;int a[3];int f(){g=10;a[0]=10;return 2;}int main(){print(g+f());g=1;print(g+=f());a[0]=1;int i=0;print(a[i++]+=f());print(i);print(g);return a[0];}", "3\n12\n12\n1\n10\n", 12)

    def test_arrays_loops_updates_and_block_initialization(self):
        self.check_program("int main(){int a[5];for(int i=0;i<5;i++){int b[2];a[i]=i*2+b[1];b[1]=9;}int j=0;int s=0;while(j<5)s+=a[j++];print(s);print(++a[0]+a[0]++);return a[0];}", "20\n2\n", 2)

    def test_dynamic_int_wrap_division_remainder_and_minimum(self):
        source = "int main(){int a=input();int b=input();print(a+b);print(a*b);print(a/b);print(a%b);}"
        for inputs, expected in [("-7\n3\n", "-4\n-21\n-2\n-1\n"),
                                 ("-2147483648\n-1\n", "2147483647\n-2147483648\n-2147483648\n0\n")]:
            self.check_program(source, expected, inputs=inputs, consumed=2)

    def test_dynamic_float_operations_comparisons_and_conversion(self):
        self.check_program("float f(float x){return (x*1.5-0.5)/2;}int main(){float x=input();print(f(x));print(x<2.5);print(x<=2);print(x>2);print(x>=2);print(x==2);print(x!=2);print(-x);print(!x);print(0.0-x);}",
                           "1.25\ntrue\ntrue\nfalse\ntrue\ntrue\nfalse\n-2.0\nfalse\n-2.0\n", inputs="2\n", consumed=1)

    def test_dynamic_float_nan_infinity_signed_zero_and_truth(self):
        self.check_program("int main(){float x=input();float p=3.0e38*x;float n=p*0.0;print(p);print(-p);print(n);print(n==n);print(n!=n);print(n<n);print(n<=n);print(n>n);print(n>=n);print(!n);print(n&&1);float z=-0.0;print(z);print(!z);print(z||false);}",
                           "inf\n-inf\nnan\nfalse\ntrue\nfalse\nfalse\nfalse\nfalse\nfalse\ntrue\n-0.0\ntrue\nfalse\n", inputs="2\n", consumed=1)

    def test_float_rounding_subnormals_and_dynamic_integer_comparisons(self):
        self.check_program("int main(){int x=input();float y=x;print(y);print(y+1.0);float z=1.17549435e-38;print(z/2.0);print(1.40129846e-45);print(x<0);print(x<=16777217);print(x>0);print(x>=16777217);print(x==16777217);print(x!=0);}",
                           "16777216.0\n16777216.0\n5.87747175e-39\n1.40129846e-45\nfalse\ntrue\ntrue\ntrue\ntrue\ntrue\n", inputs="16777217\n", consumed=1)

    def test_char_bool_array_storage_and_default_values(self):
        self.check_program("int main(){int a[128];float f[2];char c[2];bool b[2];char x='A';a[x]=3;f[1]=1.5;c[1]=x;b[1]=true;print(a['A']);print(f[0]);print(f[1]);print(c[0]);print(c[1]);print(b[0]);print(b[1]);print('A'+'B');}", "3\n0.0\n1.5\n\x00\nA\nfalse\ntrue\n131\n")

    def test_short_circuit_and_input_line_normalization(self):
        self.check_program("int main(){print(false&&input());print(true||input());print(input()&&input());print(input());print(input());}", "false\ntrue\nfalse\n7\n-2147483648\n", inputs="0\r\n +0007\t\r-2147483648", consumed=3)

    def test_division_remainder_and_negative_zero_errors(self):
        for expr, message in [("1/x", "Division by zero"), ("1%x", "Remainder by zero"), ("1.0/(-x)", "Division by zero")]:
            self.check_failure(f"int main(){{int x=input();print(7);{expr};}}", "0\n", message, 1, "7\n")

    def test_bounds_precedes_rhs_input_and_checks_negative_index(self):
        self.check_failure("int main(){int a[1];int i=1;print(7);a[i]=input();}", "9\n", "bounds", 0, "7\n")
        self.check_failure("int main(){int a[2];int i=input();a[i];}", "-1\n", "bounds", 1)

    def test_invalid_integer_range_empty_line_and_eof(self):
        for inputs, message, consumed in [("", "Input exhausted", 0), ("\n", "Expected one signed", 1),
                                          ("+ 1\n", "Expected one signed", 1), ("1 2\n", "Expected one signed", 1),
                                          ("2147483648\n", "outside signed", 1), ("-2147483649\n", "outside signed", 1),
                                          ("999999999999x\n", "Expected one signed", 1)]:
            with self.subTest(inputs=inputs):
                self.check_failure("int main(){print(input());}", inputs, message, consumed)

    def test_large_frames_and_buffer_boundary_input(self):
        arrays = "".join(f"int a{i}[1024];" for i in range(10))
        self.check_program("int main(){" + arrays + "a0[1023]=input();print(a0[1023]);return a9[0];}", "7\n", inputs="0"*4095+"7\n", consumed=1)

    def test_delayed_branching_disabled(self):
        self.check_program("int f(int n){if(n==0)return 1;return n*f(n-1);}int main(){print(f(input()));}", "120\n", inputs="5\n", consumed=1, delayed=False)

    def test_target_limits_do_not_report_success(self):
        program = compile_optimized("int f(int n){return f(n+1);}int main(){return f(0);}").optimized_program
        result = run_mars(program, jar_path=JAR, options=MIPSOptions(max_stack_bytes=512))
        self.assertEqual(result.status, "resource_limit", result.to_dict())
        program = compile_optimized("int main(){while(true){}}").optimized_program
        result = run_mars(program, jar_path=JAR, max_steps=1000)
        self.assertEqual(result.status, "inconclusive", result.to_dict())
        program = compile_optimized("int main(){print(input());}").optimized_program
        result = run_mars(program, "12345\n", jar_path=JAR, options=MIPSOptions(max_input_line_length=4))
        self.assertEqual(result.status, "resource_limit", result.to_dict())
