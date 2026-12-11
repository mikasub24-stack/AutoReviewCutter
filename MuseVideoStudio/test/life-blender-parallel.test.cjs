// Blender chay nhieu tien trinh: khung hinh ra DUNG thu tu, loi 1 tien trinh dung het, 1 tien trinh = nhu truoc.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { createBlenderFrames, frameRanges, pickWorkers } = require('../src/life-blender.cjs');

// Blender gia: doc spec nhu life-blender.py (chi dung canh trong `only`), ghi anh JPEG gia va in MUSE_FRAME n.
const FAKE = `
const fs=require('fs'),path=require('path');
const [spec,dir]=process.argv.slice(process.argv.indexOf('--')+1);
const T=JSON.parse(fs.readFileSync(spec,'utf8'));
const fps=T.fps,last=T.scenes.length-1;
(async()=>{
  let ran=0;
  if(process.env.FAKE_GPU) console.log('MUSE_GPU '+process.env.FAKE_GPU);
  for(let i=0;i<T.scenes.length;i++){
    if('only' in T && !T.only.includes(i)) continue;
    const sc=T.scenes[i];
    const start=Math.ceil(sc.t0*fps-1e-7)+1,end=Math.ceil((i===last?T.total:sc.t1)*fps-1e-7);
    if(process.env.FAKE_FAIL && Number(process.env.FAKE_FAIL)===i){console.error('boom scene '+i);process.exit(3);}
    if(process.env.FAKE_SLOW && i<Number(process.env.FAKE_SLOW)) await new Promise(r=>setTimeout(r,120));
    for(let n=start;n<=end;n++){
      const b=Buffer.alloc(8);b[0]=255;b[1]=216;b.writeUInt32BE(n,2);
      fs.writeFileSync(path.join(dir,String(n).padStart(7,'0')+'.jpg'),b);
      console.log('MUSE_FRAME '+n);
    }
    ran++;
  }
  console.log('MUSE_DONE');
})();
`;

async function setup(t) {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'life-par-'));
  t.after(() => fs.rm(dir, { recursive: true, force: true }));
  const fake = path.join(dir, 'fake-blender.js');
  await fs.writeFile(fake, FAKE);
  await fs.writeFile(path.join(dir, 'x'), '');
  const calls = [];
  const launch = (exe, args, opts) => { calls.push(args); return spawn(process.execPath, [fake, ...args.slice(args.indexOf('--'))], { ...opts, env: process.env }); };
  const work = path.join(dir, 'work'); await fs.mkdir(work);
  return { dir, work, launch, calls };
}

const scenes = n => Array.from({ length: n }, (_, i) => ({ t0: i * 1.5, t1: (i + 1) * 1.5, place: 'home', tod: 'day', actors: [], captions: [] }));
const timeline = n => ({ W: 640, H: 360, total: n * 1.5, visualSeed: 1, scenes: scenes(n) });

async function collect(run, args) {
  const got = [];
  await run({ ...args, onFrame: async b => { got.push(b.readUInt32BE(2)); } });
  return got;
}

test('frames leave in order whatever the worker count or speed', async t => {
  const { work, launch, calls } = await setup(t);
  const tl = timeline(20), fps = 8, expected = Math.ceil(tl.total * fps);
  for (const workers of [1, 2, 4]) {
    for (const slow of ['', '1', '3']) {
      process.env.FAKE_SLOW = slow;
      calls.length = 0;
      const infos = [];
      const run = createBlenderFrames(() => ({}), { resolveBlender: async () => 'blender', launch, cpus: 16, freeGb: 64 });
      const got = await collect(run, { timeline: tl, fps, dir: work, workers, onInfo: i => infos.push(i) });
      assert.deepEqual(got, Array.from({ length: expected }, (_, i) => i + 1), `workers=${workers} slow=${slow}`);
      assert.equal(infos[0].workers, workers);
      if (workers === 1) assert.equal(calls.length, 1);
      else assert.ok(calls.length > 1);
      assert.deepEqual((await fs.readdir(work)).filter(x => x.startsWith('blender-')), []);
    }
  }
  delete process.env.FAKE_SLOW;
});

