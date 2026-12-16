import { expect, test } from '@playwright/test';
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { generatePlatformFiles, planPlatformInstallActions } from '../../src/utils/template.js';

// `init --force` (and `uipro update`, which always forces) refreshes the
// bundled sub-skills, but must leave a user's own folder that shares one of
// their names alone, the same way uninstall does.

const USER_SKILL = '---\nname: slides\ndescription: my own slides skill\n---\n';

test('init --force keeps a user skill that shares a bundled sub-skill name', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-force-own-'));
  const slides = join(scratch, '.claude', 'skills', 'slides');
  await mkdir(slides, { recursive: true });
  await writeFile(join(slides, 'SKILL.md'), USER_SKILL);

  try {
    await generatePlatformFiles(scratch, 'claude', false, true);

    expect(await readFile(join(slides, 'SKILL.md'), 'utf-8')).toBe(USER_SKILL);
    expect(await readdir(slides)).toEqual(['SKILL.md']);
    expect(existsSync(join(scratch, '.claude', 'skills', 'design', 'SKILL.md'))).toBe(true);
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

test('init --force still refreshes a bundled sub-skill from an earlier install', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-force-refresh-'));
  const design = join(scratch, '.claude', 'skills', 'design');

  try {
    await generatePlatformFiles(scratch, 'claude');
    const bundled = await readFile(join(design, 'SKILL.md'), 'utf-8');
    await writeFile(join(design, 'SKILL.md'), bundled.replace(/\n---\n[\s\S]*$/, '\n---\nstale body\n'));

    await generatePlatformFiles(scratch, 'claude', false, true);

    expect(await readFile(join(design, 'SKILL.md'), 'utf-8')).toBe(bundled);
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

test('init --force leaves an unrelated folder in the autoclaw skills/ dir alone', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-force-autoclaw-'));
  const design = join(scratch, 'skills', 'design');
  await mkdir(design, { recursive: true });
  await writeFile(join(design, 'notes.md'), '# mine\n');

  try {
    await generatePlatformFiles(scratch, 'autoclaw', false, true);

    expect(await readdir(design)).toEqual(['notes.md']);
    expect(existsSync(join(scratch, 'skills', 'ui-ux-pro-max', 'SKILL.md'))).toBe(true);
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});

test('init --force --dry-run does not plan to overwrite a user skill', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-force-plan-'));
  const slides = join(scratch, '.claude', 'skills', 'slides');
  await mkdir(slides, { recursive: true });
  await writeFile(join(slides, 'SKILL.md'), USER_SKILL);

  try {
    const actions = await planPlatformInstallActions(scratch, 'claude', false, true);
    const subSkills = actions.find(action => action.includes('sub-skills'));

    expect(subSkills).toBeDefined();
    expect(subSkills).not.toMatch(/\bslides\b/);
    expect(subSkills).toMatch(/\bdesign\b/);
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});
