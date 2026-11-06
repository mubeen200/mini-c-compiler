"""Concrete syntax-independent nodes shared by all later phases."""

from dataclasses import dataclass
from typing import Iterator

from mini_c.compiler_types import ASTNode, DataType


@dataclass(kw_only=True)
class Expression(ASTNode):
    inferred_type: DataType | None = None


@dataclass(kw_only=True)
class Literal(Expression):
    value: int | float | bool
    data_type: DataType


@dataclass(kw_only=True)
class Identifier(Expression):
    name: str
    symbol_id: str | None = None


@dataclass(kw_only=True)
class Binary(Expression):
    operator: str
    left: Expression
    right: Expression


@dataclass(kw_only=True)
class Unary(Expression):
    operator: str
    operand: Expression
    postfix: bool = False


@dataclass(kw_only=True)
class Assignment(Expression):
    operator: str
    target: Expression
    value: Expression


@dataclass(kw_only=True)
class Index(Expression):
    array: Expression
    index: Expression


@dataclass(kw_only=True)
class Call(Expression):
    callee: Expression
    arguments: list[Expression]
    symbol_id: str | None = None


@dataclass(kw_only=True)
class Statement(ASTNode):
    pass


@dataclass(kw_only=True)
class VariableDeclaration(Statement):
    name: str
    data_type: DataType
    array_size: int | None = None
    initializer: Expression | None = None
    symbol_id: str | None = None


@dataclass(kw_only=True)
class Block(Statement):
    statements: list[Statement]
    scope_id: int | None = None


@dataclass(kw_only=True)
class ExpressionStatement(Statement):
    expression: Expression | None  # None represents an empty statement.


@dataclass(kw_only=True)
class If(Statement):
    condition: Expression
    then_branch: Statement
    else_branch: Statement | None = None


@dataclass(kw_only=True)
class While(Statement):
    condition: Expression
    body: Statement


@dataclass(kw_only=True)
class For(Statement):
    initializer: VariableDeclaration | Expression | None
    condition: Expression | None
    update: Expression | None
    body: Statement
    scope_id: int | None = None


@dataclass(kw_only=True)
class Return(Statement):
    value: Expression | None = None


@dataclass(kw_only=True)
class Parameter(ASTNode):
    name: str
    data_type: DataType
    symbol_id: str | None = None


@dataclass(kw_only=True)
class FunctionDeclaration(ASTNode):
    name: str
    return_type: DataType
    parameters: list[Parameter]
    body: Block
    symbol_id: str | None = None


@dataclass(kw_only=True)
class Program(ASTNode):
    declarations: list[VariableDeclaration | FunctionDeclaration]


def child_nodes(node: ASTNode) -> Iterator[ASTNode]:
    """Walk direct children in dataclass/source order, ignoring annotations."""
    for value in vars(node).values():
        if isinstance(value, ASTNode):
            yield value
        elif isinstance(value, list):
            yield from (item for item in value if isinstance(item, ASTNode))


def format_tree(node: ASTNode, depth: int = 0) -> str:
    label = type(node).__name__
    for attribute in ("name", "operator", "value"):
        value = getattr(node, attribute, None)
        if value is not None and not isinstance(value, ASTNode):
            label += f" {attribute}={value!r}"
    if isinstance(node, Unary):
        label += f" postfix={node.postfix}"
    if isinstance(node, (VariableDeclaration, Parameter)):
        label += f" type={node.data_type.value}"
    if isinstance(node, VariableDeclaration) and node.array_size is not None:
        label += f" array_size={node.array_size}"
    if isinstance(node, FunctionDeclaration):
        label += f" return_type={node.return_type.value}"
    for attribute in ("inferred_type", "symbol_id", "scope_id"):
        value = getattr(node, attribute, None)
        if value is not None:
            label += f" {attribute}={value}"
    lines = ["  " * depth + label]
    lines.extend(format_tree(child, depth + 1) for child in child_nodes(node))
    return "\n".join(lines)