test('one worker is the old single run: one process, no scene filter in the spec', async t => {
  const { work, launch } = await setup(t);
  const specs = [];
  const run = createBlenderFrames(() => ({}), { resolveBlender: async () => 'blender', launch: (exe, args, o) => { specs.push(args[args.indexOf('--') + 1]); return launch(exe, args, o); } });
  const got = await collect(run, { timeline: timeline(5), fps: 8, dir: work, workers: 1 });
  assert.deepEqual(got, Array.from({ length: Math.ceil(5 * 1.5 * 8) }, (_, i) => i + 1));
  assert.equal(specs.length, 1);
});

test('a failing process stops everything and reports its message', async t => {
  const { work, launch } = await setup(t);
  process.env.FAKE_FAIL = '7';
  try {
    const run = createBlenderFrames(() => ({}), { resolveBlender: async () => 'blender', launch, cpus: 16, freeGb: 64 });
    await assert.rejects(run({ timeline: timeline(20), fps: 8, dir: work, workers: 3, onFrame: async () => {} }), /Blender chưa dựng xong[\s\S]*boom scene 7/);
    assert.deepEqual((await fs.readdir(work)).filter(x => x.startsWith('blender-')), []);
  } finally { delete process.env.FAKE_FAIL; }
});

test('stop from the consumer ends the run with an abort', async t => {
  const { work, launch } = await setup(t);
  const run = createBlenderFrames(() => ({}), { resolveBlender: async () => 'blender', launch, cpus: 16, freeGb: 64 });
  let n = 0;
  await assert.rejects(run({ timeline: timeline(20), fps: 8, dir: work, workers: 3, onFrame: async () => (++n === 5 ? { stop: true } : undefined) }), e => e.name === 'AbortError');
  assert.deepEqual((await fs.readdir(work)).filter(x => x.startsWith('blender-')), []);
});

test('worker count: short or still renders stay single, auto follows cpu and memory, user value is capped', () => {
  const ranges = frameRanges(timeline(20), 8);
  assert.equal(ranges.length, 20);
  assert.equal(pickWorkers(0, frameRanges(timeline(1), 8)), 1);
  assert.equal(pickWorkers(0, ranges, { cpus: 16, freeGb: 64 }), 4);
  assert.equal(pickWorkers(0, ranges, { cpus: 4, freeGb: 64 }), 2);
  assert.equal(pickWorkers(0, ranges, { cpus: 16, freeGb: 4 }), 1);
  assert.equal(pickWorkers(12, ranges, { cpus: 2, freeGb: 1 }), 6);
  assert.equal(pickWorkers(3, ranges), 3);
});

test('the scene filter is in the Blender script and keeps indices (shots use the scene number)', async () => {
  const py = await fs.readFile(path.join(__dirname, '../src/life-blender.py'), 'utf8');
  assert.match(py, /if 'only' in T and i not in T\['only'\]:continue/);
  assert.ok(py.indexOf("if 'only' in T") < py.indexOf('M.clear()'));
});

test('the GPU line printed by Blender reaches onInfo and never counts as a frame or a window', async t => {
  const { work, launch } = await setup(t);
  process.env.FAKE_GPU = 'NVIDIA | NVIDIA GeForce RTX 3060/PCIe/SSE2 | 4.5.0 NVIDIA 560.94';
  t.after(() => { delete process.env.FAKE_GPU; });
  const run = createBlenderFrames(() => ({}), { resolveBlender: () => 'fake', launch, cpus: 4, freeGb: 16 });
  const info = [], got = [];
  await run({ timeline: timeline(4), fps: 8, dir: work, workers: 2, onInfo: i => info.push(i), onFrame: async b => { got.push(b.readUInt32BE(2)); } });
  assert.equal(got.length, Math.ceil(4 * 1.5 * 8));
  assert.ok(info.some(i => i.gpu && /RTX 3060/.test(i.gpu)), JSON.stringify(info));
  assert.ok(info.some(i => i.workers >= 1), 'vẫn báo số cửa sổ vẽ');
});
