import { existsSync } from 'node:fs';
import { readFile, mkdir, writeFile, cp, access, readdir, lstat, realpath, rm } from 'node:fs/promises';
import { join, dirname, resolve } from 'node:path';
import { homedir } from 'node:os';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const ASSETS_CANDIDATES = [
  // Bun bundle: dist/index.js
  join(__dirname, '..', 'assets'),
  // TypeScript fallback: dist/utils/template.js
  join(__dirname, '..', '..', 'assets'),
];
const ASSETS_DIR = ASSETS_CANDIDATES.find(path => existsSync(path)) ?? ASSETS_CANDIDATES[0];

export interface PlatformConfig {
  platform: string;
  displayName: string;
  installType: 'full' | 'reference';
  folderStructure: {
    root: string;
    // Root used instead of `root` for --global installs, when the assistant
    // reads personal skills from a different home folder (copilot: ~/.copilot).
    globalRoot?: string;
    skillPath: string;
    filename: string;
    dataPath?: string;
  };
  scriptPath: string;
  frontmatter: Record<string, string> | null;
  sections: {
    quickReference: boolean;
  };
  title: string;
  description: string;
  skillOrWorkflow: string;
}

/**
 * Layouts an earlier CLI version installed and the current layout replaces.
 * Paths are relative to the install base (project or home directory).
 */
const LEGACY_LAYOUTS: Record<string, { skillFiles: string[]; skillsParents: string[] }> = {
  // Global Windsurf and OpenCode installs used the local folder name under the
  // home directory. Local installs still do; findLegacyInstallPaths skips those.
  windsurf: {
    skillFiles: ['.windsurf/skills/ui-ux-pro-max/SKILL.md'],
    skillsParents: ['.windsurf/skills'],
  },
  opencode: {
    skillFiles: ['.opencode/skills/ui-ux-pro-max/SKILL.md'],
    skillsParents: ['.opencode/skills'],
  },
  // Copilot used a prompt file in .github/prompts/ before it loaded Agent Skills.
  copilot: {
    skillFiles: ['.github/prompts/ui-ux-pro-max.prompt.md'],
    skillsParents: ['.github/prompts'],
  },
};

// Map AIType to platform config file name
const AI_TO_PLATFORM: Record<string, string> = {
  claude: 'claude',
  cursor: 'cursor',
  windsurf: 'windsurf',
  antigravity: 'agent',
  copilot: 'copilot',
  kiro: 'kiro',
  opencode: 'opencode',
  roocode: 'roocode',
  codex: 'codex',
  qoder: 'qoder',
  gemini: 'gemini',
  trae: 'trae',
  continue: 'continue',
  codebuddy: 'codebuddy',
  droid: 'droid',
  kilocode: 'kilocode',
  warp: 'warp',
  augment: 'augment',
  codewhale: 'codewhale',
  zcode: 'zcode',
  kimi: 'kimi',
  minimax: 'minimax',
  amazonq: 'amazonq',
  openclaw: 'openclaw',
  autoclaw: 'autoclaw',
  universal: 'universal',
};

async function exists(path: string): Promise<boolean> {
  try {
    await access(path);
    return true;
  } catch {
    return false;
  }
}

/**
 * Load platform configuration from JSON file
 */
export async function loadPlatformConfig(aiType: string): Promise<PlatformConfig> {
  const platformName = AI_TO_PLATFORM[aiType];
  if (!platformName) {
    throw new Error(`Unknown AI type: ${aiType}`);
  }

  const configPath = join(ASSETS_DIR, 'templates', 'platforms', `${platformName}.json`);
  const content = await readFile(configPath, 'utf-8');
  return JSON.parse(content) as PlatformConfig;
}

/**
 * The folder a platform installs into, relative to the project (local) or
 * home directory (global).
 */
