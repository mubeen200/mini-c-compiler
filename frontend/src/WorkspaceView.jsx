import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import CodeMirror from '@uiw/react-codemirror';
import { HighlightStyle, syntaxHighlighting } from '@codemirror/language';
import { cpp } from '@codemirror/lang-cpp';
import { Decoration, EditorView, GutterMarker, MatchDecorator, ViewPlugin, WidgetType, gutter } from '@codemirror/view';
import { tags } from '@lezer/highlight';
import {
    AlertCircle,
    Braces,
    Check,
    ChevronDown,
    ChevronUp,
    ExternalLink,
    FileCode2,
    GitCompare,
    Minus,
    Play,
    Plus,
    RotateCcw,
    Square,
    Terminal,
    Upload,
    WrapText,
} from 'lucide-react';
import { ArtifactCode } from './views/shared.jsx';
import { SymbolTable } from './views/SemanticsView.jsx';
import { TokenChips } from './views/TokensView.jsx';
import { ArtifactLink, Button, CopyButton, Diagnostic, Empty, Panel, Pill, Segments } from './ui.jsx';
import { PHASES } from './workspace.js';

const FONT_SIZE_KEY = 'mini-c-editor-font-size';
const WRAP_KEY = 'mini-c-editor-wrap';

function readNumber(key, fallback, min, max) {
    try {
        const parsed = Number(window.localStorage.getItem(key));
        if (Number.isFinite(parsed) && parsed >= min && parsed <= max) return parsed;
    } catch {
        // Ignore storage errors.
    }
    return fallback;
}

function readBool(key, fallback) {
    try {
        const raw = window.localStorage.getItem(key);
        if (raw === 'true') return true;
        if (raw === 'false') return false;
    } catch {
        // Ignore storage errors.
    }
    return fallback;
}

function writeStorage(key, value) {
    try {
        window.localStorage.setItem(key, String(value));
    } catch {
        // Ignore storage errors.
    }
}

function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    return `${(bytes / 1024).toFixed(1)} KiB`;
}

