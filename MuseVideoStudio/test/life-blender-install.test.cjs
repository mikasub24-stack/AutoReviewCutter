const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { createBlenderRuntime, downloadArchive, FOLDER } = require('../src/life-blender-install.cjs');

async function temp(t) {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'life-runtime-'));
  t.after(() => fs.rm(root, { recursive: true, force: true }));
  return root;
}

test('official payload is streamed, verified, and rejects corrupted or partial downloads', async t => {
  const root = await temp(t), payload = Buffer.from('zip content'), points = [];
  const digest = createHash('sha256').update(payload).digest('hex');
  const opts = { size: payload.length, digest, report: (_stage, p) => points.push(p) };
  await downloadArchive('https://example.invalid', path.join(root, 'good'), {
    ...opts, fetchFn: async () => new Response(payload)
  });
  assert.deepEqual(points, [100]);
  assert.deepEqual(await fs.readFile(path.join(root, 'good')), payload);
  for (const [i, data] of [Buffer.alloc(payload.length), payload.subarray(0, 2)].entries()) {
    await assert.rejects(downloadArchive('https://example.invalid', path.join(root, 'bad'+i), {
      ...opts, fetchFn: async () => new Response(data)
    }), /SHA-256/);
  }
});

test('new user tries backup source, installs to user data once and can reuse with network off', async t => {
  const root = await temp(t), calls = [];
  const locate = async candidate => {
    if (!candidate) throw Error('not installed');
    await fs.access(candidate);
    return candidate;
  };
  const runtime = createBlenderRuntime({
    root, configured: () => '', platform: 'win32', arch: 'x64', locate,
    download: async (url, dest) => {
      calls.push(url);
      await fs.writeFile(dest, 'fixture', { flags: 'wx' });
      if (calls.length === 1) throw Error('primary unavailable');
    },
    extract: async (_archive, dest) => {
      const engine = path.join(dest, FOLDER, 'blender.exe');
      await fs.mkdir(path.dirname(engine));
      await fs.writeFile(engine, 'fixture');
    },
  });
  const points = [];
  const exe = await runtime.prepare({ report: (stage, pct) => points.push([stage, pct]) });
  assert.deepEqual(points, [['download', 0], ['retry', 0], ['extract', 100], ['check', 100]]);
  assert.deepEqual(await fs.readdir(root), [FOLDER]);
  assert.equal(exe, path.join(root, FOLDER, 'blender.exe'));
  assert.equal(await runtime.executable(), exe);
  assert.equal(await createBlenderRuntime({ root, configured: () => '', locate, download: () => assert.fail('cannot redownload') }).prepare(), exe);
  assert.equal(calls.length, 2);
});

test('cancellation leaves no partial engine and leaves existing caller-provided Blender alone', async t => {
  const root = await temp(t), c = new AbortController();
  const runtime = createBlenderRuntime({
    root, configured: () => '', platform: 'win32', arch: 'x64',
    locate: async () => { throw Error('not installed'); },
    download: async (_url, dest) => { await fs.writeFile(dest, 'partial'); c.abort(); throw c.signal.reason; },
    extract: () => assert.fail('must not extract'),
  });
  await assert.rejects(runtime.prepare({ signal: c.signal }), { name: 'AbortError' });
  assert.deepEqual(await fs.readdir(root), []);
  const other = path.join(root, 'existing.exe');
  const external = createBlenderRuntime({ root, configured: () => other, locate: async file => file, download: () => assert.fail() });
  assert.equal(await external.prepare(), other);
});
