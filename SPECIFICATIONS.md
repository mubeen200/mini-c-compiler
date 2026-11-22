# Project Specification: Mini-C Compiler with Complete Compilation Phases

## 1. Role & Objective
You are a Senior Compiler Engineer building a complete, modular, 6-phase **Mini-C Compiler** for a university Compiler Construction Lab project. 

Our goal is architectural clarity, rock-solid phase transitions, and clean, inspectable intermediate artifacts at every single compilation stage. Do NOT over-engineer beyond the strict scope defined below, and ensure that every phase produces a structured, human-readable output (JSON/tables/text) that can be displayed in a UI dashboard and traced easily during a viva examination.

---

## 2. Language Scope (Mini-C Subset)

### 2.1 INCLUDED Features (Strictly Supported)
1. **Data Types:** `int`, `float`, `char`, `bool`, and `void` (for functions).
2. **Variables & Arrays:** Scalar variables and 1D arrays (e.g., `int arr[10];`).
3. **Operators:**
   - **Arithmetic:** `+`, `-`, `*`, `/`, `%`
   - **Relational:** `==`, `!=`, `<`, `>`, `<=`, `>=`
   - **Logical:** `&&`, `||`, `!`
   - **Assignment:** Standard assignment (`=`) AND **Compound Assignments** (`+=`, `-=`, `*=`, `/=`, `%=`)
   - **Unary Increment/Decrement:** Both **Pre-increment/decrement** (`++i`, `--i`) and **Post-increment/decrement** (`i++`, `i--`)—supported both as standalone statements and inside expressions.
4. **Control Flow:** `if`, `else if`, `else`, `while` loops, standard `for` loops (including compound/increment updates like `for (int i = 0; i < 10; i++)`), and `return` statements.
5. **Functions:** User-defined functions with typed parameters, recursion support, `main()` entry point, and built-in `print()` and `input()` statements/functions.
6. **Comments:** Single-line (`//`) and multi-line (`/* ... */`) comments.

### 2.2 EXCLUDED Features (Strictly Out of Scope — Do Not Implement)
- **No Pointers or Dynamic Memory:** No `*` dereferencing, `&` address-of, or `malloc`/`free`.
- **No User-Defined Composite Types:** No `struct`, `union`, `enum`, or `typedef`.
- **No Type Modifiers:** No `unsigned`, `long`, `short`, `const`, or `static`.
- **No Multidimensional Arrays:** Only 1D arrays are permitted.
- **No Extra Control Flow:** No `switch-case`, `do-while`, `goto`, `break`, or `continue`.
- **No Bitwise or Ternary Operators:** No `&`, `|`, `^`, `~`, `<<`, `>>`, or `? :`.
- **No Preprocessor Directives:** No `#include`, `#define`, or macros (strip or ignore if encountered).
- **No Variadic Functions:** No `printf(...)` format strings; use clean built-in `print(expr)`.

---

## 3. Architecture & The 6 Compilation Phases

The compiler must be strictly modular, separated into a **Front-End (Phases 1–3)** and **Back-End (Phases 4–6)** connected via a clean AST + Symbol Table data contract.

### Phase 1: Lexical Analyzer (Scanner)
- **Task:** Scan raw Mini-C source code, strip comments and whitespace, and tokenize into a structured token stream.
- **Important Token Rules:** Must accurately distinguish multi-character operators (`++`, `--`, `+=`, `-=`, `*=`, `/=`, `%=`, `==`, `!=`, `<=`, `>=`, `&&`, `||`) from single-character operators using maximal munch (longest match).
- **Error Handling:** Catch and report lexical errors (invalid characters like `@`, `$`, malformed floats like `12.34.56`, invalid identifiers like `123abc`, or unclosed strings/comments) with exact `[Lexical Error at Line X, Col Y]`.
- **Deliverable Artifact:** A formatted Token Stream Table (`Token Type`, `Lexeme`, `Literal Value`, `Line`, `Column`).

