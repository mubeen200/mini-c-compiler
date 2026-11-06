# Native SPIM testing

## Install and run

The command-line SPIM program runs directly inside Linux/WSL and does not need
Windows interoperability or GUI automation. In a normal WSL terminal:

```bash
sudo apt update
sudo apt install spim
```

The verified environment has SPIM 8.0 (Ubuntu package `8.0+dfsg-7`). Its version
appears in its startup banner; this release does not support `-version`.

From the repository root with the compiler installed:

```bash
.venv/bin/python -m mini_c spim examples/viva_demo.c --input 4 --format json
.venv/bin/python -m mini_c spim examples/viva_demo.c --input-file examples/viva_demo.input.txt --original
.venv/bin/python -m mini_c spim examples/viva_demo.c --input 4 --no-delayed-branches
```

`--executable /path/to/spim` or `SPIM_EXECUTABLE` selects a different executable.
The default is `spim` on PATH. Source/stdin, runtime input/file/stdin, original
TAC selection, and JSON/text output follow the existing MARS command conventions.
Source and runtime input cannot both read stdin. Invalid source stops before
starting a simulator. The dashboard still executes the TAC VM.

## Results and limits

The harness invokes `spim -asm -quiet`, adds `-delayed_branches` by default, and
loads an isolated temporary assembly file with `-file`. Load delays stay disabled:
the emitter uses loaded values immediately. Both branch-delay modes are tested.

Only the recognized startup banner and final harness report are removed. Normal
output and fatal source diagnostics retain their content. The JSON result has
status, stdout, main return value, consumed input lines, source span, and simulator
stderr. An assembler diagnostic, unknown banner, nonzero host status, or missing
completion report cannot count as successful execution. Existing `MARSResult`
imports remain supported as an alias of the generic `SimulatorResult`.

SPIM lacks MARS's instruction-count option. `--timeout` sets a positive finite
wall-clock timeout (default 15 seconds); `--max-steps` is not a SPIM option.
Timeouts produce a resource status and do not promise retained partial stdout.
Generated stack/input limits remain separate from that external timeout. Exit
codes are 0 for completion, 1 for compile/runtime/simulator errors, 2 for setup/
usage/file errors, and 3 for target resource limits/timeouts. Main return 51
still means a successful host exit 0.

## Float printing portability fix

Actual SPIM testing exposed a limitation in syscall 2: its fixed eight-decimal
printer displayed the smallest binary32 subnormal as `0.00000000`. Generated
code now widens finite binary32 values exactly to binary64 in registers and
uses syscall 3 to print enough significant digits. Storage, source types,
conversions between language types, and arithmetic remain binary32. Double
precision is only an exact output bridge, not a new Mini-C type.

NaN and signed infinities still use canonical strings; zero signs are preserved.
SPIM may print `17` where the VM/MARS prints `17.0`, or `-0` where the VM prints
`-0.0`. Tests parse finite decimal output and require the same binary32 bit
pattern, including signed zeros and subnormals. Non-float output remains exact.
The same updated assembly passes actual MARS tests.

## Automated evidence and QtSPIM boundary

The shared target corpus lives in `tests/e2e/target_cases.py`; separate MARS and
SPIM test classes run it using their actual external executables. No simulator
is replaced with another behind a test's name. Native SPIM adds 19 real-target
methods, including the viva fixture in both TAC and branch-delay modes. Eight
unit and five CLI methods cover process failures, reports, setup, usage, and
actual command behavior. Missing SPIM explicitly skips only its actual runs.

```bash
MARS_JAR=/absolute/path/to/Mars4_5.jar PYTHONPATH=src .venv/bin/python -m pytest -q
```

These results establish native SPIM 8.0 behavior. They do not establish Windows
QtSPIM version/settings/GUI-input behavior. That gate remains separate in
[QtSPIM validation](qtspim_validation.md); Windows launch remains blocked by this
Codex session's socket restrictions.

Final verification: the full source suite in the isolated acceptance environment
passed **556/556**, no failures/skips, in 122.84 seconds with both external
simulators and Streamlit available. The simulator tests remain separate: 19
MARS target methods, 19 native SPIM target methods, and 23 Streamlit methods.

The updated wheel is installed. Separate installed-package checks passed the
native CLI from outside repository cwd, the viva result, exact float boundaries
on actual SPIM/MARS, prior-output diagnostics, and unchanged VM behavior.
