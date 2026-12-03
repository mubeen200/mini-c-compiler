import { Component, Suspense, lazy, useEffect, useMemo, useRef, useState } from 'react';
import {
    AlertCircle,
    BookOpen,
    Braces,
    Check,
    ChevronDown,
    ChevronRight,
    Download,
    FileCode2,
    FileJson,
    FileSpreadsheet,
    FileText,
    FolderArchive,
    Hammer,
    Keyboard,
    Loader2,
    Menu,
    Moon,
    Search,
    Settings2,
    Sun,
    Terminal,
    X,
} from 'lucide-react';
import { CommandPalette, ShortcutsDialog } from './CommandPalette.jsx';
import { SemanticsView } from './views/SemanticsView.jsx';
import { TokensView } from './views/TokensView.jsx';
import { ToastViewport, pushToast } from './Toast.jsx';
import { BuildStatus, WorkspaceView } from './WorkspaceView.jsx';
import { useTheme } from './theme.js';
import { ArtifactLink, Button, Diagnostic, Empty, Notice, PageHeading, Panel } from './ui.jsx';
import { PHASES, artifactUrl, useWorkspace } from './workspace.js';

const SyntaxView = lazy(() => import('./AstView.jsx').then(mod => ({ default: mod.SyntaxView })));
const TacView = lazy(() => import('./views/TacView.jsx').then(mod => ({ default: mod.TacView })));
const MipsView = lazy(() => import('./views/MipsView.jsx').then(mod => ({ default: mod.MipsView })));
const ExecutionView = lazy(() => import('./ExecutionView.jsx').then(mod => ({ default: mod.ExecutionView })));

class ViewErrorBoundary extends Component {
    constructor(props) {
        super(props);
        this.state = { error: null };
    }
    static getDerivedStateFromError(error) {
        return { error };
    }
    componentDidUpdate(prevProps) {
        if (prevProps.resetKey !== this.props.resetKey && this.state.error) {
            this.setState({ error: null });
        }
    }
    render() {
        if (this.state.error) {
            return <Panel title="Unable to render view">
                <div className="panel-body stack">
                    <Notice><strong>Something went wrong while rendering this view.</strong><p>{this.state.error.message}</p></Notice>
                    <div className="inline">
                        <Button primary onClick={() => this.setState({ error: null })}>Retry view</Button>
                        <Button onClick={this.props.onHome}>Return to workspace</Button>
                    </div>
                </div>
            </Panel>;
        }
        return this.props.children;
    }
}

const nav = [
    ['workspace', 'Workspace'],
    ['workbench', 'Workbench'],
    ['execution', 'Execution'],
    ['diagnostics', 'Diagnostics'],
    ['docs', 'Docs'],
];
const pages = new Set([...nav.map(([id]) => id), ...PHASES.map(([, , id]) => id)]);
const readPage = () => {
    const id = window.location.hash.slice(1);
    return pages.has(id) ? id : 'workspace';
};
const limitLabels = [
    ['max_steps', 'Instruction budget'], ['max_call_depth', 'Call depth'],
    ['max_memory_words', 'Memory words'], ['max_output_chars', 'Output characters'],
    ['max_input_line_length', 'Input line length'],
];

const ARTIFACT_GROUPS = [
    ['Source & bundle', ['program.c', 'compilation.json']],
    ['Front-end (Phases 1–3)', ['tokens.json', 'tokens.csv', 'ast.json', 'ast.txt', 'annotated_ast.json', 'symbols.json']],
    ['IR & optimization (Phases 4–5)', ['tac.txt', 'quadruples.json', 'optimization.json', 'optimized_tac.txt', 'optimization_log.txt']],
    ['Target assembly (Phase 6)', ['program.asm']],
];

function artifactIcon(name) {
    if (name.endsWith('.json')) return FileJson;
    if (name.endsWith('.csv')) return FileSpreadsheet;
    if (name.endsWith('.c') || name.endsWith('.asm')) return FileCode2;
    return FileText;
}

