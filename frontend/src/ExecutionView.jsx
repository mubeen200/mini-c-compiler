import { useMemo, useState } from 'react';
import {
    AlertTriangle,
    ChevronDown,
    ChevronRight,
    Code2,
    GitCompare,
    Layers,
    Play,
    RotateCcw,
    SlidersHorizontal,
    Square,
    Terminal,
} from 'lucide-react';
import { Button, CodeBlock, CopyButton, Diagnostic, Empty, Notice, PageHeading, Panel, Segments } from './ui.jsx';
import { valueText } from './views/shared.jsx';

const states = {
    completed: ['Completed', 'green'],
    runtime_error: ['Runtime error', 'red'],
    resource_limit: ['Resource limit', 'amber'],
    cancelled: ['Stopped', 'amber'],
};

function TerminalOutput({ stdout, running, status, returnValue, inputConsumed, title = 'Program output' }) {
    const [label, tone] = running ? ['Running', 'blue'] : states[status] ?? [null, 'neutral'];
    const hasStdout = Boolean(stdout);

    return <section className={`terminal ${tone}`}>
        <div className="output-toolbar">
            <div className="inline terminal-title-group">
                <span className={`terminal-beacon ${tone} ${running ? 'pulsing' : ''}`} aria-hidden="true" />
                <h2>{title}</h2>
                {returnValue && (
                    <code className="terminal-meta-chip" title={`main() returned ${returnValue.data_type}`}>
                        return {valueText(returnValue.value)}
                    </code>
                )}
                {typeof inputConsumed === 'number' && inputConsumed > 0 && (
                    <code className="terminal-meta-chip muted">
                        {inputConsumed} stdin {inputConsumed === 1 ? 'line' : 'lines'}
                    </code>
                )}
            </div>
            <div className="inline terminal-toolbar-actions">
                {label && <span className={`run-state ${tone === 'green' ? 'ok' : tone === 'red' ? 'error' : tone === 'blue' ? 'busy' : 'warn'}`}><span className="run-state-dot" aria-hidden="true" />{label}</span>}
                {hasStdout && <CopyButton text={stdout} label="Copy" />}
            </div>
        </div>
        <pre tabIndex={0} aria-label="Program output">
            {stdout || <span className="terminal-muted">{running ? 'Waiting for output…' : 'No output'}</span>}
        </pre>
        {running && <div className="terminal-footer-bar active" role="status">
            <span className="terminal-cursor" aria-hidden="true" />
            <span>Executing on TAC virtual machine…</span>
        </div>}
        {!running && status === 'runtime_error' && hasStdout && <div className="terminal-footer-bar retained">
            <AlertTriangle size={13} aria-hidden="true" />
            <span>Output above was produced before execution halted with a runtime error.</span>
        </div>}
    </section>;
}

function ForensicsContext({ diagnostic, status, source, jump }) {
    const [fullListing, setFullListing] = useState(false);
    const span = diagnostic.span;
    const startLine = span.start.line;
    const startCol = Math.max(1, span.start.column);
    const endCol = span.end.line === startLine ? Math.max(startCol + 1, span.end.column) : startCol + 1;
    const caretWidth = Math.max(1, endCol - startCol);

    const excerpt = useMemo(() => {
        const lines = source.replace(/\n$/, '').split(/\r\n|\r|\n/);
        const from = Math.max(1, startLine - 3);
        const to = Math.min(lines.length, startLine + 3);
        return {
            total: lines.length,
            rows: lines.slice(from - 1, to).map((text, idx) => ({ number: from + idx, text })),
        };
    }, [source, startLine]);

    return <Panel
        title="Source context"
        icon={Code2}
        actions={<div className="inline">
            <code className="metadata">{diagnostic.phase ?? 'Runtime'} error · Ln {startLine}, Col {startCol}</code>
            <Button onClick={() => jump(startLine)}>Go to source</Button>
            {excerpt.total > excerpt.rows.length && (
                <Button onClick={() => setFullListing(v => !v)}>
                    {fullListing ? 'Focused excerpt' : 'Full source'}
                </Button>
            )}
        </div>}
    >
        {fullListing ? (
            <CodeBlock text={source} selected={[startLine]}
                selectedTone={status === 'runtime_error' ? 'error' : undefined}
                onLine={jump} maxHeight="260px" />
        ) : (
            <div className="forensics-code" role="region" aria-label="Runtime error source context">
                {excerpt.rows.map(row => {
                    const isErrorLine = row.number === startLine;
                    return <div key={row.number}>
                        <div className={`code-line ${isErrorLine ? 'selected error' : ''}`}>
                            <button type="button" className="line-number" onClick={() => jump(row.number)}
                                aria-label={`Jump to line ${row.number}`}>{row.number}</button>
                            <code>{row.text}</code>
                        </div>
                        {isErrorLine && <div className="forensics-caret-row" aria-hidden="true">
                            <span className="line-number" />
                            <code>
                                <span className="caret-pad">{' '.repeat(startCol - 1)}</span>
                                <span className="caret-mark">{'^' + '~'.repeat(Math.max(0, caretWidth - 1))}</span>
                                <span className="caret-note"> {diagnostic.message}</span>
                            </code>
                        </div>}
                    </div>;
                })}
            </div>
        )}
    </Panel>;
}

