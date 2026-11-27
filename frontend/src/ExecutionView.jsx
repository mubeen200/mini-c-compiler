import { Code2, GitCompare, Play, RotateCcw, Square } from 'lucide-react';
import { Button, CodeBlock, Diagnostic, Empty, Notice, PageHeading, Panel, Pill, Segments } from './ui.jsx';

const states = {
    completed: ['Completed', 'green'],
    runtime_error: ['Runtime error', 'red'],
    resource_limit: ['Resource limit', 'amber'],
    cancelled: ['Stopped', 'amber'],
};

function TerminalOutput({ stdout, running, status, title = 'Program output' }) {
    const [label, tone] = running ? ['Running', 'blue'] : states[status] ?? [null, 'neutral'];
    return <section className={`terminal ${tone}`}>
        <div className="output-toolbar">
            <h2>{title}</h2>
            {label && <Pill tone={tone}>{label}</Pill>}
        </div>
        <pre tabIndex={0} aria-label="Program output">{stdout || <span className="terminal-muted">{running ? 'Waiting for output…' : 'No output'}</span>}</pre>
    </section>;
}

function ExecutionDiagnostic({ result, source, jump }) {
    const diagnostic = result.diagnostics[0];
    if (!diagnostic) return null;
    return <>
        <Diagnostic diagnostic={diagnostic} jump={jump} />
        <Panel title="Source context" icon={Code2}>
            <CodeBlock text={source} selected={[diagnostic.span.start.line]}
                selectedTone={result.status === 'runtime_error' ? 'error' : undefined}
                onLine={jump} maxHeight="200px" />
        </Panel>
    </>;
}

function Comparison({ result, jump }) {
    const [tone, title] = {
        equivalent: ['success', 'Equivalent behavior'],
        different: ['error', 'Execution differs'],
        inconclusive: ['warning', 'Comparison inconclusive'],
        compile_error: ['error', 'Compilation failed'],
    }[result.outcome];
    return <div className="stack">
        <Notice tone={tone}>
            <strong>{title}</strong>
            <p>{result.outcome === 'equivalent'
                ? result.original.status === 'completed'
                    ? 'Both versions produced the same output, return value, and input consumption.'
                    : 'Both versions stopped with the same runtime diagnostics and output.'
                : result.outcome === 'inconclusive' ? 'Execution stopped or reached a resource limit.' : 'Review each result below.'}</p>
        </Notice>
        <div className="split equal compare-split">
            {['original', 'optimized'].map(name => {
                const run = result[name];
                if (!run) return null;
                return <div className="stack" key={name}>
                    <TerminalOutput stdout={run.stdout} status={run.status} title={name === 'original' ? 'Original' : 'Optimized'} />
                    {run.diagnostics.map((item, index) => <Diagnostic key={index} diagnostic={item} jump={jump} />)}
                </div>;
            })}
        </div>
    </div>;
}

export function ExecutionView({ workspace, view, setView, onRun, jump }) {
    const active = workspace.run?.running;
    const current = workspace.run && (workspace.run.mode === 'compare') === (view === 'compare') ? workspace.run : null;
    const result = current?.result;
    return <div className="stack">
        <PageHeading title="Execution">
            <Segments label="Execution view" value={view} onChange={setView} options={ [['run', 'Run', Play], ['compare', 'Compare', GitCompare]] } />
            <Button primary icon={result ? RotateCcw : Play} onClick={() => onRun(view === 'compare' ? 'compare' : workspace.mode)}
                disabled={!workspace.build?.compilation.succeeded || active}>
                {result ? view === 'compare' ? 'Re-run comparison' : 'Re-run' : view === 'compare' ? 'Run comparison' : 'Run program'}</Button>
        </PageHeading>
        <div className="detail-strip">
            <span>TAC virtual machine</span>
            <div className="inline">{view === 'run' && <Segments value={workspace.mode} label="TAC version"
                onChange={workspace.changeMode} options={ [['optimized', 'Optimized'], ['original', 'Original']] } />}
                <Button icon={Square} disabled={!active || !workspace.run.id} onClick={workspace.stop}>Stop</Button>
                <Button disabled={!current || active} onClick={workspace.retireRun}>Clear console</Button>
            </div>
        </div>
        {current?.error && <Notice>{current.error}</Notice>}
        {!workspace.build?.compilation.succeeded ? <Panel><Empty>Compile a valid program to enable execution.</Empty></Panel> :
            view === 'compare' ? result ? <Comparison result={result} jump={jump} /> :
                <Panel><Empty pending={current?.running}>{current?.running ? 'Comparing both TAC versions…' : 'Run a comparison to see both outputs.'}</Empty></Panel> :
                <><TerminalOutput stdout={current?.stdout} running={current?.running} status={result?.status} />
                    {result && <ExecutionDiagnostic result={result} source={workspace.source} jump={jump} />}</>}
    </div>;
}
