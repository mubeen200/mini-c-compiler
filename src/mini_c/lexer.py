"""Phase 1: deterministic, longest-match Mini-C scanner.

Scanning stops at the first lexical diagnostic. No partial token stream is
returned as a successful result. Each invocation creates fresh scanner state.
"""

import math
import re

from mini_c.compiler_types import (
    CompilerError, Diagnostic, Phase, SourceLocation, SourceSpan, Token, TokenKind,
)
from mini_c.numeric import binary32


_KEYWORDS = {
    kind.value: kind for kind in (
        TokenKind.INT, TokenKind.FLOAT, TokenKind.CHAR, TokenKind.BOOL,
        TokenKind.VOID, TokenKind.TRUE, TokenKind.FALSE, TokenKind.IF,
        TokenKind.ELSE, TokenKind.WHILE, TokenKind.FOR, TokenKind.RETURN,
    )
}
_SYMBOLS = {
    kind.value: kind for kind in TokenKind
    if not kind.value[0].isalnum() and kind is not TokenKind.IDENTIFIER
}
_FLOAT_PATTERN = re.compile(r"(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_ESCAPES = {"n": 10, "t": 9, "r": 13, "0": 0, "\\": 92, "'": 39, '"': 34}
_WHITESPACE = {" ", "\t", "\v", "\f", "\r", "\n"}


def _digit(character: str) -> bool:
    return "0" <= character <= "9"


def _identifier_start(character: str) -> bool:
    return "a" <= character <= "z" or "A" <= character <= "Z" or character == "_"


def tokenize(source: str) -> list[Token]:
    """Return all tokens followed by exactly one zero-width EOF token."""
    return _Scanner(source).scan()


class _Scanner:
    def __init__(self, source: str):
        self.source = source
        self.index = 0
        self.line = 1
        self.column = 1
        self.line_prefix_whitespace = True
        self.tokens: list[Token] = []

    @property
    def location(self) -> SourceLocation:
        return SourceLocation(self.line, self.column)

    def peek(self, offset: int = 0) -> str:
        index = self.index + offset
        return self.source[index] if index < len(self.source) else ""

    def advance(self) -> str:
        """Consume one character, or a CRLF pair as one logical newline."""
        character = self.source[self.index]
        self.index += 1
        if character in {"\r", "\n"}:
            if character == "\r" and self.peek() == "\n":
                self.index += 1
            self.line += 1
            self.column = 1
            self.line_prefix_whitespace = True
        else:
            self.column += 1
            if character not in _WHITESPACE:
                self.line_prefix_whitespace = False
        return character

    def error(self, start: SourceLocation, message: str) -> None:
        raise CompilerError(Diagnostic(
            Phase.LEXICAL, message, SourceSpan(start, self.location),
        ))

    def emit(
        self, kind: TokenKind, start_index: int, start: SourceLocation,
        literal: int | float | bool | None = None,
    ) -> None:
        self.tokens.append(Token(
            kind, self.source[start_index:self.index],
            SourceSpan(start, self.location), literal,
        ))

    def scan(self) -> list[Token]:
        while self.index < len(self.source):
            character = self.peek()
            start_index, start = self.index, self.location
            if character in _WHITESPACE:
                self.advance()
            elif character == "#" and self.line_prefix_whitespace:
                self.skip_line()
            elif character == "/" and self.peek(1) == "/":
                self.skip_line()
            elif character == "/" and self.peek(1) == "*":
                self.skip_comment(start)
            elif _identifier_start(character):
                self.identifier(start_index, start)
            elif _digit(character) or (character == "." and _digit(self.peek(1))):
                self.number(start_index, start)
            elif character == "'":
                self.character(start_index, start)
            elif character == '"':
                self.reject_string(start)
            else:
                # Try two characters first; never split a supported longer token.
                spelling = self.source[self.index:self.index + 2]
                if spelling not in _SYMBOLS:
                    spelling = character
                if spelling in _SYMBOLS:
                    for _ in spelling:
                        self.advance()
                    self.emit(_SYMBOLS[spelling], start_index, start)
                else:
                    self.advance()
                    self.error(start, f"Invalid character {character!r}")
        point = self.location
        self.tokens.append(Token(TokenKind.EOF, "", SourceSpan(point, point)))
        return self.tokens

    def skip_line(self) -> None:
        while self.peek() and self.peek() not in {"\r", "\n"}:
            self.advance()

    def skip_comment(self, start: SourceLocation) -> None:
        self.advance()
        self.advance()
        while self.peek():
            if self.peek() == "*" and self.peek(1) == "/":
                self.advance()
                self.advance()
                return
            self.advance()
        self.error(start, "Unterminated multi-line comment")

    def identifier(self, start_index: int, start: SourceLocation) -> None:
        while _identifier_start(self.peek()) or _digit(self.peek()):
            self.advance()
        spelling = self.source[start_index:self.index]
        kind = _KEYWORDS.get(spelling, TokenKind.IDENTIFIER)
        literal = None
        if kind in {TokenKind.TRUE, TokenKind.FALSE}:
            literal = kind is TokenKind.TRUE
        self.emit(kind, start_index, start, literal)

    def number(self, start_index: int, start: SourceLocation) -> None:
        # Collect a numeric-looking run before validating it. Otherwise 123abc
        # and 12.34.56 would incorrectly become several individually valid tokens.
        while True:
            character = self.peek()
            if _digit(character) or _identifier_start(character) or character == ".":
                self.advance()
            elif character in {"+", "-"} and self.source[self.index - 1] in {"e", "E"}:
                self.advance()
            else:
                break
        spelling = self.source[start_index:self.index]
        preview = repr(spelling if len(spelling) <= 60 else spelling[:57] + "...")
        if all(_digit(character) for character in spelling):
            # Bound conversion before calling int: very long user input must not
            # trip Python's integer-string limit and leak a raw ValueError.
            significant = spelling.lstrip("0") or "0"
            if len(significant) > 10 or (
                len(significant) == 10 and significant > "2147483648"
            ):
                self.error(start, f"Integer literal outside int32 range: {preview}")
            self.emit(TokenKind.INT_LITERAL, start_index, start, int(significant))
        elif _FLOAT_PATTERN.fullmatch(spelling):
            literal = binary32(float(spelling))
            if not math.isfinite(literal):
                self.error(start, f"Float literal outside finite binary32 range: {preview}")
            self.emit(TokenKind.FLOAT_LITERAL, start_index, start, literal)
        else:
            self.error(start, f"Malformed number or identifier starting with a digit: {preview}")

    def character(self, start_index: int, start: SourceLocation) -> None:
        self.advance()  # Opening quote.
        values: list[int] = []
        while self.peek() and self.peek() not in {"'", "\r", "\n"}:
            character = self.advance()
            if character == "\\":
                escape = self.peek()
                if not escape or escape in {"\r", "\n"}:
                    self.error(start, "Unterminated character literal")
                self.advance()
                if escape not in _ESCAPES:
                    self.error(start, f"Invalid character escape: \\{escape}")
                values.append(_ESCAPES[escape])
            else:
                if ord(character) > 127:
                    self.error(start, "Character literal must contain ASCII only")
                values.append(ord(character))
        if self.peek() != "'":
            self.error(start, "Unterminated character literal")
        self.advance()
        if len(values) != 1:
            self.error(start, "Character literal must contain exactly one character")
        self.emit(TokenKind.CHAR_LITERAL, start_index, start, values[0])

    def reject_string(self, start: SourceLocation) -> None:
        self.advance()
        while self.peek() and self.peek() not in {"\r", "\n"}:
            character = self.advance()
            if character == '"':
                self.error(start, "String literals are not supported; use print(expr) with a scalar")
            if character == "\\":
                if not self.peek() or self.peek() in {"\r", "\n"}:
                    break
                self.advance()  # Escaped quote does not close a string.
        self.error(start, "Unterminated string literal")


def token_rows(tokens: list[Token]) -> list[dict]:
    """Machine-readable table, also suitable for a dashboard dataframe."""
    return [token.to_row() for token in tokens]


def format_token_table(tokens: list[Token]) -> str:
    """Escape lexemes so tabs/control characters cannot break the table."""
    headers = ("Token Type", "Lexeme", "Literal Value", "Line", "Column")
    rows = [(
        token.kind.name, repr(token.lexeme),
        "—" if token.literal is None else repr(token.literal),
        str(token.span.start.line), str(token.span.start.column),
    ) for token in tokens]
    widths = [max([len(header)] + [len(row[index]) for row in rows])
              for index, header in enumerate(headers)]
    lines = [" | ".join(header.ljust(width) for header, width in zip(headers, widths)),
             "-+-".join("-" * width for width in widths)]
    lines.extend(" | ".join(value.ljust(width) for value, width in zip(row, widths))
                 for row in rows)
    return "\n".join(lines)