function ExecutionDiagnostic({ result, source, jump }) {
    const diagnostic = result.diagnostics[0];
    if (!diagnostic) return null;
    return <>
        <ForensicsContext diagnostic={diagnostic} status={result.status} source={source} jump={jump} />
    </>;
}

function OutputDiff({ originalStdout, optimizedStdout }) {
    const origLines = originalStdout.split('\n');
    const optLines = optimizedStdout.split('\n');
    const count = Math.max(origLines.length, optLines.length);
    return <Panel title="Stdout line differences" icon={GitCompare}>
        <div className="diff-lines">
            {Array.from({ length: count }, (_, idx) => {
                const a = origLines[idx];
                const b = optLines[idx];
                if (a === b) {
                    return <div className="diff-line same" key={idx}>
                        <span className="line-number">{idx + 1}</span>
                        <code>  {a ?? ''}</code>
                    </div>;
                }
                return <div key={idx}>
                    {a !== undefined && <div className="diff-line removed">
                        <span className="line-number">{idx + 1}</span>
                        <code>- {a}</code>
                    </div>}
                    {b !== undefined && <div className="diff-line added">
                        <span className="line-number">{idx + 1}</span>
                        <code>+ {b}</code>
                    </div>}
                </div>;
            })}
        </div>
    </Panel>;
}

function Comparison({ result, choose, jump }) {
    const [tone, title] = {
        equivalent: ['success', 'Equivalent behavior'],
        different: ['error', 'Execution differs'],
        inconclusive: ['warning', 'Comparison inconclusive'],
        compile_error: ['error', 'Compilation failed'],
    }[result.outcome];

    const outputsDiffer = result.outcome === 'different' &&
        result.original && result.optimized &&
        result.original.stdout !== result.optimized.stdout;

    return <div className="stack">
        <Notice tone={tone} action={choose && <Button icon={Layers} onClick={() => choose('optimize')}>Inspect optimization diff</Button>}>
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
                    <TerminalOutput
                        stdout={run.stdout}
                        status={run.status}
                        returnValue={run.return_value}
                        inputConsumed={run.input_consumed}
                        title={name === 'original' ? 'Original' : 'Optimized'}
                    />
                    {run.diagnostics.map((item, index) => <Diagnostic key={index} diagnostic={item} jump={jump} />)}
                </div>;
            })}
        </div>
        {outputsDiffer && <OutputDiff originalStdout={result.original.stdout} optimizedStdout={result.optimized.stdout} />}
    </div>;
}

