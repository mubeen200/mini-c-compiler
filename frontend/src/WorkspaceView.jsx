import { useEffect, useMemo, useRef, useState } from 'react';
import CodeMirror from '@uiw/react-codemirror';
import { HighlightStyle, syntaxHighlighting } from '@codemirror/language';
import { cpp } from '@codemirror/lang-cpp';
import { Decoration, EditorView } from '@codemirror/view';
import { tags } from '@lezer/highlight';
import { AlertCircle, Braces, Check, FileCode2, GitCompare, Play, RotateCcw, Square, Upload } from 'lucide-react';
import { ArtifactCode, SymbolTable, TokenChips } from './Inspectors.jsx';
import { ArtifactLink, Button, CopyButton, Diagnostic, Empty, Notice, Panel, Pill, Segments } from './ui.jsx';
import { PHASES } from './workspace.js';

const editorTheme = EditorView.theme({
    '&': { fontSize: '0.875rem', color: 'var(--text)', backgroundColor: 'var(--surface)' },
    '.cm-content, .cm-gutter': { fontFamily: 'var(--mono)', lineHeight: '1.75' },
    '.cm-content': { padding: '16px 0', caretColor: 'var(--syn-cursor)' },
    '.cm-cursor, .cm-dropCursor': { borderLeftColor: 'var(--syn-cursor)', borderLeftWidth: '2px' },
    '.cm-line': { padding: '0 16px 0 12px' },
    '.cm-scroller': { fontFamily: 'var(--mono)' },
    '.cm-gutters': { backgroundColor: 'var(--gutter)', borderRight: '1px solid var(--border)', color: 'var(--tertiary)', paddingInline: '8px' },
    '.cm-activeLineGutter': { backgroundColor: 'var(--row-hover)', color: 'var(--text)' },
    '.cm-activeLine': { backgroundColor: 'var(--syn-active-line)' },
    '&.cm-focused .cm-selectionBackground, .cm-selectionBackground, .cm-content ::selection': { backgroundColor: 'var(--selection)' },
    '.cm-matchingBracket': { backgroundColor: 'var(--blue-well)', outline: '1px solid var(--blue-rule)', borderRadius: '2px' },
    '.cm-diagnostic-line': { backgroundColor: 'var(--red-well)' },
    '.cm-jump-line': { backgroundColor: 'var(--blue-well)' },
    '&.cm-focused': { outline: '2px solid var(--blue)', outlineOffset: '-2px' },
});
const setup = { foldGutter: false, highlightActiveLineGutter: true, highlightSelectionMatches: false };
const sourceHighlight = syntaxHighlighting(HighlightStyle.define([
    { tag: tags.keyword, color: 'var(--syn-keyword)', fontWeight: '600' },
    { tag: tags.typeName, color: 'var(--syn-type)', fontWeight: '600' },
    { tag: [tags.number, tags.bool], color: 'var(--syn-number)' },
    { tag: [tags.string, tags.character], color: 'var(--syn-string)' },
    { tag: tags.operator, color: 'var(--syn-operator)' },
    { tag: tags.comment, color: 'var(--syn-comment)', fontStyle: 'italic' },
    { tag: tags.invalid, color: 'var(--syn-invalid)', textDecoration: 'underline wavy' },
]));

function SourceEditor({ workspace, target, diagnostic }) {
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
    return <Panel title={<span className="editor-file"><FileCode2 size={16} aria-hidden="true" /><span>{workspace.filename}</span></span>}
        className="editor-panel" actions={<div className="inline editor-tools">
            <CopyButton text={workspace.source} />
            <Button icon={Upload} onClick={() => file.current?.click()} disabled={!workspace.setup}>Open</Button>
            <Button icon={RotateCcw} onClick={reset} disabled={!workspace.setup}>Reset</Button>
            <input hidden ref={file} type="file" accept=".c,.mc,.txt,text/plain" aria-label="Load source file" onChange={event => {
                const source = event.target.files[0];
                if (source) workspace.upload(source);
                event.target.value = '';
            }} />
        </div>}>
        <div className="editor-surface">
            <CodeMirror value={workspace.source} theme="none" onChange={workspace.changeSource} extensions={extensions} basicSetup={setup}
                height="var(--source-height)" onCreateEditor={editor => { view.current = editor; }}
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
            {!workspace.build && !workspace.compiling && <span>Source needs compilation</span>}
        </div>
    </Panel>;
}

