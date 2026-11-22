import { useMemo, useState } from 'react';
import { Braces, Code2, Cpu, Eye, GitBranch, Layers, List, PanelRight, Split, Table2 } from 'lucide-react';
import { AstOutline, astTree } from './AstView.jsx';
import { ArtifactLink, Button, CodeBlock, CopyButton, Disclosure, Empty, Notice, PageHeading, Panel, Pill,
    Search, Segments, Stat, Table } from './ui.jsx';
import { artifactUrl, useArtifact } from './workspace.js';

const categories = [
    ['keyword', 'Keyword', 'blue'], ['identifier', 'Identifier', 'green'], ['literal', 'Literal', 'amber'],
    ['operator', 'Operator', 'violet'], ['punctuation', 'Punctuation', 'neutral'], ['boundary', 'Boundary', 'neutral'],
];
const keywords = new Set(['INT', 'FLOAT', 'CHAR', 'BOOL', 'VOID', 'IF', 'ELSE', 'WHILE', 'FOR', 'RETURN']);
const punctuation = new Set(['LEFT_PAREN', 'RIGHT_PAREN', 'LEFT_BRACE', 'RIGHT_BRACE', 'LEFT_BRACKET', 'RIGHT_BRACKET', 'SEMICOLON', 'COMMA']);
const tokenClass = type => type === 'EOF' ? 'boundary' : type === 'IDENTIFIER' ? 'identifier' :
    type.endsWith('_LITERAL') || ['TRUE', 'FALSE'].includes(type) ? 'literal' :
        keywords.has(type) ? 'keyword' : punctuation.has(type) ? 'punctuation' : 'operator';
const valueText = value => value == null ? '—' : typeof value === 'object' ? value.float_special ?? JSON.stringify(value) : String(value);

export function TokenChips({ tokens, labelled = false }) {
    return <div className="token-chips">{tokens.map((token, index) =>
        <span key={index} className={`token ${tokenClass(token.token_type)}`} title={`${token.token_type} (${token.line}:${token.column})`}>
            {labelled && token.token_type + ': '}{token.lexeme || 'EOF'}
        </span>)}</div>;
}

