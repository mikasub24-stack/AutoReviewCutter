'use strict';
// Muse bày cảnh theo lời kể: kịch bản chỉ ghi vài món (vd. «kho báu» mà chỉ có một bức tường, sàn, ba tủ)
// thì Muse hiểu đó là nơi nào và thêm đủ đồ cho đúng chỗ ấy, viết thành lệnh vẽ chi tiết Live3D dựng được:
// kho báu có tường bao, hàng cột đá, rương xếp chồng, chum, đống vàng bạc. Không đặt đồ lên chỗ lính đứng.
const { compileNativeLayout } = require('./life-native-layout.js');
const { checkNativeScene } = require('./life-native-validate.js');

const TREASURY = /\btreasur|stored wealth|royal wealth|kho báu|ngân khố|kho vàng/i;

function sceneText(sc) {
  return [sc.title, sc.narration, ...(Array.isArray(sc.captions) ? sc.captions.map(c => c && c.text) : [])].filter(x => typeof x === 'string').join(' ');
}

// chỗ lính đứng (theo đúng cách Live3D xếp hàng ngũ), để không bày đồ đè lên người
function menSpots(battle) {
  const out = [], units = Array.isArray(battle && battle.units) ? battle.units : [];
  const first = u => (Array.isArray(u.keys) && u.keys[0] && Array.isArray(u.keys[0].at)) ? u.keys[0].at : null;
  for (const u of units) {
    if (!u || !Array.isArray(u.keys)) continue;
    const n = Number.isInteger(u.count) ? Math.min(u.count, 60) : 10, sp = u.spacing ?? (u.kind === 'cavalry' ? 3.2 : 2.2), f = u.formation || 'line';
    for (const k of u.keys) {
      if (!k || !Array.isArray(k.at)) continue;
      const tu = units.find(x => x && x.id === k.target), ta = tu ? first(tu) : null;
      const other = ta || (() => { const o = units.filter(x => x && x.side !== u.side).map(first).filter(Boolean); return o.length ? [o.reduce((s, a) => s + a[0], 0) / o.length, o.reduce((s, a) => s + a[1], 0) / o.length] : [k.at[0], k.at[1] - 10]; })();
      const yaw = Math.atan2(other[0] - k.at[0], other[1] - k.at[1]), fx = Math.cos(yaw), fz = -Math.sin(yaw), bx = Math.sin(yaw), bz = Math.cos(yaw);
      for (let j = 0; j < n; j++) {
        let s, b;
        if (f === 'column') { s = j % 2 ? .6 : -.6; b = Math.floor(j / 2) * sp; }
        else if (f === 'wedge') { const r = Math.ceil(j / 2); s = (j % 2 ? 1 : -1) * r * sp * .8; b = r * sp * .7; }
        else { s = (j - (n - 1) / 2) * sp; b = (j % 2) * sp * .35; }
        out.push([k.at[0] + s * fx - b * bx, k.at[1] + s * fz - b * bz]);
      }
    }
  }
  return out;
}