export function BuildStatus({ workspace, choose }) {
    const phases = workspace.build?.compilation.phases ?? [];
    const halted = workspace.build && !workspace.build.compilation.succeeded;
    return <Panel title="Build diagnostics" icon={workspace.build?.compilation.succeeded ? Check : AlertCircle}
        actions={workspace.build && <code className="metadata">{workspace.build.elapsed_ms} ms</code>}>
        <div className="phase-results">{PHASES.map(([name, label, id]) => {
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

export function WorkspaceView({ workspace, workbench, target, choose, onRun, jump }) {
    const compilation = workspace.build?.compilation;
    const diagnostic = compilation?.phases.find(phase => !phase.succeeded)?.diagnostics[0];
    const active = workspace.run?.running;
    return <div className="stack workspace">
        <div className="workspace-heading">
            <h1>{workbench ? 'Compiler workbench' : 'Mini-C workspace'}</h1>
            <code>MIPS32 target</code>
        </div>
        {diagnostic && <Diagnostic diagnostic={diagnostic} title="Compilation halted" jump={jump}
            trailingAction={<Button onClick={() => choose('diagnostics')}>View diagnostics</Button>} />}
        <div className={`split ${workbench ? 'workbench-split' : 'workspace-split'}`}>
            <div className="stack">
                <SourceEditor workspace={workspace} diagnostic={diagnostic} target={target} />
                <div className="workspace-actions">
                    <div className="inline">
                        <Button icon={Play} disabled={!compilation?.succeeded || active} onClick={() => onRun(workspace.mode)}>Run</Button>
                        <Button icon={GitCompare} disabled={!compilation?.succeeded || active} onClick={() => onRun('compare')}>Compare</Button>
                        <Button icon={Square} disabled={!active || !workspace.run?.id} onClick={workspace.stop}>Stop</Button>
                    </div>
                </div>
                {compilation?.succeeded && <div className="build-summary spread">
                    <div className="inline" role="status"><Check size={16} aria-hidden="true" />
                        <strong>Compilation complete</strong><code>{workspace.build.elapsed_ms} ms</code>
                    </div>
                    <ArtifactLink build={workspace.build} name="artifacts.zip">Download all</ArtifactLink>
                </div>}
            </div>
            {workbench ? <WorkspaceInspector workspace={workspace} choose={choose} jump={jump} /> :
                <div className="stack workspace-rail">
                    <Panel title={<label htmlFor="program-input">Program input</label>}>
                        <div className="panel-body stack">
                            <textarea id="program-input" spellCheck="false" value={workspace.input}
                                onChange={event => workspace.changeInput(event.target.value)} rows={4}
                                aria-label="Program input (Standard input stream)" aria-describedby="program-input-guide" />
                            <small id="program-input-guide">One signed integer per line.</small>
                        </div>
                    </Panel>
                    <Panel title="Execution settings">
                        <div className="panel-body stack">
                            <dl className="info-list">
                                <div><dt>TAC version</dt><dd>{workspace.mode}</dd></div>
                                <div><dt>Instruction budget</dt><dd>{workspace.limits.max_steps?.toLocaleString() ?? '—'}</dd></div>
                                <div><dt>Call depth limit</dt><dd>{workspace.limits.max_call_depth ?? '—'}</dd></div>
                            </dl>
                        </div>
                    </Panel>
                </div>}
        </div>
        {workbench && <BuildStatus workspace={workspace} choose={choose} />}
    </div>;
}