### Phase 2: Syntax Analyzer (Parser)
- **Task:** Implement a clean Recursive Descent (or LALR) Parser based on an explicit Context-Free Grammar (CFG) with proper operator precedence and associativity (ensuring postfix `i++` has higher precedence than prefix `++i`, and compound assignments `+=` are right-associative like `=`).
- **Error Handling:** Report syntax errors with exact `[Syntax Error at Line X, Col Y]: Expected ... but found ...`.
- **Deliverable Artifact:** A complete, inspectable **Abstract Syntax Tree (AST)** exportable as both a nested JSON/dict structure and a visual tree representation (DOT/Graphviz or formatted indented tree).

### Phase 3: Semantic Analyzer
- **Task:** Traverse the AST to build a **Scoped Symbol Table** (supporting global, function, and block scopes) and enforce semantic rules:
  1. Undeclared identifier usage.
  2. Variable/function redeclaration within the same scope.
  3. Type checking across expressions, assignments, and compound assignments (`+=`, `-=`, etc.).
  4. Ensuring operands of `++`, `--`, and compound assignments are valid **l-values** (modifiable variables/array elements, not literals like `5++`).
  5. Function call verification (argument count and parameter type matching) and `return` type validation.
- **Deliverable Artifact:** Annotated AST + a complete **Symbol Table Dump** (`Identifier Name`, `Data Type`, `Category [Var/Array/Func]`, `Scope Level`, `Memory Offset/Size`, `Line Declared`).

### Phase 4: Intermediate Code Generator (ICG)
- **Task:** Translate the semantically validated AST into **Three-Address Code (TAC)** using temporary variables (`t0`, `t1`, ...) and labels (`L0`, `L1`, ...).
- **Crucial Lowering Rules for Special Operators:**
  - **Compound Assignment (`a += expr`):** Lower into `t0 = expr`, `a = a + t0`.
  - **Pre-Increment (`++i`):** Increment `i` first (`i = i + 1`), then use the updated value of `i` in the surrounding expression.
  - **Post-Increment (`i++`):** Copy current value to a temporary first (`t0 = i`), increment `i` (`i = i + 1`), and yield `t0` as the expression's value.
- **Deliverable Artifact:** Clean TAC instruction list + a **Quadruples Table** (`Index`, `Operator`, `Arg1`, `Arg2`, `Result`).

### Phase 5: Code Optimizer
- **Task:** Perform deterministic local/peephole optimizations on the generated TAC:
  1. **Constant Folding** (e.g., `t0 = 2 + 3` -> `t0 = 5`).
  2. **Constant Propagation** (substituting known constant values of variables into subsequent instructions).
  3. **Algebraic Simplification / Strength Reduction** (e.g., `x = y + 0` -> `x = y`, `x = y * 1` -> `x = y`, `x = y * 0` -> `x = 0`).
  4. **Dead Code / Redundant Temporary Elimination** (removing unused `tX` assignments and unreachable code).
- **Deliverable Artifact:** A side-by-side **Before vs. After TAC comparison** plus an optimization log explaining which rules fired on which lines.

### Phase 6: Target Code Generator & Execution Engine
- **Task:** Translate the optimized TAC into **MIPS Assembly** (compatible with MARS/QtSPIM, using `$t0-$t9`, stack frame offsets `$fp`/`$sp`, and syscalls for `print`/`input`) AND provide a lightweight built-in **TAC Virtual Machine / Interpreter** so the compiled program can be executed directly inside our application to show live runtime output.
- **Deliverable Artifact:** Final `.asm` MIPS assembly output + live program execution stdout/console output.

---

## 4. Team Split & Modular File Structure
Structure the codebase cleanly so two developers can work in parallel without merge conflicts:
- **Developer 1 (Front-End):** `lexer.py`, `ast_nodes.py`, `parser.py`, `semantic.py`, `symbol_table.py`
- **Developer 2 (Back-End & UI):** `icg_tac.py`, `optimizer.py`, `codegen_mips.py`, `tac_vm.py`, `ui_dashboard.py`
- **Shared Contract:** `compiler_types.py` (shared Token, AST, SymbolTable, and Error classes) and `tests/` (sample valid and invalid Mini-C programs).

