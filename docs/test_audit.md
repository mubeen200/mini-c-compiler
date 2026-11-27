# Compiler and Dashboard Test Audit — 2026-11-07

## Result

**538 passed, 19 skipped, 0 failures, 0 errors** out of 557 methods, in 71.75 seconds.

The final combined pytest run enabled the real Streamlit interface tests and native SPIM 8.0 execution. The 19 skipped methods require MARS; Java and a MARS JAR were not available in this environment. These skips do not establish current MARS compatibility.

The test environment used Python 3.12.3, Streamlit 1.51.0, pytest 8.3.5, and the dependency versions constrained by `requirements-tested.txt`. Dependencies and SPIM were installed/extracted under `/tmp`; system Python and system simulator packages were not changed. `pip check` found no broken requirements.

The final run used a temporary copy of the working checkout to avoid import delays from the Windows-mounted filesystem. All 113 copied project files, including the uncommitted fix and regression test, were verified byte for byte before testing and checked against SHA-256 hashes afterward. The results apply to that exact source snapshot, not a different Git revision.

## Historical exporter regression

This section describes the exporter at the time of the audit. The current
project exports compilation artifacts directly from the dashboard.

The viva exporter used `Path.read_text()`, which normalizes physical CRLF/CR newlines to LF. On a Windows-style checkout, the exported `program.c` differed from its original file, and the verification hash described normalized text. Runtime input was normalized in the same way.

`scripts/export_viva.py` now reads source and input as bytes, decodes without newline translation for compilation/execution, hashes the original bytes, and preserves them in the output bundle.

`tests/integration/test_viva_export.py` verifies:

- The repository fixture's exported source and input match their original bytes.
- Both recorded SHA-256 hashes match the original files.
- LF, CRLF, and mixed CR/LF/CRLF files survive export unchanged.
- Individual exported files and the ZIP contain identical source/input bytes.
- Original and optimized executions still match independently specified results.

All three exporter test methods pass, including the new newline-style regression. No language syntax, numeric semantics, compiler phase algorithms, or dashboard layout was changed.

## Results by area

Each test method is counted once in this table. Some methods also contain multiple subcases or generated programs.

| Area | Passed | What was checked |
| --- | ---: | --- |
| Phase 1: lexer and CLI | 44 | Tokens, literals, comments, longest match, source positions, errors, exports |
| Phase 2: parser and CLI | 54 | Grammar, precedence, ASTs, delimiters, recursion/depth guards, JSON/tree export |
| Phase 3: semantics and front-end integration | 67 | Scopes, declarations, type rules, calls, returns, arrays, retained phase artifacts |
| Phase 4: TAC generation and CLI | 56 | Lowering order, typed conversions, calls, branches, storage metadata, IR validation |
| Phase 5: optimizer and CLI | 50 | Rules, constant propagation, liveness, traps/side effects, fixed points, provenance |
| Phase 6: target unit/CLI tests and native SPIM | 62 | Assembly, frame layouts, delay slots, simulator handling, actual target behavior |
| VM, execution CLI, and execution corpus | 94 | Expected outputs, equivalence, recursion, input, resource limits, runtime errors |
| Dashboard state, launcher, and real Streamlit interactions | 54 | Session isolation, worker behavior, cancellation, phase views, settings, exports |
| Shared foundation | 29 | Spans, types, structures, symbols, serialization, storage contracts |
| Diagnostic hints | 23 | Keyword/built-in suggestions and unchanged accepted syntax |
| Viva acceptance and export | 5 | Independent outcomes, input boundaries, byte-exact bundles and hashes |
| **Total passed** | **538** | |
| MARS target methods | **19 skipped** | Missing external Java/MARS setup |

The native SPIM corpus runs both TAC versions and checks independently expected results. Coverage includes recursive local arrays, many live arguments, mutual recursion, globals, evaluation order, short-circuit logic, zero initialization, integer overflow/division/remainder, binary32 float boundaries and special values, signed zero, malformed/range/EOF input, bounds checks, large frames, branch-delay modes, and resource failures.

The 23 real Streamlit AppTest methods pass. They exercise all six phase displays, source/input changes, examples, runs, comparisons, diagnostics, cancellation, artifact selection, stale-result removal, limits, and session isolation. They do not constitute a visual browser review or real file-picker/download interaction.

An additional deterministic probe applied 750 malformed-source mutations using seed `20261107` and passed each through `compile_mips`. None leaked a host exception; 16 remained valid and compiled through all six phases. These probes are supplemental evidence, not 750 additional test methods.

## Timeout investigation

The original mounted-workspace unittest run took 391.68 seconds and reported two 10-second subprocess timeouts in subcases of `ParserCLITests.test_extreme_nesting_cannot_leak_tracebacks_in_either_export`. It had no assertion failures. Streamlit was absent from that interpreter, so that run skipped 42 methods.

The earlier semantic CLI timeout passed its targeted 18-method integration run and the mounted-workspace run. All parser and semantic CLI tests, including the extreme-nesting subcases, passed in the final verified-copy run. Existing timeout limits were unchanged. The failures did not reproduce there; mounted-filesystem/import latency under concurrent dependency setup remains the suspected cause rather than a demonstrated compiler defect.

## Automated tests still unexecuted

The final run skips only these MARS-dependent groups:

- `tests/e2e/test_mips_execution.py`: all 18 `MARSExecutionTests` methods.
- `tests/e2e/test_acceptance.py`: `VivaMARSAcceptanceTests.test_viva_target_matches_independent_fixture_with_delay_modes`.

The 18-method group covers demonstrations; arrays/loops; bounds-before-input behavior; char/bool arrays; branch-delay modes; division/remainder/negative-zero failures; dynamic float specials/truth; float operations/conversions; integer boundaries; float rounding/subnormals/comparisons; global side effects; invalid input/range/EOF; large frames/buffers; many live arguments; scalar returns/mutual recursion; recursive arrays; short-circuit/newline behavior; and target limits.

MARS requires Java and the real JAR configured through `MARS_JAR`. Passing native SPIM results do not replace these tests.

## Manual checks still outstanding

These are separate from skipped automated tests and do not currently identify a confirmed product bug:

1. **Windows QtSPIM:** record its version/settings and execute the Q1–Q6 matrix in [qtspim_validation.md](qtspim_validation.md), including branch modes, input, and runtime diagnostics.
2. **Browser upload:** use the actual file picker to upload `examples/viva_demo.c`, compile it, and run with input `4`.
3. **Browser artifact download:** download `program.asm` and inspect the saved file.
4. **Browser ZIP download:** download the compilation ZIP and verify its saved contents.

The existing [acceptance checklist](acceptance_checklist.md) contains the manual procedure and presentation sign-off record. Automated byte checks and AppTest behavior do not substitute for these browser/GUI actions.

## Commands

With the project UI/development dependencies, native SPIM, Java, and MARS installed/configured, run the complete suite from the repository root:

```bash
export MARS_JAR=/absolute/path/to/Mars4_5.jar
python -m pytest -q -ra
```

`SPIM_EXECUTABLE` can select a simulator outside PATH. For a slow mounted workspace, an isolated byte-identical copy on the Linux filesystem avoids testing import speed rather than compiler behavior.

The exact final audit command was run from `/tmp/mini-c-audit-checkout`:

```bash
PYTHONPATH=src \
SPIM_EXECUTABLE=/tmp/mini-c-audit-simulators/spim \
/tmp/mini-c-audit-venv/bin/python -m pytest -q -ra \
    -o cache_dir=/tmp/mini-c-audit-pytest-cache \
    --junitxml=/tmp/mini-c-audit-full.xml
```
