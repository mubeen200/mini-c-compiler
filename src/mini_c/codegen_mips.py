"""Phase 6: portable MARS/SPIM MIPS32 from validated typed TAC.

All source values have frame/global storage. Scratch registers never carry a
live value across calls; scalar floats are stored as binary32 word patterns.
"""

from dataclasses import dataclass
import json
import struct

from mini_c.compiler_types import CompilerError, DataType, Diagnostic, Phase, SourceLocation, SourceSpan, to_data
from mini_c.symbol_table import SymbolCategory
from mini_c.tac import OperandKind, TACOp, TACProgram
from mini_c.tac_validation import validate_tac


@dataclass(frozen=True)
class MIPSOptions:
    max_frame_bytes: int = 1_048_576
    max_global_bytes: int = 1_048_576
    max_stack_bytes: int = 1_048_576
    max_input_line_length: int = 4096
    report: bool = False

    def __post_init__(self):
        for name in ("max_frame_bytes", "max_global_bytes", "max_stack_bytes", "max_input_line_length"):
            value = getattr(self, name)
            if type(value) is not int or not 1 <= value <= 2**30:
                raise ValueError(f"{name} must be a positive integer <= 2^30")


@dataclass(frozen=True)
class MIPSFrame:
    function_id: str
    local_bytes: int
    offsets: dict[str, int]


@dataclass(frozen=True)
class MIPSSourceMap:
    tac_index: int
    section: str
    span: SourceSpan | None
    assembly_start_line: int
    assembly_end_line: int


@dataclass(frozen=True)
class MIPSArtifact:
    assembly: str
    frames: tuple[MIPSFrame, ...]
    source_map: tuple[MIPSSourceMap, ...]
    report_enabled: bool

    def to_dict(self):
        return to_data(self)


def generate_mips(program: TACProgram, *, options: MIPSOptions | None = None) -> MIPSArtifact:
    validate_tac(program)
    return _Emitter(program, options or MIPSOptions()).run()


def _aligned(value):
    return (value + 7) // 8 * 8


def _reserve_lines(amount):
    return [f"li $t9, -{amount}", "addu $t8, $sp, $t9", "lw $t9, __mc_stack_floor",
            "sltu $t9, $t8, $t9", "bne $t9, $zero, __mc_error_8", "nop", "move $sp, $t8"]


