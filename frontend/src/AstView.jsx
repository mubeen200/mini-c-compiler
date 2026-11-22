import { useEffect, useMemo, useRef, useState } from 'react';
import { Braces, ChevronRight, Code2, GitFork, Maximize, Minus, Plus, ScanLine } from 'lucide-react';
import { ArtifactLink, Button, CopyButton, Disclosure, DownloadButton, Empty, PageHeading, Panel, Pill, Search, Segments } from './ui.jsx';

export function astTree(node, id = 'root', depth = 0) {
    const children = Object.entries(node).flatMap(([name, value]) =>
        (Array.isArray(value) ? value : [value]).flatMap((child, index) => child?.node ?
            [astTree(child, `${id}.${name}.${index}`, depth + 1)] : []));
    return { id, node, depth, children };
}

function flatten(tree) {
    const nodes = [];
    function visit(item) {
        nodes.push(item);
        item.children.forEach(visit);
    }
    visit(tree);
    return nodes;
}

function label(node) {
    return node.name ?? node.operator ?? (node.value == null ? '' : JSON.stringify(node.value));
}

function category(node) {
    if (node === 'Program' || node.endsWith('Declaration') || node === 'Parameter') return 'declaration';
    if (['Block', 'Return', 'While', 'For', 'If', 'ExpressionStatement', 'EmptyStatement'].includes(node)) return 'statement';
    if (node === 'Literal' || node === 'Identifier') return 'leaf';
    return 'expression';
}

function treeLayout(tree, limit) {
    const points = [];
    const edges = [];
    let column = 0;
    let deepest = 0;
    function position(item) {
        const children = item.depth < limit ? item.children.map(position) : [];
        const x = children.length ? (children[0].x + children.at(-1).x) / 2 : 112 + 192 * column++;
        const y = 44 + item.depth * 106;
        const point = { ...item, x, y };
        deepest = Math.max(deepest, item.depth);
        points.push(point);
        for (const child of children) edges.push([point, child]);
        return point;
    }
    position(tree);
    return { points, edges, width: Math.max(630, 192 * column + 30), height: Math.max(470, deepest * 106 + 120) };
}

export function AstOutline({ tree, query = '', depth = 6, selection, onSelect }) {
    const [closed, setClosed] = useState(new Set());
    const [opened, setOpened] = useState(new Set());
    const visible = useMemo(() => {
        const filter = query.trim().toLowerCase();
        if (!filter) return null;
        const matched = new Set();
        for (const item of flatten(tree)) {
            if (`${item.node.node} ${label(item.node)}`.toLowerCase().includes(filter)) {
                let id = item.id;
                while (id) {
                    matched.add(id);
                    const separator = id.lastIndexOf('.');
                    id = separator < 0 ? '' : id.slice(0, separator);
                }
            }
        }
        return matched;
    }, [tree, query]);
    function row(item) {
        if (visible && !visible.has(item.id)) return null;
        const hasChildren = item.children.length > 0;
        const expanded = visible || (item.depth < depth || opened.has(item.id)) && !closed.has(item.id);
        return <li key={item.id}>
            <div className={`tree-row ${selection?.id === item.id ? 'selected' : ''}`}>
                {hasChildren ? <button type="button" className="tree-toggle" aria-label={`${expanded ? 'Collapse' : 'Expand'} ${item.node.node}`}
                    aria-expanded={!!expanded} onClick={() => {
                        setClosed(old => {
                            const next = new Set(old);
                            if (expanded) next.add(item.id);
                            else next.delete(item.id);
                            return next;
                        });
                        if (!expanded) setOpened(old => new Set(old).add(item.id));
                    }}><ChevronRight size={14} className={expanded ? 'expanded' : ''} /></button> :
                    <span className="tree-spacer" />}
                <button type="button" className="tree-label" onClick={() => onSelect?.(item)}>
                    <b className={category(item.node.node)}>{item.node.node}</b>
                    {label(item.node) && <code>{label(item.node)}</code>}
                    <small>{item.node.inferred_type ?? item.node.data_type ?? item.node.return_type ?? ''}</small>
                    <small>Ln {item.node.span?.start.line}, Col {item.node.span?.start.column}</small>
                </button>
            </div>
            {hasChildren && expanded && <ul>{item.children.map(row)}</ul>}
        </li>;
    }
    return visible?.size === 0 ? <Empty>No nodes match this search.</Empty> :
        <ul className="ast-outline">{row(tree)}</ul>;
}