function treasury(ns) {
  const nodes = ns.layout.nodes, floor = nodes.find(n => n && n.kind === 'part' && n.part && n.part.kind === 'paving' && Array.isArray(n.at) && Array.isArray(n.part.size) && !n.yaw);
  if (!floor || nodes.length > 12 || nodes.some(n => /chest|coin|gold|treasure_|jar|set_/.test(String(n && n.id)))) return null;
  const [cx, , cz] = floor.at, hx = floor.part.size[0] / 2, hz = floor.part.size[2] / 2;
  if (hx < 4 || hz < 4) return null;
  const wallH = Math.max(4, Math.min(7, ...nodes.filter(n => n && n.kind === 'wall' && Array.isArray(n.size)).map(n => n.size[1]), 7));
  const men = menSpots(ns.battle), clear = (x, z, r = 1.25) => !men.some(([mx, mz]) => Math.hypot(mx - x, mz - z) < r);
  const mats = { set_gold: { finish: 'metal', color: '#c9a640' }, set_bronze: { finish: 'metal', color: '#8a6a3c' }, set_chest_wood: { finish: 'wood', color: '#5e4128' },
    set_clay: { finish: 'matte', color: '#946048' }, set_column: { finish: 'stone', color: '#b3a68e' } };
  const add = [];
  // hai hàng cột đá dọc hai bên kiểu sảnh cột cung điện Ba Tư (chân vuông, thân tròn cao, đầu cột rộng):
  // khép gian kho lại mà máy quay vẫn nhìn xuyên vào được, không bị tường kín che mất người
  const colX = hx - .7, colZ0 = cz - hz * .72, colRun = hz * 1.44, colH = Math.min(wallH + 1.2, 7.5);
  const colSkip = [];
  for (let i = 0; i < 4; i++) for (let j = 0; j < 2; j++) if (!clear(cx - colX + j * colX * 2, colZ0 + i * colRun / 3, .9)) colSkip.push([i, j]);
  if (colSkip.length <= 4) {   /* cột nào trúng chỗ lính đứng thì bỏ cột đó */
    const grid = (id, y, part) => add.push({ id: 'set_colonnade_' + id, kind: 'grid', at: [cx - colX, y, colZ0], u: [0, 0, colRun / 3], v: [colX * 2, 0, 0], count: [4, 2], ...(colSkip.length ? { skip: colSkip } : {}), part });
    grid('base', .2, { kind: 'box', size: [1.3, .4, 1.3], mat: 'set_column', edgeRadius: .04 });
    grid('shaft', .4 + colH / 2, { kind: 'cylinder', size: [.72, colH, .82], mat: 'set_column' });
    grid('head', .4 + colH + .3, { kind: 'box', size: [1.1, .6, 1.9], mat: 'set_column', edgeRadius: .04 });
  }
  // rương gỗ bịt đồng xếp hai tầng dọc tường trái
  const chestX = cx - hx + 2.1, chestZ0 = cz - hz * .35, chestStep = Math.min(1.5, hz * 1.1 / 3);
  const chestSkip = []; for (let i = 0; i < 4; i++) if (!clear(chestX, chestZ0 + i * chestStep)) chestSkip.push([i, 0], [i, 1]);
  if (chestSkip.length < 8) {
    add.push({ id: 'set_chests', kind: 'grid', at: [chestX, .32, chestZ0], u: [0, 0, chestStep], v: [0, .64, 0], count: [4, 2], ...(chestSkip.length ? { skip: chestSkip } : {}), part: { kind: 'box', size: [.95, .62, 1.25], mat: 'set_chest_wood', edgeRadius: .035 } });
    add.push({ id: 'set_chest_bands', kind: 'grid', at: [chestX, .32, chestZ0], u: [0, 0, chestStep], v: [0, .64, 0], count: [4, 2], ...(chestSkip.length ? { skip: chestSkip } : {}), part: { kind: 'box', size: [.99, .09, 1.29], mat: 'set_bronze' } });
  }
  // chum sành (thân phình, cổ thắt, miệng loe) xếp hai hàng dọc bên phải
  const jarX = cx + hx - 1.7, jarZ0 = cz + hz * .15, prof = [[.13, 0], [.24, .08], [.31, .3], [.33, .5], [.27, .72], [.15, .86], [.12, .92], [.16, .98]];
  let jars = 0;
  for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) {
    const x = jarX - j * .78, z = jarZ0 + i * .78; if (!clear(x, z, 1)) continue;
    const sc = 1 + ((i * 2 + j) % 3) * .12;
    add.push({ id: 'set_jar' + jars++, kind: 'part', at: [x, 0, z], part: { kind: 'revolve', profile: prof.map(([r, y]) => [r * sc, y * sc]), mat: 'set_clay' } });
  }
  // đống vàng bạc trên sàn
  let k = 0;
  for (const [fx, fz, s] of [[.55, -.2, 1.5], [.45, -.5, 1.1], [-.25, .55, 1.2], [.15, -.62, .9]]) {
    const x = cx + fx * hx, z = cz + fz * hz; if (!clear(x, z, 1.4) || k >= 3) continue;
    add.push({ id: 'set_gold_heap' + k++, kind: 'part', at: [x, s * .18, z], part: { kind: 'sphere', size: [s, s * .5, s * .9], mat: 'set_gold' } });
  }
  return { mats, add };
}

// Thêm đồ cho các cảnh mà lời kể nói tới một nơi có đồ đặc trưng; giữ nguyên nếu thêm vào làm cảnh vượt giới hạn.
function dressScenes(timeline) {
  const done = [];
  (timeline && timeline.scenes || []).forEach((sc, i) => {
    const ns = sc && sc.nativeStage;
    if (!ns || !ns.layout || !Array.isArray(ns.layout.nodes) || !TREASURY.test(sceneText(sc))) return;
    const plan = treasury(ns); if (!plan) return;
    const next = { ...ns, materials: { ...plan.mats, ...(ns.materials || {}) }, layout: { ...ns.layout, nodes: [...ns.layout.nodes, ...plan.add] } };
    try { checkNativeScene(compileNativeLayout(next, { quiet: true }), (sc.actors || []).filter(a => a && a.id).map(a => a.id)); }
    catch (e) { return; }
    sc.nativeStage = next; done.push(`Cảnh ${i + 1}: kho báu được bày thêm hàng cột đá, rương, chum và vàng bạc.`);
  });
  return done;
}

module.exports = { dressScenes, menSpots };
