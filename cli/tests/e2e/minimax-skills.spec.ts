import { expect, test } from '@playwright/test';
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { detectAIType, getAITypeDescription } from '../../src/utils/detect.js';
import {
  generatePlatformFiles,
  listBundledSubSkills,
  loadPlatformConfig,
  renderSkillFile,
} from '../../src/utils/template.js';

// MiniMax Code loads user skills from ~/.minimax/skills/<name>/SKILL.md
// and project skills from .minimax/skills/<name>/SKILL.md.
// SKILL.md needs name and description frontmatter.

function scratchDir(name: string): Promise<string> {
  return mkdtemp(join(tmpdir(), `uipro-minimax-${name}-`));
}

test('minimax SKILL.md has the name and description frontmatter MiniMax Code requires', async () => {
  const config = await loadPlatformConfig('minimax');
  const content = await renderSkillFile(config);
  const frontmatter = content.match(/^---\n([\s\S]*?)\n---\n/)?.[1] ?? '';

  expect(frontmatter).toMatch(/^name: ui-ux-pro-max$/m);
  expect(frontmatter).toMatch(/^description: "UI\/UX design intelligence/m);
});

test('minimax installs the skill, its data and the sub-skills under .minimax/skills', async () => {
  const scratch = await scratchDir('install');

  await generatePlatformFiles(scratch, 'minimax');

  const skills = join(scratch, '.minimax', 'skills');
  expect(existsSync(join(skills, 'ui-ux-pro-max', 'SKILL.md'))).toBe(true);
  expect(existsSync(join(skills, 'ui-ux-pro-max', 'scripts', 'search.py'))).toBe(true);
  expect(existsSync(join(skills, 'ui-ux-pro-max', 'data'))).toBe(true);
  for (const name of await listBundledSubSkills()) {
    expect(existsSync(join(skills, name, 'SKILL.md')), name).toBe(true);
  }
});

test('a .minimax directory is detected as minimax', async () => {
  const scratch = await scratchDir('detect');
  await mkdir(join(scratch, '.minimax'));

  const { detected, suggested } = detectAIType(scratch);

  expect(detected).toEqual(['minimax']);
  expect(suggested).toBe('minimax');
  expect(getAITypeDescription('minimax')).toBe('MiniMax Code (.minimax/skills/)');
});
