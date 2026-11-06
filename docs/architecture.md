# Compiler Foundation and Phase Contracts

## Module boundaries

`compiler_types.py` owns source spans, tokens, diagnostics, the AST base,
source-language types, and phase results. `ast_nodes.py` owns concrete nodes;
`symbol_table.py` owns scoped symbols. `tac.py` defines the shared typed IR;
`numeric.py` defines integer wrapping/division and binary32 rounding. There is
one definition per type; front-end and back-end modules import these contracts.

Implemented pipeline: source → lexer → parser → semantic analysis → TAC lowering →
optimization → MIPS. Original and optimized TAC both feed the VM for equivalence
testing. The pipeline retains completed upstream artifacts and stops downstream
work after any failure. Runtime is an execution stage, not a seventh compilation
phase. All three front-end phases are implemented. `compile_frontend` orchestrates them and preserves upstream artifacts; TAC lowering/validation and local optimization are implemented; the TAC VM and MIPS backend are implemented. `compile_mips` retains all six phase artifacts; `mips` exports assembly/metadata and `mars` executes it with an external JAR. CLI `lex`/`parse` stop at their respective phases, while `check` uses the complete front end and `tac` continues through phase 4 and `optimize` through phase 5. `run` and `compare` execute TAC separately; no MIPS artifact is implied.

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
is attempted. The MIPS backend maps IDs to frame/global addresses and
adds saved registers, return addresses, parameter locations, and spills. Do not
interpret semantic offsets as final `$fp` offsets. Array elements use four bytes.
Parameter storage does not count toward the 64 KiB declared-local limit.

## TAC conventions

Instructions have `operator`, `arg1`, `arg2`, `result`, and optional source span.
Operands distinguish constants, source symbols (`sN`), temporaries (`tN`), labels
(`LN`), and function IDs. Value operands carry types; control labels/function
references do not. Explicit `convert` operations express permitted widening.
Logical short-circuiting lowers to branches, rather than eager logical TAC ops.
Instruction construction validates field shape. `tac_validation.py` checks
types, labels, calls, frame ownership, and definite temporary assignment on
reachable control-flow paths. Liveness-based elimination belongs to M5.

| Operation | arg1 | arg2 | result |
| --- | --- | --- | --- |
| Arithmetic/comparison | left value | right value | destination |
| move/negate/not/convert | source value | — | destination |
| label/jump | — | — | label |
| branch_false | condition | — | label |
| bounds_check | array symbol | captured index | — |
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
Streamlit 1.51.0 is pinned in the optional UI extra; `dashboard.py` owns state,
workers, and downloads while `ui_dashboard.py` renders the application. MARS 4.5 runs headlessly with
explicit delay slots and finite harness limits. Actual QtSPIM compatibility
checks remain pending. See `mips.md` for commands, runtime checks, and limits.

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

### Contextual diagnostics

The grammar still fails at the first error; it never repairs input. Incomplete
expression statements distinguish a missing built-in call parenthesis and
unmatched closing delimiters from the general missing-semicolon case. After a
global declaration name, invalid function-shaped input reports function/variable
delimiter alternatives. For-loop separators retain their explicit semicolon
expectations.

`diagnostic_hints.py` supplies deterministic, unique one-edit suggestions
(insertion, deletion, substitution, adjacent transposition, and capitalization).
Type positions constrain candidates to types; failed statements may suggest
keywords and point at the suspect word. Semantics suggests keywords/built-ins
only for unresolved identifiers, preferring callable built-ins in call context.
Bare `input`/`print` values explain the required call parentheses. Declared
lookalike identifiers remain valid; ambiguous/unrelated spellings have no hint,
and parser nesting-limit diagnostics retain precedence. Suggestions describe
possible edits, not inferred intent or automatic correction.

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

## M4 lowering, validation, and execution contract

`generate_tac(SemanticResult)` accepts resolved, annotated input only and returns
a validated `TACProgram` without mutating the semantic artifacts.
`compile_to_tac(source)` retains prior phase results, stops before lowering on
front-end errors, and exposes `tac_program` only on success. `mini-c tac` exports
text, typed JSON, or a quadruple table; it does not execute instructions.

