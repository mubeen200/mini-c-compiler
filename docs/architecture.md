# Compiler Foundation and Phase Contracts

## Module boundaries

`compiler_types.py` owns source spans, tokens, diagnostics, the AST base,
source-language types, and phase results. `ast_nodes.py` owns concrete nodes;
`symbol_table.py` owns scoped symbols. `tac.py` defines the shared typed IR;
`numeric.py` defines integer wrapping/division and binary32 rounding. There is
one definition per type; front-end and back-end modules import these contracts.

Planned pipeline: source → lexer → parser → semantic analysis → TAC lowering →
optimization → MIPS. Original and optimized TAC both feed the VM for equivalence
testing. The pipeline retains completed upstream artifacts and stops downstream
work after any failure. Runtime is an execution stage, not a seventh compilation
phase. All three front-end phases are implemented. `compile_frontend` orchestrates them and preserves upstream artifacts; back-end phases remain descriptive placeholders. CLI `lex`/`parse` stop at their respective phases, while `check` uses the complete front end.

AST source spans are start-inclusive/end-exclusive and one-based. Characters
are represented by ASCII integer codes with `DataType.CHAR`, never Python
strings. Semantic analysis annotates expressions with types and references with
stable symbol IDs. `to_data`/`to_dict` export JSON-safe structures, including
tagged NaN/infinity values. `format_tree` supplies the required visual tree as
indented text without an external Graphviz dependency.

## Scopes and storage

Scope IDs and symbol IDs are assigned in insertion order per compilation. Scope
records survive scope exit so the UI can inspect them. A function scope owns
the logical storage for all its blocks; shadowed names get different symbol IDs
and different slots. Functions have no variable storage offset. Parameters
are flagged explicitly. Semantic analysis handles parameter/global visibility,
initializer ordering, signatures, and entry-point validation; the table handles
declaration validity, name resolution, and storage allocation.

Semantic offsets are non-negative logical byte offsets, four-byte aligned.
Global storage and each function have independent offset spaces. No slot reuse
is attempted. The MIPS backend later maps IDs to frame/global addresses and
adds saved registers, return addresses, parameter locations, and spills. Do not
interpret semantic offsets as final `$fp` offsets. Array elements use four bytes.
Parameter storage does not count toward the 64 KiB declared-local limit.

## TAC conventions

Instructions have `operator`, `arg1`, `arg2`, `result`, and optional source span.
Operands distinguish constants, source symbols (`sN`), temporaries (`tN`), labels
(`LN`), and function IDs. Value operands carry types; control labels/function
references do not. Explicit `convert` operations express permitted widening.
Logical short-circuiting lowers to branches, rather than eager logical TAC ops.
Instruction construction validates field shape; full type/control-flow/liveness
validation is the lowering milestone's responsibility.

| Operation | arg1 | arg2 | result |
| --- | --- | --- | --- |
| Arithmetic/comparison | left value | right value | destination |
| move/negate/not/convert | source value | — | destination |
| label/jump | — | — | label |
| branch_false | condition | — | label |
| array_load | array symbol | index | destination |
| array_store | index | value | array symbol |
| zero_array | constant length | — | array symbol |
| argument | captured value | — | — |
| parameter | constant zero-based position | — | parameter symbol |
| call | function ID | constant argument count | destination or none for void |
| return | value or none | — | — |
| print | scalar value | — | — |
| input | — | — | int destination |

Capture/evaluate all arguments left to right before emitting the outer call's
contiguous `argument` sequence. This keeps nested calls from consuming outer
arguments. Function records preserve parameter IDs and return type. Global
initializers run once before `main`. Array operations imply bounds checks in
both engines. Invalid locations, types, labels, and signatures must be rejected
before execution. A backend implementation may extend metadata while keeping
these operand meanings consistent across both execution engines.

## Tooling status

Python 3.12.3 is available. The foundation has no third-party runtime dependency.
The selected pytest runner is pinned in the development extra; standard-library
unittest also runs the foundation suite when package installation is unavailable.
Streamlit is deferred until UI integration. MARS and QtSPIM are not yet verified;
versions, delay-slot settings, invocation, and target integration tests remain
required before target acceptance. No simulator or UI success is claimed here.

## Lexer API and CLI

`tokenize(source)` creates a fresh scanner, returning a complete token list with
one EOF token, or raising `CompilerError` at the first lexical failure. It does
not mutate source text or merge tokens across comments. `token_rows(tokens)`
exports dashboard-ready dictionaries; `format_token_table(tokens)` escapes
lexemes to keep control characters from breaking table rows. The CLI catches
expected source and file errors and never emits partial success output.

