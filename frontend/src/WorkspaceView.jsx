import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import CodeMirror from '@uiw/react-codemirror';
import { HighlightStyle, syntaxHighlighting } from '@codemirror/language';
import { cpp } from '@codemirror/lang-cpp';
import { Prec } from '@codemirror/state';
import { Decoration, EditorView, GutterMarker, MatchDecorator, ViewPlugin, WidgetType, gutter, keymap } from '@codemirror/view';
import { tags } from '@lezer/highlight';
import {
    AlertCircle,
    ArrowUpRight,
    Check,
    ChevronDown,
    ChevronUp,
    Copy,
    FileCode2,
    FolderOpen,
    Minus,
    Plus,
    RotateCcw,
    Trash2,
    TriangleAlert,
    Upload,
    WrapText,
} from 'lucide-react';
import { ArtifactCode, valueText } from './views/shared.jsx';
import { SymbolTable } from './views/SemanticsView.jsx';
import { tokenClass } from './views/TokensView.jsx';
import { Button, Diagnostic, Empty, Panel, Pill, Segments } from './ui.jsx';
import { pushToast } from './Toast.jsx';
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
        '&': { fontSize: `${fontSize}px`, color: 'var(--text)', backgroundColor: 'var(--surface)', height: '100%' },
        '.cm-content, .cm-gutter': { fontFamily: 'var(--mono)', lineHeight: '1.7' },
        '.cm-content': { padding: '12px 0 40px', caretColor: 'var(--syn-cursor)' },
        '.cm-cursor, .cm-dropCursor': { borderLeftColor: 'var(--syn-cursor)', borderLeftWidth: '2px' },
        '.cm-line': { padding: '0 20px 0 14px' },
        '.cm-scroller': { fontFamily: 'var(--mono)', overflow: 'auto' },
        '.cm-gutters': { backgroundColor: 'var(--surface)', border: 'none', color: 'var(--faint)', paddingLeft: '10px' },
        '.cm-lineNumbers .cm-gutterElement': { padding: '0 4px 0 8px', minWidth: '28px' },
        '.cm-activeLineGutter': { backgroundColor: 'transparent', color: 'var(--text)' },
        '.cm-activeLine': { backgroundColor: 'var(--syn-active-line)' },
        '&.cm-focused .cm-selectionBackground, .cm-selectionBackground, .cm-content ::selection': { backgroundColor: 'var(--selection)' },
        '.cm-selectionMatch': { backgroundColor: 'var(--blue-well)' },
        '.cm-matchingBracket, &.cm-focused .cm-matchingBracket': { backgroundColor: 'var(--blue-well)', outline: '1px solid var(--blue-rule)', borderRadius: '2px', color: 'inherit' },
        '.cm-diagnostic-line': { backgroundColor: 'var(--red-well)' },
        '.cm-jump-line': { backgroundColor: 'var(--blue-well)' },
        '&.cm-focused': { outline: 'none' },
    });
}

