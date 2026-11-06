"""Phase-4 structural/data-dependency tests; execution is deferred to M6."""

from dataclasses import replace
import json
from pathlib import Path
import unittest

from mini_c.compiler_types import DataType
from mini_c.icg_tac import generate_tac
from mini_c.parser import parse
from mini_c.pipeline import compile_frontend, compile_to_tac
from mini_c.semantic import SemanticResult
from mini_c.symbol_table import SymbolTable
from mini_c.tac import Operand, OperandKind, TACInstruction, TACOp
from mini_c.tac_format import format_quadruples, format_tac
from mini_c.tac_validation import validate_tac


ROOT = Path(__file__).resolve().parents[2]


def lower(source):
    result = compile_to_tac(source)
    if not result.succeeded:
        raise AssertionError(result.diagnostics)
    return result.tac_program


def function(program, name="main"):
    symbol_id = next(s.symbol_id for s in program.symbols if s.name == name and s.scope_level == 0)
    return next(f for f in program.functions if f.symbol_id == symbol_id)


def main_code(source):
    return function(lower(source)).instructions


def int_constant(value):
    return Operand(OperandKind.CONSTANT, value, DataType.INT)


def with_main_code(program, instructions):
    original = function(program)
    updated = replace(original, instructions=tuple(instructions))
    return replace(program, functions=tuple(updated if f is original else f for f in program.functions))


