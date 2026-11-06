# Mini-C viva and demonstration guide

## Opening explanation

“We built an educational Mini-C compiler in Python. It exposes tokens, syntax
and annotated trees, scoped symbols, typed three-address code, optimization
changes, and MIPS assembly. A separate TAC interpreter executes programs inside
our Streamlit dashboard. Actual MARS and native SPIM runs check the target output independently.”

This is a documented C subset: scalar types, fixed 1D arrays, control flow,
functions/recursion, and simple I/O. Do not describe it as a full C compiler.
Mubeen and Ashar may explain any module; the ownership split is documentation.
Read the implementation before presenting it. Using Codex does not replace
understanding the algorithms and language decisions.

## Prepare the demonstration

From the repository root, with the project installed:

```bash
.venv/bin/python scripts/export_viva.py
.venv/bin/python -m mini_c dashboard
```

The exporter first checks both VM programs against the committed expected result,
then writes `output/viva/` and `output/viva/viva_bundle.zip`. It includes exact
source/input, expected output, all phase artifacts, assembly, and verification
hashes/counters. It does not run a simulator. The output directory is ignored.

Upload `examples/viva_demo.c` into the dashboard and enter `4` as program input.
Compile, inspect the six tabs, run, and compare. Expected stdout:

```text
10
21
51
17.0
true
A
```

The Mini-C return value is **51** and one input line is consumed. The host CLI
exits **0** on normal completion: its exit status reports tool success, not the
Mini-C return value. Use execution JSON to inspect that value.

Independent calculation: `sum_to(4)=10`, `sum_to(5)=15`, `sum_to(6)=21`.
`total` starts at `2+3=5`, so its final value is `5+10+15+21=51`.
Post-increment indexes element 0 and leaves `cursor=1`; pre-increment then
indexes element 2 and leaves `cursor=2`. `51/3.0=17.0`; the condition is true.

## Walk through the six phases

### 1. Lexical analysis

Show `tokens.csv` or the token table. The current demo has **150 tokens including
EOF**. Comments and whitespace disappear from the token stream while physical
line/column positions remain. `+=` and `++` are single tokens through longest
match. `int` is a keyword, `total` an identifier, and `'A'` a char literal whose
value is ASCII 65. Integer/float/char/bool literal types remain distinct.

Implementation: `lexer.py`, shared `Token`/`TokenKind` in `compiler_types.py`.

### 2. Syntax analysis

Show `ast.txt` and `ast.json`. Recursive descent follows `docs/grammar.md`.
Precedence is expressed by separate methods; binary operators associate left,
assignments associate right, and postfix increment binds before prefix operators.

Find the declaration `int total = 2 + 3`: its initializer is a binary `+` with
two literals. Compare the unary nodes for `cursor++` and `++cursor`: the
`postfix` flag distinguishes which value the expression yields. Syntax creates
the structure; it does not decide whether a name exists or a conversion is legal.

### 3. Semantic analysis

Show `symbols.json` and the annotated tree. Both functions are collected before
checking bodies, allowing recursion/forward calls. The two variables named `n`
have different symbol IDs and scopes. The array has three four-byte elements.
The loop variable `i` belongs to the loop's inner scope.

Current main storage before backend spills:

| Symbol | Type | Logical offset | Size |
| --- | --- | --- | --- |
| `n` | int | 0 | 4 |
| `values` | int[3] | 4 | 12 |
| `total` | int | 16 | 4 |
| `i` | int | 20 | 4 |
| `cursor` | int | 24 | 4 |
| `mean` | float | 28 | 4 |

Explain exact/widening assignments, int/float arithmetic promotion, integer
array indices, modifiable l-values, return checks, and named function signatures.
`total / 3.0` requires converting `total` to binary32 before division. Logical
comparisons produce bool. Logical offsets are not physical `$fp` addresses.

### 4. Intermediate code generation

Show `tac.txt` and `quadruples.json`: the current original program has **75
instructions** across both functions. Typed operands distinguish constants,
source symbols, temporaries, labels, and functions.

Representative original fragments (IDs belong to this snapshot):

```text
t8 = 2 + 3
s5(total) = t8

# Post-increment: capture old value before updating storage.
t22 = s7(cursor)
t23 = t22 + 1
s7(cursor) = t23
bounds_check s4(values)[t22]
t24 = s4(values)[t22]

# Pre-increment: use the updated value as the index.
t25 = s7(cursor)
t26 = t25 + 1
s7(cursor) = t26
bounds_check s4(values)[t26]
```

Array destinations evaluate/check their index before RHS effects. Compound
assignment loads the destination after the RHS. Calls capture arguments left
to right before a contiguous argument sequence. Short-circuit `&&` uses branches,
so the RHS only executes when needed. These are explicit Mini-C evaluation rules;
do not assume every such expression has the same guarantees in full C.

### 5. Optimization

Show `optimization_log.txt`, then compare `tac.txt` and `optimized_tac.txt`.
The current demo has **19 logged changes** and **70 optimized instructions**.
`2+3` folds to 5, known values propagate, and unused nontrapping temporaries
are removed. Dynamic loop/recursive values do not become compile-time constants.

