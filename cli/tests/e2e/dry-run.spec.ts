import { expect, test } from '@playwright/test';
import { mkdir, mkdtemp, readFile, readdir, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import {
  planAllPlatformInstallActions,
  planPlatformInstallActions,
  generatePlatformFiles,
  listBundledSubSkills,
} from '../../src/utils/template.js';

test('dry-run plan lists the install actions for one platform', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-dry-run-'));

  const actions = await planPlatformInstallActions(scratch, 'claude');

  const joined = actions.join('\n');
  expect(joined).toContain(
    join(scratch, '.claude', 'skills', 'ui-ux-pro-max', 'SKILL.md')
  );
  expect(joined).toContain('Would copy data + scripts:');
  expect(joined).toContain('Would copy 6 sub-skills (');
});

test('dry-run plan writes nothing to the target directory', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-dry-run-write-'));
  const before = await readdir(scratch);

  await planPlatformInstallActions(scratch, 'claude');
  await planAllPlatformInstallActions(scratch);

  expect(await readdir(scratch)).toEqual(before);
});

test('dry-run skips all install actions for an existing skill unless forced', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-dry-run-existing-'));
  const skillDir = join(scratch, '.opencode', 'skills', 'ui-ux-pro-max');
  const skillFile = join(skillDir, 'SKILL.md');
  await mkdir(skillDir, { recursive: true });
  await writeFile(skillFile, 'existing skill');

  const skipped = await planPlatformInstallActions(scratch, 'opencode');
  expect(skipped).toEqual([`Would skip (exists, use --force): ${skillFile}`]);
  const all = await planAllPlatformInstallActions(scratch);
  expect(all.get('opencode')).toEqual(skipped);
  expect(await generatePlatformFiles(scratch, 'opencode')).toEqual([]);
  expect(await readdir(skillDir)).toEqual(['SKILL.md']);
  expect(await readFile(skillFile, 'utf-8')).toBe('existing skill');

  const forced = await planPlatformInstallActions(scratch, 'opencode', false, true);
  expect(forced[0]).toBe(`Would write: ${skillFile}`);
  expect(forced).toContain(`Would copy data + scripts: ${skillDir}`);
  const subSkills = await listBundledSubSkills();
  expect(forced.some(action => action.startsWith(`Would copy ${subSkills.length} sub-skills`))).toBe(true);
  expect(await readdir(skillDir)).toEqual(['SKILL.md']);
});

for (const force of [false, true]) {
  test(`dry-run matches the sub-skills copied ${force ? 'with --force' : 'without --force'}`, async ({}, testInfo) => {
    const scratch = testInfo.outputPath('project');
    const skillsDir = join(scratch, '.opencode', 'skills');
    const brandDir = join(skillsDir, 'brand');
    const brandFile = join(brandDir, 'SKILL.md');
    // An earlier install of the bundled sub-skill: --force refreshes it.
    const existingBrand = '---\nname: brand\nmetadata:\n  author: claudekit\n---\nolder brand skill\n';
    await mkdir(brandDir, { recursive: true });
    await writeFile(brandFile, existingBrand);

    const bundledSkills = await listBundledSubSkills();
    const copiedSkills = force ? bundledSkills : bundledSkills.filter(name => name !== 'brand');
    const actions = await planPlatformInstallActions(scratch, 'opencode', false, force);
    expect(actions).toContain(
      `Would copy ${copiedSkills.length} sub-skills (${copiedSkills.join(', ')}): ${skillsDir}`
    );
    expect(await readdir(skillsDir)).toEqual(['brand']);
    expect(await readFile(brandFile, 'utf-8')).toBe(existingBrand);

    await generatePlatformFiles(scratch, 'opencode', false, force);
    for (const name of copiedSkills) {
      const bundledFile = new URL(`../../assets/skills/${name}/SKILL.md`, import.meta.url);
      const installedFile = join(skillsDir, name, 'SKILL.md');
      expect(await readFile(installedFile, 'utf-8')).toBe(await readFile(bundledFile, 'utf-8'));
    }
    if (!force) {
      expect(await readFile(brandFile, 'utf-8')).toBe(existingBrand);
    }
  });
}