class TACLoweringTests(unittest.TestCase):
    def test_all_demonstrations_lower_and_validate(self):
        for path in sorted((ROOT / "examples").glob("*.c")):
            with self.subTest(path=path.name):
                program = lower(path.read_text())
                validate_tac(program)
                self.assertTrue(program.to_quadruples())

    def test_lowering_is_repeatable_and_does_not_mutate_semantic_result(self):
        front = compile_frontend("int main(){int i=0;while(i<3)i++;return i;}")
        before = front.semantic_result.to_dict()
        first = generate_tac(front.semantic_result).to_dict()
        self.assertEqual(generate_tac(front.semantic_result).to_dict(), first)
        self.assertEqual(front.semantic_result.to_dict(), before)

    def test_unannotated_handoff_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_tac(SemanticResult(parse("int main(){}"), SymbolTable(), {}))

    def test_globals_have_typed_static_initializers_including_arrays(self):
        program = lower("int g=2+3;float f;char c;bool b;int a[2];int main(){}")
        code = program.global_initializers
        self.assertEqual([i.operator for i in code], [TACOp.MOVE] * 4 + [TACOp.ZERO_ARRAY])
        self.assertEqual([i.arg1.value for i in code], [5, 0.0, 0, False, 2])
        self.assertEqual([i.arg1.data_type for i in code],
                         [DataType.INT, DataType.FLOAT, DataType.CHAR, DataType.BOOL, DataType.INT])
        self.assertEqual({i.result.value for i in code}, {s.symbol_id for s in program.symbols if s.scope_level == 0 and s.size})

    def test_frame_metadata_separates_parameters_locals_and_globals(self):
        program = lower("int g;int f(int p){int a[2];{int q;}return p;}int main(){return f(g);}")
        f = function(program, "f")
        symbols = {s.symbol_id: s for s in program.symbols}
        self.assertEqual([symbols[s].name for s in f.parameter_ids], ["p"])
        self.assertEqual([symbols[s].name for s in f.local_ids], ["a", "q"])
        self.assertFalse(set(f.local_ids) & set(f.parameter_ids))
        self.assertEqual(f.instructions[0].operator, TACOp.PARAMETER)
        self.assertEqual(f.instructions[0].arg1.value, 0)

    def test_default_locals_initialize_where_declarations_execute(self):
        code = main_code("int main(){int i=0;while(i<2){int a[3];bool b;float f;char c;i++;}}")
        label = next(index for index, i in enumerate(code) if i.operator is TACOp.LABEL)
        array = next(index for index, i in enumerate(code) if i.operator is TACOp.ZERO_ARRAY)
        self.assertGreater(array, label)
        defaults = code[array + 1:array + 4]
        self.assertEqual([i.arg1.value for i in defaults], [False, 0.0, 0])

    def test_postfix_returns_old_value_prefix_returns_updated_value(self):
        for source, expected_position in [("i++", 1), ("++i", 2), ("i--", 1), ("--i", 2)]:
            with self.subTest(source=source):
                code = main_code(f"int main(){{int i=3;return {source};}}")
                self.assertEqual([i.operator for i in code], [TACOp.MOVE, TACOp.MOVE,
                    TACOp.ADD if "+" in source else TACOp.SUBTRACT, TACOp.MOVE, TACOp.RETURN])
                self.assertEqual(code[-1].arg1, code[expected_position].result)
                self.assertEqual(code[2].arg1, code[1].result)

    def test_float_increment_uses_float_one_and_float_temporaries(self):
        program = lower("float f(){float i=3.0;return --i;}int main(){print(f());}")
        update = next(i for i in function(program, "f").instructions if i.operator is TACOp.SUBTRACT)
        self.assertEqual(update.arg2.value, 1.0)
        self.assertEqual(update.arg2.data_type, DataType.FLOAT)
        self.assertEqual(update.result.data_type, DataType.FLOAT)

    def test_prefix_postfix_values_survive_later_updates_in_same_expression(self):
        code = main_code("int main(){int i=3;return i++ + ++i;}")
        reads = [i for i in code if i.operator is TACOp.MOVE and i.arg1.kind is OperandKind.SYMBOL]
        additions = [i for i in code if i.operator is TACOp.ADD]
        self.assertEqual(additions[-1].arg1, reads[0].result)
        self.assertEqual(additions[-1].arg2, additions[1].result)

    def test_binary_left_value_is_captured_before_rhs_call(self):
        program = lower("int g;int change(){g=9;return 1;}int main(){return g+change();}")
        code = function(program).instructions
        self.assertEqual([i.operator for i in code], [TACOp.MOVE, TACOp.CALL, TACOp.ADD, TACOp.RETURN])
        self.assertEqual(code[2].arg1, code[0].result)
        self.assertEqual(code[2].arg2, code[1].result)

    def test_assignment_expression_value_does_not_reread_mutated_destination(self):
        code = main_code("int main(){int i;int j;return (i=j=2)+(i=3);}")
        addition = next(i for i in code if i.operator is TACOp.ADD)
        self.assertEqual((addition.arg1.value, addition.arg2.value), (2, 3))

    def test_compound_assignment_loads_destination_after_rhs_effects(self):
        code = main_code("int main(){int i=1;return i+=i++;}")
        self.assertEqual([i.operator for i in code], [TACOp.MOVE, TACOp.MOVE, TACOp.ADD,
                         TACOp.MOVE, TACOp.MOVE, TACOp.ADD, TACOp.MOVE, TACOp.RETURN])
        self.assertEqual(code[5].arg1, code[4].result)
        self.assertEqual(code[5].arg2, code[1].result)
        self.assertEqual(code[4].arg1, code[3].result)
        self.assertEqual(code[-1].arg1, code[5].result)

    def test_array_compound_destination_index_is_evaluated_and_checked_once(self):
        program = lower("int f(){return 2;}int main(){int a[3];int i=0;return a[i++]+=f();}")
        code = function(program).instructions
        checks = [i for i in code if i.operator is TACOp.BOUNDS_CHECK]
        self.assertEqual(len(checks), 1)
        check_index = code.index(checks[0])
        call_index = next(index for index, i in enumerate(code) if i.operator is TACOp.CALL)
        load_index = next(index for index, i in enumerate(code) if i.operator is TACOp.ARRAY_LOAD)
        store = next(i for i in code if i.operator is TACOp.ARRAY_STORE)
        self.assertLess(check_index, call_index)
        self.assertLess(call_index, load_index)
        self.assertEqual(checks[0].arg2, code[load_index].arg2)
        self.assertEqual(store.arg1, checks[0].arg2)
        self.assertEqual(sum(i.operator is TACOp.CALL for i in code), 1)
        index_symbol = next(s.symbol_id for s in program.symbols if s.name == "i")
        self.assertEqual(sum(i.operator is TACOp.MOVE and i.result.value == index_symbol for i in code), 2)

    def test_array_assignment_checks_destination_before_input_rhs(self):
        code = main_code("int main(){int a[2];int i=0;a[i++]=input();return 0;}")
        check = next(index for index, i in enumerate(code) if i.operator is TACOp.BOUNDS_CHECK)
        read = next(index for index, i in enumerate(code) if i.operator is TACOp.INPUT)
        self.assertLess(check, read)

    def test_char_array_index_is_explicitly_promoted(self):
        code = main_code("int main(){int a[128];char c='A';return a[c];}")
        conversion = next(i for i in code if i.operator is TACOp.CONVERT)
        self.assertEqual((conversion.arg1.data_type, conversion.result.data_type), (DataType.CHAR, DataType.INT))
        check = next(i for i in code if i.operator is TACOp.BOUNDS_CHECK)
        self.assertEqual(check.arg2, conversion.result)

    def test_all_arithmetic_comparison_and_compound_operators_lower(self):
        for spelling in ["+", "-", "*", "/", "%", "==", "!=", "<", "<=", ">", ">="]:
            with self.subTest(spelling=spelling):
                code = main_code(f"int main(){{print(7{spelling}2);}}")
                self.assertIn(TACOp(spelling), [i.operator for i in code])
        for spelling in ["+=", "-=", "*=", "/=", "%="]:
            with self.subTest(spelling=spelling):
                code = main_code(f"int main(){{int i=7;i{spelling}2;}}")
                self.assertIn(TACOp(spelling[0]), [i.operator for i in code])

    def test_explicit_widening_for_initializers_operands_arguments_and_returns(self):
        program = lower("float f(float a){return 1;}int main(){char c='A';int i=c;float x=i;print(i+x);print(f(i));}")
        conversions = [i for f in program.functions for i in f.instructions if i.operator is TACOp.CONVERT]
        pairs = [(i.arg1.data_type, i.result.data_type) for i in conversions]
        self.assertIn((DataType.CHAR, DataType.INT), pairs)
        self.assertGreaterEqual(pairs.count((DataType.INT, DataType.FLOAT)), 4)
        arithmetic = next(i for i in function(program).instructions if i.operator is TACOp.ADD)
        self.assertEqual(arithmetic.arg1.data_type, DataType.FLOAT)
        self.assertEqual(arithmetic.arg2.data_type, DataType.FLOAT)

    def test_boolean_equality_requires_no_numeric_conversion(self):
        code = main_code("int main(){print(true==false);}")
        self.assertNotIn(TACOp.CONVERT, [i.operator for i in code])
        comparison = next(i for i in code if i.operator is TACOp.EQUAL)
        self.assertEqual(comparison.result.data_type, DataType.BOOL)

    def test_logical_and_skips_rhs_call_and_defines_bool_on_both_paths(self):
        code = main_code("int main(){print(false&&input());}")
        branch_index = next(index for index, i in enumerate(code) if i.operator is TACOp.BRANCH_FALSE)
        input_index = next(index for index, i in enumerate(code) if i.operator is TACOp.INPUT)
        end_index = next(index for index, i in enumerate(code)
                         if i.operator is TACOp.LABEL and i.result == code[branch_index].result)
        self.assertLess(branch_index, input_index)
        self.assertLess(input_index, end_index)
        printed = next(i for i in code if i.operator is TACOp.PRINT)
        definitions = [i for i in code if i.result == printed.arg1]
        self.assertEqual(len(definitions), 2)
        self.assertIs(definitions[0].arg1.value, False)
        self.assertEqual(printed.arg1.data_type, DataType.BOOL)

    def test_logical_or_true_path_jumps_past_rhs(self):
        code = main_code("int main(){print(true||input());}")
        input_index = next(index for index, i in enumerate(code) if i.operator is TACOp.INPUT)
        jump = next(i for i in code if i.operator is TACOp.JUMP)
        end = next(index for index, i in enumerate(code) if i.operator is TACOp.LABEL and i.result == jump.result)
        self.assertLess(code.index(jump), input_index)
        self.assertGreater(end, input_index)

    def test_numeric_logical_operands_are_normalized_to_bool(self):
        code = main_code("int main(){print(1&&1.5);}")
        self.assertEqual(sum(i.operator is TACOp.NOT for i in code), 2)
        self.assertTrue(all(i.result.data_type is DataType.BOOL for i in code if i.operator is TACOp.NOT))
        for expression in ["(input()&&input())||(input()&&input())",
                           "input()&&(input()||input())"]:
            with self.subTest(expression=expression):
                validate_tac(lower(f"int main(){{while({expression}) print(1);}}"))

    def test_if_else_uses_resolved_branch_and_join_labels(self):
        code = main_code("int main(){int x=input();if(x)print(1);else print(2);}")
        labels = {i.result.value for i in code if i.operator is TACOp.LABEL}
        self.assertEqual(len(labels), 2)
        self.assertTrue(all(i.result.value in labels for i in code if i.operator in {TACOp.JUMP, TACOp.BRANCH_FALSE}))

    def test_loop_updates_run_between_body_and_back_edge(self):
        code = main_code("int main(){for(int i=0;i<3;i++){print(i);}}")
        printed = next(index for index, i in enumerate(code) if i.operator is TACOp.PRINT)
        update = next(index for index, i in enumerate(code) if i.operator is TACOp.ADD)
        back = next(index for index, i in enumerate(code) if i.operator is TACOp.JUMP)
        self.assertLess(printed, update)
        self.assertLess(update, back)

    def test_omitted_for_clauses_and_nested_while_have_valid_cfg(self):
        for loop in ["for(;;);", "for(;true;);", "while(true){for(;;);}"]:
            with self.subTest(loop=loop):
                validate_tac(lower("int main(){" + loop + "}"))

    def test_nested_calls_finish_before_outer_argument_sequence(self):
        program = lower("int pair(int a,int b){return a+b;}int main(){return pair(input(),pair(2,3));}")
        code = function(program).instructions
        call_indices = [index for index, i in enumerate(code) if i.operator is TACOp.CALL]
        self.assertEqual(len(call_indices), 2)
        first, second = call_indices
        self.assertEqual([i.operator for i in code[second - 2:second]], [TACOp.ARGUMENT] * 2)
        self.assertGreater(second - 2, first)
        self.assertEqual(code[second - 1].arg1, code[first].result)
        read = next(i for i in code if i.operator is TACOp.INPUT)
        self.assertEqual(code[second - 2].arg1, read.result)

    def test_recursion_calls_reference_function_ids_and_parameter_positions(self):
        program = lower("int f(int n){if(n<1)return 1;return n*f(n-1);}int main(){return f(3);}")
        f = function(program, "f")
        self.assertTrue(any(i.operator is TACOp.CALL and i.arg1.value == f.symbol_id for i in f.instructions))
        self.assertEqual(f.instructions[0].result.value, f.parameter_ids[0])

    def test_main_and_void_fallthrough_get_explicit_returns(self):
        program = lower("void f(){}int main(){f();}")
        self.assertEqual(function(program).instructions[-1].arg1.value, 0)
        self.assertIsNone(function(program, "f").instructions[-1].arg1)
        call = next(i for i in function(program).instructions if i.operator is TACOp.CALL)
        self.assertIsNone(call.result)

    def test_both_returning_if_branches_need_no_fake_nonvoid_return(self):
        program = lower("int f(int n){if(n)return 1;else return 2;}int main(){return f(1);}")
        self.assertEqual(sum(i.operator is TACOp.RETURN for i in function(program, "f").instructions), 2)

    def test_minimum_int_never_creates_out_of_range_positive_constant(self):
        code = main_code("int main(){return -2147483648;}")
        self.assertEqual(code[0].arg1.value, -2147483648)
        self.assertEqual(code[0].operator, TACOp.RETURN)

    def test_local_traps_and_unreachable_side_effects_are_preserved(self):
        code = main_code("int main(){int x=1/0;return 0;print(2);}")
        self.assertIn(TACOp.DIVIDE, [i.operator for i in code])
        self.assertIn(TACOp.PRINT, [i.operator for i in code])

    def test_shadowed_names_and_user_temporary_names_use_distinct_symbol_ids(self):
        program = lower("int main(){int t0;{int t0;print(t0);}print(t0);int L0;return L0;}")
        ids = [s.symbol_id for s in program.symbols if s.name == "t0"]
        self.assertEqual(len(set(ids)), 2)
        text = format_tac(program)
        self.assertTrue(all(f"{symbol_id}(t0)" in text for symbol_id in ids))

    def test_all_instructions_retain_source_spans(self):
        program = lower((ROOT / "examples" / "parser_demo.c").read_text())
        for instruction in list(program.global_initializers) + [i for f in program.functions for i in f.instructions]:
            self.assertIsNotNone(instruction.span)
            self.assertGreaterEqual(instruction.span.start.line, 1)

    def test_exports_share_instruction_order_and_have_json_safe_types(self):
        program = lower("float g=3.0e38*2.0;int main(){print(g);}")
        rows = program.to_quadruples()
        self.assertEqual([row["index"] for row in rows], list(range(len(rows))))
        self.assertEqual(rows[0]["arg1"]["value"], {"float_special": "inf"})
        json.dumps(program.to_dict(), allow_nan=False)
        json.dumps(rows, allow_nan=False)
        self.assertEqual(len(format_quadruples(program).splitlines()), len(rows) + 2)


