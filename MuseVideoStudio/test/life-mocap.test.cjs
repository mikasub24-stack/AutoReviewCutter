// Chuyển động thật cho lính (dữ liệu quay chuyển động CMU, chuyển sang khung xương Mixamo): clip, tư thế mới, tiếng súng, mã Blender (nguồn).
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Plan = require('../src/life-plan.js');
const Sound = require('../src/life-war-sound.cjs');

const ROOT = path.join(__dirname, '..');
const clips = JSON.parse(fs.readFileSync(path.join(ROOT, 'assets', 'humans', 'clips.json'), 'utf8'));
const src = f => fs.readFileSync(path.join(ROOT, 'src', f), 'utf8');
const NEW = ['run', 'run_shoot', 'run_crouch', 'creep', 'prone_idle', 'prone_aim', 'prone_up', 'prone_down', 'duck', 'throw', 'crawl_low', 'crawl_high', 'roll_side'];

test('clip CMU có đủ, đúng số xương, quaternion đơn vị, độ cao hông hợp lý', () => {
  assert.equal(clips.fps, 30);
  assert.equal(clips.bones.length, 43);
  for (const name of ['rifle_idle', 'aim', 'crouch_idle', 'crouch_aim', 'walk_rifle', 'walk_crouch', ...NEW]) {
    const c = clips.clips[name];
    assert.ok(c, name);
    assert.equal(c.q.length, c.n, name);
    assert.equal(c.dz.length, c.n, name);
    for (const row of c.q) {
      assert.equal(row.length, 43 * 4, name);
      for (let k = 0; k < row.length; k += 4) {
        const len = Math.hypot(row[k], row[k + 1], row[k + 2], row[k + 3]);
        assert.ok(Math.abs(len - 1) < .01, `${name}: quaternion ${len}`);
      }
    }
    for (const z of c.dz) assert.ok(z > -1 && z < .3, `${name}: dz ${z}`);
  }
  // nằm sấp: hông sát đất; bò tứ chi: hông khoảng nửa chiều cao; chạy: gần đứng
  const mean = c => c.dz.reduce((s, z) => s + z, 0) / c.n;
  assert.ok(mean(clips.clips.prone_aim) < -.85);
  assert.ok(mean(clips.clips.crawl_low) < -.85);
  assert.ok(mean(clips.clips.crawl_high) > -.6 && mean(clips.clips.crawl_high) < -.35);
  assert.ok(Math.abs(mean(clips.clips.run)) < .15);
  // đứng dậy đi từ nằm tới đứng, nằm xuống thì ngược lại
  const up = clips.clips.prone_up.dz, down = clips.clips.prone_down.dz;
  assert.ok(up[0] < -.85 && up[up.length - 1] > -.15);
  assert.ok(down[0] > -.15 && down[down.length - 1] < -.85);
});

test('clip lặp (chạy, trườn, bò, lăn) nối khung cuối với khung đầu không giật', () => {
  for (const name of ['run', 'run_crouch', 'run_shoot', 'creep', 'crawl_low', 'crawl_high', 'roll_side']) {
    const c = clips.clips[name];
    assert.ok(c.loop, name);
    const a = c.q[c.n - 1], b = c.q[0];
    let worst = 0;
    for (let k = 0; k < a.length; k += 4) worst = Math.max(worst, 1 - Math.abs(a[k] * b[k] + a[k + 1] * b[k + 1] + a[k + 2] * b[k + 2] + a[k + 3] * b[k + 3]));
    assert.ok(worst < .06, `${name}: ${worst}`);
  }
});

test('tư thế chiến tranh mới: có mô tả, chỉ ở nhóm chiến tranh, có bí danh', () => {
  const poses = ['run_rifle', 'run_fire', 'crouch_run', 'creep', 'kneel_fire', 'prone_aim', 'prone_fire', 'hit_dirt', 'get_up', 'crawl', 'crawl_high', 'roll', 'duck', 'throw_grenade'];
  for (const p of poses) assert.ok(Plan.POSES[p] && Plan.POSES[p].war, p);
  const alias = { run: 'run_rifle', sprint: 'run_rifle', run_and_shoot: 'run_fire', sneak: 'creep', prone: 'prone_aim', dive: 'hit_dirt', stand_up: 'get_up', belly_crawl: 'crawl', high_crawl: 'crawl_high', log_roll: 'roll', grenade: 'throw_grenade', flinch: 'duck' };
  for (const [k, v] of Object.entries(alias)) assert.equal(Plan.poseOf(k), v, k);
  const normal = Plan.buildScenesInstruction(Plan.options({ category: 'aging', minutes: 6 }), { title: 't', hook: 'h', premise: 'p', turn: 't', payoff: 'p', cast: [{ id: 'me', role: 'elder_man', note: '' }], scenes: Array.from({ length: 16 }, () => ({ place: 'cafe', tod: 'day', title: 't', summary: 's' })) }, { marker: 'n1n2', range: [1, 4] });
  for (const p of ['crawl_high', 'throw_grenade', 'run_fire']) assert.ok(!normal.includes(p), p);
});

