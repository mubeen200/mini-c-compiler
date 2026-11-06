"""Phase 5: deterministic local optimization of validated typed TAC.

Facts never cross labels/control-flow boundaries. Calls invalidate symbol facts;
captured temporaries remain private to the caller. Liveness handles mutable
logical-merge temporaries rather than assuming SSA. No program is executed here.
"""

from collections import deque
from dataclasses import dataclass, replace
from itertools import zip_longest

from mini_c.compiler_types import DataType, to_data
from mini_c.constant_eval import (
    ConstantValue, binary_constant, convert_constant, unary_constant,
)
from mini_c.tac import Operand, OperandKind, TACInstruction, TACOp, TACProgram
from mini_c.tac_format import format_instruction, format_tac
from mini_c.tac_validation import validate_tac


_BINARY = {TACOp.ADD, TACOp.SUBTRACT, TACOp.MULTIPLY, TACOp.DIVIDE, TACOp.REMAINDER,
           TACOp.EQUAL, TACOp.NOT_EQUAL, TACOp.LESS, TACOp.LESS_EQUAL,
           TACOp.GREATER, TACOp.GREATER_EQUAL}
_PURE = {TACOp.MOVE, TACOp.ADD, TACOp.SUBTRACT, TACOp.MULTIPLY, TACOp.NEGATE,
         TACOp.NOT, TACOp.CONVERT, TACOp.EQUAL, TACOp.NOT_EQUAL,
         TACOp.LESS, TACOp.LESS_EQUAL, TACOp.GREATER, TACOp.GREATER_EQUAL}
_TERMINATORS = {TACOp.JUMP, TACOp.BRANCH_FALSE, TACOp.RETURN}


@dataclass(frozen=True)
class OptimizationChange:
    rule: str
    section: str
    original_index: int
    pass_number: int
    explanation: str
    before: TACInstruction
    after: TACInstruction | None


@dataclass(frozen=True)
class OptimizationResult:
    original: TACProgram
    optimized: TACProgram
    changes: tuple[OptimizationChange, ...]

    def to_dict(self) -> dict:
        return {
            "original": self.original.to_dict(), "optimized": self.optimized.to_dict(),
            "before_quadruples": self.original.to_quadruples(),
            "after_quadruples": self.optimized.to_quadruples(),
            "log": to_data(self.changes),
        }


@dataclass(frozen=True)
class _Located:
    instruction: TACInstruction
    original_index: int


def _successors(code: list[_Located]) -> list[list[int]]:
    labels = {item.instruction.result.value: index for index, item in enumerate(code)
              if item.instruction.operator is TACOp.LABEL}
    result = []
    for index, item in enumerate(code):
        instruction = item.instruction
        if instruction.operator is TACOp.JUMP:
            result.append([labels[instruction.result.value]])
        elif instruction.operator is TACOp.BRANCH_FALSE:
            result.append([labels[instruction.result.value], index + 1])
        elif instruction.operator is TACOp.RETURN:
            result.append([])
        else:
            result.append([index + 1])
    return result


def _constant(operand: Operand) -> ConstantValue:
    return ConstantValue(operand.data_type, operand.value)


def _operand(value: ConstantValue) -> Operand:
    return Operand(OperandKind.CONSTANT, value.value, value.data_type)


def optimize_tac(program: TACProgram) -> OptimizationResult:
    """Preserve the input, optimize each function, and validate the final IR."""
    validate_tac(program)
    changes = []
    functions = []
    offset = len(program.global_initializers)
    for function in program.functions:
        optimizer = _FunctionOptimizer(function.symbol_id, changes)
        code = [_Located(instruction, offset + index)
                for index, instruction in enumerate(function.instructions)]
        optimized = optimizer.run(code)
        functions.append(replace(function, instructions=tuple(item.instruction for item in optimized)))
        offset += len(function.instructions)
    result = replace(program, functions=tuple(functions))
    validate_tac(result)
    return OptimizationResult(program, result, tuple(changes))


