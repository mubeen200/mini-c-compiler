import { CheckCircle2, Code2, GitCompare, Play, RotateCcw, Square, Terminal, XCircle } from 'lucide-react';
import { Button, CodeBlock, CopyButton, Diagnostic, Disclosure, DownloadButton, Empty, Notice, PageHeading, Panel,
    Pill, Segments, Stat } from './ui.jsx';

const states = {
    completed: ['Completed', 'green'],
    runtime_error: ['Runtime error', 'red'],
    resource_limit: ['Resource limit', 'amber'],
    cancelled: ['Stopped', 'amber'],
};

function TerminalOutput({ stdout, running, status, diagnostic }) {
    const [label, tone] = running ? ['Running', 'blue'] : states[status] ?? ['Ready', 'neutral'];
    return <div className={`terminal ${tone}`}>
        <div className="output-toolbar">
            <div className="inline"><Terminal size={16} aria-hidden="true" /><span>Terminal output</span></div>
            <Pill tone={tone}>{label}</Pill>
        </div>
        <pre tabIndex={0} aria-label="Program output">{stdout || <span className="terminal-muted">{running ? 'Waiting for output…' : 'No output'}</span>}</pre>
        {diagnostic && <div className="terminal-error"><code>{diagnostic.message}</code></div>}
    </div>;
}

function Metrics({ result }) {
    return <div className="stats-row">
        <Stat label="Return value" tone={result.status === 'runtime_error' ? 'red' : ''}>
            {result.return_value == null ? '—' : String(result.return_value.value)}
        </Stat>
        <Stat label="Input lines consumed">{result.input_consumed.toLocaleString()}</Stat>
        <Stat label="TAC instructions executed">{result.steps.toLocaleString()}</Stat>
    </div>;
}

function ExecutionDetails({ result, workspace, jump }) {
    const diagnostic = result.diagnostics[0];
    const line = diagnostic?.span.start.line;
    return <div className="stack">
        {diagnostic && <Diagnostic diagnostic={diagnostic} jump={jump} />}
        {diagnostic && <Panel title="Source context" icon={Code2}>
            <CodeBlock text={workspace.source} selected={[line]} selectedTone={result.status === 'runtime_error' ? 'error' : undefined}
                onLine={jump} maxHeight="200px" />
        </Panel>}
        <Disclosure title="Execution details" meta={<Pill>{result.status.replaceAll('_', ' ')}</Pill>}>
            <dl className="info-list">
                <div><dt>Maximum call depth</dt><dd>{result.max_call_depth.toLocaleString()}</dd></div>
                <div><dt>Peak storage</dt><dd>{result.peak_memory_words.toLocaleString()} words</dd></div>
            </dl>
        </Disclosure>
        <div className="inline export-actions">
            <CopyButton text={result.stdout} label="Copy stdout" />
            <DownloadButton name="stdout.txt" mime="text/plain" data={result.stdout}>Download stdout</DownloadButton>
            <DownloadButton primary name="execution.json" data={result}>Download execution JSON</DownloadButton>
        </div>
    </div>;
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
                return <Panel title={name === 'original' ? 'Original' : 'Optimized'} key={name}
                    actions={<Pill tone={states[run.status]?.[1]}>{states[run.status]?.[0]}</Pill>}>
                    <div className="panel-body stack">
                        <TerminalOutput stdout={run.stdout} status={run.status} diagnostic={run.diagnostics[0]} />
                        <Metrics result={run} />
                        {run.diagnostics.map((item, index) => <Diagnostic key={index} diagnostic={item} jump={jump} />)}
                    </div>
                </Panel>;
            })}
        </div>
        <Disclosure title="Execution details" meta={<Pill>{result.outcome}</Pill>}>
            <pre className="json-preview">{JSON.stringify(result, null, 2)}</pre>
        </Disclosure>
        <div className="inline export-actions"><DownloadButton primary name="comparison.json" data={result}>Download comparison report</DownloadButton></div>
    </div>;
}

export function ExecutionView({ workspace, view, setView, onRun, jump }) {
    const active = workspace.run?.running;
    const current = workspace.run && (workspace.run.mode === 'compare') === (view === 'compare') ? workspace.run : null;
    const result = current?.result;
    return <div className="stack">
        <PageHeading title="Execution" description={view === 'compare'
            ? 'Compare original and optimized TAC on identical input.' : 'Run the compiled program in the TAC virtual machine.'}>
            <Segments label="Execution view" value={view} onChange={setView} options={ [['run', 'Run', Play], ['compare', 'Compare', GitCompare]] } />
            <Button primary icon={result ? RotateCcw : Play} onClick={() => onRun(view === 'compare' ? 'compare' : workspace.mode)}
                disabled={!workspace.build?.compilation.succeeded || active}>
                {result ? view === 'compare' ? 'Re-run comparison' : 'Re-run' : view === 'compare' ? 'Run comparison' : 'Run program'}</Button>
        </PageHeading>
        <div className="detail-strip">
            <div className="inline"><code>TAC VM</code>
                {workspace.build?.compilation.succeeded && <Pill tone="green">Pipeline passed</Pill>}</div>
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
                <><TerminalOutput stdout={current?.stdout} running={current?.running} status={result?.status} diagnostic={result?.diagnostics[0]} />
                    {result && <><Metrics result={result} /><ExecutionDetails result={result} workspace={workspace} jump={jump} /></>}</>}
    </div>;
}
