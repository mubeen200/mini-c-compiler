"""Phase 2: recursive descent following docs/grammar.md.

Parsing constructs syntax only. Name resolution, l-values, conversions, array
limits, and function/return validity belong to semantic analysis.
"""

from contextlib import contextmanager
from dataclasses import replace
from typing import Callable, Iterator, NoReturn

from mini_c.ast_nodes import (
    Assignment, Binary, Block, Call, Expression, ExpressionStatement, For,
    FunctionDeclaration, Identifier, If, Index, Literal, Parameter, Program,
    Return, Statement, Unary, VariableDeclaration, While, child_nodes,
)
from mini_c.compiler_types import (
    CompilerError, DataType, Diagnostic, Phase, SourceLocation, SourceSpan,
    Token, TokenKind,
)
from mini_c.lexer import tokenize
from mini_c.diagnostic_hints import BUILTIN_NAMES, KEYWORDS, spelling_hint


_TYPES = {
    TokenKind.INT: DataType.INT, TokenKind.FLOAT: DataType.FLOAT,
    TokenKind.CHAR: DataType.CHAR, TokenKind.BOOL: DataType.BOOL,
    TokenKind.VOID: DataType.VOID,
}
_LITERALS = {
    TokenKind.INT_LITERAL: DataType.INT, TokenKind.FLOAT_LITERAL: DataType.FLOAT,
    TokenKind.CHAR_LITERAL: DataType.CHAR,
    TokenKind.TRUE: DataType.BOOL, TokenKind.FALSE: DataType.BOOL,
}
_ASSIGNMENTS = {
    TokenKind.EQUAL, TokenKind.PLUS_EQUAL, TokenKind.MINUS_EQUAL,
    TokenKind.STAR_EQUAL, TokenKind.SLASH_EQUAL, TokenKind.PERCENT_EQUAL,
}
_PREFIX = {TokenKind.PLUS_PLUS, TokenKind.MINUS_MINUS, TokenKind.BANG,
           TokenKind.PLUS, TokenKind.MINUS}
_UNSUPPORTED_KEYWORDS = {
    "break", "continue", "goto", "do", "switch", "case", "default", "struct",
    "union", "enum", "typedef", "unsigned", "long", "short", "const", "static",
    "extern", "volatile", "signed", "sizeof",
}
MAX_PARSE_NESTING = 40
MAX_AST_DEPTH = 128


def parse(source: str) -> Program:
    """Scan and parse one source; lexical failures retain their original phase."""
    return parse_tokens(tokenize(source))


def parse_tokens(tokens: list[Token]) -> Program:
    """Parse a scanner-produced token stream without altering it."""
    parser = _Parser(tokens)
    try:
        return parser.program()
    except RecursionError:
        # A final guard against host stack limits (e.g. callers with a smaller
        # recursion limit). Never expose a Python traceback for source nesting.
        parser.fail("shallower source nesting", code="SYNTAX_NESTING_LIMIT")


