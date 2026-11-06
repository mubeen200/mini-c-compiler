"""Conservative spelling suggestions; never rewrite tokens or accepted syntax."""

from mini_c.compiler_types import TokenKind


KEYWORDS = frozenset(kind.value for kind in (
    TokenKind.INT, TokenKind.FLOAT, TokenKind.CHAR, TokenKind.BOOL, TokenKind.VOID,
    TokenKind.IF, TokenKind.ELSE, TokenKind.WHILE, TokenKind.FOR, TokenKind.RETURN,
    TokenKind.TRUE, TokenKind.FALSE,
))
BUILTIN_NAMES = frozenset({"print", "input"})


def _one_edit(left: str, right: str) -> bool:
    """One insertion, deletion, substitution, or adjacent transposition, O(n)."""
    if abs(len(left) - len(right)) > 1:
        return False
    if len(left) == len(right):
        different = [i for i, (a, b) in enumerate(zip(left, right)) if a != b]
        return len(different) == 1 or (
            len(different) == 2 and different[1] == different[0] + 1
            and left[different[0]] == right[different[1]]
            and left[different[1]] == right[different[0]]
        )
    shorter, longer = (left, right) if len(left) < len(right) else (right, left)
    index = next((i for i, (a, b) in enumerate(zip(shorter, longer)) if a != b), len(shorter))
    return shorter[index:] == longer[index+1:]


def spelling_hint(word: str, candidates, *, allow_short: bool = False) -> str | None:
    """Suggest only a unique close spelling; short variable names get no hint.

    Capitalization-only errors are unambiguous even for short words like If.
    Type-only positions may opt into short spellings such as 'it' for 'int'.
    """
    candidates = set(candidates)
    if word in candidates:
        return None
    lowered = word.lower()
    if lowered in candidates:
        return lowered
    if not allow_short and len(word) < 3:
        return None
    matches = [candidate for candidate in candidates if _one_edit(lowered, candidate)]
    return matches[0] if len(matches) == 1 else None
