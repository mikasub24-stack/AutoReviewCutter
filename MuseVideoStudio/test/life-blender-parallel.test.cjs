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
  if(process.env.FAKE_FAIL_ONCE && !fs.existsSync(process.env.FAKE_FAIL_ONCE)){fs.writeFileSync(process.env.FAKE_FAIL_ONCE,'');console.error('gpu lost');process.exit(5);}
  let ran=0;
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
  if(process.env.FAKE_EVENTS) fs.writeFileSync(path.join(dir,'events.json'),JSON.stringify([{t:0.2,kind:'engine',seconds:1.25}]));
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

test('cảnh 3D nặng (chiến tranh): tự động tối đa 2 cửa sổ vẽ để không tràn bộ nhớ card đồ họa; chọn tay thì giữ nguyên', () => {
  const ranges = frameRanges(timeline(8), 20);   // 12 giây × 20 khung = 240 khung (đủ dài để chia cửa sổ)
  assert.equal(pickWorkers(0, ranges, { cpus: 16, freeGb: 64, heavy: true }), 2);
  assert.equal(pickWorkers(0, ranges, { cpus: 16, freeGb: 64 }), 4);
  assert.equal(pickWorkers(0, ranges, { cpus: 2, freeGb: 64, heavy: true }), 1);
  assert.equal(pickWorkers(5, ranges, { cpus: 16, freeGb: 64, heavy: true }), 5);
});

test('tiếp tục sau khi dừng: cảnh đã vẽ xong (skip) không bị vẽ lại, khung vẫn ra đúng thứ tự dù có khoảng trống ở giữa', async t => {
  const { work, launch, calls } = await setup(t);
  const tl = timeline(20), fps = 8;
  const ranges = frameRanges(tl, fps);
  const skip = [0, 1, 2, 7, 8, 19];
  const expected = ranges.filter(r => !skip.includes(r.i)).flatMap(r => Array.from({ length: r.end - r.start + 1 }, (_, k) => r.start + k));
  for (const workers of [1, 2, 4]) {
    for (const slow of ['', '2']) {
      process.env.FAKE_SLOW = slow;
      calls.length = 0;
      const specs = [];
      const run = createBlenderFrames(() => ({}), { resolveBlender: async () => 'blender', launch: (exe, args, o) => { specs.push(JSON.parse(require('node:fs').readFileSync(args[args.indexOf('--') + 1], 'utf8'))); return launch(exe, args, o); }, cpus: 16, freeGb: 64 });
      const got = await collect(run, { timeline: tl, fps, dir: work, workers, skip });
      assert.deepEqual(got, expected, `workers=${workers} slow=${slow}`);
      const asked = specs.flatMap(s => s.only);
      assert.ok(asked.every(i => !skip.includes(i)), 'không được nhờ Blender vẽ cảnh đã xong');
      assert.deepEqual([...new Set(asked)].sort((a, b) => a - b), ranges.map(r => r.i).filter(i => !skip.includes(i)));
      assert.ok(specs.every(s => s.only.every((v, k) => !k || v === s.only[k - 1] + 1)), 'mỗi lần chạy chỉ gồm các cảnh liền nhau (khung liền nhau)');
      assert.deepEqual((await fs.readdir(work)).filter(x => x.startsWith('blender-')), []);
    }
  }
  delete process.env.FAKE_SLOW;
});

test('tiếp tục sau khi dừng: tất cả cảnh đã xong thì không chạy Blender; skip rỗng giữ nguyên cách cũ (một tiến trình, không lọc cảnh)', async t => {
  const { work, launch, calls } = await setup(t);
  const tl = timeline(5), fps = 8, all = frameRanges(tl, fps).map(r => r.i);
  const run = createBlenderFrames(() => ({}), { resolveBlender: async () => 'blender', launch, cpus: 16, freeGb: 64 });
  assert.deepEqual(await collect(run, { timeline: tl, fps, dir: work, workers: 2, skip: all }), []);
  assert.equal(calls.length, 0);
  const got = await collect(run, { timeline: tl, fps, dir: work, workers: 1, skip: [] });
  assert.equal(got.length, Math.ceil(tl.total * fps)); assert.equal(calls.length, 1);
});

