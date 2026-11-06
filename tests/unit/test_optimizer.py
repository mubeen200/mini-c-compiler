"""Optimization rules and refusal cases; VM equivalence remains an M6 gate."""

from dataclasses import replace
import json
import math
from pathlib import Path
import random
import unittest

from mini_c.optimizer import format_optimization, format_optimization_log, optimize_tac
from mini_c.pipeline import compile_to_tac
from mini_c.tac import OperandKind, TACInstruction, TACOp
from mini_c.tac_validation import validate_tac


ROOT = Path(__file__).resolve().parents[2]


def optimized(source):
    compilation = compile_to_tac(source)
    if not compilation.succeeded:
        raise AssertionError(compilation.diagnostics)
    return optimize_tac(compilation.tac_program)


def function(program, name="main"):
    symbol_id = next(s.symbol_id for s in program.symbols if s.name == name and s.scope_level == 0)
    return next(f for f in program.functions if f.symbol_id == symbol_id)


def prints(result, name="main"):
    return [i.arg1 for i in function(result.optimized, name).instructions if i.operator is TACOp.PRINT]


def rules(result):
    return {change.rule for change in result.changes}


class OptimizerRuleTests(unittest.TestCase):
    def test_redundant_temporary_self_copy_and_same_operand_subtraction(self):
        original = compile_to_tac("int main(){int x=input();print(x-x);}").tac_program
        main = function(original)
        code = list(main.instructions)
        subtraction = next(index for index, i in enumerate(code) if i.operator is TACOp.SUBTRACT)
        code[subtraction] = replace(code[subtraction], arg2=code[subtraction].arg1)
        capture = code[0].result
        code.insert(1, TACInstruction(TACOp.MOVE, capture, result=capture, span=code[0].span))
        program = replace(original, functions=(replace(main, instructions=tuple(code)),))
        result = optimize_tac(program)
        self.assertEqual(prints(result)[0].value, 0)
        self.assertTrue({"redundant_move", "algebraic_simplification"} <= rules(result))
        self.assertEqual(sum(i.operator is TACOp.INPUT for i in function(result.optimized).instructions), 1)

    def test_constant_folding_and_variable_propagation(self):
        result = optimized("int main(){int x=2+3;print(x*1);return x;}")
        self.assertEqual(prints(result)[0].value, 5)
        self.assertEqual(function(result.optimized).instructions[-1].arg1.value, 5)
        self.assertTrue({"constant_folding", "constant_propagation", "dead_temporary"} <= rules(result))

    def test_reassignment_invalidates_previous_constant(self):
        result = optimized("int main(){int x=1;print(x);x=2;print(x);x=input();print(x);}")
        values = prints(result)
        self.assertEqual([v.value for v in values[:2]], [1, 2])
        self.assertEqual(values[2].kind, OperandKind.TEMPORARY)

    def test_integer_identities_on_unknown_values(self):
        result = optimized("void f(int x){print(x+0);print(0+x);print(x-0);print(x*1);print(1*x);print(x*0);print(0*x);print(x/1);print(x%1);}int main(){f(input());}")
        code = function(result.optimized, "f").instructions
        self.assertFalse(any(i.operator in {TACOp.ADD, TACOp.SUBTRACT, TACOp.MULTIPLY, TACOp.DIVIDE, TACOp.REMAINDER} for i in code))
        self.assertIn("algebraic_simplification", rules(result))
        self.assertEqual([v.value for v in prints(result, "f")[5:7]], [0, 0])

    def test_strength_reduction_doubles_integer_operand(self):
        for expression in ["x*2", "2*x"]:
            with self.subTest(expression=expression):
                result = optimized(f"void f(int x){{print({expression});}}int main(){{f(input());}}")
                additions = [i for i in function(result.optimized, "f").instructions if i.operator is TACOp.ADD]
                self.assertEqual(len(additions), 1)
                self.assertEqual(additions[0].arg1, additions[0].arg2)
                self.assertIn("strength_reduction", rules(result))

    def test_dead_nontrapping_temporary_chains_are_removed_to_fixed_point(self):
        result = optimized("int main(){int x=input();-x;!x;x+1;x*2;}")
        code = function(result.optimized).instructions
        self.assertEqual([i.operator for i in code], [TACOp.INPUT, TACOp.MOVE, TACOp.RETURN])

    def test_dead_division_by_known_nonzero_constant_can_be_removed(self):
        result = optimized("int main(){int x=input();x/2;x%3;}")
        code = function(result.optimized).instructions
        self.assertNotIn(TACOp.DIVIDE, [i.operator for i in code])
        self.assertNotIn(TACOp.REMAINDER, [i.operator for i in code])
        self.assertIn(TACOp.INPUT, [i.operator for i in code])

    def test_dead_code_after_return_including_effects_is_unreachable(self):
        result = optimized("int f(){return 2;}int main(){return 0;print(input());f();}")
        self.assertEqual([i.operator for i in function(result.optimized).instructions], [TACOp.RETURN])
        self.assertIn("unreachable_code", rules(result))

    def test_constant_branch_keeps_only_taken_effects(self):
        for condition, expected in [("true", 1), ("false", 2)]:
            with self.subTest(condition=condition):
                result = optimized(f"int main(){{if({condition})print(1);else print(2);}}")
                self.assertEqual([v.value for v in prints(result)], [expected])
                self.assertIn("constant_branch", rules(result))

    def test_short_circuited_input_and_traps_are_removed_only_as_unreachable(self):
        for expression in ["false&&input()", "true||input()", "false&&(1/0)", "true||(1/0)"]:
            with self.subTest(expression=expression):
                result = optimized(f"int main(){{print({expression});}}")
                code = function(result.optimized).instructions
                self.assertFalse(any(i.operator in {TACOp.INPUT, TACOp.DIVIDE} for i in code))
                validate_tac(result.optimized)

    def test_explicit_conversions_and_unary_constants_fold(self):
        result = optimized("int main(){char c='A';float f=c;print(f);print(-2);print(!0);}")
        self.assertEqual([v.value for v in prints(result)], [65.0, -2, True])
        self.assertFalse(any(i.operator in {TACOp.CONVERT, TACOp.NEGATE, TACOp.NOT} for i in function(result.optimized).instructions))

    def test_wrapping_division_and_remainder_constants(self):
        result = optimized("int main(){print(2147483647+1);print(-7/3);print(-7%3);print(-2147483648/-1);print(-2147483648%-1);}")
        self.assertEqual([v.value for v in prints(result)], [-2147483648, -2, -1, -2147483648, 0])

    def test_comparison_and_boolean_constants_fold(self):
        result = optimized("int main(){print(1<2);print(2>=2);print(true==false);print(3!=4);}")
        self.assertEqual([v.value for v in prints(result)], [True, True, False, True])

    def test_binary32_rounding_float_specials_and_signed_zero(self):
        result = optimized("int main(){print(16777216.0+1);print(3.0e38*2.0);print((3.0e38*2.0)*0.0);print(-0.0);}")
        values = [v.value for v in prints(result)]
        self.assertEqual(values[0], 16777216.0)
        self.assertTrue(math.isinf(values[1]))
        self.assertTrue(math.isnan(values[2]))
        self.assertEqual(math.copysign(1.0, values[3]), -1.0)
        json.dumps(result.to_dict(), allow_nan=False)

    def test_constant_branch_truthiness_includes_signed_zero_and_nan(self):
        for condition, expected in [("-0.0", 2), ("(3.0e38*2.0)*0.0", 1)]:
            with self.subTest(condition=condition):
                result = optimized(f"int main(){{if({condition})print(1);else print(2);}}")
                self.assertEqual([v.value for v in prints(result)], [expected])

    def test_seeded_integer_folding_matches_independent_mathematical_results(self):
        rng = random.Random(310)
        for _ in range(80):
            a, b = rng.randrange(-2147483648, 2147483648), rng.randrange(-2147483648, 2147483648)
            operator = rng.choice(["+", "-", "*"])
            value = a + b if operator == "+" else a - b if operator == "-" else a * b
            expected = (value + 2147483648) % 4294967296 - 2147483648
            result = optimized(f"int main(){{print(({a}){operator}({b}));}}")
            self.assertEqual(prints(result)[0].value, expected)