const setup = { foldGutter: false, highlightActiveLineGutter: true, highlightSelectionMatches: true };
const sourceHighlight = syntaxHighlighting(HighlightStyle.define([
    { tag: tags.keyword, color: 'var(--syn-keyword)' },
    { tag: tags.typeName, color: 'var(--syn-type)' },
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

function IconTool({ icon: Icon, label, ...props }) {
    return <button type="button" className="tool-button" aria-label={label} title={label} {...props}>
        <Icon size={15} aria-hidden="true" />
    </button>;
}

function SourceEditor({ workspace, target, diagnostic, onCursor, commands, banner }) {
    const commandRef = useRef(commands);
    commandRef.current = commands;
    const view = useRef(null);
    const file = useRef(null);
    const dragDepth = useRef(0);
    const [dragOver, setDragOver] = useState(false);
    const [copied, setCopied] = useState(false);
    const [fontSize, setFontSize] = useState(() => readNumber(FONT_SIZE_KEY, 14, 12, 18));
    const [wordWrap, setWordWrap] = useState(() => readBool(WRAP_KEY, false));

    const errorLine = diagnostic?.span?.start?.line;
    const errorSpan = diagnostic?.span;
    const targetLine = target?.line;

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

        const run = name => () => {
            commandRef.current?.[name]?.();
            return true;
        };
        const commandKeys = Prec.highest(keymap.of([
            { key: 'Mod-Enter', run: run('run') },
            { key: 'Mod-Shift-Enter', run: run('compare') },
            { key: 'Mod-b', run: run('compile') },
        ]));

        return [
            commandKeys,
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
        commands.loadExample(original ?? workspace.setup.examples[0], 'Reset to example');
    }

    async function copySource() {
        try {
            await navigator.clipboard.writeText(workspace.source);
            setCopied(true);
            pushToast('Source copied to clipboard', 'success');
            setTimeout(() => setCopied(false), 1400);
        } catch {
            pushToast('Clipboard unavailable', 'error');
        }
    }

    function hasFiles(event) {
        return event.dataTransfer?.types?.includes('Files');
    }

    const isModified = !workspace.build && !workspace.compiling;

    return <section className={`editor-pane ${dragOver ? 'is-drag-over' : ''}`} aria-label="Source editor">
        <div className="editor-tabs">
            <div className="editor-tab" aria-current="true">
                <FileCode2 size={14} aria-hidden="true" />
                <span className="editor-tab-name">{workspace.filename}</span>
                {isModified && <span className="modified-dot" title="Modified since last compile" aria-hidden="true" />}
            </div>
            <div className="editor-tools">
                <div className="font-stepper" role="group" aria-label="Editor font size">
                    <IconTool icon={Minus} label="Decrease font size" disabled={fontSize <= 12} onClick={() => adjustFont(-1)} />
                    <span className="font-stepper-value" aria-hidden="true">{fontSize}</span>
                    <IconTool icon={Plus} label="Increase font size" disabled={fontSize >= 18} onClick={() => adjustFont(1)} />
                </div>
                <span className="tool-divider" aria-hidden="true" />
                <IconTool icon={WrapText} label="Toggle word wrap" aria-pressed={wordWrap} onClick={toggleWrap} />
                <IconTool icon={copied ? Check : Copy} label="Copy source" onClick={copySource} />
                <IconTool icon={FolderOpen} label="Open file" onClick={() => file.current?.click()} disabled={!workspace.setup} />
                <IconTool icon={RotateCcw} label="Reset to example" onClick={reset} disabled={!workspace.setup} />
                <input hidden ref={file} type="file" accept=".c,.mc,.txt,text/plain" aria-label="Load source file" onChange={event => {
                    const source = event.target.files[0];
                    if (source) workspace.upload(source);
                    event.target.value = '';
                }} />
            </div>
        </div>
        {banner}
        <div
            className="editor-surface"
            onDragEnter={event => {
                if (!hasFiles(event)) return;
                event.preventDefault();
                dragDepth.current += 1;
                setDragOver(true);
            }}
            onDragOver={event => {
                if (!hasFiles(event)) return;
                event.preventDefault();
                event.dataTransfer.dropEffect = 'copy';
            }}
            onDragLeave={event => {
                if (!hasFiles(event)) return;
                event.preventDefault();
                dragDepth.current = Math.max(0, dragDepth.current - 1);
                if (dragDepth.current === 0) setDragOver(false);
            }}
            onDrop={event => {
                event.preventDefault();
                dragDepth.current = 0;
                setDragOver(false);
                const dropped = event.dataTransfer?.files?.[0];
                if (dropped && workspace.setup) workspace.upload(dropped);
            }}
        >
            <CodeMirror className="editor-cm" value={workspace.source} theme="none" onChange={workspace.changeSource}
                extensions={extensions} basicSetup={setup} height="100%"
                onCreateEditor={editor => { view.current = editor; }}
                onUpdate={update => {
                    if (!update.selectionSet && !update.docChanged) return;
                    const position = update.state.selection.main.head;
                    const line = update.state.doc.lineAt(position);
                    onCursor?.([line.number, position - line.from + 1]);
                }}
                aria-label="Mini-C source editor" />
            {dragOver && <div className="editor-dropzone" aria-live="polite">
                <div className="editor-dropzone-card">
                    <Upload size={22} aria-hidden="true" />
                    <strong>Drop a Mini-C source file</strong>
                    <small>UTF-8 .c, .mc or .txt · up to 128 KiB</small>
                </div>
            </div>}
        </div>
    </section>;
}

export function BuildStatus({ workspace, choose }) {
    const phases = workspace.build?.compilation.phases ?? [];
    const halted = workspace.build && !workspace.build.compilation.succeeded;
    return <Panel title="Build diagnostics" icon={workspace.build?.compilation.succeeded ? Check : AlertCircle}
        actions={workspace.build && <code className="metadata">{workspace.build.elapsed_ms} ms</code>}>
        <p className="panel-body build-summary-line">{!workspace.build ? 'Not compiled yet.' : halted
            ? (() => {
                const failedIndex = PHASES.findIndex(([name]) => phases.find(item => item.phase === name && !item.succeeded));
                const failed = PHASES[failedIndex];
                return <>Stopped at <button type="button" className="text-button" onClick={() => choose(failed[2])}>{failedIndex + 1}. {failed[1]}</button>
                    {failedIndex < 5 ? `; phases ${failedIndex + 2}–6 were not reached.` : '.'}</>;
            })()
            : `All 6 phases passed in ${workspace.build.elapsed_ms} ms.`}</p>
    </Panel>;
}

const RUN_STATES = {
    completed: ['Completed', 'ok'],
    runtime_error: ['Runtime error', 'error'],
    resource_limit: ['Resource limit', 'warn'],
    cancelled: ['Stopped', 'warn'],
};

function TerminalPanel({ workspace, choose, jump, open, onToggle }) {
    const [tab, setTab] = useState('terminal');
    const compilation = workspace.build?.compilation;
    const problems = compilation?.phases.flatMap(phase => phase.diagnostics) ?? [];
    const run = workspace.run?.mode !== 'compare' ? workspace.run : null;
    const isRunning = Boolean(run?.running);
    const result = run?.result;
    const [stateLabel, stateTone] = isRunning ? ['Running', 'busy'] : RUN_STATES[result?.status] ?? [null, 'idle'];
    const runtimeDiagnostic = result?.diagnostics?.[0];
    const lineCount = workspace.input ? workspace.input.replace(/\n$/, '').split(/\r?\n/).length : 0;

    return <section className={`terminal-panel ${open ? 'open' : 'collapsed'}`} aria-label="Run panel">
        <div className="terminal-panel-head">
            <div className="panel-tabs" role="tablist" aria-label="Run panel tabs">
                <button type="button" role="tab" aria-selected={tab === 'terminal'} onClick={() => { setTab('terminal'); if (!open) onToggle(); }}>
                    Terminal
                </button>
                <button type="button" role="tab" aria-selected={tab === 'problems'} onClick={() => { setTab('problems'); if (!open) onToggle(); }}>
                    Problems {problems.length > 0 && <span className="tab-count error">{problems.length}</span>}
                </button>
            </div>
            {stateLabel && <span className={`run-state ${stateTone}`}>
                <span className="run-state-dot" aria-hidden="true" />{stateLabel}
                {result?.return_value && !isRunning && <code>return {valueText(result.return_value.value)}</code>}
            </span>}
            <div className="terminal-panel-tools">
                <Segments label="TAC version" value={workspace.mode} onChange={workspace.changeMode}
                    options={[['optimized', 'Optimized'], ['original', 'Original']]} />
                <IconTool icon={Trash2} label="Clear output" disabled={!run || isRunning} onClick={workspace.retireRun} />
                <IconTool icon={ArrowUpRight} label="Open in console" onClick={() => choose('execution')} />
                <IconTool icon={open ? ChevronDown : ChevronUp} label={open ? 'Collapse panel' : 'Expand panel'} onClick={onToggle} />
            </div>
        </div>
        {open && tab === 'terminal' && <div className="terminal-body">
            <div className="stdin-pane">
                <div className="pane-label">
                    <label htmlFor="program-input">stdin</label>
                    <span>{lineCount} {lineCount === 1 ? 'line' : 'lines'}</span>
                    {workspace.input && <button type="button" className="text-button" onClick={() => workspace.changeInput('')}>Clear</button>}
                </div>
                <textarea id="program-input" spellCheck="false" value={workspace.input}
                    onChange={event => workspace.changeInput(event.target.value)}
                    placeholder={'5\n'} aria-label="Program input (Standard input stream)" aria-describedby="program-input-guide" />
                <small id="program-input-guide">One signed integer per line</small>
            </div>
            <div className="stdout-pane">
                <div className="pane-label">
                    <span className="pane-label-title">stdout</span>
                    {run && !isRunning && result && typeof result.input_consumed === 'number' &&
                        <span>{result.input_consumed} of {lineCount} input {lineCount === 1 ? 'line' : 'lines'} read</span>}
                </div>
                {run ? <div className="stdout-scroll">
                    {run.error && <div className="stdout-error">{run.error}</div>}
                    <pre className="drawer-stdout" aria-label="Program output">
                        {run.stdout || <span className="terminal-muted">{isRunning ? 'Waiting for output…' : 'No output'}</span>}
                        {isRunning && <span className="terminal-cursor" aria-hidden="true" />}
                    </pre>
                    {runtimeDiagnostic && <div className="stdout-diagnostic" role="alert">
                        <TriangleAlert size={14} aria-hidden="true" />
                        <span><strong>{runtimeDiagnostic.message}</strong> at line {runtimeDiagnostic.span.start.line}, column {runtimeDiagnostic.span.start.column}</span>
                        <button type="button" className="text-button" onClick={() => jump(runtimeDiagnostic.span.start.line)}>Go to source</button>
                        <button type="button" className="text-button" onClick={() => choose('execution')}>Details</button>
                    </div>}
                </div> : <div className="stdout-empty">
                    <span>{compilation?.succeeded ? 'Run the program to see its output here.' : 'Compile the program to enable running.'}</span>
                </div>}
            </div>
        </div>}
        {open && tab === 'problems' && <div className="problems-body">
            {problems.length ? problems.map((item, index) => <button type="button" key={index} className="problem-row"
                onClick={() => jump(item.span.start.line)}>
                <TriangleAlert size={14} aria-hidden="true" />
                <span className="problem-message">{item.message}</span>
                <span className="problem-meta">{item.phase} · Ln {item.span.start.line}, Col {item.span.start.column}</span>
            </button>) : <div className="stdout-empty"><span>{compilation ? 'No problems in this build.' : 'Compile to check for problems.'}</span></div>}
        </div>}
    </section>;
}

function TokenList({ tokens, jump }) {
    return <ol className="token-list" aria-label="Token stream">
        {tokens.map((token, index) => <li key={index}>
            <button type="button" onClick={() => jump(token.line)} title={`Go to line ${token.line}`}>
                <span className="token-list-pos">{token.line}:{token.column}</span>
                <span className={`token-list-lexeme ${tokenClass(token.token_type)}`}>{token.lexeme || 'EOF'}</span>
                <span className="token-list-type">{token.token_type}</span>
            </button>
        </li>)}
    </ol>;
}

const INSPECTOR_TABS = [
    ['tokens', 'Tokens'],
    ['symbols', 'Symbols'],
    ['tac', 'TAC'],
    ['optimized', 'Optimized'],
    ['mips', 'MIPS'],
];
const INSPECTOR_TARGET = { tokens: 'tokens', symbols: 'semantics', tac: 'tac', optimized: 'optimize', mips: 'mips' };

function WorkspaceInspector({ workspace, choose, jump }) {
    const [tab, setTab] = useState('tokens');
    const build = workspace.build ?? workspace.staleBuild;
    const stale = !workspace.build && Boolean(workspace.staleBuild);
    const phases = build?.compilation.phases ?? [];
    const get = name => phases.find(phase => phase.phase === name)?.artifact;
    const tokens = get('Lexical');
    const semantic = get('Semantic');
    const files = { tac: 'tac.txt', optimized: 'optimized_tac.txt', mips: 'program.asm' };
    let contents = <Empty pending={workspace.compiling}>{workspace.compiling ? 'Compiling…' : 'Compile to inspect this phase.'}</Empty>;
    if (tab === 'tokens' && tokens) {
        contents = <div className="inspector-section">
            <div className="inspector-section-head"><h3>Lexical token stream</h3><span>{tokens.length} tokens</span></div>
            <TokenList tokens={tokens} jump={jump} />
        </div>;
    }
    if (tab === 'symbols' && semantic) {
        contents = <div className="inspector-section">
            <div className="inspector-section-head"><h3>Symbol table</h3><span>{semantic.symbols.length} bindings</span></div>
            <SymbolTable rows={semantic.symbols} jump={jump} />
        </div>;
    }
    if (files[tab] && build?.artifacts.includes(files[tab])) {
        contents = <ArtifactCode build={build} name={files[tab]} syntax={tab === 'mips' ? 'mips' : undefined} />;
    }
    return <section className="inspector" aria-label="Compiler inspector">
        <div className="inspector-head">
            <div className="panel-tabs" role="tablist" aria-label="Inspector phase">
                {INSPECTOR_TABS.map(([id, label]) => <button type="button" role="tab" key={id} aria-selected={tab === id}
                    onClick={() => setTab(id)}>{label}</button>)}
            </div>
            <IconTool icon={ArrowUpRight} label="Open full view" onClick={() => choose(INSPECTOR_TARGET[tab])} />
        </div>
        <div className={`inspector-body ${stale ? 'is-stale' : ''}`}>
            {stale && <p className="stale-note">Out of date · showing the last build</p>}
            {contents}
        </div>
    </section>;
}

export function WorkspaceView({ workspace, target, choose, jump, onCursor, isMobile, commands }) {
    const [panelOpen, setPanelOpen] = useState(true);
    const compilation = workspace.build?.compilation;
    const diagnostic = compilation?.phases.find(phase => !phase.succeeded)?.diagnostics[0];
    const running = workspace.run?.running;

    useEffect(() => {
        if (running) setPanelOpen(true);
    }, [running]);

    const banner = diagnostic && <div className="halted-banner">
        <Diagnostic diagnostic={diagnostic} title="Compilation halted" jump={jump} />
    </div>;
    const editorColumn = <div className="ide-main">
        <SourceEditor workspace={workspace} diagnostic={diagnostic} target={target} onCursor={onCursor} commands={commands} banner={banner} />
        <TerminalPanel workspace={workspace} choose={choose} jump={jump} open={panelOpen} onToggle={() => setPanelOpen(value => !value)} />
    </div>;

    const inspector = <WorkspaceInspector workspace={workspace} choose={choose} jump={jump} />;

    if (isMobile) return <div className="ide ide-stacked">{editorColumn}{inspector}</div>;

    return <ResizableSplit
        storageKey="mini-c-split-ide"
        defaultLeft={63}
        minLeft={40}
        maxLeft={80}
        className="ide"
        left={editorColumn}
        right={inspector}
    />;
}
