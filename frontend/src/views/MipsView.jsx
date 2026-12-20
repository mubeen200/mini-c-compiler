import { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, ChevronUp, Cpu, Crosshair, X } from 'lucide-react';
import { ArtifactLink, Button, CopyButton, PageHeading, Panel, Search } from '../ui.jsx';

const TOKEN_RE = /(\$[a-z0-9]+|"(?:\\.|[^"])*"|-?\b0x[0-9a-f]+\b|-?\b\d+\b|\.[a-z][a-z0-9._]*|\b[A-Za-z_][\w.$]*:)/gi;
const OPCODE_RE = /^(\s*)([a-z][a-z0-9._]*)\b/i;

function MipsLine({ text, activeRegister, onToggleRegister }) {
    const commentStart = text.indexOf('#');
    const codePart = commentStart < 0 ? text : text.slice(0, commentStart);
    const commentPart = commentStart < 0 ? '' : text.slice(commentStart);

    // Highlight leading instruction opcode if line isn't a directive or label
    const trimmed = codePart.trimStart();
    let leadingOpcode = null;
    let rest = codePart;
    if (trimmed && !trimmed.startsWith('.') && !/^[A-Za-z_][\w.$]*:/.test(trimmed)) {
        const opMatch = OPCODE_RE.exec(codePart);
        if (opMatch) {
            leadingOpcode = [opMatch[1], opMatch[2]];
            rest = codePart.slice(opMatch[0].length);
        }
    }

    const parts = rest.split(TOKEN_RE);

    return <>
        {leadingOpcode && <>{leadingOpcode[0]}<span className="mips-opcode">{leadingOpcode[1]}</span></>}
        {parts.map((part, idx) => {
            if (!part) return null;
            if (part.startsWith('$')) {
                const isTracked = activeRegister && part.toLowerCase() === activeRegister.toLowerCase();
                return <button
                    type="button"
                    key={idx}
                    className={`mips-reg ${isTracked ? 'tracked' : ''}`}
                    title={`Click to highlight all ${part} references`}
                    onClick={() => onToggleRegister(part)}
                >{part}</button>;
            }
            if (part.startsWith('.')) return <span key={idx} className="mips-directive">{part}</span>;
            if (part.endsWith(':')) return <span key={idx} className="mips-label">{part}</span>;
            if (part.startsWith('"')) return <span key={idx} className="mips-string">{part}</span>;
            if (/^-?(?:0x[0-9a-f]+|\d+)$/i.test(part)) return <span key={idx} className="mips-imm">{part}</span>;
            return <span key={idx}>{part}</span>;
        })}
        {commentPart && <span className="code-comment">{commentPart}</span>}
    </>;
}

