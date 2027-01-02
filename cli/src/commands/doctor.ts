import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { stat } from 'node:fs/promises';
import { homedir } from 'node:os';
import { join, relative } from 'node:path';
import chalk from 'chalk';
import type { AIType, ConcreteAIType } from '../types/index.js';
import { AI_TYPES } from '../types/index.js';
import { detectAIType } from '../utils/detect.js';
import { logger } from '../utils/logger.js';
import {
  findLegacyInstallPaths,
  loadPlatformConfig,
  platformRoot,
  type PlatformConfig,
} from '../utils/template.js';

const REQUIRED_CSV_FILES = [
  'styles.csv',
  'colors.csv',
  'typography.csv',
  'products.csv',
  'ui-reasoning.csv',
] as const;

const SMOKE_QUERY = 'saas dashboard';
const MIN_PYTHON_MAJOR = 3;
const MIN_PYTHON_MINOR = 8;
const PYTHON_PROBE_TIMEOUT_MS = 10_000;
const SMOKE_TIMEOUT_MS = 30_000;

export type DoctorStatus = 'pass' | 'warn' | 'fail';

export interface DoctorCheck {
  id: string;
  status: DoctorStatus;
  message: string;
  fix?: string;
  path?: string;
}

export interface DoctorReport {
  ok: boolean;
  global: boolean;
  baseDir: string;
  targets: string[];
  checks: DoctorCheck[];
  summary: {
    pass: number;
    warn: number;
    fail: number;
  };
}

export interface DoctorOptions {
  ai?: string;
  global?: boolean;
  json?: boolean;
}

export interface DoctorDependencies {
  cwd?: string;
  homedir?: string;
  exit?: (code: number) => void;
}

interface InstallLayout {
  type: ConcreteAIType;
  skillDir: string;
  skillFilePath: string;
  skillFilename: string;
  dataDir: string;
  searchScript: string;
}

function exitWith(deps: DoctorDependencies, code: number): void {
  const exit =
    deps.exit ??
    ((status: number) => {
      if (status !== 0) process.exit(status);
    });
  exit(code);
}

function posixRel(from: string, to: string): string {
  const rel = relative(from, to);
  return (rel || '.').split('\\').join('/');
}

function displayPath(absPath: string, baseDir: string, isGlobal: boolean): string {
  const rel = posixRel(baseDir, absPath);
  return isGlobal ? `~/${rel}` : rel;
}

async function pathStat(path: string): Promise<{ isFile: boolean; isDirectory: boolean; size: number } | null> {
  try {
    const info = await stat(path);
    return {
      isFile: info.isFile(),
      isDirectory: info.isDirectory(),
      size: info.size,
    };
  } catch {
    return null;
  }
}

async function isNonEmptyFile(path: string): Promise<boolean> {
  const info = await pathStat(path);
  return Boolean(info?.isFile && info.size > 0);
}

function resolveLayout(config: PlatformConfig, type: ConcreteAIType, baseDir: string, isGlobal: boolean): InstallLayout {
  const root = platformRoot(config, isGlobal);
  const skillDir = join(baseDir, root, config.folderStructure.skillPath);
  const skillFilePath = join(skillDir, config.folderStructure.filename);
  const dataDir = config.folderStructure.dataPath
    ? join(baseDir, root, config.folderStructure.dataPath)
    : skillDir;
  const searchScript = join(baseDir, root, config.scriptPath);
  return {
    type,
    skillDir,
    skillFilePath,
    skillFilename: config.folderStructure.filename,
    dataDir,
    searchScript,
  };
}

function initHint(type: string | undefined, isGlobal: boolean): string {
  const ai = type && type !== 'all' ? type : '<assistant>';
  return `uipro init --ai ${ai}${isGlobal ? ' --global' : ''}`;
}

function forceHint(type: ConcreteAIType, isGlobal: boolean): string {
  return `${initHint(type, isGlobal)} --force`;
}

function parsePythonVersion(text: string): { major: number; minor: number; label: string } | null {
  const match = text.match(/Python\s+(\d+)\.(\d+)(?:\.(\d+))?/i);
  if (!match) return null;
  const major = Number(match[1]);
  const minor = Number(match[2]);
  const patch = match[3] ?? '0';
  return { major, minor, label: `${major}.${minor}.${patch}` };
}

