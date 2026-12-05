import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowRight, Code2, GitBranch, Layers, Link2, Maximize, Minus, Plus, Split, Table2, Trash2 } from 'lucide-react';
import { ArtifactLink, Button, Empty, PageHeading, Panel, Segments, Table } from '../ui.jsx';
import { ArtifactCode, instructionIndex, valueText } from './shared.jsx';

const operand = value => value ? `${valueText(value.value)}${value.data_type ? ` : ${value.data_type}` : ''}` : '—';

function OperandToken({ op, names }) {
    if (!op) return null;
    const raw = valueText(op.value);
    const kind = op.kind ?? 'constant';
    const display = kind === 'symbol' && names?.has(raw) ? names.get(raw) : raw;
    return <span className={`tac-op tac-op-${kind}`} title={op.data_type ? `${kind} (${raw}) : ${op.data_type}` : `${kind} (${raw})`}>
        {display}
        {op.data_type && <span className="tac-op-type">:{op.data_type}</span>}
    </span>;
}

function FormattedTacLine({ instr, names }) {
    if (!instr) return null;
    const { operator, arg1, arg2, result } = instr;

    if (operator === 'label') {
        return <code className="tac-formatted"><OperandToken op={result} names={names} /><span className="tac-punct">:</span></code>;
    }
    if (operator === 'jump') {
        return <code className="tac-formatted"><span className="tac-kw">jump</span> <OperandToken op={result} names={names} /></code>;
    }
    if (operator === 'branch_false') {
        return <code className="tac-formatted">
            <span className="tac-kw">branch_false</span> <OperandToken op={arg1} names={names} /> <span className="tac-punct">→</span> <OperandToken op={result} names={names} />
        </code>;
    }
    if (operator === 'return') {
        return <code className="tac-formatted">
            <span className="tac-kw">return</span>{arg1 && <> <OperandToken op={arg1} names={names} /></>}
        </code>;
    }
    if (operator === 'move') {
        return <code className="tac-formatted">
            <OperandToken op={result} names={names} /> <span className="tac-punct">=</span> <OperandToken op={arg1} names={names} />
        </code>;
    }
    if (operator === 'call') {
        return <code className="tac-formatted">
            {result && <><OperandToken op={result} names={names} /> <span className="tac-punct">=</span> </>}
            <span className="tac-kw">call</span> <OperandToken op={arg1} names={names} />
            {arg2 && <span className="tac-punct"> ({valueText(arg2.value)} args)</span>}
        </code>;
    }
    if (arg1 && arg2 && result) {
        return <code className="tac-formatted">
            <OperandToken op={result} names={names} /> <span className="tac-punct">=</span> <OperandToken op={arg1} names={names} /> <span className="tac-kw">{operator}</span> <OperandToken op={arg2} names={names} />
        </code>;
    }
    return <code className="tac-formatted">
        {result && <><OperandToken op={result} names={names} /> <span className="tac-punct">=</span> </>}
        <span className="tac-kw">{operator}</span>
        {arg1 && <> <OperandToken op={arg1} names={names} /></>}
        {arg2 && <><span className="tac-punct">,</span> <OperandToken op={arg2} names={names} /></>}
    </code>;
}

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
            if (target !== undefined) {
                const isLoop = target <= index;
                edges.push([index, target, isLoop ? 'loop' : last.operator === 'branch_false' ? 'false' : 'jump']);
            }
        }
    });
    return { blocks, edges };
}