/* Highlight Mini-C built-in functions (input, print) distinctly from user identifiers */
const builtinMatcher = new MatchDecorator({
    regexp: /\b(?:input|print)(?=\s*\()/g,
    decoration: Decoration.mark({ class: 'cm-builtin-fn' }),
});

const builtinHighlight = ViewPlugin.fromClass(class {
    constructor(view) {
        this.decorations = builtinMatcher.createDeco(view);
    }
    update(update) {
        this.decorations = builtinMatcher.updateDeco(update, this.decorations);
    }
}, {
    decorations: plugin => plugin.decorations,
});

/* Diagnostic gutter dot marker */
class DiagnosticGutterMarker extends GutterMarker {
    constructor(title) {
        super();
        this.title = title;
    }
    toDOM() {
        const dot = document.createElement('span');
        dot.className = 'cm-diagnostic-dot';
        dot.title = this.title;
        dot.setAttribute('aria-hidden', 'true');
        return dot;
    }
}

/* Inline Error Lens callout rendered cleanly below the failing line */
class DiagnosticCalloutWidget extends WidgetType {
    constructor(phase, column, message) {
        super();
        this.phase = phase;
        this.column = column;
        this.message = message;
    }
    eq(other) {
        return other.phase === this.phase && other.column === this.column && other.message === this.message;
    }
    toDOM() {
        const wrap = document.createElement('div');
        wrap.className = 'cm-diagnostic-callout';
        wrap.setAttribute('role', 'note');

        const badge = document.createElement('span');
        badge.className = 'cm-diagnostic-callout-badge';
        badge.textContent = `${this.phase} · Col ${this.column}`;

        const text = document.createElement('span');
        text.className = 'cm-diagnostic-callout-text';
        text.textContent = this.message;

        wrap.append(badge, text);
        return wrap;
    }
}

function buildEditorTheme(fontSize) {
    return EditorView.theme({
        '&': { fontSize: `${fontSize}px`, color: 'var(--text)', backgroundColor: 'var(--surface)' },
        '.cm-content, .cm-gutter': { fontFamily: 'var(--mono)', lineHeight: '1.75' },
        '.cm-content': { padding: '14px 0', caretColor: 'var(--syn-cursor)' },
        '.cm-cursor, .cm-dropCursor': { borderLeftColor: 'var(--syn-cursor)', borderLeftWidth: '2px' },
        '.cm-line': { padding: '0 16px 0 12px' },
        '.cm-scroller': { fontFamily: 'var(--mono)' },
        '.cm-gutters': { backgroundColor: 'var(--gutter)', borderRight: '1px solid var(--border)', color: 'var(--tertiary)', paddingInline: '6px' },
        '.cm-activeLineGutter': { backgroundColor: 'var(--row-hover)', color: 'var(--text)' },
        '.cm-activeLine': { backgroundColor: 'var(--syn-active-line)' },
        '&.cm-focused .cm-selectionBackground, .cm-selectionBackground, .cm-content ::selection': { backgroundColor: 'var(--selection)' },
        '.cm-matchingBracket': { backgroundColor: 'var(--blue-well)', outline: '1px solid var(--blue-rule)', borderRadius: '2px' },
        '.cm-diagnostic-line': { backgroundColor: 'var(--red-well)' },
        '.cm-jump-line': { backgroundColor: 'var(--blue-well)' },
        '&.cm-focused': { outline: '2px solid var(--blue)', outlineOffset: '-2px' },
    });
}

const setup = { foldGutter: false, highlightActiveLineGutter: true, highlightSelectionMatches: true };
const sourceHighlight = syntaxHighlighting(HighlightStyle.define([
    { tag: tags.keyword, color: 'var(--syn-keyword)', fontWeight: '600' },
    { tag: tags.typeName, color: 'var(--syn-type)', fontWeight: '600' },
    { tag: [tags.number, tags.bool], color: 'var(--syn-number)' },
    { tag: [tags.string, tags.character], color: 'var(--syn-string)' },
    { tag: tags.operator, color: 'var(--syn-operator)' },
    { tag: tags.comment, color: 'var(--syn-comment)', fontStyle: 'italic' },
    { tag: tags.invalid, color: 'var(--syn-invalid)', textDecoration: 'underline wavy' },
]));

function ResizableSplit({ storageKey, defaultLeft, minLeft, maxLeft, className, left, right }) {
    const containerRef = useRef(null);
    const [ratio, setRatio] = useState(() => readNumber(storageKey, defaultLeft, minLeft, maxLeft));
    const [dragging, setDragging] = useState(false);

    useEffect(() => {
        setRatio(readNumber(storageKey, defaultLeft, minLeft, maxLeft));
    }, [storageKey, defaultLeft, minLeft, maxLeft]);

    const updateRatio = useCallback(next => {
        const clamped = Math.round(Math.max(minLeft, Math.min(maxLeft, next)) * 10) / 10;
        setRatio(clamped);
        writeStorage(storageKey, clamped);
    }, [minLeft, maxLeft, storageKey]);

    function startDrag(event) {
        if (event.button !== 0 || !containerRef.current) return;
        event.preventDefault();
        const rect = containerRef.current.getBoundingClientRect();
        if (rect.width <= 0) return;
        setDragging(true);
        event.currentTarget.setPointerCapture(event.pointerId);

        function onMove(moveEvent) {
            const pct = ((moveEvent.clientX - rect.left) / rect.width) * 100;
            updateRatio(pct);
        }
        function onEnd() {
            setDragging(false);
            window.removeEventListener('pointermove', onMove);
            window.removeEventListener('pointerup', onEnd);
            window.removeEventListener('pointercancel', onEnd);
        }
        window.addEventListener('pointermove', onMove);
        window.addEventListener('pointerup', onEnd);
        window.addEventListener('pointercancel', onEnd);
    }

    return <div
        ref={containerRef}
        className={`split resizable-split ${className} ${dragging ? 'is-resizing' : ''}`}
        style={{ '--split-left': `${ratio}%` }}
    >
        <div className="split-pane">{left}</div>
        <div
            role="separator"
            aria-orientation="vertical"
            aria-label="Resize workspace panes"
            aria-valuemin={minLeft}
            aria-valuemax={maxLeft}
            aria-valuenow={Math.round(ratio)}
            tabIndex={0}
            title="Drag to resize panes (double-click to reset)"
            className="split-handle"
            onPointerDown={startDrag}
            onDoubleClick={() => updateRatio(defaultLeft)}
            onKeyDown={event => {
                if (event.key === 'ArrowLeft') { event.preventDefault(); updateRatio(ratio - 3); }
                else if (event.key === 'ArrowRight') { event.preventDefault(); updateRatio(ratio + 3); }
                else if (event.key === 'Home') { event.preventDefault(); updateRatio(defaultLeft); }
            }}
        >
            <span className="split-handle-grip" aria-hidden="true" />
        </div>
        <div className="split-pane">{right}</div>
    </div>;
}

function SourceEditor({ workspace, target, diagnostic }) {
    const view = useRef(null);
    const file = useRef(null);
    const dragDepth = useRef(0);
    const [cursor, setCursor] = useState([1, 1]);
    const [dragOver, setDragOver] = useState(false);
    const [fontSize, setFontSize] = useState(() => readNumber(FONT_SIZE_KEY, 14, 12, 18));
    const [wordWrap, setWordWrap] = useState(() => readBool(WRAP_KEY, false));

    const errorLine = diagnostic?.span?.start?.line;
    const errorSpan = diagnostic?.span;
    const targetLine = target?.line;

    const sourceBytes = useMemo(() => new TextEncoder().encode(workspace.source).length, [workspace.source]);
    const maxBytes = workspace.setup?.max_document_bytes ?? 131072;
    const sizeRatio = Math.min(1, sourceBytes / maxBytes);
    const sizeTone = sourceBytes > maxBytes ? 'red' : sizeRatio > 0.8 ? 'amber' : 'neutral';

    const adjustFont = delta => {
        const next = Math.max(12, Math.min(18, fontSize + delta));
        setFontSize(next);
        writeStorage(FONT_SIZE_KEY, next);
    };

    const toggleWrap = () => {
        const next = !wordWrap;
        setWordWrap(next);
        writeStorage(WRAP_KEY, next);
    };

    const extensions = useMemo(() => {
        const themeExt = buildEditorTheme(fontSize);
        const diagnosticDeco = EditorView.decorations.compute(['doc'], state => {
            const decorations = [];
            if (targetLine && targetLine <= state.doc.lines && targetLine !== errorLine) {
                decorations.push(Decoration.line({ class: 'cm-jump-line' }).range(state.doc.line(targetLine).from));
            }
            if (errorLine && errorLine <= state.doc.lines) {
                const startLineObj = state.doc.line(errorLine);
                decorations.push(Decoration.line({ class: 'cm-diagnostic-line' }).range(startLineObj.from));

                if (errorSpan?.start && errorSpan?.end) {
                    const from = Math.min(startLineObj.to, startLineObj.from + Math.max(0, errorSpan.start.column - 1));
                    const endLineNum = Math.min(state.doc.lines, Math.max(errorLine, errorSpan.end.line));
                    const endLineObj = state.doc.line(endLineNum);
                    let to = endLineNum === errorLine
                        ? Math.min(startLineObj.to, startLineObj.from + Math.max(errorSpan.start.column, errorSpan.end.column - 1))
                        : Math.min(endLineObj.to, endLineObj.from + Math.max(0, errorSpan.end.column - 1));
                    if (to <= from && from < startLineObj.to) to = from + 1;
                    if (to > from) {
                        decorations.push(Decoration.mark({
                            class: 'cm-diagnostic-mark',
                            attributes: { title: `${diagnostic.phase} error: ${diagnostic.message}` },
                        }).range(from, to));
                    }
                }

                if (diagnostic?.message) {
                    decorations.push(Decoration.widget({
                        widget: new DiagnosticCalloutWidget(diagnostic.phase, errorSpan?.start?.column ?? 1, diagnostic.message),
                        block: true,
                        side: 1,
                    }).range(startLineObj.to));
                }
            }
            return Decoration.set(decorations, true);
        });

        const diagnosticGutter = gutter({
            class: 'cm-diagnostic-gutter',
            lineMarker(viewInstance, line) {
                if (!errorLine) return null;
                const lineNum = viewInstance.state.doc.lineAt(line.from).number;
                if (lineNum !== errorLine) return null;
                return new DiagnosticGutterMarker(`${diagnostic.phase} error: ${diagnostic.message}`);
            },
            initialSpacer: () => new DiagnosticGutterMarker(''),
        });

        return [
            cpp(),
            themeExt,
            sourceHighlight,
            builtinHighlight,
            diagnosticGutter,
            diagnosticDeco,
            ...(wordWrap ? [EditorView.lineWrapping] : []),
        ];
    }, [fontSize, wordWrap, errorLine, errorSpan, diagnostic, targetLine]);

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

    function handleDragEnter(event) {
        if (!event.dataTransfer?.types?.includes('Files')) return;
        event.preventDefault();
        dragDepth.current += 1;
        setDragOver(true);
    }

    function handleDragOver(event) {
        if (!event.dataTransfer?.types?.includes('Files')) return;
        event.preventDefault();
        event.dataTransfer.dropEffect = 'copy';
    }

    function handleDragLeave(event) {
        if (!event.dataTransfer?.types?.includes('Files')) return;
        event.preventDefault();
        dragDepth.current = Math.max(0, dragDepth.current - 1);
        if (dragDepth.current === 0) setDragOver(false);
    }

    function handleDrop(event) {
        event.preventDefault();
        dragDepth.current = 0;
        setDragOver(false);
        const dropped = event.dataTransfer?.files?.[0];
        if (dropped && workspace.setup) workspace.upload(dropped);
    }

    const isModified = !workspace.build && !workspace.compiling;
    const isFailed = workspace.build && !workspace.build.compilation.succeeded;
    const isCompiled = workspace.build?.compilation.succeeded;

    return <Panel
        title={<span className="editor-file">
            <FileCode2 size={15} aria-hidden="true" />
            <span>{workspace.filename}</span>
            {isModified && <span className="editor-modified-dot" title="Modified since last compile" aria-hidden="true" />}
        </span>}
        className={`editor-panel ${dragOver ? 'is-drag-over' : ''}`}
        actions={<div className="inline editor-tools">
            <div className="editor-font-group" role="group" aria-label="Editor font size">
                <Button icon={Minus} aria-label="Decrease font size" title="Decrease font size"
                    disabled={fontSize <= 12} onClick={() => adjustFont(-1)} />
                <span className="editor-font-value" aria-hidden="true">{fontSize}</span>
                <Button icon={Plus} aria-label="Increase font size" title="Increase font size"
                    disabled={fontSize >= 18} onClick={() => adjustFont(1)} />
            </div>
            <Button icon={WrapText} aria-pressed={wordWrap} title="Toggle word wrap" onClick={toggleWrap}>Wrap</Button>
            <CopyButton text={workspace.source} />
            <Button icon={Upload} onClick={() => file.current?.click()} disabled={!workspace.setup}>Open</Button>
            <Button icon={RotateCcw} onClick={reset} disabled={!workspace.setup}>Reset</Button>
            <input hidden ref={file} type="file" accept=".c,.mc,.txt,text/plain" aria-label="Load source file" onChange={event => {
                const source = event.target.files[0];
                if (source) workspace.upload(source);
                event.target.value = '';
            }} />
        </div>}
    >
        <div
            className="editor-surface"
            onDragEnter={handleDragEnter}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
        >
            <CodeMirror value={workspace.source} theme="none" onChange={workspace.changeSource} extensions={extensions} basicSetup={setup}
                height="var(--source-height)" onCreateEditor={editor => { view.current = editor; }}
                onUpdate={update => {
                    if (!update.selectionSet && !update.docChanged) return;
                    const position = update.state.selection.main.head;
                    const line = update.state.doc.lineAt(position);
                    setCursor([line.number, position - line.from + 1]);
                }}
                aria-label="Mini-C source editor" />
            {dragOver && <div className="editor-dropzone" aria-live="polite">
                <div className="editor-dropzone-card">
                    <Upload size={22} aria-hidden="true" />
                    <strong>Drop Mini-C source file</strong>
                    <small>Accepts UTF-8 .c, .mc, or .txt up to 128 KiB</small>
                </div>
            </div>}
        </div>
        <div className="panel-footer editor-footer">
            <div className="editor-position">
                <code>UTF-8</code>
                <code>Ln {cursor[0]}, Col {cursor[1]}</code>
                <span className={`size-meter ${sizeTone}`} title={`Document size: ${sourceBytes.toLocaleString()} / ${maxBytes.toLocaleString()} bytes`}>
                    <code>{formatBytes(sourceBytes)}</code>
                    <span className="size-bar" aria-hidden="true">
                        <span style={{ width: `${Math.max(4, sizeRatio * 100)}%` }} />
                    </span>
                </span>
            </div>
            <div className="editor-build-indicator">
                {workspace.compiling ? <span className="status-chip blue">Compiling…</span> :
                    isCompiled ? <span className="status-chip green">Compiled · {workspace.build.elapsed_ms} ms</span> :
                        isFailed ? <span className="status-chip red">Halted · {diagnostic?.phase}</span> :
                            <span className="status-chip amber">Source needs compilation</span>}
            </div>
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

function InputPanel({ workspace, compact = false }) {
    const lineCount = workspace.input ? workspace.input.replace(/\n$/, '').split(/\r?\n/).length : 0;
    return <Panel
        title={<label htmlFor="program-input">Program input</label>}
        actions={<div className="inline">
            <code className="metadata">{lineCount} {lineCount === 1 ? 'line' : 'lines'}</code>
            {workspace.input && <Button className="input-clear-btn" onClick={() => workspace.changeInput('')}>Clear</Button>}
        </div>}
    >
        <div className="panel-body stack">
            <textarea id="program-input" spellCheck="false" value={workspace.input}
                onChange={event => workspace.changeInput(event.target.value)} rows={compact ? 3 : 4}
                placeholder="e.g. 5"
                aria-label="Program input (Standard input stream)" aria-describedby="program-input-guide" />
            <small id="program-input-guide">One signed integer per line.</small>
        </div>
    </Panel>;
}

function OutputDrawer({ workspace, choose, open, onToggle }) {
    const compilation = workspace.build?.compilation;
    const run = workspace.run;
    const isRunning = Boolean(run?.running);
    const result = run?.mode !== 'compare' ? run?.result : null;
    const status = isRunning ? 'blue' : result?.status === 'completed' ? 'green' : result?.status === 'runtime_error' ? 'red' : result?.status ? 'amber' : 'neutral';
    const statusLabel = isRunning ? 'Running' : result?.status === 'completed' ? 'Completed' : result?.status === 'runtime_error' ? 'Runtime error' : result?.status === 'resource_limit' ? 'Resource limit' : result?.status === 'cancelled' ? 'Stopped' : 'Idle';

    return <section className={`panel output-drawer ${open ? 'open' : ''}`} aria-label="Quick output drawer">
        <div className="output-drawer-bar">
            <button type="button" className="output-drawer-toggle" aria-expanded={open} onClick={onToggle}>
                {open ? <ChevronDown size={15} aria-hidden="true" /> : <ChevronUp size={15} aria-hidden="true" />}
                <Terminal size={15} aria-hidden="true" />
                <strong>Output drawer</strong>
                <Pill tone={status}>{statusLabel}</Pill>
                {result?.return_value && <code className="drawer-return">return {String(result.return_value.value)}</code>}
            </button>
            <div className="inline">
                <Button icon={Play} disabled={!compilation?.succeeded || isRunning} onClick={() => {
                    if (!open) onToggle();
                    workspace.start(workspace.mode);
                }}>Run here</Button>
                {isRunning && <Button icon={Square} disabled={!run?.id} onClick={workspace.stop}>Stop</Button>}
                <Button icon={ExternalLink} onClick={() => choose('execution')}>Full console</Button>
            </div>
        </div>
        {open && <div className="output-drawer-body">
            {run?.error && <div className="drawer-error">{run.error}</div>}
            <pre className="drawer-stdout">{run?.stdout || (isRunning ? 'Waiting for output…' : 'Run the compiled program here to inspect stdout without leaving your editor.')}</pre>
            {result?.diagnostics?.[0] && <div className="drawer-diagnostic">
                <AlertCircle size={14} aria-hidden="true" />
                <span>{result.diagnostics[0].message} (Line {result.diagnostics[0].span.start.line}, col {result.diagnostics[0].span.start.column})</span>
            </div>}
        </div>}
    </section>;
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
    const [drawerOpen, setDrawerOpen] = useState(false);
    const compilation = workspace.build?.compilation;
    const diagnostic = compilation?.phases.find(phase => !phase.succeeded)?.diagnostics[0];
    const active = workspace.run?.running;

    const editorColumn = <div className="stack">
        <SourceEditor workspace={workspace} diagnostic={diagnostic} target={target} />
        <div className="workspace-actions">
            <div className="inline">
                <Button icon={Play} disabled={!compilation?.succeeded || active} onClick={() => onRun(workspace.mode)}>Run</Button>
                <Button icon={GitCompare} disabled={!compilation?.succeeded || active} onClick={() => onRun('compare')}>Compare</Button>
                <Button icon={Square} disabled={!active || !workspace.run?.id} onClick={workspace.stop}>Stop</Button>
            </div>
            <Segments
                label="TAC version"
                value={workspace.mode}
                onChange={workspace.changeMode}
                options={[['optimized', 'Optimized'], ['original', 'Original']]}
            />
        </div>
        {compilation?.succeeded && <div className="build-summary spread">
            <div className="inline" role="status"><Check size={16} aria-hidden="true" />
                <strong>Compilation complete</strong><code>{workspace.build.elapsed_ms} ms</code>
            </div>
            <ArtifactLink build={workspace.build} name="artifacts.zip">Download all</ArtifactLink>
        </div>}
        <OutputDrawer workspace={workspace} choose={choose} open={drawerOpen} onToggle={() => setDrawerOpen(value => !value)} />
    </div>;

    const rightColumn = workbench ? <div className="stack">
        <WorkspaceInspector workspace={workspace} choose={choose} jump={jump} />
        <InputPanel workspace={workspace} compact />
    </div> : <div className="stack workspace-rail">
        <InputPanel workspace={workspace} />
        <Panel title="Execution settings">
            <div className="panel-body stack">
                <dl className="info-list">
                    <div><dt>TAC version</dt><dd>{workspace.mode}</dd></div>
                    <div><dt>Instruction budget</dt><dd>{workspace.limits.max_steps?.toLocaleString() ?? '—'}</dd></div>
                    <div><dt>Call depth limit</dt><dd>{workspace.limits.max_call_depth ?? '—'}</dd></div>
                    <div><dt>Memory limit</dt><dd>{workspace.limits.max_memory_words?.toLocaleString() ?? '—'} words</dd></div>
                </dl>
            </div>
        </Panel>
    </div>;

    return <div className="stack workspace">
        <div className="workspace-heading">
            <h1>{workbench ? 'Compiler workbench' : 'Mini-C workspace'}</h1>
            <code>MIPS32 target</code>
        </div>
        {diagnostic && <Diagnostic diagnostic={diagnostic} title="Compilation halted" jump={jump}
            trailingAction={<Button onClick={() => choose('diagnostics')}>View diagnostics</Button>} />}
        <ResizableSplit
            storageKey={workbench ? 'mini-c-split-workbench' : 'mini-c-split-workspace'}
            defaultLeft={workbench ? 56 : 72}
            minLeft={38}
            maxLeft={78}
            className={workbench ? 'workbench-split' : 'workspace-split'}
            left={editorColumn}
            right={rightColumn}
        />
        {workbench && <BuildStatus workspace={workspace} choose={choose} />}
    </div>;
}
