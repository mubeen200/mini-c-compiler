"""Structural/type/control-flow checks for generated or transformed TAC.

Invalid IR is a compiler/programming error (ValueError), not a source-language
diagnostic. Validation does not execute code or prove semantic equivalence.
"""

from collections import deque
import math
import re

from mini_c.compiler_types import DataType, can_assign
from mini_c.numeric import binary32
from mini_c.symbol_table import SymbolCategory
from mini_c.tac import OperandKind, TACFunction, TACInstruction, TACOp, TACProgram


_ARITHMETIC = {TACOp.ADD, TACOp.SUBTRACT, TACOp.MULTIPLY, TACOp.DIVIDE, TACOp.REMAINDER}
_COMPARISONS = {TACOp.EQUAL, TACOp.NOT_EQUAL, TACOp.LESS, TACOp.LESS_EQUAL,
                TACOp.GREATER, TACOp.GREATER_EQUAL}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate_tac(program: TACProgram) -> None:
    """Require a self-contained typed program and definite temporary assignment."""
    _Validator(program).run()


class _Validator:
    def __init__(self, program: TACProgram):
        self.program = program
        self.symbols = {s.symbol_id: s for s in program.symbols}
        self.functions = {f.symbol_id: f for f in program.functions}
        self.temp_types = {}
        self.used_temps = set()
        self.used_labels = set()

    def run(self) -> None:
        _require(len(self.symbols) == len(self.program.symbols), "Duplicate symbol IDs")
        _require(len(self.functions) == len(self.program.functions), "Duplicate function IDs")
        declared_functions = {s.symbol_id for s in self.symbols.values() if s.category is SymbolCategory.FUNCTION}
        _require(set(self.functions) == declared_functions, "Function metadata/body mismatch")
        main = self.symbols.get(self.program.entry_point)
        _require(main is not None and main.name == "main" and main.category is SymbolCategory.FUNCTION
                 and main.data_type is DataType.INT and not main.parameter_types, "Invalid TAC entry point")
        globals_ = {s.symbol_id for s in self.symbols.values()
                    if s.scope_level == 0 and s.category is not SymbolCategory.FUNCTION}
        initialized = set()
        self.allowed = globals_
        self.temp_types = {}
        for instruction in self.program.global_initializers:
            _require(instruction.operator in {TACOp.MOVE, TACOp.ZERO_ARRAY}, "Global initialization must be static")
            _require(instruction.arg1.kind is OperandKind.CONSTANT, "Global initializer must be constant")
            _require(instruction.result.kind is OperandKind.SYMBOL, "Global initializer must target a symbol")
            _require(instruction.result.value not in initialized, "Duplicate global initialization")
            self.instruction(instruction, None)
            initialized.add(instruction.result.value)
        _require(initialized == globals_, "Every global must be initialized exactly once")
        owned = set()
        for function in self.program.functions:
            symbol = self.symbols[function.symbol_id]
            _require(symbol.data_type is function.return_type, "Function return metadata mismatch")
            _require(len(function.parameter_ids) == len(symbol.parameter_types), "Parameter count mismatch")
            frame = function.parameter_ids + function.local_ids
            _require(len(set(frame)) == len(frame), "Duplicate frame storage IDs")
            for symbol_id in frame:
                storage = self.symbols.get(symbol_id)
                _require(storage is not None and storage.scope_level > 0
                         and storage.category is not SymbolCategory.FUNCTION, "Invalid function frame storage")
                _require(symbol_id not in owned, "Storage belongs to multiple functions")
                owned.add(symbol_id)
            for parameter_id, expected in zip(function.parameter_ids, symbol.parameter_types):
                parameter = self.symbols[parameter_id]
                _require(parameter.is_parameter and parameter.category is SymbolCategory.VARIABLE
                         and parameter.data_type is expected, "Invalid parameter metadata")
            _require(all(not self.symbols[s].is_parameter for s in function.local_ids), "Parameter listed as local")
            self.allowed = globals_ | set(frame)
            self.function(function)
        declared_locals = {s.symbol_id for s in self.symbols.values()
                           if s.scope_level > 0 and s.category is not SymbolCategory.FUNCTION}
        _require(owned == declared_locals, "Unowned function storage")

    def scalar(self, operand) -> DataType:
        _require(operand is not None, "Missing scalar operand")
        _require(operand.data_type is not None and operand.data_type is not DataType.VOID,
                 "Scalar operand requires a non-void type")
        if operand.kind is OperandKind.SYMBOL:
            symbol = self.symbols.get(operand.value)
            _require(operand.value in self.allowed and symbol is not None, "Unknown or foreign storage symbol")
            _require(symbol.category is SymbolCategory.VARIABLE and symbol.data_type is operand.data_type,
                     "Scalar symbol category/type mismatch")
        elif operand.kind is OperandKind.TEMPORARY:
            _require(re.fullmatch(r"t[0-9]+", operand.value) is not None, "Invalid temporary name")
            previous = self.temp_types.setdefault(operand.value, operand.data_type)
            _require(previous is operand.data_type, "Temporary changes type")
        elif operand.kind is OperandKind.CONSTANT:
            if operand.data_type is DataType.FLOAT and not math.isnan(operand.value):
                _require(binary32(operand.value) == operand.value, "Float constant must be binary32")
        else:
            _require(False, "Control operand used as a scalar")
        return operand.data_type

    def destination(self, operand) -> DataType:
        _require(operand is not None and operand.kind in {OperandKind.SYMBOL, OperandKind.TEMPORARY},
                 "Expected scalar storage destination")
        return self.scalar(operand)

    def array(self, operand):
        _require(operand is not None and operand.kind is OperandKind.SYMBOL, "Expected array symbol")
        symbol = self.symbols.get(operand.value)
        _require(operand.value in self.allowed and symbol is not None, "Unknown or foreign array")
        _require(symbol.category is SymbolCategory.ARRAY and symbol.data_type is operand.data_type,
                 "Array category/type mismatch")
        return symbol

    def integer_constant(self, operand) -> int:
        _require(operand is not None and operand.kind is OperandKind.CONSTANT
                 and operand.data_type is DataType.INT, "Expected integer metadata constant")
        return operand.value

    def instruction(self, instruction: TACInstruction, function: TACFunction | None) -> None:
        op = instruction.operator
        a, b, result = instruction.arg1, instruction.arg2, instruction.result
        if op in _ARITHMETIC | _COMPARISONS:
            left, right, target = self.scalar(a), self.scalar(b), self.destination(result)
            _require(left is right, "Binary operands require explicit common-type conversion")
            if op in _ARITHMETIC:
                _require(left in {DataType.INT, DataType.FLOAT} and target is left, "Invalid arithmetic types")
                _require(op is not TACOp.REMAINDER or left is DataType.INT, "Float remainder is invalid")
            else:
                _require(target is DataType.BOOL, "Comparison result must be bool")
                _require(left in {DataType.INT, DataType.FLOAT} or
                         (left is DataType.BOOL and op in {TACOp.EQUAL, TACOp.NOT_EQUAL}), "Invalid comparison operands")
        elif op is TACOp.MOVE:
            _require(self.scalar(a) is self.destination(result), "Move requires identical types")
        elif op is TACOp.CONVERT:
            source, target = self.scalar(a), self.destination(result)
            _require(can_assign(target, source), "Invalid explicit widening conversion")
        elif op is TACOp.NEGATE:
            source, target = self.scalar(a), self.destination(result)
            _require(source in {DataType.INT, DataType.FLOAT} and target is source, "Invalid negation types")
        elif op is TACOp.NOT:
            self.scalar(a)
            _require(self.destination(result) is DataType.BOOL, "Logical not result must be bool")
        elif op is TACOp.BRANCH_FALSE:
            self.scalar(a)
        elif op in {TACOp.LABEL, TACOp.JUMP}:
            pass  # Label identities and CFG targets are checked per function.
        elif op is TACOp.BOUNDS_CHECK:
            self.array(a)
            _require(self.scalar(b) is DataType.INT, "Bounds-check index must be int")
        elif op is TACOp.ARRAY_LOAD:
            array = self.array(a)
            _require(self.scalar(b) is DataType.INT, "Array index must be int")
            _require(self.destination(result) is array.data_type, "Array load type mismatch")
        elif op is TACOp.ARRAY_STORE:
            array = self.array(result)
            _require(self.scalar(a) is DataType.INT, "Array index must be int")
            _require(self.scalar(b) is array.data_type, "Array store type mismatch")
        elif op is TACOp.ZERO_ARRAY:
            array = self.array(result)
            _require(self.integer_constant(a) == array.array_size, "Array zero-fill length mismatch")
        elif op is TACOp.ARGUMENT:
            self.scalar(a)
        elif op is TACOp.PARAMETER:
            position = self.integer_constant(a)
            _require(function is not None and 0 <= position < len(function.parameter_ids), "Invalid parameter position")
            _require(result.value == function.parameter_ids[position], "Parameter destination mismatch")
            self.destination(result)
        elif op is TACOp.CALL:
            callee = self.functions.get(a.value)
            _require(callee is not None, "Unknown call target")
            _require(self.integer_constant(b) == len(callee.parameter_ids), "Call count metadata mismatch")
            if callee.return_type is DataType.VOID:
                _require(result is None, "Void call cannot have a result")
            else:
                _require(self.destination(result) is callee.return_type, "Call result type mismatch")
        elif op is TACOp.RETURN:
            _require(function is not None, "Return outside a function")
            if function.return_type is DataType.VOID:
                _require(a is None, "Void return cannot have a value")
            else:
                _require(self.scalar(a) is function.return_type, "Return type mismatch")
        elif op is TACOp.PRINT:
            self.scalar(a)
        elif op is TACOp.INPUT:
            _require(self.destination(result) is DataType.INT, "Input result must be int")
        else:
            _require(False, f"Unknown TAC operator {op!r}")

    def function(self, function: TACFunction) -> None:
        code = function.instructions
        _require(bool(code), "Empty function falls through")
        self.temp_types = {}
        labels = {}
        definitions = set()
        pending_arguments = []
        for index, instruction in enumerate(code):
            self.instruction(instruction, function)
            op = instruction.operator
            if index < len(function.parameter_ids):
                _require(op is TACOp.PARAMETER and instruction.arg1.value == index,
                         "Parameters must appear in order at function entry")
            else:
                _require(op is not TACOp.PARAMETER, "Unexpected parameter instruction")
            if op is TACOp.LABEL:
                name = instruction.result.value
                _require(re.fullmatch(r"L[0-9]+", name) is not None, "Invalid label name")
                _require(name not in labels and name not in self.used_labels, "Duplicate label")
                labels[name] = index
            if instruction.result is not None and instruction.result.kind is OperandKind.TEMPORARY:
                definitions.add(instruction.result.value)
            if op is TACOp.ARGUMENT:
                pending_arguments.append(instruction.arg1.data_type)
            elif op is TACOp.CALL:
                signature = self.symbols[instruction.arg1.value].parameter_types
                _require(tuple(pending_arguments) == signature, "Call arguments do not match signature")
                pending_arguments.clear()
            else:
                _require(not pending_arguments, "Arguments must be contiguous immediately before call")
        _require(not pending_arguments, "Dangling argument sequence")
        _require(not (set(self.temp_types) & self.used_temps), "Temporary reused across functions")
        self.used_temps.update(self.temp_types)
        self.used_labels.update(labels)
        successors = []
        reads = []
        writes = []
        for index, instruction in enumerate(code):
            op = instruction.operator
            used = {operand.value for operand in (instruction.arg1, instruction.arg2)
                    if operand is not None and operand.kind is OperandKind.TEMPORARY}
            _require(used <= definitions, "Temporary has no definition")
            reads.append(used)
            writes.append({instruction.result.value} if instruction.result is not None
                          and instruction.result.kind is OperandKind.TEMPORARY else set())
            if op in {TACOp.JUMP, TACOp.BRANCH_FALSE}:
                target = labels.get(instruction.result.value)
                _require(target is not None, "Unresolved control-flow label")
                successors.append([target] if op is TACOp.JUMP else [target, index + 1])
            elif op is TACOp.RETURN:
                successors.append([])
            else:
                successors.append([index + 1])
        self.definite_assignment(successors, reads, writes, definitions)

    @staticmethod
    def definite_assignment(successors, reads, writes, definitions) -> None:
        """Forward must-analysis: a temporary must be defined on every path."""
        count = len(successors)
        reachable = set()
        pending = [0]
        while pending:
            index = pending.pop()
            _require(index < count, "Reachable function path falls through without return")
            if index not in reachable:
                reachable.add(index)
                pending.extend(successors[index])
        predecessors = [set() for _ in successors]
        for index in reachable:
            for target in successors[index]:
                predecessors[target].add(index)
        incoming = [set(definitions) for _ in successors]
        outgoing = [set(definitions) for _ in successors]
        work = deque(sorted(reachable))
        queued = set(work)
        while work:
            index = work.popleft()
            queued.remove(index)
            before = (set() if index == 0 else
                      set.intersection(*(outgoing[p] for p in predecessors[index])))
            after = before | writes[index]
            if before != incoming[index] or after != outgoing[index]:
                incoming[index], outgoing[index] = before, after
                for target in successors[index]:
                    if target not in queued:
                        work.append(target)
                        queued.add(target)
        for index in reachable:
            _require(reads[index] <= incoming[index], "Temporary read before definition on a reachable path")