export function TokensView({ tokens, build, jump }) {
    const [mode, setMode] = useState('visual');
    const [filter, setFilter] = useState('');
    const [category, setCategory] = useState('all');
    const [page, setPage] = useState(1);
    const [selected, setSelected] = useState(null);
    const all = useMemo(() => tokens.map((token, index) => ({ ...token, index: index + 1, category: tokenClass(token.token_type) })), [tokens]);
    const counts = useMemo(() => all.reduce((result, token) => {
        result[token.category] = (result[token.category] ?? 0) + 1;
        return result;
    }, {}), [all]);
    const query = filter.trim().toLowerCase();
    const filtered = all.filter(token => (category === 'all' || token.category === category) &&
        `${token.token_type} ${token.lexeme}`.toLowerCase().includes(query));
    const rows = new Map();
    if (mode === 'visual') {
        for (const token of filtered) {
            if (!rows.has(token.line)) rows.set(token.line, []);
            rows.get(token.line).push(token);
        }
    }
    const selectedToken = filtered.find(token => token.index === selected);
    const pages = Math.ceil(filtered.length / 24);
    const visible = filtered.slice((page - 1) * 24, page * 24);
    return <div className="stack">
        <PageHeading title="Tokens" description="Inspect how the lexer reads the source, one token at a time.">
            <Search label="Filter tokens by name or type" value={filter} onChange={value => { setFilter(value); setPage(1); }} />
            <Segments value={mode} onChange={setMode} label="Token view" options={ [['visual', 'Visual', Eye], ['table', 'Table', Table2]] } />
            <ArtifactLink build={build} name="tokens.csv">Export CSV</ArtifactLink>
        </PageHeading>
        <div className="detail-strip">
            <div className="inline token-categories" aria-label="Filter by token category">
                <Button aria-pressed={category === 'all'} onClick={() => { setCategory('all'); setPage(1); }}>All tokens</Button>
                {categories.filter(([id]) => counts[id]).map(([id, label, tone]) => (
                    <button type="button" key={id} className={`category-button ${tone} ${category === id ? 'active' : ''}`}
                        aria-pressed={category === id} onClick={() => { setCategory(category === id ? 'all' : id); setPage(1); }}>
                        {label} <code>{counts[id]}</code>
                    </button>
                ))}
            </div>
            <code>{filtered.length} of {all.length} tokens</code>
        </div>
        {mode === 'visual' ? <div className="split inspector-split">
            <Panel title="Lexical stream" icon={Code2} actions={<CopyButton label="Copy tokens" text={filtered.map(token => token.lexeme || 'EOF').join(' ')} />}>
                {filtered.length ? <div className="token-stream">{[...rows].map(([line, lineTokens]) =>
                    <div key={line} className="token-line"><button type="button" className="line-number" onClick={() => jump(line)} aria-label={`Go to line ${line}`}>{line}</button>
                        <div className="token-chips">{lineTokens.map(token => <button type="button" key={token.index}
                            aria-pressed={token.index === selected} onClick={() => setSelected(token.index)}
                            className={`token ${token.category}`} title={`${token.token_type}, line ${token.line}, column ${token.column}`}>
                            {token.lexeme || 'EOF'}</button>)}</div>
                    </div>)}</div> : <Empty>No tokens match the filters.</Empty>}
            </Panel>
            <Panel title="Token inspector" icon={Layers}>
                {selectedToken ? <div className="panel-body stack">
                    <div className="well"><Pill tone="blue">{selectedToken.token_type}</Pill><h3><code>{selectedToken.lexeme || 'EOF'}</code></h3></div>
                    <dl className="info-list">
                        <div><dt>Location</dt><dd>{selectedToken.line}:{selectedToken.column}</dd></div>
                        <div><dt>Literal value</dt><dd>{valueText(selectedToken.literal_value)}</dd></div>
                        <div><dt>UTF-8 length</dt><dd>{new TextEncoder().encode(selectedToken.lexeme).length} bytes</dd></div>
                    </dl>
                    <Button icon={Code2} onClick={() => jump(selectedToken.line)}>Focus in source</Button>
                </div> : <Empty>Select a token to inspect it.</Empty>}
            </Panel>
        </div> : <Panel>
            <Table label="Token table" headings={['#', 'Type', 'Lexeme', 'Literal value', 'Line', 'Column', 'Bytes']}>
                {visible.map(token => <tr key={token.index}>
                    <td>{token.index}</td><td><span className={`token ${token.category}`}>{token.token_type}</span></td>
                    <td><code>{token.lexeme || 'EOF'}</code></td><td><code>{valueText(token.literal_value)}</code></td>
                    <td><button className="text-button" type="button" onClick={() => jump(token.line)}>{token.line}</button></td>
                    <td>{token.column}</td><td>{new TextEncoder().encode(token.lexeme).length}</td>
                </tr>)}
            </Table>
            {!visible.length && <Empty>No tokens match the filters.</Empty>}
            <div className="panel-footer"><span>{visible.length ? `Showing ${(page - 1) * 24 + 1}–${(page - 1) * 24 + visible.length} of ${filtered.length}` : '0 matching tokens'}</span>
                {pages > 1 && <div className="inline">
                    <Button onClick={() => setPage(page - 1)} disabled={page === 1}>Previous</Button>
                    <code>{page} / {pages}</code><Button onClick={() => setPage(page + 1)} disabled={page === pages}>Next</Button>
                </div>}
            </div>
        </Panel>}
    </div>;
}

export function SymbolTable({ rows, jump }) {
    return <Table label="Symbol bindings" headings={['Name', 'Kind', 'Type signature', 'Scope', 'Line', 'Logical offset']}>
        {rows.map(symbol => <tr key={symbol.symbol_id}>
            <td><code className="accent">{symbol.identifier_name}</code></td>
            <td><Pill tone={symbol.is_parameter ? 'violet' : symbol.category === 'Func' ? 'blue' : 'green'}>
                {symbol.is_parameter ? 'parameter' : { Func: 'function', Var: 'variable', Array: 'array' }[symbol.category]}</Pill></td>
            <td><code>{symbol.category === 'Func' ? `(${symbol.parameter_types.join(', ')}) → ` : ''}{symbol.data_type}
                {symbol.array_size ? `[${symbol.array_size}]` : ''}</code></td>
            <td><code>{symbol.scope_id === 0 ? 'Global' : `Scope ${symbol.scope_id}`}</code></td>
            <td><button className="text-button" type="button" onClick={() => jump(symbol.line_declared)}>{symbol.line_declared}</button></td>
            <td><code>{symbol.memory_offset ?? '—'}</code></td>
        </tr>)}
    </Table>;
}