test('dry-run omits the sub-skill copy action when all target directories exist', async ({}, testInfo) => {
  const scratch = testInfo.outputPath('project');
  const skillsDir = join(scratch, '.opencode', 'skills');
  const bundledSkills = await listBundledSubSkills();
  for (const name of bundledSkills) {
    await mkdir(join(skillsDir, name), { recursive: true });
  }

  const actions = await planPlatformInstallActions(scratch, 'opencode');
  const orchestratorDir = join(skillsDir, 'ui-ux-pro-max');
  expect(actions).toEqual([
    `Would write: ${join(orchestratorDir, 'SKILL.md')}`,
    `Would copy data + scripts: ${orchestratorDir}`,
  ]);
  expect((await readdir(skillsDir)).sort()).toEqual(bundledSkills);

  await generatePlatformFiles(scratch, 'opencode');
  for (const name of bundledSkills) {
    expect(await readdir(join(skillsDir, name))).toEqual([]);
  }
});

test('dry-run plan supports the zcode platform layout', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-dry-run-zcode-'));

  const actions = await planPlatformInstallActions(scratch, 'zcode');

  const joined = actions.join('\n');
  expect(joined).toContain(
    join(scratch, '.zcode', 'skills', 'ui-ux-pro-max', 'SKILL.md')
  );
  expect(joined).toContain('Would copy data + scripts:');
  expect(joined).toContain('Would copy 6 sub-skills (');
});

test('dry-run plan supports the kimi platform layout', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-dry-run-kimi-'));

  const actions = await planPlatformInstallActions(scratch, 'kimi');

  const joined = actions.join('\n');
  expect(joined).toContain(
    join(scratch, '.kimi-code', 'skills', 'ui-ux-pro-max', 'SKILL.md')
  );
  expect(joined).toContain('Would copy data + scripts:');
  expect(joined).toContain('Would copy 6 sub-skills (');
});

test('dry-run plan supports the minimax platform layout', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-dry-run-minimax-'));

  const actions = await planPlatformInstallActions(scratch, 'minimax');

  const joined = actions.join('\n');
  expect(joined).toContain(
    join(scratch, '.minimax', 'skills', 'ui-ux-pro-max', 'SKILL.md')
  );
  expect(joined).toContain('Would copy data + scripts:');
  expect(joined).toContain('Would copy 6 sub-skills (');
});

test('dry-run plan keeps amazonq data and sub-skills out of the rules folder', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-dry-run-amazonq-'));

  const actions = await planPlatformInstallActions(scratch, 'amazonq');

  expect(actions[0]).toBe(
    `Would write: ${join(scratch, '.amazonq', 'rules', 'ui-ux-pro-max.md')}`
  );
  expect(actions[1]).toBe(
    `Would copy data + scripts: ${join(scratch, '.amazonq', 'skills', 'ui-ux-pro-max')}`
  );
  expect(actions[2]).toMatch(/^Would copy 6 sub-skills \(/);
  expect(actions[2].endsWith(`: ${join(scratch, '.amazonq', 'skills')}`)).toBe(true);
});

test('dry-run plan supports the openclaw platform layout', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-dry-run-openclaw-'));

  const actions = await planPlatformInstallActions(scratch, 'openclaw');

  const joined = actions.join('\n');
  expect(joined).toContain(
    join(scratch, '.agents', 'skills', 'ui-ux-pro-max', 'SKILL.md')
  );
  expect(joined).toContain('Would copy data + scripts:');
  expect(joined).toContain('Would copy 6 sub-skills (');
});

test('dry-run plan for all platforms covers every unique layout', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-dry-run-all-'));

  const planned = await planAllPlatformInstallActions(scratch);

  expect(planned.size).toBeGreaterThan(1);
  expect(planned.get('claude')!.length).toBeGreaterThan(0);
});
