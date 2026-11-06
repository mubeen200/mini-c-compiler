"""Contract tests runnable by both unittest and pytest, without simulator/UI."""

import json
import math
import unittest

from mini_c.ast_nodes import (
    Assignment, Binary, Block, Call, ExpressionStatement, For,
    FunctionDeclaration, Identifier, If, Index, Literal, Parameter,
    Program, Return, Unary, VariableDeclaration, While, format_tree,
)
from mini_c.compiler_types import (
    CompilerError, DataType, Diagnostic, Phase, PhaseResult, SourceLocation,
    SourceSpan, Token, TokenKind, arithmetic_type, can_assign, to_data,
)
from mini_c.numeric import binary32, divide_int32, int32, remainder_int32
from mini_c.symbol_table import ScopeKind, SymbolCategory, SymbolTable
from mini_c.tac import (
    Operand, OperandKind, TACFunction, TACInstruction, TACOp, TACProgram,
)


SPAN = SourceSpan(SourceLocation(2, 3), SourceLocation(2, 8))


class SourceAndDiagnosticTests(unittest.TestCase):
    def test_one_based_locations(self):
        for line, column in [(0, 1), (1, 0), (-1, 2)]:
            with self.subTest(line=line, column=column), self.assertRaises(ValueError):
                SourceLocation(line, column)

    def test_reversed_span_rejected(self):
        with self.assertRaises(ValueError):
            SourceSpan(SourceLocation(2, 3), SourceLocation(1, 9))

    def test_multiline_and_zero_width_eof_span(self):
        start = SourceLocation(1, 8)
        end = SourceLocation(2, 1)
        self.assertEqual(SourceSpan(start, end).end, end)
        self.assertEqual(SourceSpan(end, end).start, end)

    def test_exact_syntax_error_format_and_exception(self):
        diagnostic = Diagnostic(Phase.SYNTAX, "Expected ';' but found '}'", SPAN)
        self.assertEqual(
            str(CompilerError(diagnostic)),
            "[Syntax Error at Line 2, Col 3]: Expected ';' but found '}'",
        )

    def test_lexical_and_semantic_phase_names(self):
        for phase in (Phase.LEXICAL, Phase.SEMANTIC):
            with self.subTest(phase=phase):
                error = CompilerError(Diagnostic(phase, "Invalid input", SPAN))
                self.assertTrue(str(error).startswith(f"[{phase.value} Error at Line 2, Col 3]"))
                self.assertEqual(error.diagnostic.span, SPAN)

    def test_token_table_preserves_lexeme_value_and_position(self):
        token = Token(TokenKind.INT_LITERAL, "00042", SPAN, 42)
        self.assertEqual(token.to_row(), {
            "token_type": "INT_LITERAL", "lexeme": "00042", "literal_value": 42,
            "line": 2, "column": 3,
        })

    def test_failed_phase_cannot_appear_successful(self):
        diagnostic = Diagnostic(Phase.SEMANTIC, "Undeclared 'x'", SPAN)
        result = PhaseResult(Phase.SEMANTIC, diagnostics=(diagnostic,))
        self.assertFalse(result.succeeded)
        self.assertFalse(json.loads(json.dumps(result.to_dict()))["succeeded"])
        self.assertTrue(PhaseResult(Phase.LEXICAL, artifact=[]).succeeded)


class TypeAndNumericTests(unittest.TestCase):
    def test_complete_assignment_conversion_matrix(self):
        allowed = {
            (DataType.INT, DataType.INT), (DataType.FLOAT, DataType.FLOAT),
            (DataType.CHAR, DataType.CHAR), (DataType.BOOL, DataType.BOOL),
            (DataType.INT, DataType.CHAR), (DataType.FLOAT, DataType.CHAR),
            (DataType.FLOAT, DataType.INT),
        }
        for target in DataType:
            for source in DataType:
                with self.subTest(target=target, source=source):
                    self.assertEqual(can_assign(target, source), (target, source) in allowed)

    def test_promotions_and_invalid_arithmetic(self):
        self.assertEqual(arithmetic_type(DataType.CHAR, DataType.CHAR), DataType.INT)
        self.assertEqual(arithmetic_type(DataType.INT, DataType.FLOAT), DataType.FLOAT)
        for invalid in (DataType.BOOL, DataType.VOID):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                arithmetic_type(invalid, DataType.INT)

    def test_storage_sizes(self):
        self.assertEqual([kind.size for kind in DataType], [4, 4, 4, 4, 0])

    def test_wrapping_boundaries(self):
        self.assertEqual(int32(2147483647 + 1), -2147483648)
        self.assertEqual(int32(-2147483648 - 1), 2147483647)
        self.assertEqual(int32(65536 * 65536), 0)
        self.assertEqual(int32(-(-2147483648)), -2147483648)

    def test_signed_division_and_remainder(self):
        for left, right, quotient, remainder in [
            (-7, 3, -2, -1), (7, -3, -2, 1), (-7, -3, 2, -1),
            (7, 3, 2, 1), (-2147483648, -1, -2147483648, 0),
        ]:
            with self.subTest(left=left, right=right):
                self.assertEqual(divide_int32(left, right), quotient)
                self.assertEqual(remainder_int32(left, right), remainder)

    def test_zero_division_is_not_folded_to_a_value(self):
        for function in (divide_int32, remainder_int32):
            with self.subTest(function=function), self.assertRaises(ZeroDivisionError):
                function(3, 0)

    def test_binary32_precision_and_special_values(self):
        self.assertEqual(binary32(16777217.0), 16777216.0)
        self.assertEqual(math.copysign(1.0, binary32(-0.0)), -1.0)
        self.assertTrue(math.isinf(binary32(1e40)))
        self.assertEqual(binary32(-1e40), -math.inf)
        self.assertTrue(math.isnan(binary32(math.nan)))


