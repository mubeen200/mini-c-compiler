"""Typed three-address-code contract, not AST lowering or execution."""

from dataclasses import dataclass
from enum import StrEnum

from mini_c.compiler_types import DataType, SourceSpan, to_data
from mini_c.symbol_table import Symbol


class OperandKind(StrEnum):
    CONSTANT = "constant"
    SYMBOL = "symbol"
    TEMPORARY = "temporary"
    LABEL = "label"
    FUNCTION = "function"


@dataclass(frozen=True)
class Operand:
    kind: OperandKind
    value: str | int | float | bool
    data_type: DataType | None = None

    def __post_init__(self) -> None:
        if self.kind in {OperandKind.LABEL, OperandKind.FUNCTION}:
            if not isinstance(self.value, str) or self.data_type is not None:
                raise ValueError("Control operands require a name and no value type")
        else:
            if self.data_type is None or self.data_type is DataType.VOID:
                raise ValueError("Value operands require a non-void type")
            if self.kind is OperandKind.CONSTANT:
                expected = {
                    DataType.INT: int, DataType.CHAR: int,
                    DataType.BOOL: bool, DataType.FLOAT: float,
                }[self.data_type]
                if type(self.value) is not expected:
                    raise ValueError("Constant value does not match its type")
                if self.data_type is DataType.INT and not -(2**31) <= self.value < 2**31:
                    raise ValueError("Integer constant is outside int32")
                if self.data_type is DataType.CHAR and not 0 <= self.value <= 127:
                    raise ValueError("Character constant is outside ASCII")
            elif not isinstance(self.value, str):
                raise ValueError("Symbol/temporary operands require a stable ID")


class TACOp(StrEnum):
    MOVE = "move"
    ADD = "+"
    SUBTRACT = "-"
    MULTIPLY = "*"
    DIVIDE = "/"
    REMAINDER = "%"
    EQUAL = "=="
    NOT_EQUAL = "!="
    LESS = "<"
    LESS_EQUAL = "<="
    GREATER = ">"
    GREATER_EQUAL = ">="
    NEGATE = "negate"
    NOT = "!"
    CONVERT = "convert"
    LABEL = "label"
    JUMP = "jump"
    BRANCH_FALSE = "branch_false"
    ARRAY_LOAD = "array_load"
    ARRAY_STORE = "array_store"
    BOUNDS_CHECK = "bounds_check"
    ZERO_ARRAY = "zero_array"
    ARGUMENT = "argument"
    PARAMETER = "parameter"
    CALL = "call"
    RETURN = "return"
    PRINT = "print"
    INPUT = "input"


# Required fields for quadruples. Optional results are handled below.
_SHAPES = {
    TACOp.MOVE: (True, False, True),
    TACOp.NEGATE: (True, False, True),
    TACOp.NOT: (True, False, True),
    TACOp.CONVERT: (True, False, True),
    TACOp.LABEL: (False, False, True),
    TACOp.JUMP: (False, False, True),
    TACOp.BRANCH_FALSE: (True, False, True),
    TACOp.ARRAY_LOAD: (True, True, True),
    TACOp.ARRAY_STORE: (True, True, True),
    TACOp.BOUNDS_CHECK: (True, True, False),
    TACOp.ZERO_ARRAY: (True, False, True),
    TACOp.ARGUMENT: (True, False, False),
    TACOp.PARAMETER: (True, False, True),
    TACOp.CALL: (True, True, None),
    TACOp.RETURN: (None, False, False),
    TACOp.PRINT: (True, False, False),
    TACOp.INPUT: (False, False, True),
}


@dataclass(frozen=True)
class TACInstruction:
    operator: TACOp
    arg1: Operand | None = None
    arg2: Operand | None = None
    result: Operand | None = None
    span: SourceSpan | None = None

    def __post_init__(self) -> None:
        shape = _SHAPES.get(self.operator, (True, True, True))
        for name, required in zip(("arg1", "arg2", "result"), shape):
            if required is not None and (getattr(self, name) is not None) != required:
                raise ValueError(f"Invalid {name} for {self.operator.value}")
        if self.operator in {TACOp.LABEL, TACOp.JUMP, TACOp.BRANCH_FALSE}:
            if self.result.kind is not OperandKind.LABEL:
                raise ValueError("Control-flow destination must be a label")
        elif self.result is not None and self.result.kind not in {
            OperandKind.SYMBOL, OperandKind.TEMPORARY,
        }:
            raise ValueError("Instruction destination must be storage")
        if self.operator is TACOp.CALL and self.arg1.kind is not OperandKind.FUNCTION:
            raise ValueError("Call target must be a function")

    def to_quadruple(self, index: int) -> dict:
        return {
            "index": index, "operator": self.operator.value,
            "arg1": to_data(self.arg1), "arg2": to_data(self.arg2),
            "result": to_data(self.result),
        }


@dataclass(frozen=True)
class TACFunction:
    symbol_id: str
    return_type: DataType
    parameter_ids: tuple[str, ...]
    instructions: tuple[TACInstruction, ...]
    local_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class TACProgram:
    functions: tuple[TACFunction, ...]
    global_initializers: tuple[TACInstruction, ...] = ()
    symbols: tuple[Symbol, ...] = ()
    entry_point: str | None = None

    def to_dict(self) -> dict:
        return to_data(self)

    def to_quadruples(self) -> list[dict]:
        rows = []
        sections = [("globals", self.global_initializers)]
        sections.extend((function.symbol_id, function.instructions) for function in self.functions)
        for section, instructions in sections:
            for instruction in instructions:
                rows.append({"section": section, **instruction.to_quadruple(len(rows))})
        return rows
