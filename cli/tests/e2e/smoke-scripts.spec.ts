import { test, expect } from '@playwright/test';
import { execFileSync, spawnSync } from 'node:child_process';
import { chmod, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { delimiter, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const repo = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');

// The classic python.org installer on Windows ships python.exe only, and `python3` is
// the Microsoft Store placeholder, which prints a message and exits non-zero.
for (const script of ['smoke-domains.sh', 'smoke-stacks.sh']) {
  test(`${script} runs when only python works`, async () => {
    test.setTimeout(120_000);
    // In PowerShell and cmd, `bash` can be WSL: it does not see the stubs below.
    const kernel = spawnSync('bash', ['-c', 'uname -s'], { encoding: 'utf-8' }).stdout ?? '';
    test.skip(process.platform === 'win32' && !/^(MINGW|MSYS)/.test(kernel.trim()), 'needs Git Bash');
    const realPython = execFileSync(
      process.platform === 'win32' ? 'python' : 'python3',
      ['-c', 'import sys; print(sys.executable)'],
      { encoding: 'utf-8' }
    ).trim();
    const bin = await mkdtemp(join(tmpdir(), 'uipro-smoke-'));
    await writeFile(join(bin, 'python3'), '#!/bin/sh\nexit 49\n');
    await writeFile(join(bin, 'python'), '#!/bin/sh\nexec "$REAL_PYTHON" "$@"\n');
    await chmod(join(bin, 'python3'), 0o755);
    await chmod(join(bin, 'python'), 0o755);

    try {
      const pathKey = Object.keys(process.env).find(key => key.toUpperCase() === 'PATH') ?? 'PATH';
      const run = spawnSync('bash', [`scripts/${script}`], {
        cwd: repo,
        encoding: 'utf-8',
        timeout: 110_000,
        env: {
          ...process.env,
          [pathKey]: `${bin}${delimiter}${process.env[pathKey]}`,
          REAL_PYTHON: realPython,
        },
      });

      expect(run.stderr).not.toContain('FAIL');
      expect(run.stdout).toContain('OK: ');
      expect(run.status).toBe(0);
    } finally {
      await rm(bin, { recursive: true, force: true });
    }
  });
}