export function MipsView({ artifact, build }) {
    const [query, setQuery] = useState('');
    const [matchIndex, setMatchIndex] = useState(0);
    const [activeRegister, setActiveRegister] = useState(null);
    const [focusLine, setFocusLine] = useState(null);
    const blockRef = useRef(null);

    const lines = useMemo(() => artifact.assembly.replace(/\n$/, '').split(/\r\n|\r|\n/), [artifact.assembly]);

    const landmarks = useMemo(() => {
        const items = [];
        lines.forEach((raw, idx) => {
            const lineNum = idx + 1;
            const trimmed = raw.trim();
            if (trimmed === '.data' || trimmed === '.text') {
                items.push({ label: trimmed, line: lineNum, kind: 'section' });
                return;
            }
            const labelMatch = /^([A-Za-z_][\w.$]*):$/.exec(trimmed);
            if (!labelMatch) return;
            const name = labelMatch[1];
            // Skip numeric-like local branch labels such as L0, L1, or fn_L0 unless no functions exist
            if (/^L\d+$/.test(name) || /_L\d+$/.test(name)) return;
            const kind = name === 'main' ? 'entry' : name.startsWith('__mc_fn_') || !name.startsWith('__') ? 'function' : 'runtime';
            items.push({ label: name, line: lineNum, kind });
        });
        return items;
    }, [lines]);

    const runtimeLandmarks = landmarks.filter(item => item.kind === 'runtime');
    const entryLine = landmarks.find(item => item.kind === 'entry')?.line;

    useEffect(() => {
        const row = entryLine && blockRef.current?.querySelector(`[data-line="${entryLine}"]`);
        if (row) blockRef.current.scrollTop = Math.max(0, row.offsetTop - 8);
    }, [entryLine]);

    const registerCounts = useMemo(() => {
        if (!activeRegister) return { total: 0, lines: new Set() };
        const needle = activeRegister.toLowerCase();
        const regLines = new Set();
        let total = 0;
        const regPattern = /\$[a-z0-9]+/gi;
        lines.forEach((raw, idx) => {
            const codeOnly = raw.includes('#') ? raw.slice(0, raw.indexOf('#')) : raw;
            const matches = codeOnly.match(regPattern);
            if (!matches) return;
            for (const m of matches) {
                if (m.toLowerCase() === needle) {
                    total += 1;
                    regLines.add(idx + 1);
                }
            }
        });
        return { total, lines: regLines };
    }, [lines, activeRegister]);

    const searchMatches = useMemo(() => {
        const q = query.trim().toLowerCase();
        if (!q) return [];
        const hits = [];
        lines.forEach((raw, idx) => {
            if (raw.toLowerCase().includes(q)) hits.push(idx + 1);
        });
        return hits;
    }, [lines, query]);

    const searchSet = useMemo(() => new Set(searchMatches), [searchMatches]);

    useEffect(() => {
        setMatchIndex(0);
        if (searchMatches.length) setFocusLine(searchMatches[0]);
    }, [query]);

    useEffect(() => {
        if (!focusLine || !blockRef.current) return;
        const row = blockRef.current.querySelector(`[data-line="${focusLine}"]`);
        if (!row) return;
        const container = blockRef.current;
        if (row.offsetTop < container.scrollTop || row.offsetTop + row.offsetHeight > container.scrollTop + container.clientHeight) {
            container.scrollTop = Math.max(0, row.offsetTop - container.clientHeight / 3);
        }
    }, [focusLine]);

    function toggleRegister(reg) {
        setActiveRegister(prev => prev && prev.toLowerCase() === reg.toLowerCase() ? null : reg);
    }

    function stepSearch(delta) {
        if (!searchMatches.length) return;
        const next = (matchIndex + delta + searchMatches.length) % searchMatches.length;
        setMatchIndex(next);
        setFocusLine(searchMatches[next]);
    }

    const primaryLandmarks = landmarks.filter(item => item.kind !== 'runtime');
    const selectedLandmark = landmarks.find(item => item.line === focusLine)?.line ?? '';

    return <div className="stack mips-page">
        <PageHeading title="MIPS assembly">
            <Search label="Find in assembly" value={query} onChange={setQuery} />
            <CopyButton text={artifact.assembly} label="Copy assembly" />
            <ArtifactLink build={build} name="program.asm">Download program.asm</ArtifactLink>
        </PageHeading>

        {(landmarks.length > 0 || activeRegister || searchMatches.length > 0) && (
            <div className="detail-strip mips-toolbar">
                <div className="inline mips-landmarks">
                    {landmarks.length > 0 && (
                        <select
                            className="mips-landmark-select"
                            aria-label="Jump to assembly section or function"
                            value={selectedLandmark}
                            onChange={event => {
                                const line = Number(event.target.value);
                                if (line) setFocusLine(line);
                            }}
                        >
                            <option value="" disabled>Jump to section or function…</option>
                            {primaryLandmarks.length > 0 && (
                                <optgroup label="Sections & functions">
                                    {primaryLandmarks.map(item => (
                                        <option key={`${item.label}-${item.line}`} value={item.line}>
                                            {item.label} (line {item.line})
                                        </option>
                                    ))}
                                </optgroup>
                            )}
                            {runtimeLandmarks.length > 0 && (
                                <optgroup label={`Runtime support (${runtimeLandmarks.length})`}>
                                    {runtimeLandmarks.map(item => (
                                        <option key={`${item.label}-${item.line}`} value={item.line}>
                                            {item.label} (line {item.line})
                                        </option>
                                    ))}
                                </optgroup>
                            )}
                        </select>
                    )}
                </div>
                <div className="inline">
                    {searchMatches.length > 0 && (
                        <div className="inline mips-search-nav">
                            <code>{matchIndex + 1} / {searchMatches.length}</code>
                            <Button icon={ChevronUp} aria-label="Previous match" onClick={() => stepSearch(-1)} />
                            <Button icon={ChevronDown} aria-label="Next match" onClick={() => stepSearch(1)} />
                        </div>
                    )}
                    {activeRegister && (
                        <span className="register-tracker-chip">
                            <Crosshair size={13} aria-hidden="true" />
                            <span>Tracking <code>{activeRegister}</code> · {registerCounts.total} {registerCounts.total === 1 ? 'use' : 'uses'}</span>
                            <button type="button" className="chip-close" aria-label="Clear register highlight" onClick={() => setActiveRegister(null)}>
                                <X size={12} aria-hidden="true" />
                            </button>
                        </span>
                    )}
                </div>
            </div>
        )}

        <Panel title="Target assembly" icon={Cpu}>
            <div className="code-block mips-code-block" ref={blockRef} style={{ maxHeight: '690px' }} tabIndex={0} aria-label="MIPS assembly listing">
                {lines.map((line, idx) => {
                    const lineNum = idx + 1;
                    const isFocused = focusLine === lineNum;
                    const isSearchHit = searchSet.has(lineNum);
                    const hasTrackedReg = registerCounts.lines.has(lineNum);
                    return <div
                        key={lineNum}
                        data-line={lineNum}
                        className={`code-line ${/^\s*[A-Za-z_.$][\w.$]*:/.test(line) ? 'is-label' : line.trim() && !line.trim().startsWith('#') ? 'is-instr' : ''} ${isFocused ? 'selected' : ''} ${isSearchHit && !isFocused ? 'mips-search-hit' : ''} ${hasTrackedReg && !isFocused ? 'mips-reg-hit' : ''}`}
                    >
                        <button type="button" className="line-number" onClick={() => setFocusLine(lineNum)} aria-label={`Select line ${lineNum}`}>
                            {lineNum}
                        </button>
                        <code>
                            <MipsLine text={line} activeRegister={activeRegister} onToggleRegister={toggleRegister} />
                        </code>
                    </div>;
                })}
            </div>
        </Panel>
    </div>;
}
