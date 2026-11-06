"""Independent program expectations plus original/optimized VM comparison."""

import json
from pathlib import Path
import random
import unittest

from mini_c.pipeline import compile_optimized
from mini_c.runner import ComparisonOutcome, compare_runs
from mini_c.tac_vm import ExecutionStatus, execute_tac


ROOT = Path(__file__).resolve().parents[2]


def wrap(value):
    return (value + 2147483648) % 4294967296 - 2147483648


class SourceExecutionTests(unittest.TestCase):
    def assert_behavior(self, source, stdout, return_value=0, inputs="", consumed=0):
        comparison = compare_runs(source, inputs)
        self.assertEqual(comparison.outcome, ComparisonOutcome.EQUIVALENT,
                         comparison.to_dict())
        for result in (comparison.original, comparison.optimized):
            self.assertEqual(result.status, ExecutionStatus.COMPLETED, result.diagnostics)
            self.assertEqual(result.stdout, stdout)
            self.assertEqual(result.return_value.value, return_value)
            self.assertEqual(result.input_consumed, consumed)
        return comparison

    def test_pre_post_increment_and_decrement_values(self):
        for expression, expected, final in [("i++", 3, 4), ("++i", 4, 4), ("i--", 3, 2), ("--i", 2, 2)]:
            with self.subTest(expression=expression):
                self.assert_behavior(f"int main(){{int i=3;int x={expression};print(x);print(i);return x;}}",
                                     f"{expected}\n{final}\n", expected)

    def test_increment_inside_larger_expressions_captures_values(self):
        for expression, expected in [("i++ + ++i", 8), ("++i + i++", 8), ("i++ + i++", 7)]:
            with self.subTest(expression=expression):
                self.assert_behavior(f"int main(){{int i=3;print({expression});return i;}}", f"{expected}\n", 5)

    def test_compound_assignment_loads_after_rhs_increment(self):
        self.assert_behavior("int main(){int i=1;print(i+=i++);return i;}", "3\n", 3)

    def test_compound_scalar_loads_global_after_rhs_call_mutates_it(self):
        self.assert_behavior("int g=1;int f(){g=10;return 2;}int main(){print(g+=f());return g;}", "12\n", 12)

    def test_array_compound_index_and_call_evaluate_once(self):
        source = "int a[3];int calls;int f(){calls++;a[0]=10;return 2;}int main(){int i=0;a[0]=1;print(a[i++]+=f());print(i);print(calls);return a[0];}"
        self.assert_behavior(source, "12\n1\n1\n", 12)

    def test_array_assignment_and_increment_expression_values_are_stable(self):
        self.assert_behavior("int main(){int a[1];print((a[0]=2)+(a[0]=3));a[0]=1;print(++a[0]+a[0]++);return a[0];}",
                             "5\n4\n", 3)

    def test_right_associative_assignments_and_all_compound_operators(self):
        self.assert_behavior("int main(){int a;int b;print(a=b=7);a+=3;a-=2;a*=3;a/=4;a%=5;print(a);return b;}",
                             "7\n1\n", 7)

    def test_binary_left_operand_survives_global_mutating_call(self):
        self.assert_behavior("int g;int f(){g=10;return 2;}int main(){g=1;print(g+f());return g;}", "3\n", 10)

    def test_arguments_capture_left_to_right_before_later_updates(self):
        self.assert_behavior("int pack(int a,int b){return a*10+b;}int main(){int i=0;print(pack(++i,i++));return i;}",
                             "11\n", 2)

    def test_nested_calls_isolate_argument_sequences(self):
        self.assert_behavior("int sum(int a,int b){return a+b;}int main(){return sum(input(),sum(input(),3));}",
                             "", 6, "1\n2\n", 2)
        parameters = ",".join(f"int a{i}" for i in range(12))
        expression = "+".join(f"a{i}" for i in range(12))
        arguments = ",".join(str(i + 1) for i in range(12))
        self.assert_behavior(f"int sum({parameters}){{return {expression};}}int main(){{print(sum({arguments}));}}", "78\n")

    def test_short_circuit_skips_input_and_zero_division(self):
        source = "int main(){print(false&&input());print(true||input());print(false&&(1/0));print(true||(1/0));}"
        self.assert_behavior(source, "false\ntrue\nfalse\ntrue\n")

    def test_nested_dynamic_short_circuit_consumes_only_executed_input(self):
        self.assert_behavior("int main(){print((input()&&input())||input());}", "true\n", 0, "0\n7\n99\n", 2)
        self.assert_behavior("int main(){print(input()&&input());}", "false\n", 0, "0\n99\n", 1)

    def test_if_else_if_and_nearest_else_binding(self):
        self.assert_behavior("int main(){int x=1;if(x)if(false)print(1);else print(2);if(x<0)print(3);else if(x==1)print(4);else print(5);}",
                             "2\n4\n")

    def test_for_while_arrays_and_updates(self):
        self.assert_behavior("int main(){int a[5];for(int i=0;i<5;i++)a[i]=i*2;int j=0;int total=0;while(j<5)total+=a[j++];print(total);return total;}",
                             "20\n", 20)

    def test_omitted_for_clauses_can_exit_via_return(self):
        self.assert_behavior("int main(){int i=0;for(;;){if(i==3)return i;i++;}}", "", 3)

    def test_local_scalar_and_array_declarations_reinitialize_each_iteration(self):
        self.assert_behavior("int main(){for(int i=0;i<3;i++){int x;int a[1];print(x);print(a[0]);x=9;a[0]=9;}}",
                             "0\n0\n0\n0\n0\n0\n")

    def test_scalar_and_array_defaults_for_every_type(self):
        source = "int main(){int a[1];float f[1];char c[1];bool b[1];print(a[0]);print(f[0]);print(c[0]);print(b[0]);}"
        self.assert_behavior(source, "0\n0.0\n\x00\nfalse\n")

    def test_shadow_initializer_reads_outer_variable_and_blocks_do_not_leak(self):
        self.assert_behavior("int main(){int x=4;{float x=x;print(x);x=7.5;}return x;}", "4.0\n", 4)

    def test_parameters_are_values_and_modification_does_not_alias_caller(self):
        self.assert_behavior("int f(int x){x+=1;return x;}int main(){int x=2;print(f(x));return x;}", "3\n", 2)

    def test_recursion_preserves_local_arrays_and_live_temporaries(self):
        source = "int f(int n){int a[1];a[0]=n;if(n==0)return a[0];int child=f(n-1);return a[0]+child;}int main(){print(f(5));return f(3);}"
        self.assert_behavior(source, "15\n", 6)

    def test_mutual_recursion_and_boolean_returns(self):
        source = "bool even(int n){if(n==0)return true;return odd(n-1);}bool odd(int n){if(n==0)return false;return even(n-1);}int main(){print(even(6));print(odd(6));}"
        self.assert_behavior(source, "true\nfalse\n")

    def test_typed_arguments_returns_and_widening(self):
        source = "char mark(){return 'A';}bool yes(){return true;}float f(char c,bool b,float x){if(b)return c+x;return x;}int main(){print(mark());print(yes());print(f('A',true,1.5));}"
        self.assert_behavior(source, "A\ntrue\n66.5\n")

    def test_char_promotion_and_indexing(self):
        self.assert_behavior("int main(){int a[128];char c='A';a[c]=3;print('A'+'B');print(-c);return a['A'];}", "131\n-65\n", 3)

    def test_float_increments_and_mixed_arithmetic(self):
        self.assert_behavior("int main(){float x=1.5;print(x++);print(++x);x+=2;print(x);print(1+0.5);}", "1.5\n3.5\n5.5\n1.5\n")
        source = "float calc(float x){x*=1.5;x-=0.5;x/=2;return x;}int main(){print(calc(input()));}"
        self.assert_behavior(source, "1.25\n", inputs="2\n", consumed=1)
        self.assert_behavior(source, "-1.75\n", inputs="-2\n", consumed=1)

    def test_integer_wrap_signed_division_and_remainder(self):
        source = "int main(){print(2147483647+1);print(65536*65536);print(-(-2147483648));print(-7/3);print(-7%3);print(7%-3);print(-2147483648/-1);print(-2147483648%-1);}"
        self.assert_behavior(source, "-2147483648\n0\n-2147483648\n-2\n-1\n1\n-2147483648\n0\n")
        dynamic = "int main(){int a=input();int b=input();print(a/b);print(a%b);}"
        for inputs, expected in [("-7\n3\n", "-2\n-1\n"), ("7\n-3\n", "-2\n1\n"),
                                 ("-2147483648\n-1\n", "-2147483648\n0\n")]:
            with self.subTest(inputs=inputs):
                self.assert_behavior(dynamic, expected, inputs=inputs, consumed=2)

    def test_float_rounding_signed_zero_and_nonfinite_comparisons(self):
        source = "int main(){print(16777216.0+1);print(16777217==16777216.0);print(-0.0);float p=3.0e38*2.0;float n=p*0.0;print(p);print(n);print(n==n);print(n!=n);print(!n);print(n&&1);}"
        self.assert_behavior(source, "16777216.0\ntrue\n-0.0\ninf\nnan\nfalse\ntrue\nfalse\ntrue\n")

    def test_all_numeric_comparisons_and_unary_truth_rules(self):
        self.assert_behavior("int main(){print(1<2);print(2<=2);print(3>2);print(3>=4);print(1==1);print(1!=1);print(!0);print(!1.5);print(!false);}",
                             "true\ntrue\ntrue\nfalse\ntrue\nfalse\ntrue\nfalse\ntrue\n")

    def test_unused_calls_and_input_survive_zero_multiplication(self):
        self.assert_behavior("int ping(){print(9);return 2;}int main(){print(0*ping());0*input();print(1);}",
                             "9\n0\n1\n", 0, "7\n", 1)

    def test_unreachable_effects_after_return_do_not_consume_input(self):
        self.assert_behavior("int main(){print(1);return 7;print(input());}", "1\n", 7, "99\n", 0)

    def test_all_demonstrations_have_independent_expected_outputs(self):
        cases = [
            ("lexer_demo.c", "", "A\n1.5\n", 0, 0),
            ("parser_demo.c", "", "7\n3\nA\n", 0, 0),
            ("semantic_demo.c", "4\n", "4.0\n6.0\n7.5\n9.0\n", 0, 1),
            ("tac_demo.c", "2\n99\n", "4\nfalse\n", 2, 1),
            ("optimizer_demo.c", "4\n", "14\n4\n8\n7\n4\n0\n1\n", 0, 1),
        ]
        for filename, inputs, stdout, returned, consumed in cases:
            with self.subTest(filename=filename):
                self.assert_behavior((ROOT / "examples" / filename).read_text(), stdout, returned, inputs, consumed)

    def test_saved_runtime_fixture_matches_both_executions(self):
        expected = json.loads((ROOT / "tests/fixtures/valid/runtime_demo.expected.json").read_text())
        self.assert_behavior((ROOT / "examples/runtime_demo.c").read_text(), expected["stdout"],
                             expected["return_value"], (ROOT / "examples/runtime_demo.input.txt").read_text(), expected["input_consumed"])

    def test_seeded_typed_input_function_matches_independent_reference(self):
        source = "int calc(int a,int b){int x=a*2+b;if(a<0)x-=b;else x+=3;return x;}int main(){int a=input();int b=input();print(calc(a,b));return calc(a,b);}"
        compilation = compile_optimized(source)
        self.assertTrue(compilation.succeeded)
        rng = random.Random(438)
        pairs = [(-2147483648, -1), (2147483647, 2147483647), (0, 0)]
        pairs.extend((rng.randrange(-2147483648, 2147483648), rng.randrange(-2147483648, 2147483648)) for _ in range(50))
        for a, b in pairs:
            expected = wrap(wrap(a * 2) + b)
            expected = wrap(expected - b) if a < 0 else wrap(expected + 3)
            for program in (compilation.tac_program, compilation.optimized_program):
                with self.subTest(a=a, b=b, optimized=program is compilation.optimized_program):
                    result = execute_tac(program, f"{a}\n{b}\n")
                    self.assertTrue(result.succeeded, result.diagnostics)
                    self.assertEqual((result.stdout, result.return_value.value, result.input_consumed), (f"{expected}\n", expected, 2))

    def test_seeded_effectful_programs_match_independent_state_model(self):
        rng = random.Random(731)
        snippets = ["x+=1;", "print(x*0);", "x=input();", "if(x)print(x+0);else print(2+3);",
                    "a[0]=x;", "print(false&&input());", "x=2+3;", "print(a[0]);"]
        for _ in range(35):
            actions = rng.choices(range(len(snippets)), k=10)
            x, array = 1, 0
            expected, inputs = [], []
            for action in actions:
                if action == 0:
                    x = wrap(x + 1)
                elif action == 1:
                    expected.append("0")
                elif action == 2:
                    x = rng.randrange(-1000, 1001)
                    inputs.append(str(x))
                elif action == 3:
                    expected.append(str(x if x else 5))
                elif action == 4:
                    array = x
                elif action == 5:
                    expected.append("false")
                elif action == 6:
                    x = 5
                else:
                    expected.append(str(array))
            source = "int main(){int a[2];int x=1;" + "".join(snippets[a] for a in actions) + "return x;}"
            self.assert_behavior(source, "".join(line + "\n" for line in expected), x,
                                 "".join(line + "\n" for line in inputs), len(inputs))


