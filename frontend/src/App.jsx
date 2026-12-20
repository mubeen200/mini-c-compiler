import { Component, Suspense, lazy, useEffect, useMemo, useRef, useState } from 'react';
import {
    AlertCircle,
    BookOpen,
    Check,
    ChevronDown,
    ChevronRight,
    Code2,
    Download,
    FileCode2,
    FileJson,
    FileSpreadsheet,
    FileText,
    FolderArchive,
    FolderOpen,
    GitCompare,
    Hammer,
    Keyboard,
    Loader2,
    Menu,
    Moon,
    PanelLeftClose,
    PanelLeftOpen,
    Play,
    Search,
    Settings2,
    Square,
    Sun,
    Terminal,
    TriangleAlert,
    WrapText,
    X,
} from 'lucide-react';
import { CommandPalette, ShortcutsDialog } from './CommandPalette.jsx';
import { SemanticsView } from './views/SemanticsView.jsx';
import { TokensView } from './views/TokensView.jsx';
import { ToastViewport, pushToast } from './Toast.jsx';
import { BuildStatus, WorkspaceView } from './WorkspaceView.jsx';
import { useTheme } from './theme.js';
import { Button, Diagnostic, Empty, Notice, PageHeading, Panel } from './ui.jsx';
import { PHASES, artifactUrl, useWorkspace } from './workspace.js';
import { MOD_KEY } from './platform.js';

const SyntaxView = lazy(() => import('./AstView.jsx').then(mod => ({ default: mod.SyntaxView })));
const TacView = lazy(() => import('./views/TacView.jsx').then(mod => ({ default: mod.TacView })));
const MipsView = lazy(() => import('./views/MipsView.jsx').then(mod => ({ default: mod.MipsView })));
const ExecutionView = lazy(() => import('./ExecutionView.jsx').then(mod => ({ default: mod.ExecutionView })));

export { MOD_KEY };
const SIDEBAR_KEY = 'mini-c-sidebar-collapsed';
const WRAP_KEY = 'mini-c-editor-wrap';

const PHASE_SUBTITLES = {
    Lexical: 'Lexical analysis',
    Syntax: 'Parsing',
    Semantic: 'Type & scope checks',
    Intermediate: 'Three-address code',
    Optimization: 'Local passes',
    'Code Generation': 'MIPS32 codegen',
};

function countNodes(value) {
    if (Array.isArray(value)) return value.reduce((sum, item) => sum + countNodes(item), 0);
    if (!value || typeof value !== 'object') return 0;
    return (value.node ? 1 : 0) + Object.values(value).reduce((sum, item) => sum + countNodes(item), 0);
}

function stageMeta(workspace, name, status) {
    if (status === 'compiling') return '…';
    const shown = workspace.build ?? workspace.staleBuild;
    const phase = shown?.compilation.phases.find(item => item.phase === name);
    if (status.startsWith('failed')) return `line ${phase?.diagnostics[0]?.span.start.line ?? '?'}`;
    if (status.startsWith('skipped')) return 'not reached';
    const artifact = phase?.artifact;
    if (!artifact) return '';
    if (name === 'Lexical') return `${artifact.length} tok`;
    if (name === 'Syntax') return `${countNodes(artifact)} nodes`;
    if (name === 'Semantic') return `${artifact.symbols.length} sym`;
    if (name === 'Intermediate') return `${artifact.quadruples.length} instr`;
    if (name === 'Optimization') {
        const delta = (artifact.after_quadruples?.length ?? 0) - (artifact.before_quadruples?.length ?? artifact.after_quadruples?.length ?? 0);
        return artifact.log?.length ? `${artifact.log.length} rewrites` : delta ? `${delta}` : 'no change';
    }
    if (name === 'Code Generation') return `${artifact.assembly.trimEnd().split(/\r?\n/).length} ln`;
    return '';
}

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
                        <Button onClick={this.props.onHome}>Return to editor</Button>
                    </div>
                </div>
            </Panel>;
        }
        return this.props.children;
    }
}

const VIEWS = [
    ['workspace', 'Editor', Code2],
    ['execution', 'Console', Terminal],
    ['diagnostics', 'Problems', AlertCircle],
];
const pages = new Set(['workspace', 'execution', 'diagnostics', 'docs', ...PHASES.map(([, , id]) => id)]);
const readPage = () => {
    const id = window.location.hash.slice(1);
    if (id === 'workbench') return 'workspace';
    return pages.has(id) ? id : 'workspace';
};
const limitLabels = [
    ['max_steps', 'Instruction budget', 'Maximum TAC instructions executed per run'],
    ['max_call_depth', 'Call depth', 'Deepest allowed recursion'],
    ['max_memory_words', 'Memory words', 'Stack and global storage, in 32-bit words'],
    ['max_output_chars', 'Output characters', 'Stdout is truncated beyond this'],
    ['max_input_line_length', 'Input line length', 'Longest accepted stdin line'],
];

