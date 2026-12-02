import { CodeBlock, Empty, Notice } from '../ui.jsx';
import { artifactUrl, useArtifact } from '../workspace.js';

export function valueText(value) {
    if (value == null) return '—';
    if (typeof value === 'object') return value.float_special ?? JSON.stringify(value);
    return String(value);
}

export function instructionIndex(line) {
    const match = /^\s+(\d+):/.exec(line);
    return match ? Number(match[1]) : null;
}

export function ArtifactCode({ build, name, focusInstruction, ...props }) {
    const content = useArtifact(artifactUrl(build, name));
    if (!content) return <Empty pending>Loading listing…</Empty>;
    if (content.error) return <Notice>{content.error}</Notice>;
    const focus = focusInstruction == null ? -1 : content.text.split('\n').findIndex(line => instructionIndex(line) === focusInstruction);
    return <CodeBlock text={content.text} selected={focus < 0 ? undefined : [focus + 1]} {...props} />;
}

export function SourceSnippet({ source, line, column = 1, length = 1, onJump }) {
    if (!source || !line) return null;
    const lines = source.split(/\r\n|\r|\n/);
    const raw = lines[line - 1];
    if (raw === undefined) return null;
    const start = Math.max(0, Math.min(raw.length, column - 1));
    const end = Math.max(start, Math.min(raw.length, start + Math.max(1, length)));
    const before = raw.slice(0, start);
    const highlight = raw.slice(start, end);
    const after = raw.slice(end);
    return <div className="source-snippet">
        <div className="source-snippet-bar">
            <span>Source preview</span>
            <code>Line {line}, col {column}</code>
        </div>
        <pre className="source-snippet-code">
            <button type="button" className="line-number" onClick={() => onJump?.(line)} aria-label={`Jump to line ${line}`}>{line}</button>
            <code>
                {before}
                {highlight ? <mark>{highlight}</mark> : <mark className="eof-mark">↵</mark>}
                {after}
            </code>
        </pre>
    </div>;
}
