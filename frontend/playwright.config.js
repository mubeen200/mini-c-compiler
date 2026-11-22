import { defineConfig } from '@playwright/test';
import { fileURLToPath } from 'node:url';

const repository = fileURLToPath(new URL('../', import.meta.url));
const browser = process.env.MINI_C_BROWSER_PATH;

export default defineConfig({
    testDir: './tests',
    workers: 1,
    use: {
        baseURL: 'http://127.0.0.1:8513',
        viewport: { width: 1440, height: 960 },
        screenshot: 'only-on-failure',
        launchOptions: browser ? { executablePath: browser } : {},
    },
    webServer: {
        cwd: repository,
        command: 'python -B -m mini_c dashboard --port 8513',
        env: { PYTHONPATH: fileURLToPath(new URL('../src/', import.meta.url)), PYTHONDONTWRITEBYTECODE: '1' },
        url: 'http://127.0.0.1:8513/api/examples',
        timeout: 30_000,
        reuseExistingServer: false,
    },
});