const ARTIFACT_GROUPS = [
    ['Source & bundle', ['program.c', 'compilation.json']],
    ['Front end · phases 1–3', ['tokens.json', 'tokens.csv', 'ast.json', 'ast.txt', 'annotated_ast.json', 'symbols.json']],
    ['IR & optimization · phases 4–5', ['tac.txt', 'quadruples.json', 'optimization.json', 'optimized_tac.txt', 'optimization_log.txt']],
    ['Target · phase 6', ['program.asm']],
];

function artifactIcon(name) {
    if (name.endsWith('.json')) return FileJson;
    if (name.endsWith('.csv')) return FileSpreadsheet;
    if (name.endsWith('.c') || name.endsWith('.asm')) return FileCode2;
    return FileText;
}

function useMediaQuery(query) {
    const [matches, setMatches] = useState(() => typeof window !== 'undefined' && window.matchMedia(query).matches);
    useEffect(() => {
        const media = window.matchMedia(query);
        const onChange = () => setMatches(media.matches);
        onChange();
        media.addEventListener('change', onChange);
        return () => media.removeEventListener('change', onChange);
    }, [query]);
    return matches;
}

export function LogoMark({ size = 22 }) {
    return <svg className="logo-mark" width={size} height={size} viewBox="0 0 20 20" aria-hidden="true">
        <rect width="20" height="20" rx="3" fill="var(--accent-gradient)" />
        <path d="M12.6 6.6A4.2 4.2 0 1 0 12.6 13.4" fill="none" stroke="#fff" strokeWidth="1.8" strokeLinecap="square" />
        <rect x="13.6" y="9" width="2" height="2" fill="#fff" />
    </svg>;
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
            <div className="dialog-head">
                <div>
                    <h2>Execution limits</h2>
                    <p>Applied independently to every TAC virtual machine run.</p>
                </div>
                <Button icon={X} className="ghost icon-only" aria-label="Close settings" onClick={() => modal.current.close()} />
            </div>
            <div className="limit-fields">
                {limitLabels.map(([key, label, hint]) => <label className="limit-field" key={key}>
                    <span><strong>{label}</strong><small>{hint} · max {Number(workspace.setup.limit_caps[key]).toLocaleString()}</small></span>
                    <input type="number" required step="1" min={key === 'max_output_chars' ? 0 : 1}
                        max={workspace.setup.limit_caps[key]} value={draft[key]}
                        onChange={event => setDraft({ ...draft, [key]: event.target.value })} />
                </label>)}
            </div>
            <div className="dialog-foot">
                <Button className="ghost" onClick={() => setDraft(workspace.setup.limits)}>Restore defaults</Button>
                <button type="submit" className="button primary">Apply limits</button>
            </div>
        </form>
    </dialog>;
}

