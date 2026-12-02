import { useMemo, useState } from 'react';
import { GitBranch, Table2 } from 'lucide-react';
import { AstOutline, astTree } from '../AstView.jsx';
import { ArtifactLink, Button, Disclosure, Empty, PageHeading, Panel, Pill, Search, Stat, Table } from '../ui.jsx';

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
        <PageHeading title="Semantic analysis">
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