class RuntimeFailureEquivalenceTests(unittest.TestCase):
    def assert_failure(self, source, inputs, code, stdout="", consumed=0):
        comparison = compare_runs(source, inputs)
        self.assertEqual(comparison.outcome, ComparisonOutcome.EQUIVALENT, comparison.to_dict())
        for result in (comparison.original, comparison.optimized):
            self.assertEqual(result.status, ExecutionStatus.RUNTIME_ERROR)
            self.assertEqual(result.stdout, stdout)
            self.assertEqual(result.input_consumed, consumed)
            self.assertEqual(result.diagnostics[0].code, code)
            self.assertIsNone(result.return_value)
        return comparison

    def test_saved_division_error_is_exact_in_both_executions(self):
        path = ROOT / "tests/fixtures/invalid/runtime_division_zero.c"
        comparison = self.assert_failure(path.read_text(), path.with_suffix(".input.txt").read_text(),
                                         "RUNTIME_DIVISION_BY_ZERO", "7\n", 1)
        self.assertEqual(str(comparison.original.diagnostics[0]) + "\n", path.with_suffix(".error.txt").read_text())

    def test_unused_division_and_remainder_still_raise(self):
        for expression, code in [("1/x", "RUNTIME_DIVISION_BY_ZERO"), ("0/x", "RUNTIME_DIVISION_BY_ZERO"),
                                 ("x/x", "RUNTIME_DIVISION_BY_ZERO"), ("1%x", "RUNTIME_REMAINDER_BY_ZERO")]:
            with self.subTest(expression=expression):
                self.assert_failure(f"int main(){{int x=input();print(1);{expression};}}", "0\n", code, "1\n", 1)

    def test_float_negative_zero_divisor_still_raises(self):
        self.assert_failure("int main(){print(1.0/(-0.0));}", "", "RUNTIME_DIVISION_BY_ZERO")

    def test_multiply_zero_does_not_remove_earlier_trap(self):
        self.assert_failure("int main(){print((1/0)*0);}", "", "RUNTIME_DIVISION_BY_ZERO")

    def test_bounds_error_occurs_before_rhs_input(self):
        self.assert_failure("int main(){int a[1];int i=1;print(7);a[i]=input();}", "9\n",
                            "RUNTIME_ARRAY_BOUNDS", "7\n", 0)

    def test_unused_array_read_and_negative_dynamic_index_fail(self):
        self.assert_failure("int main(){int a[2];int i=input();a[i];}", "-1\n", "RUNTIME_ARRAY_BOUNDS", consumed=1)

    def test_invalid_input_range_and_eof_are_equivalent(self):
        for inputs, code, consumed in [("1.5\n", "RUNTIME_INPUT_INVALID", 1),
                                       ("2147483648\n", "RUNTIME_INPUT_RANGE", 1),
                                       ("", "RUNTIME_INPUT_EOF", 0)]:
            with self.subTest(inputs=inputs):
                self.assert_failure("int main(){print(input());}", inputs, code, consumed=consumed)


if __name__ == "__main__":
    unittest.main()