test('tiếng súng cho mọi tư thế bắn, bước chân khi chạy', () => {
  const tl = { visualSeed: 3, weather: '', scenes: [{ t0: 0, t1: 10, tod: 'day', place: 'battlefield', actors: [
    { id: 'me', keys: [{ f: 0, at: 'a', pose: 'prone_fire' }, { f: .5, at: 'b', pose: 'crouch_run' }] },
    { id: 'sgt', keys: [{ f: 0, at: 'c', pose: 'kneel_fire' }] }] }] };
  const cues = Sound.warCues(tl);
  assert.ok(cues.filter(c => c.kind === 'rifle').length >= 6);
  assert.ok(cues.some(c => c.kind === 'steps' && c.t >= 5));
});

test('mã Blender: tư thế di chuyển, tư thế bắn và clip khớp nhau giữa các tệp', () => {
  const blender = src('life-blender.py'), human = src('life-human.py'), battle = src('life-battle.py');
  const speeds = /MOVE_SPEED=\{([^}]*)\}/.exec(blender)[1];
  const moves = [...speeds.matchAll(/'([a-z_]+)':/g)].map(m => m[1]);
  assert.deepEqual(moves.sort(), ['crawl', 'crawl_high', 'creep', 'crouch_run', 'roll', 'run_fire', 'run_rifle']);
  for (const p of moves) assert.ok(new RegExp(`'${p}': \\('`).test(human), `MOTION thiếu ${p}`);
  for (const p of ['hit_dirt', 'get_up', 'duck', 'throw_grenade']) assert.ok(new RegExp(`'${p}': \\('`).test(human), `ONCE thiếu ${p}`);
  const fires = /FIRES=\(([^)]*)\)/.exec(blender)[1].match(/'[a-z_]+'/g).map(s => s.slice(1, -1));
  assert.deepEqual(fires.sort(), [...Sound.FIRE_POSES].sort());
  // mọi clip mà mã Python gọi tới đều có trong clips.json
  const used = new Set([...human.matchAll(/\('([a-z_]+)', \d+\., '([a-z_]+)'\)/g)].flatMap(m => [m[1], m[2]]));
  const block = battle.slice(battle.indexOf('TROOP_CLIPS = {'), battle.indexOf('CLIP_SPEED = {'));
  assert.ok(block.length > 20, 'có bảng TROOP_CLIPS');
  for (const m of block.matchAll(/'([a-z_]+)': \d+[,}]/g)) used.add(m[1]);
  for (const c of used) if (!/^(move|advance|still)$/.test(c)) assert.ok(clips.clips[c], `clip ${c}`);
  // người chính cầm súng ở mọi tư thế chiến đấu mới (hold_of trong life-blender.py: khoá đầu tiên nằm trong tên tư thế)
  const holds = [.../HOLD_KEYS=\[(.*)\]/.exec(blender)[1].matchAll(/\('([a-z_]+)','([a-z_]+)'\)/g)].map(m => [m[1], m[2]]);
  for (const p of [...moves, 'hit_dirt', 'get_up', 'duck', 'throw_grenade', 'kneel_fire', 'prone_aim', 'prone_fire']) {
    const hit = holds.find(([k]) => p.includes(k));
    assert.equal(hit && hit[1], 'rifle', `tư thế ${p} phải cầm súng`);
  }
  // lính ở nền: không còn tư thế đứng im một mesh, có cúi né theo quả nổ và giật súng
  assert.match(battle, /def _make_plan/);
  assert.match(battle, /s\.ducks/);
  assert.match(battle, /kick = math\.exp/);
  assert.match(human, /def flinch/);
});

test('nguồn dữ liệu chuyển động được ghi công', () => {
  const credits = fs.readFileSync(path.join(ROOT, 'assets', 'humans', 'CREDITS.txt'), 'utf8');
  assert.match(credits, /mocap\.cs\.cmu\.edu/);
  assert.match(credits, /NSF/);
});

test('lựu đạn giữ đúng cỡ khi bay; nổ có cầu lửa, khói đen, mảnh đất đá, vết xém; chớp nòng hình sao', () => {
  const human = src('life-human.py'), battle = src('life-battle.py');
  const g = human.slice(human.indexOf('def grenade_update'), human.indexOf('def wrap'));
  assert.ok(g.length > 100);
  assert.doesNotMatch(g, /\.matrix_basis\s*=/, 'đặt matrix_basis sẽ xoá tỉ lệ -> quả lựu đạn to bằng người');
  const boom = battle.slice(battle.indexOf('class Boom'), battle.indexOf('class Tracer'));
  for (const k of ["'blast'", "'ksmoke'", "'chunk'", 's.scorch']) assert.ok(boom.includes(k), `Boom thiếu ${k}`);
  const mz = battle.slice(battle.indexOf('class Muzzle'), battle.indexOf('class Mover'));
  assert.match(mz, /_ShotFX\(/, 'chớp nòng dùng phát bắn thật (chớp + tia lửa + khói)');
  assert.doesNotMatch(mz, /_flashobj\(\)/);
  const fx = battle.slice(battle.indexOf('class _ShotFX'), battle.indexOf('def _flashobj'));
  for (const k of ['_starobj()', '_sparkobj()', "_puff('smoke')", '4.9 * u * u']) assert.ok(fx.includes(k), `phát bắn thiếu ${k}`);
  const gf = battle.slice(battle.indexOf('def _gunflash'), battle.indexOf('_vehicle_old = vehicle'));
  assert.match(gf, /_ShotFX\(/, 'lính bắn cũng có tia lửa, khói, không nhấp nháy theo sin');
  assert.doesNotMatch(gf, /math\.sin\(\(t \* rate/);
});
