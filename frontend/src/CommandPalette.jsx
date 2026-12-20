import { useEffect, useMemo, useRef, useState } from 'react';
import {
    BookOpen,
    Braces,
    Code2,
    CornerDownLeft,
    FileCode2,
    FolderArchive,
    GitCompare,
    Hammer,
    Keyboard,
    Layers,
    Moon,
    Play,
    Search,
    Settings2,
    Square,
    Sun,
    Terminal,
    Trash2,
    X,
} from 'lucide-react';
import { Button } from './ui.jsx';
import { PHASES, artifactUrl } from './workspace.js';
import { MOD_KEY } from './platform.js';

function fuzzyScore(text, query) {
    if (!query) return 1;
    const hay = text.toLowerCase();
    const needle = query.toLowerCase().trim();
    if (!needle) return 1;
    if (hay === needle) return 100;
    if (hay.startsWith(needle)) return 80;
    const idx = hay.indexOf(needle);
    if (idx >= 0) return 60 - Math.min(idx, 30);
    let score = 0;
    let cursor = 0;
    for (const ch of needle) {
        const found = hay.indexOf(ch, cursor);
        if (found < 0) return 0;
        score += found === cursor ? 4 : 1;
        cursor = found + 1;
    }
    return Math.max(1, score);
}

export function CommandPalette({ open, onClose, workspace, theme, onToggleTheme, choose, onRun, onSettings, onShortcuts, onNotify }) {
    const dialogRef = useRef(null);
    const inputRef = useRef(null);
    const listRef = useRef(null);
    const [query, setQuery] = useState('');
    const [activeIndex, setActiveIndex] = useState(0);

    useEffect(() => {
        const dialog = dialogRef.current;
        if (!dialog) return;
        if (open && !dialog.open) {
            setQuery('');
            setActiveIndex(0);
            dialog.showModal();
            requestAnimationFrame(() => inputRef.current?.focus());
        } else if (!open && dialog.open) {
            dialog.close();
        }
    }, [open]);

    const build = workspace.build;
    const compiled = Boolean(build?.compilation.succeeded);
    const running = Boolean(workspace.run?.running);
    const phases = build?.compilation.phases ?? [];
    const zipUrl = build ? artifactUrl(build, 'artifacts.zip') : null;

    const commands = useMemo(() => {
        const items = [
            {
                id: 'act-compile',
                group: 'Actions',
                label: 'Compile Mini-C source',
                keywords: 'build check lex parse',
                shortcut: `${MOD_KEY} B`,
                icon: Hammer,
                disabled: workspace.loading || workspace.compiling || running,
                run: () => workspace.compile(),
            },
            {
                id: 'act-run',
                group: 'Actions',
                label: `Run program (${workspace.mode} TAC)`,
                keywords: 'execute vm start console',
                shortcut: `${MOD_KEY} ↵`,
                icon: Play,
                disabled: !compiled || running,
                run: () => onRun(workspace.mode),
            },
            {
                id: 'act-compare',
                group: 'Actions',
                label: 'Compare original vs. optimized TAC',
                keywords: 'diff equivalence verify',
                shortcut: `${MOD_KEY} ⇧ ↵`,
                icon: GitCompare,
                disabled: !compiled || running,
                run: () => onRun('compare'),
            },
            ...(running ? [{
                id: 'act-stop',
                group: 'Actions',
                label: 'Stop active execution',
                keywords: 'cancel halt kill',
                icon: Square,
                disabled: !workspace.run?.id,
                run: () => workspace.stop(),
            }] : []),
            ...(zipUrl ? [{
                id: 'act-zip',
                group: 'Actions',
                label: 'Download all artifacts (.zip)',
                keywords: 'export bundle archive',
                icon: FolderArchive,
                run: () => {
                    const link = document.createElement('a');
                    link.href = zipUrl;
                    link.download = 'artifacts.zip';
                    link.click();
                    onNotify?.('Downloading artifacts.zip', 'info');
                },
            }] : []),
            ...(workspace.run && !running ? [{
                id: 'act-clear-console',
                group: 'Actions',
                label: 'Clear execution console',
                keywords: 'reset output stdout',
                icon: Trash2,
                run: () => {
                    workspace.retireRun();
                    onNotify?.('Console cleared', 'info');
                },
            }] : []),
            {
                id: 'act-theme',
                group: 'Actions',
                label: theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme',
                keywords: 'appearance color mode dark light',
                icon: theme === 'dark' ? Sun : Moon,
                run: () => onToggleTheme(),
            },
            {
                id: 'act-settings',
                group: 'Actions',
                label: 'Execution limits & VM settings',
                keywords: 'budget memory steps call depth',
                icon: Settings2,
                disabled: !workspace.setup,
                run: () => onSettings(),
            },
            {
                id: 'act-shortcuts',
                group: 'Actions',
                label: 'View keyboard shortcuts',
                keywords: 'hotkeys keys help',
                shortcut: '?',
                icon: Keyboard,
                run: () => onShortcuts(),
            },
            { id: 'nav-workspace', group: 'Views', label: 'Editor', keywords: 'workspace workbench home source inspector', icon: FileCode2, run: () => choose('workspace') },
            { id: 'nav-execution', group: 'Views', label: 'Console', keywords: 'execution terminal output run compare', icon: Terminal, run: () => choose('execution') },
            { id: 'nav-diagnostics', group: 'Views', label: 'Problems', keywords: 'errors warnings status diagnostics build', icon: Layers, run: () => choose('diagnostics') },
            { id: 'nav-docs', group: 'Views', label: 'Mini-C language guide', keywords: 'documentation help reference', icon: BookOpen, run: () => choose('docs') },
            ...PHASES.map(([phaseName, label, id], index) => {
                const record = phases.find(p => p.phase === phaseName);
                const status = record ? (record.succeeded ? 'passed' : 'failed') : 'pending';
                return {
                    id: `phase-${id}`,
                    group: 'Compilation Phases',
                    label: `${index + 1}. ${label}`,
                    keywords: `phase ${index + 1} ${phaseName} ${id}`,
                    shortcut: String(index + 1),
                    status,
                    icon: Code2,
                    run: () => choose(id),
                };
            }),
            ...(workspace.setup?.examples ?? []).map(example => ({
                id: `ex-${example.name}`,
                group: 'Examples',
                label: `Load example: ${example.name}`,
                keywords: `demo sample program ${example.name}`,
                icon: FileCode2,
                run: () => {
                    choose('workspace');
                    workspace.loadExample(example);
                    onNotify?.(`Loaded example "${example.name}"`, 'info');
                },
            })),
        ];
        return items;
    }, [workspace, compiled, running, phases, zipUrl, theme, onToggleTheme, choose, onRun, onSettings, onShortcuts, onNotify]);

    const filtered = useMemo(() => {
        const trimmed = query.trim();
        if (!trimmed) return commands;
        return commands
            .map((item, order) => {
                const labelScore = fuzzyScore(item.label.replace(/^\d+\.\s*/, ''), trimmed);
                const restScore = fuzzyScore(`${item.label} ${item.group} ${item.keywords ?? ''}`, trimmed);
                return { item, order, score: Math.max(labelScore * 2, restScore) };
            })
            .filter(entry => entry.score > 0)
            .sort((a, b) => b.score - a.score || a.item.label.length - b.item.label.length || a.order - b.order)
            .map(entry => entry.item);
    }, [commands, query]);

    useEffect(() => {
        setActiveIndex(0);
    }, [query, open]);

    useEffect(() => {
        const activeEl = listRef.current?.querySelector(`[data-cmd-index="${activeIndex}"]`);
        activeEl?.scrollIntoView({ block: 'nearest' });
    }, [activeIndex]);

    const grouped = useMemo(() => {
        const order = [];
        const map = new Map();
        filtered.forEach((item, flatIndex) => {
            if (!map.has(item.group)) {
                map.set(item.group, []);
                order.push(item.group);
            }
            map.get(item.group).push({ item, flatIndex });
        });
        return order.map(name => [name, map.get(name)]);
    }, [filtered]);

    function execute(item) {
        if (!item || item.disabled) return;
        onClose();
        item.run();
    }

    function onKeyDown(event) {
        if (event.key === 'ArrowDown') {
            event.preventDefault();
            if (filtered.length) setActiveIndex(i => (i + 1) % filtered.length);
        } else if (event.key === 'ArrowUp') {
            event.preventDefault();
            if (filtered.length) setActiveIndex(i => (i - 1 + filtered.length) % filtered.length);
        } else if (event.key === 'Enter') {
            event.preventDefault();
            execute(filtered[activeIndex]);
        }
    }

    return <dialog
        ref={dialogRef}
        className="palette-dialog"
        aria-label="Command palette"
        onClose={onClose}
        onClick={event => {
            if (event.target === event.currentTarget) onClose();
        }}
    >
        <div className="palette-shell" onKeyDown={onKeyDown}>
            <div className="palette-input-row">
                <Search size={16} className="palette-search-icon" aria-hidden="true" />
                <input
                    ref={inputRef}
                    type="text"
                    role="searchbox"
                    value={query}
                    onKeyDown={event => {
                        if (event.key === 'Escape') {
                            event.preventDefault();
                            onClose();
                        }
                    }}
                    onChange={event => setQuery(event.target.value)}
                    placeholder="Type a command, phase, or example…"
                    aria-label="Search commands"
                />
                <kbd>Esc</kbd>
            </div>
            <div className="palette-list" ref={listRef} role="listbox" aria-label="Commands">
                {grouped.length ? grouped.map(([groupName, entries]) => (
                    <div className="palette-group" key={groupName}>
                        <div className="palette-group-label">{groupName}</div>
                        {entries.map(({ item, flatIndex }) => {
                            const Icon = item.icon;
                            const isActive = flatIndex === activeIndex;
                            return <button
                                type="button"
                                key={item.id}
                                role="option"
                                aria-selected={isActive}
                                data-cmd-index={flatIndex}
                                disabled={item.disabled}
                                className={`palette-item ${isActive ? 'active' : ''}`}
                                onMouseEnter={() => setActiveIndex(flatIndex)}
                                onClick={() => execute(item)}
                            >
                                <Icon size={15} className="palette-item-icon" aria-hidden="true" />
                                <span className="palette-item-label">{item.label}</span>
                                {item.status && item.status !== 'pending' && (
                                    <span className={`palette-status ${item.status}`} aria-hidden="true">
                                        {item.status === 'passed' ? '✓' : '×'}
                                    </span>
                                )}
                                {item.shortcut && <kbd className="palette-kbd">{item.shortcut}</kbd>}
                            </button>;
                        })}
                    </div>
                )) : <div className="palette-empty">No matching commands for “{query}”.</div>}
            </div>
            <div className="palette-footer">
                <span><kbd>↑</kbd> <kbd>↓</kbd> Navigate</span>
                <span><kbd><CornerDownLeft size={11} /></kbd> Select</span>
                <span><kbd>Esc</kbd> Close</span>
            </div>
        </div>
    </dialog>;
}

