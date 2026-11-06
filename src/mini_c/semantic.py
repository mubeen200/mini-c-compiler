"""Phase 3: scoped resolution, type checking, and inspectable annotations."""

from dataclasses import dataclass
from typing import NoReturn

from mini_c.ast_nodes import (
    Assignment, Binary, Block, Call, Expression, ExpressionStatement, For,
    FunctionDeclaration, Identifier, If, Index, Literal, Program, Return,
    Statement, Unary, VariableDeclaration, While,
)
from mini_c.compiler_types import (
    ASTNode, CompilerError, DataType, Diagnostic, Phase, arithmetic_type,
    can_assign, to_data,
)
from mini_c.constant_eval import (
    ConstantValue, convert_constant, evaluate_constant, is_constant_expression,
)
from mini_c.diagnostic_hints import BUILTIN_NAMES, KEYWORDS, spelling_hint
from mini_c.symbol_table import ScopeKind, Symbol, SymbolCategory, SymbolTable


BUILTINS = {
    "input": {"symbol_id": "builtin:input", "return_type": "int", "parameters": []},
    "print": {"symbol_id": "builtin:print", "return_type": "void", "parameters": ["scalar"]},
}


@dataclass
class SemanticResult:
    program: Program
    symbol_table: SymbolTable
    global_values: dict[str, ConstantValue]

    def to_dict(self) -> dict:
        return {
            "ast": self.program.to_dict(), "symbols": self.symbol_table.dump(),
            "global_values": to_data(self.global_values), "builtins": to_data(BUILTINS),
        }


def analyze(program: Program) -> SemanticResult:
    """Annotate a parsed AST in place, returning a fresh symbol table on success.

    A failure may leave partial annotations on the supplied AST; callers must
    not lower it. Front-end orchestration exposes only the prior successful AST.
    """
    return _Analyzer().run(program)


