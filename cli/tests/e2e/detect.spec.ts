import { expect, test } from '@playwright/test';
import { mkdir, mkdtemp, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { detectAIType, getAITypeDescription } from '../../src/utils/detect.js';

test('a sole .agents directory detects every consumer and still suggests codex', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-detect-agents-'));
  await mkdir(join(scratch, '.agents'));

  const { detected, suggested } = detectAIType(scratch);

  // All four .agents consumers are detected, OpenClaw included.
  expect(detected).toEqual(['antigravity', 'codex', 'universal', 'openclaw']);
  // The shared folder must not degrade the suggestion to "all" now that a
  // fourth consumer exists — it stays on the .agents-family default.
  expect(suggested).toBe('codex');
});

test('openclaw has a platform description', async () => {
  expect(getAITypeDescription('openclaw')).toBe('OpenClaw (.agents/skills/)');
});

test('a sole .autoclaw directory detects and suggests autoclaw', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-detect-autoclaw-'));
  await mkdir(join(scratch, '.autoclaw'));

  const { detected, suggested } = detectAIType(scratch);

  expect(detected).toEqual(['autoclaw']);
  expect(suggested).toBe('autoclaw');
});

test('autoclaw has a platform description', async () => {
  expect(getAITypeDescription('autoclaw')).toBe(
    'AutoClaw (skills/ locally, ~/.openclaw-autoclaw/skills/ globally)'
  );
});

test('an installed skills/ui-ux-pro-max directory detects autoclaw', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-detect-autoclaw-skills-'));
  await mkdir(join(scratch, 'skills', 'ui-ux-pro-max'), { recursive: true });
  await writeFile(join(scratch, 'skills', 'ui-ux-pro-max', 'SKILL.md'), '---\nname: ui-ux-pro-max\n---\n');

  const { detected, suggested } = detectAIType(scratch);

  expect(detected).toEqual(['autoclaw']);
  expect(suggested).toBe('autoclaw');
});

test('a global AutoClaw install under ~/.openclaw-autoclaw detects autoclaw', async () => {
  // `uipro init --ai autoclaw --global` installs into the home directory's
  // .openclaw-autoclaw/skills/, and `uninstall --global` detects from there.
  const home = await mkdtemp(join(tmpdir(), 'uipro-detect-autoclaw-global-'));
  await mkdir(join(home, '.openclaw-autoclaw', 'skills', 'ui-ux-pro-max'), { recursive: true });
  await writeFile(
    join(home, '.openclaw-autoclaw', 'skills', 'ui-ux-pro-max', 'SKILL.md'),
    '---\nname: ui-ux-pro-max\n---\n'
  );

  const { detected, suggested } = detectAIType(home);

  expect(detected).toEqual(['autoclaw']);
  expect(suggested).toBe('autoclaw');
});
