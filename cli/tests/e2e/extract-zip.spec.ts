import { expect, test } from '@playwright/test';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { extractZip } from '../../src/utils/extract.js';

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
