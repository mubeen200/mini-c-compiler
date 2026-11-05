# Mini-C Language Rules

## Status and authority

**Accepted design, revision 1.** Mubeen delegated missing language decisions to Codex and authorized specification additions. Codex selected these rules for manageable implementation and end-to-end testing; specification section 6 incorporates this contract. These are requirements, not implemented features. This educational Mini-C dialect does not promise full ISO C compatibility.

## R1. Program structure and scope

- Require exactly one `int main()` with no parameters. Reaching its closing brace returns `0`.
- Allow global variables, arrays, and function definitions. Collect function signatures first, permitting forward calls, recursion, and mutual recursion without prototypes.
- Parameters are passed by value and have scalar types. Functions return a scalar or `void`; arrays are not returned or passed as parameters in this language.
- Use separate global, function, and nested block scopes. Parameters share the function body's outer scope. A `for` declaration is visible through its condition, update, and body, then leaves scope.
- Variables and functions share a name namespace. Reject duplicates within one scope; allow inner-variable shadowing. Global initializers cannot reference variables; all globals are visible in function bodies. A local variable becomes visible after its initializer is checked; names in that initializer resolve to outer declarations if present.
- Reserve `print` and `input`; they cannot be redeclared. A shadowed function name cannot be called as a variable.
- Non-void functions other than `main` must conservatively return on all paths: sequential guaranteed return or both branches of an `if` suffice; do not assume a loop guarantees return. `void` functions may use `return;` or fall through.

## R2. Values, literals, and storage

| Type | Value model | Storage |
| --- | --- | --- |
| `int` | Signed 32-bit integer | 4 bytes |
| `float` | IEEE-754 binary32, rounded after each operation | 4 bytes |
| `char` | ASCII character code, 0–127 | 4-byte slot |
| `bool` | `false`/`true`, represented by 0/1 | 4-byte slot |
| `void` | Function result only; no stored value | None |

Word-sized character/boolean slots simplify arrays and stack frames; they do not imply full C storage compatibility. Use four-byte alignment and distinct semantic symbol IDs and final backend offsets.

- Identifiers match `[A-Za-z_][A-Za-z0-9_]*`; names are case-sensitive.
- Decimal integer literals only; leading zeros remain decimal. Permit `-2147483648` as a unary-minus boundary case; reject other out-of-range integer literals.
- Float literals contain a decimal point, with digits on at least one side, optionally followed by an exponent: `1.5`, `.5`, `5.`, `1.5e-2`. No suffixes, hexadecimal literals, or exponent-only forms such as `1e3`.
- Character literals contain one ASCII character or one of `\n`, `\t`, `\r`, `\0`, `\\`, `\'`, `\"`. Reject empty/multiple-character literals, raw newlines, and unknown escapes.
- Boolean literals are `true` and `false`.
- Strings are not values and cannot be printed. Diagnose unterminated quoted strings lexically; reject terminated string literals explicitly as unsupported rather than treating them as identifiers.

## R3. Type conversions and operators

- Arithmetic operands are `int`, `float`, or `char`; promote `char` to `int`, then use `float` if either operand is float. Do not use `bool` in arithmetic or increment/decrement.
- Assignment, arguments, and returns accept exact types plus widening `char -> int`, `char -> float`, and `int -> float`. Reject narrowing and implicit conversions to/from `bool` in these contexts. Explicit casts are not added.
- Arithmetic comparisons use those promotions and return `bool`. Boolean equality/inequality is supported; boolean ordering and mixed boolean/numeric comparisons are rejected.
- Conditions and logical operators accept all scalar types: zero is false and nonzero is true. `!`, `&&`, and `||` yield `bool`.
- Unary `+`/`-` use arithmetic promotions. `%` accepts promoted integer operands only. Integer division truncates toward zero; remainder satisfies `a == (a / b) * b + a % b`, so `-7 % 3 == -1`.
- Integer addition, subtraction, multiplication, and negation wrap modulo 2^32 and are interpreted as signed results. Define `INT_MIN / -1` as `INT_MIN` and its remainder as zero; handle this explicitly in both engines.
- Division/remainder by zero raises a runtime diagnostic, including float division by zero. Float operations otherwise retain binary32 signed zero, infinities, and NaNs; reject out-of-range/non-finite source literals. Optimizations must preserve these behaviors.
- Compound assignments apply the arithmetic rules and then require an allowed assignment conversion. Thus `int x; x += 1.5;` is rejected. Support `++`/`--` on `int` and `float` l-values; reject them on `char` and `bool` to avoid hidden narrowing.
- Assignment and compound assignment yield the stored value. Prefix yields the updated value; postfix yields the previous value. Their results are not assignable locations.

## R4. Evaluation order and precedence

Evaluate ordinary binary operands and function arguments left to right, capturing each value before later side effects. Short-circuit `&&` and `||`. This deterministic rule deliberately settles behavior that C may leave unspecified.