export function SemanticsView({ artifact, build, jump }) {
    const [query, setQuery] = useState('');
    const [scope, setScope] = useState('all');
    const symbols = new Map(artifact.symbols.map(symbol => [symbol.symbol_id, symbol]));
    const filtered = artifact.symbols.filter(symbol => (scope === 'all' || symbol.scope_id === scope) &&
        `${symbol.identifier_name} ${symbol.data_type} ${symbol.category}`.toLowerCase().includes(query.trim().toLowerCase()));
    const functionCount = artifact.symbols.filter(symbol => symbol.category === 'Func').length;
    const tree = useMemo(() => astTree(artifact.ast), [artifact.ast]);
    return <div className="stack">
        <PageHeading title="Semantic analysis" description="Inspect name resolution, types, and lexical scopes.">
            <Pill tone="green">Verification passed</Pill>
            <ArtifactLink build={build} name="symbols.json">Export symbols</ArtifactLink>
        </PageHeading>
        <div className="stats-row"><Stat label="Functions">{functionCount}</Stat>
            <Stat label="Bindings">{artifact.symbols.length - functionCount}</Stat><Stat label="Lexical scopes">{build.scopes.length}</Stat></div>
        <div className="split inspector-split">
            <Panel title="Symbol table & bindings" icon={Table2}
                actions={<Search label="Filter symbols" value={query} onChange={setQuery} />}>
                <SymbolTable rows={filtered} jump={jump} />
                {!filtered.length && <Empty>No symbols match the filters.</Empty>}
            </Panel>
            <Panel title="Lexical scopes" icon={GitBranch}>
                <div className="panel-body stack">
                    <Button aria-pressed={scope === 'all'} onClick={() => setScope('all')}>All scopes</Button>
                    <div className="scope-list">{build.scopes.map(item =>
                        <button type="button" key={item.id} aria-pressed={scope === item.id}
                            style={{ '--scope-depth': Math.min(item.depth, 4) }} onClick={() => setScope(item.id)}>
                            <span><strong>{item.kind === 'global' ? 'Global scope' : `${item.kind} scope ${item.id}`}</strong>
                                <Pill>Depth {item.depth}</Pill></span>
                            <code>{item.symbols.map(id => symbols.get(id)?.identifier_name).join(', ') || 'No bindings'}</code>
                        </button>)}</div>
                </div>
            </Panel>
        </div>
        <Disclosure title="Annotated syntax tree">
            <AstOutline tree={tree} depth={4} onSelect={item => jump(item.node.span.start.line)} />
        </Disclosure>
        <Disclosure title="Annotated AST JSON" meta={<ArtifactLink build={build} name="annotated_ast.json">Export JSON</ArtifactLink>}>
            <pre className="json-preview">{JSON.stringify(artifact.ast, null, 2)}</pre>
        </Disclosure>
    </div>;
}

export function ArtifactCode({ build, name, focusInstruction, ...props }) {
    const content = useArtifact(artifactUrl(build, name));
    if (!content) return <Empty pending>Loading listing…</Empty>;
    if (content.error) return <Notice>{content.error}</Notice>;
    const focus = focusInstruction == null ? -1 : content.text.split('\n').findIndex(line => instructionIndex(line) === focusInstruction);
    return <CodeBlock text={content.text} selected={focus < 0 ? undefined : [focus + 1]} {...props} />;
}

function instructionIndex(line) {
    const match = /^\s+(\d+):/.exec(line);
    return match ? Number(match[1]) : null;
}

const operand = value => value ? `${valueText(value.value)}${value.data_type ? ` : ${value.data_type}` : ''}` : '—';