Explain why `input()`, calls, bounds checks, and possible zero divisions cannot
be removed just because their result is unused. Unknown float identities are
restricted because NaNs, signed zero, and rounding matter. Facts stop at control
flow boundaries, and calls invalidate mutable-symbol assumptions.

Use `examples/optimizer_demo.c` for additional rules such as integer multiply
by two and unreachable branches. Compare original/optimized behavior using
identical input. Matching failures demonstrate equivalence, not successful runs.

### 6. Target generation and execution

Show `program.asm`, then explain the VM and MIPS separately. The VM validates
and executes TAC with explicit activation records; source recursion does not
consume Python's recursive call stack. The MIPS emitter assigns memory slots
to every live symbol/temporary, including values that survive calls.

The optimized demo uses a **32-byte local area for `sum_to`** and **144 bytes
for `main`**, each with a separate eight-byte saved `$fp`/`$ra` header. The
caller reserves an eight-byte-aligned argument area; parameter 0 arrives at
`8($fp)`. In `sum_to`, parameter `n` is copied to `-32($fp)` and the captured
left operand `t2` occupies `-20($fp)`, surviving the recursive call.

For main, `values` starts at `-140($fp)` and `total` at `-128($fp)`.
These offsets include spill allocation, explaining why they differ from the
semantic table. Floats use single-precision instructions and return in `$f0`;
other scalar results use `$v0`. Every branch/call/return has a `nop` delay slot.

Input 4 reaches maximum VM call depth **8** because main calls `sum_to(6)`,
which includes the base call `sum_to(0)`. The current optimized run uses 300
TAC instructions; counters may change after compiler improvements without
changing behavior. Regenerate the bundle instead of memorizing numeric IDs.

Actual target check:

```bash
export MARS_JAR=/absolute/path/to/Mars4_5.jar
.venv/bin/python -m mini_c mars examples/viva_demo.c --input-file examples/viva_demo.input.txt --format json
```

MARS 4.5 and native SPIM 8.0 are tested; QtSPIM GUI compatibility requires its
own recorded runs. Use `mini-c spim` for automatic native SPIM execution.
Finite float printing widens binary32 exactly for syscall 3 because SPIM syscall
2 loses small values; language arithmetic and storage remain binary32.
The dashboard executes TAC, not the exported MIPS. Runtime is separate from
the six compilation phases.

## Demonstrate failure handling

| Edit or fixture | Expected explanation |
| --- | --- |
| `tests/fixtures/invalid/lexer_invalid_character.c` | Lexical error with physical position |
| `tests/fixtures/invalid/parser_missing_semicolon.c` | Syntax error: genuinely missing `;` |
| `print 1);` inside main | Expected `(` after `print` |
| `retrun 0;` inside main | Possible `return` spelling correction at the word |
| `tests/fixtures/invalid/semantic_undeclared.c` | Semantic error for an unresolved identifier |
| Runtime division fixture, input `0` | Print `7`, then division-by-zero diagnostic |
| `int main(){while(true){}}` | VM instruction limit or Stop, not a language error |

After a compilation error, successful upstream artifacts remain, later phases
are not shown as successful, and Run is disabled. Runtime errors retain the
compiled artifacts and prior stdout. Editing source clears all results; editing
input/mode/limits clears execution. Spelling suggestions never rewrite source
or reject a correctly declared identifier that resembles a keyword.

## Questions to practise

| Question | Answer to develop in your own words |
| --- | --- |
| Why six phases? | Each transforms/checks a representation with a clear contract and inspectable artifact. |
| Why recursive descent? | The explicit precedence grammar maps directly to small, understandable functions. |
| Why a symbol table? | Name/type/category/scope/storage information persists across nested scope traversal. |
| Why snapshot the syntax tree? | Semantic annotation or failure must not mutate the earlier syntax artifact. |
| Why TAC? | Simple typed operations expose evaluation order, control flow, and backend-independent optimization. |
| Why capture variable reads? | Later calls or increments must not change an already evaluated operand. |
| How does short-circuiting work? | Conditional jumps skip RHS instructions and their effects. |
| Why validate TAC? | Both engines reject malformed types, labels, ownership, calls, and undefined temporaries. |
| Is TAC SSA? | No. Logical merges can assign a temporary on different paths; validation checks definite assignment. |
| How is recursion safe? | Fresh activations store parameters, locals, temporaries, saved frame/return state. |
| Why four bytes for char/bool? | A deliberate uniform slot convention simplifies arrays, alignment, and calls. |
| How do numbers behave? | Wrapping signed int32 and per-operation binary32; zero division is diagnosed. |
| Why two execution engines? | VM runs inside the UI; actual simulator runs independently check emitted target behavior. |
| Can tests prove all programs correct? | No. Independent fixtures/models, invalid cases, fuzz cases, and engine comparisons provide evidence. |
| Why are some errors hints? | A parser sees tokens, not the author's intent; conservative suggestions accompany detected failures. |
| What remains open? | State current manual/QtSPIM acceptance honestly using `acceptance_checklist.md`. |
