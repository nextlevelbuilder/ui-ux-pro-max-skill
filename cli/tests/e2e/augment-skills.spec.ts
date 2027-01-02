import { expect, test } from '@playwright/test';
import { loadPlatformConfig, renderSkillFile } from '../../src/utils/template.js';

// Augment loads skills from .augment/skills/<name>/SKILL.md in the workspace
// and in the home directory. SKILL.md needs name and description frontmatter:
// https://docs.augmentcode.com/cli/skills

test('augment SKILL.md has the name and description frontmatter Augment requires', async () => {
  const config = await loadPlatformConfig('augment');
  const content = await renderSkillFile(config);
  const frontmatter = content.match(/^---\n([\s\S]*?)\n---\n/)?.[1] ?? '';

  expect(frontmatter).toMatch(/^name: ui-ux-pro-max$/m);
  expect(frontmatter).toMatch(/^description: "UI\/UX design intelligence/m);
});