class ASTTests(unittest.TestCase):
    def test_nested_ast_export_keeps_types_spans_and_symbols(self):
        expression = Binary(
            span=SPAN, operator="+", inferred_type=DataType.INT,
            left=Identifier(span=SPAN, name="x", symbol_id="s0"),
            right=Literal(span=SPAN, value=2, data_type=DataType.INT),
        )
        data = json.loads(json.dumps(expression.to_dict(), allow_nan=False))
        self.assertEqual(data["node"], "Binary")
        self.assertEqual(data["left"]["symbol_id"], "s0")
        self.assertEqual(data["right"]["data_type"], "int")
        self.assertEqual(data["span"]["start"], {"line": 2, "column": 3})
        self.assertEqual(format_tree(expression).splitlines(), [
            "Binary operator='+' inferred_type=int", "  Identifier name='x' symbol_id=s0", "  Literal value=2",
        ])

    def test_all_control_flow_nodes_serialize_as_one_program(self):
        name = Identifier(span=SPAN, name="i")
        number = Literal(span=SPAN, value=1, data_type=DataType.INT)
        update = Unary(span=SPAN, operator="++", operand=name, postfix=True)
        store = Assignment(
            span=SPAN, operator="+=", target=Index(span=SPAN, array=name, index=number),
            value=Call(span=SPAN, callee=name, arguments=[number]),
        )
        statement = ExpressionStatement(span=SPAN, expression=store)
        body = Block(span=SPAN, statements=[
            VariableDeclaration(span=SPAN, name="a", data_type=DataType.INT, array_size=10),
            For(span=SPAN, initializer=None, condition=None, update=update, body=statement),
            While(span=SPAN, condition=name, body=statement),
            If(span=SPAN, condition=name, then_branch=Return(span=SPAN, value=number)),
            ExpressionStatement(span=SPAN, expression=None),
        ])
        program = Program(span=SPAN, declarations=[FunctionDeclaration(
            span=SPAN, name="f", return_type=DataType.INT,
            parameters=[Parameter(span=SPAN, name="i", data_type=DataType.INT)], body=body,
        )])
        data = json.loads(json.dumps(program.to_dict(), allow_nan=False))
        self.assertEqual(data["declarations"][0]["body"]["statements"][1]["condition"], None)
        self.assertIn("Assignment operator='+='", format_tree(program))

    def test_nonfinite_values_remain_strict_json_safe(self):
        values = to_data([math.nan, math.inf, -math.inf, -0.0])
        self.assertEqual(json.loads(json.dumps(values, allow_nan=False))[:3], [
            {"float_special": "nan"}, {"float_special": "inf"}, {"float_special": "-inf"},
        ])
        self.assertEqual(math.copysign(1, values[3]), -1)


