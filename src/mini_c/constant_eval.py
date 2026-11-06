"""Typed literal-expression evaluation shared by semantic checks and back-end.

Only pure literal/operator expressions qualify. Constant evaluation respects
short-circuiting, int32 wrapping, and binary32 conversion/rounding. Numeric
errors are translated into phase diagnostics by the caller, not hidden here.
"""

from dataclasses import dataclass

from mini_c.ast_nodes import Binary, Expression, Literal, Unary, child_nodes
from mini_c.compiler_types import DataType, arithmetic_type, can_assign
from mini_c.numeric import binary32, divide_int32, int32, remainder_int32


@dataclass(frozen=True)
class ConstantValue:
    data_type: DataType
    value: int | float | bool


def convert_constant(value: ConstantValue, target: DataType) -> ConstantValue:
    if not can_assign(target, value.data_type):
        raise ValueError(f"Unsupported conversion: {value.data_type} to {target}")
    converted = binary32(float(value.value)) if target is DataType.FLOAT else value.value
    return ConstantValue(target, converted)


def unary_constant(operator: str, operand: ConstantValue) -> ConstantValue:
    if operator == "!":
        return ConstantValue(DataType.BOOL, not operand.value)
    result_type = arithmetic_type(operand.data_type, operand.data_type)
    value = operand.value if operator == "+" else -operand.value
    if operator not in {"+", "-"}:
        raise ValueError(f"Unsupported constant unary operator: {operator}")
    return ConstantValue(result_type, binary32(float(value)) if result_type is DataType.FLOAT else int32(value))


def binary_constant(operator: str, left: ConstantValue, right: ConstantValue) -> ConstantValue:
    if operator in {"&&", "||"}:
        value = (bool(left.value) and bool(right.value)) if operator == "&&" else (bool(left.value) or bool(right.value))
        return ConstantValue(DataType.BOOL, value)
    if left.data_type is DataType.BOOL and right.data_type is DataType.BOOL:
        if operator not in {"==", "!="}:
            raise ValueError("Only equality is allowed between boolean values")
        return ConstantValue(DataType.BOOL, left.value == right.value if operator == "==" else left.value != right.value)
    result_type = arithmetic_type(left.data_type, right.data_type)
    a = binary32(float(left.value)) if result_type is DataType.FLOAT else left.value
    b = binary32(float(right.value)) if result_type is DataType.FLOAT else right.value
    if operator in {"==", "!=", "<", "<=", ">", ">="}:
        comparisons = {"==": a == b, "!=": a != b, "<": a < b,
                       "<=": a <= b, ">": a > b, ">=": a >= b}
        return ConstantValue(DataType.BOOL, comparisons[operator])
    if operator == "+":
        value = a + b
    elif operator == "-":
        value = a - b
    elif operator == "*":
        value = a * b
    elif operator == "/":
        value = a / b if result_type is DataType.FLOAT else divide_int32(a, b)
    elif operator == "%":
        if result_type is not DataType.INT:
            raise ValueError("Remainder requires integer operands")
        value = remainder_int32(a, b)
    else:
        raise ValueError(f"Unsupported constant binary operator: {operator}")
    return ConstantValue(result_type, binary32(value) if result_type is DataType.FLOAT else int32(value))


def is_constant_expression(expression: Expression) -> bool:
    """Inspect the entire syntax, including short-circuited arms."""
    pending = [expression]
    while pending:
        node = pending.pop()
        if not isinstance(node, (Literal, Binary, Unary)):
            return False
        if isinstance(node, Unary) and (node.postfix or node.operator not in {"+", "-", "!"}):
            return False
        pending.extend(child_nodes(node))
    return True


def evaluate_constant(expression: Expression) -> ConstantValue | None:
    """Evaluate validated constant syntax, or return None; never run effects.

    Callers must type-check first. `false && input()` does not qualify, even
    though its RHS would not execute. Arithmetic errors propagate to the caller.
    """
    return _evaluate(expression) if is_constant_expression(expression) else None


def _evaluate(expression: Expression) -> ConstantValue:
    if isinstance(expression, Literal):
        return ConstantValue(expression.data_type, expression.value)
    if isinstance(expression, Unary):
        return unary_constant(expression.operator, _evaluate(expression.operand))
    left = _evaluate(expression.left)
    if expression.operator == "&&" and not left.value:
        return ConstantValue(DataType.BOOL, False)
    if expression.operator == "||" and left.value:
        return ConstantValue(DataType.BOOL, True)
    return binary_constant(expression.operator, left, _evaluate(expression.right))