function flowBlocks(rows) {
    const blocks = [];
    const stops = new Set(['branch_false', 'jump', 'return']);
    let previous;
    for (const row of rows) {
        if (!previous || row.operator === 'label' || stops.has(previous.operator)) blocks.push([]);
        blocks.at(-1).push(row);
        previous = row;
    }
    const labels = new Map();
    blocks.forEach((block, index) => {
        if (block[0].operator === 'label') labels.set(block[0].result.value, index);
    });
    const edges = [];
    blocks.forEach((block, index) => {
        const last = block.at(-1);
        if (last.operator !== 'return' && last.operator !== 'jump' && index < blocks.length - 1) {
            edges.push([index, index + 1, last.operator === 'branch_false' ? 'true' : 'next']);
        }
        if (last.operator === 'branch_false' || last.operator === 'jump') {
            const target = labels.get(last.result.value);
            if (target !== undefined) edges.push([index, target, last.operator === 'branch_false' ? 'false' : 'jump']);
        }
    });
    return { blocks, edges };
}

function ControlFlow({ rows, optimization, names }) {
    const sections = [...new Set(rows.map(row => row.section))];
    const [section, setSection] = useState(sections[0]);
    const [selected, setSelected] = useState(0);
    const { blocks, edges } = flowBlocks(rows.filter(row => row.section === section));
    const offset = 90;
    const cardTop = index => 16 + offset * index;
    const block = blocks[selected];
    return <Panel title="Control-flow graph" icon={GitBranch} actions={<div className="inline">
        <Pill tone="blue">{optimization ? 'Optimized TAC' : 'Original TAC'}</Pill>
        <select aria-label="Control-flow section" value={section} onChange={event => { setSection(event.target.value); setSelected(0); }}>
            {sections.map(id => <option key={id} value={id}>{names.get(id) ?? id}</option>)}
        </select>
    </div>}>
        <div className="split equal flow-layout">
            <div className="flow-viewport">
                <svg width="350" height={offset * blocks.length + 20} aria-label="TAC basic blocks">
                    <defs><marker id="flow-arrow" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto" markerUnits="userSpaceOnUse">
                        <path d="M0 0 L7 4 L0 8" fill="none" stroke="var(--graph-edge)" strokeWidth="1.5" />
                    </marker></defs>
                    {edges.map(([from, to, kind], index) => {
                        const curved = kind === 'false' || Math.abs(to - from) !== 1 || to < from;
                        const start = cardTop(from) + (curved ? 25 : 52);
                        const end = cardTop(to) + (curved ? 25 : 0);
                        const side = kind === 'false' ? 308 : 328;
                        return <g key={index}><path d={curved
                            ? `M258 ${start} C${side} ${start}, ${side} ${end}, 259 ${end}`
                            : `M152 ${start} V${end - 2}`} className="graph-edge" markerEnd="url(#flow-arrow)" />
                            {kind !== 'next' && <text x={curved ? side - 22 : 160} y={(start + end) / 2 + 3} className="graph-kind">{kind}</text>}</g>;
                    })}
                    {blocks.map((items, index) => <g key={index} transform={`translate(46 ${cardTop(index)})`}
                        role="button" tabIndex="0" className={`graph-node ${selected === index ? 'active' : ''}`}
                        aria-label={`Basic block ${index + 1}`} aria-pressed={selected === index}
                        onClick={() => setSelected(index)} onKeyDown={event => {
                            if (['Enter', ' '].includes(event.key)) { event.preventDefault(); setSelected(index); }
                        }}>
                        <rect className="graph-card" width="212" height="52" rx="9" />
                        <text x="13" y="21" className="graph-kind">Block {index + 1}</text>
                        <text x="13" y="39" className="graph-value">TAC {items[0].index} to {items.at(-1).index} ({items.at(-1).operator})</text>
                    </g>)}
                </svg>
            </div>
            <div className="panel-body stack">
                <h3>Basic block {selected + 1}</h3>
                {block && <div className="flow-instructions">
                    {block.map(row => <div key={row.index}><code>#{row.index} {row.operator}</code>
                        <small>{[row.arg1, row.arg2, row.result].filter(Boolean).map(operand).join(', ')}</small></div>)}
                </div>}
                <small>{edges.filter(([from]) => from === selected).map(([, to, kind]) =>
                    `${kind} to block ${to + 1}`).join(', ') || 'No outgoing edges'}</small>
            </div>
        </div>
    </Panel>;
}

