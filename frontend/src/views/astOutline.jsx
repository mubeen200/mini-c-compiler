import { useMemo, useState } from 'react';
import { ChevronRight } from 'lucide-react';
import { Empty } from '../ui.jsx';

export function astTree(node, id = 'root', depth = 0, parentId = null) {
    const children = Object.entries(node).flatMap(([name, value]) =>
        (Array.isArray(value) ? value : [value]).flatMap((child, index) => child?.node ?
            [astTree(child, `${id}.${name}.${index}`, depth + 1, id)] : []));
    return { id, parentId, node, depth, children };
}

export function flattenAst(tree) {
    const nodes = [];
    function visit(item) {
        nodes.push(item);
        item.children.forEach(visit);
    }
    visit(tree);
    return nodes;
}

export function astLabel(node) {
    if (node.name != null) return String(node.name);
    if (node.operator != null) return String(node.operator);
    const value = node.value;
    if (value == null) return '';
    if (typeof value === 'object') return '';
    return typeof value === 'string' ? JSON.stringify(value) : String(value);
}

export function astCategory(node) {
    if (node === 'Program' || node.endsWith('Declaration') || node === 'Parameter') return 'declaration';
    if (['Block', 'Return', 'While', 'For', 'If', 'ExpressionStatement', 'EmptyStatement'].includes(node)) return 'statement';
    if (node === 'Literal' || node === 'Identifier') return 'leaf';
    return 'expression';
}

export function AstOutline({ tree, query = '', depth = 6, selection, onSelect, showTypeBadges = false }) {
    const [closed, setClosed] = useState(new Set());
    const [opened, setOpened] = useState(new Set());
    const visible = useMemo(() => {
        const filter = query.trim().toLowerCase();
        if (!filter) return null;
        const matched = new Set();
        for (const item of flattenAst(tree)) {
            const typeText = item.node.inferred_type ?? item.node.data_type ?? item.node.return_type ?? '';
            if (`${item.node.node} ${astLabel(item.node)} ${typeText}`.toLowerCase().includes(filter)) {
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
                    <b className={astCategory(item.node.node)}>{item.node.node}</b>
                    {astLabel(item.node) && <code>{astLabel(item.node)}</code>}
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
