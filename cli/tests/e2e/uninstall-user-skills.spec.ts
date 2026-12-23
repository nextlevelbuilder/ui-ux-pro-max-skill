import { expect, test } from '@playwright/test';
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { removeSkillDir } from '../../src/commands/uninstall.js';
import { detectAIType } from '../../src/utils/detect.js';
import { generatePlatformFiles, listBundledSubSkills } from '../../src/utils/template.js';

// init keeps a user's own folder that shares a bundled sub-skill name, so
// uninstall must not delete it either.

const USER_SKILL = '---\nname: slides\ndescription: my own slides skill\n---\n';
const BUNDLED_SKILL = '---\nname: design\nauthor: claudekit\n---\n';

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

test('uninstall removes a legacy .agent Antigravity install while keeping user skills', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-uninstall-antigravity-'));
  try {
    const legacySkills = join(scratch, '.agent', 'skills');
    await mkdir(join(legacySkills, 'ui-ux-pro-max'), { recursive: true });
    await writeFile(join(legacySkills, 'ui-ux-pro-max', 'SKILL.md'), '# orchestrator\n');
    await mkdir(join(legacySkills, 'design'), { recursive: true });
    await writeFile(join(legacySkills, 'design', 'SKILL.md'), BUNDLED_SKILL);
    await mkdir(join(legacySkills, 'slides'), { recursive: true });
    await writeFile(join(legacySkills, 'slides', 'SKILL.md'), USER_SKILL);

    expect(detectAIType(scratch)).toEqual({ detected: ['antigravity'], suggested: 'antigravity' });

    const removed = await removeSkillDir(scratch, 'antigravity');

    expect(removed).toContain('.agent/skills/ui-ux-pro-max');
    expect(removed).toContain('.agent/skills/design');
    expect(removed).not.toContain('.agent/skills/slides');
    expect(existsSync(join(legacySkills, 'ui-ux-pro-max'))).toBe(false);
    expect(existsSync(join(legacySkills, 'design'))).toBe(false);
    expect(await readFile(join(legacySkills, 'slides', 'SKILL.md'), 'utf-8')).toBe(USER_SKILL);
  } finally {
    await rm(scratch, { recursive: true, force: true });
  }
});
