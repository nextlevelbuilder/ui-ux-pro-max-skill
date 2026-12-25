import { rm, stat } from 'node:fs/promises';
import { join, dirname } from 'node:path';
import { homedir } from 'node:os';
import chalk from 'chalk';
import ora from 'ora';
import prompts from 'prompts';
import type { AIType, ConcreteAIType } from '../types/index.js';
import { AI_TYPES, AI_FOLDERS } from '../types/index.js';
import { detectAIType, getAITypeDescription } from '../utils/detect.js';
import {
  findLegacyInstallPaths,
  isBundledSubSkill,
  listBundledSubSkills,
  loadPlatformConfig,
  platformRoot,
} from '../utils/template.js';
import { logger } from '../utils/logger.js';

interface UninstallOptions {
  ai?: AIType;
  global?: boolean;
  yes?: boolean; // Remove without asking for confirmation
  dryRun?: boolean; // List what would be removed without removing it
}

export interface UninstallDependencies {
  cwd?: string;
  exit?: (code: number) => void;
}

/**
 * List the installed skill files and folders of a given AI type, relative to
 * baseDir. Shared by the real uninstall and `--dry-run` so they cannot disagree.
 */
export async function findSkillPaths(
  baseDir: string,
  aiType: ConcreteAIType,
  isGlobal = false
): Promise<string[]> {
  const found: string[] = [];

  // The orchestrator plus the bundled sibling sub-skills installed by init.
  const skillNames = ['ui-ux-pro-max', ...(await listBundledSubSkills())];

  // Parent directories to clean. Derive the real install location from the
  // platform config's skillPath and root (same source the installer uses), so
  // non-`skills/` platforms (kiro's `.kiro/steering/`) and global roots
  // (copilot's `~/.copilot/`) are handled. Also clean the legacy
  // `<folder>/skills/` layout (incl. `.shared/`) so older installs are removed.
  const parents = new Set<string>();
  // Standalone skill files to remove (platforms with a dataPath keep the
  // rendered skill file apart from the data directory — e.g. amazonq's
  // `.amazonq/rules/ui-ux-pro-max.md`).
  const skillFiles = new Set<string>();
  try {
    const config = await loadPlatformConfig(aiType);
    const { folderStructure } = config;
    const root = platformRoot(config, isGlobal);
    if (folderStructure.dataPath) {
      skillFiles.add(join(root, folderStructure.skillPath, folderStructure.filename));
      parents.add(join(root, dirname(folderStructure.dataPath)));
    } else {
      parents.add(join(root, dirname(folderStructure.skillPath)));
    }
  } catch {
    // No platform config — fall back to the legacy folders below.
  }
  for (const folder of AI_FOLDERS[aiType]) {
    parents.add(join(folder, 'skills'));
  }

  for (const skillFile of skillFiles) {
    const filePath = join(baseDir, skillFile);
    try {
      await stat(filePath);
      found.push(skillFile.replaceAll('\\', '/'));
    } catch (err: unknown) {
      // Skip non-existent files; re-throw permission or other errors
      if ((err as NodeJS.ErrnoException).code !== 'ENOENT') throw err;
    }
  }

  for (const parent of parents) {
    for (const name of skillNames) {
      const skillDir = join(baseDir, parent, name);
      try {
        await stat(skillDir);
        if (name !== 'ui-ux-pro-max' && !(await isBundledSubSkill(skillDir))) continue;
        found.push(`${parent.replaceAll('\\', '/')}/${name}`);
      } catch (err: unknown) {
        // Skip non-existent dirs; re-throw permission or other errors
        if ((err as NodeJS.ErrnoException).code !== 'ENOENT') throw err;
      }
    }
  }

  // An install from an earlier layout (copilot's `.github/prompts/`).
  found.push(...(await findLegacyInstallPaths(baseDir, aiType)));

  return [...new Set(found)];
}

/**
 * Remove skill directory for a given AI type
 */
export async function removeSkillDir(
  baseDir: string,
  aiType: ConcreteAIType,
  isGlobal = false
): Promise<string[]> {
  const paths = await findSkillPaths(baseDir, aiType, isGlobal);
  for (const path of paths) {
    await rm(join(baseDir, path), { recursive: true, force: true });
  }
  return paths;
}