function FileMenu({ workspace, build, choose, onSettings, onShortcuts, theme, onToggleTheme, wordWrap, onToggleWrap }) {
    const [open, setOpen] = useState(false);
    const [artifactsOpen, setArtifactsOpen] = useState(false);
    const containerRef = useRef(null);
    const triggerRef = useRef(null);
    const fileInputRef = useRef(null);

    useEffect(() => {
        setArtifactsOpen(false);
    }, [build?.id]);

    useEffect(() => {
        if (!open) {
            setArtifactsOpen(false);
            return;
        }
        function handlePointerDown(event) {
            if (containerRef.current && !containerRef.current.contains(event.target)) setOpen(false);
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
            hasZip: available.has('artifacts.zip'),
            fileCount: build.artifacts.filter(name => name !== 'artifacts.zip').length,
        };
    }, [build]);

    const zipUrl = hasZip ? artifactUrl(build, 'artifacts.zip') : null;

    return <div className="file-menu" ref={containerRef}>
        <button
            ref={triggerRef}
            type="button"
            className={`button ghost file-menu-trigger ${open ? 'open' : ''}`}
            aria-haspopup="menu"
            aria-expanded={open}
            onClick={() => setOpen(value => !value)}
        >
            <span>File</span>
            <ChevronDown size={13} aria-hidden="true" />
        </button>
        <input hidden ref={fileInputRef} type="file" accept=".c,.mc,.txt,text/plain" aria-label="Load source file" onChange={event => {
            const source = event.target.files[0];
            if (source) {
                choose('workspace');
                workspace.upload(source);
            }
            event.target.value = '';
        }} />
        {open && <div className="file-menu-popover" role="menu" aria-label="File menu">
            <button type="button" className="file-menu-item" role="menuitem" disabled={!workspace.setup} onClick={() => {
                setOpen(false);
                fileInputRef.current?.click();
            }}>
                <FolderOpen size={14} aria-hidden="true" />
                <span className="file-menu-label">Open file…</span>
            </button>

            <button type="button" className="file-menu-item" role="menuitem" disabled={!build}
                aria-expanded={artifactsOpen}
                onClick={() => setArtifactsOpen(value => !value)}>
                <Download size={14} aria-hidden="true" />
                <span className="file-menu-label">Download artifacts</span>
                {build ? <span className="artifact-count" aria-hidden="true">{fileCount}</span> : <span className="file-menu-hint">Compile first</span>}
                {build && (artifactsOpen ? <ChevronDown size={13} className="file-menu-chevron" aria-hidden="true" /> : <ChevronRight size={13} className="file-menu-chevron" aria-hidden="true" />)}
            </button>

            {artifactsOpen && build && <div className="file-menu-artifacts" role="region" aria-label="Compilation artifacts">
                {zipUrl && <a href={zipUrl} download="artifacts.zip" className="button primary artifact-zip-cta file-menu-zip"
                    onClick={() => {
                        setOpen(false);
                        pushToast('Downloading artifacts.zip', 'info');
                    }}>
                    <FolderArchive size={14} aria-hidden="true" />
                    <span>Download all (.zip)</span>
                </a>}
                <div className="artifact-groups file-menu-artifact-groups">
                    {groups.map(([groupLabel, items]) => <div className="artifact-group" key={groupLabel}>
                        <div className="artifact-group-label">{groupLabel}</div>
                        {items.map(name => {
                            const Icon = artifactIcon(name);
                            const url = artifactUrl(build, name);
                            return url && <a key={name} href={url} download={name} className="artifact-item"
                                onClick={() => {
                                    setOpen(false);
                                    pushToast(`Downloading ${name}`, 'info');
                                }}>
                                <Icon size={13} aria-hidden="true" />
                                <span>{name}</span>
                                <Download size={12} className="artifact-item-dl" aria-hidden="true" />
                            </a>;
                        })}
                    </div>)}
                </div>
            </div>}

            <button type="button" className="file-menu-item" role="menuitem" disabled={!workspace.setup} onClick={() => {
                setOpen(false);
                onSettings();
            }}>
                <Settings2 size={14} aria-hidden="true" />
                <span className="file-menu-label">Execution limits…</span>
            </button>

            <div className="file-menu-divider" role="separator" />

            <button type="button" className="file-menu-item" role="menuitemcheckbox" aria-checked={wordWrap} onClick={() => {
                onToggleWrap();
                setOpen(false);
            }}>
                <WrapText size={14} aria-hidden="true" />
                <span className="file-menu-label">Word wrap</span>
                <span className="file-menu-state">{wordWrap ? 'On' : 'Off'}</span>
                <kbd>Alt Z</kbd>
            </button>

            <button type="button" className="file-menu-item" role="menuitem" onClick={() => {
                onToggleTheme();
                setOpen(false);
            }}>
                {theme === 'dark' ? <Sun size={14} aria-hidden="true" /> : <Moon size={14} aria-hidden="true" />}
                <span className="file-menu-label">{theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}</span>
            </button>

            <button type="button" className="file-menu-item" role="menuitem" onClick={() => {
                setOpen(false);
                onShortcuts();
            }}>
                <Keyboard size={14} aria-hidden="true" />
                <span className="file-menu-label">Keyboard shortcuts</span>
                <kbd>?</kbd>
            </button>
        </div>}
    </div>;
}