`TACProgram` includes frozen symbol records, global initializers, functions, and
the entry function ID. Each function lists parameter and local symbol IDs; all
non-global storage belongs to exactly one function. The VM/MIPS implementation
must allocate fresh locals and temporaries for each activation, including
recursive invocations. Temporaries and labels are numbered deterministically
across the program. Source-variable names never serve as internal storage IDs.
Global scalar/array initialization runs once, before main. Parameters load from
zero-based incoming positions; local declarations initialize where they execute,
so declarations inside loop bodies reinitialize on each visit. Return values
use the declared type. Main fallthrough returns zero; void fallthrough returns
without a value. Unreachable original instructions are retained for M5.

Every scalar read emits a capture move, and every array read emits a load into
a temporary. An expression therefore yields a constant or captured temporary,
never a live mutable symbol. Assignment expression values and prefix results
remain stable across later side effects. Array destinations capture an index
once and emit `bounds_check` before the RHS, validating location resolution;
loads/stores also require bounds checks in both execution engines. Compound
assignment performs its current-destination load after all RHS effects.

Short-circuit expressions branch around RHS instructions and produce a bool.
Their merge temporary intentionally has branch-local definitions: TAC is not
SSA. Temporary identities are unique across functions, but a logical merge can
assign the same temporary more than once. A forward intersection analysis proves
that every reachable temporary read has a preceding definition on every path.
It does not prove program outputs correct or remove the need for VM tests.

Arguments are evaluated/captured and widened left to right; only then are the
outer call's argument instructions emitted contiguously. The next call consumes
that sequence in parameter order. Nested calls complete before outer argument
emission. Engine call frames must isolate incoming arguments, local storage,
temporaries, and return continuation. Built-ins lower to input/print opcodes.
Void calls have no result; non-void calls keep a typed result even when unused.

The optimizer must preserve calls, input, printing, bounds/division traps, and
their ordering; it cannot assume every temporary has a single definition. Keep
parameter headers and frame metadata consistent. Every transformed program must
pass `validate_tac`; structural validation alone is not equivalence validation.
Original/optimized VM execution is now checked by the runtime corpus; real MARS comparison is covered by the target corpus; QtSPIM checks remain pending.

### Target calling convention selected for M6

The MIPS emitter passes every scalar argument in a four-byte stack slot,
including float bit patterns, in parameter order. The caller reserves an
argument area rounded up to eight bytes, stores argument i at `4*i($sp)`, calls,
and reclaims that area after return. The entry wrapper must align the initial
stack; all subsequent call boundaries preserve eight-byte alignment.

The callee saves old `$fp` and `$ra` in an eight-byte header, sets `$fp` to that
header, and reserves an aligned local area below it. Incoming argument i is at
`8+4*i($fp)`; parameter TAC instructions copy it into the activation's logical
symbol storage. Local/parameter symbols retain their logical offsets within
that local area; arrays use ascending element addresses. Temporary spill slots
follow declared storage. All live values have frame storage across calls;
`$t0`–`$t9` are caller-saved scratch registers. Integer/char/bool results use
`$v0`; float results use `$f0`. Epilogues restore the saved frame and return
address. Delay slots use explicit no-ops for simulator compatibility.

The VM mirrors parameter order, fresh activation storage, and typed return
values, without implementing physical registers. The target corpus exercises
this convention with actual MARS recursion, float calls, local arrays, large
offsets, and register pressure. Actual QtSPIM runs remain pending.

## M5 optimization contract

`optimize_tac(program)` validates input, preserves it unchanged, and returns
`OptimizationResult(original, optimized, changes)`. Global static initialization,
symbol/frame metadata, parameter headers, entry point, labels, and types remain
consistent. The optimized program is revalidated before returning. CLI `optimize`
exports before/after text, typed programs/quadruples, or detailed rule logs.
`compile_optimized` retains the original in `tac_program`, exposes the transformed
IR in `optimized_program`, and exposes both through `optimization_result`.
Failure preserves earlier phase artifacts and does not report optimized success.

