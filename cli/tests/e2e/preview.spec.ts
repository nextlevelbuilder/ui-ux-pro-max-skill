import { execFileSync } from 'node:child_process';
import { test, expect } from '@playwright/test';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

/**
 * Smoke test for the generated design-system preview pages under /preview.
 * These files are shipped as proof that the design system generator produces
 * working, self-contained HTML (see README "How Design System Generation Works").
 * This guards against a preview shipping with broken markup or JS errors.
 */

const PREVIEW_DIR = path.resolve(__dirname, '../../../preview');
const PREVIEW_FILE = 'xiaomaomi-app.html';

test.describe('generated preview pages', () => {
  test(`${PREVIEW_FILE} renders without console errors`, async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });
    page.on('pageerror', (err) => consoleErrors.push(err.message));

    const fileUrl = pathToFileURL(path.join(PREVIEW_DIR, PREVIEW_FILE)).href;
    await page.goto(fileUrl);

    await expect(page.locator('body')).toBeVisible();
    expect(consoleErrors, `console errors: ${consoleErrors.join('\n')}`).toHaveLength(0);
  });
});

for (const direction of ['ltr', 'rtl']) {
  test(`generated ${direction} preview fits a narrow viewport`, async ({ page }) => {
    const render = [
      'from preview import format_preview_html',
      'import sys',
      'print(format_preview_html({',
      '    "project_name": "CustomerInsightsDashboardPreview",',
      '    "ui_direction": sys.argv[1],',
      '    "colors": {"primary": "#2563EB", "on_primary": "#FFFFFF"},',
      '}))',
    ].join('\n');
    const html = execFileSync(process.execPath, [
      path.resolve(__dirname, '../../scripts/run-python.mjs'), '-B', '-c', render, direction,
    ], { cwd: path.resolve(__dirname, '../../../src/ui-ux-pro-max/scripts'), encoding: 'utf8' });

    await page.setViewportSize({ width: 320, height: 800 });
    await page.setContent(html);
    await expect(page.locator('.swatch').first()).toBeVisible();
    const overflow = await page.evaluate(() =>
      Array.from(document.querySelectorAll('html, header, main, section, .swatches, .field'))
        .filter(el => el.scrollWidth > el.clientWidth)
        .map(el => [el.className || el.tagName, el.scrollWidth, el.clientWidth])
    );
    expect(overflow).toEqual([]);

    await page.setViewportSize({ width: 1280, height: 800 });
    const rows = await page.locator('.swatch').evaluateAll(items =>
      items.map(item => item.getBoundingClientRect().top)
    );
    expect(rows).toHaveLength(2);
    expect(rows[0]).toBe(rows[1]);
  });
}
