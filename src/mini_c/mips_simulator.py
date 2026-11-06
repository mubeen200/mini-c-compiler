"""Optional real MARS/SPIM execution; simulators are supplied by the caller.

The report trailer is emitted only for this harness. Ordinary assembly exports
have no instrumentation in their output. Simulator limits are target-specific
and must never be interpreted as successful program completion.
"""

from dataclasses import dataclass, replace
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from mini_c.codegen_mips import MIPSArtifact, MIPSOptions, generate_mips
from mini_c.compiler_types import SourceSpan, to_data
from mini_c.tac import TACProgram


@dataclass(frozen=True)
class SimulatorResult:
    status: str
    stdout: str
    return_value: int | None = None
    input_consumed: int | None = None
    diagnostic: str | None = None
    span: SourceSpan | None = None
    simulator_stderr: str = ""

    @property
    def succeeded(self):
        return self.status == "completed"

    def to_dict(self):
        return to_data(self)


# Retain the original public name for users of the MARS-only API.
MARSResult = SimulatorResult


def _decode_report(stdout: str, stderr: str, artifact: MIPSArtifact) -> MARSResult:
    match = re.search(r"\x1eMINIC_REPORT (-?\d+) (\d+) (\d+) (-?\d+)\n\Z", stdout)
    if match is None:
        return MARSResult("inconclusive", stdout, diagnostic="Simulator stopped without a completion report",
                          simulator_stderr=stderr)
    value, status, consumed, index = map(int, match.groups())
    output = stdout[:match.start()]
    if status == 0:
        return MARSResult("completed", output, value, consumed, simulator_stderr=stderr)
    if status not in range(1, 9):
        return MARSResult("simulator_error", output, diagnostic="Invalid target runtime status",
                          simulator_stderr=stderr)
    # The fatal runtime diagnostic is the final line; preceding source output
    # is retained byte for byte (including character prints containing LF).
    boundary = output.rfind("[Runtime Error at Line ")
    diagnostic = output[boundary:].removesuffix("\n") if boundary >= 0 else "Missing target diagnostic"
    output = output[:boundary] if boundary >= 0 else output
    source = next((row.span for row in artifact.source_map if row.tac_index == index), None)
    return MARSResult("resource_limit" if status in {6, 8} else "runtime_error", output,
                      input_consumed=consumed, diagnostic=diagnostic, span=source, simulator_stderr=stderr)


def run_mars(
    program: TACProgram, input_text: str = "", *, jar_path: str | Path | None = None,
    java: str = "java", delayed_branches: bool = True, max_steps: int = 2_000_000,
    timeout: float = 15, options: MIPSOptions | None = None,
) -> MARSResult:
    """Run with buffered stdin, isolated assembly/preferences, and finite limits.

    MARS_JAR supplies the default JAR location. No JAR is downloaded or vendored.
    Pseudo instructions must remain enabled; finite binary32 output is widened
    exactly for syscall 3 and may differ textually from the VM's Python printer.
    """
    if type(max_steps) is not int or max_steps <= 0 or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Simulator step limit and timeout must be positive")
    jar = Path(jar_path or os.environ.get("MARS_JAR", ""))
    if not jar.is_file():
        return MARSResult("unavailable", "", diagnostic="Set MARS_JAR or pass jar_path to an existing MARS JAR")
    artifact = generate_mips(program, options=replace(options or MIPSOptions(), report=True))
    with tempfile.TemporaryDirectory(prefix="mini-c-mars-") as directory:
        assembly = Path(directory) / "program.asm"
        assembly.write_text(artifact.assembly, encoding="utf-8")
        command = [java, "-Djava.awt.headless=true", f"-Djava.util.prefs.userRoot={directory}/prefs",
                   "-jar", str(jar.resolve()), "nc", "me", "sm", "ae2", "se3"]
        if delayed_branches:
            command.append("db")
        command.extend([str(max_steps), str(assembly)])
        try:
            execution = subprocess.run(command, input=input_text, text=True, encoding="utf-8",
                                       capture_output=True, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            return MARSResult("resource_limit", "", diagnostic="MARS exceeded wall-clock timeout")
        except OSError as error:
            return MARSResult("unavailable", "", diagnostic=f"Cannot start MARS: {error}")
    if execution.returncode != 0:
        return MARSResult("simulator_error", execution.stdout,
                          diagnostic=f"MARS exited with status {execution.returncode}",
                          simulator_stderr=execution.stderr)
    return _decode_report(execution.stdout, execution.stderr, artifact)


_SPIM_BANNER = re.compile(
    r"\ASPIM Version [^\n]+\nCopyright [^\n]+\nAll Rights Reserved\.\n"
    r"See the file README for a full copyright notice\.\nLoaded: [^\n]+\n"
)


def run_spim(
    program: TACProgram, input_text: str = "", *, executable: str | None = None,
    delayed_branches: bool = True, timeout: float = 15,
    options: MIPSOptions | None = None,
) -> SimulatorResult:
    """Run native command-line SPIM with extended assembly and no load delays.

    SPIM_EXECUTABLE overrides the default 'spim' executable. Only the known
    startup banner is stripped. SPIM lacks MARS's instruction-count option;
    wall-clock timeout and generated runtime checks bound external execution.
    This does not launch or validate the QtSPIM GUI.
    """
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Simulator timeout must be positive and finite")
    binary = executable or os.environ.get("SPIM_EXECUTABLE") or "spim"
    binary = shutil.which(binary)
    if binary is None:
        return SimulatorResult("unavailable", "", diagnostic="Install command-line SPIM or set SPIM_EXECUTABLE")
    artifact = generate_mips(program, options=replace(options or MIPSOptions(), report=True))
    with tempfile.TemporaryDirectory(prefix="mini-c-spim-") as directory:
        assembly = Path(directory) / "program.asm"
        assembly.write_text(artifact.assembly, encoding="utf-8")
        command = [binary, "-asm", "-quiet"]
        if delayed_branches:
            command.append("-delayed_branches")
        command.extend(["-file", str(assembly)])
        try:
            execution = subprocess.run(command, input=input_text, text=True, encoding="utf-8",
                                       capture_output=True, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            return SimulatorResult("resource_limit", "", diagnostic="SPIM exceeded wall-clock timeout")
        except OSError as error:
            return SimulatorResult("unavailable", "", diagnostic=f"Cannot start SPIM: {error}")
    banner = _SPIM_BANNER.match(execution.stdout)
    output = execution.stdout[banner.end():] if banner else execution.stdout
    if execution.returncode != 0 or banner is None or execution.stderr.strip():
        return SimulatorResult("simulator_error", output,
                               diagnostic=f"SPIM startup/assembly failed (exit {execution.returncode})",
                               simulator_stderr=execution.stderr)
    result = _decode_report(output, execution.stderr, artifact)
    if result.status == "inconclusive":
        return replace(result, status="simulator_error", diagnostic="SPIM stopped without a completion report")
    return result
