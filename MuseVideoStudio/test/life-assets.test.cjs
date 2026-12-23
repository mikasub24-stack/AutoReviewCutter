// Người thật + bối cảnh thật cho truyện chiến tranh: bản cài phải mang đủ tài nguyên, và Blender phải nhận đúng đường dẫn.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const fsp = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { createBlenderFrames } = require('../src/life-blender.cjs');

const root = path.join(__dirname, '..');
const pkg = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'));

test('bản cài đóng gói tài nguyên người thật và bối cảnh ra ngoài asar', () => {
  const rows = pkg.build.extraResources || [];
  for (const name of ['env', 'humans']) {
    const row = rows.find(r => r.to === `life-assets/${name}`);
    assert.ok(row, `thiếu extraResources cho ${name}`);
    assert.equal(row.from, `assets/${name}`);
    assert.ok(fs.existsSync(path.join(root, row.from)));
  }
});

test('đủ 10 người, dữ liệu chuyển động và nền', () => {
  const humans = path.join(root, 'assets', 'humans');
  for (let i = 1; i <= 10; i++) assert.ok(fs.existsSync(path.join(humans, `h${String(i).padStart(2, '0')}.blend`)), `thiếu h${i}`);
  const clips = JSON.parse(fs.readFileSync(path.join(humans, 'clips.json'), 'utf8'));
  for (const n of ['rifle_idle', 'aim', 'crouch_idle', 'crouch_aim', 'walk_rifle', 'walk_crouch']) assert.ok(clips.clips?.[n] || clips[n], `thiếu clip ${n}`);
  for (const d of ['textures', 'hdri', 'models']) assert.ok(fs.existsSync(path.join(root, 'assets', 'env', d)), `thiếu env/${d}`);
  assert.ok(fs.existsSync(path.join(root, 'assets', 'env', 'CREDITS.md')));
});

test('không có tệp .blend1 (bản sao lưu của Blender) trong tài nguyên', () => {
  const walk = d => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]);
  const bad = walk(path.join(root, 'assets')).filter(f => f.endsWith('.blend1'));
  assert.deepEqual(bad, []);
});

test('Blender được chép đủ ba tệp Python và nhận đường dẫn tài nguyên', async () => {
  const dir = await fsp.mkdtemp(path.join(os.tmpdir(), 'muse-assets-'));
  const seen = {};
  const launch = (exe, args) => {
    const spec = args[args.indexOf('--') + 1];
    const script = args.find(a => a.endsWith('life-blender.py'));
    seen.files = fs.readdirSync(path.dirname(script)).sort();
    seen.T = JSON.parse(fs.readFileSync(spec, 'utf8'));
    const out = args[args.indexOf('--') + 2];
    const b = Buffer.alloc(8); b[0] = 255; b[1] = 216;
    fs.writeFileSync(path.join(out, '0000001.jpg'), b);
    return spawn(process.execPath, ['-e', "console.log('MUSE_FRAME 1');console.log('MUSE_DONE')"]);
  };
  const make = createBlenderFrames(() => ({}), { width: 160, height: 90, resolveBlender: async () => 'blender', launch });
  const timeline = { W: 160, H: 90, total: 1, fps: 1, scenes: [{ t0: 0, t1: 1, place: 'trench', tod: 'day', actors: [] }], visualSeed: 1 };
  await make({ timeline, fps: 1, dir, onFrame: async () => ({}), onInfo() {} }).catch(() => {});
  assert.ok(seen.files, 'Blender không được chạy');
  for (const f of ['life-blender.py', 'life-env.py', 'life-human.py', 'life-gear.py', 'life-world.py', 'life-vehicles.py', 'life-vehicles-hd.py', 'life-battle.py']) assert.ok(seen.files.includes(f), `thiếu ${f}`);
  assert.ok(seen.T.assets && fs.existsSync(path.join(seen.T.assets, 'humans', 'clips.json')), 'đường dẫn tài nguyên sai');
  await fsp.rm(dir, { recursive: true, force: true });
});

