"""Phase 4: lower validated ASTs into explicit typed, ordered TAC.

Every variable read is captured in a temporary. This intentionally conservative
IR preserves values across later side effects; optimization can remove safe
copies later. Logical merge temporaries have multiple branch-local definitions.
"""

from dataclasses import dataclass

from mini_c.ast_nodes import (
    Assignment, Binary, Block, Call, Expression, ExpressionStatement, For,
    FunctionDeclaration, Identifier, If, Index, Literal, Parameter, Return, Statement,
    Unary, VariableDeclaration, While, child_nodes,
)
from mini_c.compiler_types import DataType, SourceSpan, arithmetic_type, can_assign
from mini_c.semantic import SemanticResult
from mini_c.symbol_table import SymbolCategory
from mini_c.tac import (
    Operand, OperandKind, TACFunction, TACInstruction, TACOp, TACProgram,
)


@dataclass(frozen=True)
class _Location:
    storage: Operand
    index: Operand | None = None


def generate_tac(semantic: SemanticResult) -> TACProgram:
    """Lower only a successful semantic result; do not mutate its annotations."""
    lowerer = _Lowerer(semantic)
    program = lowerer.run()
    from mini_c.tac_validation import validate_tac
    validate_tac(program)
    return program


class _Lowerer:
    def __init__(self, semantic: SemanticResult):
        self.semantic = semantic
        self.symbols = {symbol.symbol_id: symbol for symbol in semantic.symbol_table.symbols}
        self.instructions: list[TACInstruction] = []
        self.temp_count = 0
        self.label_count = 0
        self.return_type = DataType.VOID

    def run(self) -> TACProgram:
        pending = [self.semantic.program]
        while pending:
            node = pending.pop()
            if isinstance(node, Expression) and node.inferred_type is None:
                raise ValueError("TAC lowering requires a semantically annotated AST")
            if isinstance(node, (FunctionDeclaration, VariableDeclaration, Parameter, Identifier, Call)) and node.symbol_id is None:
                raise ValueError("TAC lowering requires resolved symbol IDs")
            if isinstance(node, (Block, For)) and node.scope_id is None:
                raise ValueError("TAC lowering requires resolved scopes")
            pending.extend(child_nodes(node))
        for declaration in self.semantic.program.declarations:
            if not isinstance(declaration, VariableDeclaration):
                continue
            destination = self.symbol(declaration.symbol_id)
            if declaration.array_size is not None:
                self.emit(TACOp.ZERO_ARRAY, self.constant(declaration.array_size, DataType.INT),
                          result=destination, span=declaration.span)
            else:
                value = self.semantic.global_values[declaration.symbol_id]
                self.emit(TACOp.MOVE, self.constant(value.value, value.data_type),
                          result=destination, span=declaration.span)
        initializers = tuple(self.instructions)
        functions = []
        for declaration in self.semantic.program.declarations:
            if isinstance(declaration, FunctionDeclaration):
                functions.append(self.function(declaration))
        main = self.semantic.symbol_table.resolve("main")
        return TACProgram(tuple(functions), initializers,
                          self.semantic.symbol_table.symbols, main.symbol_id)

    def symbol(self, symbol_id: str) -> Operand:
        symbol = self.symbols[symbol_id]
        return Operand(OperandKind.SYMBOL, symbol_id, symbol.data_type)

    @staticmethod
    def constant(value: int | float | bool, data_type: DataType) -> Operand:
        return Operand(OperandKind.CONSTANT, value, data_type)

    @staticmethod
    def zero(data_type: DataType) -> Operand:
        value = 0.0 if data_type is DataType.FLOAT else False if data_type is DataType.BOOL else 0
        return Operand(OperandKind.CONSTANT, value, data_type)

    def temporary(self, data_type: DataType) -> Operand:
        operand = Operand(OperandKind.TEMPORARY, f"t{self.temp_count}", data_type)
        self.temp_count += 1
        return operand

    def label(self) -> Operand:
        operand = Operand(OperandKind.LABEL, f"L{self.label_count}")
        self.label_count += 1
        return operand

    def emit(self, op, arg1=None, arg2=None, result=None, *, span: SourceSpan) -> None:
        self.instructions.append(TACInstruction(op, arg1, arg2, result, span))

    def convert(self, value: Operand, target: DataType, span: SourceSpan) -> Operand:
        if value.data_type is target:
            return value
        if not can_assign(target, value.data_type):
            raise ValueError("Invalid conversion in semantic/TAC handoff")
        destination = self.temporary(target)
        self.emit(TACOp.CONVERT, value, result=destination, span=span)
        return destination

    def value(self, node: Expression) -> Operand:
        value = self.expression(node)
        if value is None:
            raise ValueError("Void expression used as a value in semantic/TAC handoff")
        return value

    def location(self, node: Expression) -> _Location:
        if isinstance(node, Identifier):
            return _Location(self.symbol(node.symbol_id))
        if isinstance(node, Index):
            storage = self.symbol(node.array.symbol_id)
            index = self.convert(self.value(node.index), DataType.INT, node.index.span)
            # Resolving an array destination validates it before evaluating its
            # RHS. Loads/stores retain their own checks as a defensive contract.
            self.emit(TACOp.BOUNDS_CHECK, storage, index, span=node.span)
            return _Location(storage, index)
        raise ValueError("Invalid l-value in semantic/TAC handoff")

    def load(self, location: _Location, span: SourceSpan) -> Operand:
        result = self.temporary(location.storage.data_type)
        if location.index is None:
            self.emit(TACOp.MOVE, location.storage, result=result, span=span)
        else:
            self.emit(TACOp.ARRAY_LOAD, location.storage, location.index, result, span=span)
        return result

    def store(self, location: _Location, value: Operand, span: SourceSpan) -> None:
        if location.index is None:
            self.emit(TACOp.MOVE, value, result=location.storage, span=span)
        else:
            self.emit(TACOp.ARRAY_STORE, location.index, value, location.storage, span=span)

    def function(self, node: FunctionDeclaration) -> TACFunction:
        self.instructions = []
        self.return_type = node.return_type
        for index, parameter in enumerate(node.parameters):
            self.emit(TACOp.PARAMETER, self.constant(index, DataType.INT),
                      result=self.symbol(parameter.symbol_id), span=parameter.span)
        self.statement(node.body)
        if not self.instructions or self.instructions[-1].operator is not TACOp.RETURN:
            if node.name == "main":
                self.emit(TACOp.RETURN, self.zero(DataType.INT), span=node.body.span)
            elif node.return_type is DataType.VOID:
                self.emit(TACOp.RETURN, span=node.body.span)
        owner = node.body.scope_id
        locals_ = tuple(symbol.symbol_id for symbol in self.symbols.values()
                        if symbol.category is not SymbolCategory.FUNCTION
                        and not symbol.is_parameter
                        and self.semantic.symbol_table.scopes[symbol.scope_id].storage_owner == owner)
        return TACFunction(node.symbol_id, node.return_type,
                           tuple(p.symbol_id for p in node.parameters),
                           tuple(self.instructions), locals_)

    def statement(self, node: Statement) -> None:
        if isinstance(node, Block):
            for statement in node.statements:
                self.statement(statement)
        elif isinstance(node, VariableDeclaration):
            destination = self.symbol(node.symbol_id)
            if node.array_size is not None:
                self.emit(TACOp.ZERO_ARRAY, self.constant(node.array_size, DataType.INT),
                          result=destination, span=node.span)
            else:
                value = self.value(node.initializer) if node.initializer is not None else self.zero(node.data_type)
                self.emit(TACOp.MOVE, self.convert(value, node.data_type, node.span),
                          result=destination, span=node.span)
        elif isinstance(node, ExpressionStatement):
            if node.expression is not None:
                self.expression(node.expression)
        elif isinstance(node, If):
            condition = self.value(node.condition)
            otherwise = self.label()
            self.emit(TACOp.BRANCH_FALSE, condition, result=otherwise, span=node.condition.span)
            self.statement(node.then_branch)
            if node.else_branch is None:
                self.emit(TACOp.LABEL, result=otherwise, span=node.span)
            else:
                end = self.label()
                self.emit(TACOp.JUMP, result=end, span=node.span)
                self.emit(TACOp.LABEL, result=otherwise, span=node.span)
                self.statement(node.else_branch)
                self.emit(TACOp.LABEL, result=end, span=node.span)
        elif isinstance(node, (While, For)):
            if isinstance(node, For) and node.initializer is not None:
                if isinstance(node.initializer, VariableDeclaration):
                    self.statement(node.initializer)
                else:
                    self.expression(node.initializer)
            start, end = self.label(), self.label()
            self.emit(TACOp.LABEL, result=start, span=node.span)
            if node.condition is not None:
                self.emit(TACOp.BRANCH_FALSE, self.value(node.condition), result=end, span=node.condition.span)
            self.statement(node.body)
            if isinstance(node, For) and node.update is not None:
                self.expression(node.update)
            self.emit(TACOp.JUMP, result=start, span=node.span)
            self.emit(TACOp.LABEL, result=end, span=node.span)
        elif isinstance(node, Return):
            value = self.convert(self.value(node.value), self.return_type, node.span) if node.value is not None else None
            self.emit(TACOp.RETURN, value, span=node.span)
        else:
            raise TypeError(f"Unknown statement: {type(node).__name__}")

    def expression(self, node: Expression) -> Operand | None:
        if isinstance(node, Literal):
            return self.constant(node.value, node.data_type)
        if isinstance(node, (Identifier, Index)):
            return self.load(self.location(node), node.span)
        if isinstance(node, Assignment):
            location = self.location(node.target)
            right = self.value(node.value)  # RHS before current destination load.
            if node.operator != "=":
                left = self.load(location, node.target.span)
                result_type = arithmetic_type(left.data_type, right.data_type)
                left = self.convert(left, result_type, node.span)
                right = self.convert(right, result_type, node.span)
                result = self.temporary(result_type)
                self.emit(TACOp(node.operator[0]), left, right, result, span=node.span)
                right = result
            right = self.convert(right, location.storage.data_type, node.span)
            self.store(location, right, node.span)
            return right
        if isinstance(node, Unary):
            if node.operator in {"++", "--"}:
                location = self.location(node.operand)
                old = self.load(location, node.operand.span)
                updated = self.temporary(old.data_type)
                one = self.constant(1.0 if old.data_type is DataType.FLOAT else 1, old.data_type)
                self.emit(TACOp.ADD if node.operator == "++" else TACOp.SUBTRACT,
                          old, one, updated, span=node.span)
                self.store(location, updated, node.span)
                return old if node.postfix else updated
            if (node.operator == "-" and isinstance(node.operand, Literal)
                    and node.operand.data_type is DataType.INT and node.operand.value == 2**31):
                return self.constant(-(2**31), DataType.INT)
            value = self.value(node.operand)
            if node.operator == "!":
                result = self.temporary(DataType.BOOL)
                self.emit(TACOp.NOT, value, result=result, span=node.span)
                return result
            value = self.convert(value, node.inferred_type, node.span)
            if node.operator == "+":
                return value
            result = self.temporary(value.data_type)
            self.emit(TACOp.NEGATE, value, result=result, span=node.span)
            return result
        if isinstance(node, Binary):
            if node.operator in {"&&", "||"}:
                return self.logical(node)
            left = self.value(node.left)  # Capture before RHS calls/updates.
            right = self.value(node.right)
            common = DataType.BOOL if left.data_type is right.data_type is DataType.BOOL else arithmetic_type(left.data_type, right.data_type)
            left = self.convert(left, common, node.span)
            right = self.convert(right, common, node.span)
            result = self.temporary(node.inferred_type)
            self.emit(TACOp(node.operator), left, right, result, span=node.span)
            return result
        if isinstance(node, Call):
            if node.symbol_id == "builtin:input":
                result = self.temporary(DataType.INT)
                self.emit(TACOp.INPUT, result=result, span=node.span)
                return result
            if node.symbol_id == "builtin:print":
                self.emit(TACOp.PRINT, self.value(node.arguments[0]), span=node.span)
                return None
            function = self.symbols[node.symbol_id]
            arguments = [self.convert(self.value(argument), expected, argument.span)
                         for argument, expected in zip(node.arguments, function.parameter_types)]
            for argument in arguments:
                self.emit(TACOp.ARGUMENT, argument, span=node.span)
            result = None if function.data_type is DataType.VOID else self.temporary(function.data_type)
            self.emit(TACOp.CALL, Operand(OperandKind.FUNCTION, node.symbol_id),
                      self.constant(len(arguments), DataType.INT), result, span=node.span)
            return result
        raise TypeError(f"Unknown expression: {type(node).__name__}")

    def boolean(self, value: Operand, span: SourceSpan) -> Operand:
        if value.data_type is DataType.BOOL:
            return value
        inverted = self.temporary(DataType.BOOL)
        normalized = self.temporary(DataType.BOOL)
        self.emit(TACOp.NOT, value, result=inverted, span=span)
        self.emit(TACOp.NOT, inverted, result=normalized, span=span)
        return normalized

    def logical(self, node: Binary) -> Operand:
        left = self.value(node.left)
        result = self.temporary(DataType.BOOL)
        if node.operator == "&&":
            end = self.label()
            self.emit(TACOp.MOVE, self.constant(False, DataType.BOOL), result=result, span=node.span)
            self.emit(TACOp.BRANCH_FALSE, left, result=end, span=node.left.span)
        else:
            rhs, end = self.label(), self.label()
            self.emit(TACOp.MOVE, self.constant(True, DataType.BOOL), result=result, span=node.span)
            self.emit(TACOp.BRANCH_FALSE, left, result=rhs, span=node.left.span)
            self.emit(TACOp.JUMP, result=end, span=node.span)
            self.emit(TACOp.LABEL, result=rhs, span=node.span)
        right = self.boolean(self.value(node.right), node.right.span)
        self.emit(TACOp.MOVE, right, result=result, span=node.span)
        self.emit(TACOp.LABEL, result=end, span=node.span)
        return result