function TitleBar({ workspace, page, choose, onCompile, onRun, onLoadExample, onSettings, onShortcuts, onPalette, theme, onToggleTheme, wordWrap, onToggleWrap, isMobile, mobileMenu, onMobileMenu, mobileTriggerRef }) {
    const isRunning = Boolean(workspace.run?.running);
    const canRun = Boolean(workspace.build?.compilation.succeeded) && !isRunning;
    const isModified = !workspace.build && !workspace.compiling && !workspace.loading;

    return <header className="titlebar">
        <div className="titlebar-left">
            {isMobile && <button ref={mobileTriggerRef} type="button" className="button ghost icon-only mobile-nav-trigger"
                aria-label="Workspace navigation" aria-expanded={mobileMenu} onClick={onMobileMenu}>
                <Menu size={17} aria-hidden="true" />
            </button>}
            <button type="button" className="brand" onClick={() => choose('workspace')} aria-label="Mini-C Compiler home">
                <LogoMark />
                <span className="brand-name">Mini-C <em>Compiler</em></span>
            </button>
            <FileMenu
                workspace={workspace}
                build={workspace.build}
                choose={choose}
                onSettings={onSettings}
                onShortcuts={onShortcuts}
                theme={theme}
                onToggleTheme={onToggleTheme}
                wordWrap={wordWrap}
                onToggleWrap={onToggleWrap}
            />
            <span className="titlebar-slash" aria-hidden="true">/</span>
            <div className={`file-switcher ${isModified ? 'modified' : ''}`} title="Switch example program">
                <select aria-label="Example program" value={workspace.example} disabled={!workspace.setup} onChange={event => {
                    const example = workspace.setup?.examples.find(item => item.name === event.target.value);
                    if (example) {
                        choose('workspace');
                        onLoadExample(example);
                    }
                }}>
                    <option value="" disabled>{workspace.filename}</option>
                    {workspace.setup?.examples.map(item => <option key={item.name}>{item.name}</option>)}
                </select>
                <span className="file-switcher-name" aria-hidden="true">{workspace.filename}</span>
                {isModified && <span className="modified-dot" title="Modified since last compile" aria-hidden="true" />}
                <ChevronDown size={14} aria-hidden="true" />
            </div>
        </div>

        <button type="button" className="command-trigger" aria-label="Open command palette"
            title={`Command palette (${MOD_KEY}+K)`} onClick={onPalette}>
            <Search size={14} aria-hidden="true" />
            <span className="command-trigger-label">Search or run a command…</span>
            <kbd>{MOD_KEY} K</kbd>
        </button>

        <div className="titlebar-right">
            <Button icon={workspace.compiling ? Loader2 : Hammer}
                className={`compile-button ${workspace.compiling ? 'is-busy' : ''} ${isModified ? 'attention' : ''}`}
                aria-label={workspace.compiling ? 'Compiling' : 'Compile'}
                title={`Compile (${MOD_KEY}+B)`}
                onClick={onCompile}
                disabled={workspace.loading || workspace.compiling || isRunning}>
                <span className="button-label">{workspace.compiling ? 'Compiling' : 'Compile'}</span>
                <kbd>{MOD_KEY} B</kbd>
            </Button>
            <div className="workspace-actions run-group" role="group" aria-label="Run program">
                {isRunning ? <Button primary icon={Square} className="run-button" onClick={workspace.stop}
                    disabled={!workspace.run?.id} title="Stop execution">
                    <span className="button-label">Stop</span>
                </Button> : <Button primary icon={Play} className="run-button" aria-label="Run"
                    title={`Run (${MOD_KEY}+Enter)`} disabled={!canRun} onClick={() => onRun(workspace.mode)}>
                    <span className="button-label">Run</span>
                </Button>}
                <Button icon={GitCompare} className="compare-button" aria-label="Compare"
                    title={`Compare original vs optimized TAC (${MOD_KEY}+Shift+Enter)`}
                    disabled={!canRun} onClick={() => onRun('compare')}>
                    <span className="button-label">Compare</span>
                </Button>
            </div>
        </div>
    </header>;
}

function stageStatus(workspace, name) {
    const shown = workspace.build ?? workspace.staleBuild;
    const stages = shown?.compilation.phases ?? [];
    const halted = shown && !shown.compilation.succeeded;
    if (workspace.compiling) return 'compiling';
    const phase = stages.find(item => item.phase === name);
    const stale = !workspace.build && shown ? ' stale' : '';
    if (phase) return (phase.succeeded ? 'passed' : 'failed') + stale;
    return halted ? 'skipped' + stale : 'pending';
}

