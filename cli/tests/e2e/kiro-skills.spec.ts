import { expect, test } from '@playwright/test';
import { existsSync } from 'node:fs';
import { cp, mkdir, mkdtemp, readFile, readdir, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { removeSkillDir } from '../../src/commands/uninstall.js';
import { getAITypeDescription } from '../../src/utils/detect.js';
import {
  generatePlatformFiles,
  listBundledSubSkills,
  planPlatformInstallActions,
} from '../../src/utils/template.js';

// Kiro loads skills on demand from .kiro/skills/<name>/SKILL.md, in the project
// and in the home directory: https://kiro.dev/docs/skills/
// It loads Markdown in .kiro/steering/ into every request unless the file says
// otherwise: https://kiro.dev/docs/steering/#inclusion-modes

const USER_SKILL = '---\nname: design\ndescription: our own design rules\n---\n';

function scratchDir(name: string): Promise<string> {
  return mkdtemp(join(tmpdir(), `uipro-kiro-${name}-`));
}

/** What `uipro init --ai kiro` installed before it targeted Agent Skills. */
async function writeSteeringInstall(dir: string): Promise<void> {
  const source = await scratchDir('source');
  await generatePlatformFiles(source, 'claude');
  await mkdir(join(dir, '.kiro'), { recursive: true });
  await cp(join(source, '.claude', 'skills'), join(dir, '.kiro', 'steering'), { recursive: true });
}

/** The user's own steering files, one of them in a folder named like a sub-skill. */
async function writeUserSteering(dir: string): Promise<void> {
  const steering = join(dir, '.kiro', 'steering');
  await mkdir(join(steering, 'design'), { recursive: true });
  await writeFile(join(steering, 'product.md'), '# mine\n');
  await writeFile(join(steering, 'design', 'SKILL.md'), USER_SKILL);
}

/** Run fn with os.homedir() pointing at home (HOME on POSIX, USERPROFILE on Windows). */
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

for (const isGlobal of [false, true]) {
  const scope = isGlobal ? 'global' : 'local';

  test(`kiro ${scope} install goes to .kiro/skills and adds no steering files`, async () => {
    const base = await scratchDir('install');

    await withHome(base, () => generatePlatformFiles(base, 'kiro', isGlobal));

    const skills = join(base, '.kiro', 'skills');
    for (const name of ['ui-ux-pro-max', ...(await listBundledSubSkills())]) {
      expect(existsSync(join(skills, name, 'SKILL.md')), name).toBe(true);
    }
    expect(existsSync(join(skills, 'ui-ux-pro-max', 'scripts', 'search.py'))).toBe(true);
    expect(await readdir(join(base, '.kiro'))).toEqual(['skills']);
    expect(getAITypeDescription('kiro')).toBe('Kiro (.kiro/skills/)');
  });

  for (const force of [false, true]) {
    test(`kiro ${scope} init${force ? ' --force' : ''} replaces a steering install and keeps the user's steering`, async () => {
      const base = await scratchDir('migrate');
      await writeSteeringInstall(base);
      await writeUserSteering(base);
      const steering = join(base, '.kiro', 'steering');

      await withHome(base, async () => {
        const plan = await planPlatformInstallActions(base, 'kiro', isGlobal, force);
        expect(plan).toContain(`Would remove legacy install: ${join(steering, 'ui-ux-pro-max')}`);
        expect(plan).not.toContain(`Would remove legacy install: ${join(steering, 'design')}`);
        await generatePlatformFiles(base, 'kiro', isGlobal, force);
      });

      expect(existsSync(join(base, '.kiro', 'skills', 'ui-ux-pro-max', 'SKILL.md'))).toBe(true);
      expect((await readdir(steering)).sort()).toEqual(['design', 'product.md']);
      expect(await readFile(join(steering, 'design', 'SKILL.md'), 'utf-8')).toBe(USER_SKILL);
    });
  }

  test(`kiro ${scope} uninstall removes both layouts and keeps the user's steering`, async () => {
    const base = await scratchDir('uninstall');
    await withHome(base, () => generatePlatformFiles(base, 'kiro', isGlobal));
    await writeSteeringInstall(base);
    await writeUserSteering(base);

    await removeSkillDir(base, 'kiro', isGlobal);

    expect(await readdir(join(base, '.kiro', 'skills'))).toEqual([]);
    expect((await readdir(join(base, '.kiro', 'steering'))).sort()).toEqual(['design', 'product.md']);
    expect(await readFile(join(base, '.kiro', 'steering', 'design', 'SKILL.md'), 'utf-8')).toBe(USER_SKILL);
  });
}
