import { useMemo, useState } from 'react';
import { Code2, Eye, Layers, Table2 } from 'lucide-react';
import { ArtifactLink, Button, CopyButton, Empty, PageHeading, Panel, Search, Segments, Table } from '../ui.jsx';
import { valueText } from './shared.jsx';

const categories = [
    ['keyword', 'Keyword', 'blue'],
    ['identifier', 'Identifier', 'green'],
    ['literal', 'Literal', 'amber'],
    ['operator', 'Operator', 'violet'],
    ['punctuation', 'Punctuation', 'neutral'],
    ['boundary', 'Boundary', 'neutral'],
];
const keywords = new Set(['INT', 'FLOAT', 'CHAR', 'BOOL', 'VOID', 'IF', 'ELSE', 'WHILE', 'FOR', 'RETURN']);
const punctuation = new Set(['LEFT_PAREN', 'RIGHT_PAREN', 'LEFT_BRACE', 'RIGHT_BRACE', 'LEFT_BRACKET', 'RIGHT_BRACKET', 'SEMICOLON', 'COMMA']);
const tokenClass = type => type === 'EOF' ? 'boundary' : type === 'IDENTIFIER' ? 'identifier' :
    type.endsWith('_LITERAL') || ['TRUE', 'FALSE'].includes(type) ? 'literal' :
        keywords.has(type) ? 'keyword' : punctuation.has(type) ? 'punctuation' : 'operator';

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
        <PageHeading title="Tokens">
            <Search label="Filter tokens by name or type" value={filter} onChange={value => { setFilter(value); setPage(1); }} />
            <Segments value={mode} onChange={setMode} label="Token view" options={[['visual', 'Visual', Eye], ['table', 'Table', Table2]]} />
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
                    <div className="inspection-subject"><h3><code>{selectedToken.lexeme || 'EOF'}</code></h3>
                        <span>{selectedToken.token_type}</span></div>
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