function probePython(command: string): { command: string; label: string; major: number; minor: number } | null {
  const result = spawnSync(command, ['--version'], {
    encoding: 'utf-8',
    timeout: PYTHON_PROBE_TIMEOUT_MS,
    windowsHide: true,
  });
  if (result.error) return null;
  const text = `${result.stdout ?? ''}\n${result.stderr ?? ''}`;
  const parsed = parsePythonVersion(text);
  if (!parsed) return null;
  return { command, label: parsed.label, major: parsed.major, minor: parsed.minor };
}

function detectPython():
  | { ok: true; command: string; label: string }
  | { ok: false; message: string; fix: string } {
  const candidates = ['python3', 'python'];
  let found: { command: string; label: string; major: number; minor: number } | null = null;

  for (const candidate of candidates) {
    const probed = probePython(candidate);
    if (probed) {
      found = probed;
      break;
    }
  }

  if (!found) {
    return {
      ok: false,
      message: 'Python 3.8+ is required but neither python3 nor python was found.',
      fix: 'Install Python 3.8 or newer and ensure python3 (or python) is on PATH.',
    };
  }

  const meetsMin =
    found.major > MIN_PYTHON_MAJOR ||
    (found.major === MIN_PYTHON_MAJOR && found.minor >= MIN_PYTHON_MINOR);
  if (!meetsMin) {
    return {
      ok: false,
      message: `Python ${found.label} (${found.command}) is too old; 3.8+ is required.`,
      fix: 'Upgrade to Python 3.8 or newer.',
    };
  }

  return { ok: true, command: found.command, label: found.label };
}

function parseSmokeJson(stdout: string): { results?: unknown; count?: unknown } {
  const trimmed = stdout.trim();
  const tryParse = (text: string) => JSON.parse(text) as { results?: unknown; count?: unknown };
  try {
    return tryParse(trimmed);
  } catch {
    const start = trimmed.indexOf('{');
    const end = trimmed.lastIndexOf('}');
    if (start >= 0 && end > start) {
      return tryParse(trimmed.slice(start, end + 1));
    }
    throw new Error('Search did not print valid JSON.');
  }
}

function runSmokeQuery(
  pythonCommand: string,
  searchScript: string
): { ok: true; count: number } | { ok: false; message: string } {
  const result = spawnSync(
    pythonCommand,
    [searchScript, SMOKE_QUERY, '--domain', 'product', '-n', '1', '--json'],
    {
      encoding: 'utf-8',
      timeout: SMOKE_TIMEOUT_MS,
      windowsHide: true,
    }
  );

  if (result.error) {
    return { ok: false, message: `Failed to run search.py: ${result.error.message}` };
  }
  if (result.status !== 0) {
    const detail = (result.stderr || result.stdout || `exit ${result.status}`).trim();
    return { ok: false, message: `search.py exited ${result.status}: ${detail}` };
  }

  try {
    const payload = parseSmokeJson(result.stdout ?? '');
    const results = payload.results;
    const count =
      typeof payload.count === 'number'
        ? payload.count
        : Array.isArray(results)
          ? results.length
          : 0;
    if (!Array.isArray(results) || count < 1 || results.length < 1) {
      return { ok: false, message: 'search.py JSON did not contain any results.' };
    }
    return { ok: true, count };
  } catch (error) {
    return {
      ok: false,
      message: error instanceof Error ? error.message : 'search.py JSON did not contain any results.',
    };
  }
}

function summarize(checks: DoctorCheck[]): DoctorReport['summary'] {
  return {
    pass: checks.filter(check => check.status === 'pass').length,
    warn: checks.filter(check => check.status === 'warn').length,
    fail: checks.filter(check => check.status === 'fail').length,
  };
}

