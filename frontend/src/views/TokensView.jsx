import { useEffect, useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Code2, Eye, Layers, Table2 } from 'lucide-react';
import { ArtifactLink, Button, CopyButton, Empty, PageHeading, Panel, Search, Segments, Table } from '../ui.jsx';
import { SourceSnippet, valueText } from './shared.jsx';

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
export const tokenClass = type => type === 'EOF' ? 'boundary' : type === 'IDENTIFIER' ? 'identifier' :
    type.endsWith('_LITERAL') || ['TRUE', 'FALSE'].includes(type) ? 'literal' :
        keywords.has(type) ? 'keyword' : punctuation.has(type) ? 'punctuation' : 'operator';

export function TokenChips({ tokens, labelled = false }) {
    return <div className="token-chips">{tokens.map((token, index) =>
        <span key={index} className={`token ${tokenClass(token.token_type)}`} title={`${token.token_type} (${token.line}:${token.column})`}>
            {labelled && token.token_type + ': '}{token.lexeme || 'EOF'}
        </span>)}</div>;
}

export function TokensView({ tokens, build, source, jump }) {
    const [mode, setMode] = useState('visual');
    const [filter, setFilter] = useState('');
    const [category, setCategory] = useState('all');
    const [page, setPage] = useState(1);
    const [selected, setSelected] = useState(null);
    const [sort, setSort] = useState({ key: 'index', dir: 'asc' });

    const all = useMemo(() => {
        const encoder = new TextEncoder();
        return tokens.map((token, index) => ({
            ...token,
            index: index + 1,
            category: tokenClass(token.token_type),
            bytes: encoder.encode(token.lexeme).length,
        }));
    }, [tokens]);

    const counts = useMemo(() => all.reduce((result, token) => {
        result[token.category] = (result[token.category] ?? 0) + 1;
        return result;
    }, {}), [all]);

    const query = filter.trim().toLowerCase();
    const filtered = useMemo(() => all.filter(token => (category === 'all' || token.category === category) &&
        `${token.token_type} ${token.lexeme}`.toLowerCase().includes(query)), [all, category, query]);

    const sorted = useMemo(() => {
        const list = [...filtered];
        const mul = sort.dir === 'asc' ? 1 : -1;
        list.sort((a, b) => {
            if (sort.key === 'type') return a.token_type.localeCompare(b.token_type) * mul;
            if (sort.key === 'lexeme') return a.lexeme.localeCompare(b.lexeme) * mul;
            if (sort.key === 'line') return ((a.line - b.line) || (a.column - b.column)) * mul;
            if (sort.key === 'bytes') return ((a.bytes - b.bytes) || (a.index - b.index)) * mul;
            return (a.index - b.index) * mul;
        });
        return list;
    }, [filtered, sort]);

    const rows = useMemo(() => {
        const map = new Map();
        if (mode === 'visual') {
            for (const token of filtered) {
                if (!map.has(token.line)) map.set(token.line, []);
                map.get(token.line).push(token);
            }
        }
        return map;
    }, [filtered, mode]);

    const selectedPos = filtered.findIndex(token => token.index === selected);
    const selectedToken = selectedPos >= 0 ? filtered[selectedPos] : null;

    useEffect(() => {
        if (mode !== 'visual' || !selectedToken) return;
        function onKeyDown(event) {
            const tag = event.target?.tagName;
            if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
            if (event.key === 'ArrowRight' && selectedPos < filtered.length - 1) {
                event.preventDefault();
                setSelected(filtered[selectedPos + 1].index);
            } else if (event.key === 'ArrowLeft' && selectedPos > 0) {
                event.preventDefault();
                setSelected(filtered[selectedPos - 1].index);
            }
        }
        window.addEventListener('keydown', onKeyDown);
        return () => window.removeEventListener('keydown', onKeyDown);
    }, [mode, selectedToken, selectedPos, filtered]);

    function toggleSort(key) {
        setSort(prev => prev.key === key
            ? { key, dir: prev.dir === 'asc' ? 'desc' : 'asc' }
            : { key, dir: 'asc' });
        setPage(1);
    }

    function SortHeader({ id, label }) {
        const active = sort.key === id;
        const Icon = sort.dir === 'asc' ? ArrowUp : ArrowDown;
        return <button type="button" className={`sort-header ${active ? 'active' : ''}`} onClick={() => toggleSort(id)}>
            <span>{label}</span>
            {active && <Icon size={12} aria-hidden="true" />}
        </button>;
    }

    const pages = Math.ceil(sorted.length / 24);
    const visible = sorted.slice((page - 1) * 24, page * 24);

    return <div className="stack">
        <PageHeading number="1" title="Tokens" description={`${tokens.length} tokens · ${new Set(tokens.map(token => token.line)).size} source lines · ${new Set(tokens.map(token => token.token_type)).size} token types`}>
            <Search label="Filter tokens" value={filter} onChange={value => { setFilter(value); setPage(1); }} />
            <Segments value={mode} onChange={setMode} label="Token view" options={[['visual', 'Visual', Eye], ['table', 'Table', Table2]]} />
            <ArtifactLink build={build} name="tokens.csv">Export CSV</ArtifactLink>
        </PageHeading>

        <div className="token-distribution-card">
            <div className="distribution-bar" role="group" aria-label="Token category distribution">
                {categories.filter(([id]) => counts[id]).map(([id, label, tone]) => {
                    const pct = (counts[id] / all.length) * 100;
                    return <button
                        type="button"
                        key={id}
                        className={`distribution-seg ${id} ${category === id ? 'active' : category !== 'all' ? 'dimmed' : ''}`}
                        style={{ width: `${Math.max(2, pct)}%` }}
                        title={`${label}: ${counts[id]} (${pct.toFixed(1)}%)`}
                        aria-label={`Filter ${label}: ${counts[id]} tokens`}
                        onClick={() => { setCategory(category === id ? 'all' : id); setPage(1); }}
                    />;
                })}
            </div>
            <div className="detail-strip distribution-controls">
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
            <Panel title="Token inspector" icon={Layers} actions={selectedToken && <div className="inline inspector-nav">
                <Button icon={ChevronLeft} aria-label="Previous token" disabled={selectedPos <= 0}
                    onClick={() => setSelected(filtered[selectedPos - 1].index)} />
                <code className="metadata">{selectedPos + 1}/{filtered.length}</code>
                <Button icon={ChevronRight} aria-label="Next token" disabled={selectedPos >= filtered.length - 1}
                    onClick={() => setSelected(filtered[selectedPos + 1].index)} />
            </div>}>
                {selectedToken ? <div className="panel-body stack">
                    <div className="inspection-subject">
                        <div className="spread">
                            <h3><code>{selectedToken.lexeme || 'EOF'}</code></h3>
                            <span className={`token ${selectedToken.category}`}>{selectedToken.category}</span>
                        </div>
                        <span>{selectedToken.token_type}</span>
                    </div>
                    <SourceSnippet source={source} line={selectedToken.line} column={selectedToken.column}
                        length={Math.max(1, selectedToken.lexeme.length)} onJump={jump} />
                    <dl className="info-list">
                        <div><dt>Token index</dt><dd>#{selectedToken.index}</dd></div>
                        <div><dt>Location</dt><dd>Ln {selectedToken.line}, Col {selectedToken.column}</dd></div>
                        <div><dt>Literal value</dt><dd>{valueText(selectedToken.literal_value)}</dd></div>
                        <div><dt>UTF-8 length</dt><dd>{selectedToken.bytes} {selectedToken.bytes === 1 ? 'byte' : 'bytes'}</dd></div>
                    </dl>
                    <Button icon={Code2} onClick={() => jump(selectedToken.line)}>Go to source</Button>
                </div> : <Empty>Select any token chip to inspect its attributes and source span. Use ← / → keys to step.</Empty>}
            </Panel>
        </div> : <Panel>
            <div className="table-scroll">
                <table aria-label="Token table">
                    <thead>
                        <tr>
                            <th scope="col"><SortHeader id="index" label="#" /></th>
                            <th scope="col"><SortHeader id="type" label="Type" /></th>
                            <th scope="col"><SortHeader id="lexeme" label="Lexeme" /></th>
                            <th scope="col">Literal value</th>
                            <th scope="col"><SortHeader id="line" label="Line" /></th>
                            <th scope="col">Column</th>
                            <th scope="col"><SortHeader id="bytes" label="Bytes" /></th>
                        </tr>
                    </thead>
                    <tbody>
                        {visible.map(token => <tr key={token.index} className={token.index === selected ? 'selected' : ''}
                            onClick={() => setSelected(token.index)}>
                            <td>{token.index}</td>
                            <td><span className={`token ${token.category}`}>{token.token_type}</span></td>
                            <td><code>{token.lexeme || 'EOF'}</code></td>
                            <td><code>{valueText(token.literal_value)}</code></td>
                            <td><button className="text-button" type="button" onClick={event => { event.stopPropagation(); jump(token.line); }}>{token.line}</button></td>
                            <td>{token.column}</td>
                            <td>{token.bytes}</td>
                        </tr>)}
                    </tbody>
                </table>
            </div>
            {!visible.length && <Empty>No tokens match the filters.</Empty>}
            <div className="panel-footer">
                <span>{visible.length ? `Showing ${(page - 1) * 24 + 1}–${(page - 1) * 24 + visible.length} of ${sorted.length}` : '0 matching tokens'}</span>
                {pages > 1 && <div className="inline">
                    <Button onClick={() => setPage(page - 1)} disabled={page === 1}>Previous</Button>
                    <code>{page} / {pages}</code>
                    <Button onClick={() => setPage(page + 1)} disabled={page === pages}>Next</Button>
                </div>}
            </div>
        </Panel>}
    </div>;
}
