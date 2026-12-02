import { useState } from 'react';
import { Code2, GitBranch, Layers, Split, Table2 } from 'lucide-react';
import { ArtifactLink, Button, Empty, PageHeading, Panel, Pill, Segments, Stat, Table } from '../ui.jsx';
import { ArtifactCode, instructionIndex, valueText } from './shared.jsx';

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
        <PageHeading title="Three-address code">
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
            <Segments options={[['original', 'Original'], ['optimized', 'Optimized']]} value={variant} onChange={setVariant} label="Quadruple version" />}>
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