function Graph({ tree, depth, selection, onSelect, matches }) {
    const viewport = useRef(null);
    const drag = useRef(null);
    const [zoom, setZoom] = useState(1);
    const layout = useMemo(() => treeLayout(tree, depth), [tree, depth]);
    useEffect(() => {
        if (viewport.current) viewport.current.scrollLeft = Math.max(0, (layout.width - viewport.current.clientWidth) / 2);
    }, [layout]);
    function fit() {
        if (!viewport.current) return;
        setZoom(Math.max(0.25, Math.min(1, viewport.current.clientWidth / layout.width)));
        viewport.current.scrollTo(0, 0);
    }
    return <div className="graph-wrap">
        <div className="graph-viewport" ref={viewport} onPointerDown={event => {
            if (event.target.closest('[data-node]') || event.button !== 0) return;
            drag.current = [event.clientX, event.clientY, event.currentTarget.scrollLeft, event.currentTarget.scrollTop];
            event.currentTarget.setPointerCapture(event.pointerId);
        }} onPointerMove={event => {
            if (drag.current) {
                const [x, y, left, top] = drag.current;
                event.currentTarget.scrollTo(left + x - event.clientX, top + y - event.clientY);
            }
        }} onPointerUp={() => { drag.current = null; }} onPointerCancel={() => { drag.current = null; }}>
            <svg width={layout.width * zoom} height={layout.height * zoom} viewBox={`0 0 ${layout.width} ${layout.height}`}
                aria-label="Syntax tree graph">
                {layout.edges.map(([parent, child]) => <path key={child.id}
                    d={`M${parent.x} ${parent.y + 60} C${parent.x} ${parent.y + 85}, ${child.x} ${child.y - 25}, ${child.x} ${child.y}`}
                    className={selection?.id === child.id ? 'graph-edge active' : 'graph-edge'} />)}
                {layout.points.map(item => <g key={item.id} data-node={item.id} role="button" tabIndex="0"
                    aria-label={`${item.node.node} ${label(item.node)}`}
                    aria-pressed={selection?.id === item.id}
                    onClick={() => onSelect(item)} onKeyDown={event => {
                        if (event.key === 'Enter' || event.key === ' ') {
                            event.preventDefault();
                            onSelect(item);
                        }
                    }} transform={`translate(${item.x - 84} ${item.y})`}
                    className={`graph-node ${selection?.id === item.id ? 'active' : ''} ${matches && !matches.has(item.id) ? 'muted' : ''}`}>
                    <rect className="graph-card" width="168" height="60" rx="10" />
                    <circle cx="14" cy="19" r="3.5" className={category(item.node.node)} />
                    <text x="24" y="23" className="graph-kind">{item.node.node}</text>
                    <text x="14" y="44" className="graph-value">{String(label(item.node) || `Line ${item.node.span?.start.line}`).slice(0, 23)}</text>
                </g>)}
            </svg>
        </div>
        <div className="graph-controls">
            <Button icon={Minus} aria-label="Zoom out" onClick={() => setZoom(value => Math.max(0.25, value - 0.15))} />
            <code>{Math.round(zoom * 100)}%</code>
            <Button icon={Plus} aria-label="Zoom in" onClick={() => setZoom(value => Math.min(2, value + 0.15))} />
            <Button icon={Maximize} onClick={fit}>Fit</Button>
        </div>
        <svg className="graph-minimap" width="105" height="72" viewBox={`0 0 ${layout.width} ${layout.height}`} aria-hidden="true">
            {layout.points.map(point => <circle key={point.id} cx={point.x} cy={point.y + 30}
                r={selection?.id === point.id ? 18 : 12} className={category(point.node.node)} />)}
        </svg>
    </div>;
}

function graphSvg(tree, depth) {
    const layout = treeLayout(tree, depth);
    const theme = getComputedStyle(document.documentElement);
    const token = name => theme.getPropertyValue(name).trim();
    const escape = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
    const edges = layout.edges.map(([parent, child]) =>
        `<path d="M${parent.x} ${parent.y + 60} C${parent.x} ${parent.y + 85}, ${child.x} ${child.y - 25}, ${child.x} ${child.y}" fill="none" stroke="${token('--graph-edge')}"/>`);
    const nodes = layout.points.map(item =>
        `<g transform="translate(${item.x - 84} ${item.y})"><rect width="168" height="60" rx="5" fill="${token('--surface')}" stroke="${token('--border')}"/><text x="14" y="23" fill="${token('--blue-ink')}">${escape(item.node.node)}</text><text x="14" y="44" fill="${token('--text')}">${escape(String(label(item.node) || `Line ${item.node.span.start.line}`).slice(0, 21))}</text></g>`);
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${layout.width} ${layout.height}" font-family="${escape(token('--mono'))}" font-size="12">${edges.join('')}${nodes.join('')}</svg>`;
}

