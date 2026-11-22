# Mini-C Compiler: Current Project Context

> This file records the pre-React project snapshot. For current startup
> commands, interface behavior, and architecture, see the
> [React dashboard guide](docs/dashboard.md).

## Project overview

Mini-C Compiler is an educational compiler and interactive compilation workspace built for a university Compiler Construction Lab semester project by Mubeen and Ashar. Its central purpose is to make the compilation process inspectable: a user can write a program, examine each transformation, execute it, compare optimized and original behavior, and download the resulting artifacts.

The project compiles a documented subset of C called **Mini-C**. The implementation includes all six compilation phases, a built-in interpreter for intermediate code, MIPS assembly generation, external simulator integration, and a working Streamlit dashboard.

The primary users are students learning compiler construction, instructors reviewing compilation stages, and project presenters demonstrating language features and compiler algorithms. The application centers on one source document and its compilation and execution results in each browser session.

In this project, the **user interface** is the Streamlit dashboard. The **compiler front end** is a separate technical term for lexical analysis, parsing, and semantic analysis.

## What is implemented

- A handwritten lexer with source-positioned tokens and diagnostics.
- A recursive-descent parser with explicit operator precedence and an abstract syntax tree, or AST.
- Semantic analysis, type checking, scoped symbol tables, and annotated syntax trees.
- Typed three-address code, or TAC, with validation and readable instruction listings.
- Local optimization with original/optimized code comparisons and explanatory rule logs.
- MIPS assembly generation with frame layouts, runtime checks, and source maps.
- A TAC virtual machine with buffered input, live output callbacks, cancellation, and execution limits.
- Behavior comparison between original and optimized TAC.
- MARS and native command-line SPIM execution through external simulator processes.
- A browser dashboard connecting compilation, inspection, execution, comparison, and downloads.
- Examples, saved expected results, automated tests, documentation, and a verified demonstration exporter.

## Technology stack

| Area | Current implementation |
| --- | --- |
| Implementation language | Python 3.12 or newer |
| Package | `mini-c-compiler`, version `0.1.0` |
| Browser interface | Streamlit 1.51.0, installed through the optional `ui` extra |
| UI state | Streamlit session state and a Python `DashboardSession` |
| Background execution | Python threads, events, locks, and VM callbacks |
| Command-line interface | Python `argparse`; installed command is `mini-c` |
| Scanner/parser | Handwritten scanner and recursive-descent parser |
| Shared structures | Python dataclasses, enums, scoped symbols, and typed TAC records |
| Data and export formats | JSON, CSV, plain text, Mini-C source, MIPS assembly, and ZIP |
| Target architecture | MIPS32 |
| External simulators | MARS 4.5 through Java; native SPIM 8.0 |
| Tests | Standard-library `unittest`; optional pytest 8.3.5; Streamlit AppTest |
| Packaging | `setuptools` and `pyproject.toml` |

The compiler core has no third-party runtime dependencies. The Streamlit interface invokes the Python compiler and execution APIs directly in the server process. The repository has no separate REST service, JavaScript application, database, account system, or persistent project library. Workspace state and generated dashboard downloads are held in memory for the active session.

## Compilation and execution flow

```text
Mini-C source
    |
    v
1. Lexical analysis -> tokens
    |
    v
2. Syntax analysis -> AST
    |
    v
3. Semantic analysis -> annotated AST and symbol table
    |
    v
4. Intermediate generation -> original typed TAC
    |
    v
5. Optimization -> optimized TAC and change log
    |
    v
6. Target generation -> MIPS assembly, frame layouts, source maps

Original or optimized TAC -> built-in VM -> output and execution result
Generated MIPS -> external MARS/SPIM -> target execution result
```

Compilation and execution are separate operations. Compiling does not consume runtime input or print the source program's output. The dashboard's Run action executes TAC through the built-in VM. MIPS execution is available through the simulator CLI commands.

The pipeline stops at the first failing phase and retains successful upstream artifacts. For example, a semantic error can coexist with a valid token table and syntax tree, while TAC and assembly remain unavailable.

### The six phase outputs