function Sidebar({ workspace, page, choose, collapsed, onCollapse, isMobile, mobileMenu, onCloseMobile, drawerRef,
    onPalette, onShortcuts, onSettings, theme, onToggleTheme }) {
    const stages = workspace.build?.compilation.phases ?? [];
    const diagnosticCount = stages.reduce((sum, item) => sum + item.diagnostics.length, 0);
    const passedCount = stages.filter(item => item.succeeded).length;
    const isRunning = Boolean(workspace.run?.running);
    const runStatus = workspace.run?.result?.status;
    const succeeded = workspace.build?.compilation.succeeded;

    if (isMobile && !mobileMenu) return null;

    const body = <>
        {isMobile && <div className="sidebar-mobile-head">
            <span className="brand"><LogoMark /><span className="brand-name">Mini-C</span></span>
            <Button icon={X} className="ghost icon-only" aria-label="Close navigation" onClick={onCloseMobile} />
        </div>}
        <nav className="sidebar-section" aria-label="Views">
            {VIEWS.map(([id, label, Icon]) => <button type="button" key={id} className="sidebar-item"
                aria-current={page === id ? 'page' : undefined} onClick={() => choose(id)} title={collapsed ? label : undefined}>
                <Icon size={16} aria-hidden="true" />
                <span className="sidebar-item-label">{label}</span>
                {id === 'execution' && (isRunning || runStatus) && <span className={`sidebar-dot ${isRunning ? 'running' :
                    runStatus === 'completed' ? 'ok' : runStatus === 'runtime_error' ? 'error' : 'warn'}`} aria-hidden="true" />}
                {id === 'diagnostics' && diagnosticCount > 0 && <span className="sidebar-badge" aria-hidden="true">{diagnosticCount}</span>}
            </button>)}
        </nav>

        <div className="sidebar-section">
            <div className="sidebar-label">
                <span>Pipeline</span>
                <span className={`sidebar-label-meta ${workspace.compiling ? 'busy' : succeeded ? 'ok' : workspace.build ? 'error' : ''}`}>
                    {workspace.compiling ? 'running' : workspace.build ? `${passedCount}/6` : '—'}
                </span>
            </div>
            <nav className={`pipeline-stages ${workspace.compiling ? 'compiling' : ''}`} aria-label="Compilation phases">
                {PHASES.map(([name, label, id], index) => {
                    const status = stageStatus(workspace, name);
                    const next = PHASES[index + 1] && stageStatus(workspace, PHASES[index + 1][0]);
                    return <button type="button" key={id} className={`stage ${status} ${next === status && status.startsWith('passed') ? 'link-passed' : ''}`}
                        onClick={() => choose(id)} aria-current={page === id ? 'page' : undefined}
                        title={`${PHASE_SUBTITLES[name]}: ${status.replace(' stale', ' (out of date)')} · press ${index + 1}`}>
                        <span className="stage-node" aria-hidden="true">
                            {status === 'compiling' ? <Loader2 size={11} className="spin" /> : <span className="stage-node-index">{index + 1}</span>}
                        </span>
                        <span className="stage-text">
                            <span className="stage-name"><span className="sr-only">{index + 1}. </span>{label}</span>
                        </span>
                        <span className="stage-meta" aria-hidden="true">{stageMeta(workspace, name, status)}</span>
                    </button>;
                })}
            </nav>
        </div>

        <div className="sidebar-footer">
            {isMobile && <>
                <button type="button" className="sidebar-item" onClick={() => { onCloseMobile(); onPalette(); }}>
                    <Search size={16} aria-hidden="true" /><span className="sidebar-item-label">Command palette</span>
                </button>
                <button type="button" className="sidebar-item" onClick={() => { onCloseMobile(); onSettings(); }}>
                    <Settings2 size={16} aria-hidden="true" /><span className="sidebar-item-label">Execution limits</span>
                </button>
                <button type="button" className="sidebar-item" onClick={() => { onCloseMobile(); onToggleTheme(); }}>
                    {theme === 'dark' ? <Sun size={16} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}
                    <span className="sidebar-item-label">{theme === 'dark' ? 'Light theme' : 'Dark theme'}</span>
                </button>
            </>}
            <button type="button" className="sidebar-item" aria-current={page === 'docs' ? 'page' : undefined}
                onClick={() => choose('docs')} title={collapsed ? 'Language guide' : undefined}>
                <BookOpen size={16} aria-hidden="true" />
                <span className="sidebar-item-label">Language guide</span>
            </button>
            <button type="button" className="sidebar-item shortcuts-item" onClick={onShortcuts} title={collapsed ? 'Shortcuts (?)' : undefined}>
                <Keyboard size={16} aria-hidden="true" />
                <span className="sidebar-item-label">Shortcuts</span>
                <kbd className="sidebar-kbd" aria-hidden="true">?</kbd>
            </button>
            {!isMobile && <button type="button" className="sidebar-item sidebar-collapse" onClick={onCollapse}
                aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} title={`${collapsed ? 'Expand' : 'Collapse'} sidebar (${MOD_KEY}+\\)`}>
                {collapsed ? <PanelLeftOpen size={16} aria-hidden="true" /> : <PanelLeftClose size={16} aria-hidden="true" />}
                <span className="sidebar-item-label">Collapse</span>
            </button>}
        </div>
    </>;

    if (isMobile) {
        return <div className="mobile-drawer-backdrop" onClick={onCloseMobile}>
            <aside ref={drawerRef} className="sidebar mobile-drawer" role="dialog" aria-modal="true" aria-label="Mobile navigation"
                onClick={event => event.stopPropagation()}>
                {body}
            </aside>
        </div>;
    }
    return <aside className={`sidebar ${collapsed ? 'collapsed' : ''}`} aria-label="Sidebar">{body}</aside>;
}

function StatusBar({ workspace, page, cursor }) {
    const build = workspace.build;
    const stages = build?.compilation.phases ?? [];
    const failed = stages.find(item => !item.succeeded);

    let tone = 'idle';
    let label = '';
    let meta = '';
    if (workspace.compiling) { tone = 'busy'; label = 'Compiling'; }
    else if (build?.compilation.succeeded) { tone = 'ok'; label = 'Compilation complete'; meta = `${build.elapsed_ms} ms`; }
    else if (build) { tone = 'error'; label = 'Build failed'; meta = failed?.phase ?? ''; }

    return <footer className="statusbar">
        <div className="statusbar-group">
            {label && <span className={`status-build ${tone}`} aria-live="off">
                <span>{label}</span>
                {meta && <span className="status-meta">{meta}</span>}
            </span>}
        </div>
        <div className="statusbar-group statusbar-right">
            {page === 'workspace' && <span className="status-item">Ln {cursor[0]}, Col {cursor[1]}</span>}
        </div>
    </footer>;
}

