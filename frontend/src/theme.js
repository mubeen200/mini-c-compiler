import { useCallback, useEffect, useState } from 'react';

export const THEME_STORAGE_KEY = 'mini-c-theme';
const THEME_COLORS = {
    light: '#f3f5f8',
    dark: '#0b0f17',
};

function readStoredTheme() {
    try {
        const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
        return stored === 'light' || stored === 'dark' ? stored : null;
    } catch {
        return null;
    }
}

function systemTheme() {
    if (typeof window === 'undefined' || !window.matchMedia) return 'light';
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function initialTheme() {
    if (typeof document !== 'undefined') {
        const attr = document.documentElement.dataset.theme;
        if (attr === 'light' || attr === 'dark') return attr;
    }
    return readStoredTheme() ?? systemTheme();
}

export function applyTheme(theme) {
    if (typeof document === 'undefined') return;
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', THEME_COLORS[theme] ?? THEME_COLORS.light);
}

export function useTheme() {
    const [theme, setThemeState] = useState(initialTheme);

    useEffect(() => {
        applyTheme(theme);
    }, [theme]);

    useEffect(() => {
        if (typeof window === 'undefined' || !window.matchMedia) return;
        const media = window.matchMedia('(prefers-color-scheme: dark)');
        const onChange = event => {
            if (!readStoredTheme()) {
                setThemeState(event.matches ? 'dark' : 'light');
            }
        };
        media.addEventListener?.('change', onChange);
        return () => media.removeEventListener?.('change', onChange);
    }, []);

    const setTheme = useCallback(next => {
        const resolved = next === 'dark' ? 'dark' : 'light';
        try {
            window.localStorage.setItem(THEME_STORAGE_KEY, resolved);
        } catch {
            // Storage may be unavailable in restricted contexts.
        }
        setThemeState(resolved);
    }, []);

    const toggleTheme = useCallback(() => {
        setTheme(theme === 'dark' ? 'light' : 'dark');
    }, [theme, setTheme]);

    return { theme, setTheme, toggleTheme };
}