test('thư mục lưu lính nền (cacheDir) đi vào bản mô tả gửi cho Blender; không có thì không thêm', async t => {
  const { work, launch } = await setup(t);
  const seen = [];
  const run = createBlenderFrames(() => ({}), { resolveBlender: async () => 'blender', launch: (exe, args, o) => { seen.push(JSON.parse(require('node:fs').readFileSync(args[args.indexOf('--') + 1], 'utf8'))); return launch(exe, args, o); }, cpus: 16, freeGb: 64 });
  await collect(run, { timeline: timeline(4), fps: 8, dir: work, workers: 2, cacheDir: path.join(work, 'linh-nen') });
  assert.ok(seen.length > 0 && seen.every(s => s.crowdCache === path.join(work, 'linh-nen')));
  seen.length = 0;
  await collect(run, { timeline: timeline(4), fps: 8, dir: work, workers: 2 });
  assert.ok(seen.length > 0 && seen.every(s => !('crowdCache' in s)));
});

test('Live3D: số tiến trình tự động theo VRAM, người dùng chọn cũng không vượt VRAM', () => {
  const {pickWorkers,isLive3D} = require('../src/life-blender.cjs');
  const R = Array.from({length:16},(_,i)=>({i,start:i*100+1,end:i*100+100}));
  const L = (req, vramGb) => pickWorkers(req, R, {cpus:16, freeGb:24, live3d:true, vramGb});
  assert.equal(L(0,null), 2);   // không đọc được VRAM: 2
  assert.equal(L(0,4), 2);
  assert.equal(L(0,8), 4);
  assert.equal(L(0,24), 4);     // tối đa 4 khi tự động
  assert.equal(L(6,4), 3);      // chọn 6 trên card 4 GB: giữ ở 3
  assert.equal(L(6,24), 6);
  assert.equal(pickWorkers(0, R, {cpus:16, freeGb:24, live3d:true, vramGb:8}) <= 4, true);
  assert.equal(isLive3D('C:\\Tools\\Live3D\\Live3D.exe'), true);
  assert.equal(isLive3D('C:\\Program Files\\Blender\\blender.exe'), false);
});

test('Live3D thoát mà chưa ra khung nào: tự mở lại một lần rồi vẽ tiếp; sự kiện âm thanh được gửi lên', async t => {
  const { dir, work, launch } = await setup(t);
  const tl = timeline(4), fps = 8, expected = Math.ceil(tl.total * fps);
  process.env.FAKE_FAIL_ONCE = path.join(dir, 'failed-once'); process.env.FAKE_EVENTS = '1';
  try {
    const infos = [];
    const run = createBlenderFrames(() => ({}), { resolveBlender: async () => 'C:/Tools/Live3D.exe', launch, cpus: 16, freeGb: 64, readVram: async () => 8 });
    const got = await collect(run, { timeline: tl, fps, dir: work, workers: 1, onInfo: i => infos.push(i) });
    assert.deepEqual(got, Array.from({ length: expected }, (_, i) => i + 1));
    assert.ok(infos.some(i => i.restarts === 1));
    assert.ok(infos.some(i => Array.isArray(i.events) && i.events[0].kind === 'engine'));
    assert.equal(infos[0].engine, 'Live3D');
  } finally { delete process.env.FAKE_FAIL_ONCE; delete process.env.FAKE_EVENTS; }
});

test('Live3D lỗi hai lần liền: báo lỗi Live3D, không lặp mãi', async t => {
  const { work, launch } = await setup(t);
  process.env.FAKE_FAIL = '0';
  try {
    const run = createBlenderFrames(() => ({}), { resolveBlender: async () => 'Live3D.exe', launch, cpus: 16, freeGb: 64, readVram: async () => 8 });
    await assert.rejects(collect(run, { timeline: timeline(2), fps: 8, dir: work, workers: 1 }), /Live3D chưa dựng xong/);
  } finally { delete process.env.FAKE_FAIL; }
});
