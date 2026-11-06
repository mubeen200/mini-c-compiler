"""Bounded typed TAC execution with explicit activation frames.

Calls use a Python list of frames, not recursive Python calls. Source runtime
failures return structured diagnostics and preserve earlier output; invalid IR
is rejected as a programming error before execution.
"""

from dataclasses import dataclass, field
from enum import StrEnum
import io
import math
import re
from typing import Callable

from mini_c.compiler_types import DataType, Diagnostic, Phase, SourceLocation, SourceSpan, to_data
from mini_c.constant_eval import ConstantValue, binary_constant, convert_constant, unary_constant
from mini_c.symbol_table import SymbolCategory
from mini_c.tac import Operand, OperandKind, TACFunction, TACInstruction, TACOp, TACProgram
from mini_c.tac_validation import validate_tac


class ExecutionStatus(StrEnum):
    COMPLETED = "completed"
    RUNTIME_ERROR = "runtime_error"
    RESOURCE_LIMIT = "resource_limit"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class ExecutionLimits:
    max_steps: int = 100_000
    max_call_depth: int = 256
    max_memory_words: int = 262_144
    max_output_chars: int = 1_000_000
    max_input_line_length: int = 4096

    def __post_init__(self) -> None:
        for name in ("max_steps", "max_call_depth", "max_memory_words", "max_output_chars", "max_input_line_length"):
            value = getattr(self, name)
            minimum = 0 if name == "max_output_chars" else 1
            if type(value) is not int or value < minimum:
                raise ValueError(f"{name} must be an integer >= {minimum}")


@dataclass(frozen=True)
class ExecutionResult:
    status: ExecutionStatus
    stdout: str
    return_value: ConstantValue | None
    input_consumed: int
    steps: int
    max_call_depth: int
    peak_memory_words: int
    diagnostics: tuple[Diagnostic, ...] = ()

    @property
    def succeeded(self) -> bool:
        return self.status is ExecutionStatus.COMPLETED

    def to_dict(self) -> dict:
        return {**to_data(self), "succeeded": self.succeeded}


@dataclass(frozen=True)
class _Layout:
    function: TACFunction
    labels: dict[str, int]
    words: int


@dataclass
class _Frame:
    code: tuple[TACInstruction, ...]
    incoming: tuple[ConstantValue, ...] = ()
    return_destination: Operand | None = None
    storage: dict = field(default_factory=dict)
    temporaries: dict[str, ConstantValue] = field(default_factory=dict)
    arguments: list[ConstantValue] = field(default_factory=list)
    layout: _Layout | None = None
    pc: int = 0
    words: int = 0


class _StopExecution(Exception):
    def __init__(self, status, diagnostic):
        self.status = status
        self.diagnostic = diagnostic


_UNINITIALIZED = object()
_ORIGIN = SourceSpan(SourceLocation(1, 1), SourceLocation(1, 1))
_BINARY = {TACOp.ADD, TACOp.SUBTRACT, TACOp.MULTIPLY, TACOp.DIVIDE, TACOp.REMAINDER,
           TACOp.EQUAL, TACOp.NOT_EQUAL, TACOp.LESS, TACOp.LESS_EQUAL,
           TACOp.GREATER, TACOp.GREATER_EQUAL}


def format_scalar(value: ConstantValue) -> str:
    if value.data_type is DataType.BOOL:
        return "true" if value.value else "false"
    if value.data_type is DataType.CHAR:
        return chr(value.value)
    if value.data_type is DataType.FLOAT:
        if math.isnan(value.value):
            return "nan"
        if math.isinf(value.value):
            return "-inf" if value.value < 0 else "inf"
        text = format(value.value, ".9g")
        return text if "." in text or "e" in text else text + ".0"
    return str(value.value)


