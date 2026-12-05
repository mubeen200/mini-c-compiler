import { useEffect, useRef, useState } from 'react';
import { AlertCircle, Check, ChevronDown, Copy, Download } from 'lucide-react';
import { pushToast } from './Toast.jsx';
import { artifactUrl } from './workspace.js';

export function Button({ icon: Icon, children, primary, className = '', ...props }) {
    return <button type="button" className={`button ${primary ? 'primary' : ''} ${className}`} {...props}>
        {Icon && <Icon size={16} aria-hidden="true" />}{children}
    </button>;
}

export function Segments({ options, value, onChange, label }) {
    return <div className="segments" role="group" aria-label={label}>
        {options.map(([id, name, Icon]) => (
            <button key={id} type="button" aria-pressed={value === id} onClick={() => onChange(id)}>
                {Icon && <Icon size={15} aria-hidden="true" />}{name}
            </button>
        ))}
    </div>;
}

export function Pill({ children, tone = 'neutral' }) {
    return <span className={`pill ${tone}`}>{children}</span>;
}

export function PageHeading({ title, description, children, number }) {
    return <div className="page-heading">
        <div className="page-heading-copy">
            <h1>{number && <span className="heading-number" aria-hidden="true">{number}</span>}{title}</h1>
            {description && <p className="page-facts">{description}</p>}
        </div>
        {children && <div className="heading-actions">{children}</div>}
    </div>;
}

export function Panel({ title, icon: Icon, actions, children, className = '' }) {
    return <section className={`panel ${className}`}>
        {title && <div className="panel-heading">
            <h2>{Icon && <Icon size={17} aria-hidden="true" />}{title}</h2>{actions}
        </div>}
        {children}
    </section>;
}

export function Disclosure({ title, children, meta, open = false }) {
    return <details className="panel disclosure" open={open || undefined}>
        <summary><ChevronDown size={17} aria-hidden="true" /><strong>{title}</strong>{meta && <span>{meta}</span>}</summary>
        <div className="disclosure-body">{children}</div>
    </details>;
}

export function Empty({ children, pending = false }) {
    return <div className="empty" role={pending ? 'status' : undefined} aria-busy={pending || undefined}>
        {pending && <div className="loading-lines" aria-hidden="true"><span /><span /><span /></div>}
        <p>{children}</p>
    </div>;
}

export function Notice({ tone = 'error', children, action }) {
    const Icon = tone === 'success' ? Check : AlertCircle;
    return <div className={`notice ${tone}`} role={tone === 'error' ? 'alert' : 'status'}>
        <Icon size={18} aria-hidden="true" /><div>{children}</div>{action}
    </div>;
}

export function CopyButton({ text, label = 'Copy' }) {
    const [state, setState] = useState('');
    const timer = useRef(null);
    useEffect(() => () => clearTimeout(timer.current), []);
    return <Button icon={state === 'Copied' ? Check : Copy} onClick={async () => {
        clearTimeout(timer.current);
        try {
            await navigator.clipboard.writeText(text);
            setState('Copied');
            pushToast('Copied to clipboard', 'success');
        } catch {
            setState('Copy unavailable');
        }
        timer.current = setTimeout(() => setState(''), 1600);
    }}>{state || label}</Button>;
}

export function ArtifactLink({ build, name, children, primary = false }) {
    const url = artifactUrl(build, name);
    return url && <a className={`button ${primary ? 'primary' : ''}`} href={url} download={name}
        onClick={() => pushToast(`Downloading ${name}`, 'info')}>
        <Download size={16} aria-hidden="true" />{children || name}
    </a>;
}

export function DownloadButton({ name, data, mime = 'application/json', children, primary }) {
    return <Button icon={Download} primary={primary} onClick={() => {
        const blob = new Blob([typeof data === 'string' ? data : JSON.stringify(data, null, 2)], { type: mime });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = name;
        link.click();
        pushToast(`Exported ${name}`, 'success');
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }}>{children || name}</Button>;
}

export function Search({ value, onChange, label }) {
    return <label className="search"><span aria-hidden="true">⌕</span>
        <input type="search" value={value} onChange={event => onChange(event.target.value)}
            placeholder={label} aria-label={label} />
    </label>;
}

export function Stat({ label, children, tone = '', detail }) {
    return <div className={`stat ${tone}`}><span>{label}</span><strong>{children}</strong>
        {detail && <small>{detail}</small>}
    </div>;
}

export function CodeBlock({ text, selected, onLine, maxHeight, syntax, lineClass, selectedTone, lineNumbers = true }) {
    const current = useRef(null);
    const lines = text.replace(/\n$/, '').split(/\r\n|\r|\n/);
    const first = selected?.[0];
    useEffect(() => {
        const row = current.current;
        if (!row) return;
        const container = row.closest('.code-block');
        if (container && [row.offsetTop < container.scrollTop,
            row.offsetTop + row.offsetHeight > container.scrollTop + container.clientHeight].some(Boolean)) {
            container.scrollTop = row.offsetTop - container.clientHeight / 3;
        }
    }, [first]);
    return <div className={`code-block ${lineNumbers ? '' : 'no-line-numbers'}`} style={{ maxHeight }} tabIndex={0} aria-label="Code listing">
        {lines.map((line, index) => {
            const number = index + 1;
            const active = selected?.includes(number);
            const rowStyle = lineClass?.(line) ?? '';
            return <div key={number} ref={number === first ? current : undefined}
                className={`code-line ${rowStyle} ${active ? 'selected ' + (selectedTone ?? '') : ''}`}>
                {!lineNumbers ? null : onLine ? <button type="button" className="line-number" onClick={() => onLine(number)}
                    aria-label={`Select line ${number}`}>{number}</button> :
                    <span className="line-number" aria-hidden="true">{number}</span>}
                <code>{syntax === 'mips' ? <AssemblyLine text={line} /> : line}</code>
            </div>;
        })}
    </div>;
}

function AssemblyLine({ text }) {
    const commentStart = text.indexOf('#');
    const instruction = commentStart < 0 ? text : text.slice(0, commentStart);
    const comment = commentStart < 0 ? '' : text.slice(commentStart);
    return <>{instruction.split(/(\$[a-z][a-z0-9]+|\.[a-z]+|\b[\w.$]+:)/gi)
        .map((part, index) => <span key={index} className={part.startsWith('$') ? 'register' :
            part.startsWith('.') || part.endsWith(':') ? 'assembly-keyword' : ''}>{part}</span>)}
        {comment && <span className="code-comment">{comment}</span>}</>;
}

export function Table({ headings, children, label }) {
    return <div className="table-scroll"><table aria-label={label}>
        <thead><tr>{headings.map(heading => <th key={heading} scope="col">{heading}</th>)}</tr></thead>
        <tbody>{children}</tbody>
    </table></div>;
}

export function Diagnostic({ diagnostic, jump, title, trailingAction }) {
    const position = diagnostic.span.start;
    const sourceAction = jump && <Button onClick={() => jump(position.line)}>Go to source</Button>;
    return <Notice action={trailingAction ? <div className="notice-actions inline">{sourceAction}{trailingAction}</div> : sourceAction}>
        <strong>{title ?? `${diagnostic.phase} error`}</strong>
        {title && <span className="diagnostic-phase">{diagnostic.phase} error</span>}
        <code>Line {position.line}, column {position.column}</code>
        <p>{diagnostic.message}</p>
    </Notice>;
}