| Phase | Processing | Visible information |
| --- | --- | --- |
| 1. Tokens | Recognizes keywords, identifiers, literals, punctuation, and operators; handles whitespace and comments | Token type, original lexeme, decoded literal value, line, and column |
| 2. Syntax tree | Checks grammatical structure and constructs an AST | Indented text tree and expandable nested JSON |
| 3. Semantics | Resolves names and scopes; checks types, calls, returns, assignments, and array rules | Symbol table, annotated tree, and annotated AST JSON |
| 4. TAC | Lowers expressions and statements into simple typed instructions with temporaries and labels | Original TAC listing and quadruples table |
| 5. Optimization | Simplifies TAC while preserving effects and runtime behavior | Original/optimized listings side by side, rule log, and optimized quadruples |
| 6. MIPS | Maps TAC onto MIPS instructions, memory, calls, and runtime helpers | Assembly listing, frame layout, and source-map JSON |

Symbols carry stable IDs so declarations with the same name in different scopes remain distinct. The symbol table includes name, type, category, scope ID and level, logical offset, storage size, declaration line, array size, parameter types, and parameter status. Logical semantic offsets are distinct from final MIPS stack addresses.

TAC instructions use an operator and up to three operand fields: `arg1`, `arg2`, and `result`. Displayed quadruples also include an instruction index and section. Temporaries have names such as `t0`; source symbols have stable IDs such as `s1`; branch labels have names such as `L0`.

The optimizer implements constant folding, basic-block-local constant propagation, integer algebraic simplification, strength reduction, constant-branch simplification, unreachable-code removal, and removal of unused non-trapping temporaries. Each recorded change retains its rule, function section, pass, original instruction index, source span, explanation, and before/after instruction.

## Current dashboard layout

The application uses Streamlit's wide layout. Its title is **Mini-C Compiler**, with the caption **Compiler Construction Lab · Mubeen & Ashar · Six compilation phases**.

### Sidebar

The sidebar contains:

- A **Workspace** area with an example selector and **Load example** button.
- A **Load source file** uploader accepting `.c` and `.txt` files.
- An **Execution** area with an original/optimized TAC selector; optimized is the default.
- An expandable **Execution limits** area with numeric controls.

### Main workspace

The top workspace has two columns in an approximately 3:1 ratio:

- **Mini-C source**: a multiline source text area, initially containing a recursive factorial example.
- **Program input**: a separate multiline text area, initially containing `5` followed by a newline.

Source edits are applied with Ctrl+Enter or by leaving the editor. Program input is buffered before execution. There is no interactive prompt that pauses a running program for additional input.

The action row contains **Compile**, **Run**, **Compare**, and **Stop**.

| Action | Current behavior and availability |
| --- | --- |
| Compile | Runs all six phases synchronously; available when no execution worker is active |
| Run | Starts the selected TAC version in a background worker; requires successful six-phase compilation and valid runtime settings |
| Compare | Runs original and optimized TAC with identical input; requires successful compilation and valid runtime settings |
| Stop | Requests cooperative cancellation of the active run or comparison; enabled while a worker is active |

After compilation, the interface displays an overall result and six phase-status metrics: **Passed**, **Failed**, or **Not reached**. An artifact selector and **Download artifact** / **Download all** controls appear with the compilation results.

Below this area are seven tabs:

1. **1 · Tokens**
2. **2 · Syntax tree**
3. **3 · Semantics**
4. **4 · TAC**
5. **5 · Optimization**
6. **6 · MIPS**
7. **Execution**

Tabs display the real artifacts described in the phase table. Before compilation, phase tabs explain that a program must be compiled. After a failure, later tabs explain that their phase was not reached.

### Execution presentation

The Execution tab shows live console text during Run. An active Streamlit fragment polls the worker approximately every 250 milliseconds. Compare displays its original and optimized execution records on completion.

Completed execution records display:

- A status message: completed, stopped, resource limit, or runtime error.
- Program stdout, including output produced before a runtime error.
- Source-positioned diagnostics when present.
- Main return value.
- Number of input lines consumed.
- Number of TAC instructions executed.
- Expandable execution JSON, including maximum call depth and peak memory words.
- Execution JSON and stdout download buttons.