Each function is optimized to a deterministic fixed point. Constant facts are
limited to the current basic block, with labels and instructions following
branches/jumps/returns acting as boundaries. Only constants are propagated,
not aliases or array contents. Reassignment kills old facts. Calls invalidate
all symbol facts; array writes/zeroing do so conservatively too. Captured
temporary constants can survive calls because activation storage is private.
Input and print do not mutate user symbols, so facts can survive them, but the
I/O instructions are never removed as dead results or moved across other work.
No function-entry assumption is made about mutable global initial values.

Typed constant folding reuses int32/binary32 operations from constant evaluation.
Zero division/remainder is deliberately left as an operation, preserving runtime
failure and source position. Integer-only identities include add/subtract zero,
multiply by zero/one, division/remainder by one, identical-operand subtraction,
and multiply by two as addition. Unknown float identities are refused because
signed zero and NaN/infinity can invalidate them. Constant branches are reduced
without dropping preceding operand evaluation. Unreachable instructions may be
removed even if effectful because they cannot execute from function entry.

Backward CFG liveness removes unused temporary definitions only for total,
non-trapping operations. Calls, input/print, array loads/stores/zeroing, bounds
checks, parameter headers, and symbol writes are retained when reachable.
Division/remainder is removable as a dead result only with a known nonzero
divisor. Mutable logical merge temporaries are handled with standard kill/use
sets, not single-definition assumptions. The optimizer does not try to prove
bounds-check redundancy or general branch-join constants. Each rule either
specializes an instruction or removes one; no rule reverses/expands another,
so repeated passes terminate. Re-optimizing the fixed-point result yields no log.

Logs retain original global instruction indices and source spans even after
renumbering. Multiple log entries may describe successive rewrites of one
original instruction. Each entry contains the actual before/after instruction,
rule, pass, section, and explanation; removals have null after-values.
Side-by-side text rows compare listing positions; origin indices in the log
provide provenance, rather than claiming row-by-row instruction alignment.

Validation and refusal tests establish structural constraints, not complete
runtime equivalence. M6 must run identical input against original and optimized
TAC and compare output, return values, consumed input, and runtime diagnostics.
Execution limits are resource controls, not language-observable instruction
counts; equivalence tests need sufficient budgets for both versions.

## M6 VM checkpoint and execution APIs

`execute_tac(program, input_text, limits=..., cancelled=..., output=...)` validates
IR, creates fresh global storage, runs global initialization, and starts main.
It returns `ExecutionResult` with status, retained stdout, typed return value,
consumed line count, execution counters, and structured diagnostics. Invalid IR
raises a programming error before execution. Runtime failures become results;
no raw Python traceback is exposed for tested user-code failures.

The VM keeps an explicit list of frames, so Mini-C recursion does not recurse
through Python. Frames own incoming arguments, pending outgoing arguments,
local/parameter storage, temporary values, PC, and caller result destination.
Calls consume the contiguous argument sequence, push a fresh activation, and
resume the caller after return. Storage is reclaimed on return. Parameter/local
arrays are separate lists per activation. Global and frame slots start with an
uninitialized sentinel; TAC moves/zero_array instructions implement language
initialization at declaration execution points. This exposes malformed compiler
IR rather than hiding missing initialization behind VM defaults.

Value operations reuse typed int32/binary32 primitives. Both array loads and
stores check bounds, even when an explicit bounds_check instruction is absent.
The explicit check preserves destination-resolution timing before assignment
RHS effects. Runtime division/remainder by zero, bounds, malformed/range input,
and EOF errors preserve prior stdout, input consumption, and operation spans.

Input is prebuffered through a universal-newline reader and accepts exactly one
ASCII signed decimal integer per physical line, with surrounding ASCII
whitespace. Invalid lines count as consumed; EOF does not. Integer parsing bounds
significant digits before host conversion, so long padding cannot leak Python
integer conversion errors. Printed float text uses nine significant digits and
preserves negative zero; nonfinite values use canonical inf/-inf/nan text.
Character output is ASCII, including control characters, followed by a newline.

