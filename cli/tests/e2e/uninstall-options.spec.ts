import { expect, test } from '@playwright/test';
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp, readdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { PassThrough } from 'node:stream';
import { ask, removeSkillDir, uninstallCommand } from '../../src/commands/uninstall.js';
import { generatePlatformFiles } from '../../src/utils/template.js';

let scratch: string;

test.beforeEach(async () => {
  scratch = await mkdtemp(join(tmpdir(), 'uipro-uninstall-options-'));
});

test.afterEach(async () => {
  await rm(scratch, { recursive: true, force: true });
});

/** Run a function and collect its exit code and everything it prints. */
async function capture(run: (exit: (code: number) => void) => Promise<unknown>) {
  const lines: string[] = [];
  const { log, error } = console;
  const record = (...args: unknown[]) => void lines.push(args.map(String).join(' '));
  let code = 0;
  console.log = record;
  console.error = record;
  try {
    await run(value => {
      code = value;
    });
  } finally {
    console.log = log;
    console.error = error;
  }
  return { code, output: lines.join('\n') };
}

const uninstall = (options: Parameters<typeof uninstallCommand>[0]) =>
  capture(exit => uninstallCommand(options, { cwd: scratch, exit }));

async function addUserSkill(): Promise<string> {
  const mine = join(scratch, '.claude', 'skills', 'slides');
  await mkdir(mine, { recursive: true });
  await writeFile(join(mine, 'SKILL.md'), '---\nname: slides\ndescription: mine\n---\n');
  return mine;
}

test('--dry-run lists exactly what uninstall removes, and removes nothing', async () => {
  await addUserSkill();
  await generatePlatformFiles(scratch, 'claude');
  const before = await readdir(scratch, { recursive: true });

  const { code, output } = await uninstall({ ai: 'claude', dryRun: true });

  expect(code).toBe(0);
  expect(await readdir(scratch, { recursive: true })).toEqual(before);
  const listed = output.split('\n').filter(line => line.includes('·')).map(line => line.split(' ').pop());
  expect(listed).not.toContain('.claude/skills/slides');
  expect(listed).toEqual(await removeSkillDir(scratch, 'claude'));
});

test('--dry-run without --ai covers every detected assistant without asking', async () => {
  await generatePlatformFiles(scratch, 'claude');
  await generatePlatformFiles(scratch, 'cursor');

  const { code, output } = await uninstall({ dryRun: true });

  expect(code).toBe(0);
  expect(output).toContain('.claude/skills/ui-ux-pro-max');
  expect(output).toContain('.cursor/skills/ui-ux-pro-max');
});

test('--yes removes the skill without asking and keeps a user skill', async () => {
  const mine = await addUserSkill();
  await generatePlatformFiles(scratch, 'claude');

  const { code } = await uninstall({ ai: 'claude', yes: true });

  expect(code).toBe(0);
  expect(existsSync(join(scratch, '.claude', 'skills', 'ui-ux-pro-max'))).toBe(false);
  expect(existsSync(join(mine, 'SKILL.md'))).toBe(true);
});

test('--yes without --ai fails instead of guessing what to remove', async () => {
  await generatePlatformFiles(scratch, 'claude');

  const { code, output } = await uninstall({ yes: true });

  expect(code).toBe(1);
  expect(output).toContain('--ai');
  expect(existsSync(join(scratch, '.claude', 'skills', 'ui-ux-pro-max'))).toBe(true);
});

test('a question nobody can answer ends with exit code 1', async () => {
  const stdin = new PassThrough();
  const others = process.listeners('beforeExit');

  const { code, output } = await capture(async exit => {
    const answer = ask(
      { type: 'confirm', name: 'confirmed', message: 'Remove?', stdin, stdout: new PassThrough() },
      exit
    );
    // Node raises beforeExit when it has no work left while the question waits.
    const [onUnanswered] = process.listeners('beforeExit').filter(fn => !others.includes(fn));
    onUnanswered(0);
    stdin.write('n');
    expect(await answer).toEqual({ confirmed: false });
  });

  expect(code).toBe(1);
  expect(output).toContain('--yes');
  expect(process.listeners('beforeExit')).toEqual(others);
});
