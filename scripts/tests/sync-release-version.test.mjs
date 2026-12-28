/* Regression tests for scripts/sync-release-version.mjs (#862).

The sync script used to parse each manifest with JSON.parse but then apply
regexes to the raw text, so only the first plugin's version was written while
the updater intended to bump every plugin. It also accepted a leading `v` tag
and wrote invalid semver into every manifest.
*/

import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, unlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

import { MANIFESTS, main, syncReleaseVersion, validateVersion } from '../sync-release-version.mjs';

const REPO = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');

function fixtureRoot() {
  const root = mkdtempSync(join(tmpdir(), 'uipro-release-sync-'));
  for (const rel of MANIFESTS) {
    const dest = join(root, rel);
    mkdirSync(dirname(dest), { recursive: true });
    writeFileSync(dest, readFileSync(join(REPO, rel)));
  }
  return root;
}

function readJson(root, rel) {
  return JSON.parse(readFileSync(join(root, rel), 'utf8'));
}

test('updates every manifest field including every plugin entry', (t) => {
  const root = fixtureRoot();
  t.after(() => rmSync(root, { recursive: true, force: true }));

  const marketplacePath = join(root, '.claude-plugin/marketplace.json');
  const marketplace = JSON.parse(readFileSync(marketplacePath, 'utf8'));
  marketplace.plugins.push({ name: 'second-plugin', version: '2.15.0' });
  writeFileSync(marketplacePath, JSON.stringify(marketplace, null, 2) + '\n');

  syncReleaseVersion('2.16.0', root);

  assert.equal(readJson(root, 'skill.json').version, '2.16.0');
  assert.equal(readJson(root, '.claude-plugin/plugin.json').version, '2.16.0');
  assert.equal(readJson(root, 'cli/package.json').version, '2.16.0');
  assert.equal(readJson(root, 'cli/package-lock.json').version, '2.16.0');
  assert.equal(readJson(root, 'cli/package-lock.json').packages[''].version, '2.16.0');

  const updated = readJson(root, '.claude-plugin/marketplace.json');
  assert.equal(updated.metadata.version, '2.16.0');
  for (const plugin of updated.plugins) {
    assert.equal(plugin.version, '2.16.0', `plugin ${plugin.name} stayed stale`);
  }
});

test('preserves the original indentation, line endings and trailing newline', (t) => {
  const root = fixtureRoot();
  t.after(() => rmSync(root, { recursive: true, force: true }));

  syncReleaseVersion('2.16.0', root);

  for (const rel of MANIFESTS) {
    const original = readFileSync(join(REPO, rel), 'utf8');
    const next = readFileSync(join(root, rel), 'utf8');
    assert.match(next, /\n  "/, `${rel}: lost 2-space indent`);
    assert.ok(!next.includes('\r\n'), `${rel}: unexpected CRLF`);
    assert.ok(next.endsWith('\n'), `${rel}: lost trailing newline`);
    assert.equal(
      next.split('\n').length,
      original.split('\n').length,
      `${rel}: line count drifted (regex/format rewrite)`
    );
  }
});

test('does not rewrite a version-like string inside a description', (t) => {
  const root = fixtureRoot();
  t.after(() => rmSync(root, { recursive: true, force: true }));

  const pluginPath = join(root, '.claude-plugin/plugin.json');
  const plugin = JSON.parse(readFileSync(pluginPath, 'utf8'));
  plugin.description = 'Keeps a literal "version": "9.9.9" in prose.';
  writeFileSync(pluginPath, JSON.stringify(plugin, null, 2) + '\n');

  syncReleaseVersion('2.16.0', root);

  assert.equal(
    readJson(root, '.claude-plugin/plugin.json').description,
    'Keeps a literal "version": "9.9.9" in prose.'
  );
});

test('rejects a leading v or invalid semver before touching any file', (t) => {
  const root = fixtureRoot();
  t.after(() => rmSync(root, { recursive: true, force: true }));

  for (const invalid of ['v2.16.0', '2.16', '', 'latest']) {
    assert.throws(() => syncReleaseVersion(invalid, root), /Invalid version/);
    for (const rel of MANIFESTS) {
      assert.equal(
        readFileSync(join(root, rel), 'utf8'),
        readFileSync(join(REPO, rel), 'utf8'),
        `${rel} changed despite rejected version ${invalid}`
      );
    }
  }
  assert.doesNotThrow(() => validateVersion('2.16.0-beta.1+build.7'));
});

test('tolerates a missing CLI lockfile and reports bad CLI usage', (t) => {
  const root = fixtureRoot();
  t.after(() => rmSync(root, { recursive: true, force: true }));

  unlinkSync(join(root, 'cli/package-lock.json'));
  assert.doesNotThrow(() => syncReleaseVersion('2.16.0', root));
  assert.equal(main([]), 1);
});