const PRECEDENCE = [
    ['Calls, indexing, postfix ++ --', 'Left'],
    ['Prefix ++ -- ! + -', 'Right'],
    ['* / %', 'Left'],
    ['+ -', 'Left'],
    ['< <= > >=', 'Left'],
    ['== !=', 'Left'],
    ['&&', 'Left'],
    ['||', 'Left'],
    ['= += -= *= /= %=', 'Right'],
];

const TAC_OPS = [
    ['move', 'Copy a value: x = y'],
    ['+ - * / %', 'Binary arithmetic on promoted operands'],
    ['== != < <= > >=', 'Comparison producing bool'],
    ['negate, !', 'Unary minus and logical not'],
    ['convert', 'Widening char → int → float'],
    ['label, jump, branch_false', 'Control flow between basic blocks'],
    ['array_load, array_store', 'Indexed element access'],
    ['bounds_check, zero_array', 'Runtime array safety and initialisation'],
    ['parameter, argument, call, return', 'Function call protocol'],
    ['input, print', 'Built-in I/O'],
];

const RULES = [
    ['constant_folding', 'Evaluate constant operations with int32/binary32 semantics'],
    ['constant_propagation', 'Replace a variable with its known constant'],
    ['algebraic_simplification', 'Apply integer identities such as x + 0 → x'],
    ['strength_reduction', 'Replace x * 2 with x + x'],
    ['constant_branch', 'Resolve a branch whose condition is constant'],
    ['redundant_move', 'Remove a temporary copied onto itself'],
    ['unreachable_code', 'Drop instructions with no path from entry'],
    ['dead_temporary', 'Drop an unused, non-trapping temporary'],
];

function ReferenceTable({ caption, headings, rows }) {
    return <table>
        <caption>{caption}</caption>
        <thead><tr>{headings.map(heading => <th key={heading} scope="col">{heading}</th>)}</tr></thead>
        <tbody>{rows.map(([left, right]) => <tr key={left}><td><code>{left}</code></td><td>{right}</td></tr>)}</tbody>
    </table>;
}

function Docs() {
    return <div className="stack docs">
        <PageHeading title="Mini-C language guide" description="Language rules revision 1 · see docs/language_rules.md" />
        <div className="docs-grid">
            <Panel title="Write and run a program">
                <div className="panel-body stack">
                    <p>Start from an example or open a UTF-8 source file. Compile with <kbd>{MOD_KEY} B</kbd> to run all six phases, then Run (<kbd>{MOD_KEY} ↵</kbd>) or Compare (<kbd>{MOD_KEY} ⇧ ↵</kbd>) to execute the TAC with the current stdin.</p>
                    <pre className="well">{'int main() {\n    int value = input();\n    print(value * 2);\n    return 0;\n}'}</pre>
                    <p><code>input()</code> returns <code>int</code> and reads one signed decimal integer per line. <code>print(expr)</code> writes one scalar and a newline: integers in decimal, booleans as <code>true</code>/<code>false</code>, characters as their ASCII character.</p>
                </div>
            </Panel>
            <Panel title="Types and evaluation">
                <div className="panel-body stack">
                    <p>Types are <code>int</code>, <code>float</code>, <code>char</code> and <code>bool</code>, with scalar parameters, fixed-size one-dimensional arrays and recursion. An <code>int main()</code> entry point is required.</p>
                    <p>Operands and arguments evaluate left to right; <code>&&</code> and <code>||</code> short-circuit. Widening <code>char → int → float</code> is implicit; narrowing is rejected. Integer division truncates toward zero, so <code>-7 % 3 == -1</code>. Division by zero, array bounds and bad input stop the program with a runtime diagnostic.</p>
                </div>
            </Panel>
        </div>
        <div className="docs-reference">
            <ReferenceTable caption="Operator precedence, highest first" headings={['Operators', 'Associativity']} rows={PRECEDENCE} />
            <ReferenceTable caption="Three-address code instructions" headings={['Operator', 'Meaning']} rows={TAC_OPS} />
            <ReferenceTable caption="Optimization rules (phase 5)" headings={['Rule', 'What it does']} rows={RULES} />
            <div className="stack">
                <p className="docs-note"><em>MIPS (phase 6).</em> Every variable and temporary has a stack slot addressed from <code>$fp</code>, so recursion needs no register allocation. Floats travel as binary32 words and return in <code>$f0</code>. Each branch, call and return has an explicit <code>nop</code> delay slot. Download <code>program.asm</code> from the MIPS page to run it in MARS 4.5 or SPIM.</p>
            </div>
        </div>
    </div>;
}

function readCollapsed() {
    try {
        return window.localStorage.getItem(SIDEBAR_KEY) === 'true';
    } catch {
        return false;
    }
}

