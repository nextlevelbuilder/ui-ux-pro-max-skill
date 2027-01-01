import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

const script = resolve(dirname(fileURLToPath(import.meta.url)), '..', 'run-python.mjs');

function runWrapper(args) {
  return spawnSync(process.execPath, [script, ...args], {
    encoding: 'utf-8',
    shell: false,
  });
}

test('run-python.mjs propagates a normal successful exit status', () => {
  const result = runWrapper(['-c', 'print("ok")']);
  assert.equal(result.status, 0);
  assert.match(result.stdout, /ok/);
});

test('run-python.mjs propagates a normal non-zero exit status', () => {
  const result = runWrapper(['-c', 'import sys; sys.exit(7)']);
  assert.equal(result.status, 7);
});

test('run-python.mjs exits non-zero when Python is killed by a signal', () => {
  const result = runWrapper([
    '-c',
    'import os, signal; os.kill(os.getpid(), signal.SIGKILL)',
  ]);
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /terminated by signal/i);
});