const SHORTCUT_GROUPS = [
    ['Workflow', [
        [`${MOD_KEY} K`, 'Open the command palette'],
        [`${MOD_KEY} B`, 'Compile the source'],
        [`${MOD_KEY} ↵`, 'Run the program'],
        [`${MOD_KEY} ⇧ ↵`, 'Compare original and optimized TAC'],
        [`${MOD_KEY} \\`, 'Collapse or expand the sidebar'],
        ['Alt Z', 'Toggle word wrap'],
        ['?', 'Show keyboard shortcuts'],
        ['Esc', 'Close a dialog or popover'],
    ]],
    ['Phases and inspectors', [
        ['1 – 6', 'Open phase 1 (Tokens) to 6 (MIPS)'],
        ['← →', 'Step between tokens in the visual token view'],
        [`${MOD_KEY} scroll`, 'Zoom the AST graph'],
        ['Double-click node', 'Center an AST node'],
        ['Double-click divider', 'Reset the split width'],
    ]],
];

export function ShortcutsDialog({ open, onClose }) {
    const dialogRef = useRef(null);

    useEffect(() => {
        const dialog = dialogRef.current;
        if (!dialog) return;
        if (open && !dialog.open) dialog.showModal();
        else if (!open && dialog.open) dialog.close();
    }, [open]);

    return <dialog
        ref={dialogRef}
        className="settings shortcuts-dialog"
        aria-label="Keyboard shortcuts"
        onClose={onClose}
        onClick={event => {
            if (event.target === event.currentTarget) onClose();
        }}
    >
        <div className="stack">
            <div className="spread">
                <h2><Keyboard size={18} aria-hidden="true" />Keyboard shortcuts</h2>
                <Button icon={X} className="ghost icon-only" aria-label="Close shortcuts" onClick={onClose} />
            </div>
            <div className="shortcuts-grid">
                {SHORTCUT_GROUPS.map(([group, rows]) => (
                    <div className="shortcuts-section" key={group}>
                        <h3>{group}</h3>
                        <dl className="shortcuts-list">
                            {rows.map(([keys, desc]) => (
                                <div key={keys}>
                                    <dt>{desc}</dt>
                                    <dd><kbd>{keys}</kbd></dd>
                                </div>
                            ))}
                        </dl>
                    </div>
                ))}
            </div>
        </div>
    </dialog>;
}
