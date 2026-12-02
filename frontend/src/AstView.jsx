import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Braces, ChevronRight, Code2, FoldVertical, GitFork, Maximize, Minus, Plus, ScanLine, UnfoldVertical } from 'lucide-react';
import { ArtifactLink, Button, CopyButton, Disclosure, DownloadButton, Empty, PageHeading, Panel, Pill, Search, Segments } from './ui.jsx';
import { SourceSnippet } from './views/shared.jsx';

export function astTree(node, id = 'root', depth = 0, parentId = null) {
    const children = Object.entries(node).flatMap(([name, value]) =>
        (Array.isArray(value) ? value : [value]).flatMap((child, index) => child?.node ?
            [astTree(child, `${id}.${name}.${index}`, depth + 1, id)] : []));
    return { id, parentId, node, depth, children };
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

function isExpandedNode(item, depth, expanded, collapsed) {
    if (!item.children.length) return false;
    if (collapsed.has(item.id)) return false;
    return item.depth < depth || expanded.has(item.id);
}

function treeLayout(tree, depth, expanded = new Set(), collapsed = new Set()) {
    const points = [];
    const edges = [];
    let column = 0;
    let deepest = 0;
    function position(item) {
        const showChildren = isExpandedNode(item, depth, expanded, collapsed);
        const children = showChildren ? item.children.map(position) : [];
        const x = children.length ? (children[0].x + children.at(-1).x) / 2 : 108 + 184 * column++;
        const y = 40 + item.depth * 108;
        const point = {
            ...item,
            x,
            y,
            expanded: showChildren,
            hiddenChildren: !showChildren ? item.children.length : 0,
        };
        deepest = Math.max(deepest, item.depth);
        points.push(point);
        for (const child of children) edges.push([point, child]);
        return point;
    }
    position(tree);
    return {
        points,
        edges,
        width: Math.max(640, 184 * column + 36),
        height: Math.max(460, deepest * 108 + 132),
    };
}

export function AstOutline({ tree, query = '', depth = 6, selection, onSelect, showTypeBadges = false }) {
    const [closed, setClosed] = useState(new Set());
    const [opened, setOpened] = useState(new Set());
    const visible = useMemo(() => {
        const filter = query.trim().toLowerCase();
        if (!filter) return null;
        const matched = new Set();
        for (const item of flatten(tree)) {
            const typeText = item.node.inferred_type ?? item.node.data_type ?? item.node.return_type ?? '';
            if (`${item.node.node} ${label(item.node)} ${typeText}`.toLowerCase().includes(filter)) {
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
        const nodeType = item.node.inferred_type ?? item.node.data_type ?? item.node.return_type ?? '';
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
                    {nodeType && (showTypeBadges
                        ? <span className="type-badge">{nodeType}</span>
                        : <small>{nodeType}</small>)}
                    {item.node.span && <small>Ln {item.node.span.start.line}, Col {item.node.span.start.column}</small>}
                </button>
            </div>
            {hasChildren && expanded && <ul>{item.children.map(row)}</ul>}
        </li>;
    }
    return visible?.size === 0 ? <Empty>No nodes match this search.</Empty> :
        <ul className="ast-outline">{row(tree)}</ul>;
}

function Graph({ tree, depth, expanded, collapsed, onToggleNode, selection, onSelect, matches }) {
    const viewport = useRef(null);
    const drag = useRef(null);
    const [zoom, setZoom] = useState(1);
    const [camera, setCamera] = useState({ left: 0, top: 0, width: 640, height: 460 });
    const layout = useMemo(() => treeLayout(tree, depth, expanded, collapsed), [tree, depth, expanded, collapsed]);

    const syncCamera = useCallback(() => {
        const el = viewport.current;
        if (!el) return;
        setCamera({
            left: el.scrollLeft / zoom,
            top: el.scrollTop / zoom,
            width: el.clientWidth / zoom,
            height: el.clientHeight / zoom,
        });
    }, [zoom]);

    useEffect(() => {
        if (viewport.current) {
            viewport.current.scrollLeft = Math.max(0, (layout.width * zoom - viewport.current.clientWidth) / 2);
            syncCamera();
        }
    }, [layout.width, syncCamera]);

    useEffect(() => {
        syncCamera();
    }, [zoom, syncCamera]);

    useEffect(() => {
        const el = viewport.current;
        if (!el) return;
        function onWheel(event) {
            if (!event.ctrlKey && !event.metaKey) return;
            event.preventDefault();
            const delta = event.deltaY < 0 ? 0.12 : -0.12;
            setZoom(prev => {
                const next = Math.max(0.25, Math.min(2, Math.round((prev + delta) * 100) / 100));
                const rect = el.getBoundingClientRect();
                const cursorX = event.clientX - rect.left;
                const cursorY = event.clientY - rect.top;
                const worldX = (el.scrollLeft + cursorX) / prev;
                const worldY = (el.scrollTop + cursorY) / prev;
                requestAnimationFrame(() => {
                    el.scrollTo(worldX * next - cursorX, worldY * next - cursorY);
                    syncCamera();
                });
                return next;
            });
        }
        el.addEventListener('wheel', onWheel, { passive: false });
        return () => el.removeEventListener('wheel', onWheel);
    }, [syncCamera]);

    function fit() {
        if (!viewport.current) return;
        const scaleX = viewport.current.clientWidth / layout.width;
        const scaleY = viewport.current.clientHeight / layout.height;
        setZoom(Math.max(0.25, Math.min(1, Math.min(scaleX, scaleY))));
        viewport.current.scrollTo(0, 0);
    }

    function centerNode(point) {
        const el = viewport.current;
        if (!el) return;
        el.scrollTo({
            left: Math.max(0, point.x * zoom - el.clientWidth / 2),
            top: Math.max(0, (point.y + 30) * zoom - el.clientHeight / 2),
            behavior: 'smooth',
        });
    }

    function panFromMinimap(event) {
        const el = viewport.current;
        if (!el) return;
        const rect = event.currentTarget.getBoundingClientRect();
        const relX = (event.clientX - rect.left) / rect.width;
        const relY = (event.clientY - rect.top) / rect.height;
        el.scrollTo(
            Math.max(0, relX * layout.width * zoom - el.clientWidth / 2),
            Math.max(0, relY * layout.height * zoom - el.clientHeight / 2),
        );
        syncCamera();
    }

    return <div className="graph-wrap">
        <div className="graph-viewport" ref={viewport}
            onScroll={syncCamera}
            onPointerDown={event => {
                if (event.target.closest('[data-node]') || event.button !== 0) return;
                drag.current = [event.clientX, event.clientY, event.currentTarget.scrollLeft, event.currentTarget.scrollTop];
                event.currentTarget.setPointerCapture(event.pointerId);
            }}
            onPointerMove={event => {
                if (drag.current) {
                    const [x, y, left, top] = drag.current;
                    event.currentTarget.scrollTo(left + x - event.clientX, top + y - event.clientY);
                }
            }}
            onPointerUp={() => { drag.current = null; }}
            onPointerCancel={() => { drag.current = null; }}
        >
            <svg width={layout.width * zoom} height={layout.height * zoom} viewBox={`0 0 ${layout.width} ${layout.height}`}
                aria-label="Syntax tree graph">
                {layout.edges.map(([parent, child]) => <path key={child.id}
                    d={`M${parent.x} ${parent.y + 60} C${parent.x} ${parent.y + 84}, ${child.x} ${child.y - 24}, ${child.x} ${child.y}`}
                    className={selection?.id === child.id || selection?.id === parent.id ? 'graph-edge active' : 'graph-edge'} />)}
                {layout.points.map(item => <g key={item.id} data-node={item.id} role="button" tabIndex="0"
                    aria-label={`${item.node.node} ${label(item.node)}`}
                    aria-pressed={selection?.id === item.id}
                    onClick={() => onSelect(item)}
                    onDoubleClick={() => centerNode(item)}
                    onKeyDown={event => {
                        if (event.key === 'Enter' || event.key === ' ') {
                            event.preventDefault();
                            onSelect(item);
                        }
                    }}
                    transform={`translate(${item.x - 82} ${item.y})`}
                    className={`graph-node ${selection?.id === item.id ? 'active' : ''} ${matches && !matches.has(item.id) ? 'muted' : ''}`}>
                    <rect className="graph-card" width="164" height="60" rx="10" />
                    <circle cx="14" cy="19" r="3.5" className={category(item.node.node)} />
                    <text x="24" y="23" className="graph-kind">{item.node.node}</text>
                    <text x="14" y="44" className="graph-value">{String(label(item.node) || `Line ${item.node.span?.start.line}`).slice(0, 22)}</text>
                    {item.children.length > 0 && (
                        <g className={`graph-branch-badge ${item.hiddenChildren > 0 ? 'collapsed' : 'expanded'}`}
                            transform="translate(82 60)"
                            onClick={event => {
                                event.stopPropagation();
                                onToggleNode(item);
                            }}>
                            <rect x="-17" y="-9" width="34" height="18" rx="9" />
                            <text y="3.5" textAnchor="middle">{item.hiddenChildren > 0 ? `+${item.hiddenChildren}` : '−'}</text>
                        </g>
                    )}
                </g>)}
            </svg>
        </div>
        <div className="graph-controls">
            <Button icon={Minus} aria-label="Zoom out" onClick={() => setZoom(value => Math.max(0.25, Math.round((value - 0.15) * 100) / 100))} />
            <button type="button" className="zoom-readout" title="Reset zoom to 100%" onClick={() => setZoom(1)}>
                <code>{Math.round(zoom * 100)}%</code>
            </button>
            <Button icon={Plus} aria-label="Zoom in" onClick={() => setZoom(value => Math.min(2, Math.round((value + 0.15) * 100) / 100))} />
            <Button icon={Maximize} onClick={fit}>Fit</Button>
        </div>
        <svg className="graph-minimap" width="128" height="84" viewBox={`0 0 ${layout.width} ${layout.height}`}
            role="img" aria-label="AST minimap — click to pan"
            onPointerDown={event => {
                if (event.button !== 0) return;
                event.currentTarget.setPointerCapture(event.pointerId);
                panFromMinimap(event);
            }}
            onPointerMove={event => {
                if (event.buttons === 1) panFromMinimap(event);
            }}>
            {layout.edges.map(([parent, child]) => <line key={child.id} x1={parent.x} y1={parent.y + 30}
                x2={child.x} y2={child.y + 30} stroke="var(--graph-edge)" strokeWidth="4" opacity="0.45" />)}
            {layout.points.map(point => <circle key={point.id} cx={point.x} cy={point.y + 30}
                r={selection?.id === point.id ? 20 : 12} className={category(point.node.node)} />)}
            <rect className="minimap-viewport"
                x={Math.max(0, camera.left)}
                y={Math.max(0, camera.top)}
                width={Math.min(layout.width, camera.width)}
                height={Math.min(layout.height, camera.height)}
                rx="12" />
        </svg>
    </div>;
}

function graphSvg(tree, depth, expanded, collapsed) {
    const layout = treeLayout(tree, depth, expanded, collapsed);
    const theme = getComputedStyle(document.documentElement);
    const token = name => theme.getPropertyValue(name).trim();
    const escape = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
    const dotColor = kind => ({
        declaration: token('--blue-ink'),
        statement: token('--graph-statement'),
        expression: token('--graph-expression'),
        leaf: token('--violet'),
    })[category(kind)] ?? token('--blue-ink');

    const edges = layout.edges.map(([parent, child]) =>
        `<path d="M${parent.x} ${parent.y + 60} C${parent.x} ${parent.y + 84}, ${child.x} ${child.y - 24}, ${child.x} ${child.y}" fill="none" stroke="${token('--graph-edge')}" stroke-width="1.5"/>`);
    const nodes = layout.points.map(item =>
        `<g transform="translate(${item.x - 82} ${item.y})">` +
        `<rect width="164" height="60" rx="10" fill="${token('--surface')}" stroke="${token('--border')}" stroke-width="1.25"/>` +
        `<circle cx="14" cy="19" r="3.5" fill="${dotColor(item.node.node)}"/>` +
        `<text x="24" y="23" fill="${token('--secondary')}" font-family="sans-serif" font-weight="600" font-size="11">${escape(item.node.node)}</text>` +
        `<text x="14" y="44" fill="${token('--text')}">${escape(String(label(item.node) || `Line ${item.node.span?.start.line ?? ''}`).slice(0, 21))}</text>` +
        `</g>`);
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${layout.width} ${layout.height}" font-family="${escape(token('--mono'))}" font-size="12">` +
        `<rect width="100%" height="100%" fill="${token('--gutter')}"/>${edges.join('')}${nodes.join('')}</svg>`;
}

export function SyntaxView({ ast, build, source, jump }) {
    const [tab, setTab] = useState('graph');
    const [query, setQuery] = useState('');
    const [depth, setDepth] = useState(4);
    const [selected, setSelected] = useState(null);
    const [expanded, setExpanded] = useState(() => new Set());
    const [collapsed, setCollapsed] = useState(() => new Set());

    const tree = useMemo(() => astTree(ast), [ast]);
    const nodes = useMemo(() => flatten(tree), [tree]);
    const byId = useMemo(() => new Map(nodes.map(item => [item.id, item])), [nodes]);
    const deepest = nodes.reduce((maximum, item) => Math.max(maximum, item.depth), 0);
    const matches = query.trim() ? new Set(nodes.filter(item =>
        `${item.node.node} ${label(item.node)}`.toLowerCase().includes(query.toLowerCase().trim())).map(item => item.id)) : null;
    const selectedNode = byId.get(selected) ?? nodes[0];
    const node = selectedNode.node;
    const select = item => setSelected(item.id);

    const breadcrumbs = useMemo(() => {
        const trail = [];
        let cursor = selectedNode;
        while (cursor) {
            trail.unshift(cursor);
            cursor = cursor.parentId ? byId.get(cursor.parentId) : null;
        }
        return trail;
    }, [selectedNode, byId]);

    const toggleNode = useCallback(item => {
        const currentlyExpanded = isExpandedNode(item, depth, expanded, collapsed);
        if (currentlyExpanded) {
            setCollapsed(prev => new Set(prev).add(item.id));
            setExpanded(prev => { const next = new Set(prev); next.delete(item.id); return next; });
        } else {
            setExpanded(prev => new Set(prev).add(item.id));
            setCollapsed(prev => { const next = new Set(prev); next.delete(item.id); return next; });
        }
    }, [depth, expanded, collapsed]);

    const selectedExpanded = isExpandedNode(selectedNode, depth, expanded, collapsed);
    const spanLen = node.span && node.span.start.line === node.span.end.line
        ? Math.max(1, node.span.end.column - node.span.start.column)
        : Math.max(1, String(label(node)).length || 1);

    return <div className="stack">
        <PageHeading title="Syntax tree" description="Interactive AST graph with subtree expansion, minimap panning, and outline search.">
            <Search label="Search nodes" value={query} onChange={setQuery} />
            <Segments label="AST view" value={tab} onChange={setTab} options={[['graph', 'Graph', GitFork], ['code', 'Code', Braces]]} />
            {tab === 'graph' ? <DownloadButton name="ast.svg" data={graphSvg(tree, depth, expanded, collapsed)} mime="image/svg+xml">Export SVG</DownloadButton> :
                <ArtifactLink build={build} name="ast.json">Export JSON</ArtifactLink>}
        </PageHeading>
        <div className="detail-strip">
            <div className="inline"><Pill tone="blue">Declarations</Pill><Pill tone="amber">Statements</Pill>
                <Pill tone="green">Expressions</Pill><Pill tone="violet">Leaves</Pill></div>
            <div className="inline">
                <code>{nodes.length} nodes, depth {deepest}</code>
                <label className="inline depth-control">Show depth <select value={Math.min(depth, deepest)} onChange={event => {
                    setDepth(Number(event.target.value));
                    setExpanded(new Set());
                    setCollapsed(new Set());
                }}>
                    {Array.from({ length: deepest + 1 }, (_, index) => <option key={index}>{index}</option>)}
                </select></label>
            </div>
        </div>
        {matches && <div className="inline search-results">
            <span>{matches.size} matching nodes</span>
            {[...matches].slice(0, 8).map(id => {
                const item = byId.get(id);
                return item && <Button key={id} onClick={() => {
                    setDepth(value => Math.max(value, item.depth));
                    setCollapsed(new Set());
                    select(item);
                }}>{item.node.node} {label(item.node)}</Button>;
            })}
        </div>}
        <div className="split inspector-split">
            <Panel title={tab === 'graph' ? 'AST graph' : 'AST outline'} icon={tab === 'graph' ? GitFork : Code2}
                actions={tab === 'code'
                    ? <ArtifactLink build={build} name="ast.txt">Download tree</ArtifactLink>
                    : <small className="graph-hint">Ctrl+scroll to zoom · Double-click node to center</small>}>
                {tab === 'graph'
                    ? <Graph tree={tree} depth={depth} expanded={expanded} collapsed={collapsed}
                        onToggleNode={toggleNode} matches={matches} selection={selectedNode} onSelect={select} />
                    : <AstOutline key={depth} tree={tree} depth={depth} query={query} selection={selectedNode} onSelect={select} />}
            </Panel>
            <Panel title="Node inspector" icon={ScanLine}>
                <div className="panel-body stack">
                    <nav className="ast-breadcrumbs" aria-label="AST ancestor path">
                        {breadcrumbs.map((crumb, idx) => <span className="crumb-segment" key={crumb.id}>
                            {idx > 0 && <ChevronRight size={12} aria-hidden="true" />}
                            <button type="button" className={`crumb-btn ${crumb.id === selectedNode.id ? 'current' : ''}`}
                                onClick={() => select(crumb)}>
                                {crumb.node.node}
                            </button>
                        </span>)}
                    </nav>
                    <div className="inspection-subject">
                        <div className="spread">
                            <h3>{label(node) || node.node}</h3>
                            <Pill tone={category(node.node) === 'declaration' ? 'blue' : category(node.node) === 'statement' ? 'amber' : category(node.node) === 'leaf' ? 'violet' : 'green'}>
                                {category(node.node)}
                            </Pill>
                        </div>
                        {label(node) && <span>{node.node}</span>}
                    </div>
                    {node.span && <SourceSnippet source={source} line={node.span.start.line} column={node.span.start.column}
                        length={spanLen} onJump={jump} />}
                    <dl className="info-list">
                        <div><dt>Source span</dt><dd>{node.span ? `Line ${node.span.start.line}, col ${node.span.start.column}` : '—'}</dd></div>
                        <div><dt>Child nodes</dt><dd>{selectedNode.children.length}</dd></div>
                        <div><dt>Depth</dt><dd>{selectedNode.depth}</dd></div>
                        {node.data_type && <div><dt>Declared type</dt><dd>{node.data_type}</dd></div>}
                        {node.return_type && <div><dt>Return type</dt><dd>{node.return_type}</dd></div>}
                    </dl>
                    <div className="inline">
                        {node.span && <Button icon={Code2} onClick={() => jump(node.span.start.line)}>Focus in source</Button>}
                        {tab === 'graph' && selectedNode.children.length > 0 && (
                            <Button icon={selectedExpanded ? FoldVertical : UnfoldVertical} onClick={() => toggleNode(selectedNode)}>
                                {selectedExpanded ? 'Collapse' : 'Expand'}
                            </Button>
                        )}
                    </div>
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
