# Test Map and Current Evidence

## Executable foundation, lexer, and parser suites

Run `PYTHONPATH=src python3 -m unittest discover -s tests -v` from the root.
The same `unittest.TestCase` tests are compatible with `python -m pytest` once
the development dependency is installed. No separate reduced fallback suite
is used. Current suite: 125 tests (29 foundation, 34 lexer unit, 10 lexer CLI,
39 parser unit, 13 parser CLI),
including conversion matrices, invalid declarations, numeric sign combinations,
operand errors, scanner boundary cases, and process-level diagnostic checks.

`unit/test_foundation.py` covers source spans, error formatting, token table
contracts, phase-result state, type conversion rules, numeric boundaries, AST
JSON/tree export, nested scope resolution, storage accounting, and typed TAC
shapes. `unit/test_lexer.py` covers tokenization, numeric/character values,
longest match, malformed input, exact spans, newline/comment/directive handling,
and exports. Seeded stress cases exercise termination and whitespace/comment
invariance. `integration/test_lexer_cli.py` checks saved independent token and
error fixtures, stdout/stderr, exit codes, file/stdin input, and input failures.
`unit/test_parser.py` asserts tree shapes, grammar categories, binding rules,
spans, invalid syntax, and resource bounds. `integration/test_parser_cli.py`
checks hand-authored AST/tree/error fixtures, source/CLI integration, and
export behavior near resource limits. Semantic AST traversal, execution, and
UI behavior remain pending.

## Feature-to-suite map

Later-phase suite names below are coverage obligations, not existing test files.
Detailed scenarios and acceptance gates live in `TEST_PLAN.md`.

| Requirement | Planned suites | Current status |
| --- | --- | --- |
| Types, literals, escapes, numeric limits | lexer, semantic, VM, MIPS | Numeric/type primitives and lexical literals tested; semantic/runtime checks pending |
| Identifiers, comments, directives, positions | lexer | Scanner and source-position tests pass |
| All operators and longest match | lexer, parser | Scanning, maximal munch, precedence, and operator tree-shape tests pass |
| Precedence, associativity, nearest else | parser | Parser structure/binding tests pass |
| Globals, scalars, fixed 1D arrays | semantic, TAC, VM, MIPS | Symbol/storage primitives tested; phases pending |
| Scopes, shadowing, duplicates, reserved names | semantic | Symbol-table behavior tested; traversal pending |
| Assignment, compound assignment, pre/post effects | semantic, TAC, VM, optimizer, MIPS | Contracts defined; execution tests pending |
| If/else-if/else, while, for, return | parser, semantic, TAC, VM, MIPS | Grammar and node export tested; semantic/runtime checks pending |
| Signatures, forward calls, recursion, main | semantic, VM, MIPS | Symbol signatures tested; phase behavior pending |
| Widening, l-values, return-path checks | semantic | Conversion matrix tested; AST checks pending |
| Input/output, invalid input, EOF | VM, MIPS, end-to-end | Pending |
| Zero initialization and bounds checks | semantic, TAC, VM, MIPS | Limits tested; initialization/bounds execution pending |
| Folding, propagation, algebra, dead code | optimizer, integration | Pending |
| Frame layout, register pressure, float operations | MIPS, simulator | Pending |
| All artifact tables, AST, logs, assembly | phase exports, integration, UI | Foundation exports tested; full artifacts pending |
| Excluded syntax and invalid source diagnostics | lexer, parser, semantic | Lexical/syntax rejection fixtures pass; semantic rejection pending |
| Runtime safety and execution limits | VM, MIPS, UI | Pending |
| Phase transitions and original/optimized equivalence | integration, end-to-end | Pending |
| Dashboard loading, views, exports, stale state | UI | Pending |

Keep valid/invalid fixtures minimal and name them after the behavior they prove.
Add expected results independent of the compiler implementation. Simulator
fixtures must record input, expected output, simulator version/settings, and
whether float comparison uses numeric tolerance. Do not classify a skipped
simulator or unavailable dependency as a passing check.
