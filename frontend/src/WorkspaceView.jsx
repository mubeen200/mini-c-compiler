import { useEffect, useMemo, useRef, useState } from 'react';
import CodeMirror from '@uiw/react-codemirror';
import { HighlightStyle, syntaxHighlighting } from '@codemirror/language';
import { cpp } from '@codemirror/lang-cpp';
import { Decoration, EditorView } from '@codemirror/view';
import { tags } from '@lezer/highlight';
import { AlertCircle, Braces, Check, Cpu, FileCode2, GitCompare, Keyboard, Play, RotateCcw, Settings2,
    Square, Terminal, Upload } from 'lucide-react';
import { ArtifactCode, SymbolTable, TokenChips } from './Inspectors.jsx';
import { ArtifactLink, Button, CopyButton, Diagnostic, Empty, Notice, Panel, Pill, Segments } from './ui.jsx';
import { PHASES } from './workspace.js';

const editorTheme = EditorView.theme({
    '&': { fontSize: '0.875rem', color: 'var(--text)' },
    '.cm-content, .cm-gutter': { fontFamily: 'var(--mono)', lineHeight: '1.75' },
    '.cm-content': { padding: '16px 0' },
    '.cm-line': { padding: '0 16px 0 12px' },
    '.cm-scroller': { fontFamily: 'var(--mono)' },
    '.cm-gutters': { backgroundColor: 'var(--gutter)', borderRight: '1px solid var(--border)', color: 'var(--secondary)', paddingInline: '8px' },
    '.cm-activeLineGutter, .cm-activeLine': { backgroundColor: 'var(--row-hover)' },
    '.cm-diagnostic-line': { backgroundColor: 'var(--red-well)' },
    '.cm-jump-line': { backgroundColor: 'var(--blue-well)' },
    '&.cm-focused': { outline: '2px solid var(--blue)', outlineOffset: '-2px' },
});
const setup = { foldGutter: false, highlightActiveLineGutter: true, highlightSelectionMatches: false };
const sourceHighlight = syntaxHighlighting(HighlightStyle.define([
    { tag: [tags.keyword, tags.typeName], color: 'var(--blue-ink)', fontWeight: '600' },
    { tag: [tags.number, tags.bool], color: 'var(--violet)' },
    { tag: [tags.string, tags.character], color: 'var(--green)' },
    { tag: tags.comment, color: 'var(--secondary)' },
    { tag: tags.invalid, color: 'var(--red)' },
]));

function SourceEditor({ workspace, target, diagnostic, onSettings }) {
    const view = useRef(null);
    const file = useRef(null);
    const [cursor, setCursor] = useState([1, 1]);
    const errorLine = diagnostic?.span.start.line;
    const targetLine = target?.line;
    const extensions = useMemo(() => [cpp(), editorTheme, sourceHighlight, EditorView.decorations.compute(['doc'], state => {
        const rows = new Map([[targetLine, 'cm-jump-line'], [errorLine, 'cm-diagnostic-line']]);
        return Decoration.set([...rows].filter(([line]) => line && line <= state.doc.lines)
            .map(([line, className]) => Decoration.line({ class: className }).range(state.doc.line(line).from)), true);
    })], [errorLine, targetLine]);

    useEffect(() => {
        const editor = view.current;
        if (!editor || !target || target.line > editor.state.doc.lines) return;
        const line = editor.state.doc.line(target.line);
        editor.dispatch({ selection: { anchor: line.from }, effects: EditorView.scrollIntoView(line.from, { y: 'center' }) });
        editor.focus();
    }, [target]);

    function reset() {
        const original = workspace.setup?.examples.find(item => item.name === workspace.example);
        if (original) workspace.loadExample(original);
        else workspace.loadExample(workspace.setup.examples[0]);
    }
    return <Panel title={<><span className="editor-file"><FileCode2 size={16} />{workspace.filename}</span><span className="editor-label">Mini-C source</span></>}
        className="editor-panel" actions={<div className="inline editor-tools">
            <CopyButton text={workspace.source} />
            <Button icon={Upload} onClick={() => file.current?.click()} disabled={!workspace.setup}>Open</Button>
            <Button icon={RotateCcw} onClick={reset} disabled={!workspace.setup}>Reset</Button>
            <Button icon={Settings2} aria-label="Execution limits" onClick={onSettings} />
            <input hidden ref={file} type="file" accept=".c,.mc,.txt,text/plain" aria-label="Load source file" onChange={event => {
                const source = event.target.files[0];
                if (source) workspace.upload(source);
                event.target.value = '';
            }} />
        </div>}>
        <div className="editor-surface">
            <CodeMirror value={workspace.source} onChange={workspace.changeSource} extensions={extensions} basicSetup={setup}
                height="400px" onCreateEditor={editor => { view.current = editor; }}
                onUpdate={update => {
                    if (!update.selectionSet && !update.docChanged) return;
                    const position = update.state.selection.main.head;
                    const line = update.state.doc.lineAt(position);
                    setCursor([line.number, position - line.from + 1]);
                }}
                aria-label="Mini-C source editor" />
        </div>
        <div className="panel-footer editor-footer">
            <div className="editor-position"><code>UTF-8</code><code>Ln {cursor[0]}, Col {cursor[1]}</code></div>
            {workspace.compiling ? <Pill tone="blue">Compiling</Pill>
                : diagnostic ? <Pill tone="red">{diagnostic.phase} error</Pill>
                    : !workspace.build && <Pill>Ready to compile</Pill>}
        </div>
    </Panel>;
}