class _FunctionOptimizer:
    def __init__(self, section, changes):
        self.section = section
        self.changes = changes
        self.pass_number = 0

    def record(self, rule, item, after, explanation) -> _Located | None:
        self.changes.append(OptimizationChange(
            rule, self.section, item.original_index, self.pass_number,
            explanation, item.instruction, after,
        ))
        return None if after is None else _Located(after, item.original_index)

    def run(self, code: list[_Located]) -> list[_Located]:
        # All rewrites either specialize an opcode/operand or remove an
        # instruction. No reverse/expanding rules are used, so this terminates.
        while True:
            self.pass_number += 1
            previous_changes = len(self.changes)
            code = self.local_rewrites(code)
            code = self.unreachable(code)
            code = self.dead_temporaries(code)
            if len(self.changes) == previous_changes:
                return code

    def local_rewrites(self, code: list[_Located]) -> list[_Located]:
        leaders = {0}
        for index, item in enumerate(code):
            if item.instruction.operator is TACOp.LABEL:
                leaders.add(index)
            if item.instruction.operator in _TERMINATORS:
                leaders.add(index + 1)
        known = {}
        result = []
        for index, item in enumerate(code):
            if index in leaders:
                known.clear()
            instruction = item.instruction
            operands = {}
            for name in ("arg1", "arg2"):
                operand = getattr(instruction, name)
                if operand is not None and operand.kind in {OperandKind.SYMBOL, OperandKind.TEMPORARY}:
                    constant = known.get((operand.kind, operand.value))
                    if constant is not None:
                        operands[name] = constant
            if operands:
                instruction = replace(instruction, **operands)
                item = self.record("constant_propagation", item, instruction,
                                   "Substitute values known constant in this basic block")
            folded = self.fold(instruction)
            if folded is not None:
                item = self.record("constant_folding", item, folded,
                                   "Evaluate typed constants with int32/binary32 semantics")
                instruction = folded
            simplified, rule = self.simplify(instruction)
            if simplified is not None:
                item = self.record(rule, item, simplified, "Apply an integer-only identity/reduction")
                instruction = simplified
            if instruction.operator is TACOp.BRANCH_FALSE and instruction.arg1.kind is OperandKind.CONSTANT:
                if instruction.arg1.value:
                    self.record("constant_branch", item, None, "Condition is true; remove the false branch")
                    continue
                instruction = replace(instruction, operator=TACOp.JUMP, arg1=None)
                item = self.record("constant_branch", item, instruction, "Condition is false; jump to the target")
            if (instruction.operator is TACOp.MOVE
                    and instruction.result.kind is OperandKind.TEMPORARY
                    and instruction.arg1 == instruction.result):
                self.record("redundant_move", item, None, "Remove a temporary self-copy")
                continue
            if instruction.operator in {TACOp.CALL, TACOp.ARRAY_STORE, TACOp.ZERO_ARRAY}:
                # No aliases are retained; conservatively discard symbol facts
                # at calls/memory writes, but keep captured temporary constants.
                known = {key: value for key, value in known.items() if key[0] is OperandKind.TEMPORARY}
            destination = instruction.result
            if destination is not None and destination.kind in {OperandKind.SYMBOL, OperandKind.TEMPORARY}:
                key = (destination.kind, destination.value)
                known.pop(key, None)
                if instruction.operator is TACOp.MOVE and instruction.arg1.kind is OperandKind.CONSTANT:
                    known[key] = instruction.arg1
            result.append(item)
        return result

    @staticmethod
    def fold(instruction: TACInstruction) -> TACInstruction | None:
        op, a, b = instruction.operator, instruction.arg1, instruction.arg2
        try:
            if op in _BINARY and a.kind is b.kind is OperandKind.CONSTANT:
                value = binary_constant(op.value, _constant(a), _constant(b))
            elif op in {TACOp.NEGATE, TACOp.NOT, TACOp.CONVERT} and a.kind is OperandKind.CONSTANT:
                if op is TACOp.CONVERT:
                    value = convert_constant(_constant(a), instruction.result.data_type)
                else:
                    value = unary_constant("-" if op is TACOp.NEGATE else "!", _constant(a))
            else:
                return None
        except ZeroDivisionError:
            return None  # Preserve the operation and its runtime diagnostic.
        return replace(instruction, operator=TACOp.MOVE, arg1=_operand(value), arg2=None)

    @staticmethod
    def simplify(instruction: TACInstruction) -> tuple[TACInstruction | None, str]:
        op, a, b, target = instruction.operator, instruction.arg1, instruction.arg2, instruction.result
        if op not in {TACOp.ADD, TACOp.SUBTRACT, TACOp.MULTIPLY, TACOp.DIVIDE, TACOp.REMAINDER} or target.data_type is not DataType.INT:
            return None, ""

        def is_number(operand, number):
            return operand.kind is OperandKind.CONSTANT and operand.value == number

        def move(value):
            return replace(instruction, operator=TACOp.MOVE, arg1=value, arg2=None), "algebraic_simplification"

        zero = Operand(OperandKind.CONSTANT, 0, DataType.INT)
        if op is TACOp.ADD:
            if is_number(a, 0):
                return move(b)
            if is_number(b, 0):
                return move(a)
        if op is TACOp.SUBTRACT:
            if is_number(b, 0):
                return move(a)
            if a == b:
                return move(zero)
        if op is TACOp.MULTIPLY:
            if is_number(a, 0) or is_number(b, 0):
                return move(zero)
            if is_number(a, 1):
                return move(b)
            if is_number(b, 1):
                return move(a)
            if is_number(a, 2) or is_number(b, 2):
                other = b if is_number(a, 2) else a
                return replace(instruction, operator=TACOp.ADD, arg1=other, arg2=other), "strength_reduction"
        if op is TACOp.DIVIDE and is_number(b, 1):
            return move(a)
        if op is TACOp.REMAINDER and is_number(b, 1):
            return move(zero)
        return None, ""

    def unreachable(self, code: list[_Located]) -> list[_Located]:
        successors = _successors(code)
        reachable = set()
        pending = [0]
        while pending:
            index = pending.pop()
            if index >= len(code):
                raise ValueError("Optimization introduced reachable fallthrough")
            if index not in reachable:
                reachable.add(index)
                pending.extend(successors[index])
        result = []
        for index, item in enumerate(code):
            if index in reachable:
                result.append(item)
            else:
                self.record("unreachable_code", item, None, "Instruction has no path from function entry")
        return result

    def dead_temporaries(self, code: list[_Located]) -> list[_Located]:
        successors = _successors(code)
        reads, writes = [], []
        for item in code:
            instruction = item.instruction
            reads.append({operand.value for operand in (instruction.arg1, instruction.arg2)
                          if operand is not None and operand.kind is OperandKind.TEMPORARY})
            writes.append({instruction.result.value} if instruction.result is not None
                          and instruction.result.kind is OperandKind.TEMPORARY else set())
        predecessors = [set() for _ in code]
        for index, targets in enumerate(successors):
            for target in targets:
                predecessors[target].add(index)
        incoming, outgoing = [set() for _ in code], [set() for _ in code]
        work = deque(reversed(range(len(code))))
        queued = set(work)
        while work:
            index = work.popleft()
            queued.remove(index)
            after = set().union(*(incoming[target] for target in successors[index]))
            before = reads[index] | (after - writes[index])
            if before != incoming[index] or after != outgoing[index]:
                incoming[index], outgoing[index] = before, after
                for predecessor in sorted(predecessors[index]):
                    if predecessor not in queued:
                        work.append(predecessor)
                        queued.add(predecessor)
        result = []
        for index, item in enumerate(code):
            instruction = item.instruction
            pure = instruction.operator in _PURE
            if instruction.operator in {TACOp.DIVIDE, TACOp.REMAINDER}:
                pure = instruction.arg2.kind is OperandKind.CONSTANT and instruction.arg2.value != 0
            if pure and writes[index] and not (writes[index] & outgoing[index]):
                self.record("dead_temporary", item, None, "Unused non-trapping temporary definition")
            else:
                result.append(item)
        return result


def format_optimization_log(result: OptimizationResult) -> str:
    lines = ["Optimization log:"]
    names = {symbol.symbol_id: symbol.name for symbol in result.original.symbols}
    if not result.changes:
        lines.append("  No optimizations applied.")
    for change in result.changes:
        lines.append(f"  pass {change.pass_number} | {change.section} | original index {change.original_index} | {change.rule}: {change.explanation}")
        after = "<removed>" if change.after is None else format_instruction(change.after, names)
        lines.append(f"    {format_instruction(change.before, names)} -> {after}")
    return "\n".join(lines)


def format_optimization(result: OptimizationResult) -> str:
    before, after = format_tac(result.original).splitlines(), format_tac(result.optimized).splitlines()
    width = max(len("Before TAC"), *(len(line) for line in before))
    lines = [f"{'Before TAC':<{width}} | After TAC", f"{'-' * width}-+-{'-' * 30}"]
    lines.extend(f"{left:<{width}} | {right}" for left, right in zip_longest(before, after, fillvalue=""))
    return "\n".join(lines) + "\n\n" + format_optimization_log(result)
