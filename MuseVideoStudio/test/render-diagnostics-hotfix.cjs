const assert = require('node:assert/strict');
const { EventEmitter } = require('node:events');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { PassThrough } = require('node:stream');
const { createBlenderFrames } = require('../src/life-blender.cjs');

async function exercise(dir, invalid) {
  let launched = 0;
  const progress = [], frames = [];
  const render = createBlenderFrames(() => ({}), {
    resolveBlender: async () => 'fixture-renderer',
    launch(_exe, args, { signal }) {
      launched++;
      const worker = new EventEmitter();
      worker.exitCode = null;
      worker.signalCode = null;
      worker.stdout = new PassThrough();
      worker.stderr = new PassThrough();
      function close(code, text = '') {
        if (worker.exitCode !== null) return;
        worker.exitCode = code;
        worker.stdout.end(text);
        worker.stderr.end();
        worker.emit('close', code);
      }
      signal.addEventListener('abort', () => queueMicrotask(() => close(2)), { once: true });
      worker.kill = () => close(2);
      setImmediate(async () => {
        if (invalid) {
          const data = Buffer.from('Uncaught Error: Cảnh 1: kích thước chưa hợp lệ.\n');
          const split = data.indexOf(Buffer.from('ả')) + 1;
          worker.stderr.write(data.subarray(0, split));
          worker.stderr.write(data.subarray(split));
        } else {
          await fs.writeFile(path.join(args.at(-1), '0000001.jpg'), Buffer.from([255, 216, 0]));
          close(0, 'MUSE_FRAME 1\nMUSE_DONE\n');
        }
      });
      return worker;
    }
  });
  const args = { timeline: { scenes: [{ t0: 0, t1: 1 }], total: 1 }, fps: 1, dir,
    onInfo: e => { if (e.renderEvent) progress.push(e.renderEvent); },
    onFrame: (_, i) => frames.push(i) && undefined
  };
  if (invalid) {
    await assert.rejects(render(args), e => e.code === 'LIVE3D_INVALID_SCENE' && /kích thước chưa hợp lệ/.test(e.message));
    assert.match(progress.at(-1), /Không thử lại tự động/);
    assert.deepEqual(frames, []);
  } else {
    await render(args);
    assert.match(progress[0], /Đang nạp/);
    assert.match(progress.at(-1), /Đã vẽ khung đầu/);
    assert.deepEqual(frames, [1]);
  }
  assert.equal(launched, 1);
}
(async () => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'muse-diagnostics-test-'));
  const watchdog = setTimeout(() => { throw Error('Fixture failed to settle'); }, 5000);
  try {
    await exercise(dir, true);
    await exercise(dir, false);
    console.log('PASS: invalid scene terminates; valid fixture reports loading and first frame');
  } finally {
    clearTimeout(watchdog);
    await fs.rm(dir, { recursive: true, force: true });
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