`ExecutionLimits` bounds steps, live logical storage words, call depth, retained
output characters, and input-line length. Storage counts globals plus each live
activation's declared slots, temporaries, and incoming arguments; it does not
measure host memory. Resource/cancellation statuses are distinct from language
runtime errors. Cancellation is polled between instructions and before startup;
callbacks must return promptly. Live print callbacks receive complete chunks,
which are also retained up to the output budget. Compilation/IR validation and
buffered input memory are outside these budgets.

`runner.run_source` compiles original or optimized TAC, never executes after a
compile error, and keeps runtime results separate from compiler phases.
`runner.compare_runs` compiles once and executes both forms independently on
matching input. Observables include status, stdout, typed return value, input
consumption, and complete diagnostics. Resource counters are excluded; any
resource-limited/cancelled run makes comparison inconclusive. Equal runtime
failures are equivalent behavior, not successful program completion.

The VM shares numeric primitives with constant evaluation and optimization, so
comparison alone cannot expose shared bugs. End-to-end tests additionally use
hand-authored expected outputs/returns and independent mathematical/state
models. M4 execution and M5 equivalence gates pass for that documented corpus.
M6 target generation and MARS execution are implemented; QtSPIM compatibility remains pending;
the VM checkpoint does not satisfy target validation.


## MIPS backend interfaces

`codegen_mips.generate_mips(program, options=...)` returns a `MIPSArtifact` with
assembly, frame offsets, and TAC-to-source/assembly maps. Invalid TAC raises
`ValueError`; target storage failures produce code-generation diagnostics.
`mips_runtime.py` emits the standalone input/error/report routines.
`pipeline.compile_mips` stops on earlier errors and preserves five successful
phase artifacts if target generation fails. Runtime is separate from compilation.

`mips_simulator.run_mars` accepts a caller-supplied JAR or `MARS_JAR`, starts a
bounded subprocess without a shell, and returns a structured `MARSResult`. It
distinguishes language errors, target resource limits, simulator errors, missing
setup, and incomplete execution. `docs/mips.md` documents the target contract.


## Dashboard state and execution

`DashboardSession` retains the exact source, six-phase compilation, immutable
download bytes, runtime settings, and one `ExecutionJob`. Source edits retire
the worker and clear all artifacts; input/mode/limit changes clear only runtime
state. Failed recompilation cannot leave an earlier assembly export visible.
UTF-8 uploads have a 128 KiB limit and failed uploads clear results while
preserving editable source. Per-session state is never stored in a shared cache.

`ExecutionJob` runs the VM on a daemon worker with an `Event` cancellation token
and a locked output/result snapshot. It never calls Streamlit. The presentation
polls using a fragment while execution is active and returns to a full render
on completion. Retired workers retain only their own snapshot, so they cannot
publish into a new editor state. VM counters, errors, resource limits, and
cancellation remain distinct. Comparisons also accept cancellation and remain
inconclusive after interrupted execution.

Artifacts come from retained phase snapshots, including the original unannotated
AST. Export bundles include exact compiled source and only successful phase
artifacts. Compilation is synchronous and explicit; browsing/downloading does
not recompile. `mini-c dashboard` launches Streamlit using the current interpreter
and installed package path, binding to localhost by default. See `dashboard.md`
for setup, controls, limits, and test obligations.

## Native SPIM runner and portable numeric output

`mips_simulator.SimulatorResult` is shared by `run_mars` and `run_spim`; the
previous `MARSResult` name remains an alias. Native SPIM runs extended assembly
with load delays off and optional delayed branches. The wrapper recognizes only
its known startup banner, requires the final report, checks host stderr/status,
and enforces a wall-clock timeout. It does not claim MARS instruction-count
limits or QtSPIM GUI execution. `mini-c spim` exposes the wrapper to users.

SPIM's syscall 2 fixed-decimal printer loses small values. The emitter therefore
writes finite floats to `$f2`, uses `cvt.d.s $f12, $f2` for exact widening, and
prints with syscall 3. This introduces no double source type or double arithmetic:
all language operations and storage remain binary32. Special values remain
canonicalized before conversion/printing. Tests require finite decimal results
to round back to the same binary32 bits, including subnormal and zero signs.

The same independent target corpus is shared through an uncollected test mixin
with distinct MARS and SPIM drivers. This keeps expectations identical without
claiming one simulator's execution establishes another's result.