function printHumanReport(report: DoctorReport): void {
  logger.title('UI/UX Pro Max Doctor');
  const location = report.global ? `${report.baseDir} (global ~/)` : report.baseDir;
  logger.info(`Inspecting: ${chalk.cyan(location)}`);
  if (report.targets.length > 0) {
    logger.info(`Targets: ${report.targets.map(type => chalk.cyan(type)).join(', ')}`);
  }
  console.log();

  for (const check of report.checks) {
    const badge =
      check.status === 'pass'
        ? chalk.green.bold('PASS')
        : check.status === 'warn'
          ? chalk.yellow.bold('WARN')
          : chalk.red.bold('FAIL');
    console.log(`  ${badge}  ${check.message}`);
    if (check.fix) {
      console.log(`        ${chalk.dim('Fix:')} ${chalk.cyan(check.fix)}`);
    }
  }

  console.log();
  const { pass, warn, fail } = report.summary;
  console.log(
    chalk.bold(
      `Summary: ${pass} passed, ${warn} warning${warn === 1 ? '' : 's'}, ${fail} failed`
    )
  );

  if (fail > 0) {
    console.log();
    logger.error('One or more checks failed. See the fixes above.');
  } else if (warn > 0) {
    console.log();
    logger.success('All required checks passed, with warnings.');
  } else {
    console.log();
    logger.success('All checks passed.');
  }
  console.log();
}

function invalidAiReport(ai: string): DoctorReport {
  const message = `Invalid AI type: ${ai}`;
  const checks: DoctorCheck[] = [
    {
      id: 'ai-type',
      status: 'fail',
      message,
      fix: `Valid types: ${AI_TYPES.join(', ')}`,
    },
  ];
  return {
    ok: false,
    global: false,
    baseDir: '',
    targets: [],
    checks,
    summary: summarize(checks),
  };
}

async function inspectInstall(layout: InstallLayout, isGlobal: boolean, baseDir: string): Promise<DoctorCheck> {
  const missing: string[] = [];
  const skillDirInfo = await pathStat(layout.skillDir);
  if (!skillDirInfo?.isDirectory) {
    missing.push(`skill directory (${displayPath(layout.skillDir, baseDir, isGlobal)})`);
  }

  if (!(await isNonEmptyFile(layout.skillFilePath))) {
    missing.push(layout.skillFilename);
  }

  if (!(await isNonEmptyFile(layout.searchScript))) {
    missing.push('scripts/search.py');
  }

  const dataDir = join(layout.dataDir, 'data');
  const dataInfo = await pathStat(dataDir);
  if (!dataInfo?.isDirectory) {
    missing.push('data/');
  } else {
    for (const csv of REQUIRED_CSV_FILES) {
      if (!(await isNonEmptyFile(join(dataDir, csv)))) {
        missing.push(`data/${csv}`);
      }
    }
  }

  const skillDisplay = displayPath(layout.skillDir, baseDir, isGlobal);
  if (missing.length > 0) {
    return {
      id: `install:${layout.type}`,
      status: 'fail',
      message: `${layout.type}: missing ${missing.join(', ')}`,
      fix: forceHint(layout.type, isGlobal),
      path: skillDisplay,
    };
  }

  return {
    id: `install:${layout.type}`,
    status: 'pass',
    message: `${layout.type}: ${skillDisplay}`,
    path: skillDisplay,
  };
}

async function collectLegacyWarnings(
  baseDir: string,
  types: ConcreteAIType[],
  isGlobal: boolean
): Promise<DoctorCheck[]> {
  const warnings: DoctorCheck[] = [];
  const agentDir = join(baseDir, '.agent');
  const agentsDir = join(baseDir, '.agents');

  if (existsSync(agentDir)) {
    const usingAgents = existsSync(agentsDir);
    warnings.push({
      id: 'legacy:.agent',
      status: 'warn',
      message: usingAgents
        ? 'Stale .agent folder found; current layout uses .agents.'
        : 'Legacy .agent folder found; current layout uses .agents/skills/.',
      fix: `Remove leftover .agent after migrating: rm -rf "${displayPath(agentDir, baseDir, isGlobal)}"`,
      path: displayPath(agentDir, baseDir, isGlobal),
    });
  }

  const seenLegacy = new Set<string>();
  for (const type of types) {
    const found = await findLegacyInstallPaths(baseDir, type);
    for (const relPath of found) {
      const key = `${type}:${relPath}`;
      if (seenLegacy.has(key)) continue;
      seenLegacy.add(key);
      warnings.push({
        id: `legacy:${type}:${relPath}`,
        status: 'warn',
        message: `${type}: leftover legacy path ${relPath}`,
        fix: `${forceHint(type, isGlobal)} (then remove leftover ${relPath})`,
        path: relPath,
      });
    }
  }

  return warnings;
}

