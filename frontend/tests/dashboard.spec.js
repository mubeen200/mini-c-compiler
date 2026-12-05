import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

const phase = (page, name) => page.getByRole('navigation', { name: 'Compilation phases' }).getByRole('button', { name });
const actions = page => page.locator('.workspace-actions');
const editor = page => page.locator('.cm-content[contenteditable="true"]');
const sidebarView = (page, name) => page.getByRole('navigation', { name: 'Views' }).getByRole('button', { name });

async function open(page) {
    await page.goto('/');
    await expect(page.getByText('Compilation complete', { exact: true })).toBeVisible();
}

async function compile(page, text) {
    await editor(page).fill(text);
    await page.getByRole('button', { name: 'Compile', exact: true }).click();
}

test('loads the IDE workspace with six live compiler artifacts', async ({ page }, testInfo) => {
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await open(page);
    await expect(page.getByLabel('Standard input stream')).toHaveValue('5\n');
    await expect(editor(page)).toContainText('factorial');
    await expect(page.locator('.pipeline-stages .stage.passed')).toHaveCount(6);
    await page.screenshot({ path: testInfo.outputPath('desktop-workspace.png'), fullPage: true });
    await expect(page.getByText('Lexical token stream')).toBeVisible();
    await page.getByRole('tab', { name: 'Symbols' }).click();
    await expect(page.getByRole('table', { name: 'Symbol bindings' })).toContainText('factorial');
    await sidebarView(page, 'Problems').click();
    await expect(page.getByRole('heading', { name: 'Build diagnostics' })).toBeVisible();
    expect(errors).toEqual([]);
});

test('inspects tokens and exports a real CSV', async ({ page }) => {
    await open(page);
    await phase(page, '1. Tokens').click();
    await page.getByRole('searchbox').fill('factorial');
    await page.getByRole('button', { name: 'factorial', exact: true }).first().click();
    await expect(page.getByRole('heading', { name: 'Token inspector' })).toBeVisible();
    await page.getByRole('button', { name: 'Table', exact: true }).click();
    await expect(page.getByRole('table', { name: 'Token table' }).getByText('factorial', { exact: true })).toHaveCount(3);
    const [download] = await Promise.all([page.waitForEvent('download'), page.getByRole('link', { name: 'Export CSV' }).click()]);
    expect(download.suggestedFilename()).toBe('tokens.csv');
    expect(await readFile(await download.path(), 'utf8')).toContain('IDENTIFIER,factorial');
});

test('explores the AST graph, outline, and semantic scope bindings', async ({ page }) => {
    await open(page);
    await phase(page, '2. Syntax (AST)').click();
    await expect(page.getByRole('heading', { name: 'Node inspector' })).toBeVisible();
    const readout = page.locator('.zoom-readout');
    const before = Number.parseInt(await readout.innerText(), 10);
    await page.getByRole('button', { name: 'Zoom in' }).click();
    await expect(readout).toHaveText(`${Math.min(200, before + 15)}%`);
    const [graph] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'Export SVG' }).click()]);
    expect(await readFile(await graph.path(), 'utf8')).toContain('<svg');
    await page.getByRole('button', { name: 'Code', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'AST outline' })).toBeVisible();
    await page.getByRole('searchbox').fill('factorial');
    await expect(page.locator('.ast-outline')).toContainText('factorial');
    await phase(page, '3. Semantics').click();
    await expect(page.getByRole('table', { name: 'Symbol bindings' })).toContainText('factorial');
    await page.getByRole('button', { name: 'Global scope' }).click();
    await expect(page.getByRole('table', { name: 'Symbol bindings' }).getByRole('row')).toHaveCount(3);
});

