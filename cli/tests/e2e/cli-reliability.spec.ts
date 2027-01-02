import { expect, test } from '@playwright/test';
import { chmod, mkdir, mkdtemp, access, readFile, readdir, rm, symlink, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import prompts from 'prompts';
import { initCommand } from '../../src/commands/init.js';
import { compareSemver, isValidSemver, updateCommand } from '../../src/commands/update.js';
import { generateAllPlatformFiles, generatePlatformFiles } from '../../src/utils/template.js';
import { downloadRelease, getLatestRelease, isGitHubAuthHost } from '../../src/utils/github.js';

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

test('downloadRelease does not send the GitHub token to non-GitHub hosts', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-dl-token-'));
  let receivedAuth: string | undefined;
  const server = createServer((req, res) => {
    receivedAuth = req.headers['authorization'];
    res.writeHead(200, { 'Content-Type': 'application/octet-stream' });
    res.end('zip-bytes');
  });
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve));
  const address = server.address() as import('node:net').AddressInfo;

  try {
    await downloadRelease(
      `http://127.0.0.1:${address.port}/release.zip`,
      join(scratch, 'release.zip'),
      'ghp_secret_token'
    );
    expect(receivedAuth).toBeUndefined();
    expect(await readFile(join(scratch, 'release.zip'), 'utf-8')).toBe('zip-bytes');
  } finally {
    await new Promise<void>(resolve => server.close(() => resolve()));
    await rm(scratch, { recursive: true, force: true });
  }
});

test('isGitHubAuthHost only accepts GitHub-owned hosts', () => {
  expect(isGitHubAuthHost('https://api.github.com/repos/a/b/releases/latest')).toBe(true);
  expect(isGitHubAuthHost('https://github.com/a/b/archive/refs/tags/v1.zip')).toBe(true);
  expect(isGitHubAuthHost('https://release-assets.githubusercontent.com/asset.zip')).toBe(true);
  expect(isGitHubAuthHost('https://github.com.evil.example/asset.zip')).toBe(false);
  expect(isGitHubAuthHost('https://objects.githubusercontent.com.evil.example/asset.zip')).toBe(false);
  expect(isGitHubAuthHost('http://127.0.0.1:8080/asset.zip')).toBe(false);
  expect(isGitHubAuthHost('not-a-url')).toBe(false);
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

test.describe('updateCommand without --ai', () => {
  const skillFile = (root: string) => join(root, 'skills', 'ui-ux-pro-max', 'SKILL.md');
  const savedCwd = process.cwd();
  const savedHome = { HOME: process.env.HOME, USERPROFILE: process.env.USERPROFILE };
  let project: string;
  let home: string;

  test.beforeEach(async () => {
    project = await mkdtemp(join(tmpdir(), 'uipro-update-project-'));
    home = await mkdtemp(join(tmpdir(), 'uipro-update-home-'));
    process.env.HOME = home;
    process.env.USERPROFILE = home;
    process.chdir(project);
    // If update asks which assistant to install for, answer with "All AI assistants".
    prompts.override({ aiType: 'all' });
  });

  test.afterEach(async () => {
    prompts.override({});
    process.chdir(savedCwd);
    for (const [key, value] of Object.entries(savedHome)) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
    await rm(project, { recursive: true, force: true });
    await rm(`${home}-link`, { force: true });
    await rm(home, { recursive: true, force: true });
  });

  async function installOutdated(aiType: string, file: string, isGlobal = false): Promise<string> {
    await generatePlatformFiles(project, aiType, isGlobal);
    const current = await readFile(file, 'utf-8');
    await writeFile(file, 'outdated');
    return current;
  }

  async function refresh(options: Parameters<typeof updateCommand>[0] = {}): Promise<void> {
    await updateCommand(options, {
      getPackageVersion: async () => '2.5.0',
      getLatestRelease: async () => ({
        tag_name: 'v2.5.0',
        name: '2.5.0',
        published_at: '',
        html_url: '',
        assets: [],
      }),
    });
  }

  test('refreshes every installed assistant and installs no other', async () => {
    const claude = await installOutdated('claude', skillFile('.claude'));
    const windsurf = await installOutdated('windsurf', skillFile('.windsurf'));
    await mkdir('.cursor');

    await refresh();

    expect(await readFile(skillFile('.claude'), 'utf-8')).toBe(claude);
    expect(await readFile(skillFile('.windsurf'), 'utf-8')).toBe(windsurf);
    expect((await readdir('.')).sort()).toEqual(['.claude', '.cursor', '.windsurf']);
    expect(await readdir('.cursor')).toEqual([]);
  });

  test('installs nothing when no assistant has the skill', async () => {
    await mkdir('.claude');
    await mkdir('.cursor');

    await refresh();

    expect((await readdir('.')).sort()).toEqual(['.claude', '.cursor']);
    expect(await readdir('.claude')).toEqual([]);
  });

  test('keeps the Quick Reference of a Codex install in the shared .agents folder', async () => {
    const codex = await installOutdated('codex', skillFile('.agents'));

    await refresh();

    expect(codex).toContain('## Quick Reference');
    expect(await readFile(skillFile('.agents'), 'utf-8')).toBe(codex);
    expect(await readdir('.')).toEqual(['.agents']);
  });

  test('moves a Copilot prompt-file install to the current layout', async () => {
    const promptFile = join('.github', 'prompts', 'ui-ux-pro-max.prompt.md');
    await mkdir(join('.github', 'prompts'), { recursive: true });
    await writeFile(promptFile, 'outdated');

    await refresh();

    expect(await pathExists(promptFile)).toBe(false);
    expect(await pathExists(skillFile('.github'))).toBe(true);
    expect(await readdir('.')).toEqual(['.github']);
  });

  for (const where of ['--global in a project', 'the home directory', 'a symlinked home directory']) {
    test(`refreshes global installs as global from ${where}`, async () => {
      const globalSkill = skillFile(join(home, '.claude'));
      const claude = await installOutdated('claude', globalSkill, true);
      if (where === 'a symlinked home directory') {
        await symlink(home, `${home}-link`, 'junction');
        process.env.HOME = process.env.USERPROFILE = `${home}-link`;
      }
      const isGlobal = where === '--global in a project';
      if (!isGlobal) process.chdir(home);

      await refresh({ global: isGlobal });

      expect(claude).toContain('~/.claude/skills/ui-ux-pro-max/scripts/search.py');
      expect(await readFile(globalSkill, 'utf-8')).toBe(claude);
      expect(await readdir(home)).toEqual(['.claude']);
      expect(await readdir(project)).toEqual([]);
    });
  }

  test('refreshes the other assistants and exits non-zero when one fails', async () => {
    await installOutdated('claude', skillFile('.claude'));
    const windsurf = await installOutdated('windsurf', skillFile('.windsurf'));
    const claudeStacks = join('.claude', 'skills', 'ui-ux-pro-max', 'data', 'stacks');
    await rm(claudeStacks, { recursive: true });
    await writeFile(claudeStacks, 'not-a-directory');

    try {
      await refresh();
      expect(process.exitCode).toBe(1);
    } finally {
      process.exitCode = undefined;
    }

    expect(await readFile(skillFile('.windsurf'), 'utf-8')).toBe(windsurf);
  });

  test('--ai still installs an assistant that does not have the skill', async () => {
    await installOutdated('claude', skillFile('.claude'));

    await refresh({ ai: 'cursor' });

    expect(await pathExists(skillFile('.cursor'))).toBe(true);
    expect(await readFile(skillFile('.claude'), 'utf-8')).toBe('outdated');
  });
});
