import { expect, test } from '@playwright/test';
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { doctorCommand, type DoctorReport } from '../../src/commands/doctor.js';
import { generatePlatformFiles } from '../../src/utils/template.js';

const __dirname = dirname(fileURLToPath(import.meta.url));
const CLI = join(__dirname, '../../dist/index.js');

async function scratchDir(prefix: string): Promise<string> {
  return mkdtemp(join(tmpdir(), `uipro-doctor-${prefix}-`));
}

async function runDoctor(
  options: Parameters<typeof doctorCommand>[0],
  deps: { cwd?: string; homedir?: string } = {}
): Promise<{ exitStatus: number; output: string; report: DoctorReport }> {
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
    const report = await doctorCommand(options, {
      cwd: deps.cwd,
      homedir: deps.homedir,
      exit: code => {
        exitStatus = code;
      },
    });
    return { exitStatus, output: logs.join('\n'), report };
  } finally {
    console.log = origLog;
    console.error = origError;
  }
}

function parseJsonOutput(output: string): DoctorReport {
  const start = output.indexOf('{');
  const end = output.lastIndexOf('}');
  expect(start).toBeGreaterThanOrEqual(0);
  expect(end).toBeGreaterThan(start);
  return JSON.parse(output.slice(start, end + 1)) as DoctorReport;
}