export function SyntaxView({ ast, build, jump }) {
    const [tab, setTab] = useState('graph');
    const [query, setQuery] = useState('');
    const [depth, setDepth] = useState(4);
    const [selected, setSelected] = useState(null);
    const tree = useMemo(() => astTree(ast), [ast]);
    const nodes = useMemo(() => flatten(tree), [tree]);
    const deepest = nodes.reduce((maximum, item) => Math.max(maximum, item.depth), 0);
    const matches = query.trim() ? new Set(nodes.filter(item =>
        `${item.node.node} ${label(item.node)}`.toLowerCase().includes(query.toLowerCase().trim())).map(item => item.id)) : null;
    const selectedNode = nodes.find(item => item.id === selected) ?? nodes[0];
    const node = selectedNode.node;
    const select = item => setSelected(item.id);
    return <div className="stack">
        <PageHeading title="Syntax tree" description="Explore the abstract syntax tree produced by the recursive-descent parser.">
            <Search label="Search nodes" value={query} onChange={setQuery} />
            <Segments label="AST view" value={tab} onChange={setTab} options={ [['graph', 'Graph', GitFork], ['code', 'Code', Braces]] } />
            {tab === 'graph' ? <DownloadButton name="ast.svg" data={graphSvg(tree, depth)} mime="image/svg+xml">Export SVG</DownloadButton> :
                <ArtifactLink build={build} name="ast.json">Export JSON</ArtifactLink>}
        </PageHeading>
        <div className="detail-strip">
            <div className="inline"><Pill tone="blue">Declarations</Pill><Pill tone="amber">Statements</Pill>
                <Pill tone="green">Expressions</Pill><Pill tone="violet">Leaves</Pill></div>
            <div className="inline"><code>{nodes.length} nodes, depth {deepest}</code>
                <label className="inline depth-control">Show depth <select value={Math.min(depth, deepest)} onChange={event => setDepth(Number(event.target.value))}>
                    {Array.from({ length: deepest + 1 }, (_, index) => <option key={index}>{index}</option>)}
                </select></label></div>
        </div>
        {matches && <div className="inline search-results">
            <span>{matches.size} matching nodes</span>
            {[...matches].slice(0, 8).map(id => {
                const item = nodes.find(entry => entry.id === id);
                return <Button key={id} onClick={() => {
                    setDepth(value => Math.max(value, item.depth));
                    select(item);
                }}>{item.node.node} {label(item.node)}</Button>;
            })}
        </div>}
        <div className="split inspector-split">
            <Panel title={tab === 'graph' ? 'AST graph' : 'AST outline'} icon={tab === 'graph' ? GitFork : Code2}
                actions={tab === 'code' && <ArtifactLink build={build} name="ast.txt">Download tree</ArtifactLink>}>
                {tab === 'graph' ? <Graph tree={tree} depth={depth} matches={matches} selection={selectedNode} onSelect={select} />
                    : <AstOutline key={depth} tree={tree} depth={depth} query={query} selection={selectedNode} onSelect={select} />}
            </Panel>
            <Panel title="Node inspector" icon={ScanLine}>
                <div className="panel-body stack">
                    <div className="well"><Pill tone="blue">{node.node}</Pill><h3>{label(node) || node.node}</h3></div>
                    <dl className="info-list">
                        <div><dt>Source span</dt><dd>{node.span ? `Line ${node.span.start.line}, col ${node.span.start.column}` : '—'}</dd></div>
                        <div><dt>Child nodes</dt><dd>{selectedNode.children.length}</dd></div>
                        <div><dt>Depth</dt><dd>{selectedNode.depth}</dd></div>
                        {node.data_type && <div><dt>Declared type</dt><dd>{node.data_type}</dd></div>}
                        {node.return_type && <div><dt>Return type</dt><dd>{node.return_type}</dd></div>}
                    </dl>
                    {node.span && <Button icon={Code2} onClick={() => jump(node.span.start.line)}>Focus in source</Button>}
                </div>
            </Panel>
        </div>
        <Disclosure title="AST JSON representation" meta={<code>{nodes.length} nodes</code>}>
            <div className="inline"><CopyButton text={JSON.stringify(ast, null, 2)} label="Copy JSON" />
                <ArtifactLink build={build} name="ast.json">Export JSON</ArtifactLink></div>
            <pre className="json-preview">{JSON.stringify(ast, null, 2)}</pre>
        </Disclosure>
    </div>;
}
