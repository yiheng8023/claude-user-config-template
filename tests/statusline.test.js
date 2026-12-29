const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const { stripVTControlCharacters } = require('node:util');

function render(payload) {
  const script = path.join(__dirname, '..', 'statusline.js');
  const output = execFileSync(process.execPath, [script], {
    input: JSON.stringify({ cwd: os.tmpdir(), ...payload }),
    encoding: 'utf8',
  });
  return stripVTControlCharacters(output);
}

test('context usage and model window have distinct labels', () => {
  const output = render({ context_window: { used_percentage: 80, context_window_size: 1000000 } });
  assert.match(output, / \| ctx 80% \| window 1\.0M$/);
});

test('displays the window when a session has no usage yet', () => {
  const output = render({ context_window: { used_percentage: null, context_window_size: 200000 } });
  assert.match(output, / \| window 200K$/);
  assert.doesNotMatch(output, / \| ctx /);
});

test('displays effort level and non-default output style', () => {
  const output = render({
    effort: { level: 'high' },
    output_style: { name: 'concise' },
  });
  assert.match(output, / \| effort high \| concise$/);
});
