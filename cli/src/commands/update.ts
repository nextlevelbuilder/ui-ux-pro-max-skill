import { execFileSync } from 'node:child_process';
import { existsSync, realpathSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import chalk from 'chalk';
import ora from 'ora';
import { getLatestRelease } from '../utils/github.js';
import { logger } from '../utils/logger.js';
import { findInstalledPlatforms } from '../utils/template.js';
import { initCommand } from './init.js';
import type { AIType } from '../types/index.js';

const __dirname = dirname(fileURLToPath(import.meta.url));
const CLI_PACKAGE_NAME = 'ui-ux-pro-max-cli';

interface UpdateOptions {
  ai?: AIType;
  global?: boolean;
  token?: string;
}

async function getPackageVersion(): Promise<string> {
  const packageCandidates = [
    // Bun bundle or root: dist/index.js -> ../package.json
    join(__dirname, '..', 'package.json'),
    // TypeScript fallback: dist/commands/update.js -> ../../package.json
    join(__dirname, '..', '..', 'package.json'),
  ];
  const packagePath = packageCandidates.find(path => existsSync(path)) ?? packageCandidates[0];
  const pkg = JSON.parse(await readFile(packagePath, 'utf-8')) as { version: string };
  return pkg.version;
}

function normalizeTagVersion(tagName: string): string {
  return tagName.replace(/^v/i, '');
}

const SEMVER_RE =
  /^(?<major>0|[1-9]\d*)\.(?<minor>0|[1-9]\d*)\.(?<patch>0|[1-9]\d*)(?:-(?<prerelease>[0-9A-Za-z.-]+))?(?:\+(?<build>[0-9A-Za-z.-]+))?$/;

function parseSemver(version: string) {
  const parts = SEMVER_RE.exec(version)?.groups;
  if (!parts) return undefined;
  // Only numeric prerelease identifiers forbid leading zeros (SemVer 2.0 §§9–10).
  if (parts.prerelease?.split('.').some(id => !id || /^0\d+$/.test(id))) return undefined;
  if (parts.build?.split('.').includes('')) return undefined;
  return parts;
}

export function isValidSemver(version: string): boolean {
  return parseSemver(version) !== undefined;
}

// Valid numeric identifiers have no leading zeros. Compare digits without losing precision.
function compareNumericIdentifiers(a: string, b: string): number {
  if (a.length !== b.length) return a.length < b.length ? -1 : 1;
  if (a === b) return 0;
  return a < b ? -1 : 1;
}

/**
 * Compare two SemVer strings (`> 0` if `a > b`, `< 0` if `a < b`, `0` if equal).
 */
export function compareSemver(a: string, b: string): number {
  const matchA = parseSemver(a);
  const matchB = parseSemver(b);
  if (!matchA || !matchB) {
    throw new Error(`Invalid SemVer comparison: "${a}" vs "${b}"`);
  }

  for (const key of ['major', 'minor', 'patch'] as const) {
    const diff = compareNumericIdentifiers(matchA[key], matchB[key]);
    if (diff !== 0) return diff;
  }

  const preA = matchA.prerelease;
  const preB = matchB.prerelease;
  if (!preA && !preB) return 0;
  if (!preA) return 1;
  if (!preB) return -1;

  const idsA = preA.split('.');
  const idsB = preB.split('.');
  const len = Math.max(idsA.length, idsB.length);
  for (let i = 0; i < len; i++) {
    const partA = idsA[i];
    const partB = idsB[i];
    if (partA === undefined) return -1;
    if (partB === undefined) return 1;
    const isNumA = /^\d+$/.test(partA);
    const isNumB = /^\d+$/.test(partB);
    if (isNumA && isNumB) {
      const numDiff = compareNumericIdentifiers(partA, partB);
      if (numDiff !== 0) return numDiff;
    } else if (isNumA !== isNumB) {
      return isNumA ? -1 : 1;
    } else if (partA !== partB) {
      return partA < partB ? -1 : 1;
    }
  }
  return 0;
}

/**
 * Refresh the skill files for `--ai`, or for every assistant that has them.
 */
async function refreshInstalledSkills(options: UpdateOptions): Promise<void> {
  const cwd = process.cwd();
  const home = homedir();
  // Skills in the home directory are global installs: refreshing them as local
  // ones would drop the `~/` from their script paths. HOME may be a symlink.
  const inHome = existsSync(home) && realpathSync(cwd) === realpathSync(home);
  const isGlobal = options.global || (!options.ai && inHome);
  const aiTypes = options.ai
    ? [options.ai]
    : ((await findInstalledPlatforms(cwd, isGlobal)) as AIType[]);

  if (aiTypes.length === 0) {
    logger.warn(`No installed skill files found in ${isGlobal ? '~/ (global)' : cwd}.`);
    logger.info(`Install them with: ${chalk.cyan(`uipro init --ai <platform>${isGlobal ? ' --global' : ''}`)}`);
    return;
  }

  for (const ai of aiTypes) {
    await initCommand(
      { ai, force: true, global: isGlobal, token: options.token },
      // Keep refreshing the other assistants when one fails.
      { exit: code => { process.exitCode = code; } }
    );
  }
}

export interface UpdateDependencies {
  getLatestRelease?: typeof getLatestRelease;
  getPackageVersion?: () => Promise<string>;
  runNpmInstall?: (packageSpec: string) => void;
  refreshSkills?: (options: UpdateOptions) => Promise<void>;
}

export async function updateCommand(
  options: UpdateOptions,
  deps: UpdateDependencies = {}
): Promise<void> {
  logger.title('UI/UX Pro Max Updater');

  const spinner = ora('Checking for updates...').start();
  const fetchLatest = deps.getLatestRelease ?? getLatestRelease;
  const readInstalledVersion = deps.getPackageVersion ?? getPackageVersion;
  const runNpm =
    deps.runNpmInstall ??
    ((packageSpec: string) => {
      const isWindows = process.platform === 'win32';
      // execFileSync with an explicit args array — no shell string to expand.
      // On Windows npm is npm.cmd, which Node only spawns via a shell.
      execFileSync(
        isWindows ? 'npm.cmd' : 'npm',
        ['install', '-g', packageSpec],
        { stdio: 'inherit', shell: isWindows }
      );
    });
  const refreshSkills = deps.refreshSkills ?? refreshInstalledSkills;

  try {
    const release = await fetchLatest(options.token);
    const currentVersion = await readInstalledVersion();
    const latestVersion = normalizeTagVersion(release.tag_name);
    spinner.succeed(`Latest version: ${chalk.cyan(release.tag_name)}`);

    const aiFlag = options.ai ? ` --ai ${options.ai}` : ' --ai <platform>';
    const globalFlag = options.global ? ' --global' : '';

    if (!isValidSemver(latestVersion) || !isValidSemver(currentVersion)) {
      console.log();
      logger.warn(`Installed CLI is ${chalk.cyan(currentVersion)}; latest release is ${chalk.cyan(release.tag_name)}.`);
      logger.info(`Update the CLI package: ${chalk.cyan(`npm install -g ${CLI_PACKAGE_NAME}@${latestVersion}`)}`);
      logger.info(`Then rerun: uipro init${aiFlag} --force${globalFlag}`);
      return;
    }

    const versionDelta = compareSemver(latestVersion, currentVersion);
    if (versionDelta > 0) {
      console.log();
      logger.info(`Updating CLI from ${chalk.cyan(currentVersion)} to ${chalk.cyan(latestVersion)}...`);
      console.log();

      try {
        runNpm(`${CLI_PACKAGE_NAME}@${latestVersion}`);
      } catch {
        console.log();
        logger.error('Automatic update failed (you may need elevated/admin permissions).');
        logger.info(`Update manually: ${chalk.cyan(`npm install -g ${CLI_PACKAGE_NAME}@${latestVersion}`)}`);
        process.exit(1);
      }

      console.log();
      logger.success(`Updated to ${chalk.cyan(latestVersion)}.`);
      logger.info(`Now rerun ${chalk.cyan(`uipro init${aiFlag} --force${globalFlag}`)} to refresh your skill files.`);
      return;
    }

    if (versionDelta < 0) {
      console.log();
      logger.info(
        `Installed CLI (${chalk.cyan(currentVersion)}) is already newer than latest release (${chalk.cyan(latestVersion)}); skipping CLI update.`
      );
    }

    console.log();
    logger.info('Refreshing installed skill files from this CLI package...');
    console.log();

    await refreshSkills(options);
  } catch (error) {
    spinner.fail('Update check failed');
    if (error instanceof Error) {
      logger.error(error.message);
    }
    process.exit(1);
  }
}
