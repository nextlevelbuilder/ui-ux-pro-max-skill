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

// AtomCode loads user skills from ~/.atomcode/skills/<name>/SKILL.md
// and project skills from .atomcode/skills/<name>/SKILL.md:
// https://atomcode.atomgit.com/docs/en/skills.html

function scratchDir(name: string): Promise<string> {
  return mkdtemp(join(tmpdir(), `uipro-atomcode-${name}-`));
}

test('atomcode SKILL.md has the name and description frontmatter AtomCode reads', async () => {
  const config = await loadPlatformConfig('atomcode');
  const content = await renderSkillFile(config);
  const frontmatter = content.match(/^---\n([\s\S]*?)\n---\n/)?.[1] ?? '';

  expect(frontmatter).toMatch(/^name: ui-ux-pro-max$/m);
  expect(frontmatter).toMatch(/^description: "UI\/UX design intelligence/m);
});

test('atomcode installs the skill, its data and the sub-skills under .atomcode/skills', async () => {
  const scratch = await scratchDir('install');

  await generatePlatformFiles(scratch, 'atomcode');

  const skills = join(scratch, '.atomcode', 'skills');
  expect(existsSync(join(skills, 'ui-ux-pro-max', 'SKILL.md'))).toBe(true);
  expect(existsSync(join(skills, 'ui-ux-pro-max', 'scripts', 'search.py'))).toBe(true);
  expect(existsSync(join(skills, 'ui-ux-pro-max', 'data'))).toBe(true);
  for (const name of await listBundledSubSkills()) {
    expect(existsSync(join(skills, name, 'SKILL.md')), name).toBe(true);
  }
});

test('a .atomcode directory is detected as atomcode', async () => {
  const scratch = await scratchDir('detect');
  await mkdir(join(scratch, '.atomcode'));

  const { detected, suggested } = detectAIType(scratch);

  expect(detected).toEqual(['atomcode']);
  expect(suggested).toBe('atomcode');
  expect(getAITypeDescription('atomcode')).toBe('AtomCode (.atomcode/skills/)');
});