function Settings({ workspace, onClose }) {
    const modal = useRef(null);
    const [draft, setDraft] = useState(workspace.limits);
    useEffect(() => { modal.current?.showModal(); }, []);
    return <dialog className="settings" ref={modal} onClose={onClose} onClick={event => {
        if (event.target === event.currentTarget) event.currentTarget.close();
    }}>
        <form className="stack" onSubmit={event => {
            event.preventDefault();
            workspace.changeLimits(Object.fromEntries(Object.entries(draft).map(([key, value]) => [key, Number(value)])));
            pushToast('Execution limits updated', 'success');
            modal.current.close();
        }}>
            <div className="spread"><h2><Settings2 size={18} />Execution limits</h2>
                <Button icon={X} aria-label="Close settings" onClick={() => modal.current.close()} /></div>
            <p>Limits apply independently to each TAC execution.</p>
            {limitLabels.map(([key, label]) => <label className="limit-field" key={key}>
                <span>{label}</span><input type="number" required step="1" min={key === 'max_output_chars' ? 0 : 1}
                    max={workspace.setup.limit_caps[key]} value={draft[key]}
                    onChange={event => setDraft({ ...draft, [key]: event.target.value })} />
            </label>)}
            <div className="spread">
                <Button onClick={() => setDraft(workspace.setup.limits)}>Restore defaults</Button>
                <button type="submit" className="button primary">Apply limits</button>
            </div>
        </form>
    </dialog>;
}

function ArtifactMenu({ build }) {
    const [open, setOpen] = useState(false);
    const containerRef = useRef(null);
    const triggerRef = useRef(null);

    useEffect(() => {
        setOpen(false);
    }, [build?.id]);

    useEffect(() => {
        if (!open) return;
        function handlePointerDown(event) {
            if (containerRef.current && !containerRef.current.contains(event.target)) {
                setOpen(false);
            }
        }
        function handleKeyDown(event) {
            if (event.key === 'Escape') {
                event.preventDefault();
                setOpen(false);
                triggerRef.current?.focus();
            }
        }
        document.addEventListener('pointerdown', handlePointerDown);
        document.addEventListener('keydown', handleKeyDown);
        return () => {
            document.removeEventListener('pointerdown', handlePointerDown);
            document.removeEventListener('keydown', handleKeyDown);
        };
    }, [open]);

    const { groups, hasZip, fileCount } = useMemo(() => {
        if (!build) return { groups: [], hasZip: false, fileCount: 0 };
        const available = new Set(build.artifacts);
        const zip = available.has('artifacts.zip');
        const seen = new Set(['artifacts.zip']);
        const grouped = [];
        for (const [label, names] of ARTIFACT_GROUPS) {
            const present = names.filter(name => available.has(name));
            if (present.length) {
                present.forEach(name => seen.add(name));
                grouped.push([label, present]);
            }
        }
        const extras = build.artifacts.filter(name => !seen.has(name));
        if (extras.length) grouped.push(['Other', extras]);
        return {
            groups: grouped,
            hasZip: zip,
            fileCount: build.artifacts.filter(name => name !== 'artifacts.zip').length,
        };
    }, [build]);

    if (!build) return null;

    const zipUrl = hasZip ? artifactUrl(build, 'artifacts.zip') : null;

    return <div className="artifact-menu" ref={containerRef}>
        <button
            ref={triggerRef}
            type="button"
            className={`button artifact-trigger ${open ? 'open' : ''}`}
            aria-haspopup="true"
            aria-expanded={open}
            onClick={() => setOpen(value => !value)}
        >
            <Download size={14} aria-hidden="true" />
            <span>Artifacts</span>
            <span className="artifact-count" aria-hidden="true">{fileCount}</span>
            <ChevronDown size={13} className={`artifact-chevron ${open ? 'rotated' : ''}`} aria-hidden="true" />
        </button>
        {open && <div className="artifact-popover" role="region" aria-label="Compilation artifacts">
            <div className="artifact-groups">
                {groups.map(([groupLabel, items]) => <div className="artifact-group" key={groupLabel}>
                    <div className="artifact-group-label">{groupLabel}</div>
                    {items.map(name => {
                        const Icon = artifactIcon(name);
                        const url = artifactUrl(build, name);
                        return url && <a
                            key={name}
                            href={url}
                            download={name}
                            className="artifact-item"
                            onClick={() => {
                                setOpen(false);
                                pushToast(`Downloading ${name}`, 'info');
                            }}
                        >
                            <Icon size={14} aria-hidden="true" />
                            <span>{name}</span>
                        </a>;
                    })}
                </div>)}
            </div>
            {zipUrl && <div className="artifact-footer">
                <a
                    href={zipUrl}
                    download="artifacts.zip"
                    className="button primary artifact-zip-cta"
                    onClick={() => {
                        setOpen(false);
                        pushToast('Downloading artifacts.zip', 'info');
                    }}
                >
                    <FolderArchive size={15} aria-hidden="true" />
                    <span>Download all (.zip)</span>
                </a>
            </div>}
        </div>}
    </div>;
}

