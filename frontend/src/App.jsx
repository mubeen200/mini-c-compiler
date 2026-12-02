import { useEffect, useRef, useState } from 'react';
import { BookOpen, Braces, ChevronDown, Download, Hammer, Moon, Settings2, Sun, Terminal, X } from 'lucide-react';
import { SyntaxView } from './AstView.jsx';
import { ExecutionView } from './ExecutionView.jsx';
import { MipsView, SemanticsView, TacView, TokensView } from './Inspectors.jsx';
import { BuildStatus, WorkspaceView } from './WorkspaceView.jsx';
import { useTheme } from './theme.js';
import { ArtifactLink, Button, Diagnostic, Empty, Notice, PageHeading, Panel } from './ui.jsx';
import { PHASES, useWorkspace } from './workspace.js';

const nav = [
    ['workbench', 'Workbench'], ['diagnostics', 'Diagnostics'], ['syntax', 'AST Explorer'],
    ['mips', 'MIPS'], ['docs', 'Docs'],
];
const pages = new Set(['workspace', 'execution', ...nav.map(([id]) => id), ...PHASES.map(([, , id]) => id)]);
const readPage = () => {
    const id = window.location.hash.slice(1);
    return pages.has(id) ? id : 'workspace';
};
const limitLabels = [
    ['max_steps', 'Instruction budget'], ['max_call_depth', 'Call depth'],
    ['max_memory_words', 'Memory words'], ['max_output_chars', 'Output characters'],
    ['max_input_line_length', 'Input line length'],
];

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
    return build && <details className="artifact-menu">
        <summary className="button"><Download size={15} />Artifacts <ChevronDown size={14} /></summary>
        <div className="artifact-options">
            {build.artifacts.map(name => <ArtifactLink build={build} name={name} key={name}>{name === 'artifacts.zip' ? 'Download all (.zip)' : name}</ArtifactLink>)}
        </div>
    </details>;
}

function Header({ workspace, page, choose, onRun, onSettings, theme, onToggleTheme }) {
    const stages = workspace.build?.compilation.phases ?? [];
    return <header className="shell">
        <div className="shell-row shell-inner">
            <button type="button" className="brand" onClick={() => choose('workspace')} aria-label="Mini-C Compiler home">
                <span className="brand-icon" aria-hidden="true">{'{C}'}</span>
                <strong>Mini-C Compiler</strong>
            </button>
            <div className="example-picker">
                <Braces size={16} aria-hidden="true" />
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
                    aria-current={page === id ? 'page' : undefined}>{label}</button>)}
            </nav>
            <div className="header-actions">
                <Button
                    className="theme-toggle"
                    icon={theme === 'dark' ? Sun : Moon}
                    aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
                    title={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
                    onClick={onToggleTheme}
                />
                <Button icon={Settings2} aria-label="Settings" onClick={onSettings} disabled={!workspace.setup} />
                <Button primary icon={Hammer} aria-label={workspace.compiling ? 'Compiling' : 'Compile'} onClick={() => workspace.compile()}
                    disabled={workspace.loading || workspace.compiling || workspace.run?.running}>
                    {workspace.compiling ? 'Compiling…' : 'Compile'} <kbd title="Control or Command plus B">⌘ B</kbd>
                </Button>
            </div>
        </div>
        <div className="pipeline-shell">
            <div className="shell-inner pipeline">
                <span className="pipeline-label">Pipeline</span>
                <nav className="pipeline-stages" aria-label="Compilation phases">
                    {PHASES.map(([name, label, id], index) => {
                        const phase = stages.find(item => item.phase === name);
                        const status = phase ? phase.succeeded ? 'passed' : 'failed' : 'pending';
                        return <button type="button" key={id} className={`stage ${status}`}
                            onClick={() => choose(id)} aria-current={page === id ? 'page' : undefined} title={`${label}: ${status}`}>
                            {index + 1}. {label}<span className="stage-state" aria-hidden="true">
                                {status === 'passed' ? '✓' : status === 'failed' ? '×' : ''}
                            </span>
                        </button>;
                    })}
                </nav>
                <div className="pipeline-actions">
                    <ArtifactMenu build={workspace.build} />
                    <Button icon={Terminal} aria-current={page === 'execution' ? 'page' : undefined}
                        onClick={() => page !== 'workspace' && page !== 'workbench' && page !== 'execution'
                            && workspace.build?.compilation.succeeded && !workspace.run?.running
                            ? onRun(workspace.mode) : choose('execution')}>
                        {['workspace', 'workbench', 'execution'].includes(page) ? 'Console' : 'Run'}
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
    const [target, setTarget] = useState(null);
    const [mobileMenu, setMobileMenu] = useState(false);
    const build = workspace.build;
    const phases = build?.compilation.phases ?? [];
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

    useEffect(() => {
        function shortcut(event) {
            if (!(event.metaKey || event.ctrlKey) || event.shiftKey || event.altKey || event.repeat) return;
            if (event.key.toLowerCase() === 'b') {
                event.preventDefault();
                if (!workspace.compiling && !workspace.run?.running && !workspace.loading) workspace.compile();
            }
        }
        window.addEventListener('keydown', shortcut);
        return () => window.removeEventListener('keydown', shortcut);
    }, [workspace]);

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
            <PageHeading title="Diagnostics" />
            <BuildStatus workspace={workspace} choose={choose} />
            {phases.flatMap(item => item.diagnostics).map((item, index) => <Diagnostic diagnostic={item} jump={jump} key={index} />)}
        </div>;
        if (page === 'tokens') return artifact('Lexical') ?
            <TokensView key={build.id} tokens={artifact('Lexical')} build={build} jump={jump} /> : unavailable('Tokens', 'Lexical');
        if (page === 'syntax') return artifact('Syntax') ?
            <SyntaxView key={build.id} ast={artifact('Syntax')} build={build} jump={jump} /> : unavailable('Syntax tree', 'Syntax');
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
        if (page === 'execution') return <ExecutionView workspace={workspace} view={runtimeView} setView={setRuntimeView} onRun={run} jump={jump} />;
        return <Docs />;
    }

    return <>
        <a className="skip-link" href="#main-content" onClick={event => {
            event.preventDefault();
            document.getElementById('main-content').focus();
        }}>Skip to workspace</a>
        <Header workspace={workspace} page={page} choose={choose} onRun={run} onSettings={() => setSettings(true)}
            theme={theme} onToggleTheme={toggleTheme} />
        <main className="shell-inner main-content" id="main-content" tabIndex={-1}>
            <div className="mobile-nav">
                <Button icon={ChevronDown} onClick={() => setMobileMenu(!mobileMenu)} aria-expanded={mobileMenu}>Workspace navigation</Button>
                {mobileMenu && <nav aria-label="Mobile navigation">{nav.map(([id, name]) =>
                    <Button key={id} onClick={() => choose(id)} aria-current={page === id ? 'page' : undefined}>{name}</Button>)}</nav>}
            </div>
            {workspace.error && <Notice action={<Button icon={X} aria-label="Dismiss error" onClick={() => workspace.setError('')} />}>{workspace.error}</Notice>}
            {workspace.loading ? <Panel><Empty pending>Connecting to the compiler…</Empty></Panel> : content()}
        </main>
        <footer className="footer"><div className="shell-inner">
            <span className="footer-credit">Compiler Construction Lab <span>Mubeen & Ashar</span></span>
        </div></footer>
        {settings && workspace.setup && <Settings workspace={workspace} onClose={() => setSettings(false)} />}
    </>;
}
