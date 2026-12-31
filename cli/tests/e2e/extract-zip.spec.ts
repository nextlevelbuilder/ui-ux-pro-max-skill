import { expect, test } from '@playwright/test';
import { existsSync } from 'node:fs';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { copyFolders, copyFoldersWithNodeFs, extractZip } from '../../src/utils/extract.js';

// A stored zip with one entry, root/a.txt, containing "hello".
const ZIP_BASE64 =
  'UEsDBBQAAAAAAAAAIVCGphA2BQAAAAUAAAAKAAAAcm9vdC9hLnR4dGhlbGxvUEsBAhQAFAAAAAAAAAAhUIamEDYFAAAABQAAAAoAAAAAAAAAAAAAAIABAAAAAHJvb3QvYS50eHRQSwUGAAAAAAEAAQA4AAAALQAAAAAA';

// Paths come from os.tmpdir(), so a user name or folder containing a quote or
// brackets reaches extractZip as-is.
for (const folder of ["O'Brien", 'work [2026]', 'plain dir']) {
  test(`extractZip handles a path containing ${JSON.stringify(folder)}`, async () => {
    const scratch = await mkdtemp(join(tmpdir(), 'uipro-zip-'));
    const base = join(scratch, folder);
    const zipPath = join(base, 'release.zip');
    const destDir = join(base, 'out');
    await mkdir(base, { recursive: true });
    await writeFile(zipPath, Buffer.from(ZIP_BASE64, 'base64'));

    await extractZip(zipPath, destDir);

    expect(await readFile(join(destDir, 'root', 'a.txt'), 'utf8')).toBe('hello');
  });
}

// The fallback used to run `cp -r "${source}/." "${target}"` through a shell,
// so paths with `$` / quotes / backticks were interpreted rather than treated
// literally, and `EXCLUDED_FILES` was not applied at all.
for (const folder of ["O'Brien", 'work [2026] $HOME $(true) "quoted"']) {
  test(`Node-only fallback honors EXCLUDED_FILES with path ${JSON.stringify(folder)}`, async () => {
    const scratch = await mkdtemp(join(tmpdir(), 'uipro-copy-'));
    const base = join(scratch, folder);
    const source = join(base, '.claude', 'skills');
    const target = join(base, 'out', '.claude', 'skills');
    await mkdir(source, { recursive: true });
    await writeFile(join(source, 'SKILL.md'), 'skill');
    await writeFile(join(source, 'settings.local.json'), '{"secret":true}');
    await mkdir(join(source, 'nested'), { recursive: true });
    await writeFile(join(source, 'nested', 'settings.local.json'), '{"secret":true}');

    const filter = (src: string) => !['settings.local.json'].includes(src.split(/[\\/]/).pop() || '');
    await copyFoldersWithNodeFs(source, target, filter);

    expect(await readFile(join(target, 'SKILL.md'), 'utf8')).toBe('skill');
    expect(existsSync(join(target, 'settings.local.json'))).toBe(false);
    expect(existsSync(join(target, 'nested', 'settings.local.json'))).toBe(false);
  });
}

test('copyFolders excludes settings.local.json from the primary copy path', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'uipro-copy-primary-'));
  const source = join(scratch, 'src', '.claude');
  const target = join(scratch, 'dst');
  await mkdir(join(source, 'skills'), { recursive: true });
  await writeFile(join(source, 'skills', 'SKILL.md'), 'skill');
  await writeFile(join(source, 'settings.local.json'), '{"secret":true}');

  const copied = await copyFolders(join(scratch, 'src'), target, 'claude');

  expect(copied).toEqual(['.claude']);
  expect(await readFile(join(target, '.claude', 'skills', 'SKILL.md'), 'utf8')).toBe('skill');
  expect(existsSync(join(target, '.claude', 'settings.local.json'))).toBe(false);
});