class SymbolTableTests(unittest.TestCase):
    def setUp(self):
        self.table = SymbolTable()

    def test_shadowing_restores_outer_name_and_keeps_closed_scope(self):
        outer = self.table.declare("x", DataType.INT, SPAN)
        with self.table.scope(ScopeKind.FUNCTION):
            inner = self.table.declare("x", DataType.FLOAT, SPAN)
            self.assertEqual(self.table.resolve("x"), inner)
            self.assertNotEqual(inner.symbol_id, outer.symbol_id)
        self.assertEqual(self.table.resolve("x"), outer)
        self.assertEqual(len(self.table.dump()), 2)
        self.assertIsNone(self.table.resolve("missing"))

    def test_duplicate_error_does_not_consume_storage_or_ids(self):
        self.table.declare("x", DataType.INT, SPAN)
        with self.assertRaises(CompilerError) as caught:
            self.table.declare("x", DataType.INT, SPAN)
        self.assertEqual(caught.exception.diagnostic.phase, Phase.SEMANTIC)
        next_symbol = self.table.declare("y", DataType.INT, SPAN)
        self.assertEqual((next_symbol.symbol_id, next_symbol.memory_offset), ("s1", 4))

    def test_function_and_nested_block_share_distinct_logical_slots(self):
        with self.table.scope(ScopeKind.FUNCTION):
            parameter = self.table.declare("p", DataType.INT, SPAN, is_parameter=True)
            with self.table.scope():
                array = self.table.declare(
                    "a", DataType.CHAR, SPAN, category=SymbolCategory.ARRAY, array_size=3,
                )
            last = self.table.declare("p2", DataType.BOOL, SPAN)
        with self.table.scope(ScopeKind.FUNCTION):
            other = self.table.declare("p", DataType.INT, SPAN)
        self.assertEqual([parameter.memory_offset, array.memory_offset, last.memory_offset], [0, 4, 16])
        self.assertEqual(array.size, 12)
        self.assertEqual(other.memory_offset, 0)
        self.assertEqual(array.to_row()["scope_level"], 2)
        self.assertEqual(array.to_row()["line_declared"], 2)

    def test_invalid_declarations_are_source_positioned(self):
        cases = [
            ("input", DataType.INT, {}), ("print", DataType.INT, {}),
            ("x", DataType.VOID, {}),
            ("a", DataType.INT, {"category": SymbolCategory.ARRAY, "array_size": 0}),
            ("a", DataType.INT, {"category": SymbolCategory.ARRAY, "array_size": 1025}),
            ("a", DataType.INT, {"category": SymbolCategory.ARRAY, "array_size": True}),
            ("a", DataType.INT, {"array_size": 1}),
            ("p", DataType.INT, {"is_parameter": True}),
        ]
        for name, kind, options in cases:
            with self.subTest(name=name, options=options), self.assertRaises(CompilerError) as caught:
                self.table.declare(name, kind, SPAN, **options)
            self.assertEqual(caught.exception.diagnostic.span, SPAN)

    def test_function_signature_and_void_parameter_validation(self):
        function = self.table.declare(
            "f", DataType.VOID, SPAN, category=SymbolCategory.FUNCTION,
            parameter_types=(DataType.INT, DataType.FLOAT),
        )
        self.assertIsNone(function.memory_offset)
        self.assertEqual(function.to_row()["parameter_types"], ["int", "float"])
        with self.assertRaises(CompilerError):
            self.table.declare("bad", DataType.INT, SPAN,
                               category=SymbolCategory.FUNCTION, parameter_types=(DataType.VOID,))

    def test_scope_cleanup_after_diagnostic(self):
        with self.assertRaises(CompilerError):
            with self.table.scope(ScopeKind.FUNCTION):
                with self.table.scope():
                    self.table.declare("x", DataType.VOID, SPAN)
        self.assertEqual(self.table.current_scope_id, 0)
        with self.assertRaises(ValueError):
            self.table.leave_scope()

    def test_local_storage_limit_includes_nested_blocks(self):
        with self.table.scope(ScopeKind.FUNCTION):
            self.table.declare("p", DataType.INT, SPAN, is_parameter=True)
            for index in range(16):
                with self.table.scope():
                    self.table.declare(f"a{index}", DataType.INT, SPAN,
                                       category=SymbolCategory.ARRAY, array_size=1024)
            with self.assertRaises(CompilerError):
                self.table.declare("overflow", DataType.INT, SPAN)


class TACContractTests(unittest.TestCase):
    def test_constant_types_are_not_interchangeable(self):
        for kind, value in [(DataType.INT, True), (DataType.FLOAT, 1),
                            (DataType.CHAR, 128), (DataType.INT, 2147483648)]:
            with self.subTest(kind=kind, value=value), self.assertRaises(ValueError):
                Operand(OperandKind.CONSTANT, value, kind)

    def test_control_operands_cannot_masquerade_as_typed_values(self):
        with self.assertRaises(ValueError):
            Operand(OperandKind.LABEL, "L0", DataType.INT)
        with self.assertRaises(ValueError):
            Operand(OperandKind.TEMPORARY, "t0")

    def test_quadruple_export_and_function_container(self):
        instruction = TACInstruction(
            TACOp.ADD, Operand(OperandKind.SYMBOL, "s0", DataType.INT),
            Operand(OperandKind.CONSTANT, 2, DataType.INT),
            Operand(OperandKind.TEMPORARY, "t0", DataType.INT), SPAN,
        )
        row = instruction.to_quadruple(0)
        self.assertEqual(row["operator"], "+")
        self.assertEqual(row["result"]["value"], "t0")
        self.assertEqual(row["arg2"]["data_type"], "int")
        program = TACProgram((TACFunction("s1", DataType.INT, (), (instruction,)),))
        self.assertEqual(json.loads(json.dumps(to_data(program)))["functions"][0]["symbol_id"], "s1")

    def test_invalid_instruction_shapes_and_destinations_rejected(self):
        value = Operand(OperandKind.CONSTANT, 2, DataType.INT)
        for construct in [
            lambda: TACInstruction(TACOp.ADD, value),
            lambda: TACInstruction(TACOp.MOVE, value, result=value),
            lambda: TACInstruction(TACOp.JUMP, result=value),
            lambda: TACInstruction(TACOp.PRINT, value, value),
        ]:
            with self.subTest(construct=construct), self.assertRaises(ValueError):
                construct()

    def test_void_call_and_return_have_no_result(self):
        call = TACInstruction(TACOp.CALL, Operand(OperandKind.FUNCTION, "s3"),
                              Operand(OperandKind.CONSTANT, 0, DataType.INT))
        self.assertIsNone(call.result)
        self.assertIsNone(TACInstruction(TACOp.RETURN).arg1)


if __name__ == "__main__":
    unittest.main()
