import { useMemo, useState } from 'react';
import { ChevronRight, Code2, GitBranch, Table2 } from 'lucide-react';
import { AstOutline, astTree } from './astOutline.jsx';
import { ArtifactLink, Button, Disclosure, Empty, PageHeading, Panel, Pill, Search, Segments, Stat, Table } from '../ui.jsx';

function TypeSignature({ symbol }) {
    if (symbol.category === 'Func') {
        return <code className="type-signature">
            <span className="sig-punct">(</span>
            {symbol.parameter_types.map((param, idx) => <span key={idx}>
                {idx > 0 && <span className="sig-punct">, </span>}
                <span className="sig-type">{param}</span>
            </span>)}
            <span className="sig-punct">) → </span>
            <span className="sig-return">{symbol.data_type}</span>
        </code>;
    }
    return <code className="type-signature">
        <span className="sig-type">{symbol.data_type}</span>
        {symbol.array_size ? <span className="sig-array">[{symbol.array_size}]</span> : null}
    </code>;
}

export function SymbolTable({ rows, jump }) {
    return <Table label="Symbol bindings" headings={['Name', 'Kind', 'Type signature', 'Scope', 'Line', 'Logical offset']}>
        {rows.map(symbol => <tr key={symbol.symbol_id}>
            <td><code className="accent">{symbol.identifier_name}</code></td>
            <td><Pill tone={symbol.is_parameter ? 'violet' : symbol.category === 'Func' ? 'blue' : symbol.category === 'Array' ? 'amber' : 'green'}>
                {symbol.is_parameter ? 'parameter' : { Func: 'function', Var: 'variable', Array: 'array' }[symbol.category]}</Pill></td>
            <td><TypeSignature symbol={symbol} /></td>
            <td><code>{symbol.scope_id === 0 ? 'Global' : `Scope ${symbol.scope_id}`}</code></td>
            <td><button className="text-button" type="button" onClick={() => jump(symbol.line_declared)}>{symbol.line_declared}</button></td>
            <td><code>{symbol.memory_offset ?? '—'}</code></td>
        </tr>)}
    </Table>;
}

function buildScopeTree(scopes) {
    const byId = new Map(scopes.map(item => [item.id, { ...item, children: [] }]));
    const roots = [];
    for (const node of byId.values()) {
        if (node.parent_id != null && byId.has(node.parent_id)) {
            byId.get(node.parent_id).children.push(node);
        } else {
            roots.push(node);
        }
    }
    return { roots, byId };
}

function scopeChain(scopeId, byId) {
    const chain = [];
    let current = byId.get(scopeId);
    while (current) {
        chain.unshift(current);
        current = current.parent_id != null ? byId.get(current.parent_id) : null;
    }
    return chain;
}

function ScopeTreeBranch({ node, symbols, selectedScope, onSelect }) {
    const label = node.kind === 'global' ? 'Global scope' : `${node.kind} scope ${node.id}`;
    const bindingNames = node.symbols.map(id => symbols.get(id)?.identifier_name).filter(Boolean);
    return <li className="scope-tree-item">
        <button
            type="button"
            className="scope-tree-node"
            aria-pressed={selectedScope === node.id}
            onClick={() => onSelect(node.id)}
        >
            <span className="scope-tree-head">
                <strong>{label}</strong>
                <span className="scope-tree-meta">
                    <Pill tone={node.kind === 'global' ? 'blue' : node.kind === 'function' ? 'violet' : 'neutral'}>
                        {node.symbols.length} {node.symbols.length === 1 ? 'binding' : 'bindings'}
                    </Pill>
                </span>
            </span>
            <code>{bindingNames.join(', ') || 'No direct bindings'}</code>
        </button>
        {node.children.length > 0 && <ul className="scope-tree-children">
            {node.children.map(child => <ScopeTreeBranch
                key={child.id}
                node={child}
                symbols={symbols}
                selectedScope={selectedScope}
                onSelect={onSelect}
            />)}
        </ul>}
    </li>;
}