function Header({ workspace, page, choose, onCompile, onSettings, onPalette, theme, onToggleTheme }) {
    const stages = workspace.build?.compilation.phases ?? [];
    const diagnosticCount = stages.reduce((sum, item) => sum + item.diagnostics.length, 0);
    const passedCount = stages.filter(item => item.succeeded).length;
    const compilationSucceeded = workspace.build?.compilation.succeeded;
    const compilationHalted = workspace.build && !compilationSucceeded;
    const isRunning = Boolean(workspace.run?.running);
    const runStatus = workspace.run?.result?.status;
    const isModified = !workspace.build && !workspace.compiling && !workspace.loading;

    return <header className="shell">
        <div className="shell-row shell-inner">
            <button type="button" className="brand" onClick={() => choose('workspace')} aria-label="Mini-C Compiler home">
                <span className="brand-icon" aria-hidden="true">{'{C}'}</span>
                <span className="brand-copy">
                    <strong>Mini-C</strong>
                    <small>Compiler</small>
                </span>
            </button>
            <div className={`example-picker ${isModified ? 'modified' : ''}`}>
                <Braces size={15} aria-hidden="true" />
                <select aria-label="Example program" value={workspace.example} disabled={!workspace.setup} onChange={event => {
                    const example = workspace.setup?.examples.find(item => item.name === event.target.value);
                    if (example) {
                        choose('workspace');
                        workspace.loadExample(example);
                    }
                }}>
                    <option value="" disabled>{workspace.filename}</option>
                    {workspace.setup?.examples.map(item => <option key={item.name}>{item.name}</option>)}
                </select>
                <ChevronDown size={14} aria-hidden="true" />
            </div>
            <nav className="main-nav" aria-label="Workspace navigation">
                {nav.map(([id, label]) => <button type="button" key={id} onClick={() => choose(id)}
                    aria-current={page === id ? 'page' : undefined}>
                    <span>{label}</span>
                    {id === 'execution' && isRunning && <span className="nav-dot active" aria-hidden="true" />}
                    {id === 'diagnostics' && diagnosticCount > 0 && <span className="nav-badge error" aria-hidden="true">{diagnosticCount}</span>}
                </button>)}
            </nav>
            <div className="header-actions">
                <button type="button" className="button palette-trigger" aria-label="Open command palette"
                    title="Command palette (Ctrl/Cmd + K)" onClick={onPalette}>
                    <Search size={14} aria-hidden="true" />
                    <span className="palette-trigger-label">Commands</span>
                    <kbd>⌘ K</kbd>
                </button>
                <Button
                    className="theme-toggle"
                    icon={theme === 'dark' ? Sun : Moon}
                    aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
                    title={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
                    onClick={onToggleTheme}
                />
                <Button icon={Settings2} aria-label="Settings" title="Execution limits" onClick={onSettings} disabled={!workspace.setup} />
                <Button primary icon={workspace.compiling ? Loader2 : Hammer}
                    className={workspace.compiling ? 'is-busy' : ''}
                    aria-label={workspace.compiling ? 'Compiling' : 'Compile'}
                    onClick={onCompile}
                    disabled={workspace.loading || workspace.compiling || isRunning}>
                    {workspace.compiling ? 'Compiling…' : 'Compile'} <kbd title="Control or Command plus B">⌘ B</kbd>
                </Button>
            </div>
        </div>
        <div className={`pipeline-shell ${workspace.compiling ? 'compiling' : ''}`}>
            <div className="shell-inner pipeline">
                <div className={`pipeline-summary ${workspace.compiling ? 'compiling' : compilationSucceeded ? 'passed' : compilationHalted ? 'failed' : 'pending'}`}
                    aria-live="polite">
                    <span className="pipeline-dot" aria-hidden="true" />
                    <span className="pipeline-label">
                        {workspace.compiling ? 'Compiling' : compilationSucceeded ? `${passedCount}/6 passed` : compilationHalted ? 'Halted' : 'Pipeline'}
                    </span>
                    {compilationSucceeded && workspace.build?.elapsed_ms != null && (
                        <code className="pipeline-timing">{workspace.build.elapsed_ms} ms</code>
                    )}
                </div>
                <nav className="pipeline-stages" aria-label="Compilation phases">
                    {PHASES.map(([name, label, id], index) => {
                        const phase = stages.find(item => item.phase === name);
                        const status = workspace.compiling ? 'compiling' : phase ? phase.succeeded ? 'passed' : 'failed' : compilationHalted ? 'skipped' : 'pending';
                        const isActive = page === id;
                        return <div className="stage-slot" key={id}>
                            <button type="button" className={`stage ${status}`}
                                onClick={() => choose(id)} aria-current={isActive ? 'page' : undefined}
                                title={`${label}: ${status}`}>
                                <span className="stage-index">{index + 1}.</span>{' '}
                                <span className="stage-name">{label}</span>
                                <span className="stage-state" aria-hidden="true">
                                    {status === 'passed' ? <Check size={12} strokeWidth={2.75} /> :
                                        status === 'failed' ? <X size={12} strokeWidth={2.75} /> :
                                            status === 'compiling' ? <Loader2 size={12} className="spin" /> : null}
                                </span>
                            </button>
                            {index < PHASES.length - 1 && (
                                <ChevronRight size={13} className={`stage-connector ${status === 'passed' ? 'passed' : status === 'failed' ? 'failed' : ''}`} aria-hidden="true" />
                            )}
                        </div>;
                    })}
                </nav>
                <div className="pipeline-actions">
                    <ArtifactMenu build={workspace.build} />
                    <Button icon={Terminal} className="console-button"
                        aria-current={page === 'execution' ? 'page' : undefined}
                        onClick={() => choose('execution')}>
                        <span>Console</span>
                        {(isRunning || runStatus) && (
                            <span className={`console-dot ${isRunning ? 'running' : runStatus === 'completed' ? 'ok' : runStatus === 'runtime_error' ? 'error' : 'warn'}`}
                                aria-hidden="true" />
                        )}
                    </Button>
                </div>
            </div>
        </div>
    </header>;
}

function Docs() {
    return <div className="stack docs">
        <PageHeading title="Mini-C language guide" description="A quick reference for programs in the compiler workspace." />
        <Panel title="Write and run a program" icon={BookOpen}>
            <div className="panel-body stack">
                <p>Start with an example or open a UTF-8 source file. Compile to inspect the six phases, then use Run or Compare to execute TAC with the buffered input.</p>
                <pre className="well">{'int main() {\n    int value = input();\n    print(value * 2);\n    return 0;\n}'}</pre>
                <p><code>input()</code> reads one signed decimal integer per line. <code>print(value)</code> writes a scalar followed by a newline.</p>
            </div>
        </Panel>
        <Panel title="Language and execution" icon={Braces}>
            <div className="panel-body stack">
                <p>Use <code>int</code>, <code>float</code>, <code>char</code>, and <code>bool</code>, scalar parameters, fixed-size one-dimensional arrays, and recursive functions. An <code>int main()</code> entry point is required.</p>
                <p>Mini-C evaluates expressions from left to right and short-circuits logical operators. The compiler checks types and scopes, and execution reports array bounds, division, and input errors with source locations.</p>
                <p>Download <code>program.asm</code> from MIPS to run it in an external simulator. Use the Execution view to inspect TAC VM output and limits.</p>
            </div>
        </Panel>
    </div>;
}

export function App() {
    const workspace = useWorkspace();
    const { theme, toggleTheme } = useTheme();
    const [page, setPage] = useState(readPage);
    const [runtimeView, setRuntimeView] = useState('run');
    const [settings, setSettings] = useState(false);
    const [paletteOpen, setPaletteOpen] = useState(false);
    const [shortcutsOpen, setShortcutsOpen] = useState(false);
    const [target, setTarget] = useState(null);
    const [mobileMenu, setMobileMenu] = useState(false);
    const mobileTriggerRef = useRef(null);
    const mobileDrawerRef = useRef(null);
    const build = workspace.build;
    const phases = build?.compilation.phases ?? [];
    const diagnosticCount = phases.reduce((sum, item) => sum + item.diagnostics.length, 0);
    const phase = name => phases.find(item => item.phase === name);
    const artifact = name => phase(name)?.artifact;

    useEffect(() => {
        function change() {
            setPage(readPage());
            window.scrollTo(0, 0);
        }
        window.addEventListener('hashchange', change);
        return () => window.removeEventListener('hashchange', change);
    }, []);

    useEffect(() => {
        if (!mobileMenu) return;
        const previousOverflow = document.body.style.overflow;
        document.body.style.overflow = 'hidden';
        const drawer = mobileDrawerRef.current;
        const focusables = () => drawer ? [...drawer.querySelectorAll('button:not(:disabled), a[href], [tabindex]:not([tabindex="-1"])')] : [];
        requestAnimationFrame(() => focusables()[0]?.focus());

        function trapTab(event) {
            if (event.key !== 'Tab') return;
            const list = focusables();
            if (!list.length) return;
            const first = list[0];
            const last = list.at(-1);
            if (event.shiftKey && document.activeElement === first) {
                event.preventDefault();
                last.focus();
            } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault();
                first.focus();
            }
        }
        document.addEventListener('keydown', trapTab);
        return () => {
            document.body.style.overflow = previousOverflow;
            document.removeEventListener('keydown', trapTab);
            mobileTriggerRef.current?.focus();
        };
    }, [mobileMenu]);

    function choose(id, focus = null) {
        setPage(id);
        setTarget(focus);
        setMobileMenu(false);
        if (readPage() !== id) window.location.hash = id;
        window.scrollTo(0, 0);
    }

    function jump(line) {
        choose('workspace', { line });
    }

    function run(mode) {
        setRuntimeView(mode === 'compare' ? 'compare' : 'run');
        choose('execution');
        workspace.start(mode);
    }

    function handleToggleTheme() {
        const next = theme === 'dark' ? 'light' : 'dark';
        toggleTheme();
        pushToast(next === 'dark' ? 'Switched to Dark IDE theme' : 'Switched to Light Studio theme', 'info');
    }

    async function handleCompile() {
        const result = await workspace.compile();
        if (!result) return;
        if (result.compilation.succeeded) {
            pushToast(`Compiled 6/6 phases in ${result.elapsed_ms} ms`, 'success');
        } else {
            const failed = result.compilation.phases.find(item => !item.succeeded);
            pushToast(`Build stopped at ${failed?.phase ?? 'compiler'} phase`, 'error');
        }
    }

    useEffect(() => {
        function shortcut(event) {
            const mod = event.metaKey || event.ctrlKey;
            const key = event.key.toLowerCase();

            if (mod && !event.altKey && !event.shiftKey && key === 'k') {
                event.preventDefault();
                setPaletteOpen(v => !v);
                return;
            }
            if (event.repeat) return;
            if (mod && !event.altKey && !event.shiftKey && key === 'b') {
                event.preventDefault();
                if (!workspace.compiling && !workspace.run?.running && !workspace.loading) handleCompile();
                return;
            }
            if (mod && !event.altKey && event.key === 'Enter') {
                if (workspace.build?.compilation.succeeded && !workspace.run?.running) {
                    event.preventDefault();
                    run(event.shiftKey ? 'compare' : workspace.mode);
                }
                return;
            }
            if (event.key === 'Escape' && mobileMenu) {
                setMobileMenu(false);
                return;
            }

            const targetEl = event.target;
            const isEditable = targetEl && (
                targetEl.tagName === 'INPUT' ||
                targetEl.tagName === 'TEXTAREA' ||
                targetEl.tagName === 'SELECT' ||
                targetEl.isContentEditable ||
                targetEl.closest?.('.cm-editor')
            );
            if (isEditable || mod || event.altKey) return;

            if (event.key === '?') {
                event.preventDefault();
                setShortcutsOpen(v => !v);
                return;
            }
            if (!event.shiftKey && key >= '1' && key <= '6') {
                const phaseEntry = PHASES[Number(key) - 1];
                if (phaseEntry) {
                    event.preventDefault();
                    choose(phaseEntry[2]);
                }
            }
        }
        window.addEventListener('keydown', shortcut);
        return () => window.removeEventListener('keydown', shortcut);
    }, [workspace, mobileMenu]);

    function unavailable(title, name) {
        const diagnostic = phase(name)?.diagnostics[0];
        return <div className="stack"><PageHeading title={title} />
            {diagnostic ? <Diagnostic diagnostic={diagnostic} jump={jump} /> :
                <Panel><Empty pending={workspace.compiling}>{workspace.compiling ? 'Compiling…' : 'Compile source through this phase to view its output.'}</Empty></Panel>}
        </div>;
    }

    function content() {
        if (page === 'workspace' || page === 'workbench') return <WorkspaceView workspace={workspace}
            workbench={page === 'workbench'} target={target} choose={choose} onRun={run} jump={jump} />;
        if (page === 'diagnostics') return <div className="stack">
            <PageHeading title="Diagnostics" description="Build phase status and compiler diagnostics for the active source." />
            <BuildStatus workspace={workspace} choose={choose} />
            {phases.flatMap(item => item.diagnostics).map((item, index) => <Diagnostic diagnostic={item} jump={jump} key={index} />)}
            {build?.compilation.succeeded && <Notice tone="success"><strong>No diagnostics reported</strong><span>All six compilation phases passed cleanly.</span></Notice>}
        </div>;
        if (page === 'tokens') return artifact('Lexical') ?
            <TokensView key={build.id} tokens={artifact('Lexical')} build={build} source={workspace.source} jump={jump} /> : unavailable('Tokens', 'Lexical');
        if (page === 'syntax') return artifact('Syntax') ?
            <SyntaxView key={build.id} ast={artifact('Syntax')} build={build} source={workspace.source} jump={jump} /> : unavailable('Syntax tree', 'Syntax');
        if (page === 'semantics') return artifact('Semantic') ?
            <SemanticsView key={build.id} artifact={artifact('Semantic')} build={build} jump={jump} /> : unavailable('Semantic analysis', 'Semantic');
        if (page === 'tac' || page === 'optimize') {
            const required = page === 'optimize' ? 'Optimization' : 'Intermediate';
            return artifact(required) ? <TacView key={`${build.id}:${page}`} build={build} intermediate={artifact('Intermediate')}
                optimization={artifact('Optimization')} initial={page === 'tac' ? 'original' : 'compare'} jump={jump} />
                : unavailable('Three-address code', required);
        }
        if (page === 'mips') return artifact('Code Generation') ?
            <MipsView key={build.id} artifact={artifact('Code Generation')} build={build} />
            : unavailable('MIPS assembly', 'Code Generation');
        if (page === 'execution') return <ExecutionView workspace={workspace} view={runtimeView} setView={setRuntimeView} onRun={run} choose={choose} jump={jump} />;
        return <Docs />;
    }

    const activeNavLabel = nav.find(([id]) => id === page)?.[1] ?? PHASES.find(([, , id]) => id === page)?.[1] ?? 'Workspace';
    const liveAnnouncement = workspace.compiling
        ? 'Compiling Mini-C source.'
        : build?.compilation.succeeded
            ? `Compilation succeeded across all 6 phases in ${build.elapsed_ms} milliseconds.`
            : build
                ? `Build stopped with ${diagnosticCount} ${diagnosticCount === 1 ? 'diagnostic' : 'diagnostics'}.`
                : '';

    return <>
        <a className="skip-link" href="#main-content" onClick={event => {
            event.preventDefault();
            document.getElementById('main-content').focus();
        }}>Skip to workspace</a>
        <div className="sr-only" role="status" aria-live="polite" aria-atomic="true">{liveAnnouncement}</div>
        <Header workspace={workspace} page={page} choose={choose} onCompile={handleCompile}
            onSettings={() => setSettings(true)} onPalette={() => setPaletteOpen(true)}
            theme={theme} onToggleTheme={handleToggleTheme} />
        <main className="shell-inner main-content" id="main-content" tabIndex={-1}>
            <div className="mobile-nav">
                <Button ref={mobileTriggerRef} className="mobile-nav-trigger" icon={Menu} onClick={() => setMobileMenu(true)} aria-expanded={mobileMenu}>
                    <span>Workspace navigation</span>
                    <small className="mobile-nav-current" aria-hidden="true">{activeNavLabel}</small>
                </Button>
            </div>
            {mobileMenu && <div className="mobile-drawer-backdrop" onClick={() => setMobileMenu(false)}>
                <aside ref={mobileDrawerRef} className="mobile-drawer" role="dialog" aria-modal="true" aria-label="Mobile navigation"
                    onClick={event => event.stopPropagation()}>
                    <div className="mobile-drawer-head">
                        <strong>Mini-C Compiler</strong>
                        <Button icon={X} aria-label="Close navigation" onClick={() => setMobileMenu(false)} />
                    </div>
                    <nav className="mobile-drawer-body" aria-label="Mobile views">
                        <div className="mobile-drawer-section">
                            <span className="mobile-drawer-label">Workspace</span>
                            {nav.map(([id, name]) => (
                                <button type="button" key={id} className="mobile-drawer-item"
                                    aria-current={page === id ? 'page' : undefined}
                                    onClick={() => choose(id)}>
                                    <span>{name}</span>
                                    {id === 'diagnostics' && diagnosticCount > 0 && <span className="nav-badge error">{diagnosticCount}</span>}
                                </button>
                            ))}
                        </div>
                        <div className="mobile-drawer-section">
                            <span className="mobile-drawer-label">Compilation Phases</span>
                            {PHASES.map(([name, label, id], idx) => {
                                const rec = phases.find(item => item.phase === name);
                                const status = rec ? (rec.succeeded ? 'passed' : 'failed') : 'pending';
                                return <button type="button" key={id} className="mobile-drawer-item"
                                    aria-current={page === id ? 'page' : undefined}
                                    onClick={() => choose(id)}>
                                    <span>{idx + 1}. {label}</span>
                                    {status !== 'pending' && (
                                        <span className={`palette-status ${status}`} aria-hidden="true">
                                            {status === 'passed' ? '✓' : '×'}
                                        </span>
                                    )}
                                </button>;
                            })}
                        </div>
                        <div className="mobile-drawer-section">
                            <span className="mobile-drawer-label">Quick Actions</span>
                            <button type="button" className="mobile-drawer-item" onClick={() => { setMobileMenu(false); setPaletteOpen(true); }}>
                                <Search size={15} aria-hidden="true" /><span>Command palette</span>
                            </button>
                            <button type="button" className="mobile-drawer-item" onClick={() => { setMobileMenu(false); handleToggleTheme(); }}>
                                {theme === 'dark' ? <Sun size={15} aria-hidden="true" /> : <Moon size={15} aria-hidden="true" />}
                                <span>{theme === 'dark' ? 'Switch to Light theme' : 'Switch to Dark theme'}</span>
                            </button>
                            <button type="button" className="mobile-drawer-item" onClick={() => { setMobileMenu(false); setShortcutsOpen(true); }}>
                                <Keyboard size={15} aria-hidden="true" /><span>Keyboard shortcuts</span>
                            </button>
                        </div>
                    </nav>
                </aside>
            </div>}
            {workspace.error && <Notice action={<Button icon={X} aria-label="Dismiss error" onClick={() => workspace.setError('')} />}>{workspace.error}</Notice>}
            {workspace.loading ? <Panel><Empty pending>Connecting to the compiler…</Empty></Panel> : (
                <ViewErrorBoundary resetKey={`${page}:${build?.id ?? ''}`} onHome={() => choose('workspace')}>
                    <Suspense fallback={<Panel><Empty pending>Loading view…</Empty></Panel>}>
                        {content()}
                    </Suspense>
                </ViewErrorBoundary>
            )}
        </main>
        <footer className="footer"><div className="shell-inner">
            <span className="footer-credit">Compiler Construction Lab <span>Mubeen & Ashar</span></span>
            <div className="inline footer-tools">
                {diagnosticCount > 0 && <button type="button" className="footer-diagnostic-link" onClick={() => choose('diagnostics')}>
                    <AlertCircle size={13} aria-hidden="true" />
                    <span>{diagnosticCount} build {diagnosticCount === 1 ? 'diagnostic' : 'diagnostics'}</span>
                </button>}
                <button type="button" className="footer-shortcut-btn" onClick={() => setShortcutsOpen(true)} title="Keyboard shortcuts (?)">
                    <Keyboard size={13} aria-hidden="true" />
                    <span>Shortcuts</span>
                    <kbd>?</kbd>
                </button>
            </div>
        </div></footer>
        {settings && workspace.setup && <Settings workspace={workspace} onClose={() => setSettings(false)} />}
        <CommandPalette
            open={paletteOpen}
            onClose={() => setPaletteOpen(false)}
            workspace={workspace}
            theme={theme}
            onToggleTheme={handleToggleTheme}
            choose={choose}
            onRun={run}
            onSettings={() => setSettings(true)}
            onShortcuts={() => setShortcutsOpen(true)}
            onNotify={pushToast}
        />
        <ShortcutsDialog open={shortcutsOpen} onClose={() => setShortcutsOpen(false)} />
        <ToastViewport />
    </>;
}
