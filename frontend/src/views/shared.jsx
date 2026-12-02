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
