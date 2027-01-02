/* Regression tests for the repository containment guard in sync-assets.mjs (#864).

assertInsideRepo() used `resolvedPath.startsWith(repoRoot)`, which admits
sibling directories whose names begin with the repository name (e.g.
/work/repo-backup when repoRoot is /work/repo). Since syncDir() deletes its
target before writing, that guard is the only barrier against writes outside
the checkout.
*/

import assert from 'node:assert/strict';
import { join, resolve } from 'node:path';
import { tmpdir } from 'node:os';
import test from 'node:test';

import { assertInsideRepo } from '../../cli/scripts/sync-assets.mjs';

const ROOT = resolve(join(tmpdir(), 'uipro-repo-boundary'));

test('accepts the repo root and descendants', () => {
  assert.equal(assertInsideRepo(ROOT, ROOT), ROOT);
  const asset = join(ROOT, 'cli', 'assets', 'data', 'styles.csv');
  assert.equal(assertInsideRepo(asset, ROOT), asset);
  // A path that climbs out and back in still resolves inside the repo.
  const roundTrip = join(ROOT, 'cli', '..', 'cli', 'assets');
  assert.equal(assertInsideRepo(roundTrip, ROOT), join(ROOT, 'cli', 'assets'));
});

test('rejects sibling directories sharing the repo name prefix', () => {
  const sibling = `${ROOT}-backup`;
  assert.throws(
    () => assertInsideRepo(join(sibling, 'cli', 'assets'), ROOT),
    /outside repository/
  );
  assert.throws(
    () => assertInsideRepo(`${ROOT}2/assets`, ROOT),
    /outside repository/
  );
});

test('rejects parent traversal and unrelated absolute paths', () => {
  assert.throws(
    () => assertInsideRepo(join(ROOT, '..', 'outside'), ROOT),
    /outside repository/
  );
  assert.throws(
    () => assertInsideRepo(join(tmpdir(), 'somewhere-else'), ROOT),
    /outside repository/
  );
});
