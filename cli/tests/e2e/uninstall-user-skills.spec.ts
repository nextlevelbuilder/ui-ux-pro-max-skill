import { expect, test } from '@playwright/test';
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { removeSkillDir } from '../../src/commands/uninstall.js';
import { generatePlatformFiles, listBundledSubSkills } from '../../src/utils/template.js';

// init keeps a user's own folder that shares a bundled sub-skill name, so
// uninstall must not delete it either.

const USER_SKILL = '---\nname: slides\ndescription: my own slides skill\n---\n';

test('uninstall keeps a user skill that init left in place', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-uninstall-own-'));
  const skills = join(scratch, '.claude', 'skills');
  await mkdir(join(skills, 'slides'), { recursive: true });
  await writeFile(join(skills, 'slides', 'SKILL.md'), USER_SKILL);

  await generatePlatformFiles(scratch, 'claude');
  expect(await readFile(join(skills, 'slides', 'SKILL.md'), 'utf-8')).toBe(USER_SKILL);

  const removed = await removeSkillDir(scratch, 'claude');

  expect(removed).not.toContain('.claude/skills/slides');
  expect(await readFile(join(skills, 'slides', 'SKILL.md'), 'utf-8')).toBe(USER_SKILL);
  expect(removed).toContain('.claude/skills/ui-ux-pro-max');
  for (const name of await listBundledSubSkills()) {
    if (name === 'slides') continue;
    expect(removed, name).toContain(`.claude/skills/${name}`);
    expect(existsSync(join(skills, name)), name).toBe(false);
  }
});

test('uninstall keeps an unrelated folder in the autoclaw skills/ dir', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-uninstall-autoclaw-'));
  await mkdir(join(scratch, 'skills', 'design'), { recursive: true });
  await writeFile(join(scratch, 'skills', 'design', 'notes.md'), '# mine\n');

  await generatePlatformFiles(scratch, 'autoclaw');
  const removed = await removeSkillDir(scratch, 'autoclaw');

  expect(removed).not.toContain('skills/design');
  expect(existsSync(join(scratch, 'skills', 'design', 'notes.md'))).toBe(true);
  expect(existsSync(join(scratch, 'skills', 'ui-ux-pro-max'))).toBe(false);
});