class TACValidationTests(unittest.TestCase):
    def test_unknown_symbol_and_foreign_function_local_are_rejected(self):
        program = lower("int f(){int x;return x;}int main(){return 0;}")
        foreign = function(program, "f").local_ids[0]
        for symbol_id in ["s9999", foreign]:
            with self.subTest(symbol_id=symbol_id):
                code = [TACInstruction(TACOp.RETURN, Operand(OperandKind.SYMBOL, symbol_id, DataType.INT))]
                with self.assertRaises(ValueError):
                    validate_tac(with_main_code(program, code))

    def test_undefined_and_late_defined_temporaries_are_rejected(self):
        program = lower("int main(){return 0;}")
        temp = Operand(OperandKind.TEMPORARY, "t0", DataType.INT)
        for code in [[TACInstruction(TACOp.RETURN, temp)],
                     [TACInstruction(TACOp.PRINT, temp), TACInstruction(TACOp.MOVE, int_constant(1), result=temp),
                      TACInstruction(TACOp.RETURN, int_constant(0))]]:
            with self.subTest(code=code), self.assertRaises(ValueError):
                validate_tac(with_main_code(program, code))

    def test_logical_merge_must_be_defined_on_short_circuit_path(self):
        program = lower("int main(){print(false&&input());}")
        code = function(program).instructions
        broken = [i for i in code if not (i.operator is TACOp.MOVE and i.arg1.kind is OperandKind.CONSTANT)]
        with self.assertRaisesRegex(ValueError, "before definition"):
            validate_tac(with_main_code(program, broken))

    def test_dangling_or_duplicate_labels_are_rejected(self):
        program = lower("int main(){if(input())print(1);}")
        original = list(function(program).instructions)
        index = next(index for index, i in enumerate(original) if i.operator is TACOp.BRANCH_FALSE)
        broken = list(original)
        broken[index] = replace(broken[index], result=Operand(OperandKind.LABEL, "L999"))
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            validate_tac(with_main_code(program, broken))
        label = next(i for i in original if i.operator is TACOp.LABEL)
        with self.assertRaisesRegex(ValueError, "Duplicate label"):
            validate_tac(with_main_code(program, original + [label]))

    def test_reachable_fallthrough_is_rejected_but_unreachable_tail_is_allowed(self):
        program = lower("int main(){return 0;}")
        with self.assertRaisesRegex(ValueError, "falls through"):
            validate_tac(with_main_code(program, [TACInstruction(TACOp.PRINT, int_constant(1))]))
        validate_tac(with_main_code(program, list(function(program).instructions) + [TACInstruction(TACOp.PRINT, int_constant(1))]))

    def test_temporary_cannot_change_type(self):
        program = lower("int main(){return 0;}")
        integer = Operand(OperandKind.TEMPORARY, "t0", DataType.INT)
        floating = Operand(OperandKind.TEMPORARY, "t0", DataType.FLOAT)
        code = [TACInstruction(TACOp.MOVE, int_constant(1), result=integer),
                TACInstruction(TACOp.MOVE, Operand(OperandKind.CONSTANT, 1.0, DataType.FLOAT), result=floating),
                TACInstruction(TACOp.RETURN, integer)]
        with self.assertRaisesRegex(ValueError, "changes type"):
            validate_tac(with_main_code(program, code))

    def test_move_and_arithmetic_cannot_hide_implicit_conversions(self):
        program = lower("int main(){return 0;}")
        destination = Operand(OperandKind.TEMPORARY, "t0", DataType.INT)
        floating = Operand(OperandKind.CONSTANT, 1.0, DataType.FLOAT)
        for instruction in [TACInstruction(TACOp.MOVE, floating, result=destination),
                            TACInstruction(TACOp.ADD, int_constant(1), floating, destination)]:
            with self.subTest(instruction=instruction), self.assertRaises(ValueError):
                validate_tac(with_main_code(program, [instruction, TACInstruction(TACOp.RETURN, int_constant(0))]))

    def test_call_count_types_and_argument_contiguity_are_checked(self):
        program = lower("int f(int p){return p;}int main(){return f(1);}")
        original = list(function(program).instructions)
        call = next(index for index, i in enumerate(original) if i.operator is TACOp.CALL)
        versions = []
        wrong_count = list(original)
        wrong_count[call] = replace(original[call], arg2=int_constant(0))
        versions.append(wrong_count)
        wrong_type = list(original)
        wrong_type[call - 1] = replace(original[call - 1], arg1=Operand(OperandKind.CONSTANT, True, DataType.BOOL))
        versions.append(wrong_type)
        versions.append(original[:call] + [TACInstruction(TACOp.PRINT, int_constant(1))] + original[call:])
        for code in versions:
            with self.subTest(code=code), self.assertRaises(ValueError):
                validate_tac(with_main_code(program, code))

    def test_parameter_order_and_frame_ownership_are_checked(self):
        program = lower("int f(int a,int b){return a+b;}int main(){return f(1,2);}")
        f = function(program, "f")
        broken = replace(f, parameter_ids=tuple(reversed(f.parameter_ids)))
        with self.assertRaises(ValueError):
            validate_tac(replace(program, functions=tuple(broken if item is f else item for item in program.functions)))
        with self.assertRaises(ValueError):
            validate_tac(replace(program, functions=tuple(replace(item, local_ids=f.parameter_ids) if item.symbol_id == program.entry_point else item for item in program.functions)))

    def test_every_global_requires_one_initializer(self):
        program = lower("int g;int main(){}")
        for initializers in [(), program.global_initializers * 2]:
            with self.subTest(initializers=initializers), self.assertRaises(ValueError):
                validate_tac(replace(program, global_initializers=initializers))

    def test_float_constants_must_already_be_binary32(self):
        program = lower("int main(){}")
        print_float = TACInstruction(TACOp.PRINT, Operand(OperandKind.CONSTANT, 0.1, DataType.FLOAT))
        with self.assertRaisesRegex(ValueError, "binary32"):
            validate_tac(with_main_code(program, [print_float, *function(program).instructions]))


if __name__ == "__main__":
    unittest.main()
