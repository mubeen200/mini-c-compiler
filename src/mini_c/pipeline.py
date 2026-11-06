"""Front-end orchestration: retain successful artifacts, stop after errors."""

from dataclasses import dataclass

from mini_c.compiler_types import CompilerError, Diagnostic, Phase, PhaseResult
from mini_c.lexer import token_rows, tokenize
from mini_c.parser import parse_tokens
from mini_c.semantic import SemanticResult, analyze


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
