'use strict';
// Nhân vật 3D của chính Muse (lính ta, xe tăng, quân địch) tách nền để ghép vào ảnh bìa truyện chiến tranh.
// Live3D không xuất nền trong suốt, nên mỗi nhân vật được dựng HAI lần với cùng một góc máy:
//   A = có nhân vật đứng trước máy,  B = đúng cảnh ấy nhưng nhân vật đã đi ra sau lưng máy (không vào khung).
// Chỗ khác nhau giữa A và B chính là nhân vật (giao diện tách bằng life-thumb-text.js: diffMatte).
// Chỉ dùng đơn vị có sẵn trong cảnh của truyện (cùng id, cùng loại, cùng phe) nên phục trang, mẫu xe và năm vẫn đúng như video.
const { checkNativeScene } = require('./life-native-validate.js');

const SIDE_KINDS = Object.freeze({
  hero: ['infantry'],
  foe: ['infantry'],
  ride: ['tank', 'halftrack', 'howitzer', 'cavalry', 'jeep', 'truck'],
});
// vật nổi nhất trước: xe tăng, rồi thiết giáp, pháo, kỵ binh, xe nhỏ
const RIDE_RANK = Object.freeze({ tank: 0, halftrack: 1, howitzer: 2, cavalry: 3, jeep: 4, truck: 5 });
// góc máy theo cỡ vật (mét); máy đặt trước nhân vật, nhìn về gốc toạ độ, đất phẳng nên cao độ là số cố định
const SHOT = Object.freeze({
  hero: { count: 1, spacing: 1.6, dist: 3.5, ox: 0, eye: 1.35, look: 1.0, fov: 38 },
  foe: { count: 3, spacing: 1.9, dist: 6.4, ox: 0, eye: 1.45, look: 1.0, fov: 40, formation: 'wedge' },
  tank: { count: 1, spacing: 4, dist: 13.5, ox: 5.8, eye: 2.1, look: 1.3, fov: 38, turn: [-17, 24] },
  halftrack: { count: 1, spacing: 4, dist: 12, ox: 5, eye: 2.0, look: 1.2, fov: 38, turn: [-17, 24] },
  howitzer: { count: 1, spacing: 4, dist: 11, ox: 4.5, eye: 1.9, look: 1.1, fov: 38, turn: [-17, 24] },
  truck: { count: 1, spacing: 4, dist: 12, ox: 5, eye: 2.0, look: 1.3, fov: 38, turn: [-17, 24] },
  jeep: { count: 1, spacing: 3, dist: 8, ox: 3.4, eye: 1.7, look: 1.0, fov: 38, turn: [-17, 24] },
  cavalry: { count: 2, spacing: 3, dist: 9, ox: 3.6, eye: 2.0, look: 1.5, fov: 40, turn: [-17, 24] },
});
const SECONDS = 4.5;   // Live3D chạy tới giây này rồi chụp: đủ để đơn vị quay mặt và đứng yên

const clone = x => JSON.parse(JSON.stringify(x));
const unitsOf = sc => (sc && sc.nativeStage && sc.nativeStage.battle && Array.isArray(sc.nativeStage.battle.units)) ? sc.nativeStage.battle.units : [];

// Chọn cảnh và đơn vị làm nhân vật: ưu tiên MỘT cảnh có đủ lính ta + quân địch + xe (cùng ánh sáng, cùng mùa), không có thì mỗi vai một cảnh.
function pickCast(timeline) {
  const scenes = Array.isArray(timeline && timeline.scenes) ? timeline.scenes : [];
  const find = (sc, role) => {
    const side = role === 'foe' ? 'b' : 'a', kinds = SIDE_KINDS[role];
    const list = unitsOf(sc).filter(u => u && u.side === side && kinds.includes(u.kind));
    if (role !== 'ride') return list[0] || null;
    // vật cưỡi/xe: phe ta trước, không có thì phe địch (vẫn là xe thật của cảnh)
    const any = unitsOf(sc).filter(u => u && kinds.includes(u.kind));
    return any.sort((x, y) => (x.side === 'a' ? 0 : 1) - (y.side === 'a' ? 0 : 1) || RIDE_RANK[x.kind] - RIDE_RANK[y.kind])[0] || null;
  };
  const built = scenes.map((sc, scene) => ({ scene, hero: find(sc, 'hero'), foe: find(sc, 'foe'), ride: find(sc, 'ride') }));
  const score = c => (c.hero ? 4 : 0) + (c.foe ? 4 : 0) + (c.ride ? 3 : 0) + (c.ride && c.ride.kind === 'tank' ? 1 : 0);
  const best = built.filter(c => c.hero && c.foe).sort((x, y) => score(y) - score(x) || x.scene - y.scene)[0] || built.sort((x, y) => score(y) - score(x) || x.scene - y.scene)[0];
  if (!best) return [];
  const out = [];
  for (const role of ['hero', 'ride', 'foe']) {
    let scene = best.scene, unit = best[role];
    if (!unit) {   // vai này không có ở cảnh đã chọn: lấy cảnh khác có vai ấy
      const other = built.filter(c => c[role]).sort((x, y) => Math.abs(x.scene - best.scene) - Math.abs(y.scene - best.scene))[0];
      if (!other) continue;
      scene = other.scene; unit = other[role];
    }
    out.push({ role, scene, unit: unit.id, kind: unit.kind, side: unit.side });
  }
  return out;
}

