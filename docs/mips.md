# MIPS backend and simulator setup

## Generate and execute

Use Java and a separately downloaded MARS 4.5 JAR. Keep the JAR outside the
repository. Set its absolute path in your shell; it is not a project dependency:

```bash
export MARS_JAR=/absolute/path/to/Mars4_5.jar
PYTHONPATH=src python3 -m mini_c mars examples/runtime_demo.c --input-file examples/runtime_demo.input.txt
PYTHONPATH=src python3 -m mini_c mars examples/runtime_demo.c --input 5 --format json
mkdir -p output
PYTHONPATH=src python3 -m mini_c mips examples/runtime_demo.c --output output/runtime_demo.asm
PYTHONPATH=src python3 -m mini_c mips examples/runtime_demo.c --format json
```

In WSL, `C:\Users\NAME\Downloads\Mars4_5.jar` becomes
`/mnt/c/Users/NAME/Downloads/Mars4_5.jar`. Quote paths containing spaces.
After installing the package, replace `PYTHONPATH=src python3 -m mini_c` with
`mini-c`. `--original` selects unoptimized TAC for either command.

The harness invokes Java headlessly with `nc me sm ae2 se3 db`, a default
2,000,000-instruction ceiling and 15-second timeout. Preferences and assembly
are isolated in a temporary directory. `--max-steps`, `--timeout`, and
`--no-delayed-branches` override these settings. Pseudo instructions must be
enabled. GUI settings do not configure command-line runs.

Ordinary exported assembly prints only source-program output or a fatal runtime
diagnostic. Load that file into MARS and assemble/run, or execute directly:

```bash
java -Djava.awt.headless=true -jar "$MARS_JAR" nc me sm ae2 se3 db 2000000 output/runtime_demo.asm < examples/runtime_demo.input.txt
```

`mars` JSON includes the Mini-C main return value, consumed input lines, runtime
status, and source span. The host command exits 0 for normal completion, 1 for
compile/runtime/simulator errors, 2 for missing files/setup, and 3 for time/step
or target resource limits. A nonzero Mini-C return value does not change the
host exit status. Source failure prevents simulator execution.

## Storage and arithmetic

`generate_mips` validates TAC before emission. Globals use labeled words;
arrays have ascending four-byte elements. Every symbol and temporary has
storage, so recursion and more than ten live values require no fragile register
allocation. Calls use the documented eight-byte-aligned stack convention in
`architecture.md`; floats travel as binary32 word patterns, returning in `$f0`.
Large frame offsets use full-width address construction. Every branch/call/
return has an explicit `nop` delay slot.

Integer arithmetic wraps; signed division truncates toward zero and handles
`INT_MIN / -1` explicitly. Float operations use single-precision coprocessor
instructions, widening uses `cvt.s.w`, and NaN comparisons are classified before
comparison instructions. Printing preserves signed zero and canonicalizes
`inf`, `-inf`, and `nan`. Simulator finite-float text may differ from VM text;
tests parse both and require identical binary32 representations, including
subnormal values and zero signs. Other output is compared exactly.

## Runtime checks and limits

Generated code checks array bounds before memory access and zero divisors before
division/remainder. A buffered syscall-14 reader parses one signed decimal
integer per line, accepts surrounding ASCII whitespace and CR/LF/CRLF, and
reports malformed input, int32 overflow, or EOF with source coordinates. It
handles final lines without newlines and preserves input consumption counts.

`MIPSOptions` defaults to 1 MiB each for global storage, one frame, and active
stack, plus 4096 characters per input line. Declared-local language limits
remain separate. Frame/global limits fail compilation; stack/input limits stop
target execution with a resource status. Simulator memory/text capacity can
impose additional limits. VM instruction/depth/memory/cancellation limits do
not become target guarantees; subprocess timeout/instruction ceilings control
external execution. No target cancellation callback or live output is promised.

The harness alone enables a final ASCII-30 `MINIC_REPORT` trailer containing
return/status/input/fault-index values. It removes only that final trailer and
separates a fatal diagnostic from preceding stdout. Missing completion reports
are inconclusive; assembler failures cannot count as runtime success. Source
maps associate TAC indices with spans and assembly line numbers.

## Validation and compatibility

```bash
MARS_JAR=/absolute/path/to/Mars4_5.jar PYTHONPATH=src python3 -m unittest discover -s tests -q
```

The real-simulator suite covers original and optimized code, all saved demos,
recursion, local/global arrays, live values across nested calls, 20 arguments,
float boundaries and special values, integer limits, input/error cases, large
frames, buffer boundaries, and enabled/disabled delayed branching. Without
`MARS_JAR`, the 19 simulator test methods explicitly skip; that run does not establish target
acceptance. Unit and CLI tests remain dependency-free.

MARS 4.5 has been executed locally. QtSPIM is not installed/validated: emitted
instructions and syscall numbers are chosen for the common MARS/SPIM interface,
but actual QtSPIM input, floating-point behavior, and runs remain a compatibility
gate. Do not mark that gate complete from MARS results.

References: [MARS command options](https://dpetersanderson.github.io/Help/MarsHelpCommand.html)
and [syscall interface](https://dpetersanderson.github.io/Help/SyscallHelp.html).

For final compatibility follow-up, see [QtSPIM validation](qtspim_validation.md).
The viva fixture additionally runs original/optimized assembly in actual MARS
with delayed branches both enabled and disabled. QtSPIM installation has been
observed, but invocation from the sandbox fails on WSL socket access; actual
GUI runs remain a manual evidence requirement.

## Native SPIM follow-up

SPIM 8.0 now runs through `mini-c spim`; see [its setup and contract](spim.md).
Real testing exposed syscall 2's fixed-decimal precision loss. Finite binary32
values are now widened exactly for syscall 3 printing; source arithmetic and
storage stay binary32. Signed zero, subnormals, NaN, and infinities retain their
promised behavior. Both the updated MARS corpus and separate native SPIM corpus
pass. QtSPIM GUI/input validation remains a distinct outstanding gate.