test('healthy installed project passes human output and --json schema', async () => {
  const scratch = await scratchDir('healthy-');
  try {
    await generatePlatformFiles(scratch, 'claude');

    const human = await runDoctor({}, { cwd: scratch });
    expect(human.exitStatus).toBe(0);
    expect(human.report.ok).toBe(true);
    expect(human.report.summary.fail).toBe(0);
    expect(human.output).toMatch(/PASS/);
    expect(human.output).toMatch(/claude/i);
    expect(human.output).toMatch(/Python /);
    expect(human.output).toMatch(/search\.py/i);
    expect(human.output).toMatch(/All checks passed/i);

    const jsonRun = await runDoctor({ json: true }, { cwd: scratch });
    expect(jsonRun.exitStatus).toBe(0);
    const payload = parseJsonOutput(jsonRun.output);
    expect(payload.ok).toBe(true);
    expect(payload.global).toBe(false);
    expect(payload.baseDir).toBe(scratch);
    expect(payload.targets).toEqual(['claude']);
    expect(payload.summary.fail).toBe(0);
    expect(payload.summary.pass).toBeGreaterThan(0);
    expect(payload.checks.every(check => ['pass', 'warn', 'fail'].includes(check.status))).toBe(
      true
    );
    expect(payload.checks.some(check => check.id === 'install:claude' && check.status === 'pass')).toBe(
      true
    );
    expect(payload.checks.some(check => check.id === 'python' && check.status === 'pass')).toBe(true);
    expect(payload.checks.some(check => check.id.startsWith('search:') && check.status === 'pass')).toBe(
      true
    );
    expect(jsonRun.output).not.toMatch(/\u001b\[/);
    expect(jsonRun.output).not.toMatch(/PASS|WARN|FAIL/);
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

test('missing scripts/search.py fails and reports the missing file', async () => {
  const scratch = await scratchDir('missing-search-');
  try {
    await generatePlatformFiles(scratch, 'claude');
    await rm(join(scratch, '.claude', 'skills', 'ui-ux-pro-max', 'scripts', 'search.py'));

    const result = await runDoctor({ json: true }, { cwd: scratch });
    expect(result.exitStatus).toBe(1);
    expect(result.report.ok).toBe(false);
    expect(result.output).toMatch(/scripts\/search\.py/);
    expect(result.report.checks.some(check => check.status === 'fail' && /search\.py/.test(check.message))).toBe(
      true
    );
    expect(result.output).toMatch(/uipro init --ai claude --force/);
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

test('missing data/styles.csv fails and reports the missing file', async () => {
  const scratch = await scratchDir('missing-csv-');
  try {
    await generatePlatformFiles(scratch, 'claude');
    await rm(join(scratch, '.claude', 'skills', 'ui-ux-pro-max', 'data', 'styles.csv'));

    const result = await runDoctor({}, { cwd: scratch });
    expect(result.exitStatus).toBe(1);
    expect(result.report.ok).toBe(false);
    expect(result.output).toMatch(/FAIL/);
    expect(result.output).toMatch(/data\/styles\.csv/);
    expect(result.output).toMatch(/uipro init --ai claude --force/);
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

test('empty directory with no install reports clearly and fails', async () => {
  const scratch = await scratchDir('empty-');
  try {
    const result = await runDoctor({}, { cwd: scratch });
    expect(result.exitStatus).toBe(1);
    expect(result.report.ok).toBe(false);
    expect(result.output).toMatch(/No UI\/UX Pro Max installation found/);
    expect(result.output).toMatch(/uipro init --ai <assistant>/);
    expect(result.report.targets).toEqual([]);
    expect(result.report.checks.some(check => check.id === 'install' && check.status === 'fail')).toBe(
      true
    );
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

test('invalid --ai type exits non-zero', async () => {
  const scratch = await scratchDir('invalid-ai-');
  try {
    const human = await runDoctor({ ai: 'not-a-real-assistant' }, { cwd: scratch });
    expect(human.exitStatus).toBe(1);
    expect(human.output).toMatch(/Invalid AI type: not-a-real-assistant/);
    expect(human.output).toMatch(/Valid types:/);

    const jsonRun = await runDoctor({ ai: 'not-a-real-assistant', json: true }, { cwd: scratch });
    expect(jsonRun.exitStatus).toBe(1);
    const payload = parseJsonOutput(jsonRun.output);
    expect(payload.ok).toBe(false);
    expect(payload.checks[0]?.id).toBe('ai-type');
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

test('built CLI rejects an invalid --ai type', async () => {
  test.skip(!existsSync(CLI), 'dist/index.js is missing; run npm run build');
  const scratch = await scratchDir('cli-invalid-');
  try {
    const result = spawnSync(
      process.execPath,
      [CLI, 'doctor', '--ai', 'not-a-real-assistant'],
      { cwd: scratch, encoding: 'utf-8' }
    );
    expect(result.status).toBe(1);
    expect(`${result.stdout}\n${result.stderr}`).toMatch(/Invalid AI type: not-a-real-assistant/);
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

test('--ai scopes checks to that assistant', async () => {
  const scratch = await scratchDir('scope-');
  try {
    await generatePlatformFiles(scratch, 'claude');
    await generatePlatformFiles(scratch, 'cursor');
    await rm(join(scratch, '.cursor', 'skills', 'ui-ux-pro-max', 'scripts', 'search.py'));

    const scopedPass = await runDoctor({ ai: 'claude', json: true }, { cwd: scratch });
    expect(scopedPass.exitStatus).toBe(0);
    expect(scopedPass.report.ok).toBe(true);
    expect(scopedPass.report.targets).toEqual(['claude']);
    expect(scopedPass.report.checks.some(check => check.id.startsWith('install:cursor'))).toBe(false);
    expect(scopedPass.output).not.toMatch(/install:cursor/);

    const scopedFail = await runDoctor({ ai: 'cursor', json: true }, { cwd: scratch });
    expect(scopedFail.exitStatus).toBe(1);
    expect(scopedFail.report.ok).toBe(false);
    expect(scopedFail.report.targets).toEqual(['cursor']);
    expect(scopedFail.output).toMatch(/scripts\/search\.py/);
    expect(scopedFail.report.checks.some(check => check.id === 'install:claude')).toBe(false);

    const unscoped = await runDoctor({ json: true }, { cwd: scratch });
    expect(unscoped.exitStatus).toBe(1);
    expect(unscoped.report.targets).toEqual(expect.arrayContaining(['claude', 'cursor']));
    expect(unscoped.report.checks.some(check => check.id === 'install:claude' && check.status === 'pass')).toBe(
      true
    );
    expect(unscoped.report.checks.some(check => check.id === 'install:cursor' && check.status === 'fail')).toBe(
      true
    );
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

test('stale .agent folder is a warning and does not fail a healthy .agents install', async () => {
  const scratch = await scratchDir('legacy-agent-');
  try {
    await generatePlatformFiles(scratch, 'codex');
    await mkdir(join(scratch, '.agent'), { recursive: true });
    await writeFile(join(scratch, '.agent', 'stale.txt'), 'legacy');

    const result = await runDoctor({ json: true }, { cwd: scratch });
    expect(result.exitStatus).toBe(0);
    expect(result.report.ok).toBe(true);
    expect(result.report.summary.warn).toBeGreaterThan(0);
    expect(
      result.report.checks.some(
        check => check.id === 'legacy:.agent' && check.status === 'warn' && /\.agent/.test(check.message)
      )
    ).toBe(true);
    expect(result.report.checks.some(check => check.fix?.includes('rm -rf'))).toBe(true);
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

/** Point os.homedir() at `home` (HOME on POSIX, USERPROFILE on Windows). */
async function withHome<T>(home: string, fn: () => Promise<T>): Promise<T> {
  const saved = { HOME: process.env.HOME, USERPROFILE: process.env.USERPROFILE };
  process.env.HOME = home;
  process.env.USERPROFILE = home;
  try {
    return await fn();
  } finally {
    for (const [key, value] of Object.entries(saved)) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  }
}

test('--global inspects a home-directory install', async () => {
  const home = await scratchDir('home-');
  const project = await scratchDir('project-');
  try {
    await withHome(home, () => generatePlatformFiles(project, 'claude', true));

    const result = await runDoctor({ global: true, json: true }, { cwd: project, homedir: home });
    expect(result.report.global).toBe(true);
    expect(result.report.baseDir).toBe(home);
    expect(result.exitStatus).toBe(0);
    expect(result.report.ok).toBe(true);
    expect(result.report.targets).toEqual(['claude']);
    expect(
      result.report.checks.some(check => check.id === 'install:claude' && check.status === 'pass')
    ).toBe(true);
  } finally {
    await rm(home, { recursive: true, force: true });
    await rm(project, { recursive: true, force: true });
  }
});
