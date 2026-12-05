import { useEffect, useRef, useState } from 'react';
import { pushToast } from './Toast.jsx';

export const PHASES = [
    ['Lexical', 'Tokens', 'tokens'],
    ['Syntax', 'Syntax (AST)', 'syntax'],
    ['Semantic', 'Semantics', 'semantics'],
    ['Intermediate', 'TAC', 'tac'],
    ['Optimization', 'Optimize', 'optimize'],
    ['Code Generation', 'MIPS', 'mips'],
];

async function request(path, data) {
    const result = await fetch(`/api/${path}`, data === undefined ? {} : {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
    });
    if (!result.headers.get('content-type')?.includes('application/json')) {
        throw new Error('The compiler server is unavailable.');
    }
    const payload = await result.json();
    if (!result.ok) throw new Error(payload.error);
    return payload;
}

export function artifactUrl(build, name) {
    return build?.artifacts.includes(name) ? `/api/compilations/${build.id}/artifacts/${name}` : undefined;
}

export function useArtifact(url) {
    const [content, setContent] = useState(null);
    useEffect(() => {
        if (!url) return;
        const controller = new AbortController();
        fetch(url, { signal: controller.signal }).then(async response => {
            if (!response.ok) throw new Error((await response.json()).error);
            const text = await response.text();
            setContent({ url, text });
        }).catch(error => {
            if (error.name !== 'AbortError') setContent({ url, error: error.message });
        });
        return () => controller.abort();
    }, [url]);
    return content?.url === url ? content : null;
}

export function useWorkspace() {
    const [setup, setSetup] = useState(null);
    const [source, setSource] = useState('');
    const [input, setInput] = useState('');
    const [filename, setFilename] = useState('program.c');
    const [example, setExample] = useState('');
    const [build, setBuild] = useState(null);
    const [lastBuild, setLastBuild] = useState(null);
    const [compiling, setCompiling] = useState(false);
    const [mode, setMode] = useState('optimized');
    const [limits, setLimits] = useState({});
    const [run, setRun] = useState(null);
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(true);
    const compileGeneration = useRef(0);
    const runGeneration = useRef(0);
    const activeRun = useRef(null);
    const activeUpload = useRef(0);

    function retireRun() {
        runGeneration.current += 1;
        if (activeRun.current) request(`executions/${activeRun.current}/stop`, {}).catch(() => {});
        activeRun.current = null;
        setRun(null);
    }

    function invalidateBuild() {
        compileGeneration.current += 1;
        setBuild(null);
        setCompiling(false);
        retireRun();
    }

    async function compile(text = source) {
        const generation = ++compileGeneration.current;
        retireRun();
        setBuild(null);
        setCompiling(true);
        setError('');
        try {
            const result = await request('compile', { source: text });
            if (generation === compileGeneration.current) {
                setBuild(result);
                setLastBuild(result);
                return result;
            }
        } catch (failure) {
            if (generation === compileGeneration.current) setError(failure.message);
        } finally {
            if (generation === compileGeneration.current) setCompiling(false);
        }
    }

    function snapshot() {
        return { source, input, filename, example };
    }

    function restore(previous) {
        activeUpload.current += 1;
        invalidateBuild();
        setLastBuild(null);
        setError('');
        setExample(previous.example);
        setFilename(previous.filename);
        setSource(previous.source);
        setInput(previous.input);
        return compile(previous.source);
    }

    function loadExample(item) {
        activeUpload.current += 1;
        setLastBuild(null);
        invalidateBuild();
        setError('');
        setExample(item.name);
        setFilename(item.name.toLowerCase().replaceAll(' ', '_') + '.c');
        setSource(item.source);
        setInput(item.input);
        return compile(item.source);
    }

    useEffect(() => {
        let active = true;
        request('examples').then(data => {
            if (!active) return;
            setSetup(data);
            setLimits(data.limits);
            loadExample(data.examples[0]);
        }).catch(failure => {
            if (active) setError(failure.message);
        }).finally(() => {
            if (active) setLoading(false);
        });
        return () => { active = false; };
    }, []);

    function changeSource(text) {
        if (text === source) return;
        activeUpload.current += 1;
        invalidateBuild();
        setError('');
        setSource(text);
    }

    function changeRuntime(setter, value) {
        retireRun();
        setError('');
        setter(value);
    }

    async function upload(file) {
        const generation = ++activeUpload.current;
        invalidateBuild();
        setError('');
        try {
            if (file.size > setup.max_document_bytes) throw new Error('Choose a file up to 128 KiB.');
            const buffer = await file.arrayBuffer();
            let text;
            try {
                text = new TextDecoder('utf-8', { fatal: true }).decode(buffer);
            } catch {
                throw new Error('Choose a UTF-8 source file.');
            }
            if (generation !== activeUpload.current) return;
            setLastBuild(null);
            setSource(text);
            setFilename(file.name);
            setExample('');
            pushToast(`Loaded ${file.name} into editor`, 'success');
        } catch (failure) {
            if (generation === activeUpload.current) setError(failure.message);
        }
    }

    async function start(kind = mode) {
        if (!build?.compilation.succeeded || run?.running) return;
        const generation = ++runGeneration.current;
        setError('');
        setRun({ mode: kind, running: true, stdout: '' });
        try {
            const response = await request('execute', { compilation_id: build.id, input, mode: kind, limits });
            if (generation !== runGeneration.current) {
                request(`executions/${response.id}/stop`, {}).catch(() => {});
                return;
            }
            activeRun.current = response.id;
            setRun({ id: response.id, mode: kind, running: true, stdout: '' });
        } catch (failure) {
            if (generation === runGeneration.current) {
                setRun({ mode: kind, running: false, error: failure.message });
            }
        }
    }

    const pollingId = run?.running && run.id;
    useEffect(() => {
        if (!pollingId) return;
        let active = true;
        let timer;
        async function poll() {
            try {
                const result = await request(`executions/${pollingId}`);
                if (!active || activeRun.current !== pollingId) return;
                setRun(previous => previous?.id === pollingId ? { id: pollingId, ...result } : previous);
                if (result.running) timer = setTimeout(poll, 175);
                else activeRun.current = null;
            } catch (failure) {
                if (active && activeRun.current === pollingId) {
                    activeRun.current = null;
                    setRun(previous => ({ ...previous, running: false, error: failure.message }));
                }
            }
        }
        poll();
        return () => { active = false; clearTimeout(timer); };
    }, [pollingId]);

    async function stop() {
        if (!activeRun.current) return;
        try {
            await request(`executions/${activeRun.current}/stop`, {});
        } catch (failure) {
            setError(failure.message);
        }
    }

    return {
        setup, source, input, filename, example, build, compiling,
        staleBuild: build || compiling ? null : lastBuild,
        isDirty: Boolean(setup) && setup.examples.find(item => item.name === example)?.source !== source,
        snapshot, restore, mode, limits, run, error, loading,
        compile, loadExample, changeSource, upload, start, stop, retireRun, setError,
        changeInput: value => changeRuntime(setInput, value),
        changeMode: value => changeRuntime(setMode, value),
        changeLimits: value => changeRuntime(setLimits, value),
    };
}
