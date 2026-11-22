"""Source execution and original/optimized behavior comparison.

Runtime results are separate from compilation phases: the MIPS code-generation
phase remains independent from running TAC inside the application.
"""

from dataclasses import dataclass
from enum import StrEnum
import json
from typing import Callable

from mini_c.compiler_types import Diagnostic, to_data
from mini_c.pipeline import FrontEndResult, compile_optimized, compile_to_tac
from mini_c.tac_vm import ExecutionLimits, ExecutionResult, ExecutionStatus, execute_tac


@dataclass(frozen=True)
class ProgramRun:
    compilation: FrontEndResult
    execution: ExecutionResult | None
    optimized: bool

    @property
    def succeeded(self) -> bool:
        return self.execution is not None and self.execution.succeeded

    @property
    def diagnostics(self) -> tuple[Diagnostic, ...]:
        return self.execution.diagnostics if self.execution is not None else self.compilation.diagnostics

    def to_dict(self) -> dict:
        return {"succeeded": self.succeeded, "optimized": self.optimized,
                "compilation": self.compilation.to_dict(),
                "execution": self.execution.to_dict() if self.execution is not None else None}


def run_source(
    source: str, input_text: str = "", *, optimized: bool = True,
    limits: ExecutionLimits | None = None, cancelled: Callable[[], bool] | None = None,
    output: Callable[[str], None] | None = None,
) -> ProgramRun:
    compilation = compile_optimized(source) if optimized else compile_to_tac(source)
    if not compilation.succeeded:
        return ProgramRun(compilation, None, optimized)
    program = compilation.optimized_program if optimized else compilation.tac_program
    result = execute_tac(program, input_text, limits=limits, cancelled=cancelled, output=output)
    return ProgramRun(compilation, result, optimized)


class ComparisonOutcome(StrEnum):
    EQUIVALENT = "equivalent"
    DIFFERENT = "different"
    INCONCLUSIVE = "inconclusive"
    COMPILE_ERROR = "compile_error"


@dataclass(frozen=True)
class ExecutionComparison:
    compilation: FrontEndResult
    outcome: ComparisonOutcome
    original: ExecutionResult | None
    optimized: ExecutionResult | None

    @property
    def succeeded(self) -> bool:
        """Successful comparison may mean the same runtime error in both runs."""
        return self.outcome is ComparisonOutcome.EQUIVALENT

    def to_dict(self) -> dict:
        return {"outcome": self.outcome.value, "succeeded": self.succeeded,
                "original": self.original.to_dict() if self.original is not None else None,
                "optimized": self.optimized.to_dict() if self.optimized is not None else None,
                "diagnostics": to_data(self.compilation.diagnostics) if not self.compilation.succeeded else []}


def _observables(result: ExecutionResult) -> dict:
    return {"status": result.status, "stdout": result.stdout,
            "return_value": to_data(result.return_value), "input_consumed": result.input_consumed,
            "diagnostics": to_data(result.diagnostics)}


def compare_runs(source: str, input_text: str = "", *, limits: ExecutionLimits | None = None,
                 cancelled: Callable[[], bool] | None = None) -> ExecutionComparison:
    """Compare matching input/state, excluding resource counters from behavior.

    Resource-limited/cancelled execution cannot establish equivalence. The VM is
    shared, so independently expected outputs remain necessary test evidence.
    """
    compilation = compile_optimized(source)
    return compare_compilation(compilation, input_text, limits=limits, cancelled=cancelled)


def compare_compilation(compilation, input_text: str, *, limits=None, cancelled=None):
    """Compare the original and optimized TAC retained by a compilation."""
    if not compilation.succeeded:
        return ExecutionComparison(compilation, ComparisonOutcome.COMPILE_ERROR, None, None)
    original = execute_tac(compilation.tac_program, input_text, limits=limits, cancelled=cancelled)
    optimized = execute_tac(compilation.optimized_program, input_text, limits=limits, cancelled=cancelled)
    if any(result.status in {ExecutionStatus.RESOURCE_LIMIT, ExecutionStatus.CANCELLED}
           for result in (original, optimized)):
        outcome = ComparisonOutcome.INCONCLUSIVE
    else:
        outcome = (ComparisonOutcome.EQUIVALENT if _observables(original) == _observables(optimized)
                   else ComparisonOutcome.DIFFERENT)
    return ExecutionComparison(compilation, outcome, original, optimized)


def format_comparison(comparison: ExecutionComparison) -> str:
    lines = [f"Comparison: {comparison.outcome.value}"]
    for name, result in (("Original", comparison.original), ("Optimized", comparison.optimized)):
        if result is None:
            continue
        value = result.return_value.value if result.return_value is not None else None
        lines.append(f"{name}: {result.status.value}, return={value}, input lines={result.input_consumed}")
        lines.append(f"{name} stdout: {json.dumps(result.stdout)}")
        lines.extend(str(diagnostic) for diagnostic in result.diagnostics)
    return "\n".join(lines)
