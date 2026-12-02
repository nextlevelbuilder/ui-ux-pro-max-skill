import { expect, test } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { chmod, mkdir, mkdtemp, access, rm, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { compareSemver, updateCommand } from '../../src/commands/update.js';
import { generateAllPlatformFiles, generatePlatformFiles } from '../../src/utils/template.js';
import { getLatestRelease } from '../../src/utils/github.js';

async function pathExists(p: string): Promise<boolean> {
  try {
    await access(p);
    return true;
  } catch {
    return false;
  }
}

test('generatePlatformFiles does not write SKILL.md if payload copy fails, so retry succeeds', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-retry-'));
  const skillDir = join(scratch, '.claude', 'skills', 'ui-ux-pro-max');
  const lockedData = join(skillDir, 'data');
  await mkdir(join(lockedData, 'sub'), { recursive: true });
  await writeFile(join(lockedData, 'sub', 'keep.txt'), 'locked');
  await chmod(lockedData, 0o555);

  try {
    await expect(generatePlatformFiles(scratch, 'claude')).rejects.toThrow();
    // SKILL.md must NOT exist after an incomplete install, so a plain retry succeeds.
    expect(await pathExists(join(skillDir, 'SKILL.md'))).toBe(false);
  } finally {
    await chmod(lockedData, 0o755);
  }

  const folders = await generatePlatformFiles(scratch, 'claude');
  expect(folders).toEqual(['.claude']);
  expect(await pathExists(join(skillDir, 'SKILL.md'))).toBe(true);
  expect(await pathExists(join(skillDir, 'scripts', 'search.py'))).toBe(true);
  await rm(scratch, { recursive: true, force: true });
});

test('generateAllPlatformFiles throws when a platform fails instead of silently exiting 0', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-partial-all-'));
  // Place a regular file at `.cursor` so mkdir(`.cursor/skills/...`) fails ENOTDIR for cursor only.
  await writeFile(join(scratch, '.cursor'), 'not-a-directory');

  try {
    await expect(generateAllPlatformFiles(scratch)).rejects.toThrow(/cursor/i);
    // Other platforms must still have been installed before throwing.
    expect(await pathExists(join(scratch, '.claude', 'skills', 'ui-ux-pro-max', 'SKILL.md'))).toBe(
      true
    );
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

test('GitHub API requests fail fast with timeout error when endpoint stalls', async () => {
  const sockets = new Set<import('node:net').Socket>();
  const server = createServer((_req, _res) => {
    // Intentionally never respond to simulate a stalled GitHub API request.
  });
  server.on('connection', socket => {
    sockets.add(socket);
    socket.on('close', () => sockets.delete(socket));
  });
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve));
  const address = server.address() as import('node:net').AddressInfo;
  const originalFetch = globalThis.fetch;
  globalThis.fetch = ((input: string | URL | Request, init?: RequestInit) => {
    const raw = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
    const rewritten = raw.replace('https://api.github.com', `http://127.0.0.1:${address.port}`);
    return originalFetch(rewritten, init);
  }) as typeof fetch;

  try {
    await expect(getLatestRelease(undefined, 150)).rejects.toThrow(/timed out/i);
  } finally {
    globalThis.fetch = originalFetch;
    sockets.forEach(s => s.destroy());
    await new Promise<void>(resolve => server.close(() => resolve()));
  }
});

test('uipro init --ai all exits non-zero and reports failed platform on partial failure', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-cli-all-fail-'));
  await writeFile(join(scratch, '.cursor'), 'not-a-directory');

  try {
    const cliEntry = join(process.cwd(), 'dist', 'index.js');
    let exitStatus = 0;
    let combinedOutput = '';
    try {
      execFileSync(process.execPath, [cliEntry, 'init', '--ai', 'all'], {
        cwd: scratch,
        encoding: 'utf-8',
      });
    } catch (error: unknown) {
      const err = error as { status?: number; stdout?: string; stderr?: string };
      exitStatus = err.status ?? 1;
      combinedOutput = `${err.stdout ?? ''}\n${err.stderr ?? ''}`;
    }

    expect(exitStatus).not.toBe(0);
    expect(combinedOutput).toContain('cursor');
    expect(await pathExists(join(scratch, '.claude', 'skills', 'ui-ux-pro-max', 'SKILL.md'))).toBe(
      true
    );
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

test('compareSemver orders older, equal, newer, and prerelease versions correctly', () => {
  expect(compareSemver('2.5.0', '2.5.0')).toBe(0);
  expect(compareSemver('2.6.0', '2.5.0')).toBeGreaterThan(0);
  expect(compareSemver('2.4.9', '2.5.0')).toBeLessThan(0);
  expect(compareSemver('2.5.0', '2.5.0-beta.1')).toBeGreaterThan(0);
  expect(compareSemver('2.5.0-beta.2', '2.5.0-beta.10')).toBeLessThan(0);
  expect(compareSemver('2.5.0+build.1', '2.5.0')).toBe(0);
});

test('updateCommand does not downgrade newer local version and refreshes equal versions', async () => {
  const installedCalls: string[] = [];
  const refreshedCalls: number[] = [];

  // Local 2.6.0 > Latest 2.5.0 -> skip npm install (no downgrade), refresh skills.
  await updateCommand(
    {},
    {
      getPackageVersion: async () => '2.6.0',
      getLatestRelease: async () => ({
        tag_name: 'v2.5.0',
        name: '2.5.0',
        assets: [],
        tarball_url: '',
        zipball_url: '',
      }),
      runNpmInstall: spec => {
        installedCalls.push(spec);
      },
      refreshSkills: async () => {
        refreshedCalls.push(1);
      },
    }
  );
  expect(installedCalls).toEqual([]);
  expect(refreshedCalls).toHaveLength(1);

  // Local 2.5.0-beta.1 < Latest 2.5.0 -> upgrade via npm install, do not refresh immediately.
  await updateCommand(
    {},
    {
      getPackageVersion: async () => '2.5.0-beta.1',
      getLatestRelease: async () => ({
        tag_name: 'v2.5.0',
        name: '2.5.0',
        assets: [],
        tarball_url: '',
        zipball_url: '',
      }),
      runNpmInstall: spec => {
        installedCalls.push(spec);
      },
      refreshSkills: async () => {
        refreshedCalls.push(2);
      },
    }
  );
  expect(installedCalls).toEqual(['ui-ux-pro-max-cli@2.5.0']);
  expect(refreshedCalls).toHaveLength(1);
});