## 5. Coding Standards & Error Reporting
1. **No Raw Tracebacks on Bad User Code:** All lexical, syntax, and semantic errors in the input Mini-C code must be caught gracefully via custom compiler exception/diagnostic classes displaying `[Phase Error at Line X, Col Y]: Clear message`.
2. **Readable & Viva-Ready:** Write clean, well-commented code with straightforward algorithms (e.g., standard recursive descent for parsing, visitor pattern for AST traversal) so every function can be explained on a whiteboard.

### First Step Action:
Acknowledge this specification, generate the exact directory structure, define the formal Context-Free Grammar (CFG) for this Mini-C subset (explicitly showing precedence for `+=` and pre/post `++`/`--`), and implement the shared data structures (`Token`, `ASTNode` hierarchy, and `SymbolTable`) before we build Phase 1.

---

## 6. Language Contract and Practical Boundaries (Revision 1)

Mubeen authorized Codex to resolve missing details according to difficulty and end-to-end feasibility. These decisions clarify the original scope; all six phases, listed scalar types, 1D arrays, recursion, dashboard artifacts, MIPS generation, and TAC execution remain required.

The detailed normative contract is [Mini-C Language Rules](docs/language_rules.md), revision 1, sections R1–R7 and its precedence table. Keep future changes synchronized with this specification and relevant tests.

- **Program and scope:** exactly one `int main()`; reaching its closing brace returns zero. Other non-void functions must conservatively return on all paths. Collect function signatures before body analysis to support forward calls and recursion without prototypes. Scalar parameters are passed by value; arrays cannot be parameters or return values. Use global, function, and block scopes, with same-scope duplicate rejection and inner-variable shadowing.
- **Values/storage:** signed wrapping int32, binary32 float, ASCII char, bool, and function-only void. Stored scalars and array elements use four-byte aligned slots. Allow exact-type assignment and widening `char -> int/float`, `int -> float`; exclude narrowing, implicit boolean assignment conversions, and explicit casts.
- **Operators:** numeric or boolean conditions, short-circuit logic, and left-to-right captured operand/argument values. Resolve assignment destinations once before the RHS. Compound assignment loads the destination after RHS evaluation, matching phase-4 lowering. Increment/decrement accepts int/float modifiable destinations, not char/bool. Integer division truncates toward zero; divide by zero is a runtime diagnostic. Exact boundary and float rules are specified in R3.
- **Declarations/arrays:** one declarator per declaration, optional scalar initializers, fixed literal-size 1D arrays. No comma declarations, array initializer lists, or variable-length arrays. Limit arrays to 1,024 elements and declared local storage to 64 KiB per function; validate final backend frame/spill sizes separately. Zero-initialize omitted global/local values. Global initializers contain only constant literal/operator expressions. Reject invalid constant indices semantically and check dynamic bounds in both engines.
- **I/O:** `input()` returns one signed decimal integer read from a line. Invalid input, out-of-range values, and EOF are runtime errors. `print(expr)` accepts one scalar, returns void, and appends a newline. Print bool as true/false, char as a character, and numbers numerically. Fractional/character input and string values are excluded. Float text may differ across simulators; tests compare parsed values within documented numeric tolerances.
- **Syntax:** support unary signs, empty statements, and omitted for-loop clauses; no comma operator. Ignore directive lines without macro expansion or conditional preprocessing and preserve source positions. R1–R7 define exact literal, escape, scope, precedence, and diagnostic rules.
- **Execution:** provide configurable VM instruction/depth limits and cancellation. Simulator timeouts belong to the test harness. Target acceptance requires actual MIPS simulator runs; VM success alone is insufficient.
- **Tools:** Python, pytest, React with Vite, MARS as primary simulator, plus QtSPIM compatibility checks. Record dependency versions and simulator settings during setup.

These are accepted requirements; implementation and validation remain tracked separately in `plan.md` and `TEST_PLAN.md`.