function ConsoleSidebar({ workspace, view, onRun, disabled, active, current }) {
    const lines = workspace.input ? workspace.input.replace(/\n$/, '').split(/\r?\n/) : [];
    const limits = workspace.limits;

    return <section className="panel console-side" aria-label="Execution standard input">
        <div className="console-side-section">
            <div className="pane-label">
                <label htmlFor="execution-stdin">stdin</label>
                <span>{lines.length} {lines.length === 1 ? 'line' : 'lines'}</span>
                {workspace.input && <button type="button" className="text-button" onClick={() => workspace.changeInput('')}>Clear</button>}
            </div>
            <textarea
                id="execution-stdin"
                spellCheck="false"
                rows={5}
                value={workspace.input}
                onChange={event => workspace.changeInput(event.target.value)}
                placeholder="One signed integer per line (e.g. 5)"
                aria-label="Execution stdin lines"
            />
            <small>Editing the input clears the previous result.</small>
        </div>
        {view === 'run' && <div className="console-side-section">
            <div className="pane-label"><span className="pane-label-title">TAC version</span></div>
            <Segments value={workspace.mode} label="TAC version"
                onChange={workspace.changeMode} options={[['optimized', 'Optimized'], ['original', 'Original']]} />
        </div>}
        <details className="console-side-section console-limits">
            <summary className="pane-label"><span className="pane-label-title">Limits</span><span>{limits.max_steps?.toLocaleString() ?? '—'} steps</span></summary>
            <dl className="info-list">
                <div><dt>Instruction budget</dt><dd>{limits.max_steps?.toLocaleString() ?? '—'}</dd></div>
                <div><dt>Call depth</dt><dd>{limits.max_call_depth ?? '—'}</dd></div>
                <div><dt>Memory</dt><dd>{limits.max_memory_words?.toLocaleString() ?? '—'} words</dd></div>
            </dl>
        </details>
        <div className="console-side-actions">
            <Button icon={Play} disabled={disabled} onClick={() => onRun(view === 'compare' ? 'compare' : workspace.mode)}>
                {view === 'compare' ? 'Compare with input' : 'Run with input'}
            </Button>
            <Button className="ghost" disabled={!current || active} onClick={workspace.retireRun}>Clear console</Button>
        </div>
    </section>;
}

export function ExecutionView({ workspace, view, setView, onRun, choose, jump }) {
    const active = workspace.run?.running;
    const current = workspace.run && (workspace.run.mode === 'compare') === (view === 'compare') ? workspace.run : null;
    const result = current?.result;
    const canRun = Boolean(workspace.build?.compilation.succeeded) && !active;

    return <div className="stack">
        <PageHeading title="Execution" description={view === 'compare' ? 'Runs original and optimized TAC with the same input and compares the results' : `Runs ${workspace.mode} TAC on the built-in virtual machine`}>
            <Segments label="Execution view" value={view} onChange={setView} options={[['run', 'Run', Play], ['compare', 'Compare', GitCompare]]} />
            {active ? <Button primary icon={Square} onClick={workspace.stop} disabled={!workspace.run?.id}>Stop</Button>
                : <Button primary icon={result ? RotateCcw : Play} onClick={() => onRun(view === 'compare' ? 'compare' : workspace.mode)}
                    disabled={!canRun}>
                    {result ? view === 'compare' ? 'Re-run comparison' : 'Re-run' : view === 'compare' ? 'Run comparison' : 'Run program'}
                </Button>}
        </PageHeading>

        <div className="console-layout">
            <ConsoleSidebar workspace={workspace} view={view} onRun={onRun} disabled={!canRun} active={active} current={current} />
            <div className="stack console-main">
                {current?.error && <Notice>{current.error}</Notice>}
                {!workspace.build?.compilation.succeeded ? <Panel><Empty>Compile a valid program to enable execution.</Empty></Panel> :
                    view === 'compare' ? result ? <Comparison result={result} choose={choose} jump={jump} /> :
                        <Panel><Empty pending={current?.running}>{current?.running ? 'Comparing both TAC versions…' : 'Run a comparison to see both outputs side by side.'}</Empty></Panel> :
                        <>
                            <TerminalOutput
                                stdout={current?.stdout}
                                running={current?.running}
                                status={result?.status}
                                returnValue={result?.return_value}
                                inputConsumed={result?.input_consumed}
                            />
                            {result && <ExecutionDiagnostic result={result} source={workspace.source} jump={jump} />}
                        </>}
            </div>
        </div>
    </div>;
}