export function BuildStatus({ workspace, choose }) {
    const phases = workspace.build?.compilation.phases ?? [];
    const halted = workspace.build && !workspace.build.compilation.succeeded;
    return <Panel title="Build diagnostics" icon={workspace.build?.compilation.succeeded ? Check : AlertCircle}
        actions={workspace.build && <code className="metadata">{workspace.build.elapsed_ms} ms</code>}>
        <div className="phase-cards">{PHASES.map(([name, label, id]) => {
            const phase = phases.find(item => item.phase === name);
            const status = phase ? phase.succeeded ? 'green' : 'red' : 'neutral';
            return <button type="button" key={id} onClick={() => choose(id)}>
                <strong>{label}</strong><Pill tone={status}>{phase ? phase.succeeded ? 'Passed' : 'Failed' : halted ? 'Not reached' : 'Pending'}</Pill>
            </button>;
        })}</div>
    </Panel>;
}

function WorkspaceInspector({ workspace, choose, jump }) {
    const [tab, setTab] = useState('tokens');
    const build = workspace.build;
    const phases = build?.compilation.phases ?? [];
    const get = name => phases.find(phase => phase.phase === name)?.artifact;
    const tokens = get('Lexical');
    const semantic = get('Semantic');
    const files = { syntax: 'ast.txt', tac: 'tac.txt', mips: 'program.asm' };
    let contents = <Empty pending={workspace.compiling}>Compile to inspect this phase.</Empty>;
    if (tab === 'tokens' && tokens) {
        contents = <div className="panel-body stack">
            <div className="spread"><h3>Lexical token stream</h3><span>{tokens.length} tokens</span></div>
            <div className="well compact-tokens"><TokenChips tokens={tokens.slice(0, 75)} labelled /></div>
            {semantic && <><h3>Symbol table & scope registry</h3><SymbolTable rows={semantic.symbols} jump={jump} /></>}
        </div>;
    }
    if (files[tab] && build?.artifacts.includes(files[tab])) {
        contents = <ArtifactCode build={build} name={files[tab]} maxHeight="373px" syntax={tab === 'mips' ? 'mips' : undefined} />;
    }
    if (tab === 'output') {
        contents = workspace.run?.stdout ? <pre className="mini-output">{workspace.run.stdout}</pre> :
            <Empty>Run a compiled program to see output here.</Empty>;
    }
    return <Panel title="Compiler inspector" icon={Braces} actions={<Button onClick={() => choose(tab === 'output' ? 'execution' : tab)}>Open view</Button>}>
        <div className="inspector-tabs"><Segments label="Workbench inspector" value={tab} onChange={setTab} options={
            [['tokens', 'Tokens'], ['syntax', 'AST Tree'], ['tac', 'TAC IR'], ['mips', 'MIPS'], ['output', 'Output']]} /></div>
        {contents}
    </Panel>;
}

