import { existsSync } from 'node:fs';
import { join } from 'node:path';
import type { AIType, ConcreteAIType } from '../types/index.js';

interface DetectionResult {
  detected: ConcreteAIType[];
  suggested: AIType | null;
}

// Files and folders only GitHub Copilot reads (see the Copilot customization
// cheat sheet), plus its personal skills folder for global installs. Most
// repositories have a .github/ folder for workflows, so it alone says nothing.
const COPILOT_MARKERS = [
  join('.github', 'copilot-instructions.md'),
  join('.github', 'instructions'),
  join('.github', 'prompts'),
  join('.github', 'agents'),
  join('.github', 'skills'),
  join('.github', 'hooks'),
  join('.copilot', 'skills'),
];

const AGENTS_SHARED_TYPES: readonly ConcreteAIType[] = [
  'antigravity',
  'codex',
  'universal',
  'openclaw',
];

export function detectAIType(cwd: string = process.cwd()): DetectionResult {
  const detected: ConcreteAIType[] = [];
  const hasSharedAgentsDir = existsSync(join(cwd, '.agents'));

  if (existsSync(join(cwd, '.claude')) || existsSync(join(cwd, '.claude-plugin'))) {
    detected.push('claude');
  }
  if (existsSync(join(cwd, '.cursor'))) {
    detected.push('cursor');
  }
  // Second folder: Windsurf's per-user configuration, used by `--global`.
  if (existsSync(join(cwd, '.windsurf')) || existsSync(join(cwd, '.codeium', 'windsurf'))) {
    detected.push('windsurf');
  }
  if (hasSharedAgentsDir) {
    detected.push(...AGENTS_SHARED_TYPES);
  } else if (existsSync(join(cwd, '.agent'))) {
    detected.push('antigravity');
  }
  if (COPILOT_MARKERS.some(marker => existsSync(join(cwd, marker)))) {
    detected.push('copilot');
  }
  if (existsSync(join(cwd, '.kiro'))) {
    detected.push('kiro');
  }
  if (existsSync(join(cwd, '.codex')) && !detected.includes('codex')) {
    detected.push('codex');
  }
  if (existsSync(join(cwd, '.roo'))) {
    detected.push('roocode');
  }
  if (existsSync(join(cwd, '.qoder'))) {
    detected.push('qoder');
  }
  if (existsSync(join(cwd, '.gemini'))) {
    detected.push('gemini');
  }
  if (existsSync(join(cwd, '.trae'))) {
    detected.push('trae');
  }
  // Second folder: OpenCode's per-user configuration, used by `--global`.
  if (existsSync(join(cwd, '.opencode')) || existsSync(join(cwd, '.config', 'opencode'))) {
    detected.push('opencode');
  }
  if (existsSync(join(cwd, '.continue'))) {
    detected.push('continue');
  }
  if (existsSync(join(cwd, '.codebuddy'))) {
    detected.push('codebuddy');
  }
  if (existsSync(join(cwd, '.factory'))) {
    detected.push('droid');
  }
  // Kilo Code now uses `.kilo` in projects and ~/.config/kilo for personal
  // settings. It still reads the older `.kilocode`, where the skill is installed.
  if (
    existsSync(join(cwd, '.kilo')) ||
    existsSync(join(cwd, '.config', 'kilo')) ||
    existsSync(join(cwd, '.kilocode'))
  ) {
    detected.push('kilocode');
  }
  if (existsSync(join(cwd, '.warp'))) {
    detected.push('warp');
  }
  if (existsSync(join(cwd, '.augment'))) {
    detected.push('augment');
  }
  if (existsSync(join(cwd, '.codewhale'))) {
    detected.push('codewhale');
  }
  if (existsSync(join(cwd, '.zcode'))) {
    detected.push('zcode');
  }
  if (
    existsSync(join(cwd, '.autoclaw')) ||
    existsSync(join(cwd, 'skills', 'ui-ux-pro-max', 'SKILL.md')) ||
    // Global installs (`--global`) go to ~/.openclaw-autoclaw/skills/.
    existsSync(join(cwd, '.openclaw-autoclaw', 'skills', 'ui-ux-pro-max'))
  ) {
    detected.push('autoclaw');
  }
  if (existsSync(join(cwd, '.kimi-code'))) {
    detected.push('kimi');
  }
  if (existsSync(join(cwd, '.minimax'))) {
    detected.push('minimax');
  }
  if (existsSync(join(cwd, '.amazonq'))) {
    detected.push('amazonq');
  }

  // Suggest based on what's detected
  let suggested: AIType | null = null;
  if (detected.length === 1) {
    suggested = detected[0];
  } else if (
    hasSharedAgentsDir &&
    detected.length === AGENTS_SHARED_TYPES.length &&
    detected.every(type => AGENTS_SHARED_TYPES.includes(type))
  ) {
    // Platforms share `.agents`; avoid suggesting an install for every AI.
    suggested = 'codex';
  } else if (detected.length > 1) {
    suggested = 'all';
  }

  return { detected, suggested };
}

export function getAITypeDescription(aiType: AIType): string {
  switch (aiType) {
    case 'claude':
      return 'Claude Code (.claude/skills/)';
    case 'cursor':
      return 'Cursor (.cursor/skills/)';
    case 'windsurf':
      return 'Windsurf (.windsurf/skills/ locally, ~/.codeium/windsurf/skills/ globally)';
    case 'antigravity':
      return 'Antigravity (.agents/skills/)';
    case 'copilot':
      return 'GitHub Copilot (.github/skills/)';
    case 'kiro':
      return 'Kiro (.kiro/steering/)';
    case 'codex':
      return 'Codex (.agents/skills/)';
    case 'roocode':
      return 'RooCode (.roo/skills/)';
    case 'qoder':
      return 'Qoder (.qoder/skills/)';
    case 'gemini':
      return 'Gemini CLI (.gemini/skills/)';
    case 'trae':
      return 'Trae (.trae/skills/)';
    case 'opencode':
      return 'OpenCode (.opencode/skills/ locally, ~/.config/opencode/skills/ globally)';
    case 'continue':
      return 'Continue (.continue/skills/)';
    case 'codebuddy':
      return 'CodeBuddy (.codebuddy/skills/)';
    case 'droid':
      return 'Droid (Factory) (.factory/skills/)';
    case 'kilocode':
      return 'KiloCode (.kilocode/skills/)';
    case 'warp':
      return 'Warp (.warp/skills/)';
    case 'augment':
      return 'Augment (.augment/skills/)';
    case 'codewhale':
      return 'CodeWhale (.codewhale/skills/)';
    case 'zcode':
      return 'ZCode (.zcode/skills/)';
    case 'kimi':
      return 'Kimi Code (.kimi-code/skills/)';
    case 'minimax':
      return 'MiniMax Code (.minimax/skills/)';
    case 'amazonq':
      return 'Amazon Q Developer (.amazonq/rules/)';
    case 'openclaw':
      return 'OpenClaw (.agents/skills/)';
    case 'autoclaw':
      return 'AutoClaw (skills/ locally, ~/.openclaw-autoclaw/skills/ globally)';
    case 'universal':
      return 'Universal (.agents/skills/)';
    case 'all':
      return 'All AI assistants';
  }
}
