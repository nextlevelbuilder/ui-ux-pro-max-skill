#!/usr/bin/env node
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const SEMVER = /^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$/;

export const MANIFESTS = [
  'skill.json',
  '.claude-plugin/plugin.json',
  '.claude-plugin/marketplace.json',
  'cli/package.json',
  'cli/package-lock.json',
];

export function validateVersion(version) {
  if (typeof version !== 'string' || !SEMVER.test(version)) {
    throw new Error(
      `Invalid version ${JSON.stringify(version)}: expected semver without a leading v (e.g. 2.16.0)`
    );
  }
}

export function updateManifestData(relativePath, data, version) {
  if (relativePath === '.claude-plugin/marketplace.json') {
    if (data.metadata) data.metadata.version = version;
    if (Array.isArray(data.plugins)) {
      for (const item of data.plugins) item.version = version;
    }
    return;
  }
  data.version = version;
  if (relativePath === 'cli/package-lock.json' && data.packages?.['']) {
    data.packages[''].version = version;
  }
}

function serializeLike(original, data) {
  const indent = original.match(/\n([ \t]+)"/)?.[1] ?? '  ';
  const eol = original.includes('\r\n') ? '\r\n' : '\n';
  const trailing = original.endsWith(eol) ? eol : '';
  return JSON.stringify(data, null, indent).replace(/\n/g, eol) + trailing;
}

export function syncReleaseVersion(version, root = ROOT) {
  validateVersion(version);
  for (const relativePath of MANIFESTS) {
    const fullPath = resolve(root, relativePath);
    let original;
    try {
      original = readFileSync(fullPath, 'utf8');
    } catch (err) {
      // The CLI lockfile is optional; every other manifest is required.
      if (err.code === 'ENOENT' && relativePath === 'cli/package-lock.json') continue;
      throw err;
    }
    const data = JSON.parse(original);
    updateManifestData(relativePath, data, version);
    const next = serializeLike(original, data);
    if (next !== original) writeFileSync(fullPath, next);
  }
}

export function main(argv = process.argv.slice(2)) {
  const version = argv[0];
  if (!version) {
    console.error('Usage: node scripts/sync-release-version.mjs <version>');
    return 1;
  }
  try {
    syncReleaseVersion(version);
  } catch (err) {
    console.error(err.message);
    return 1;
  }
  console.log(`Synced release version ${version} across skill, plugin, marketplace, and CLI manifests.`);
  return 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  process.exitCode = main();
}