A comparison displays an overall outcome and two columns for original and optimized results. It compares stdout, typed return values, input consumption, execution status, and diagnostics. Instruction and memory counters are informational rather than equivalence criteria. Matching runtime failures count as equivalent behavior; cancelled or resource-limited comparisons are inconclusive.

### Current visual configuration

The repository's `.streamlit/config.toml` specifies:

| Setting | Value |
| --- | --- |
| Primary/accent color | `#2563eb` |
| Main background | `#ffffff` |
| Secondary background | `#f1f5f9` |
| Text color | `#0f172a` |
| Font family setting | Monospace |

The interface uses standard Streamlit text areas, buttons, columns, metrics, tabs, expanders, dataframes, code blocks, JSON viewers, alerts, and download buttons.

## Workspace state and limits

Each browser session owns its own `DashboardSession`. This holds source, compilation results, generated downloads, runtime input, TAC selection, limits, and the current execution job.

- Editing source clears compilation, downloads, and execution results.
- Loading an example replaces source and runtime input and clears previous results.
- Uploading valid source replaces the editor contents and clears previous results.
- Changing runtime input, TAC selection, or limits clears execution results while preserving compilation.
- Clearing or replacing a workspace requests cancellation of its current worker.
- Workers publish results to their own job objects, preventing retired jobs from overwriting the active workspace.
- Browsing tabs and downloading artifacts do not recompile or rerun the program.
- Compilation is synchronous. Execution uses a background thread; workers do not call Streamlit APIs.
- Stop is checked between VM instructions. Closing a browser is not an explicit cancellation action.

Source and runtime-input documents each have a **128 KiB UTF-8 limit**. Upload decoding accepts UTF-8 with an optional byte-order mark.

| Dashboard execution control | Default | Accepted range |
| --- | --- | --- |
| Instruction limit | 100,000 | 1–1,000,000 |
| Call-depth limit | 256 | 1–2,000 |
| Memory limit | 262,144 words | 1–1,048,576 words |
| Output limit | 100,000 characters | 0–1,000,000 characters |
| Input-line limit | 4,096 characters | 1–65,536 characters |

The VM accounts for logical four-byte storage slots. Its memory limit is not a cap on the Python process's heap. Compilation and buffered document text are outside the VM execution budgets. The standalone VM API and CLI default to a larger output limit of 1,000,000 characters.

## Mini-C language behavior

### Supported language features

- `int`, `float`, `char`, `bool`, and function-only `void`.
- Global and local scalar variables and fixed-size one-dimensional arrays.
- Arithmetic, comparisons, logical operators, assignments, and compound assignments.
- Prefix/postfix increment and decrement on `int` and `float` destinations.
- Blocks, `if`, `else if`, `else`, `while`, `for`, expression statements, and returns.
- User-defined functions, scalar parameters passed by value, forward calls, recursion, and mutual recursion.
- Single-line and multiline comments.
- Built-in `input()` and `print(expression)`.

Exactly one parameterless `int main()` is required. Falling through its closing brace returns zero. Other non-void functions have conservative return-path checks.

Integers use signed 32-bit wrapping arithmetic. Floats use IEEE-754 binary32 precision. Characters are ASCII values. Stored scalars and array elements occupy four-byte slots. Omitted variable and array initializers produce zero values, including locals. Arrays have literal sizes of up to 1,024 elements; declared local storage is limited to 64 KiB per function.

Operands and function arguments evaluate left to right. Logical `&&` and `||` short-circuit. Prefix operators yield updated values; postfix operators yield captured original values. Assignment resolves its destination once before evaluating the right-hand side. Compound assignment loads the destination's current value after evaluating the right-hand side.

Allowed assignment conversions include exact types, `char` to `int` or `float`, and `int` to `float`. Narrowing conversions and implicit boolean assignment conversions are rejected.

### Input and output

`input()` takes no arguments and reads one signed decimal integer per line. Surrounding whitespace is accepted. Malformed input, int32 overflow, and exhausted input produce runtime diagnostics. Fractional input is not accepted.

`print(expression)` accepts one scalar and appends a newline:

- Integers print as decimal numbers.
- Floats print numerically, including canonical `inf`, `-inf`, and `nan` values.
- Booleans print as `true` or `false`.
- Characters print as their ASCII characters.

### Scope boundaries

The dialect excludes pointers, dynamic allocation, strings, structures, unions, enums, type aliases/modifiers, multidimensional or variable-length arrays, array parameters, array initializer lists, casts, function prototypes, variadic functions, `printf`, bitwise operators, ternary expressions, `switch`, `do-while`, `goto`, `break`, and `continue`.

Lines whose first non-whitespace character is `#` are ignored according to the language contract. There is no macro expansion or header processing.

## Diagnostics and result states

Diagnostics preserve the compilation phase, message, source span, and an optional diagnostic code. Lines and columns are one-based. The compiler presents ordinary source errors without raw Python tracebacks.

Examples include invalid characters, malformed numbers, missing delimiters, undeclared identifiers, type mismatches, invalid function arguments, and invalid assignment destinations. Contextual spelling suggestions are available for close keyword and built-in-name misspellings; the compiler does not silently repair source.

Runtime checks include division/remainder by zero, dynamic array bounds, invalid input, input exhaustion, and resource limits. A successful compilation does not establish that execution is free of runtime errors.

| Result category | States |
| --- | --- |
| Compilation phase display | Passed, Failed, Not reached |
| VM execution status | `completed`, `runtime_error`, `resource_limit`, `cancelled` |
| Comparison outcome | `equivalent`, `different`, `inconclusive`, `compile_error` |

The program's main return value is distinct from the host command's exit status. For example, a program returning `51` completes successfully and the CLI exits with `0`.

## Examples and demonstration content

The dashboard contains these built-in examples:

| Example | Behavior |
| --- | --- |
| Factorial, the default | Input `5` prints `120`; main returns `0` |
| Arrays and loops | Fills an array with even values; prints and returns `20` |
| Types and functions | Prints `66.5`, `true`, and `C` on separate lines |
| Optimization | Input `4` prints `4`, `8`, and `5` |
| Runtime diagnostic | Input `0` prints `7`, then reports division by zero |

The initial source is:

```c
int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}

int main() {
    int n = input();
    print(factorial(n));
    return 0;
}
```

The repository also contains phase-specific demonstration files and `examples/viva_demo.c`. The viva example combines recursive summation, arrays, a loop, compound assignment, prefix/postfix indexing, numeric widening, short-circuit logic, and scalar printing. With input `4`, its output is:

```text
10
21
51
17.0
true
A
```

It returns `51` and consumes one input line. Original and optimized TAC match the saved expected behavior.

## Downloads and exports

The dashboard's compilation downloads include the source and successfully produced artifacts. On a complete compilation, the available files are:

```text
program.c
compilation.json
tokens.json
tokens.csv
ast.json
ast.txt
annotated_ast.json
symbols.json
tac.txt
quadruples.json
optimization.json
optimized_tac.txt
optimization_log.txt
program.asm
mips_metadata.json
artifacts.zip
```

`artifacts.zip` groups compilation artifacts. Execution JSON, stdout, and comparison JSON are separate downloads associated with runtime results. Failed compilation still exposes successfully generated upstream artifacts.

The standalone `scripts/export_viva.py` checks both TAC versions against the saved expected result and exports a demonstration bundle with input, expected output, compilation artifacts, execution records, hashes, and a ZIP archive. It verifies VM behavior; it does not execute a target simulator.

## Code organization and existing APIs

```text
src/mini_c/       Compiler, VM, simulator integration, dashboard, and CLI
tests/unit/      Individual components and contracts
tests/integration/
                 CLI, dashboard interactions, and export behavior
tests/e2e/       Complete program execution and target comparisons
tests/fixtures/  Valid/invalid programs and saved expected artifacts
examples/        Phase demonstrations and viva fixture
docs/            Language, grammar, architecture, dashboard, and validation
scripts/         Demonstration exporter
.streamlit/      Current Streamlit theme and launch configuration
```