export function SemanticsView({ artifact, build, jump }) {
    const [tab, setTab] = useState('symbols');
    const [query, setQuery] = useState('');
    const [scope, setScope] = useState('all');
    const [astQuery, setAstQuery] = useState('');

    const symbols = useMemo(() => new Map(artifact.symbols.map(symbol => [symbol.symbol_id, symbol])), [artifact.symbols]);
    const { roots, byId } = useMemo(() => buildScopeTree(build.scopes), [build.scopes]);
    const activeChain = useMemo(() => scope === 'all' ? [] : scopeChain(scope, byId), [scope, byId]);

    const filtered = useMemo(() => artifact.symbols.filter(symbol => (scope === 'all' || symbol.scope_id === scope) &&
        `${symbol.identifier_name} ${symbol.data_type} ${symbol.category}`.toLowerCase().includes(query.trim().toLowerCase())),
        [artifact.symbols, scope, query]);
    const functionCount = useMemo(() => artifact.symbols.filter(symbol => symbol.category === 'Func').length, [artifact.symbols]);
    const tree = useMemo(() => astTree(artifact.ast), [artifact.ast]);

    return <div className="stack">
        <PageHeading title="Semantic analysis" description="Type-checked symbol bindings, nested lexical scopes, and annotated syntax tree.">
            <Segments label="Semantic view" value={tab} onChange={setTab}
                options={[['symbols', 'Symbol table', Table2], ['typed-ast', 'Typed AST', Code2]]} />
            <ArtifactLink build={build} name="symbols.json">Export symbols</ArtifactLink>
        </PageHeading>
        <div className="stats-row">
            <Stat label="Functions">{functionCount}</Stat>
            <Stat label="Bindings">{artifact.symbols.length - functionCount}</Stat>
            <Stat label="Lexical scopes" tone="blue">{build.scopes.length}</Stat>
        </div>

        {tab === 'symbols' ? <div className="split inspector-split">
            <Panel title="Symbol table & bindings" icon={Table2}
                actions={<Search label="Filter symbols" value={query} onChange={setQuery} />}>
                {activeChain.length > 0 && <div className="scope-breadcrumb" aria-label="Selected scope path">
                    <button type="button" className="crumb-btn" onClick={() => setScope('all')}>All scopes</button>
                    {activeChain.map(item => <span className="crumb-segment" key={item.id}>
                        <ChevronRight size={13} aria-hidden="true" />
                        <button type="button" className={`crumb-btn ${item.id === scope ? 'current' : ''}`}
                            onClick={() => setScope(item.id)}>
                            {item.kind === 'global' ? 'Global' : `${item.kind} #${item.id}`}
                        </button>
                    </span>)}
                </div>}
                <SymbolTable rows={filtered} jump={jump} />
                {!filtered.length && <Empty>No symbols match the filters.</Empty>}
            </Panel>
            <Panel title="Lexical scopes" icon={GitBranch} actions={scope !== 'all' && <Button onClick={() => setScope('all')}>All scopes</Button>}>
                <div className="panel-body stack">
                    <Button aria-pressed={scope === 'all'} onClick={() => setScope('all')}>All scopes ({artifact.symbols.length})</Button>
                    <ul className="scope-tree">
                        {roots.map(root => <ScopeTreeBranch
                            key={root.id}
                            node={root}
                            symbols={symbols}
                            selectedScope={scope}
                            onSelect={setScope}
                        />)}
                    </ul>
                </div>
            </Panel>
        </div> : <Panel title="Annotated typed AST" icon={Code2}
            actions={<Search label="Filter typed nodes" value={astQuery} onChange={setAstQuery} />}>
            <AstOutline tree={tree} depth={6} query={astQuery} showTypeBadges onSelect={item => item.node.span && jump(item.node.span.start.line)} />
        </Panel>}

        <Disclosure title="Annotated AST JSON" meta={<ArtifactLink build={build} name="annotated_ast.json">Export JSON</ArtifactLink>}>
            <pre className="json-preview">{JSON.stringify(artifact.ast, null, 2)}</pre>
        </Disclosure>
    </div>;
}
