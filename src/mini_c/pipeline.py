"""Front-end orchestration: retain successful artifacts, stop after errors."""

from dataclasses import dataclass

from mini_c.compiler_types import CompilerError, Diagnostic, Phase, PhaseResult
from mini_c.lexer import token_rows, tokenize
from mini_c.parser import parse_tokens
from mini_c.semantic import SemanticResult, analyze
from mini_c.icg_tac import generate_tac
from mini_c.tac import TACProgram
from mini_c.optimizer import OptimizationResult, optimize_tac
from mini_c.codegen_mips import MIPSArtifact, MIPSOptions, generate_mips


@dataclass(frozen=True)
class FrontEndResult:
    phases: tuple[PhaseResult, ...]
    semantic_result: SemanticResult | None = None

    @property
    def succeeded(self) -> bool:
        return self.semantic_result is not None

    @property
    def diagnostics(self) -> tuple[Diagnostic, ...]:
        return self.phases[-1].diagnostics

    def to_dict(self) -> dict:
        return {"succeeded": self.succeeded,
                "phases": [phase.to_dict() for phase in self.phases]}


def compile_frontend(source: str) -> FrontEndResult:
    """Inspect source through phase 3 only; this does not generate/execute code."""
    phases = []
    try:
        tokens = tokenize(source)
        phases.append(PhaseResult(Phase.LEXICAL, token_rows(tokens)))
        program = parse_tokens(tokens)
        # Snapshot before in-place annotations: a semantic failure must not
        # mutate the successful syntax artifact displayed by the UI.
        phases.append(PhaseResult(Phase.SYNTAX, program.to_dict()))
        semantic_result = analyze(program)
        phases.append(PhaseResult(Phase.SEMANTIC, semantic_result.to_dict()))
        return FrontEndResult(tuple(phases), semantic_result)
    except CompilerError as error:
        phases.append(PhaseResult(error.diagnostic.phase, diagnostics=(error.diagnostic,)))
        return FrontEndResult(tuple(phases))


@dataclass(frozen=True)
class TACCompilationResult(FrontEndResult):
    tac_program: TACProgram | None = None

    @property
    def succeeded(self) -> bool:
        return self.tac_program is not None


def compile_to_tac(source: str) -> TACCompilationResult:
    """Compile through phase 4; no optimization, target generation, or execution."""
    front = compile_frontend(source)
    if not front.succeeded:
        return TACCompilationResult(front.phases)
    try:
        program = generate_tac(front.semantic_result)
        phase = PhaseResult(Phase.INTERMEDIATE, {
            "program": program.to_dict(), "quadruples": program.to_quadruples(),
        })
        return TACCompilationResult(front.phases + (phase,), front.semantic_result, program)
    except CompilerError as error:
        phase = PhaseResult(Phase.INTERMEDIATE, diagnostics=(error.diagnostic,))
        return TACCompilationResult(front.phases + (phase,), front.semantic_result)


@dataclass(frozen=True)
class OptimizationCompilationResult(TACCompilationResult):
    optimization_result: OptimizationResult | None = None

    @property
    def succeeded(self) -> bool:
        return self.optimization_result is not None

    @property
    def optimized_program(self) -> TACProgram | None:
        return self.optimization_result.optimized if self.optimization_result is not None else None


def compile_optimized(source: str) -> OptimizationCompilationResult:
    """Compile through phase 5, retaining original TAC for later equivalence tests."""
    compilation = compile_to_tac(source)
    if not compilation.succeeded:
        return OptimizationCompilationResult(compilation.phases, compilation.semantic_result)
    try:
        result = optimize_tac(compilation.tac_program)
        phase = PhaseResult(Phase.OPTIMIZATION, result.to_dict())
        return OptimizationCompilationResult(compilation.phases + (phase,), compilation.semantic_result,
                                             compilation.tac_program, result)
    except CompilerError as error:
        phase = PhaseResult(Phase.OPTIMIZATION, diagnostics=(error.diagnostic,))
        return OptimizationCompilationResult(compilation.phases + (phase,), compilation.semantic_result,
                                             compilation.tac_program)


@dataclass(frozen=True)
class MIPSCompilationResult(OptimizationCompilationResult):
    mips_artifact: MIPSArtifact | None = None

    @property
    def succeeded(self) -> bool:
        return self.mips_artifact is not None


def compile_mips(source: str, *, options: MIPSOptions | None = None) -> MIPSCompilationResult:
    """Compile all six phases; execution remains a separate operation."""
    compilation = compile_optimized(source)
    if not compilation.succeeded:
        return MIPSCompilationResult(compilation.phases, compilation.semantic_result,
                                     compilation.tac_program, compilation.optimization_result)
    try:
        artifact = generate_mips(compilation.optimized_program, options=options)
        phase = PhaseResult(Phase.CODE_GENERATION, artifact.to_dict())
        return MIPSCompilationResult(compilation.phases + (phase,), compilation.semantic_result,
                                     compilation.tac_program, compilation.optimization_result, artifact)
    except CompilerError as error:
        phase = PhaseResult(Phase.CODE_GENERATION, diagnostics=(error.diagnostic,))
        return MIPSCompilationResult(compilation.phases + (phase,), compilation.semantic_result,
                                     compilation.tac_program, compilation.optimization_result)
