const { mkdtemp, rm } = require('node:fs/promises');
const { execFileSync } = require('node:child_process');
const assert = require('node:assert/strict');
const os = require('node:os');
const path = require('node:path');
const { createBlenderRuntime, VERSION, FOLDER } = require('../src/life-blender-install.cjs');
const { findBlender } = require('../src/life-blender.cjs');

async function verify() {
  assert.equal(process.platform, 'win32');
  const root = await mkdtemp(path.join(os.tmpdir(), 'Muse Blender test '));
  try {
    const options = { root, configured: () => '', locate: file => file ? findBlender(file) : Promise.reject(Error('No preinstalled Blender in this test')) };
    const runtime = createBlenderRuntime(options);
    let last = '';
    const exe = await runtime.prepare({ report(stage, pct) {
      const step = stage + ' ' + Math.floor(pct / 10) * 10;
      if (step !== last) console.log('Blender setup:', last = step);
    } });
    assert.equal(exe, path.join(root, FOLDER, 'blender.exe'));
    assert.match(execFileSync(exe, ['--version'], { encoding: 'utf8', timeout: 15000 }), new RegExp('Blender ' + VERSION.replaceAll('.', '\\.')));
    const nextLaunch = createBlenderRuntime({ ...options, download: () => assert.fail('Blender must be reused without downloading on next launch') });
    assert.equal(await nextLaunch.prepare(), exe);
  } finally { await rm(root, { recursive: true, force: true, maxRetries: 3 }); }
}
verify().catch(err => { console.error(err); process.exitCode = 1; });