function ControlFlow({ rows, optimization, names }) {
    const sections = [...new Set(rows.map(row => row.section))];
    const [section, setSection] = useState(sections[0]);
    const [selected, setSelected] = useState(0);
    const [zoom, setZoom] = useState(1);

    const { blocks, edges } = useMemo(() => flowBlocks(rows.filter(row => row.section === section)), [rows, section]);
    const cardW = 240;
    const cardH = 58;
    const cardX = 110;
    const offset = 96;
    const cardTop = index => 24 + offset * index;
    const svgWidth = 490;
    const svgHeight = Math.max(240, offset * blocks.length + 36);
    const block = blocks[selected];

    const outgoing = edges.filter(([from]) => from === selected);
    const incoming = edges.filter(([, to]) => to === selected);

    const arrowDefs = [
        ['next', 'var(--graph-edge)'],
        ['true', 'var(--green)'],
        ['false', 'var(--amber)'],
        ['jump', 'var(--blue-ink)'],
        ['loop', 'var(--violet)'],
    ];

    let rightLane = 0;
    let leftLane = 0;

    return <Panel title="Control-flow graph" icon={GitBranch} actions={<div className="inline">
        <span className="metadata">{optimization ? 'optimized TAC' : 'original TAC'}</span>
        <select aria-label="Control-flow section" value={section} onChange={event => { setSection(event.target.value); setSelected(0); }}>
            {sections.map(id => <option key={id} value={id}>{names.get(id) ?? id}</option>)}
        </select>
    </div>}>
        <div className="detail-strip cfg-legend">
            <div className="inline">
                <span className="cfg-key next">Next</span>
                <span className="cfg-key true">True branch</span>
                <span className="cfg-key false">False branch</span>
                <span className="cfg-key jump">Jump</span>
                <span className="cfg-key loop">Loop back-edge</span>
            </div>
            <div className="inline">
                <Button icon={Minus} aria-label="Zoom out CFG" onClick={() => setZoom(v => Math.max(0.6, Math.round((v - 0.15) * 100) / 100))} />
                <code>{Math.round(zoom * 100)}%</code>
                <Button icon={Plus} aria-label="Zoom in CFG" onClick={() => setZoom(v => Math.min(1.5, Math.round((v + 0.15) * 100) / 100))} />
                <Button icon={Maximize} onClick={() => setZoom(1)}>Reset</Button>
            </div>
        </div>
        <div className="split equal flow-layout">
            <div className="flow-viewport">
                <svg width={svgWidth * zoom} height={svgHeight * zoom} viewBox={`0 0 ${svgWidth} ${svgHeight}`} aria-label="TAC basic blocks">
                    <defs>
                        {arrowDefs.map(([kind, color]) => (
                            <marker key={kind} id={`cfg-arrow-${kind}`} markerWidth="8" markerHeight="8" refX="6.5" refY="4" orient="auto" markerUnits="userSpaceOnUse">
                                <path d="M0 0.5 L7 4 L0 7.5" fill="none" stroke={color} strokeWidth="1.6" strokeLinejoin="round" />
                            </marker>
                        ))}
                    </defs>
                    {edges.map(([from, to, kind], index) => {
                        const active = from === selected || to === selected;
                        if (kind === 'loop') {
                            const laneX = Math.max(24, cardX - 38 - (leftLane++ % 3) * 24);
                            const y1 = cardTop(from) + cardH / 2;
                            const y2 = cardTop(to) + cardH / 2;
                            return <g key={index} className={`cfg-edge-group ${active ? 'active' : ''}`}>
                                <path d={`M${cardX} ${y1} C${laneX} ${y1}, ${laneX} ${y2}, ${cardX - 2} ${y2}`}
                                    className={`cfg-edge cfg-edge-${kind}`} markerEnd={`url(#cfg-arrow-${kind})`} />
                                <text x={laneX + 4} y={(y1 + y2) / 2} className="cfg-edge-label cfg-label-loop">loop</text>
                            </g>;
                        }
                        const isDirect = to === from + 1 && (kind === 'next' || kind === 'true');
                        if (isDirect) {
                            const x = cardX + cardW / 2;
                            const y1 = cardTop(from) + cardH;
                            const y2 = cardTop(to);
                            return <g key={index} className={`cfg-edge-group ${active ? 'active' : ''}`}>
                                <path d={`M${x} ${y1} V${y2 - 3}`} className={`cfg-edge cfg-edge-${kind}`} markerEnd={`url(#cfg-arrow-${kind})`} />
                                {kind === 'true' && <text x={x + 8} y={(y1 + y2) / 2 + 3} className="cfg-edge-label cfg-label-true">true</text>}
                            </g>;
                        }
                        const laneX = Math.min(svgWidth - 26, cardX + cardW + 44 + (rightLane++ % 4) * 26);
                        const y1 = cardTop(from) + cardH / 2;
                        const y2 = cardTop(to) + cardH / 2;
                        return <g key={index} className={`cfg-edge-group ${active ? 'active' : ''}`}>
                            <path d={`M${cardX + cardW} ${y1} C${laneX} ${y1}, ${laneX} ${y2}, ${cardX + cardW + 2} ${y2}`}
                                className={`cfg-edge cfg-edge-${kind}`} markerEnd={`url(#cfg-arrow-${kind})`} />
                            <text x={laneX - 22} y={(y1 + y2) / 2 + 3} className={`cfg-edge-label cfg-label-${kind}`}>{kind}</text>
                        </g>;
                    })}
                    {blocks.map((items, index) => {
                        const isEntry = index === 0;
                        const isExit = items.at(-1).operator === 'return';
                        const badge = isEntry ? 'ENTRY' : isExit ? 'EXIT' : `${items.length} ops`;
                        return <g key={index} transform={`translate(${cardX} ${cardTop(index)})`}
                            role="button" tabIndex="0" className={`graph-node ${selected === index ? 'active' : ''}`}
                            aria-label={`Basic block ${index + 1}`} aria-pressed={selected === index}
                            onClick={() => setSelected(index)} onKeyDown={event => {
                                if (['Enter', ' '].includes(event.key)) { event.preventDefault(); setSelected(index); }
                            }}>
                            <rect className="graph-card" width={cardW} height={cardH} rx="10" />
                            <text x="14" y="22" className="graph-kind">Block {index + 1}</text>
                            <text x={cardW - 14} y="22" textAnchor="end" className={`cfg-badge-text ${isEntry ? 'entry' : isExit ? 'exit' : ''}`}>{badge}</text>
                            <text x="14" y="43" className="graph-value">TAC #{items[0].index}–#{items.at(-1).index} ({items.at(-1).operator})</text>
                        </g>;
                    })}
                </svg>
            </div>
            <div className="panel-body stack">
                <div className="spread">
                    <h3>Basic block {selected + 1}</h3>
                    {block && <span className="metadata">{block.length} instr</span>}
                </div>
                {block && <div className="flow-instructions">
                    {block.map(row => <div key={row.index} className="flow-instruction-row">
                        <code className="flow-idx">#{row.index}</code>
                        <FormattedTacLine instr={row} names={names} />
                    </div>)}
                </div>}
                <div className="cfg-edges-meta">
                    <div><small>Incoming:</small> <code>{incoming.map(([from, , kind]) => `B${from + 1} (${kind})`).join(', ') || 'Entry'}</code></div>
                    <div><small>Outgoing:</small> <code>{outgoing.map(([, to, kind]) => `${kind} → B${to + 1}`).join(', ') || 'Return / exit'}</code></div>
                </div>
            </div>
        </div>
    </Panel>;
}

