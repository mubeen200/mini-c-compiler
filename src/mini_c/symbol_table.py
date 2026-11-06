"""Scoped name resolution with persistent scope records for the dashboard."""

from contextlib import contextmanager
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Iterator

from mini_c.compiler_types import (
    CompilerError, DataType, Diagnostic, Phase, SourceSpan,
)


class SymbolCategory(StrEnum):
    VARIABLE = "Var"
    ARRAY = "Array"
    FUNCTION = "Func"


class ScopeKind(StrEnum):
    GLOBAL = "global"
    FUNCTION = "function"
    BLOCK = "block"


@dataclass(frozen=True)
class Symbol:
    symbol_id: str
    name: str
    data_type: DataType
    category: SymbolCategory
    scope_id: int
    scope_level: int
    declaration: SourceSpan
    memory_offset: int | None
    size: int
    array_size: int | None = None
    parameter_types: tuple[DataType, ...] = ()
    is_parameter: bool = False

    def to_row(self) -> dict:
        return {
            "symbol_id": self.symbol_id,
            "identifier_name": self.name,
            "data_type": self.data_type.value,
            "category": self.category.value,
            "scope_id": self.scope_id,
            "scope_level": self.scope_level,
            "memory_offset": self.memory_offset,
            "size": self.size,
            "line_declared": self.declaration.start.line,
            "array_size": self.array_size,
            "parameter_types": [item.value for item in self.parameter_types],
            "is_parameter": self.is_parameter,
        }


@dataclass
class Scope:
    scope_id: int
    kind: ScopeKind
    parent_id: int | None
    level: int
    storage_owner: int
    symbols: dict[str, Symbol] = field(default_factory=dict)


class SymbolTable:
    """Offsets are logical byte slots within a global/function storage region.

    Final stack offsets, saved registers, parameters, and spills are assigned by
    the MIPS backend. Semantic logical offsets are never machine addresses.
    """

    def __init__(self) -> None:
        self.scopes = [Scope(0, ScopeKind.GLOBAL, None, 0, 0)]
        self.current_scope_id = 0
        self._offsets = {0: 0}
        self._local_sizes = {0: 0}
        self._symbols: list[Symbol] = []

    @property
    def current_scope(self) -> Scope:
        return self.scopes[self.current_scope_id]

    @property
    def symbols(self) -> tuple[Symbol, ...]:
        """Read-only declaration sequence for the back-end handoff."""
        return tuple(self._symbols)

    def enter_scope(self, kind: ScopeKind = ScopeKind.BLOCK) -> Scope:
        parent = self.current_scope
        if kind is ScopeKind.GLOBAL:
            raise ValueError("Only the root may be global")
        if kind is ScopeKind.FUNCTION and parent.kind is not ScopeKind.GLOBAL:
            raise ValueError("Functions must be declared at global scope")
        scope_id = len(self.scopes)
        owner = scope_id if kind is ScopeKind.FUNCTION else parent.storage_owner
        scope = Scope(scope_id, kind, parent.scope_id, parent.level + 1, owner)
        self.scopes.append(scope)
        self.current_scope_id = scope_id
        self._offsets.setdefault(owner, 0)
        self._local_sizes.setdefault(owner, 0)
        return scope

    def leave_scope(self) -> None:
        parent = self.current_scope.parent_id
        if parent is None:
            raise ValueError("Cannot leave the global scope")
        self.current_scope_id = parent

    @contextmanager
    def scope(self, kind: ScopeKind = ScopeKind.BLOCK) -> Iterator[Scope]:
        parent_id = self.current_scope_id
        scope = self.enter_scope(kind)
        try:
            yield scope
        finally:
            self.current_scope_id = parent_id

    def resolve(self, name: str) -> Symbol | None:
        scope = self.current_scope
        while True:
            if name in scope.symbols:
                return scope.symbols[name]
            if scope.parent_id is None:
                return None
            scope = self.scopes[scope.parent_id]

    def declare(
        self,
        name: str,
        data_type: DataType,
        span: SourceSpan,
        *,
        category: SymbolCategory = SymbolCategory.VARIABLE,
        array_size: int | None = None,
        parameter_types: tuple[DataType, ...] = (),
        is_parameter: bool = False,
    ) -> Symbol:
        scope = self.current_scope

        def reject(message: str) -> None:
            raise CompilerError(Diagnostic(Phase.SEMANTIC, message, span))

        if name in {"print", "input"}:
            reject(f"'{name}' is reserved for a built-in function")
        if name in scope.symbols:
            reject(f"Redeclaration of '{name}' in the same scope")
        if category is SymbolCategory.FUNCTION:
            if scope.kind is not ScopeKind.GLOBAL or is_parameter or array_size is not None:
                reject("Functions must be global and cannot be arrays or parameters")
            if DataType.VOID in parameter_types:
                reject("Function parameters cannot have type void")
            size = 0
            offset = None
        else:
            if data_type is DataType.VOID:
                reject("Variables and parameters cannot have type void")
            if parameter_types:
                reject("Only functions have parameter signatures")
            if is_parameter and (
                category is not SymbolCategory.VARIABLE
                or scope.kind is not ScopeKind.FUNCTION
            ):
                reject("Parameters must be scalars in the function scope")
            if category is SymbolCategory.ARRAY:
                if type(array_size) is not int or not 1 <= array_size <= 1024:
                    reject("Array size must be an integer between 1 and 1024")
            elif array_size is not None:
                reject("Only arrays have an array size")
            size = data_type.size * (array_size if array_size is not None else 1)
            owner = scope.storage_owner
            if owner != 0 and not is_parameter and self._local_sizes[owner] + size > 65536:
                reject("Declared local storage exceeds 64 KiB for this function")
            offset = self._offsets[owner]
            self._offsets[owner] += size
            if not is_parameter:
                self._local_sizes[owner] += size
        symbol = Symbol(
            symbol_id=f"s{len(self._symbols)}", name=name, data_type=data_type,
            category=category, scope_id=scope.scope_id, scope_level=scope.level,
            declaration=span, memory_offset=offset, size=size,
            array_size=array_size, parameter_types=parameter_types,
            is_parameter=is_parameter,
        )
        scope.symbols[name] = symbol
        self._symbols.append(symbol)
        return symbol

    def dump(self) -> list[dict]:
        """Include closed scopes in declaration order, preserving stable IDs."""
        return [symbol.to_row() for symbol in self._symbols]
