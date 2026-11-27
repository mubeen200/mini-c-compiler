# Mini-C Grammar — Contract Revision 1

## Notation and lexical boundary

This EBNF is the explicit context-free syntax for `docs/language_rules.md`.
Quoted text denotes terminals; `{ X }` means repetition, `[ X ]` optionality,
and `|` alternatives. Expand repetition/optionality into recursive/epsilon
productions when presenting a plain CFG. `EOF` is the scanner's final token.
`IDENT`, `INT_LITERAL`, `FLOAT_LITERAL`, and `CHAR_LITERAL` are lexical tokens.
The lexer skips comments and whitespace. A hash outside a comment or character literal is a lexical error.
`print`/`input` tokenize as identifiers and are resolved as reserved built-ins.

## Translation units and declarations

```ebnf
program         ::= { global } EOF ;
global          ::= type IDENT ( function_tail | variable_tail ";" ) ;
type            ::= "int" | "float" | "char" | "bool" | "void" ;
scalar_type     ::= "int" | "float" | "char" | "bool" ;
function_tail   ::= "(" [ parameters ] ")" block ;
parameters      ::= parameter { "," parameter } ;
parameter       ::= type IDENT ;
declaration     ::= variable_core ";" ;
variable_core   ::= type IDENT variable_tail ;
variable_tail   ::= [ "=" expression | "[" INT_LITERAL "]" ] ;
block           ::= "{" { declaration | statement } "}" ;
```

Including `void` in declaration/parameter syntax permits precise semantic
diagnostics for invalid value types. `scalar_type` describes the semantically
valid subset, rather than requiring the parser to enforce it. No prototypes,
array parameters, comma declarations, or array initializers are admitted.
`f()` is the zero-parameter spelling; `f(void)` is not supported. An empty
translation unit parses but fails semantic entry-point validation.

## Statements and nearest-else binding

The matched/unmatched productions make the nearest-unmatched-`if` rule explicit,
including when an `if` appears as a loop body. The recursive-descent parser may
implement the equivalent rule by consuming an optional `else` inside `parse_if`.

```ebnf
statement       ::= matched | unmatched ;
matched         ::= simple
                  | "if" "(" expression ")" matched "else" matched
                  | while_head matched
                  | for_head matched ;
unmatched       ::= "if" "(" expression ")" statement
                  | "if" "(" expression ")" matched "else" unmatched
                  | while_head unmatched
                  | for_head unmatched ;
simple          ::= block | [ expression ] ";" | "return" [ expression ] ";" ;
while_head      ::= "while" "(" expression ")" ;
for_head        ::= "for" "(" [ for_init ] ";" [ expression ] ";"
                    [ expression ] ")" ;
for_init        ::= variable_core | expression ;
```

Declarations in bodies require braces: `if (ok) { int x; }`. A `for` initializer
is the sole declaration exception. A missing `for` condition means true. Each
loop body is a statement; `else if` is an `else` containing another `if`.

## Expressions and precedence

```ebnf
expression      ::= assignment ;
assignment      ::= logical_or [ assignment_op assignment ] ;
assignment_op   ::= "=" | "+=" | "-=" | "*=" | "/=" | "%=" ;
logical_or      ::= logical_and { "||" logical_and } ;
logical_and     ::= equality { "&&" equality } ;
equality        ::= relational { ( "==" | "!=" ) relational } ;
relational      ::= additive { ( "<" | "<=" | ">" | ">=" ) additive } ;
additive        ::= multiplicative { ( "+" | "-" ) multiplicative } ;
multiplicative  ::= prefix { ( "*" | "/" | "%" ) prefix } ;
prefix          ::= ( "++" | "--" | "!" | "+" | "-" ) prefix | postfix ;
postfix         ::= primary { postfix_suffix } ;
postfix_suffix  ::= "[" expression "]" | "(" [ arguments ] ")" | "++" | "--" ;
arguments       ::= assignment { "," assignment } ;
primary         ::= IDENT | INT_LITERAL | FLOAT_LITERAL | CHAR_LITERAL
                  | "true" | "false" | "(" expression ")" ;
```

The deepest productions bind tightest. Binary repetition is folded left;
assignment and prefix recurse right. Postfix binds tighter than prefix.

| Source | Required structure |
| --- | --- |
| `a + b * c` | `a + (b * c)` |
| `a - b - c` | `(a - b) - c` |
| `a = b += c` | `a = (b += c)` |
| `-i++` | `-(i++)` |
| `++a[i]` | `++(a[i])` |
| `!a && b || c` | `((!a) && b) || c` |

This grammar permits general expressions as assignment/increment destinations;
semantic analysis rejects non-modifiable locations such as `5++`, `a+b=2`, and
`++(i++)`. It also rejects indexing non-arrays and calling non-functions. Parsing
does not establish that a program is type-correct. Commas separate arguments
only; they are not expression operators. See the language contract for explicit
left-to-right evaluation and RHS-before-load compound assignment semantics.

## Lexical and semantic responsibilities

The scanner applies longest match to operators and validates literal spelling,
escapes, and unterminated tokens. Range validation must permit an unsigned
magnitude of 2147483648 temporarily for semantic recognition of unary
`-2147483648`; other uses of that magnitude fail. Signed literals are represented
by unary AST nodes, not a scanner minus sign inside a number token.

Semantic analysis additionally enforces array/resource limits, signatures,
scope, conversions, returns, `main`, and built-in arity. The parser emits
`[Syntax Error at Line X, Col Y]: Expected ... but found ...` on syntax failures.
Never lower a semantically invalid AST into TAC.

## Implemented parser boundaries

The parser reserves unsupported C keywords (including `break`, `continue`,
`switch`, `goto`, `struct`, and excluded type modifiers); they cannot be used as
identifiers to bypass excluded-syntax checks. Scanner output still labels these
identifier-shaped words as identifiers. Diagnostics for unsupported characters
remain lexical; diagnostics for these syntactic words are syntax errors.

See `docs/architecture.md` for the parser's 40-construct recursion and 128-node
AST-depth resource guards. Parentheses retain their original source coverage
on the grouped node without adding a grouping-only AST node. Semantic limits
and valid assignment destinations remain M3 responsibilities.