export function TacView({ build, intermediate, optimization, initial, jump }) {
    const [mode, setMode] = useState(initial);
    const [variant, setVariant] = useState(optimization ? 'optimized' : 'original');
    const [selected, setSelected] = useState(null);
    const [rule, setRule] = useState('all');
    const [syncScroll, setSyncScroll] = useState(true);

    const origPanelRef = useRef(null);
    const optPanelRef = useRef(null);
    const syncingRef = useRef(false);

    const before = intermediate.quadruples;
    const after = optimization?.after_quadruples ?? [];
    const changes = optimization?.log ?? [];
    const rules = useMemo(() => [...new Set(changes.map(change => change.rule))], [changes]);
    const visible = useMemo(() => changes.filter(change => rule === 'all' || change.rule === rule), [changes, rule]);
    const rows = variant === 'optimized' ? after : before;
    const modes = [['original', 'Original', Code2], ...(optimization ? [['compare', 'Side by side', Split]] : []), ['quadruples', 'Quadruples', Table2], ['cfg', 'CFG graph', GitBranch]];
    const graph = mode === 'cfg';
    const change = selected === null ? null : changes[selected];
    const names = useMemo(() => new Map(intermediate.program.symbols.map(symbol => [symbol.symbol_id, symbol.name])), [intermediate]);
    const originalMarks = useMemo(() => new Map(changes.map(item => [item.original_index, item.after ? 'rewritten' : 'removed'])), [changes]);
    const optimizedGraph = optimization && variant === 'optimized';

    const delta = optimization ? after.length - before.length : 0;
    const pct = before.length ? ((delta / before.length) * 100).toFixed(1) : '0.0';

    useEffect(() => {
        if (mode !== 'compare' || !syncScroll) return;
        const left = origPanelRef.current?.querySelector('.code-block');
        const right = optPanelRef.current?.querySelector('.code-block');
        if (!left || !right) return;

        function bind(sourceEl, targetEl) {
            return () => {
                if (syncingRef.current) return;
                syncingRef.current = true;
                const maxSource = sourceEl.scrollHeight - sourceEl.clientHeight;
                const maxTarget = targetEl.scrollHeight - targetEl.clientHeight;
                if (maxSource > 0 && maxTarget > 0) {
                    targetEl.scrollTop = (sourceEl.scrollTop / maxSource) * maxTarget;
                }
                requestAnimationFrame(() => { syncingRef.current = false; });
            };
        }
        const onLeft = bind(left, right);
        const onRight = bind(right, left);
        left.addEventListener('scroll', onLeft, { passive: true });
        right.addEventListener('scroll', onRight, { passive: true });
        return () => {
            left.removeEventListener('scroll', onLeft);
            right.removeEventListener('scroll', onRight);
        };
    }, [mode, syncScroll, build.id]);

    const passes = <Passes build={build} optimization={optimization} changes={changes} rules={rules} rule={rule} setRule={setRule}
        visible={visible} selected={selected} setSelected={setSelected} change={change} names={names} jump={jump} />;

    return <div className="stack">
        <PageHeading number={initial === 'compare' ? '5' : '4'} title={initial === 'compare' ? 'Optimization' : 'Three-address code'}
            description={optimization
                ? changes.length
                    ? `${before.length} → ${after.length} instructions${delta < 0 ? ` (${pct}%)` : ''} · ${changes.length} ${changes.length === 1 ? 'rewrite' : 'rewrites'} by ${rules.length} ${rules.length === 1 ? 'rule' : 'rules'}`
                    : `${before.length} instructions · no rewrite applied to this program`
                : `${before.length} instructions`}>
            <Segments options={modes} value={mode} onChange={setMode} label="TAC view" />
            {mode === 'compare' && (
                <Button icon={Link2} className="toggle-button" aria-pressed={syncScroll} onClick={() => setSyncScroll(v => !v)}>
                    Sync scroll
                </Button>
            )}
            <ArtifactLink build={build} name={mode === 'compare' ? 'optimized_tac.txt' : 'tac.txt'}>Download TAC</ArtifactLink>
        </PageHeading>
        {initial === 'compare' && passes}
        {graph && <ControlFlow key={optimizedGraph ? 'optimized' : 'original'} rows={optimizedGraph ? after : before}
            optimization={optimizedGraph} names={names} />}
        {graph && optimization && <Segments options={[['original', 'Original'], ['optimized', 'Optimized']]} value={variant} onChange={setVariant} label="Graph version" />}
        {graph ? null : mode === 'quadruples' ? <Panel title="Quadruples" icon={Table2} actions={optimization &&
            <Segments options={[['original', 'Original'], ['optimized', 'Optimized']]} value={variant} onChange={setVariant} label="Quadruple version" />}>
            <Table label="TAC quadruples" headings={['#', 'Section', 'Operator', 'Argument 1', 'Argument 2', 'Result']}>
                {rows.map(row => <tr key={row.index} className={change?.original_index === row.index && variant === 'original' ? 'selected' : ''}>
                    <td>{row.index}</td>
                    <td><code>{names.get(row.section) ?? row.section}</code></td>
                    <td><code className="accent">{row.operator}</code></td>
                    <td><code>{operand(row.arg1)}</code></td>
                    <td><code>{operand(row.arg2)}</code></td>
                    <td><code>{operand(row.result)}</code></td>
                </tr>)}
            </Table>
        </Panel> : <div className={mode === 'compare' ? 'split equal' : ''}>
            <div ref={origPanelRef}>
                <Panel title="Original TAC" icon={Code2} actions={<div className="inline">
                    {mode === 'compare' && changes.length > 0 && <span className="diff-legend">
                        <span className="diff-dot rewritten" /> rewritten
                        <span className="diff-dot removed" /> removed
                    </span>}
                    <span className="metadata">{before.length} instr</span>
                </div>}>
                    <ArtifactCode build={build} name="tac.txt" lineNumbers={false} maxHeight="510px" focusInstruction={change?.original_index}
                        lineClass={mode === 'compare' ? line => originalMarks.get(instructionIndex(line)) : undefined} />
                </Panel>
            </div>
            {mode === 'compare' && <div ref={optPanelRef}>
                <Panel title="Optimized TAC" icon={Code2} actions={<span className="metadata">{after.length} instr</span>}>
                    <ArtifactCode build={build} name="optimized_tac.txt" lineNumbers={false} maxHeight="510px" />
                </Panel>
            </div>}
        </div>}
        {initial !== 'compare' && passes}
    </div>;
}