const shotOf = (role, kind) => role === 'hero' ? SHOT.hero : role === 'foe' ? SHOT.foe : SHOT[kind] || SHOT.tank;

// Cảnh dựng riêng cho một nhân vật. variant 'A' = nhân vật đứng trước máy; 'B' = nhân vật ở sau lưng máy.
function cutoutScene(timeline, pick, variant) {
  const sc = timeline && timeline.scenes && timeline.scenes[pick.scene];
  if (!sc || !sc.nativeStage || !sc.nativeStage.battle) throw Error('Cảnh không có trận đánh để lấy nhân vật.');
  const base = clone(sc.nativeStage), terrain = base.terrain || {};
  const size = Array.isArray(terrain.size) ? terrain.size : [90, 90];
  const lim = [size[0] / 2 + 60, size[1] / 2 + 60];
  const zFar = Math.min(lim[1] - 4, 100);
  if (zFar < 34) throw Error('Khu cảnh quá nhỏ để dựng nhân vật riêng.');
  const subject = base.battle.units.find(u => u.id === pick.unit);
  if (!subject) throw Error('Không thấy đơn vị ' + pick.unit + ' trong cảnh.');
  const shot = shotOf(pick.role, subject.kind);
  const xs = [-36, -18, 0, 18, 36];
  // chỗ cất đơn vị sau lưng máy theo SỐ THỨ TỰ của đơn vị, nên đơn vị khác nằm đúng một chỗ ở cả hai lần dựng
  const far = i => { const x = xs[i % xs.length] * Math.min(1, lim[0] / 60), z = Math.min(zFar, 52 + Math.floor(i / xs.length) * 9 + (i % 2) * 3); return [Math.round(x), Math.round(z)]; };
  const home = [0, 0];
  const units = base.battle.units.map((u, index) => {
    const isSubject = u.id === subject.id;
    const at = isSubject && variant === 'A' ? home : far(index);
    const face = isSubject && shot.turn ? shot.turn : [0, 40];
    const key = { p: 0, at, do: 'hold', ...(isSubject ? { face } : {}) };
    const out = { id: u.id, side: u.side, kind: u.kind, count: isSubject ? Math.max(1, Math.min(u.count, shot.count)) : u.count, keys: [key] };
    if (u.formation != null) out.formation = isSubject && shot.formation ? shot.formation : u.formation;
    if (u.spacing != null || isSubject) out.spacing = isSubject ? shot.spacing : u.spacing;
    if (u.altitude != null) out.altitude = u.altitude;
    return out;
  });
  const pad = { id: 'cutout_pad', kind: 'box', at: [20, 0.05, 50], size: [1, .1, 1], mat: terrain.mat || Object.keys(base.materials || {})[0] || 'ground' };
  const stage = {
    version: base.version, seed: base.seed,
    // phục trang gắn với nhân vật có tên (actor) bỏ đi vì cảnh riêng không có nhân vật có tên; trang phục đơn vị và xe giữ nguyên
    period: base.period ? { ...base.period, items: (Array.isArray(base.period.items) ? base.period.items : []).filter(it => !(it && it.actor)) } : base.period,
    terrain: { size, height: 0, relief: 0, mat: terrain.mat, ...(terrain.texture ? { texture: terrain.texture } : {}) },
    materials: base.materials, objects: [pad], light: base.light,
    cameras: [{ p: 0, eye: [shot.ox, shot.eye, shot.dist], target: [0, shot.look, 0], fov: shot.fov, frame: 'medium' }],
    cameraMode: 'script',
    battle: { units, events: [], ...(base.battle.seconds != null ? { seconds: base.battle.seconds } : {}) },
  };
  for (const k of Object.keys(stage)) if (stage[k] === undefined) delete stage[k];
  const staged = {
    ...clone(sc), t0: 0, t1: SECONDS + 1, captions: [], actors: [], extras: 0, namedPortrait: undefined, cam: undefined, shotPlan: undefined,
    noFadeIn: true, noFadeOut: true, opening: false, chapter: undefined, fx: undefined, nativeStage: stage,
  };
  return staged;
}

// Toàn bộ dữ liệu một lần dựng: timeline một cảnh + giây chụp. Kiểm bằng đúng bộ luật của Live3D trước khi mở cửa sổ vẽ.
function cutoutTimeline(timeline, pick, variant) {
  const staged = cutoutScene(timeline, pick, variant);
  checkNativeScene(staged.nativeStage, []);
  const tl = { ...timeline, scenes: [staged] };
  // không để phần «dọn bối cảnh» tự thêm cây, nhà, đạo cụ vào nền trống
  Object.defineProperty(tl, '__dressed', { value: [], enumerable: false });
  return { timeline: tl, liveAt: SECONDS, seconds: SECONDS + 1 };
}

const fileName = (pick, variant) => `cat-${pick.role}-${variant === 'A' ? 'a' : 'b'}.jpg`;

module.exports = { pickCast, cutoutScene, cutoutTimeline, fileName, SECONDS, SHOT };
