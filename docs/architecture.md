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
phase. The lexer is implemented; later phase modules remain descriptive placeholders. The CLI invokes the lexer directly until the full orchestration layer is implemented.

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
