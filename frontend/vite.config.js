import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { fileURLToPath } from 'node:url';

export default defineConfig({
    plugins: [react()],
    build: {
        outDir: fileURLToPath(new URL('../src/mini_c/dashboard_static/', import.meta.url)),
        emptyOutDir: true,
        rollupOptions: {
            output: {
                manualChunks(id) {
                    const path = id.replaceAll('\\', '/');
                    if (/\/node_modules\/(react|react-dom|scheduler)\//.test(path)) return 'react';
                    if (/\/node_modules\/(?:@codemirror\/lang-cpp|@lezer\/cpp)\//.test(path)) return 'mini-c-syntax';
                    if (/\/node_modules\/(?:@codemirror|@lezer|@uiw|codemirror)\//.test(path)) return 'editor';
                },
            },
        },
    },
    server: {
        host: '127.0.0.1',
        proxy: { '/api': 'http://127.0.0.1:8501' },
    },
});