function Passes({ build, optimization, changes, rules, rule, setRule, visible, selected, setSelected, change, names, jump }) {
    return <>
        {optimization && <Panel title="Optimization passes & transformations" icon={Layers} actions={<div className="inline">
            <select aria-label="Filter optimization rule" value={rule} onChange={event => setRule(event.target.value)}>
                <option value="all">All rules ({changes.length})</option>
                {rules.map(name => <option key={name} value={name}>{name.replaceAll('_', ' ')}</option>)}
            </select>
            <ArtifactLink build={build} name="optimization_log.txt">Download log</ArtifactLink>
        </div>}>
            {visible.length ? <div className="change-list">{visible.map(item => {
                const index = changes.indexOf(item);
                return <button type="button" className={index === selected ? 'selected' : ''} key={index}
                    onClick={() => setSelected(index === selected ? null : index)}>
                    <span className={`change-rule ${item.after ? '' : 'removed'}`}>{item.rule.replaceAll('_', ' ')}</span>
                    <code className="change-inline">
                        <FormattedTacLine instr={item.before} names={names} />
                        <span className="change-arrow" aria-hidden="true">→</span>
                        {item.after ? <FormattedTacLine instr={item.after} names={names} /> : <span className="change-removed">removed</span>}
                    </code>
                    <span className="change-where">#{item.original_index} · pass {item.pass_number}</span>
                </button>;
            })}</div> : <Empty>This compilation recorded no matching transformations.</Empty>}
            {change && <div className="panel-body change-detail stack">
                <div className="tac-diff-grid">
                    <div className="tac-diff-card before">
                        <div className="tac-diff-head">
                            <h3>Before</h3>
                            <code>TAC #{change.original_index}</code>
                        </div>
                        <div className="tac-diff-code">
                            <FormattedTacLine instr={change.before} names={names} />
                        </div>
                    </div>
                    <div className="tac-diff-arrow" aria-hidden="true">
                        <ArrowRight size={18} />
                    </div>
                    <div className={`tac-diff-card ${change.after ? 'after' : 'removed'}`}>
                        <div className="tac-diff-head">
                            <h3>After</h3>
                            <span className="metadata">{change.after ? `pass ${change.pass_number}` : 'removed'}</span>
                        </div>
                        <div className="tac-diff-code">
                            {change.after
                                ? <FormattedTacLine instr={change.after} names={names} />
                                : <span className="tac-removed-note"><Trash2 size={14} aria-hidden="true" /> Instruction eliminated ({change.rule.replaceAll('_', ' ')})</span>}
                        </div>
                    </div>
                </div>
                <div className="spread">
                    {change.before.span ? <Button icon={Code2} onClick={() => jump(change.before.span.start.line)}>Go to source · line {change.before.span.start.line}</Button> : <span />}
                    <details className="raw-json-disclosure">
                        <summary>Inspect raw IR JSON</summary>
                        <div className="split equal raw-json-grid">
                            <pre>{JSON.stringify(change.before, null, 2)}</pre>
                            <pre>{change.after ? JSON.stringify(change.after, null, 2) : 'null (removed)'}</pre>
                        </div>
                    </details>
                </div>
            </div>}
        </Panel>}
    </>;
}
