import { expect, test } from '@playwright/test';
import {
  loadPlatformConfig,
  renderFrontmatter,
  renderSkillFile,
} from '../../src/utils/template.js';

test('frontmatter escapes backslashes, quotes and newlines in YAML scalars', () => {
  const out = renderFrontmatter({
    name: 'C:\\Tools:App',
    note: 'line1\nline2',
    quoted: 'say "hi"',
  });

  expect(out).toBe(
    '---\n' +
      'name: "C:\\\\Tools:App"\n' +
      'note: "line1\\nline2"\n' +
      'quoted: "say \\"hi\\""\n' +
      '---\n'
  );
});

test('frontmatter quotes values that YAML would parse as non-strings or indicators', () => {
  const out = renderFrontmatter({
    enabled: 'true',
    count: '42',
    empty: '',
    tag: '#team',
    list: '[a, b]',
    padded: ' spaced ',
  });

  expect(out).toContain('enabled: "true"');
  expect(out).toContain('count: "42"');
  expect(out).toContain('empty: ""');
  expect(out).toContain('tag: "#team"');
  expect(out).toContain('list: "[a, b]"');
  expect(out).toContain('padded: " spaced "');
});

test('frontmatter leaves plain values and existing platform descriptions intact', async () => {
  expect(renderFrontmatter({ name: 'Demo Brand' })).toBe('---\nname: Demo Brand\n---\n');
  expect(renderFrontmatter(null)).toBe('');

  const claude = await loadPlatformConfig('claude');
  const rendered = await renderSkillFile(claude);
  expect(rendered).toContain('description: "UI/UX design intelligence');
  expect(rendered).toContain('23 stacks."');
});