export function TacView({ build, intermediate, optimization, initial, jump }) {
    const [mode, setMode] = useState(initial);
    const [variant, setVariant] = useState(optimization ? 'optimized' : 'original');
    const [selected, setSelected] = useState(null);
    const [rule, setRule] = useState('all');
    const [graph, setGraph] = useState(false);
    const before = intermediate.quadruples;
    const after = optimization?.after_quadruples ?? [];
    const changes = optimization?.log ?? [];
    const rules = [...new Set(changes.map(change => change.rule))];
    const visible = changes.filter(change => rule === 'all' || change.rule === rule);
    const rows = variant === 'optimized' ? after : before;
    const modes = [['original', 'Original', Code2], ...(optimization ? [['compare', 'Side by side', Split]] : []), ['quadruples', 'Quadruples', Table2]];
    const change = selected === null ? null : changes[selected];
    const names = new Map(intermediate.program.symbols.map(symbol => [symbol.symbol_id, symbol.name]));
    const originalMarks = new Map(changes.map(item => [item.original_index, item.after ? 'rewritten' : 'removed']));
    const optimizedGraph = optimization && (mode === 'compare' || mode === 'quadruples' && variant === 'optimized');
    return <div className="stack">
        <PageHeading title="Three-address code" description="Read the intermediate instructions and trace the optimizer’s transformations.">
            <Segments options={modes} value={mode} onChange={setMode} label="TAC view" />
            <ArtifactLink build={build} name={mode === 'compare' ? 'optimized_tac.txt' : 'tac.txt'}>Download TAC</ArtifactLink>
            <Button icon={GitBranch} aria-expanded={graph} onClick={() => setGraph(!graph)}>CFG graph</Button>
        </PageHeading>
        {optimization && <div className="stats-row">
            <Stat label="Original instructions">{before.length}</Stat>
            <Stat label="Optimized instructions" tone="blue">{after.length}</Stat>
            <Stat label="Recorded transformations">{changes.length}</Stat>
        </div>}
        {graph && <ControlFlow key={optimizedGraph ? 'optimized' : 'original'} rows={optimizedGraph ? after : before}
            optimization={optimizedGraph} names={names} />}
        {mode === 'quadruples' ? <Panel title="Quadruples" icon={Table2} actions={optimization &&
            <Segments options={ [['original', 'Original'], ['optimized', 'Optimized']] } value={variant} onChange={setVariant} label="Quadruple version" />}>
            <Table label="TAC quadruples" headings={['#', 'Section', 'Operator', 'Argument 1', 'Argument 2', 'Result']}>
                {rows.map(row => <tr key={row.index} className={change?.original_index === row.index && variant === 'original' ? 'selected' : ''}>
                    <td>{row.index}</td><td><code>{row.section}</code></td><td><code className="accent">{row.operator}</code></td>
                    <td><code>{operand(row.arg1)}</code></td><td><code>{operand(row.arg2)}</code></td><td><code>{operand(row.result)}</code></td>
                </tr>)}
            </Table>
        </Panel> : <div className={mode === 'compare' ? 'split equal' : ''}>
            <Panel title="Original TAC" icon={Code2} actions={<Pill>{before.length} instructions</Pill>}>
                <ArtifactCode build={build} name="tac.txt" maxHeight="510px" focusInstruction={change?.original_index}
                    lineClass={mode === 'compare' ? line => originalMarks.get(instructionIndex(line)) : undefined} />
            </Panel>
            {mode === 'compare' && <Panel title="Optimized TAC" icon={Code2} actions={<Pill tone="blue">{after.length} instructions</Pill>}>
                <ArtifactCode build={build} name="optimized_tac.txt" maxHeight="510px" />
            </Panel>}
        </div>}
        {optimization && <Panel title="Optimization passes & transformations" icon={Layers} actions={<div className="inline">
            <select aria-label="Filter optimization rule" value={rule} onChange={event => setRule(event.target.value)}>
                <option value="all">All rules</option>{rules.map(name => <option key={name}>{name}</option>)}
            </select><ArtifactLink build={build} name="optimization_log.txt">Download log</ArtifactLink>
        </div>}>
            {visible.length ? <div className="change-list">{visible.map(item => {
                const index = changes.indexOf(item);
                return <button type="button" className={index === selected ? 'selected' : ''} key={index}
                    onClick={() => setSelected(index === selected ? null : index)}>
                    <Pill tone={item.after ? 'blue' : 'red'}>{item.rule.replaceAll('_', ' ')}</Pill>
                    <code>TAC #{item.original_index} (pass {item.pass_number})</code><span>{item.explanation}</span>
                </button>;
            })}</div> : <Empty>This compilation recorded no matching transformations.</Empty>}
            {change && <div className="panel-body change-detail">
                <div className="split equal">
                    <div><h3>Before</h3><pre>{JSON.stringify(change.before, null, 2)}</pre></div>
                    <div><h3>After</h3><pre>{change.after ? JSON.stringify(change.after, null, 2) : 'Instruction removed'}</pre></div>
                </div>
                {change.before.span && <Button icon={Code2} onClick={() => jump(change.before.span.start.line)}>Go to source</Button>}
            </div>}
        </Panel>}
    </div>;
}