def execute_tac(
    program: TACProgram, input_text: str = "", *, limits: ExecutionLimits | None = None,
    cancelled: Callable[[], bool] | None = None, output: Callable[[str], None] | None = None,
) -> ExecutionResult:
    """Execute validated IR using fresh globals/frames and buffered line input.

    Optional callbacks support cooperative cancellation and live print chunks.
    Callbacks must return promptly; compilation/IR validation is outside the
    execution-step budget. The result also retains the full bounded stdout.
    """
    validate_tac(program)
    return _Machine(program, input_text, limits or ExecutionLimits(), cancelled, output).run()


class _Machine:
    def __init__(self, program, input_text, limits, cancelled, output):
        self.program = program
        self.symbols = {symbol.symbol_id: symbol for symbol in program.symbols}
        self.limits = limits
        self.cancelled = cancelled
        self.output = output
        self.input = io.StringIO(input_text, newline=None)
        self.frames: list[_Frame] = []
        self.globals = {}
        self.layouts = {}
        for function in program.functions:
            temporaries = {operand.value for instruction in function.instructions
                           for operand in (instruction.arg1, instruction.arg2, instruction.result)
                           if operand is not None and operand.kind is OperandKind.TEMPORARY}
            words = sum(self.symbols[s].size // 4 for s in function.parameter_ids + function.local_ids)
            self.layouts[function.symbol_id] = _Layout(
                function,
                {i.result.value: index for index, i in enumerate(function.instructions) if i.operator is TACOp.LABEL},
                words + len(temporaries),
            )
        self.steps = 0
        self.input_consumed = 0
        self.max_depth = 0
        self.memory_words = 0
        self.peak_memory_words = 0
        self.output_chunks = []
        self.output_length = 0
        self.return_value = None

    def stop(self, instruction, message, code, status=ExecutionStatus.RUNTIME_ERROR):
        span = instruction.span if instruction is not None and instruction.span is not None else _ORIGIN
        raise _StopExecution(status, Diagnostic(Phase.RUNTIME, message, span, code))

    def reserve(self, words, instruction):
        if self.memory_words + words > self.limits.max_memory_words:
            self.stop(instruction, f"VM memory limit of {self.limits.max_memory_words} words exceeded",
                      "VM_MEMORY_LIMIT", ExecutionStatus.RESOURCE_LIMIT)
        self.memory_words += words
        self.peak_memory_words = max(self.peak_memory_words, self.memory_words)

    def tick(self, instruction):
        if self.cancelled is not None and self.cancelled():
            self.stop(instruction, "Execution cancelled", "VM_CANCELLED", ExecutionStatus.CANCELLED)
        if self.steps >= self.limits.max_steps:
            self.stop(instruction, f"VM instruction limit of {self.limits.max_steps} exceeded",
                      "VM_STEP_LIMIT", ExecutionStatus.RESOURCE_LIMIT)
        self.steps += 1

    def allocate(self, symbol_ids):
        return {symbol_id: ([_UNINITIALIZED] * self.symbols[symbol_id].array_size
                            if self.symbols[symbol_id].category is SymbolCategory.ARRAY else _UNINITIALIZED)
                for symbol_id in symbol_ids}

    def push(self, function_id, arguments, destination, instruction):
        if len(self.frames) >= self.limits.max_call_depth:
            self.stop(instruction, f"VM call-depth limit of {self.limits.max_call_depth} exceeded",
                      "VM_CALL_DEPTH_LIMIT", ExecutionStatus.RESOURCE_LIMIT)
        layout = self.layouts[function_id]
        words = layout.words + len(arguments)
        self.reserve(words, instruction)
        storage = self.allocate(layout.function.parameter_ids + layout.function.local_ids)
        self.frames.append(_Frame(layout.function.instructions, arguments, destination,
                                  storage=storage, layout=layout, words=words))
        self.max_depth = max(self.max_depth, len(self.frames))

    def run(self):
        status = ExecutionStatus.COMPLETED
        diagnostics = ()
        try:
            globals_ = [s.symbol_id for s in self.program.symbols
                        if s.scope_level == 0 and s.category is not SymbolCategory.FUNCTION]
            origin = self.program.global_initializers[0] if self.program.global_initializers else None
            if self.cancelled is not None and self.cancelled():
                self.stop(origin, "Execution cancelled", "VM_CANCELLED", ExecutionStatus.CANCELLED)
            self.reserve(sum(self.symbols[s].size // 4 for s in globals_), origin)
            self.globals = self.allocate(globals_)
            initializer_frame = _Frame(self.program.global_initializers)
            for instruction in self.program.global_initializers:
                self.tick(instruction)
                self.step(initializer_frame, instruction)
            main = self.layouts[self.program.entry_point].function
            self.push(main.symbol_id, (), None, main.instructions[0])
            while self.frames:
                frame = self.frames[-1]
                if frame.pc >= len(frame.code):
                    self.stop(None, "TAC function reached an invalid fallthrough", "RUNTIME_INVALID_TAC")
                instruction = frame.code[frame.pc]
                self.tick(instruction)
                frame.pc += 1
                self.step(frame, instruction)
        except _StopExecution as stopped:
            status, diagnostics = stopped.status, (stopped.diagnostic,)
        return ExecutionResult(status, "".join(self.output_chunks), self.return_value,
                               self.input_consumed, self.steps, self.max_depth,
                               self.peak_memory_words, diagnostics)

    def storage(self, frame, symbol_id):
        return self.globals if self.symbols[symbol_id].scope_level == 0 else frame.storage

    def read(self, frame, operand, instruction):
        if operand.kind is OperandKind.CONSTANT:
            return ConstantValue(operand.data_type, operand.value)
        if operand.kind is OperandKind.TEMPORARY:
            value = frame.temporaries.get(operand.value, _UNINITIALIZED)
        else:
            value = self.storage(frame, operand.value).get(operand.value, _UNINITIALIZED)
        if value is _UNINITIALIZED:
            self.stop(instruction, f"Uninitialized TAC value '{operand.value}'", "RUNTIME_UNINITIALIZED")
        return value

    def write(self, frame, operand, value):
        if value.data_type is not operand.data_type:
            raise ValueError("Runtime value type violates validated TAC destination")
        if operand.kind is OperandKind.TEMPORARY:
            frame.temporaries[operand.value] = value
        else:
            self.storage(frame, operand.value)[operand.value] = value

    def array(self, frame, operand, index, instruction):
        symbol = self.symbols[operand.value]
        if not 0 <= index < symbol.array_size:
            self.stop(instruction, f"Array index {index} outside '{symbol.name}' bounds [0, {symbol.array_size})",
                      "RUNTIME_ARRAY_BOUNDS")
        return self.storage(frame, operand.value)[operand.value]

    def read_input(self, instruction):
        line = self.input.readline(self.limits.max_input_line_length + 2)
        if not line:
            self.stop(instruction, "Input exhausted while reading an integer", "RUNTIME_INPUT_EOF")
        self.input_consumed += 1
        if len(line.removesuffix("\n")) > self.limits.max_input_line_length:
            self.stop(instruction, f"Input line exceeds VM limit of {self.limits.max_input_line_length} characters",
                      "VM_INPUT_LINE_LIMIT", ExecutionStatus.RESOURCE_LIMIT)
        spelling = line.strip(" \t\v\f\r\n")
        if re.fullmatch(r"[+-]?[0-9]+", spelling) is None:
            self.stop(instruction, "Expected one signed decimal integer per input line", "RUNTIME_INPUT_INVALID")
        negative = spelling.startswith("-")
        digits = spelling[1:] if spelling[0] in "+-" else spelling
        significant = digits.lstrip("0") or "0"
        boundary = "2147483648" if negative else "2147483647"
        if len(significant) > 10 or (len(significant) == 10 and significant > boundary):
            self.stop(instruction, "Input integer outside signed 32-bit range", "RUNTIME_INPUT_RANGE")
        return ConstantValue(DataType.INT, (-1 if negative else 1) * int(significant))

    def print_value(self, value, instruction):
        chunk = format_scalar(value) + "\n"
        if self.output_length + len(chunk) > self.limits.max_output_chars:
            self.stop(instruction, f"VM output limit of {self.limits.max_output_chars} characters exceeded",
                      "VM_OUTPUT_LIMIT", ExecutionStatus.RESOURCE_LIMIT)
        self.output_chunks.append(chunk)
        self.output_length += len(chunk)
        if self.output is not None:
            self.output(chunk)

    def step(self, frame, instruction):
        op, a, b, result = instruction.operator, instruction.arg1, instruction.arg2, instruction.result
        if op is TACOp.MOVE:
            self.write(frame, result, self.read(frame, a, instruction))
        elif op in _BINARY:
            left, right = self.read(frame, a, instruction), self.read(frame, b, instruction)
            try:
                value = binary_constant(op.value, left, right)
            except ZeroDivisionError:
                remainder = op is TACOp.REMAINDER
                self.stop(instruction, "Remainder by zero" if remainder else "Division by zero",
                          "RUNTIME_REMAINDER_BY_ZERO" if remainder else "RUNTIME_DIVISION_BY_ZERO")
            self.write(frame, result, value)
        elif op in {TACOp.NEGATE, TACOp.NOT, TACOp.CONVERT}:
            source = self.read(frame, a, instruction)
            value = (convert_constant(source, result.data_type) if op is TACOp.CONVERT else
                     unary_constant("-" if op is TACOp.NEGATE else "!", source))
            self.write(frame, result, value)
        elif op is TACOp.LABEL:
            pass
        elif op is TACOp.JUMP:
            frame.pc = frame.layout.labels[result.value]
        elif op is TACOp.BRANCH_FALSE:
            if not self.read(frame, a, instruction).value:
                frame.pc = frame.layout.labels[result.value]
        elif op is TACOp.ZERO_ARRAY:
            value = 0.0 if result.data_type is DataType.FLOAT else False if result.data_type is DataType.BOOL else 0
            self.storage(frame, result.value)[result.value][:] = [ConstantValue(result.data_type, value)] * a.value
        elif op is TACOp.BOUNDS_CHECK:
            self.array(frame, a, self.read(frame, b, instruction).value, instruction)
        elif op is TACOp.ARRAY_LOAD:
            index = self.read(frame, b, instruction).value
            array = self.array(frame, a, index, instruction)
            value = array[index]
            if value is _UNINITIALIZED:
                self.stop(instruction, "Uninitialized TAC array element", "RUNTIME_UNINITIALIZED")
            self.write(frame, result, value)
        elif op is TACOp.ARRAY_STORE:
            index = self.read(frame, a, instruction).value
            array = self.array(frame, result, index, instruction)
            array[index] = self.read(frame, b, instruction)
        elif op is TACOp.PARAMETER:
            self.write(frame, result, frame.incoming[a.value])
        elif op is TACOp.ARGUMENT:
            frame.arguments.append(self.read(frame, a, instruction))
        elif op is TACOp.CALL:
            if len(frame.arguments) != b.value:
                self.stop(instruction, "Invalid runtime TAC argument sequence", "RUNTIME_INVALID_TAC")
            arguments = tuple(frame.arguments)
            frame.arguments.clear()
            self.push(a.value, arguments, result, instruction)
        elif op is TACOp.RETURN:
            value = self.read(frame, a, instruction) if a is not None else None
            self.frames.pop()
            self.memory_words -= frame.words
            if self.frames:
                if frame.return_destination is not None:
                    self.write(self.frames[-1], frame.return_destination, value)
            else:
                self.return_value = value
        elif op is TACOp.INPUT:
            self.write(frame, result, self.read_input(instruction))
        elif op is TACOp.PRINT:
            self.print_value(self.read(frame, a, instruction), instruction)
        else:
            raise ValueError(f"Unsupported validated TAC operation {op}")
