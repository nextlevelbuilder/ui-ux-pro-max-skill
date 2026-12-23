import { expect, test } from '@playwright/test';
import { chmod, mkdir, mkdtemp, access, rm, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { initCommand } from '../../src/commands/init.js';
import { compareSemver, isValidSemver, updateCommand } from '../../src/commands/update.js';
import { generateAllPlatformFiles, generatePlatformFiles } from '../../src/utils/template.js';
import { downloadRelease, getLatestRelease } from '../../src/utils/github.js';

async function pathExists(p: string): Promise<boolean> {
  try {
    await access(p);
    return true;
  } catch {
    return false;
  }
}

test('generatePlatformFiles does not write SKILL.md if payload copy fails, so retry succeeds', async () => {
  test.skip(
    process.platform === 'win32' || process.getuid?.() === 0,
    'chmod 0o555 does not block writes on Windows or when running as root'
  );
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

test('downloadRelease fails fast when response body stalls after headers', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-dl-stall-'));
  const sockets = new Set<import('node:net').Socket>();
  const server = createServer((_req, res) => {
    res.writeHead(200, { 'Content-Type': 'application/octet-stream' });
    res.write('partial-zip-bytes');
    // Intentionally leave response open without calling res.end() to simulate stalled body.
  });
  server.on('connection', socket => {
    sockets.add(socket);
    socket.on('close', () => sockets.delete(socket));
  });
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve));
  const address = server.address() as import('node:net').AddressInfo;

  try {
    await expect(
      downloadRelease(
        `http://127.0.0.1:${address.port}/release.zip`,
        join(scratch, 'release.zip'),
        undefined,
        150
      )
    ).rejects.toThrow(/timed out/i);
  } finally {
    sockets.forEach(s => s.destroy());
    await new Promise<void>(resolve => server.close(() => resolve()));
    await rm(scratch, { recursive: true, force: true });
  }
});

test('initCommand --ai all exits non-zero and reports failed platform on partial failure', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-cli-all-fail-'));
  await writeFile(join(scratch, '.cursor'), 'not-a-directory');

  const logs: string[] = [];
  const origLog = console.log;
  const origError = console.error;
  console.log = (...args: unknown[]) => {
    logs.push(args.map(String).join(' '));
  };
  console.error = (...args: unknown[]) => {
    logs.push(args.map(String).join(' '));
  };

  let exitStatus = 0;
  try {
    await initCommand(
      { ai: 'all' },
      {
        cwd: scratch,
        exit: code => {
          exitStatus = code;
        },
      }
    );

    expect(exitStatus).toBe(1);
    expect(logs.join('\n')).toContain('cursor');
    expect(await pathExists(join(scratch, '.claude', 'skills', 'ui-ux-pro-max', 'SKILL.md'))).toBe(
      true
    );
  } finally {
    console.log = origLog;
    console.error = origError;
    await rm(scratch, { recursive: true, force: true });
  }
});

test('initCommand reports success only when it installed something', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-cli-skipped-'));
  const origLog = console.log;

  const runInit = async (ai: 'claude' | 'all', force = false): Promise<string> => {
    const logs: string[] = [];
    console.log = (...args: unknown[]) => {
      logs.push(args.map(String).join(' '));
    };
    try {
      await initCommand({ ai, force }, { cwd: scratch, exit: code => expect(code).toBe(0) });
    } finally {
      console.log = origLog;
    }
    return logs.join('\n');
  };

  try {
    expect(await runInit('claude')).toContain('installed successfully');

    // Everything is skipped: name the command that overwrites it instead of reporting success.
    const skipped = await runInit('claude');
    expect(skipped).toContain('uipro init --ai claude --force');
    expect(skipped).not.toContain('Installed folders:');
    expect(skipped).not.toContain('installed successfully');
    expect(skipped).not.toContain('Restart your AI coding assistant');

    expect(await runInit('claude', true)).toContain('installed successfully');

    // Only Claude Code is skipped here, so the normal summary stays.
    const partlySkipped = await runInit('all');
    expect(partlySkipped).toContain('Skipped (already exists)');
    expect(partlySkipped).toContain('.cursor');
    expect(partlySkipped).toContain('installed successfully');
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
  expect(isValidSemver('01.2.3')).toBe(false);
  expect(isValidSemver('2.5.0')).toBe(true);
  expect(() => compareSemver('01.2.3', '1.2.3')).toThrow(/Invalid SemVer/i);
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
