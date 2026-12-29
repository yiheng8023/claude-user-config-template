// Claude Code statusLine: model | dir | git branch(+dirty) | context | effort | output style
const fs = require('fs');
const os = require('os');
const path = require('path');
const cp = require('child_process');
const crypto = require('crypto');

let raw = '';
try { raw = fs.readFileSync(0, 'utf8'); } catch (e) {}
let d = {};
try { d = JSON.parse(raw || '{}'); } catch (e) {}

const model = (d.model && (d.model.display_name || d.model.id)) || 'Claude';
const cwd = (d.workspace && (d.workspace.current_dir || d.workspace.project_dir)) || d.cwd || process.cwd();
const dir = path.basename(cwd) || cwd;
const style = (d.output_style && d.output_style.name) || '';
const ctx = d.context_window || {};
const effort = (d.effort && d.effort.level) || '';

let branch = '';
let dirty = '';
try {
  // One git call per 3s per cwd; the status line redraws far more often than that.
  const key = crypto.createHash('sha1').update(cwd).digest('hex').slice(0, 12);
  const cacheFile = path.join(os.tmpdir(), 'claude-statusline-' + key + '.json');
  let cached = null;
  try { cached = JSON.parse(fs.readFileSync(cacheFile, 'utf8')); } catch (e) {}
  if (cached && Date.now() - cached.at < 3000) {
    branch = cached.branch || '';
    dirty = cached.dirty || '';
  } else {
    const out = cp.execFileSync(
      'git',
      ['--no-optional-locks', 'status', '--porcelain=v2', '--branch'],
      {
        cwd,
        stdio: ['ignore', 'pipe', 'ignore'],
        timeout: 800,
        windowsHide: true,
      }
    ).toString('utf8');
    const lines = out.split('\n');
    const head = lines.find((l) => l.startsWith('# branch.head '));
    branch = head ? head.slice('# branch.head '.length).trim() : '';
    dirty = lines.some((l) => l && !l.startsWith('#')) ? '*' : '';
    try { fs.writeFileSync(cacheFile, JSON.stringify({ at: Date.now(), branch, dirty })); } catch (e) {}
  }
} catch (e) {}

const C = (s, c) => `\x1b[${c}m${s}\x1b[0m`;
let out = C(model, '36') + C(' | ', '90') + C(dir, '33');
if (branch) out += C(' | ', '90') + C('⎇ ' + branch + dirty, dirty ? '31' : '32');

if (Number.isFinite(ctx.used_percentage)) {
  const pct = Math.round(ctx.used_percentage);
  const color = pct >= 85 ? '31' : pct >= 70 ? '33' : '32';
  out += C(' | ', '90') + C('ctx ' + pct + '%', color);
}

const size = ctx.context_window_size;
if (Number.isFinite(size) && size > 0) {
  const sizeLabel = size >= 1000000
    ? (size / 1000000).toFixed(1) + 'M'
    : Math.round(size / 1000) + 'K';
  out += C(' | ', '90') + C('window ' + sizeLabel, '36');
}
if (effort) out += C(' | ', '90') + C('effort ' + effort, '35');
if (style && style !== 'default') out += C(' | ', '90') + C(style, '35');
process.stdout.write(out);