class _Parser:
    def __init__(self, tokens: list[Token]):
        if not tokens or tokens[-1].kind is not TokenKind.EOF:
            raise ValueError("Parser input must end with EOF")
        if any(token.kind is TokenKind.EOF for token in tokens[:-1]):
            raise ValueError("Parser input must contain exactly one EOF")
        self.tokens = tuple(tokens)
        self.index = 0
        self.nesting = 0

    @property
    def current(self) -> Token:
        return self.tokens[self.index]

    @property
    def previous(self) -> Token:
        return self.tokens[self.index - 1]

    def advance(self) -> Token:
        token = self.current
        if token.kind is not TokenKind.EOF:
            self.index += 1
        return token

    def match(self, *kinds: TokenKind) -> bool:
        if self.current.kind in kinds:
            self.advance()
            return True
        return False

    def fail(self, expected: str, *, code: str | None = None,
             token: Token | None = None, hint: str | None = None) -> NoReturn:
        token = token or self.current
        found = "EOF" if token.kind is TokenKind.EOF else repr(token.lexeme)
        message = f"Expected {expected} but found {found}"
        if hint:
            message += f"; {hint}"
        raise CompilerError(Diagnostic(
            Phase.SYNTAX, message, token.span, code,
        ))

    def consume(self, kind: TokenKind) -> Token:
        if self.current.kind is not kind:
            self.fail("identifier" if kind is TokenKind.IDENTIFIER else repr(kind.value))
        if kind is TokenKind.IDENTIFIER and self.current.lexeme in _UNSUPPORTED_KEYWORDS:
            self.fail("identifier other than an unsupported C keyword")
        return self.advance()

    @contextmanager
    def nested(self) -> Iterator[None]:
        if self.nesting >= MAX_PARSE_NESTING:
            self.fail(f"nesting below {MAX_PARSE_NESTING} recursive constructs",
                      code="SYNTAX_NESTING_LIMIT")
        self.nesting += 1
        try:
            yield
        finally:
            self.nesting -= 1

    def type_name(self) -> tuple[Token, DataType]:
        if self.current.kind not in _TYPES:
            suggestion = (spelling_hint(self.current.lexeme, (t.value for t in _TYPES), allow_short=True)
                          if self.current.kind is TokenKind.IDENTIFIER else None)
            self.fail("type name (int, float, char, bool, or void)",
                      hint=f"did you mean {suggestion!r}?" if suggestion else None)
        token = self.advance()
        return token, _TYPES[token.kind]

    def program(self) -> Program:
        declarations = []
        while self.current.kind is not TokenKind.EOF:
            start, data_type = self.type_name()
            name = self.consume(TokenKind.IDENTIFIER)
            if self.match(TokenKind.LEFT_PAREN):
                declarations.append(self.function(start, data_type, name))
            else:
                if self.current.kind in {TokenKind.RIGHT_PAREN, TokenKind.LEFT_BRACE} or self.current.kind in _TYPES:
                    self.fail(f"'(' for function parameters, or '=', '[' or ';' after declaration name {name.lexeme!r}",
                              code="SYNTAX_DECLARATION_DELIMITER")
                declarations.append(self.variable_tail(start, data_type, name, semicolon=True))
        program = Program(
            span=SourceSpan(SourceLocation(1, 1), self.current.span.end),
            declarations=declarations,
        )
        # Even iterative expression parsing can create a deeply nested AST.
        # Bound it before recursive JSON/tree export or later visitors run.
        pending = [(program, 1)]
        while pending:
            node, depth = pending.pop()
            if depth > MAX_AST_DEPTH:
                raise CompilerError(Diagnostic(
                    Phase.SYNTAX,
                    f"Expected AST depth at most {MAX_AST_DEPTH} but found deeper expression/statement nesting",
                    node.span, "SYNTAX_NESTING_LIMIT",
                ))
            pending.extend((child, depth + 1) for child in child_nodes(node))
        return program

    def function(self, start: Token, return_type: DataType, name: Token) -> FunctionDeclaration:
        parameters = []
        if self.current.kind is not TokenKind.RIGHT_PAREN:
            while True:
                parameter_start, data_type = self.type_name()
                parameter_name = self.consume(TokenKind.IDENTIFIER)
                parameters.append(Parameter(
                    span=SourceSpan(parameter_start.span.start, parameter_name.span.end),
                    name=parameter_name.lexeme, data_type=data_type,
                ))
                if not self.match(TokenKind.COMMA):
                    break
        self.consume(TokenKind.RIGHT_PAREN)
        body = self.block()
        return FunctionDeclaration(
            span=SourceSpan(start.span.start, body.span.end), name=name.lexeme,
            return_type=return_type, parameters=parameters, body=body,
        )

    def variable(self, *, semicolon: bool) -> VariableDeclaration:
        start, data_type = self.type_name()
        name = self.consume(TokenKind.IDENTIFIER)
        return self.variable_tail(start, data_type, name, semicolon=semicolon)

    def variable_tail(
        self, start: Token, data_type: DataType, name: Token, *, semicolon: bool,
    ) -> VariableDeclaration:
        initializer = None
        array_size = None
        if self.match(TokenKind.LEFT_BRACKET):
            array_size = self.consume(TokenKind.INT_LITERAL).literal
            self.consume(TokenKind.RIGHT_BRACKET)
        elif self.match(TokenKind.EQUAL):
            initializer = self.expression()
        if semicolon:
            self.expression_end(initializer)
        return VariableDeclaration(
            span=SourceSpan(start.span.start, self.previous.span.end), name=name.lexeme,
            data_type=data_type, initializer=initializer, array_size=array_size,
        )

    def block(self) -> Block:
        start = self.consume(TokenKind.LEFT_BRACE)
        statements = []
        while self.current.kind not in {TokenKind.RIGHT_BRACE, TokenKind.EOF}:
            statements.append(self.variable(semicolon=True) if self.current.kind in _TYPES
                              else self.statement())
        end = self.consume(TokenKind.RIGHT_BRACE)
        return Block(span=SourceSpan(start.span.start, end.span.end), statements=statements)

    def statement(self) -> Statement:
        with self.nested():
            start = self.current
            if self.current.kind is TokenKind.LEFT_BRACE:
                return self.block()
            if self.match(TokenKind.IF):
                self.consume(TokenKind.LEFT_PAREN)
                condition = self.expression()
                self.consume(TokenKind.RIGHT_PAREN)
                then_branch = self.statement()
                else_branch = self.statement() if self.match(TokenKind.ELSE) else None
                end = else_branch.span.end if else_branch is not None else then_branch.span.end
                return If(span=SourceSpan(start.span.start, end), condition=condition,
                          then_branch=then_branch, else_branch=else_branch)
            if self.match(TokenKind.WHILE):
                self.consume(TokenKind.LEFT_PAREN)
                condition = self.expression()
                self.consume(TokenKind.RIGHT_PAREN)
                body = self.statement()
                return While(span=SourceSpan(start.span.start, body.span.end),
                             condition=condition, body=body)
            if self.match(TokenKind.FOR):
                return self.for_statement(start)
            if self.match(TokenKind.RETURN):
                value = None if self.current.kind is TokenKind.SEMICOLON else self.expression()
                end = self.expression_end(value)
                return Return(span=SourceSpan(start.span.start, end.span.end), value=value)
            try:
                expression = None if self.current.kind is TokenKind.SEMICOLON else self.expression()
            except CompilerError as error:
                if error.diagnostic.code != "SYNTAX_NESTING_LIMIT":
                    self.keyword_error(start)
                raise
            if self.current.kind is not TokenKind.SEMICOLON:
                self.keyword_error(start)
            end = self.expression_end(expression)
            return ExpressionStatement(span=SourceSpan(start.span.start, end.span.end),
                                       expression=expression)

    def keyword_error(self, start: Token) -> None:
        if start.kind is TokenKind.IDENTIFIER:
            suggestion = spelling_hint(start.lexeme, KEYWORDS)
            if suggestion:
                self.fail("a valid statement", token=start, code="SYNTAX_KEYWORD_HINT",
                          hint=f"did you mean the keyword {suggestion!r} instead of {start.lexeme!r}?")

    def expression_end(self, expression: Expression | None) -> Token:
        """Explain incomplete expressions before falling back to a missing ';'.

        Only diagnose a spelling after parsing has already failed. Identifiers
        resembling keywords stay legal, and no source is silently repaired.
        For-loop separators keep their own grammar-specific expectations.
        """
        if self.current.kind is not TokenKind.SEMICOLON:
            if isinstance(expression, Identifier) and expression.name in BUILTIN_NAMES:
                self.fail(f"'(' after {expression.name!r} to start a function call",
                          code="SYNTAX_MISSING_CALL_PAREN")
            if self.current.kind in {TokenKind.RIGHT_PAREN, TokenKind.RIGHT_BRACKET}:
                opening = '(' if self.current.kind is TokenKind.RIGHT_PAREN else '['
                self.fail("balanced expression delimiters", code="SYNTAX_UNMATCHED_DELIMITER",
                          hint=f"check for a missing {opening!r} or an extra {self.current.lexeme!r}")
            if isinstance(expression, Identifier) and self.current.kind in {*_LITERALS, TokenKind.IDENTIFIER}:
                self.fail("an operator, '(' for a call, or ';' after the expression",
                          code="SYNTAX_INCOMPLETE_EXPRESSION")
        return self.consume(TokenKind.SEMICOLON)

    def for_statement(self, start: Token) -> For:
        self.consume(TokenKind.LEFT_PAREN)
        initializer = None
        if self.current.kind in _TYPES:
            initializer = self.variable(semicolon=False)
        elif self.current.kind is not TokenKind.SEMICOLON:
            initializer = self.expression()
        self.consume(TokenKind.SEMICOLON)
        condition = None if self.current.kind is TokenKind.SEMICOLON else self.expression()
        self.consume(TokenKind.SEMICOLON)
        update = None if self.current.kind is TokenKind.RIGHT_PAREN else self.expression()
        self.consume(TokenKind.RIGHT_PAREN)
        body = self.statement()
        return For(span=SourceSpan(start.span.start, body.span.end), initializer=initializer,
                   condition=condition, update=update, body=body)

    def expression(self) -> Expression:
        with self.nested():
            # Fold assignment right without consuming the host stack for a=b=c.
            operands = [self.logical_or()]
            operators = []
            while self.current.kind in _ASSIGNMENTS:
                operators.append(self.advance())
                operands.append(self.logical_or())
            expression = operands.pop()
            for operator, target in zip(reversed(operators), reversed(operands)):
                expression = Assignment(
                    span=SourceSpan(target.span.start, expression.span.end),
                    operator=operator.lexeme, target=target, value=expression,
                )
            return expression

    def binary(self, operand: Callable[[], Expression], kinds: set[TokenKind]) -> Expression:
        expression = operand()
        while self.current.kind in kinds:
            operator = self.advance()
            right = operand()
            expression = Binary(span=SourceSpan(expression.span.start, right.span.end),
                                operator=operator.lexeme, left=expression, right=right)
        return expression

    def logical_or(self) -> Expression:
        return self.binary(self.logical_and, {TokenKind.OR_OR})

    def logical_and(self) -> Expression:
        return self.binary(self.equality, {TokenKind.AND_AND})

    def equality(self) -> Expression:
        return self.binary(self.relational, {TokenKind.EQUAL_EQUAL, TokenKind.BANG_EQUAL})

    def relational(self) -> Expression:
        return self.binary(self.additive, {TokenKind.LESS, TokenKind.LESS_EQUAL,
                                          TokenKind.GREATER, TokenKind.GREATER_EQUAL})

    def additive(self) -> Expression:
        return self.binary(self.multiplicative, {TokenKind.PLUS, TokenKind.MINUS})

    def multiplicative(self) -> Expression:
        return self.binary(self.prefix, {TokenKind.STAR, TokenKind.SLASH, TokenKind.PERCENT})

    def prefix(self) -> Expression:
        operators = []
        while self.current.kind in _PREFIX:
            operators.append(self.advance())
        expression = self.postfix()
        for operator in reversed(operators):
            expression = Unary(span=SourceSpan(operator.span.start, expression.span.end),
                               operator=operator.lexeme, operand=expression)
        return expression

    def postfix(self) -> Expression:
        expression = self.primary()
        while True:
            if self.match(TokenKind.LEFT_BRACKET):
                index = self.expression()
                end = self.consume(TokenKind.RIGHT_BRACKET)
                expression = Index(span=SourceSpan(expression.span.start, end.span.end),
                                   array=expression, index=index)
            elif self.match(TokenKind.LEFT_PAREN):
                arguments = []
                if self.current.kind is not TokenKind.RIGHT_PAREN:
                    while True:
                        arguments.append(self.expression())
                        if not self.match(TokenKind.COMMA):
                            break
                end = self.consume(TokenKind.RIGHT_PAREN)
                expression = Call(span=SourceSpan(expression.span.start, end.span.end),
                                  callee=expression, arguments=arguments)
            elif self.match(TokenKind.PLUS_PLUS, TokenKind.MINUS_MINUS):
                operator = self.previous
                expression = Unary(span=SourceSpan(expression.span.start, operator.span.end),
                                   operator=operator.lexeme, operand=expression, postfix=True)
            else:
                return expression

    def primary(self) -> Expression:
        token = self.current
        if token.kind in _LITERALS:
            self.advance()
            return Literal(span=token.span, value=token.literal, data_type=_LITERALS[token.kind])
        if token.kind is TokenKind.IDENTIFIER and token.lexeme not in _UNSUPPORTED_KEYWORDS:
            self.advance()
            return Identifier(span=token.span, name=token.lexeme)
        if self.match(TokenKind.LEFT_PAREN):
            expression = self.expression()
            end = self.consume(TokenKind.RIGHT_PAREN)
            return replace(expression, span=SourceSpan(token.span.start, end.span.end))
        self.fail("expression")
