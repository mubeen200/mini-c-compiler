# QtSPIM compatibility validation

## Current evidence

MARS 4.5 is the tested primary target. Actual QtSPIM compatibility remains
**pending** until its own version, settings, and outputs are recorded. Installing
QtSPIM or seeing valid assembly does not pass this gate. The Windows executable is now installed. An invocation attempt failed before
application startup with `WSL UtilBindVsockAnyPort: socket failed 1`; Codex
also has no desktop automation tool in this session. The owner has been asked
to run the concrete generated viva assembly and report output or errors.

Official downloads are linked from the [maintainer's site](https://spimsimulator.sourceforge.net/)
and [project file list](https://sourceforge.net/projects/spimsimulator/files/).
The observed Windows release is `QtSpim_9.1.24_Windows.msi`; record the version
actually installed rather than assuming it from the filename.

## Generate files

Run from the repository root:

```bash
.venv/bin/python -m mini_c mips examples/viva_demo.c --output output/qtspim_viva.asm
.venv/bin/python -m mini_c mips examples/lexer_demo.c --output output/qtspim_types.asm
.venv/bin/python -m mini_c mips examples/viva_demo.c --original --output output/qtspim_viva_original.asm
.venv/bin/python -m mini_c mips tests/fixtures/invalid/runtime_division_zero.c --output output/qtspim_division.asm
```

The optimized viva target is `output/qtspim_viva.asm`. Windows can access
repository-generated files directly on the D: drive. Do not add simulator
installers, executable files, or generated assembly to Git.

## Required machine settings

The generated target requires an extended assembler with pseudo instructions,
syscalls enabled, and **delayed loads disabled**. The emitter uses loaded values
immediately and does not model load-delay hazards. Enable normal startup at
`main`; keep ordinary simulator startup/exception handling rather than bare
machine mode. The wrapper labels main globally and terminates with syscall 10.

Test initially with delayed branches disabled, then repeat the viva run with
delayed branches enabled. The emitter includes explicit `nop` slots for all
control transfers. These are requirements of our generated code; the exact
settings labels and defaults must be confirmed in the installed QtSPIM UI.

Reset/reinitialize the simulator between runs so old globals, input, or loaded
programs do not influence the next run. Load one generated assembly file at a
time, check assembly errors, run, and record console output. Use the simulator's
console/input interface when a program asks for input. If syscall-14 buffered
stdin behaves differently there, record the actual behavior instead of changing
to numeric input syscalls that bypass Mini-C input validation.

## Run matrix

| ID | Assembly | Input | Expected program behavior | Observed |
| --- | --- | --- | --- | --- |
| Q1 | `output/qtspim_types.asm` | None | `A`, `1.5`, each on its own line | Pending |
| Q2 | `output/qtspim_viva.asm` | `4` then newline | `10`, `21`, `51`, `17.0`, `true`, `A`; main return 51 | Pending |
| Q3 | `output/qtspim_viva_original.asm` | `4` then newline | Same behavior as Q2 | Pending |
| Q4 | Q2 with delayed branches enabled | `4` then newline | Same behavior as Q2 | Pending |
| Q5 | `output/qtspim_division.asm` | `0` then newline | Print `7`, then `[Runtime Error at Line 4, Col 11]: Division by zero` | Pending |
| Q6 | `output/qtspim_viva.asm` | `abc` then newline | Controlled malformed integer diagnostic at input call; no source print output | Pending |

Finite-float decimal spelling may differ: compare the parsed binary32 value;
other program output is exact. The main result is stored at assembly symbol
`__mc_result`; use the simulator's memory/symbol inspection if needed. After
syscall 10, `$v0` contains the syscall number, so it does not retain main's return.
Compiler exit status is not the main return value either.

The matrix is a minimum compatibility smoke check, not the entire MARS regression
suite or proof of every QtSPIM edge case. In particular, EOF delivery, long input,
nonfinite floats, and resource stress need separate evidence before claiming
those cases have been validated on QtSPIM.

## Record results

- Actual version/platform/executable path: pending.
- Machine settings, including both delay flags: pending.
- Assembly/loading errors: pending.
- Q1–Q6 console outputs and main result: pending.
- Remaining incompatibilities or additional edge tests: pending.
- Reviewer/date: pending.

A failure is useful evidence. Keep its source/input/output and fix or document
it; do not mark compatibility complete from results obtained only in MARS.

## Native SPIM evidence is separate

The user installed Ubuntu's native SPIM 8.0, and automatic tests now execute
it directly through `mini-c spim`. The independent shared target corpus passes,
including original/optimized code, both branch-delay modes, runtime errors,
subnormals/signed zero, live values/calls, and the viva fixture. Actual testing
found and fixed syscall 2 precision loss by exactly widening finite binary32
output for syscall 3. The generated files have been refreshed with that fix.

This increases confidence in SPIM-family assembly, but Q1–Q6 above remain
unverified on Windows QtSPIM. No GUI output, version, settings, or input behavior
is inferred from native SPIM 8.0. See `spim.md` for reproducible native commands.