| File | Responsibility |
| --- | --- |
| `src/mini_c/ui_dashboard.py` | Streamlit layout, widgets, phase rendering, console, and download controls |
| `src/mini_c/dashboard.py` | Workspace state, examples, document limits, workers, snapshots, and download generation |
| `src/mini_c/pipeline.py` | Orchestration and retained phase results |
| `src/mini_c/runner.py` | Source execution and original/optimized comparison |
| `src/mini_c/tac_vm.py` | VM, execution limits, statuses, and runtime results |
| `src/mini_c/compiler_types.py` | Tokens, source spans, types, diagnostics, and phase results |
| `src/mini_c/ast_nodes.py` | AST structures and tree formatting |
| `src/mini_c/symbol_table.py` | Declarations, scopes, IDs, and logical storage |
| `src/mini_c/lexer.py`, `parser.py`, `semantic.py` | Compiler front end |
| `src/mini_c/tac.py`, `icg_tac.py`, `tac_validation.py` | Intermediate representation, lowering, and validation |
| `src/mini_c/optimizer.py` | Optimization and change provenance |
| `src/mini_c/codegen_mips.py`, `mips_runtime.py` | Assembly generation and generated runtime helpers |
| `src/mini_c/mips_simulator.py` | External MARS and native SPIM execution |
| `src/mini_c/diagnostic_hints.py` | Conservative spelling suggestions |
| `src/mini_c/__main__.py` | CLI commands and dashboard launcher |

The existing Python entry points include `compile_frontend`, `compile_to_tac`, `compile_optimized`, `compile_mips`, `run_source`, `compare_runs`, and `execute_tac`.

`DashboardSession` provides `set_source`, `configure_runtime`, `compile`, `start`, `clear_execution`, and `clear`. `ExecutionJob` provides `snapshot`, `cancel`, and `join`. Snapshots contain running status, captured stdout, result, and any worker error.

Compilation exports contain `succeeded` and ordered phase records. Each phase record contains `phase`, `artifact`, `diagnostics`, and `succeeded`. Execution results contain status, stdout, a typed return value, consumed input count, instruction count, maximum call depth, peak memory words, and diagnostics. Structured exports encode non-finite float values with JSON-safe tags.

## Local commands

From the repository root on Linux/WSL:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[ui,dev]'
python -m mini_c dashboard
```

The default address is `http://127.0.0.1:8501`. The launcher accepts `--host` and `--port`.

The installed CLI commands are `lex`, `parse`, `check`, `tac`, `optimize`, `run`, `compare`, `mips`, `mars`, `spim`, and `dashboard`. Most artifact/execution commands support JSON output.

Examples:

```bash
mini-c run examples/viva_demo.c --input 4
mini-c compare examples/viva_demo.c --input 4
mini-c mips examples/viva_demo.c
mini-c mars examples/viva_demo.c --input 4
mini-c spim examples/viva_demo.c --input 4
python scripts/export_viva.py
python -m unittest discover -s tests -q
```

MARS requires Java and a separate JAR selected through `MARS_JAR` or a CLI option. Native SPIM uses `spim` on PATH or `SPIM_EXECUTABLE`. The dashboard's VM execution does not require either simulator.

## Current verification and limitations

The repository contains 556 test methods across compiler components, CLI behavior, execution, exports, actual simulator execution, and Streamlit interactions. Project records document a 556/556 acceptance run with all optional dependencies available. These include 19 MARS methods, 19 native SPIM target methods, and 23 Streamlit interaction methods.

The most recent local review ran all 556 methods: 491 passed, 63 skipped because optional UI/simulator dependencies were unavailable, one failed, and one timed out. The CLI timeout passed when rerun individually.

The reproducible failure concerns `scripts/export_viva.py`: its text-file reads normalize CRLF newlines to LF, so exported source bytes and the recorded source hash differ from the original CRLF file. Execution results still match expectations.

Native SPIM and MARS have documented execution evidence. Windows QtSPIM behavior is not established by that evidence. The acceptance record confirms dashboard startup and general appearance; manual browser source-upload and artifact/ZIP download checks are not recorded as complete.

Further implementation details are documented in `docs/architecture.md`, `docs/language_rules.md`, `docs/grammar.md`, `docs/dashboard.md`, `docs/mips.md`, `docs/spim.md`, and `docs/viva_guide.md`.