test('mã Python của bộ nền, người và góc máy đọc được cú pháp', () => {
  const { spawnSync } = require('node:child_process');
  for (const f of ['life-blender.py', 'life-env.py', 'life-human.py', 'life-gear.py', 'life-world.py', 'life-vehicles.py', 'life-vehicles-hd.py', 'life-battle.py']) {
    const r = spawnSync('python3', ['-c', `import ast,sys;ast.parse(open(sys.argv[1],encoding='utf-8').read())`, path.join(root, 'src', f)]);
    assert.equal(r.status, 0, `${f}: ${r.stderr}`);
  }
});

test('truyện chiến tranh được thêm màu phim tài liệu khi mã hóa hình', () => {
  const svc = fs.readFileSync(path.join(root, 'src', 'life-service.cjs'), 'utf8');
  assert.match(svc, /WAR_LOOK/);
  assert.match(svc, /timeline\.era\s*\?\s*(\{\s*vf:\s*)?\[Quality\.finishFilter\(Q\),\s*WAR_LOOK(,\s*subFilter)?\]/);
  assert.match(svc, /AutoEdit\.videoFilter\(\{\s*shots,\s*finish:\s*Quality\.finishFilter\(Q\),\s*look:\s*WAR_LOOK/, 'Tự dựng giữ màu phim tài liệu');
  const { videoArgs } = require('../src/maphist-service.cjs');
  const withVf = videoArgs({ out: 'x.mp4', vf: 'eq=1' });
  assert.ok(withVf.includes('-vf') && withVf[withVf.indexOf('-vf') + 1] === 'eq=1');
  assert.ok(!videoArgs({ out: 'x.mp4' }).includes('-vf'));
});

test('mỗi cảnh mới xóa bộ nhớ đệm của bộ nền và người (nhiều cảnh chung một tiến trình Blender)', () => {
  const py = fs.readFileSync(path.join(root, 'src', 'life-blender.py'), 'utf8');
  assert.match(py, /M\.clear\(\)\s*\n\s*flag_reset\(\)\s*\n\s*if ENV_OK:env_reset\(\)\s*\n\s*if HUM_OK:hum_reset\(\)/);
  const env = fs.readFileSync(path.join(root, 'src', 'life-env.py'), 'utf8');
  for (const name of ['_IMG', 'PBR', 'PROTO', '_PINE', '_BAG', '_SMK']) assert.ok(env.includes(`'${name}'`), `env_reset thiếu ${name}`);
  // mọi bộ nhớ đệm dạng dict ở mức module phải nằm trong env_reset
  const caches = [...env.matchAll(/^([A-Za-z_]+) = \{\}$/gm)].map(m => m[1]);
  for (const c of caches) assert.ok(env.includes(`'${c}'`) || c === 'HD' || c === 'SKY_FILE', `bộ nhớ đệm ${c} chưa được xóa khi sang cảnh mới`);
});

test('phụ đề phim tài liệu nằm sát đáy khung (không đè lên người), 1 / 2 / 3 dòng', () => {
  const py = fs.readFileSync(path.join(__dirname, '..', 'src', 'life-blender.py'), 'utf8');
  const m = py.match(/cy=\(-\.244 if len\(rows\)==1 else -\.228\) if not FIN else \(sub_cy\(len\(rows\)\) if SUB else \(([^)]*)\)\[min\(len\(rows\),3\)-1\]\)/);
  assert.ok(m, 'cy phụ đề cho cảnh chiến tranh');
  const ys = m[1].split(',').map(Number);
  // nửa chiều cao khung ở khoảng cách 1,8 m với ống kính 39 mm, khung 16:9 = 0,467 m: vị trí chữ tính theo % chiều cao từ trên xuống
  const pct = ys.map(y => 50 + (-y / .934) * 100);
  assert.ok(pct.every(p => p >= 84 && p <= 91), 'tâm chữ ở 84–91% chiều cao: ' + pct);
  assert.ok(ys[0] < ys[1] && ys[1] < ys[2], 'nhiều dòng thì tâm dịch lên để dòng cuối không tràn đáy');
});
