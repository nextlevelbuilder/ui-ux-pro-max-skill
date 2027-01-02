import { expect, test } from '@playwright/test';
import { existsSync } from 'node:fs';
import { cp, mkdir, mkdtemp, readFile, readdir, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { removeSkillDir } from '../../src/commands/uninstall.js';
import {
  generatePlatformFiles,
  findInstalledPlatforms,
  planAllPlatformInstallActions,
  listBundledSubSkills,
  planPlatformInstallActions,
} from '../../src/utils/template.js';

// Windsurf and OpenCode read personal skills from a folder that is not named
// like the project one:
// https://docs.devin.ai/desktop/devin-desktop-faq#per-user-configuration-directory
// https://opencode.ai/docs/skills/
const platforms = [
  { aiType: 'windsurf', localRoot: '.windsurf', globalRoot: '.codeium/windsurf' },
  { aiType: 'opencode', localRoot: '.opencode', globalRoot: '.config/opencode' },
];

const USER_SKILL = '---\nname: design\ndescription: our own design rules\n---\n';

function scratchDir(name: string): Promise<string> {
  return mkdtemp(join(tmpdir(), `uipro-global-${name}-`));
}

/** What `uipro init --global` installed when it used the project folder name. */
async function writeOldGlobalInstall(home: string, localRoot: string): Promise<void> {
  const source = await scratchDir('source');
  await generatePlatformFiles(source, 'claude');
  await cp(join(source, '.claude', 'skills'), join(home, localRoot, 'skills'), { recursive: true });
}

function setEnv(vars: Record<string, string | undefined>): void {
  for (const [key, value] of Object.entries(vars)) {
    if (value === undefined) delete process.env[key];
    else process.env[key] = value;
  }
}

/** Run fn with os.homedir() pointing at home (HOME on POSIX, USERPROFILE on Windows). */
async function withHome<T>(home: string, fn: () => Promise<T>, xdgConfigHome?: string): Promise<T> {
  const { HOME, USERPROFILE, XDG_CONFIG_HOME } = process.env;
  setEnv({ HOME: home, USERPROFILE: home, XDG_CONFIG_HOME: xdgConfigHome });
  try {
    return await fn();
  } finally {
    setEnv({ HOME, USERPROFILE, XDG_CONFIG_HOME });
  }
}

async function expectCompleteInstall(skills: string): Promise<void> {
  for (const name of ['ui-ux-pro-max', ...(await listBundledSubSkills())]) {
    expect(existsSync(join(skills, name, 'SKILL.md')), name).toBe(true);
  }
  expect(existsSync(join(skills, 'ui-ux-pro-max', 'scripts', 'search.py'))).toBe(true);
}

for (const { aiType, localRoot, globalRoot } of platforms) {
  test(`${aiType} --global installs to ~/${globalRoot}/skills`, async () => {
    const home = await scratchDir('home');

    const folders = await withHome(home, () => generatePlatformFiles(home, aiType, true));

    expect(folders).toEqual([globalRoot]);
    await expectCompleteInstall(join(home, globalRoot, 'skills'));
    expect(existsSync(join(home, localRoot))).toBe(false);
  });

  for (const force of [false, true]) {
    test(`${aiType} --global${force ? ' --force' : ''} replaces the old ~/${localRoot}/skills copy and keeps the user's skills`, async () => {
      const home = await scratchDir('migrate');
      const oldSkills = join(home, localRoot, 'skills');
      await writeOldGlobalInstall(home, localRoot);
      await writeFile(join(oldSkills, 'design', 'SKILL.md'), USER_SKILL);
      await mkdir(join(oldSkills, 'my-skill'));

      await withHome(home, async () => {
        const plan = await planPlatformInstallActions(home, aiType, true, force);
        expect(plan).toContain(`Would remove legacy install: ${join(oldSkills, 'ui-ux-pro-max')}`);
        expect(plan).not.toContain(`Would remove legacy install: ${join(oldSkills, 'design')}`);
        await generatePlatformFiles(home, aiType, true, force);
      });

      await expectCompleteInstall(join(home, globalRoot, 'skills'));
      expect((await readdir(oldSkills)).sort()).toEqual(['design', 'my-skill']);
      expect(await readFile(join(oldSkills, 'design', 'SKILL.md'), 'utf-8')).toBe(USER_SKILL);
    });
  }

  // Users who found the right folder themselves may have linked the two.
  for (const [from, to] of [
    [`${localRoot}/skills`, `${globalRoot}/skills`],
    [`${globalRoot}/skills`, `${localRoot}/skills`],
  ]) {
    test(`${aiType} --global --force keeps the install when ~/${from} links to ~/${to}`, async () => {
      const home = await scratchDir('linked');
      await mkdir(join(home, to), { recursive: true });
      await mkdir(join(home, from, '..'), { recursive: true });
      await symlink(join(home, to), join(home, from), 'junction');

      await withHome(home, async () => {
        await generatePlatformFiles(home, aiType, true);
        const plan = await planPlatformInstallActions(home, aiType, true, true);
        expect(plan.filter(action => action.startsWith('Would remove'))).toEqual([]);
        await generatePlatformFiles(home, aiType, true, true);
      });

      await expectCompleteInstall(join(home, globalRoot, 'skills'));
    });
  }

  for (const linked of ['skills', 'skills/ui-ux-pro-max']) {
    test(`${aiType} --global keeps another assistant's copy behind a ~/${localRoot}/${linked} link`, async () => {
      const home = await scratchDir('shared');
      await mkdir(join(home, localRoot, linked, '..'), { recursive: true });

      await withHome(home, async () => {
        await generatePlatformFiles(home, 'claude', true);
        await symlink(join(home, '.claude', linked), join(home, localRoot, linked), 'junction');
        await generatePlatformFiles(home, aiType, true);
      });

      await expectCompleteInstall(join(home, globalRoot, 'skills'));
      await expectCompleteInstall(join(home, '.claude', 'skills'));
    });
  }

  test(`${aiType} local install stays in ${localRoot}/skills, also with --force`, async () => {
    const project = await scratchDir('project');

    expect(await generatePlatformFiles(project, aiType)).toEqual([localRoot]);
    const plan = await planPlatformInstallActions(project, aiType, false, true);
    expect(plan.filter(action => action.startsWith('Would remove'))).toEqual([]);
    expect(await generatePlatformFiles(project, aiType, false, true)).toEqual([localRoot]);

    await expectCompleteInstall(join(project, localRoot, 'skills'));
    expect(await readdir(project)).toEqual([localRoot]);
  });

  test(`${aiType} global uninstall removes the current and the old copy`, async () => {
    const home = await scratchDir('uninstall');
    await withHome(home, () => generatePlatformFiles(home, aiType, true));
    await writeOldGlobalInstall(home, localRoot);
    await writeFile(join(home, localRoot, 'skills', 'design', 'SKILL.md'), USER_SKILL);

    await withHome(home, () => removeSkillDir(home, aiType as 'windsurf' | 'opencode', true));

    expect(await readdir(join(home, globalRoot, 'skills'))).toEqual([]);
    expect(await readdir(join(home, localRoot, 'skills'))).toEqual(['design']);
  });
}

// OpenCode reads $XDG_CONFIG_HOME/opencode, so ~/.config/opencode only works
// when the variable is unset or names the default folder.
test('opencode --global stays in ~/.opencode/skills when XDG_CONFIG_HOME points elsewhere', async () => {
  const home = await scratchDir('xdg');
  await writeOldGlobalInstall(home, '.opencode');

  const folders = await withHome(
    home,
    () => generatePlatformFiles(home, 'opencode', true, true),
    join(home, 'settings')
  );

  expect(folders).toEqual(['.opencode']);
  await expectCompleteInstall(join(home, '.opencode', 'skills'));
  expect(await readFile(join(home, '.opencode/skills/ui-ux-pro-max/SKILL.md'), 'utf-8')).toContain(
    '~/.opencode/skills/ui-ux-pro-max/scripts/search.py'
  );
  expect(await readdir(home)).toEqual(['.opencode']);
});

test('opencode --global uses ~/.config/opencode/skills when XDG_CONFIG_HOME names ~/.config', async () => {
  const home = await scratchDir('xdg-default');

  const folders = await withHome(
    home,
    () => generatePlatformFiles(home, 'opencode', true),
    `${join(home, '.config')}/`
  );

  expect(folders).toEqual(['.config/opencode']);
});

test('Rovo CLI installs and refreshes personal skills without touching Rovo Dev', async () => {
  const home = await scratchDir('rovo');
  const project = await scratchDir('project');
  const skills = join(home, '.rovo', 'skills');
  const legacy = join(home, '.rovodev', 'skills', 'ui-ux-pro-max', 'SKILL.md');
  await mkdir(join(home, '.rovodev', 'skills', 'ui-ux-pro-max'), { recursive: true });
  await writeFile(legacy, USER_SKILL);

  await withHome(home, async () => {
    expect((await planAllPlatformInstallActions(project)).has('rovo')).toBe(false);
    expect((await planAllPlatformInstallActions(project, true)).has('rovo')).toBe(true);
    expect(existsSync(skills)).toBe(false);
    await generatePlatformFiles(project, 'rovo', true);
    await expectCompleteInstall(skills);
    const guide = join(skills, 'ui-ux-pro-max', 'SKILL.md');
    expect(await readFile(guide, 'utf8')).toContain('~/.rovo/skills/ui-ux-pro-max/scripts/search.py');
    expect(await findInstalledPlatforms(project, true)).toContain('rovo');
    expect(await findInstalledPlatforms(home)).not.toContain('rovo');
    await writeFile(guide, 'outdated');
    await generatePlatformFiles(project, 'rovo', true, true);
    expect(await readFile(guide, 'utf8')).toContain('name: ui-ux-pro-max');
    await removeSkillDir(home, 'rovo', true);
    expect(existsSync(guide)).toBe(false);
    expect(await readFile(legacy, 'utf8')).toBe(USER_SKILL);
    expect(existsSync(join(project, '.rovo'))).toBe(false);
  });
});
