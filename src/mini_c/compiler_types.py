"""Shared source, token, diagnostic, AST, and phase-result contracts.

Concrete nodes live in ast_nodes; scoped storage lives in symbol_table. Keeping
their base contracts here prevents front-end/back-end import cycles.
"""

from dataclasses import dataclass, fields, is_dataclass
from enum import StrEnum
import math
from typing import Any


@dataclass(frozen=True, order=True)
class SourceLocation:
    line: int
    column: int

    def __post_init__(self) -> None:
        if self.line < 1 or self.column < 1:
            raise ValueError("Source locations are one-based")


@dataclass(frozen=True)
class SourceSpan:
    """Start inclusive, end exclusive; offsets refer to the original source."""

    start: SourceLocation
    end: SourceLocation

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError("Source span ends before it starts")


class DataType(StrEnum):
    INT = "int"
    FLOAT = "float"
    CHAR = "char"
    BOOL = "bool"
    VOID = "void"

    @property
    def size(self) -> int:
        return 0 if self is DataType.VOID else 4


def can_assign(target: DataType, source: DataType) -> bool:
    """Revision-1 assignment, argument, and return conversions."""
    if DataType.VOID in (target, source):
        return False
    return target == source or (target, source) in {
        (DataType.INT, DataType.CHAR),
        (DataType.FLOAT, DataType.CHAR),
        (DataType.FLOAT, DataType.INT),
    }


def arithmetic_type(left: DataType, right: DataType) -> DataType:
    numeric = {DataType.INT, DataType.FLOAT, DataType.CHAR}
    if left not in numeric or right not in numeric:
        raise ValueError("Arithmetic requires int, float, or char operands")
    return DataType.FLOAT if DataType.FLOAT in (left, right) else DataType.INT


class TokenKind(StrEnum):
    IDENTIFIER = "IDENTIFIER"
    INT_LITERAL = "INT_LITERAL"
    FLOAT_LITERAL = "FLOAT_LITERAL"
    CHAR_LITERAL = "CHAR_LITERAL"
    INT = "int"
    FLOAT = "float"
    CHAR = "char"
    BOOL = "bool"
    VOID = "void"
    TRUE = "true"
    FALSE = "false"
    IF = "if"
    ELSE = "else"
    WHILE = "while"
    FOR = "for"
    RETURN = "return"
    PLUS = "+"
    MINUS = "-"
    STAR = "*"
    SLASH = "/"
    PERCENT = "%"
    EQUAL = "="
    PLUS_EQUAL = "+="
    MINUS_EQUAL = "-="
    STAR_EQUAL = "*="
    SLASH_EQUAL = "/="
    PERCENT_EQUAL = "%="
    PLUS_PLUS = "++"
    MINUS_MINUS = "--"
    EQUAL_EQUAL = "=="
    BANG_EQUAL = "!="
    LESS = "<"
    LESS_EQUAL = "<="
    GREATER = ">"
    GREATER_EQUAL = ">="
    AND_AND = "&&"
    OR_OR = "||"
    BANG = "!"
    LEFT_PAREN = "("
    RIGHT_PAREN = ")"
    LEFT_BRACE = "{"
    RIGHT_BRACE = "}"
    LEFT_BRACKET = "["
    RIGHT_BRACKET = "]"
    SEMICOLON = ";"
    COMMA = ","
    EOF = "EOF"


@dataclass(frozen=True)
class Token:
    kind: TokenKind
    lexeme: str
    span: SourceSpan
    literal: int | float | bool | None = None

    def to_row(self) -> dict[str, Any]:
        return {
            "token_type": self.kind.name,
            "lexeme": self.lexeme,
            "literal_value": self.literal,
            "line": self.span.start.line,
            "column": self.span.start.column,
        }


class Phase(StrEnum):
    LEXICAL = "Lexical"
    SYNTAX = "Syntax"
    SEMANTIC = "Semantic"
    INTERMEDIATE = "Intermediate"
    OPTIMIZATION = "Optimization"
    CODE_GENERATION = "Code Generation"
    RUNTIME = "Runtime"


@dataclass(frozen=True)
class Diagnostic:
    phase: Phase
    message: str
    span: SourceSpan
    code: str | None = None

    def __str__(self) -> str:
        point = self.span.start
        return (
            f"[{self.phase.value} Error at Line {point.line}, "
            f"Col {point.column}]: {self.message}"
        )


class CompilerError(Exception):
    """Expected bad-source error, caught at pipeline/CLI/UI boundaries."""

    def __init__(self, diagnostic: Diagnostic):
        self.diagnostic = diagnostic
        super().__init__(str(diagnostic))


@dataclass(kw_only=True)
class ASTNode:
    span: SourceSpan

    def to_dict(self) -> dict[str, Any]:
        return to_data(self)


def to_data(value: Any) -> Any:
    """Produce JSON-safe structures; retain node kinds and float special values.

    JSON does not support NaN/infinity. Tagged non-finite values prevent invalid
    JSON while preserving a later runtime/optimizer artifact's meaning.
    """
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, float) and not math.isfinite(value):
        return {"float_special": "nan" if math.isnan(value) else str(value)}
    if is_dataclass(value) and not isinstance(value, type):
        data = {field.name: to_data(getattr(value, field.name)) for field in fields(value)}
        if isinstance(value, ASTNode):
            data = {"node": type(value).__name__, **data}
        return data
    if isinstance(value, dict):
        return {key: to_data(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_data(item) for item in value]
    return value


@dataclass
class PhaseResult:
    """A failed phase may retain partial upstream work, never imply success."""

    phase: Phase
    artifact: Any = None
    diagnostics: tuple[Diagnostic, ...] = ()

    @property
    def succeeded(self) -> bool:
        return not self.diagnostics

    def to_dict(self) -> dict[str, Any]:
        return {**to_data(self), "succeeded": self.succeeded}