async function buildReport(
  options: DoctorOptions,
  baseDir: string
): Promise<DoctorReport> {
  const isGlobal = !!options.global;
  const requested = options.ai as AIType | undefined;
  const { detected } = detectAIType(baseDir);

  const types: ConcreteAIType[] =
    requested && requested !== 'all' ? [requested] : detected;

  const checks: DoctorCheck[] = [];

  if (types.length === 0) {
    checks.push({
      id: 'install',
      status: 'fail',
      message: `No UI/UX Pro Max installation found in ${isGlobal ? '~/' : 'this directory'}.`,
      fix: initHint(undefined, isGlobal),
    });
  } else {
    for (const type of types) {
      try {
        const config = await loadPlatformConfig(type);
        const layout = resolveLayout(config, type, baseDir, isGlobal);
        checks.push(await inspectInstall(layout, isGlobal, baseDir));
      } catch (error) {
        checks.push({
          id: `install:${type}`,
          status: 'fail',
          message: `${type}: ${error instanceof Error ? error.message : String(error)}`,
          fix: forceHint(type, isGlobal),
        });
      }
    }
    checks.push(...(await collectLegacyWarnings(baseDir, types, isGlobal)));
  }

  const python = detectPython();
  if (python.ok) {
    checks.push({
      id: 'python',
      status: 'pass',
      message: `Python ${python.label} (${python.command})`,
    });
  } else {
    checks.push({
      id: 'python',
      status: 'fail',
      message: python.message,
      fix: python.fix,
    });
  }

  const searchScripts = new Set<string>();
  if (types.length > 0) {
    for (const type of types) {
      try {
        const config = await loadPlatformConfig(type);
        const layout = resolveLayout(config, type, baseDir, isGlobal);
        if (await isNonEmptyFile(layout.searchScript)) {
          searchScripts.add(layout.searchScript);
        }
      } catch {
        // Platform config already reported in the install checks above.
      }
    }
  }

  if (python.ok && searchScripts.size > 0) {
    for (const searchScript of searchScripts) {
      const smoke = runSmokeQuery(python.command, searchScript);
      const shown = displayPath(searchScript, baseDir, isGlobal);
      if (smoke.ok) {
        checks.push({
          id: `search:${shown}`,
          status: 'pass',
          message: `search.py smoke query (${smoke.count} result${smoke.count === 1 ? '' : 's'}) via ${shown}`,
          path: shown,
        });
      } else {
        checks.push({
          id: `search:${shown}`,
          status: 'fail',
          message: `${smoke.message} (${shown})`,
          fix: forceHint(types[0], isGlobal),
          path: shown,
        });
      }
    }
  }

  const summary = summarize(checks);
  return {
    ok: summary.fail === 0,
    global: isGlobal,
    baseDir,
    targets: types,
    checks,
    summary,
  };
}

export async function doctorCommand(
  options: DoctorOptions,
  deps: DoctorDependencies = {}
): Promise<DoctorReport> {
  const json = !!options.json;

  if (options.ai && !AI_TYPES.includes(options.ai as AIType)) {
    const report = invalidAiReport(options.ai);
    if (json) {
      console.log(JSON.stringify(report, null, 2));
    } else {
      console.error(`Invalid AI type: ${options.ai}`);
      console.error(`Valid types: ${AI_TYPES.join(', ')}`);
    }
    exitWith(deps, 1);
    return report;
  }

  const isGlobal = !!options.global;
  const baseDir = isGlobal ? (deps.homedir ?? homedir()) : (deps.cwd ?? process.cwd());
  const report = await buildReport(options, baseDir);

  if (json) {
    console.log(JSON.stringify(report, null, 2));
  } else {
    printHumanReport(report);
  }

  exitWith(deps, report.ok ? 0 : 1);
  return report;
}