test('shows TAC change details and downloadable MIPS assembly', async ({ page }) => {
    await open(page);
    await page.getByLabel('Example program').selectOption('Optimization');
    await expect(page.getByText('Compilation complete', { exact: true })).toBeVisible();
    await phase(page, '5. Optimize').click();
    await expect(page.getByRole('heading', { name: 'Optimized TAC' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Optimization passes & transformations' })).toBeVisible();
    await page.locator('.change-list button').first().click();
    await expect(page.getByRole('heading', { name: 'Before' })).toBeVisible();
    await page.getByRole('button', { name: 'Quadruples', exact: true }).click();
    await expect(page.getByRole('table', { name: 'TAC quadruples' })).toBeVisible();
    await page.getByRole('button', { name: 'CFG graph' }).click();
    await expect(page.getByRole('heading', { name: 'Control-flow graph' })).toBeVisible();
    await phase(page, '6. MIPS').click();
    await expect(page.getByRole('heading', { name: 'Target assembly' })).toBeVisible();
    await expect(page.locator('.code-block')).toContainText('.globl main');
    await expect(page.getByRole('button', { name: 'Frame layout', exact: true })).toHaveCount(0);
    const [download] = await Promise.all([page.waitForEvent('download'), page.getByRole('link', { name: 'Download program.asm' }).click()]);
    expect(await readFile(await download.path(), 'utf8')).toContain('.globl main');
});

test('compares and reruns both TAC versions using the current input', async ({ page }) => {
    await open(page);
    await actions(page).getByRole('button', { name: 'Compare' }).click();
    await expect(page.getByText('Equivalent behavior', { exact: true })).toBeVisible();
    await expect(page.getByLabel('Program output')).toHaveText(['120', '120']);
    await expect(page.getByText('TAC instructions executed', { exact: true })).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Download comparison report' })).toHaveCount(0);
    await page.getByRole('button', { name: 'Mini-C Compiler home' }).click();
    await page.getByLabel('Standard input stream').fill('4\n');
    await actions(page).getByRole('button', { name: 'Run', exact: true }).click();
    await expect(page.getByLabel('Program output')).toHaveText('24');
    await sidebarView(page, 'Console').click();
    await expect(page.getByLabel('Program output')).toHaveText('24');
    await page.getByRole('button', { name: 'Original', exact: true }).click();
    await expect(page.getByLabel('Program output')).toHaveText('No output');
    await page.getByRole('button', { name: 'Run program' }).click();
    await expect(page.getByLabel('Program output')).toHaveText('24');
});

test('retains syntax artifacts after semantic errors and clears obsolete exports', async ({ page }) => {
    await open(page);
    await compile(page, 'int main() {\n    return missing;\n}');
    await expect(page.getByText('Compilation halted')).toBeVisible();
    await expect(page.getByText(/undeclared|not declared/i).first()).toBeVisible();
    await expect(actions(page).getByRole('button', { name: 'Run', exact: true })).toBeDisabled();
    await expect(page.locator('.cm-diagnostic-line')).toContainText('return missing');
    await phase(page, '2. Syntax (AST)').click();
    await expect(page.getByRole('heading', { name: 'Syntax tree', exact: true })).toBeVisible();
    await phase(page, '6. MIPS').click();
    await expect(page.getByRole('link', { name: 'Download program.asm' })).toHaveCount(0);
});

test('reports a runtime diagnostic with prior output and a source jump', async ({ page }) => {
    await open(page);
    await page.getByLabel('Example program').selectOption('Runtime diagnostic');
    await expect(page.getByText('Compilation complete', { exact: true })).toBeVisible();
    await actions(page).getByRole('button', { name: 'Run', exact: true }).click();
    await expect(page.getByLabel('Program output')).toHaveText('7');
    await expect(page.locator('.stdout-diagnostic')).toContainText('Division by zero');
    await page.locator('.stdout-diagnostic').getByRole('button', { name: 'Details' }).click();
    await expect(page.getByLabel('Program output')).toHaveText('7');
    await expect(page.getByRole('heading', { name: 'Source context' })).toBeVisible();
    await expect(page.getByText('Division by zero', { exact: true }).first()).toBeVisible();
    await page.getByRole('button', { name: 'Go to source' }).click();
    await expect(page.locator('.cm-jump-line')).toContainText('10 / divisor');
});

test('loads source from a file and downloads a compilation ZIP', async ({ page }) => {
    await open(page);
    await page.getByLabel('Load source file').setInputFiles({
        name: 'sample.c', mimeType: 'text/plain', buffer: Buffer.from('int main() {\r\n    print(42);\r\n}\r\n'),
    });
    await expect(page.getByText('sample.c', { exact: true }).last()).toBeVisible();
    await expect(page.getByRole('link', { name: 'Download all', exact: true })).toHaveCount(0);
    await page.getByRole('button', { name: 'Compile', exact: true }).click();
    await expect(page.getByText('Compilation complete', { exact: true })).toBeVisible();
    await page.getByRole('button', { name: /Artifacts/ }).click();
    const [download] = await Promise.all([page.waitForEvent('download'), page.getByRole('link', { name: 'Download all', exact: true }).click()]);
    expect(download.suggestedFilename()).toBe('artifacts.zip');
    const bytes = await readFile(await download.path());
    expect(bytes.subarray(0, 4).toString('hex')).toBe('504b0304');
    expect(bytes.includes(Buffer.from('program.asm'))).toBe(true);
    await page.getByRole('button', { name: /Artifacts/ }).click();
    const [source] = await Promise.all([page.waitForEvent('download'), page.getByRole('link', { name: 'program.c', exact: true }).click()]);
    expect(await readFile(await source.path(), 'utf8')).toBe('int main() {\r\n    print(42);\r\n}\r\n');
});

test('rejects a non-UTF-8 upload without replacing source', async ({ page }) => {
    await open(page);
    await page.getByLabel('Load source file').setInputFiles({ name: 'bad.c', mimeType: 'text/plain', buffer: Buffer.from([255]) });
    await expect(page.getByRole('alert')).toHaveText(/UTF-8/);
    await expect(editor(page)).toContainText('factorial');
    await expect(page.getByRole('link', { name: 'Download all', exact: true })).toHaveCount(0);
});

test('applies the requested runtime limit', async ({ page }) => {
    await open(page);
    await page.getByRole('button', { name: 'Settings', exact: true }).click();
    await page.getByLabel('Instruction budget').fill('10');
    await page.getByRole('button', { name: 'Apply limits' }).click();
    await actions(page).getByRole('button', { name: 'Run', exact: true }).click();
    await expect(page.getByText('Resource limit', { exact: true })).toBeVisible();
});

test('keeps the source and input usable at mobile width', async ({ page }, testInfo) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await open(page);
    await expect(page.getByRole('button', { name: 'Workspace navigation' })).toBeVisible();
    await expect(page.getByLabel('Standard input stream')).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    expect(overflow).toBe(false);
    await page.screenshot({ path: testInfo.outputPath('mobile-workspace.png'), fullPage: true });
});

test('switches between Light and Dark themes and persists across reload', async ({ page }, testInfo) => {
    await open(page);
    const initial = await page.evaluate(() => document.documentElement.dataset.theme);
    const toggle = page.getByRole('button', { name: initial === 'dark' ? 'Switch to light theme' : 'Switch to dark theme' });
    await toggle.click();
    const expected = initial === 'dark' ? 'light' : 'dark';
    await expect.poll(() => page.evaluate(() => document.documentElement.dataset.theme)).toBe(expected);
    if (expected === 'dark') {
        await page.screenshot({ path: testInfo.outputPath('desktop-dark-workspace.png'), fullPage: true });
    }
    await page.reload();
    await expect(page.getByText('Compilation complete', { exact: true })).toBeVisible();
    await expect.poll(() => page.evaluate(() => document.documentElement.dataset.theme)).toBe(expected);
});

test('navigates via Command Palette, tracks MIPS registers, and opens keyboard shortcuts', async ({ page }) => {
    await open(page);
    await page.keyboard.press('Control+k');
    const search = page.getByRole('searchbox', { name: 'Search commands' });
    await expect(search).toBeVisible();
    await search.fill('mips');
    await page.keyboard.press('Enter');
    await expect(page.getByRole('heading', { name: 'Target assembly' })).toBeVisible();

    const spReg = page.locator('.mips-reg', { hasText: '$sp' }).first();
    await spReg.click();
    await expect(page.locator('.register-tracker-chip')).toContainText('$sp');
    await page.getByRole('button', { name: 'Clear register highlight' }).click();
    await expect(page.locator('.register-tracker-chip')).toHaveCount(0);

    await page.getByRole('button', { name: /Shortcuts/ }).click();
    await expect(page.getByRole('heading', { name: 'Keyboard shortcuts' })).toBeVisible();
    await page.getByRole('button', { name: 'Close shortcuts' }).click();
    await expect(page.getByRole('heading', { name: 'Keyboard shortcuts' })).toHaveCount(0);
});

test('runs in place in the editor run panel and edits stdin inside Execution view', async ({ page }) => {
    await open(page);
    await page.keyboard.press('Control+Enter');
    await expect(page.locator('.drawer-stdout')).toHaveText('120');
    await expect(page.getByRole('region', { name: 'Source editor' })).toBeVisible();
    await expect(page.locator('.run-state')).toContainText('Completed');

    await page.getByRole('button', { name: 'Open in console' }).click();
    await expect(page.getByRole('heading', { name: 'Execution', exact: true })).toBeVisible();
    await page.getByLabel('Execution stdin lines').fill('3\n');
    await page.getByRole('button', { name: 'Run with input' }).click();
    await expect(page.getByLabel('Program output')).toHaveText('6');
});

test('opens the slide-over mobile drawer with zero horizontal overflow at 360px', async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 800 });
    await open(page);
    await page.getByRole('button', { name: 'Workspace navigation' }).click();
    const drawer = page.getByRole('dialog', { name: 'Mobile navigation' });
    await expect(drawer).toBeVisible();
    await drawer.getByRole('button', { name: '6. MIPS' }).click();
    await expect(page.getByRole('heading', { name: 'Target assembly' })).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    expect(overflow).toBe(false);
});