class _Emitter:
    def __init__(self, program, options):
        self.program, self.options = program, options
        self.symbols = {s.symbol_id: s for s in program.symbols}
        self.lines = []
        self.source_map = []
        self.frames = []
        self.frame = None
        self.label_counter = 0
        self.tac_index = 0
        self.function_id = None
        self.arguments = []

    def emit(self, *lines):
        self.lines.extend(lines)

    def transfer(self, instruction):
        self.emit(instruction, "nop")

    def label(self):
        name = f"__mc_internal_{self.label_counter}"
        self.label_counter += 1
        return name

    def fail(self, message, span=None):
        span = span or (self.program.symbols[0].declaration if self.program.symbols else
                        SourceSpan(SourceLocation(1, 1), SourceLocation(1, 1)))
        raise CompilerError(Diagnostic(Phase.CODE_GENERATION, message, span, "MIPS_STORAGE_LIMIT"))

    def context(self, instruction):
        point = instruction.span.start if instruction.span is not None else SourceLocation(1, 1)
        self.emit(f"li $t8, {point.line}", "sw $t8, __mc_src_line",
                  f"li $t8, {point.column}", "sw $t8, __mc_src_col",
                  f"li $t8, {self.tac_index}", "sw $t8, __mc_fault_index")

    def address_offset(self, target, base, offset):
        if -32768 <= offset <= 32767:
            self.emit(f"addiu {target}, {base}, {offset}")
        else:
            self.emit(f"li $t9, {offset}", f"addu {target}, {base}, $t9")

    def address(self, operand, target="$t8"):
        if operand.kind is OperandKind.SYMBOL and self.symbols[operand.value].scope_level == 0:
            self.emit(f"la {target}, __mc_global_{operand.value}")
        else:
            self.address_offset(target, "$fp", self.frame.offsets[operand.value])

    def load(self, operand, register="$t0"):
        if operand.kind is OperandKind.CONSTANT:
            if operand.data_type is DataType.FLOAT:
                bits = struct.unpack("!I", struct.pack("!f", operand.value))[0]
                self.emit(f"li {register}, 0x{bits:08x}")
            else:
                self.emit(f"li {register}, {int(operand.value)}")
        else:
            self.address(operand)
            self.emit(f"lw {register}, 0($t8)")

    def store(self, operand, register="$t2"):
        self.address(operand)
        self.emit(f"sw {register}, 0($t8)")

    def reserve(self, amount):
        if amount:
            self.emit(*_reserve_lines(amount))

    def release(self, amount):
        if amount:
            self.address_offset("$sp", "$sp", amount)

    def make_frame(self, function):
        storage = function.parameter_ids + function.local_ids
        end = max((self.symbols[s].memory_offset + self.symbols[s].size for s in storage), default=0)
        temporary_ids = {operand.value for instruction in function.instructions
                         for operand in (instruction.arg1, instruction.arg2, instruction.result)
                         if operand is not None and operand.kind is OperandKind.TEMPORARY}
        temporary_ids = sorted(temporary_ids, key=lambda name: int(name[1:]))
        size = _aligned(end + 4 * len(temporary_ids))
        if size > self.options.max_frame_bytes or size + 8 > self.options.max_stack_bytes:
            self.fail(f"MIPS frame for '{self.symbols[function.symbol_id].name}' exceeds target storage limits",
                      self.symbols[function.symbol_id].declaration)
        offsets = {s: -size + self.symbols[s].memory_offset for s in storage}
        offsets.update({name: -size + end + 4 * index for index, name in enumerate(temporary_ids)})
        return MIPSFrame(function.symbol_id, size, offsets)

    def run(self):
        globals_ = [s for s in self.program.symbols if s.scope_level == 0 and s.category is not SymbolCategory.FUNCTION]
        if sum(s.size for s in globals_) > self.options.max_global_bytes:
            self.fail("MIPS global storage exceeds configured target limit")
        self.frames = [self.make_frame(function) for function in self.program.functions]
        self.emit("# Mini-C compiler: MIPS32 for MARS/SPIM; explicit branch delay slots.", ".data", ".align 2")
        for name, value in [("result", 0), ("status", 0), ("input_count", 0), ("fault_index", -1),
                            ("src_line", 1), ("src_col", 1), ("stack_floor", 0),
                            ("in_pos", 0), ("in_len", 0), ("in_push", -2)]:
            self.emit(f"__mc_{name}: .word {value}")
        self.emit("__mc_in_buffer: .space 4096")
        strings = {
            "true": "true", "false": "false", "nan": "nan", "inf": "inf", "neg_inf": "-inf",
            "prefix": "[Runtime Error at Line ", "column": ", Col ", "suffix": "]: ",
            "bounds_a": "Array index ", "bounds_b": " outside '", "bounds_c": "' bounds [0, ",
            "bounds_d": ")", "report": "MINIC_REPORT ",
            "error_1": "Division by zero", "error_2": "Remainder by zero",
            "error_3": "Expected one signed decimal integer per input line",
            "error_4": "Input integer outside signed 32-bit range",
            "error_5": "Input exhausted while reading an integer",
            "error_6": f"Input line exceeds target limit of {self.options.max_input_line_length} characters",
            "error_8": "Target stack limit exceeded",
        }
        for symbol in self.program.symbols:
            if symbol.category is SymbolCategory.ARRAY:
                strings[f"array_{symbol.symbol_id}"] = symbol.name
        for name, text in strings.items():
            self.emit(f"__mc_text_{name}: .asciiz {json.dumps(text)}")
        self.emit(".align 2")
        for symbol in globals_:
            self.emit(f"__mc_global_{symbol.symbol_id}: .space {symbol.size}")
        self.emit(".text", ".globl main", "main:", "li $t0, -8", "and $sp, $sp, $t0", "move $fp, $sp",
                  f"li $t0, {self.options.max_stack_bytes}", "subu $t0, $sp, $t0", "sw $t0, __mc_stack_floor")
        for instruction in self.program.global_initializers:
            self.mapped(instruction, "globals")
        self.transfer(f"jal __mc_fn_{self.program.entry_point}")
        self.emit("sw $v0, __mc_result")
        self.transfer("j __mc_finish")
        for function, frame in zip(self.program.functions, self.frames):
            self.frame, self.function_id = frame, function.symbol_id
            self.emit(f"__mc_fn_{function.symbol_id}:")
            self.reserve(8)
            self.emit("sw $fp, 0($sp)", "sw $ra, 4($sp)", "move $fp, $sp")
            self.reserve(frame.local_bytes)
            for instruction in function.instructions:
                self.mapped(instruction, function.symbol_id)
            self.emit(f"__mc_ep_{function.symbol_id}:", "move $sp, $fp", "lw $fp, 0($sp)",
                      "lw $ra, 4($sp)", "addiu $sp, $sp, 8")
            self.transfer("jr $ra")
        from mini_c.mips_runtime import runtime_support
        self.emit(*runtime_support(self.options.max_input_line_length, self.options.report, _reserve_lines).splitlines())
        return MIPSArtifact("\n".join(self.lines) + "\n", tuple(self.frames), tuple(self.source_map), self.options.report)

    def mapped(self, instruction, section):
        start = len(self.lines) + 1
        self.emit(f"# TAC {self.tac_index}: {instruction.operator.value}")
        self.instruction(instruction)
        self.source_map.append(MIPSSourceMap(self.tac_index, section, instruction.span, start, len(self.lines)))
        self.tac_index += 1

    def bounds(self, storage, index, instruction):
        self.context(instruction)
        self.load(index, "$t1")
        failed, valid = self.label(), self.label()
        self.transfer(f"bltz $t1, {failed}")
        self.emit(f"li $t2, {self.symbols[storage.value].array_size}", "slt $t3, $t1, $t2")
        self.transfer(f"bne $t3, $zero, {valid}")
        self.emit(f"{failed}:", "move $a0, $t1", f"li $a1, {self.symbols[storage.value].array_size}",
                  f"la $a2, __mc_text_array_{storage.value}")
        self.transfer("j __mc_error_7")
        self.emit(f"{valid}:")

    def instruction(self, instruction):
        op, a, b, result = instruction.operator, instruction.arg1, instruction.arg2, instruction.result
        if op is TACOp.MOVE:
            self.load(a)
            self.store(result, "$t0")
        elif op is TACOp.CONVERT:
            self.load(a)
            if result.data_type is DataType.FLOAT and a.data_type is not DataType.FLOAT:
                self.emit("mtc1 $t0, $f2", "cvt.s.w $f4, $f2", "mfc1 $t0, $f4")
            self.store(result, "$t0")
        elif op in {TACOp.NEGATE, TACOp.NOT}:
            self.load(a)
            if op is TACOp.NOT:
                if a.data_type is DataType.FLOAT:
                    self.emit("sll $t0, $t0, 1")
                self.emit("sltiu $t2, $t0, 1")
            elif a.data_type is DataType.FLOAT:
                self.emit("li $t1, 0x80000000", "xor $t2, $t0, $t1")
            else:
                self.emit("subu $t2, $zero, $t0")
            self.store(result)
        elif op in {TACOp.ADD, TACOp.SUBTRACT, TACOp.MULTIPLY, TACOp.DIVIDE, TACOp.REMAINDER,
                    TACOp.EQUAL, TACOp.NOT_EQUAL, TACOp.LESS, TACOp.LESS_EQUAL, TACOp.GREATER, TACOp.GREATER_EQUAL}:
            self.binary(instruction)
        elif op is TACOp.LABEL:
            self.emit(f"__mc_label_{result.value}:")
        elif op is TACOp.JUMP:
            self.transfer(f"j __mc_label_{result.value}")
        elif op is TACOp.BRANCH_FALSE:
            self.load(a)
            if a.data_type is DataType.FLOAT:
                self.emit("sll $t0, $t0, 1")
            self.transfer(f"beq $t0, $zero, __mc_label_{result.value}")
        elif op is TACOp.BOUNDS_CHECK:
            self.bounds(a, b, instruction)
        elif op in {TACOp.ARRAY_LOAD, TACOp.ARRAY_STORE}:
            storage, index = (a, b) if op is TACOp.ARRAY_LOAD else (result, a)
            self.bounds(storage, index, instruction)
            self.address(storage, "$t4")
            self.emit("sll $t1, $t1, 2", "addu $t4, $t4, $t1")
            if op is TACOp.ARRAY_LOAD:
                self.emit("lw $t0, 0($t4)")
                self.store(result, "$t0")
            else:
                self.load(b)
                self.emit("sw $t0, 0($t4)")
        elif op is TACOp.ZERO_ARRAY:
            self.address(result, "$t4")
            self.emit(f"li $t1, {a.value}")
            loop = self.label()
            self.emit(f"{loop}:", "sw $zero, 0($t4)", "addiu $t4, $t4, 4", "addiu $t1, $t1, -1")
            self.transfer(f"bne $t1, $zero, {loop}")
        elif op is TACOp.PARAMETER:
            self.address_offset("$t8", "$fp", 8 + 4 * a.value)
            self.emit("lw $t0, 0($t8)")
            self.store(result, "$t0")
        elif op is TACOp.ARGUMENT:
            self.arguments.append(a)
        elif op is TACOp.CALL:
            self.context(instruction)
            count = len(self.arguments)
            amount = _aligned(4 * count)
            if amount + 8 > self.options.max_stack_bytes:
                self.fail("MIPS outgoing arguments exceed target stack limit", instruction.span)
            self.reserve(amount)
            for index, argument in enumerate(self.arguments):
                self.load(argument)
                self.address_offset("$t8", "$sp", 4 * index)
                self.emit("sw $t0, 0($t8)")
            self.arguments.clear()
            self.transfer(f"jal __mc_fn_{a.value}")
            self.release(amount)
            if result is not None:
                self.emit("mfc1 $t0, $f0" if result.data_type is DataType.FLOAT else "move $t0, $v0")
                self.store(result, "$t0")
        elif op is TACOp.RETURN:
            if a is not None:
                self.load(a)
                self.emit("mtc1 $t0, $f0" if a.data_type is DataType.FLOAT else "move $v0, $t0")
            self.transfer(f"j __mc_ep_{self.function_id}")
        elif op is TACOp.INPUT:
            self.context(instruction)
            self.transfer("jal __mc_read_int")
            self.store(result, "$v0")
        elif op is TACOp.PRINT:
            self.print_value(a)
        else:
            raise ValueError(f"Unsupported TAC operator: {op}")

    def nan_branch(self, register, target):
        other = self.label()
        self.emit("li $t3, 0x7f800000", f"and $t4, {register}, $t3")
        self.transfer(f"bne $t4, $t3, {other}")
        self.emit("li $t3, 0x007fffff", f"and $t4, {register}, $t3")
        self.transfer(f"bne $t4, $zero, {target}")
        self.emit(f"{other}:")

    def binary(self, instruction):
        op, a, b, result = instruction.operator, instruction.arg1, instruction.arg2, instruction.result
        self.load(a)
        self.load(b, "$t1")
        if op in {TACOp.DIVIDE, TACOp.REMAINDER}:
            self.context(instruction)
            if a.data_type is DataType.FLOAT:
                self.emit("sll $t2, $t1, 1")
                self.transfer("beq $t2, $zero, __mc_error_1")
            else:
                self.transfer(f"beq $t1, $zero, __mc_error_{2 if op is TACOp.REMAINDER else 1}")
        arithmetic = {TACOp.ADD: "add", TACOp.SUBTRACT: "sub", TACOp.MULTIPLY: "mul", TACOp.DIVIDE: "div"}
        if a.data_type is DataType.FLOAT and op in arithmetic:
            self.emit("mtc1 $t0, $f2", "mtc1 $t1, $f4", f"{arithmetic[op]}.s $f6, $f2, $f4", "mfc1 $t2, $f6")
        elif op in {TACOp.ADD, TACOp.SUBTRACT}:
            self.emit(f"{'addu' if op is TACOp.ADD else 'subu'} $t2, $t0, $t1")
        elif op is TACOp.MULTIPLY:
            self.emit("mult $t0, $t1", "mflo $t2")
        elif op in {TACOp.DIVIDE, TACOp.REMAINDER}:
            normal, done = self.label(), self.label()
            self.emit("li $t2, -2147483648")
            self.transfer(f"bne $t0, $t2, {normal}")
            self.emit("li $t3, -1")
            self.transfer(f"bne $t1, $t3, {normal}")
            self.emit(f"li $t2, {-2147483648 if op is TACOp.DIVIDE else 0}")
            self.transfer(f"j {done}")
            self.emit(f"{normal}:", "div $t0, $t1", "mflo $t2" if op is TACOp.DIVIDE else "mfhi $t2", f"{done}:")
        elif a.data_type is DataType.FLOAT:
            yes, nan, done = self.label(), self.label(), self.label()
            self.nan_branch("$t0", nan)
            self.nan_branch("$t1", nan)
            self.emit("mtc1 $t0, $f2", "mtc1 $t1, $f4", "li $t2, 0")
            compare = "eq" if op in {TACOp.EQUAL, TACOp.NOT_EQUAL} else "lt" if op in {TACOp.LESS, TACOp.GREATER} else "le"
            left, right = ("$f4", "$f2") if op in {TACOp.GREATER, TACOp.GREATER_EQUAL} else ("$f2", "$f4")
            self.emit(f"c.{compare}.s {left}, {right}")
            self.transfer(f"{'bc1f' if op is TACOp.NOT_EQUAL else 'bc1t'} {yes}")
            self.transfer(f"j {done}")
            self.emit(f"{yes}:", "li $t2, 1")
            self.transfer(f"j {done}")
            self.emit(f"{nan}:", f"li $t2, {1 if op is TACOp.NOT_EQUAL else 0}", f"{done}:")
        elif op in {TACOp.EQUAL, TACOp.NOT_EQUAL}:
            self.emit("xor $t2, $t0, $t1", "sltiu $t2, $t2, 1" if op is TACOp.EQUAL else "sltu $t2, $zero, $t2")
        else:
            reverse = op in {TACOp.GREATER, TACOp.LESS_EQUAL}
            self.emit("slt $t2, $t1, $t0" if reverse else "slt $t2, $t0, $t1")
            if op in {TACOp.LESS_EQUAL, TACOp.GREATER_EQUAL}:
                self.emit("xori $t2, $t2, 1")
        self.store(result)

    def print_value(self, operand):
        self.load(operand)
        if operand.data_type is DataType.FLOAT:
            nan, infinity, negative, done = self.label(), self.label(), self.label(), self.label()
            self.nan_branch("$t0", nan)
            self.emit("li $t3, 0x7fffffff", "and $t4, $t0, $t3", "li $t3, 0x7f800000")
            self.transfer(f"beq $t4, $t3, {infinity}")
            # SPIM syscall 2 uses fixed %.8f and loses small binary32 values.
            # Exact widening to double lets syscall 3 retain round-trip digits;
            # source values/arithmetic/storage remain single precision.
            self.emit("mtc1 $t0, $f2", "cvt.d.s $f12, $f2", "li $v0, 3", "syscall")
            self.transfer(f"j {done}")
            self.emit(f"{infinity}:")
            self.transfer(f"bltz $t0, {negative}")
            self.emit("la $a0, __mc_text_inf", "li $v0, 4", "syscall")
            self.transfer(f"j {done}")
            self.emit(f"{negative}:", "la $a0, __mc_text_neg_inf", "li $v0, 4", "syscall")
            self.transfer(f"j {done}")
            self.emit(f"{nan}:", "la $a0, __mc_text_nan", "li $v0, 4", "syscall", f"{done}:")
        elif operand.data_type is DataType.BOOL:
            false, done = self.label(), self.label()
            self.transfer(f"beq $t0, $zero, {false}")
            self.emit("la $a0, __mc_text_true")
            self.transfer(f"j {done}")
            self.emit(f"{false}:", "la $a0, __mc_text_false", f"{done}:", "li $v0, 4", "syscall")
        else:
            self.emit("move $a0, $t0", f"li $v0, {11 if operand.data_type is DataType.CHAR else 1}", "syscall")
        self.emit("li $a0, 10", "li $v0, 11", "syscall")
