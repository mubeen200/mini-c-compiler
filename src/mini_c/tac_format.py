"""Deterministic TAC listing and quadruple table for CLI/dashboard inspection."""

from mini_c.tac import OperandKind, TACInstruction, TACOp, TACProgram


def format_operand(operand, names: dict[str, str]) -> str:
    if operand is None:
        return "—"
    if operand.kind is OperandKind.CONSTANT:
        return str(operand.value).lower() if type(operand.value) is bool else repr(operand.value)
    if operand.kind in {OperandKind.SYMBOL, OperandKind.FUNCTION}:
        return f"{operand.value}({names[operand.value]})"
    return operand.value


def format_instruction(instruction: TACInstruction, names: dict[str, str]) -> str:
    a, b, result = (format_operand(operand, names) for operand in
                    (instruction.arg1, instruction.arg2, instruction.result))
    op = instruction.operator
    if op is TACOp.MOVE:
        return f"{result} = {a}"
    if op is TACOp.CONVERT:
        return f"{result} = convert<{instruction.result.data_type.value}> {a}"
    if op in {TACOp.NEGATE, TACOp.NOT}:
        return f"{result} = {'-' if op is TACOp.NEGATE else '!'} {a}"
    if op is TACOp.LABEL:
        return f"{result}:"
    if op is TACOp.JUMP:
        return f"goto {result}"
    if op is TACOp.BRANCH_FALSE:
        return f"if_false {a} goto {result}"
    if op is TACOp.BOUNDS_CHECK:
        return f"bounds_check {a}[{b}]"
    if op is TACOp.ARRAY_LOAD:
        return f"{result} = {a}[{b}]"
    if op is TACOp.ARRAY_STORE:
        return f"{result}[{a}] = {b}"
    if op is TACOp.ZERO_ARRAY:
        return f"zero_array {result}, {a}"
    if op is TACOp.ARGUMENT:
        return f"argument {a}"
    if op is TACOp.PARAMETER:
        return f"{result} = parameter {a}"
    if op is TACOp.CALL:
        return (f"{result} = " if instruction.result is not None else "") + f"call {a}, {b}"
    if op is TACOp.RETURN:
        return "return" + (f" {a}" if instruction.arg1 is not None else "")
    if op is TACOp.PRINT:
        return f"print {a}"
    if op is TACOp.INPUT:
        return f"{result} = input"
    return f"{result} = {a} {op.value} {b}"


def format_tac(program: TACProgram) -> str:
    names = {symbol.symbol_id: symbol.name for symbol in program.symbols}
    lines = ["globals:"]
    index = 0
    sections = [(None, program.global_initializers)]
    sections.extend((function, function.instructions) for function in program.functions)
    for function, instructions in sections:
        if function is not None:
            parameters = ", ".join(function.parameter_ids)
            lines.extend(["", f"function {names[function.symbol_id]} [{function.symbol_id}]({parameters}): {function.return_type.value}"])
        for instruction in instructions:
            lines.append(f"  {index:04d}: {format_instruction(instruction, names)}")
            index += 1
    return "\n".join(lines)


def format_quadruples(program: TACProgram) -> str:
    names = {symbol.symbol_id: symbol.name for symbol in program.symbols}
    headers = ("Section", "Index", "Operator", "Arg1", "Arg2", "Result")
    rows = []
    index = 0
    sections = [("globals", program.global_initializers)]
    sections.extend((function.symbol_id, function.instructions) for function in program.functions)
    for section, instructions in sections:
        for instruction in instructions:
            rows.append((section, str(index), instruction.operator.value,
                         *(format_operand(operand, names) for operand in
                           (instruction.arg1, instruction.arg2, instruction.result))))
            index += 1
    widths = [max([len(label)] + [len(row[i]) for row in rows]) for i, label in enumerate(headers)]
    lines = [" | ".join(label.ljust(width) for label, width in zip(headers, widths)),
             "-+-".join("-" * width for width in widths)]
    lines.extend(" | ".join(value.ljust(width) for value, width in zip(row, widths)) for row in rows)
    return "\n".join(lines)