class OptimizerSafetyTests(unittest.TestCase):
    def test_unknown_float_identities_are_not_applied(self):
        result = optimized("void f(float x){print(x+0.0);print(x*0.0);print(x*1.0);print(x/1.0);}int main(){f(input());}")
        operators = [i.operator for i in function(result.optimized, "f").instructions]
        self.assertEqual(operators.count(TACOp.ADD), 1)
        self.assertEqual(operators.count(TACOp.MULTIPLY), 2)
        self.assertEqual(operators.count(TACOp.DIVIDE), 1)
        self.assertNotIn("algebraic_simplification", rules(result))

    def test_potential_zero_division_cannot_be_removed_even_if_unused(self):
        for expression in ["1/x", "0/x", "x/x", "x%0", "1/0", "1.0/0.0"]:
            with self.subTest(expression=expression):
                result = optimized(f"int main(){{int x=input();{expression};}}")
                code = function(result.optimized).instructions
                self.assertTrue(any(i.operator in {TACOp.DIVIDE, TACOp.REMAINDER} for i in code))

    def test_calls_and_input_are_retained_when_results_are_unused(self):
        result = optimized("int f(){print(1);return 2;}int main(){f();input();}")
        code = function(result.optimized).instructions
        self.assertEqual(sum(i.operator is TACOp.CALL for i in code), 1)
        self.assertEqual(sum(i.operator is TACOp.INPUT for i in code), 1)

    def test_array_reads_writes_zeroing_and_checks_remain_observable(self):
        result = optimized("int main(){int a[2];int i=input();a[i]=3;a[i];}")
        ops = [i.operator for i in function(result.optimized).instructions]
        self.assertEqual(ops.count(TACOp.ZERO_ARRAY), 1)
        self.assertEqual(ops.count(TACOp.ARRAY_STORE), 1)
        self.assertEqual(ops.count(TACOp.ARRAY_LOAD), 1)
        self.assertEqual(ops.count(TACOp.BOUNDS_CHECK), 2)

    def test_array_contents_are_not_treated_as_scalar_constants(self):
        result = optimized("int main(){int a[2];a[0]=5;print(a[0]);}")
        self.assertEqual(prints(result)[0].kind, OperandKind.TEMPORARY)
        self.assertTrue(any(i.operator is TACOp.ARRAY_LOAD for i in function(result.optimized).instructions))

    def test_facts_do_not_cross_branch_join(self):
        result = optimized("int main(){int x;if(input())x=1;else x=2;print(x);}")
        self.assertEqual(prints(result)[0].kind, OperandKind.TEMPORARY)
        self.assertEqual(sum(i.operator is TACOp.BRANCH_FALSE for i in function(result.optimized).instructions), 1)

    def test_loop_header_does_not_inherit_initial_iteration_constant(self):
        result = optimized("int main(){int i=0;while(i<3){print(i);i++;}}")
        code = function(result.optimized).instructions
        comparison = next(i for i in code if i.operator is TACOp.LESS)
        self.assertEqual(comparison.arg1.kind, OperandKind.TEMPORARY)
        self.assertIn(TACOp.BRANCH_FALSE, [i.operator for i in code])
        self.assertNotIn("constant_branch", rules(result))

    def test_calls_invalidate_global_symbol_facts_but_not_captured_values(self):
        result = optimized("int g;int change(){g=9;return 2;}int main(){g=1;print(g+change());print(g);}")
        code = function(result.optimized).instructions
        addition = next(i for i in code if i.operator is TACOp.ADD)
        self.assertEqual((addition.arg1.kind, addition.arg1.value), (OperandKind.CONSTANT, 1))
        self.assertEqual(prints(result)[1].kind, OperandKind.TEMPORARY)
        global_id = next(s.symbol_id for s in result.optimized.symbols if s.name == "g")
        call_index = next(index for index, i in enumerate(code) if i.operator is TACOp.CALL)
        self.assertTrue(any(i.operator is TACOp.MOVE and i.arg1.kind is OperandKind.SYMBOL
                            and i.arg1.value == global_id for i in code[call_index + 1:]))

    def test_global_initial_values_are_not_assumed_at_function_entry(self):
        result = optimized("int g=2;void show(){print(g);}int main(){g=9;show();}")
        self.assertEqual(prints(result, "show")[0].kind, OperandKind.TEMPORARY)
        self.assertEqual(result.original.global_initializers, result.optimized.global_initializers)

    def test_unknown_short_circuit_merges_retain_both_definitions(self):
        result = optimized("int main(){print(input()&&input());}")
        code = function(result.optimized).instructions
        self.assertEqual(sum(i.operator is TACOp.INPUT for i in code), 2)
        printed = prints(result)[0]
        self.assertEqual(sum(i.result == printed for i in code), 2)
        validate_tac(result.optimized)

    def test_captured_temporary_constants_survive_array_writes(self):
        result = optimized("int main(){int a[2];int i=1;print(i+(a[0]=2));}")
        self.assertEqual(prints(result)[0].value, 3)
        code = function(result.optimized).instructions
        self.assertIn(TACOp.ARRAY_STORE, [i.operator for i in code])
        self.assertIn(TACOp.BOUNDS_CHECK, [i.operator for i in code])

    def test_parameter_headers_and_function_frame_metadata_are_preserved(self):
        result = optimized("int f(int a,int b){int x=2+3;return a;}int main(){return f(1,2);}")
        original, after = function(result.original, "f"), function(result.optimized, "f")
        self.assertEqual(original.parameter_ids, after.parameter_ids)
        self.assertEqual(original.local_ids, after.local_ids)
        self.assertEqual([i.operator for i in after.instructions[:2]], [TACOp.PARAMETER] * 2)
        self.assertEqual(result.original.symbols, result.optimized.symbols)

    def test_recursion_nested_calls_and_argument_protocol_remain_valid(self):
        source = "int f(int n){if(n<1)return 1;return n*f(n-1);}int pair(int a,int b){return a+b;}int main(){print(pair(f(3),pair(2,3)));}"
        result = optimized(source)
        validate_tac(result.optimized)
        code = function(result.optimized).instructions
        self.assertEqual(sum(i.operator is TACOp.CALL for i in code), 3)

    def test_infinite_loops_and_nested_logical_cfg_terminate_optimization(self):
        for source in ["int main(){for(;;)print(1);}",
                       "int main(){while((input()&&input())||(input()&&input()))print(1);}"]:
            with self.subTest(source=source):
                validate_tac(optimized(source).optimized)