The scanner keeps a physical-line whitespace flag for ignored directives;
comments are not treated as leading whitespace for `#` recognition. It consumes
CRLF as one newline, treats a bare CR as a newline, and counts tabs as one column.
Malformed numeric runs are validated as a unit. Integer magnitude 2147483648 is
preserved solely for later semantic validation of the minimum signed integer.
All larger magnitudes fail lexically. Float literal overflow fails lexically;
finite underflow rounds to zero. Strings are rejected lexically with distinct
terminated/unterminated diagnostics. Excluded language constructs made from
otherwise valid tokens remain the parser/semantic analyzer's responsibility.

## Parser API, artifacts, and resource limits

`parse(source)` scans then parses. `parse_tokens(tokens)` accepts an unmodified
scanner stream ending in exactly one EOF token; malformed API inputs raise
`ValueError` as programming errors. Both APIs return a `Program` or raise a
source-positioned `CompilerError`. Lexical errors keep their original phase.
The parser stops on the first syntax failure and never returns a partial AST
as success. `mini-c parse` exports tree text (default) or nested JSON.

The recursive-descent methods correspond to the grammar's declarations,
statements, and precedence levels. Binary chains fold left; assignment and
prefix chains fold right using iteration to avoid consuming the Python stack.
Postfix suffixes bind before prefix operators. Each `parse_if` consumes its own
optional else, including if statements nested inside loops. Grouping parentheses
extend the grouped node's span without introducing a redundant AST node.

A shared counter bounds recursive statement/expression constructs to 40; an
iterative post-parse check bounds AST depth to 128 before JSON/tree export or
later visitors. Violations use `SYNTAX_NESTING_LIMIT`; a final recursion guard
prevents host stack exhaustion from leaking tracebacks. These are implementation
resource limits, not new language constructs. Flat programs remain unrestricted
by these depth bounds. JSON and the visual tree are tested near the depth limit.

Unsupported C keywords remain identifier-shaped scanner tokens but are rejected
as declaration names and primary expressions by the parser. Type/l-value/scope
checks remain exclusively semantic; for example, `5++` parses and must later be
rejected. Character and boolean literal types are retained independently from
Python value representation. Symbol IDs, scope IDs, and inferred types remain
unset until M3; declaration/literal source types already appear in M2 artifacts.

## Semantic API and back-end handoff

`analyze(program)` annotates a parser-produced AST in place and returns
`SemanticResult(program, symbol_table, global_values)`, or raises `CompilerError`.
Failed analysis can leave partial annotations; do not lower that AST.
`compile_frontend(source)` snapshots the successful syntax artifact before
analysis, returns structured phase results, and exposes `semantic_result` only
on success. A failed stage has diagnostics and no success artifact; later stages
are not run. The CLI uses this orchestration for `check` and emits no partial
success output after errors.

Global symbols and function signatures are collected in source order before
initializers and function bodies, permitting forward/mutual recursion and global
references from any function. Parameters and the outer function block share a
scope. Nested blocks and for loops own new scopes; a for declaration is visible
only within its clauses/body. Local initializers are checked before declaring
the new local, so an existing outer name can be used in a shadowing initializer.
Unreachable statements are still checked. Non-void functions other than main
must conservatively return through a return statement, a returning block, or
both branches of an if; loops alone do not guarantee return.

Expressions carry inferred types; declarations/references/calls carry stable
symbol IDs, and blocks/for loops carry scope IDs. Array bases are typed element
references usable only in indexing, not scalar values. Function designators are
usable only as named call targets. Widening is checked here; M4 must emit the
actual typed TAC conversions for mixed operands, assignments, arguments, and
returns. The minimum integer's positive literal magnitude is allowed only under
direct unary minus; M4 must lower that pair as the signed minimum, not create an
out-of-range positive TAC constant.

Reserved built-ins use `builtin:input`/`builtin:print` IDs and separate metadata;
the symbol dump contains all user declarations, including closed scopes. The
semantic JSON exports both `symbols` and `builtins`, preserving the polymorphic
scalar print signature without inventing a source-language wildcard type.

`constant_eval.py` evaluates type-checked, pure literal/operator expressions.
It enforces per-operation int32 wrapping and binary32 conversion/rounding, and
short-circuits logical operators. Whole-expression purity is checked even for
skipped operands. Global initializers are evaluated before code generation and
saved as typed `global_values` by symbol ID; omitted globals use typed zero.
Arrays and omitted locals are zero-initialized by the later execution engines.
Global constant division/remainder by zero is a semantic error. Local constant
traps remain runtime errors; pure constant array indices are rejected when out
of bounds, while dynamic indices require checks in both execution engines.