export function platformRoot(config: PlatformConfig, isGlobal: boolean): string {
  const { root, globalRoot } = config.folderStructure;
  if (!isGlobal || !globalRoot) return root;

  // OpenCode does not read ~/.config when XDG_CONFIG_HOME points elsewhere, but
  // it can still find the folder used before, so stay there.
  const xdgConfigHome = process.env.XDG_CONFIG_HOME;
  const configMoved = !!xdgConfigHome && resolve(xdgConfigHome) !== join(homedir(), '.config');
  return configMoved && globalRoot.startsWith('.config/') ? root : globalRoot;
}

/**
 * Load all available platform configs
 */
export async function loadAllPlatformConfigs(): Promise<Map<string, PlatformConfig>> {
  const configs = new Map<string, PlatformConfig>();

  for (const [aiType, platformName] of Object.entries(AI_TO_PLATFORM)) {
    try {
      const config = await loadPlatformConfig(aiType);
      configs.set(aiType, config);
    } catch {
      // Skip if config doesn't exist
    }
  }

  return configs;
}

/**
 * Load a template file
 */
async function loadTemplate(templateName: string): Promise<string> {
  const templatePath = join(ASSETS_DIR, 'templates', templateName);
  return readFile(templatePath, 'utf-8');
}

// Plain YAML scalars that would be parsed as a non-string unless quoted.
const YAML_NON_STRING =
  /^(?:~|null|true|false|yes|no|on|off|[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|0x[0-9a-fA-F]+|0o[0-7]+|\.inf|\.nan)$/i;

/**
 * Serialize one frontmatter value as a valid YAML scalar.
 * Double-quoted strings must escape backslashes, quotes and control characters,
 * otherwise values such as `C:\Tools` or multi-line descriptions break YAML.
 */
function yamlScalar(value: string): string {
  const needsQuotes =
    value === '' ||
    /^\s|\s$/.test(value) ||
    /[:\n\r\t#"[\]{},*&!|>%@`\\]/.test(value) ||
    YAML_NON_STRING.test(value);
  if (!needsQuotes) return value;

  const escaped = value
    .replace(/\\/g, '\\\\')
    .replace(/"/g, '\\"')
    .replace(/\r/g, '\\r')
    .replace(/\n/g, '\\n')
    .replace(/\t/g, '\\t');
  return `"${escaped}"`;
}

/**
 * Render frontmatter section
 */
export function renderFrontmatter(frontmatter: Record<string, string> | null): string {
  if (!frontmatter) return '';

  const lines = ['---'];
  for (const [key, value] of Object.entries(frontmatter)) {
    lines.push(`${key}: ${yamlScalar(value)}`);
  }
  lines.push('---', '');
  return lines.join('\n');
}

/**
 * Resolve {{#QR}}...{{/QR}} / {{#NOQR}}...{{/NOQR}} pairs so platforms that
 * omit the inlined Quick Reference do not tell the agent to read empty
 * "sections above".
 */
function applyQuickReferenceVariants(content: string, includeQuickReference: boolean): string {
  const drop = includeQuickReference
    ? /\{\{#NOQR\}\}[\s\S]*?\{\{\/NOQR\}\}/g
    : /\{\{#QR\}\}[\s\S]*?\{\{\/QR\}\}/g;
  const keep = includeQuickReference
    ? /\{\{#QR\}\}([\s\S]*?)\{\{\/QR\}\}/g
    : /\{\{#NOQR\}\}([\s\S]*?)\{\{\/NOQR\}\}/g;
  return content.replace(drop, '').replace(keep, '$1');
}

/**
 * Render skill file content from template
 * When isGlobal=true, rewrites script paths to use ~/{root}/ prefix
 */
export async function renderSkillFile(config: PlatformConfig, isGlobal = false): Promise<string> {
  // Load base template
  let content = await loadTemplate('base/skill-content.md');
  content = applyQuickReferenceVariants(content, config.sections.quickReference);

  // Load quick reference if needed
  let quickReferenceContent = '';
  if (config.sections.quickReference) {
    quickReferenceContent = await loadTemplate('base/quick-reference.md');
  }

  // scriptPath is relative to the platform root. Generated commands run from
  // the user's project root, so local installs need the platform root prefix;
  // global installs need the same path anchored at the user's home directory.
  const rootedScriptPath = `${platformRoot(config, isGlobal)}/${config.scriptPath}`
    .replace(/\/{2,}/g, '/');
  const commandScriptPath = isGlobal ? `~/${rootedScriptPath}` : rootedScriptPath;

  // Build the final content
  const frontmatter = renderFrontmatter(config.frontmatter);

  // Replace placeholders
  // Add newline before quick reference content if it exists
  const quickRefWithNewline = quickReferenceContent ? '\n' + quickReferenceContent : '';

  content = content
    .replace(/\{\{TITLE\}\}/g, config.title)
    .replace(/\{\{DESCRIPTION\}\}/g, config.description)
    .replace(/\{\{SCRIPT_PATH\}\}/g, commandScriptPath)
    .replace(/\{\{SKILL_OR_WORKFLOW\}\}/g, config.skillOrWorkflow)
    .replace(/\{\{QUICK_REFERENCE\}\}/g, quickRefWithNewline);

  return frontmatter + content;
}

/**
 * Replace a pre-existing non-directory at `path` so a real directory can be
 * created there. Older CLI installs (and Windows checkouts of the repo's
 * symlinked data/scripts) can leave plain "pointer" files at these paths;
 * mkdir then throws EEXIST and the install silently leaves stale files.
 */
async function ensureCleanDir(path: string): Promise<void> {
  try {
    const stat = await lstat(path);
    if (!stat.isDirectory()) {
      await rm(path, { recursive: true, force: true });
    }
  } catch {
    // Nothing exists at the path yet — mkdir will create it.
  }
}

/**
 * Copy data and scripts to target directory
 */
async function copyDataAndScripts(targetSkillDir: string): Promise<void> {
  const dataSource = join(ASSETS_DIR, 'data');
  const scriptsSource = join(ASSETS_DIR, 'scripts');

  const dataTarget = join(targetSkillDir, 'data');
  const scriptsTarget = join(targetSkillDir, 'scripts');

  // Copy data
  if (await exists(dataSource)) {
    await ensureCleanDir(dataTarget);
    await mkdir(dataTarget, { recursive: true });
    await cp(dataSource, dataTarget, { recursive: true });
  }

  // Copy scripts
  if (await exists(scriptsSource)) {
    await ensureCleanDir(scriptsTarget);
    await mkdir(scriptsTarget, { recursive: true });
    await cp(scriptsSource, scriptsTarget, { recursive: true });
  }
}

/**
 * List the static sub-skills bundled under assets/skills/ (everything except
 * the template-rendered orchestrator). Empty if the package predates bundling.
 */
export async function listBundledSubSkills(): Promise<string[]> {
  const skillsSource = join(ASSETS_DIR, 'skills');
  if (!(await exists(skillsSource))) return [];
  const entries = await readdir(skillsSource, { withFileTypes: true });
  return entries.filter(e => e.isDirectory()).map(e => e.name).sort();
}

/**
 * True when dir holds a copy of a bundled sub-skill. Every bundled SKILL.md
 * declares `author: claudekit`, so a user's own folder of the same name is
 * neither overwritten by `init --force` nor deleted by uninstall.
 */
export async function isBundledSubSkill(dir: string): Promise<boolean> {
  try {
    const content = await readFile(join(dir, 'SKILL.md'), 'utf-8');
    const frontmatter = content.match(/^---\r?\n([\s\S]*?)\r?\n---/)?.[1] ?? '';
    return /^\s*author:\s*["']?claudekit["']?\s*$/m.test(frontmatter);
  } catch {
    return false;
  }
}

async function* subSkillsToCopy(skillsParentDir: string, force: boolean): AsyncGenerator<string> {
  for (const name of await listBundledSubSkills()) {
    const target = join(skillsParentDir, name);
    if (!(await exists(target)) || (force && (await isBundledSubSkill(target)))) {
      yield name;
    }
  }
}

/**
 * Paths of an earlier layout of aiType that exist under baseDir: the old skill
 * file, the orchestrator folder and the bundled sub-skills left next to it.
 * A sub-skill folder only counts when it holds a SKILL.md, so a user's own
 * folder of the same name (e.g. `.github/prompts/design`) is left alone.
 */
export async function findLegacyInstallPaths(
  baseDir: string,
  aiType: string,
  isGlobal = false
): Promise<string[]> {
  const layout = LEGACY_LAYOUTS[aiType];
  if (!layout) return [];

  const found: string[] = [];
  for (const skillFile of layout.skillFiles) {
    if (await exists(join(baseDir, skillFile))) found.push(skillFile);
  }
  for (const parent of layout.skillsParents) {
    const orchestratorDir = `${parent}/ui-ux-pro-max`;
    if (await exists(join(baseDir, orchestratorDir))) found.push(orchestratorDir);
    for (const name of await listBundledSubSkills()) {
      const subSkillDir = `${parent}/${name}`;
      if (await isBundledSubSkill(join(baseDir, subSkillDir))) found.push(subSkillDir);
    }
  }

  // Skip what the current layout uses (local installs, or one folder linked to
  // the other) and anything behind a link, which another assistant may use.
  const config = await loadPlatformConfig(aiType);
  const skillsDir = join(
    baseDir,
    platformRoot(config, isGlobal),
    dirname(config.folderStructure.skillPath)
  );
  const legacy: string[] = [];
  for (const path of found) {
    const parent = layout.skillsParents.find(dir => path.startsWith(`${dir}/`)) ?? '';
    const current = await realpath(join(skillsDir, path.slice(parent.length))).catch(() => null);
    const real = await realpath(join(baseDir, path));
    if (real === join(await realpath(baseDir), path) && real !== current) legacy.push(path);
  }
  return legacy;
}

/**
 * Remove an earlier layout of aiType from baseDir. Returns the removed paths.
 */
export async function removeLegacyInstall(
  baseDir: string,
  aiType: string,
  isGlobal = false
): Promise<string[]> {
  const found = await findLegacyInstallPaths(baseDir, aiType, isGlobal);
  for (const path of found) {
    await rm(join(baseDir, path), { recursive: true, force: true });
  }
  return found;
}

/**
 * Install the bundled sub-skills as siblings of the orchestrator skill, so a
 * single `uipro init` delivers all 7 skills instead of only ui-ux-pro-max.
 */
async function copySubSkills(skillsParentDir: string, force: boolean): Promise<void> {
  const skillsSource = join(ASSETS_DIR, 'skills');
  for await (const name of subSkillsToCopy(skillsParentDir, force)) {
    const target = join(skillsParentDir, name);
    await mkdir(target, { recursive: true });
    await cp(join(skillsSource, name), target, { recursive: true });
  }
}

/**
 * Resolve every path an install touches for one platform. Shared by the real
 * install (generatePlatformFiles) and the read-only preview
 * (planPlatformInstallActions) so the two can never disagree.
 */
function resolveInstallPaths(
  config: PlatformConfig,
  targetDir: string,
  isGlobal: boolean
): {
  baseDir: string;
  skillDir: string;
  skillFilePath: string;
  dataDir: string;
  skillsParentDir: string;
} {
  // For global install, target the user's home directory
  const effectiveDir = isGlobal ? homedir() : targetDir;
  const root = platformRoot(config, isGlobal);

  // Determine full skill directory path
  const skillDir = join(
    effectiveDir,
    root,
    config.folderStructure.skillPath
  );
  const skillFilePath = join(skillDir, config.folderStructure.filename);

  // Copy data and scripts into the data directory (may differ from skill file location)
  const dataDir = config.folderStructure.dataPath
    ? join(effectiveDir, root, config.folderStructure.dataPath)
    : skillDir;

  // The skills parent is the orchestrator's parent dir (skills/ for most
  // platforms, steering/ for kiro) — derived, not hardcoded. For platforms
  // with a separate dataPath (amazonq), the orchestrator's data dir is the
  // anchor.
  const skillsParentDir = join(
    effectiveDir,
    root,
    config.folderStructure.dataPath
      ? dirname(config.folderStructure.dataPath)
      : dirname(config.folderStructure.skillPath)
  );

  return { baseDir: effectiveDir, skillDir, skillFilePath, dataDir, skillsParentDir };
}

/**
 * AI types whose skill file (current or legacy layout) exists in the project
 * or, for global installs, the home directory. One AI type per skill file.
 */
export async function findInstalledPlatforms(targetDir: string, isGlobal = false): Promise<string[]> {
  const installed = new Map<string, string>();

  for (const [aiType, config] of await loadAllPlatformConfigs()) {
    const { baseDir, skillFilePath } = resolveInstallPaths(config, targetDir, isGlobal);
    const legacyFiles = LEGACY_LAYOUTS[aiType]?.skillFiles ?? [];
    const candidates = [skillFilePath, ...legacyFiles.map(file => join(baseDir, file))];
    if (!candidates.some(path => existsSync(path))) continue;

    // Several platforms share .agents/skills. Prefer the one that inlines the
    // Quick Reference (codex), so a refresh never drops it.
    if (!installed.has(skillFilePath) || config.sections.quickReference) {
      installed.set(skillFilePath, aiType);
    }
  }

  return [...installed.values()];
}

/**
 * Generate platform files for a specific AI type
 * All platforms use self-contained installation with data and scripts
 * When isGlobal=true, installs to ~/home directory with absolute script paths
 */
export async function generatePlatformFiles(
  targetDir: string,
  aiType: string,
  isGlobal = false,
  force = false
): Promise<string[]> {
  const config = await loadPlatformConfig(aiType);
  const createdFolders: string[] = [];
  const { baseDir, skillDir, skillFilePath, dataDir, skillsParentDir } = resolveInstallPaths(
    config,
    targetDir,
    isGlobal
  );

  // Create directory structure
  await mkdir(skillDir, { recursive: true });

  // Render and write skill file (pass isGlobal to adjust paths)
  const skillContent = await renderSkillFile(config, isGlobal);

  const fileAlreadyExists = await exists(skillFilePath);
  if (fileAlreadyExists && !force) {
    console.log(`  Skipped (already exists): ${skillFilePath} — use --force to overwrite`);
    return [];
  }

  await mkdir(dataDir, { recursive: true });
  await copyDataAndScripts(dataDir);

  // Install the sibling sub-skills (banner-design, brand, design, ...) next to
  // the orchestrator so all 7 skills are delivered.
  await copySubSkills(skillsParentDir, force);

  // The new layout replaces an earlier one (copilot's .github/prompts/ install).
  for (const path of await removeLegacyInstall(baseDir, aiType)) {
    console.log(`  Removed legacy install: ${join(baseDir, path)}`);
  }

  // Write SKILL.md last so an interrupted asset copy leaves retries unblocked.
  await writeFile(skillFilePath, skillContent, 'utf-8');

  // OpenCode can still load an old global copy, so remove it only once the new one is complete.
  if (isGlobal) {
    for (const path of await removeLegacyInstall(baseDir, aiType, isGlobal)) {
      console.log(`  Removed legacy install: ${join(baseDir, path)}`);
    }
  }

  createdFolders.push(platformRoot(config, isGlobal));

  return createdFolders;
}

/**
 * Preview the actions generatePlatformFiles would take for one AI type,
 * without writing anything. Used by `uipro init --dry-run`.
 */
export async function planPlatformInstallActions(
  targetDir: string,
  aiType: string,
  isGlobal = false,
  force = false
): Promise<string[]> {
  const config = await loadPlatformConfig(aiType);
  const { baseDir, skillFilePath, dataDir, skillsParentDir } = resolveInstallPaths(config, targetDir, isGlobal);

  const actions: string[] = [];
  const skillFileExists = await exists(skillFilePath);
  if (skillFileExists && !force) {
    return [`Would skip (exists, use --force): ${skillFilePath}`];
  }
  actions.push(`Would write: ${skillFilePath}`);
  actions.push(`Would copy data + scripts: ${dataDir}`);

  const subSkills: string[] = [];
  for await (const name of subSkillsToCopy(skillsParentDir, force)) {
    subSkills.push(name);
  }
  if (subSkills.length > 0) {
    actions.push(
      `Would copy ${subSkills.length} sub-skills (${subSkills.join(', ')}): ${skillsParentDir}`
    );
  }

  for (const path of await findLegacyInstallPaths(baseDir, aiType, isGlobal)) {
    actions.push(`Would remove legacy install: ${join(baseDir, path)}`);
  }

  return actions;
}

/**
 * Preview the actions generateAllPlatformFiles would take, grouped per unique
 * platform layout, without writing anything. Used by `uipro init --dry-run`.
 */
export async function planAllPlatformInstallActions(
  targetDir: string,
  isGlobal = false,
  force = false
): Promise<Map<string, string[]>> {
  const planned = new Map<string, string[]>();
  const generatedSkillFiles = new Set<string>();

  for (const aiType of Object.keys(AI_TO_PLATFORM)) {
    try {
      const config = await loadPlatformConfig(aiType);
      const skillFile = join(
        config.folderStructure.root,
        config.folderStructure.skillPath,
        config.folderStructure.filename
      );
      if (generatedSkillFiles.has(skillFile)) continue;
      generatedSkillFiles.add(skillFile);

      planned.set(aiType, await planPlatformInstallActions(targetDir, aiType, isGlobal, force));
    } catch {
      // Skip if config doesn't exist
    }
  }

  return planned;
}

export interface PlatformInstallFailure {
  aiType: string;
  error: string;
}

export class PartialInstallError extends Error {
  readonly installedFolders: string[];
  readonly failures: PlatformInstallFailure[];

  constructor(installedFolders: string[], failures: PlatformInstallFailure[]) {
    const summary = failures.map(f => `${f.aiType} (${f.error})`).join(', ');
    super(`Failed to install for ${failures.length} platform(s): ${summary}`);
    this.name = 'PartialInstallError';
    this.installedFolders = installedFolders;
    this.failures = failures;
  }
}

/**
 * Generate files for all AI types
 */
export async function generateAllPlatformFiles(targetDir: string, isGlobal = false, force = false): Promise<string[]> {
  const allFolders = new Set<string>();
  const generatedSkillFiles = new Set<string>();
  const failures: PlatformInstallFailure[] = [];

  for (const aiType of Object.keys(AI_TO_PLATFORM)) {
    try {
      const config = await loadPlatformConfig(aiType);
      const skillFile = join(
        config.folderStructure.root,
        config.folderStructure.skillPath,
        config.folderStructure.filename
      );
      if (generatedSkillFiles.has(skillFile)) continue;

      const folders = await generatePlatformFiles(targetDir, aiType, isGlobal, force);
      generatedSkillFiles.add(skillFile);
      folders.forEach(f => allFolders.add(f));
    } catch (error) {
      failures.push({
        aiType,
        error: error instanceof Error ? error.message : String(error),
      });
    }
  }

  const installedFolders = Array.from(allFolders);
  if (failures.length > 0) {
    throw new PartialInstallError(installedFolders, failures);
  }

  return installedFolders;
}

/**
 * Get list of supported AI types
 */
export function getSupportedAITypes(): string[] {
  return Object.keys(AI_TO_PLATFORM);
}