function readWrap() {
    try {
        return window.localStorage.getItem(WRAP_KEY) === 'true';
    } catch {
        return false;
    }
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
    const [collapsed, setCollapsed] = useState(readCollapsed);
    const [wordWrap, setWordWrap] = useState(readWrap);
    const [cursor, setCursor] = useState([1, 1]);
    const isMobile = useMediaQuery('(max-width: 900px)');
    const mobileTriggerRef = useRef(null);
    const mobileDrawerRef = useRef(null);
    const mainRef = useRef(null);
    const build = workspace.build ?? workspace.staleBuild;
    const stale = !workspace.build && Boolean(workspace.staleBuild);
    const phases = build?.compilation.phases ?? [];
    const diagnosticCount = phases.reduce((sum, item) => sum + item.diagnostics.length, 0);
    const phase = name => phases.find(item => item.phase === name);
    const artifact = name => phase(name)?.artifact;

    useEffect(() => {
        function change() {
            setPage(readPage());
            mainRef.current?.scrollTo?.(0, 0);
        }
        window.addEventListener('hashchange', change);
        return () => window.removeEventListener('hashchange', change);
    }, []);

    useEffect(() => {
        if (!isMobile) setMobileMenu(false);
    }, [isMobile]);

    useEffect(() => {
        if (!mobileMenu) return;
        const previousOverflow = document.body.style.overflow;
        document.body.style.overflow = 'hidden';
        const focusables = () => {
            const drawer = mobileDrawerRef.current;
            return drawer ? [...drawer.querySelectorAll('button:not(:disabled), a[href], [tabindex]:not([tabindex="-1"])')] : [];
        };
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

    function toggleCollapsed() {
        setCollapsed(value => {
            try { window.localStorage.setItem(SIDEBAR_KEY, String(!value)); } catch { /* ignore */ }
            return !value;
        });
    }

    function choose(id, focus = null) {
        setPage(id);
        setTarget(focus);
        setMobileMenu(false);
        if (readPage() !== id) window.location.hash = id;
        mainRef.current?.scrollTo?.(0, 0);
        if (isMobile) window.scrollTo(0, 0);
    }

    function jump(line) {
        choose('workspace', { line });
    }

    function run(mode) {
        setRuntimeView(mode === 'compare' ? 'compare' : 'run');
        if (mode === 'compare' || page !== 'workspace') choose('execution');
        workspace.start(mode);
    }

    function handleToggleTheme() {
        const next = theme === 'dark' ? 'light' : 'dark';
        void next;
        toggleTheme();
    }

    async function handleCompile() {
        if (workspace.compiling || workspace.run?.running || workspace.loading) return;
        await workspace.compile();
    }

    function loadExample(item, verb = 'Loaded') {
        const previous = workspace.isDirty ? workspace.snapshot() : null;
        workspace.loadExample(item);
        if (previous) pushToast(`${verb === 'Loaded' ? `Loaded ${item.name}` : verb}; your edits were replaced`, 'info',
            { label: 'Undo', run: () => { choose('workspace'); workspace.restore(previous); } });
    }

    function toggleWordWrap() {
        setWordWrap(value => {
            const next = !value;
            try { window.localStorage.setItem(WRAP_KEY, String(next)); } catch { /* ignore */ }
            pushToast(next ? 'Word wrap enabled' : 'Word wrap disabled', 'info');
            return next;
        });
    }

    const editorCommands = {
        run: () => { if (workspace.build?.compilation.succeeded && !workspace.run?.running) run(workspace.mode); },
        compare: () => { if (workspace.build?.compilation.succeeded && !workspace.run?.running) run('compare'); },
        compile: handleCompile,
        loadExample,
        toggleWrap: toggleWordWrap,
    };

    useEffect(() => {
        function shortcut(event) {
            const mod = event.metaKey || event.ctrlKey;
            const key = event.key.toLowerCase();

            if (event.altKey && !mod && !event.shiftKey && key === 'z') {
                event.preventDefault();
                toggleWordWrap();
                return;
            }
            if (mod && !event.altKey && !event.shiftKey && key === 'k') {
                event.preventDefault();
                setPaletteOpen(v => !v);
                return;
            }
            if (event.repeat) return;
            if (mod && !event.altKey && !event.shiftKey && key === 'b') {
                event.preventDefault();
                handleCompile();
                return;
            }
            if (mod && !event.altKey && event.key === '\\') {
                event.preventDefault();
                toggleCollapsed();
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
    }, [workspace, mobileMenu, page]);

    function unavailable(title, name) {
        const diagnostic = phase(name)?.diagnostics[0];
        const failed = phases.find(item => !item.succeeded);
        const stopped = failed?.diagnostics[0];
        let body;
        if (diagnostic) body = <Diagnostic diagnostic={diagnostic} jump={jump} />;
        else if (workspace.compiling) body = <Empty pending>Compiling…</Empty>;
        else if (failed) body = <Empty>
            <strong>Not reached.</strong> The build stopped at {failed.phase}{stopped ? <>: {stopped.message} (line {stopped.span.start.line})</> : null}.
            {stopped && <Button onClick={() => jump(stopped.span.start.line)}>Go to source</Button>}
        </Empty>;
        else body = <Empty>Nothing compiled yet. Press <kbd>{MOD_KEY} B</kbd> to compile the source.</Empty>;
        return <div className="stack"><PageHeading title={title} />{body}</div>;
    }

    function content() {
        if (page === 'workspace') return <WorkspaceView workspace={workspace} target={target} choose={choose}
            onRun={run} jump={jump} onCursor={setCursor} isMobile={isMobile} commands={editorCommands} wordWrap={wordWrap} />;
        if (page === 'diagnostics') return <div className="stack">
            <PageHeading title="Problems" description={diagnosticCount ? `${diagnosticCount} ${diagnosticCount === 1 ? 'diagnostic' : 'diagnostics'}` : build ? 'No diagnostics' : 'Not compiled yet'} />
            <BuildStatus workspace={workspace} choose={choose} />
            {phases.flatMap(item => item.diagnostics).map((item, index) => <Diagnostic diagnostic={item} jump={jump} key={index} />)}
            {build?.compilation.succeeded && <Notice tone="success"><strong>No problems detected</strong><span>All six compilation phases passed cleanly.</span></Notice>}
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

    const liveAnnouncement = workspace.compiling
        ? 'Compiling Mini-C source.'
        : workspace.build?.compilation.succeeded
            ? `Compilation succeeded across all 6 phases in ${workspace.build.elapsed_ms} milliseconds.`
            : workspace.build
                ? `Build stopped with ${diagnosticCount} ${diagnosticCount === 1 ? 'diagnostic' : 'diagnostics'}.`
                : '';
    const ide = page === 'workspace';

    return <div className={`app ${collapsed && !isMobile ? 'sidebar-collapsed' : ''} ${isMobile ? 'is-mobile' : ''}`}>
        <a className="skip-link" href="#main-content" onClick={event => {
            event.preventDefault();
            document.getElementById('main-content').focus();
        }}>Skip to content</a>
        <div className="sr-only" role="status" aria-live="polite" aria-atomic="true">{liveAnnouncement}</div>
        <TitleBar workspace={workspace} page={page} choose={choose} onCompile={handleCompile} onRun={run} onLoadExample={loadExample}
            onSettings={() => setSettings(true)} onShortcuts={() => setShortcutsOpen(true)} onPalette={() => setPaletteOpen(true)}
            theme={theme} onToggleTheme={handleToggleTheme} wordWrap={wordWrap} onToggleWrap={toggleWordWrap} isMobile={isMobile}
            mobileMenu={mobileMenu} onMobileMenu={() => setMobileMenu(true)} mobileTriggerRef={mobileTriggerRef} />
        <Sidebar workspace={workspace} page={page} choose={choose} collapsed={collapsed && !isMobile} onCollapse={toggleCollapsed}
            isMobile={isMobile} mobileMenu={mobileMenu} onCloseMobile={() => setMobileMenu(false)} drawerRef={mobileDrawerRef}
            onPalette={() => setPaletteOpen(true)} onShortcuts={() => setShortcutsOpen(true)} onSettings={() => setSettings(true)}
            theme={theme} onToggleTheme={handleToggleTheme} />
        <main ref={mainRef} className={`main ${ide ? 'main-ide' : 'main-scroll'}`} id="main-content" tabIndex={-1}>
            {workspace.error && <div className="main-alert">
                <Notice action={<Button icon={X} className="ghost icon-only" aria-label="Dismiss error" onClick={() => workspace.setError('')} />}>{workspace.error}</Notice>
            </div>}
            {workspace.loading ? <div className="main-loading"><Empty pending>Connecting to the compiler…</Empty></div> : (
                <ViewErrorBoundary resetKey={`${page}:${build?.id ?? ''}`} onHome={() => choose('workspace')}>
                    <Suspense fallback={<div className="main-loading"><Empty pending>Loading view…</Empty></div>}>
                        {ide ? content() : <div className={`page ${stale && page !== 'execution' && page !== 'docs' ? 'is-stale' : ''}`} key={page}>
                            {stale && page !== 'execution' && page !== 'docs' && <div className="stale-strip" role="status">
                                <span><strong>Out of date.</strong> The source changed since this build.</span>
                                <Button onClick={handleCompile}>Recompile <kbd>{MOD_KEY} B</kbd></Button>
                            </div>}
                            {content()}
                        </div>}
                    </Suspense>
                </ViewErrorBoundary>
            )}
        </main>
        <StatusBar workspace={workspace} page={page} cursor={cursor} />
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
    </div>;
}