export function MipsView({ artifact, build, source, filename }) {
    const [line, setLine] = useState(null);
    const [frameOpen, setFrameOpen] = useState(false);
    const [frameIndex, setFrameIndex] = useState(0);
    const names = new Map(build.compilation.phases.find(phase => phase.phase === 'Semantic')?.artifact.symbols
        .map(symbol => [symbol.symbol_id, symbol.identifier_name]));
    const ranges = line === null ? [] : artifact.source_map.filter(({ span }) =>
        span && span.start.line <= line && (line < span.end.line || line === span.end.line && span.end.column > 1));
    const assembly = [...new Set(ranges.flatMap(entry => Array.from(
        { length: entry.assembly_end_line - entry.assembly_start_line + 1 }, (_, offset) => entry.assembly_start_line + offset)))];
    const frame = artifact.frames[frameIndex];
    return <div className="stack">
        <PageHeading title="MIPS assembly" description="Inspect emitted assembly, source mappings, and stack frame offsets.">
            <Button icon={PanelRight} aria-expanded={frameOpen} onClick={() => setFrameOpen(!frameOpen)}>Frame layout</Button>
            <CopyButton text={artifact.assembly} label="Copy assembly" />
            <ArtifactLink primary build={build} name="program.asm">Download program.asm</ArtifactLink>
        </PageHeading>
        <div className="detail-strip"><Pill tone="green">Code generation passed</Pill>
            <code>{artifact.frames.length} frames, {artifact.source_map.length} TAC mappings</code>
        </div>
        <div className="split assembly-split">
            <Panel title={filename} icon={Code2}>
                <CodeBlock text={source} onLine={setLine} selected={line ? [line] : []} maxHeight="570px" />
                <div className="panel-footer">{line ? `Line ${line} maps to ${assembly.length} assembly lines.` : 'Select a source line to highlight its assembly.'}</div>
            </Panel>
            <Panel title="Target assembly" icon={Cpu} actions={<Pill>MIPS32</Pill>}>
                <CodeBlock text={artifact.assembly} syntax="mips" selected={assembly} onLine={number => {
                    const entry = artifact.source_map.find(item => item.span && item.assembly_start_line <= number && item.assembly_end_line >= number);
                    if (entry) setLine(entry.span.start.line);
                }} maxHeight="690px" />
            </Panel>
        </div>
        {frameOpen && <Panel title="Stack frame layout" icon={PanelRight} actions={<select aria-label="Function frame" value={frameIndex}
            onChange={event => setFrameIndex(Number(event.target.value))}>
            {artifact.frames.map((item, index) => <option value={index} key={item.function_id}>{names.get(item.function_id) ?? item.function_id}</option>)}
        </select>}>
            {frame ? <><div className="panel-footer">{frame.local_bytes} local bytes</div>
                <Table label="Frame offsets" headings={['Slot', 'Frame-pointer offset']}>
                    {Object.entries(frame.offsets).map(([id, offset]) => <tr key={id}><td><code>{names.get(id) ?? id}</code></td><td><code>{offset}($fp)</code></td></tr>)}
                </Table></> : <Empty>No stack frames.</Empty>}
        </Panel>}
    </div>;
}