/**
 * Ask a question, and fail when nobody can answer it. Without a terminal and
 * with nothing piped in, prompts never settles: Node would run out of work and
 * exit 0, so a script would believe the skill was removed.
 */
export async function ask<T extends string>(
  question: prompts.PromptObject<T>,
  exit: (code: number) => void = code => process.exit(code)
): Promise<prompts.Answers<T>> {
  const onUnanswered = () => {
    console.log();
    logger.error('Nothing was removed: no answer was given. Use --ai <type> --yes to remove without asking.');
    exit(1);
  };
  process.once('beforeExit', onUnanswered);
  try {
    return await prompts(question);
  } finally {
    process.off('beforeExit', onUnanswered);
  }
}

export async function uninstallCommand(
  options: UninstallOptions,
  deps: UninstallDependencies = {}
): Promise<void> {
  logger.title('UI/UX Pro Max Uninstaller');

  const cwd = deps.cwd ?? process.cwd();
  const exit = deps.exit ?? ((code: number) => process.exit(code));
  const isGlobal = !!options.global;
  const baseDir = isGlobal ? homedir() : cwd;
  const locationLabel = isGlobal ? '~/ (global)' : cwd;

  let aiType = options.ai;
  const { detected: initialDetected } = detectAIType(baseDir);

  // Auto-detect or prompt for AI type
  if (!aiType) {
    const detected = initialDetected;

    if (detected.length === 0) {
      logger.warn('No installed AI skill directories detected.');
      return;
    }

    logger.info(`Detected installations: ${detected.map(t => chalk.cyan(t)).join(', ')}`);

    if (options.dryRun) {
      aiType = 'all';
    } else if (options.yes) {
      // Never guess what to delete when nobody is asked.
      logger.error('Choose what to remove with --ai <type>, or --ai all for every detected assistant.');
      exit(1);
      return;
    } else {
      const choices = [
        ...detected.map(type => ({
          title: getAITypeDescription(type),
          value: type,
        })),
        { title: 'All detected', value: 'all' as AIType },
      ];

      const response = await ask({
        type: 'select',
        name: 'aiType',
        message: 'Select which AI skill to uninstall:',
        choices,
      }, exit);

      if (!response.aiType) {
        logger.warn('Uninstall cancelled');
        return;
      }

      aiType = response.aiType as AIType;
    }
  }

  // Dry run: list what would be removed, remove nothing, exit 0
  if (options.dryRun) {
    const types = aiType === 'all' ? initialDetected : [aiType];
    const planned = new Set<string>();
    for (const type of types) {
      for (const path of await findSkillPaths(baseDir, type, isGlobal)) planned.add(path);
    }

    if (planned.size === 0) {
      logger.warn('No skill files found to remove');
      return;
    }

    logger.info(`Would remove from ${locationLabel} (nothing will be deleted):`);
    planned.forEach(path => console.log(`  ${chalk.cyan('·')} ${path}`));
    console.log();
    logger.success('Dry run complete — no files were removed.');
    return;
  }

  // Confirm before removing
  if (!options.yes) {
    const { confirmed } = await ask({
      type: 'confirm',
      name: 'confirmed',
      message: `Remove UI/UX Pro Max skill for ${chalk.cyan(getAITypeDescription(aiType))} from ${locationLabel}?`,
      initial: false,
    }, exit);

    if (!confirmed) {
      logger.warn('Uninstall cancelled');
      return;
    }
  }

  const spinner = ora('Removing skill files...').start();

  try {
    const allRemoved: string[] = [];

    if (aiType === 'all') {
      // Remove for all detected platforms
      for (const type of initialDetected) {
        const removed = await removeSkillDir(baseDir, type, isGlobal);
        allRemoved.push(...removed);
      }
    } else {
      const removed = await removeSkillDir(baseDir, aiType, isGlobal);
      allRemoved.push(...removed);
    }

    if (allRemoved.length === 0) {
      spinner.warn('No skill files found to remove');
      return;
    }

    spinner.succeed('Skill files removed!');

    console.log();
    logger.info('Removed:');
    allRemoved.forEach(folder => {
      console.log(`  ${chalk.red('-')} ${folder}`);
    });

    console.log();
    logger.success('UI/UX Pro Max uninstalled successfully!');
    console.log();
  } catch (error) {
    spinner.fail('Uninstall failed');
    if (error instanceof Error) {
      logger.error(error.message);
    }
    exit(1);
  }
}