For assignment, resolve the destination location once, evaluate the RHS, then store. For compound assignment, resolve the destination once, evaluate the RHS once, then load the destination's current value, compute, and store. This follows the specification's RHS-then-update example. Consequently, `i = 1; i += i++;` finishes with `i == 3`. Index expressions in `a[i++] += f()` execute once, before `f()`.

Precedence from highest to lowest:

| Operators | Associativity |
| --- | --- |
| Calls, indexing, postfix `++ --` | Left |
| Prefix `++ -- ! + -` | Right |
| `* / %` | Left |
| `+ -` | Left |
| `< <= > >=` | Left |
| `== !=` | Left |
| `&&` | Left |
| `||` | Left |
| `= += -= *= /= %=` | Right |

Parentheses override precedence. Invalid destinations, including `5++` and `++(i++)`, receive semantic diagnostics.

## R5. Declarations, arrays, and initialization

- Permit one declarator per declaration, scalar initializers, and fixed-size one-dimensional arrays: `int x = 2; int a[10];`. No comma declarations, array initializer lists, or variable-length arrays in this language.
- Array sizes must be positive decimal integer literals, limited to 1,024 elements per array. Limit declared local scalar/array storage to 64 KiB per function; reject larger declarations semantically and check final frame/spill sizes separately in the backend. These bounds limit individual allocations, not total recursive stack consumption. Indices must be `int` or `char`, not float/bool. Arrays cannot be used as scalar values or assigned wholesale.
- Initialize omitted scalar/array values to zero, including locals on each block entry. This avoids undefined reads and a separate definite-assignment analysis.
- Global scalar initializers must be compile-time constant expressions composed only of literals and operators, without variable references, calls, assignments, or increments. Detect invalid constant evaluation before code generation.
- Reject provably out-of-range constant indices semantically; check dynamic indices at runtime in both VM and MIPS. Negative or excessive indices produce a runtime diagnostic instead of accessing arbitrary storage.

## R6. Statements, comments, and ignored directives

- Support the specified branches, loops, blocks, expression statements, and returns; attach `else` to the nearest unmatched `if`.
- Permit empty statements and omitted `for` initializer/condition/update clauses. A missing condition is true. Initializers may be a declaration or expression; no comma operator.
- Comments do not nest. Preserve source positions through comments and whitespace.
- Ignore a physical line whose first non-whitespace character is `#`, outside comments/literals. Do not expand macros, process continuations, or conditionally exclude following lines. Diagnose `#` elsewhere lexically.
- Count lines/columns from 1; CRLF is one newline and a tab counts as one source character. Preserve original positions in all artifacts.

## R7. Built-in I/O and execution

`input()` returns `int` and takes no arguments. It reads one signed decimal integer per line; whitespace around it is allowed. Widening permits `float x = input();` but does not read fractional input. Malformed input, out-of-range values, and EOF produce controlled runtime errors. Implement line parsing if simulator numeric syscalls cannot guarantee that contract.

`print(expr)` accepts one scalar and returns `void`; it is usable as an expression statement. Print integers in decimal, booleans as `true`/`false`, characters as their ASCII character, and floats numerically; append a newline. `void` expressions cannot be assigned, printed, or used in arithmetic. Exact finite-float text may differ across simulators; compare parsed numeric values within a documented binary32 tolerance, while integer/boolean/character output must match exactly.

VM runs need configurable instruction/call-depth limits and cancellation, reported separately from language errors. MIPS must enforce promised bounds and arithmetic checks, while simulator execution timeouts belong to the test runner. Display normal compiler/runtime diagnostics without raw Python tracebacks.

## Decision summary and rationale

1. **Integer-only input:** avoids overloaded input typing and extra public built-ins. Fractional/character input is deferred; all required scalar types still support computation, parameters, returns, arrays, and printing.
2. **Fixed arrays, scalar parameters:** avoids pointer-like aliasing and dynamic frame sizing. Array initializer lists and comma declarations are deferred syntax conveniences.
3. **Widening-only conversions:** avoids hidden data loss and implementing casts or narrowing behavior.
4. **Deterministic execution:** zero initialization and fixed evaluation order make regression tests and viva traces reproducible. Bounds checks are manageable in both engines.
5. **Conservative return checks:** use simple AST analysis rather than proving arbitrary loop termination.
6. **Binary32 floats:** retain required float support across VM and MIPS, including signed zero and special values; optimize floats conservatively rather than applying unsafe algebraic identities.

Select Python, pytest, Streamlit, and MARS as the primary simulator; retain QtSPIM compatibility checks. Python 3.12.3 is available locally via `python3`; dependency and simulator versions still need setup verification. Document simulator delay-slot settings and supported instructions in the execution harness.

These decisions were made under Mubeen's explicit delegation, not inferred from silence. No further approval is needed for revision 1. Unrelated future scope expansion or removal of original required features remains outside that delegation.

Next: derive `docs/grammar.md`, build shared contracts and the project skeleton, then implement and test the lexer. No implementation or tests are completed by accepting this contract.