class _Analyzer:
    def __init__(self) -> None:
        self.table = SymbolTable()
        self.global_values: dict[str, ConstantValue] = {}
        self.function: FunctionDeclaration | None = None

    def error(self, node: ASTNode, message: str, code: str | None = None) -> NoReturn:
        raise CompilerError(Diagnostic(Phase.SEMANTIC, message, node.span, code))

    def run(self, program: Program) -> SemanticResult:
        # Declare all globals/signatures first, in source order, so recursion,
        # forward calls, and global references from any function body resolve.
        for declaration in program.declarations:
            if isinstance(declaration, FunctionDeclaration):
                symbol = self.table.declare(
                    declaration.name, declaration.return_type, declaration.span,
                    category=SymbolCategory.FUNCTION,
                    parameter_types=tuple(p.data_type for p in declaration.parameters),
                )
            else:
                symbol = self.declare_variable(declaration)
            declaration.symbol_id = symbol.symbol_id
        main = self.table.resolve("main")
        if main is None:
            self.error(program, "Program requires exactly one int main() function", "SEMANTIC_MAIN")
        if (main.category is not SymbolCategory.FUNCTION or main.data_type is not DataType.INT
                or main.parameter_types):
            main_node = next(d for d in program.declarations if d.name == "main")
            self.error(main_node, "Entry point must be int main() with no parameters", "SEMANTIC_MAIN")
        for declaration in program.declarations:
            if isinstance(declaration, VariableDeclaration):
                self.global_initializer(declaration)
        for declaration in program.declarations:
            if isinstance(declaration, FunctionDeclaration):
                self.check_function(declaration)
        return SemanticResult(program, self.table, self.global_values)

    def declare_variable(self, node: VariableDeclaration) -> Symbol:
        category = SymbolCategory.ARRAY if node.array_size is not None else SymbolCategory.VARIABLE
        symbol = self.table.declare(node.name, node.data_type, node.span,
                                    category=category, array_size=node.array_size)
        node.symbol_id = symbol.symbol_id
        return symbol

    def global_initializer(self, node: VariableDeclaration) -> None:
        if node.array_size is not None:
            return  # Arrays are zero-filled by the execution engines.
        if node.initializer is None:
            zero = 0.0 if node.data_type is DataType.FLOAT else False if node.data_type is DataType.BOOL else 0
            value = ConstantValue(node.data_type, zero)
        else:
            # Forbid every nonliteral syntax, including in short-circuited arms,
            # before name resolution could accept a global variable reference.
            if not is_constant_expression(node.initializer):
                self.error(node.initializer, "Global initializer must contain only literals and operators")
            source_type = self.expression(node.initializer)
            self.assignment_type(node.initializer, node.data_type, source_type)
            try:
                value = evaluate_constant(node.initializer)
            except ZeroDivisionError:
                self.error(node.initializer, "Division or remainder by zero in global initializer")
            value = convert_constant(value, node.data_type)
        self.global_values[node.symbol_id] = value

    def check_function(self, node: FunctionDeclaration) -> None:
        self.function = node
        try:
            with self.table.scope(ScopeKind.FUNCTION) as scope:
                node.body.scope_id = scope.scope_id
                for parameter in node.parameters:
                    symbol = self.table.declare(parameter.name, parameter.data_type,
                                                parameter.span, is_parameter=True)
                    parameter.symbol_id = symbol.symbol_id
                guaranteed_return = self.block(node.body, new_scope=False)
                if node.return_type is not DataType.VOID and node.name != "main" and not guaranteed_return:
                    self.error(node, f"Function '{node.name}' must return a value on every path")
        finally:
            self.function = None

    def block(self, node: Block, *, new_scope: bool = True) -> bool:
        if new_scope:
            with self.table.scope() as scope:
                node.scope_id = scope.scope_id
                return self.block(node, new_scope=False)
        guaranteed_return = False
        for statement in node.statements:
            # Check unreachable source too; return coverage must not bypass
            # diagnostics or silently leave nodes unannotated.
            statement_returns = self.statement(statement)
            guaranteed_return = guaranteed_return or statement_returns
        return guaranteed_return

    def statement(self, node: Statement) -> bool:
        if isinstance(node, VariableDeclaration):
            if node.initializer is not None:
                source_type = self.expression(node.initializer)
                self.assignment_type(node.initializer, node.data_type, source_type)
            self.declare_variable(node)  # Initializer sees only outer declarations.
        elif isinstance(node, Block):
            return self.block(node)
        elif isinstance(node, ExpressionStatement):
            if node.expression is not None:
                self.expression(node.expression)
        elif isinstance(node, If):
            self.scalar(node.condition)
            then_returns = self.statement(node.then_branch)
            else_returns = self.statement(node.else_branch) if node.else_branch is not None else False
            return then_returns and else_returns
        elif isinstance(node, While):
            self.scalar(node.condition)
            self.statement(node.body)
        elif isinstance(node, For):
            with self.table.scope() as scope:
                node.scope_id = scope.scope_id
                if isinstance(node.initializer, VariableDeclaration):
                    self.statement(node.initializer)
                elif node.initializer is not None:
                    self.expression(node.initializer)
                if node.condition is not None:
                    self.scalar(node.condition)
                if node.update is not None:
                    self.expression(node.update)
                self.statement(node.body)
        elif isinstance(node, Return):
            expected = self.function.return_type
            if node.value is None:
                if expected is not DataType.VOID:
                    self.error(node, "Non-void function must return a value")
            else:
                if expected is DataType.VOID:
                    self.error(node, "Void function cannot return an expression")
                self.assignment_type(node.value, expected, self.expression(node.value))
            return True
        else:
            raise TypeError(f"Unknown statement: {type(node).__name__}")
        return False

    def assignment_type(self, node: ASTNode, target: DataType, source: DataType) -> None:
        if not can_assign(target, source):
            self.error(node, f"Cannot assign {source.value} to {target.value}; only exact types and widening conversions are allowed")

    def scalar(self, node: Expression) -> DataType:
        kind = self.expression(node)
        if kind is DataType.VOID:
            self.error(node, "Expected scalar value, found void expression")
        return kind

    def resolve(self, node: Identifier, *, call_target: bool = False) -> Symbol:
        symbol = self.table.resolve(node.name)
        if symbol is None:
            if node.name in BUILTINS:
                usage = "input()" if node.name == "input" else "print(expression)"
                self.error(node, f"Built-in '{node.name}' must be called with parentheses: use {usage}")
            # In a syntactically valid call, prefer callable built-ins. For
            # example, 'inpt()' is near both 'input' and the noncallable 'int'.
            suggestion = spelling_hint(node.name, BUILTIN_NAMES) if call_target else None
            suggestion = suggestion or spelling_hint(node.name, KEYWORDS | BUILTIN_NAMES)
            message = f"Undeclared identifier '{node.name}'"
            if suggestion:
                message += f"; did you mean '{suggestion}'?"
            self.error(node, message)
        node.symbol_id = symbol.symbol_id
        node.inferred_type = symbol.data_type
        return symbol

    def lvalue(self, node: Expression) -> DataType:
        if isinstance(node, Identifier):
            symbol = self.resolve(node)
            if symbol.category is not SymbolCategory.VARIABLE:
                self.error(node, "Assignment/increment requires a modifiable scalar variable or array element")
            return symbol.data_type
        if isinstance(node, Index):
            return self.expression(node)
        self.error(node, "Assignment/increment requires a modifiable scalar variable or array element")

    def expression(self, node: Expression) -> DataType:
        if isinstance(node, Literal):
            if node.data_type is DataType.INT and not -(2**31) <= node.value < 2**31:
                self.error(node, "Integer magnitude 2147483648 is valid only directly under unary minus")
            kind = node.data_type
        elif isinstance(node, Identifier):
            symbol = self.resolve(node)
            if symbol.category is not SymbolCategory.VARIABLE:
                self.error(node, f"'{node.name}' is a {symbol.category.value}, not a scalar value")
            kind = symbol.data_type
        elif isinstance(node, Index):
            if not isinstance(node.array, Identifier):
                self.error(node.array, "Indexing requires a named one-dimensional array")
            symbol = self.resolve(node.array)
            if symbol.category is not SymbolCategory.ARRAY:
                self.error(node.array, f"'{symbol.name}' is not an array")
            index_type = self.expression(node.index)
            if index_type not in {DataType.INT, DataType.CHAR}:
                self.error(node.index, "Array index must have type int or char")
            try:
                index = evaluate_constant(node.index)
            except ZeroDivisionError:
                index = None  # A local expression trap remains a runtime error.
            if index is not None and not 0 <= index.value < symbol.array_size:
                self.error(node.index, f"Constant index {index.value} outside array '{symbol.name}' bounds [0, {symbol.array_size})")
            kind = symbol.data_type
        elif isinstance(node, Call):
            kind = self.call(node)
        elif isinstance(node, Assignment):
            target = self.lvalue(node.target)
            source = self.expression(node.value)
            if node.operator != "=":
                source = self.numeric(node, node.operator[0], target, source)
            self.assignment_type(node, target, source)
            kind = target
        elif isinstance(node, Unary):
            if node.operator in {"++", "--"}:
                kind = self.lvalue(node.operand)
                if kind not in {DataType.INT, DataType.FLOAT}:
                    self.error(node, "Increment/decrement requires int or float l-value")
            elif (node.operator == "-" and isinstance(node.operand, Literal)
                  and node.operand.data_type is DataType.INT and node.operand.value == 2**31):
                node.operand.inferred_type = DataType.INT
                kind = DataType.INT
            elif node.operator == "!":
                self.scalar(node.operand)
                kind = DataType.BOOL
            else:
                operand_type = self.expression(node.operand)
                kind = self.numeric(node, node.operator, operand_type, operand_type)
        elif isinstance(node, Binary):
            left = self.expression(node.left)
            right = self.expression(node.right)
            if node.operator in {"&&", "||"}:
                if DataType.VOID in (left, right):
                    self.error(node, "Logical operators require scalar operands")
                kind = DataType.BOOL
            elif node.operator in {"==", "!="} and left is right is DataType.BOOL:
                kind = DataType.BOOL
            elif node.operator in {"==", "!=", "<", "<=", ">", ">="}:
                self.numeric(node, node.operator, left, right)
                kind = DataType.BOOL
            else:
                kind = self.numeric(node, node.operator, left, right)
        else:
            raise TypeError(f"Unknown expression: {type(node).__name__}")
        node.inferred_type = kind
        return kind

    def numeric(self, node: Expression, operator: str, left: DataType, right: DataType) -> DataType:
        try:
            result = arithmetic_type(left, right)
        except ValueError:
            self.error(node, f"Operator '{operator}' requires int, float, or char operands")
        if operator == "%" and result is not DataType.INT:
            self.error(node, "Remainder requires integer operands")
        return result

    def call(self, node: Call) -> DataType:
        if not isinstance(node.callee, Identifier):
            self.error(node.callee, "Call requires a named function")
        name = node.callee.name
        if name in BUILTINS:
            expected_count = 0 if name == "input" else 1
            if len(node.arguments) != expected_count:
                self.error(node, f"Built-in '{name}' expects {expected_count} arguments, got {len(node.arguments)}")
            if name == "print":
                self.scalar(node.arguments[0])
            result_type = DataType.INT if name == "input" else DataType.VOID
            node.symbol_id = node.callee.symbol_id = BUILTINS[name]["symbol_id"]
            node.callee.inferred_type = result_type
            return result_type
        symbol = self.resolve(node.callee, call_target=True)
        if symbol.category is not SymbolCategory.FUNCTION:
            self.error(node.callee, f"'{name}' is not a function")
        if len(node.arguments) != len(symbol.parameter_types):
            self.error(node, f"Function '{name}' expects {len(symbol.parameter_types)} arguments, got {len(node.arguments)}")
        for argument, expected in zip(node.arguments, symbol.parameter_types):
            self.assignment_type(argument, expected, self.expression(argument))
        node.symbol_id = symbol.symbol_id
        return symbol.data_type


def format_symbol_table(table: SymbolTable) -> str:
    columns = ("Identifier Name", "Data Type", "Category", "Scope Level", "Memory Offset", "Size", "Line Declared", "Symbol ID")
    rows = [(s["identifier_name"], s["data_type"], s["category"], str(s["scope_level"]),
             str(s["memory_offset"]) if s["memory_offset"] is not None else "—",
             str(s["size"]), str(s["line_declared"]), s["symbol_id"])
            for s in table.dump()]
    widths = [max([len(label)] + [len(row[i]) for row in rows]) for i, label in enumerate(columns)]
    lines = [" | ".join(label.ljust(width) for label, width in zip(columns, widths)),
             "-+-".join("-" * width for width in widths)]
    lines.extend(" | ".join(value.ljust(width) for value, width in zip(row, widths)) for row in rows)
    return "\n".join(lines)