export function WorkspaceView({ workspace, workbench, target, choose, onRun, onSettings, jump }) {
    const compilation = workspace.build?.compilation;
    const diagnostic = compilation?.phases.find(phase => !phase.succeeded)?.diagnostics[0];
    const active = workspace.run?.running;
    return <div className="stack workspace">
        <div className="workspace-heading">
            <h1>{workbench ? 'Compiler workbench' : 'Mini-C workspace'}</h1>
            <code>MIPS32 target</code>
        </div>
        {diagnostic && <Notice action={<Button onClick={() => choose('diagnostics')}>View diagnostics</Button>}>
            <strong>Compilation halted</strong> <span>at {diagnostic.phase.toLowerCase()} analysis.</span>
        </Notice>}
        <div className={`split ${workbench ? 'workbench-split' : 'workspace-split'}`}>
            <div className="stack">
                <SourceEditor workspace={workspace} diagnostic={diagnostic} target={target} onSettings={onSettings} />
                {diagnostic && <Diagnostic diagnostic={diagnostic} jump={jump} />}
                <div className="workspace-actions">
                    <div className="inline">
                        <Button icon={Play} disabled={!compilation?.succeeded || active} onClick={() => onRun(workspace.mode)}>Run</Button>
                        <Button icon={GitCompare} disabled={!compilation?.succeeded || active} onClick={() => onRun('compare')}>Compare</Button>
                        <Button icon={Square} disabled={!active || !workspace.run?.id} onClick={workspace.stop}>Stop</Button>
                    </div>
                    {workspace.build && <code className="metadata">Build {workspace.build.elapsed_ms} ms</code>}
                </div>
                {compilation?.succeeded && <Notice tone="success" action={<ArtifactLink build={workspace.build} name="artifacts.zip">Download all</ArtifactLink>}>
                    <strong>Compilation complete</strong> <span>All six phases passed.</span>
                </Notice>}
            </div>
            {workbench ? <WorkspaceInspector workspace={workspace} choose={choose} jump={jump} /> :
                <div className="stack workspace-rail">
                    <Panel title="Program input" icon={Keyboard} actions={<code className="metadata">stdin</code>}>
                        <div className="panel-body stack">
                            <label className="field-label" htmlFor="program-input">Standard input stream</label>
                            <textarea id="program-input" spellCheck="false" value={workspace.input}
                                onChange={event => workspace.changeInput(event.target.value)} rows={4}
                                aria-describedby="program-input-guide" />
                            <small id="program-input-guide">One signed integer per line.</small>
                        </div>
                    </Panel>
                    <Panel title={diagnostic ? 'Execution blocked' : 'Execution engine'} icon={diagnostic ? AlertCircle : Cpu}
                        actions={!diagnostic && <code className="metadata">TAC VM</code>}>
                        <div className="panel-body stack">
                            {diagnostic ? <><div className="well error-well">Resolve the {diagnostic.phase.toLowerCase()} error and compile again to run.</div>
                                <div className="phase-checklist">{PHASES.map(([phase, label, id]) => {
                                    const result = compilation.phases.find(item => item.phase === phase);
                                    return <button key={id} type="button" onClick={() => choose(id)}>
                                        <span>{label}</span><Pill tone={result ? result.succeeded ? 'green' : 'red' : 'neutral'}>
                                            {result ? result.succeeded ? 'Passed' : 'Failed' : 'Not reached'}
                                        </Pill>
                                    </button>;
                                })}</div></>
                                : <dl className="info-list">
                                    <div><dt>Execution mode</dt><dd>{workspace.mode}</dd></div>
                                    <div><dt>Instruction budget</dt><dd>{workspace.limits.max_steps?.toLocaleString() ?? '—'}</dd></div>
                                    <div><dt>Call depth limit</dt><dd>{workspace.limits.max_call_depth ?? '—'}</dd></div>
                                </dl>}
                            <Button icon={diagnostic ? Braces : Terminal} onClick={() => choose(diagnostic ? 'syntax' : 'execution')}>
                                {diagnostic ? 'View syntax tree' : 'Open execution console'}</Button>
                        </div>
                    </Panel>
                </div>}
        </div>
        {workbench && <BuildStatus workspace={workspace} choose={choose} />}
    </div>;
}