class OptimizerArtifactTests(unittest.TestCase):
    def test_original_is_unchanged_and_output_is_deterministic(self):
        program = compile_to_tac("int main(){int x=2+3;print(x);}").tac_program
        snapshot = json.dumps(program.to_dict(), sort_keys=True, allow_nan=False)
        first = optimize_tac(program)
        self.assertEqual(json.dumps(program.to_dict(), sort_keys=True, allow_nan=False), snapshot)
        self.assertIs(first.original, program)
        self.assertEqual(first.to_dict(), optimize_tac(program).to_dict())

    def test_optimization_reaches_an_idempotent_fixed_point(self):
        first = optimized("int main(){int x=2+3;if(true)print(x);else print(input());}")
        second = optimize_tac(first.optimized)
        self.assertEqual(first.optimized.to_dict(), second.optimized.to_dict())
        self.assertEqual(second.changes, ())

    def test_logs_reference_original_global_indices_and_source_spans(self):
        result = optimized("int g=1;int f(){return 2+3;}int main(){print(4*5);}")
        original = list(result.original.global_initializers)
        original.extend(i for f in result.original.functions for i in f.instructions)
        for change in result.changes:
            self.assertGreaterEqual(change.pass_number, 1)
            self.assertEqual(change.before.span, original[change.original_index].span)
            if change.after is not None:
                self.assertEqual(change.before.span, change.after.span)
        self.assertTrue(result.changes)
        json.dumps(result.to_dict(), allow_nan=False)

    def test_comparison_and_log_explain_no_change_programs(self):
        result = optimized("int main(){return 0;}")
        self.assertEqual(result.changes, ())
        comparison = format_optimization(result)
        self.assertIn("Before TAC", comparison)
        self.assertIn("After TAC", comparison)
        self.assertIn("No optimizations applied", comparison)
        self.assertIn("Optimization log:", format_optimization_log(result))

    def test_all_demo_programs_validate_after_optimization(self):
        for path in sorted((ROOT / "examples").glob("*.c")):
            with self.subTest(path=path.name):
                validate_tac(optimized(path.read_text()).optimized)

    def test_seeded_bounded_programs_validate_with_effects_and_control_flow(self):
        rng = random.Random(731)
        choices = ["x+=1;", "print(x*0);", "x=input();", "if(x)print(x+0);else print(2+3);",
                   "a[0]=x;", "print(false&&input());", "x=2+3;", "print(a[0]);"]
        for _ in range(35):
            statements = "".join(rng.choices(choices, k=8))
            result = optimized("int main(){int a[2];int x=1;" + statements + "return x;}")
            validate_tac(result.optimized)
            self.assertLessEqual(len(result.optimized.to_quadruples()), len(result.original.to_quadruples()))

    def test_invalid_input_ir_is_rejected(self):
        result = optimized("int main(){}")
        with self.assertRaises(ValueError):
            optimize_tac(replace(result.original, entry_point=None))


if __name__ == "__main__":
    unittest.main()
