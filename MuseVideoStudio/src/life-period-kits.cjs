'use strict';
// Muse soạn bộ trang phục chi tiết theo thời kỳ cho từng đơn vị bộ binh trong trận (period.items kind:"kit").
// Nguồn: phần AI viết (nếu có) được giữ; chỗ nào mơ hồ hoặc thiếu thì mở rộng từ thư viện theo dân tộc, năm và vai
// (cung thủ, lính lao, phalanx), rồi kiểm lại bằng life-kit-spec.js (bản sao y hệt Live3D kit-spec.js).
// Không đủ chi tiết sau khi mở rộng thì báo đúng trường thiếu, không gửi cảnh thiếu cho Live3D.
const Spec = require('./life-kit-spec.js');

const PRE_GUN = /ancient|medieval|classic|bronze|iron|fiction/;
// thư viện: mỗi dân tộc một bộ mặc định theo khoảng năm; màu lấy theo phe khi có
const LIB = {
  persia: [{ from: -600, to: -320, parts: {
    head: { type: 'tiara', material: 'felt', color: '#d8c8a0' },
    torso: { type: 'robe', material: 'wool', color: '@0', trim: '@2', length: 'knee' },
    legs: { type: 'trousers', material: 'wool', color: '@1' },
    feet: { type: 'boots', material: 'leather', color: '#6a4a2a' },
    shield: { type: 'spara', material: 'wicker', color: '#c8ab72', size: [.7, 1.5] },
    weapon: { type: 'spear', material: 'wood', color: '#6b4a2a', length: 2.0 },
    sidearm: { type: 'akinakes' } } }],
  macedon: [{ from: -400, to: -140, parts: {
    head: { type: 'phrygian', material: 'bronze', color: '#a8813f', crest: '@0' },
    torso: { type: 'linothorax', material: 'linen', color: '#e6dcc0', trim: '@0', length: 'thigh' },
    legs: { type: 'greaves', material: 'bronze', color: '#a8813f' },
    feet: { type: 'sandals', material: 'leather', color: '#6a4a2a' },
    shield: { type: 'round', material: 'bronze', color: '@0', size: .7, emblem: '#d8b860' },
    weapon: { type: 'sarissa', material: 'cornel', color: '#6b4a2a', length: 5.8 },
    sidearm: { type: 'xiphos' } } }],
  greece: [{ from: -700, to: -300, parts: {
    head: { type: 'corinthian', material: 'bronze', color: '#a8813f', crest: '@0' },
    torso: { type: 'linothorax', material: 'linen', color: '#e6dcc0', trim: '@0', length: 'thigh' },
    legs: { type: 'greaves', material: 'bronze', color: '#a8813f' },
    feet: { type: 'bare', material: 'none', color: '#000000' },
    shield: { type: 'aspis', material: 'bronze', color: '@0', size: .9, emblem: '#1a1a1a' },
    weapon: { type: 'spear', material: 'wood', color: '#6b4a2a', length: 2.5 },
    sidearm: { type: 'xiphos' } } }],
  rome: [{ from: -300, to: 300, parts: {
    head: { type: 'attic', material: 'iron', color: '#8a8a86', crest: '@0' },
    torso: { type: 'mail', material: 'iron', color: '#8a8a86', length: 'thigh' },
    legs: { type: 'bare', material: 'none', color: '#000000' },
    feet: { type: 'sandals', material: 'leather', color: '#5a3e24' },
    shield: { type: 'scutum', material: 'wood', color: '@0', size: [.66, 1.1], emblem: '#e0c060' },
    weapon: { type: 'javelin', material: 'wood', color: '#6b4a2a', length: 2.0 },
    sidearm: { type: 'gladius' } } }],
};
const GENERIC = { head: { type: 'conical', material: 'iron', color: '#7a7a74' }, torso: { type: 'tunic', material: 'wool', color: '@0', trim: '@2', length: 'thigh' },
  legs: { type: 'trousers', material: 'wool', color: '@1' }, feet: { type: 'boots', material: 'leather', color: '#5a3e24' },
  shield: { type: 'round', material: 'wood', color: '@0', size: .8 }, weapon: { type: 'spear', material: 'wood', color: '#6b4a2a', length: 2.4 }, sidearm: { type: 'dagger' } };
LIB.athens = LIB.greece; LIB.sparta = LIB.greece; LIB.thebes = LIB.greece;

// vai trong trận theo tên/nhãn đơn vị: đổi vũ khí và khiên cho hợp
const ROLES = [
  [/archer|bow|cung|t[eê]n|sparabara/i, { weapon: { type: 'bow', material: 'horn', color: '#4a3220', length: 1.2 }, shieldFor: { persia: 'spara' } }],
  [/javelin|peltast|skirmish|lao/i, { weapon: { type: 'javelin', material: 'wood', color: '#6b4a2a', length: 1.7 }, shield: { type: 'pelte', material: 'wicker', color: '#b89a62', size: .65 } }],
  [/phalanx|phalang|pezhetair|sarissa/i, { weapon: { type: 'sarissa', material: 'cornel', color: '#6b4a2a', length: 5.8 } }],
  [/hoplite|hoplit/i, { weapon: { type: 'spear', material: 'wood', color: '#6b4a2a', length: 2.5 }, shield: { type: 'aspis', material: 'bronze', color: '@0', size: .9 } }],
  [/immortal|b[aấ]t t[uử]/i, { torso: { type: 'scale', material: 'bronze', color: '#a8813f', trim: '@0', length: 'thigh' } }],
];
// lời mô tả mơ hồ → loại chuẩn (AI hay viết tên thường gọi)
const SYN = { hoplon: 'aspis', 'round shield': 'round', 'wicker shield': 'spara', wicker: 'spara', 'linen cuirass': 'linothorax', linen: 'linothorax', cuirass: 'muscle', 'muscle cuirass': 'muscle',
  'scale armor': 'scale', 'scale armour': 'scale', chainmail: 'mail', 'chain mail': 'mail', chiton: 'tunic', kaftan: 'robe', coat: 'robe', cap: 'tiara', 'felt cap': 'tiara', 'soft cap': 'tiara', kidaris: 'tiara',
  helmet: 'conical', pike: 'sarissa', lance: 'spear', pilum: 'javelin', 'composite bow': 'bow', shoes: 'boots', sandal: 'sandals', trouser: 'trousers', pants: 'trousers', anaxyrides: 'trousers', greave: 'greaves' };
const sizeOk = (t, v) => { const l = Spec.SHIELD_SIZE[t]; if (!l) return true; return typeof l[0] === 'number' ? Number.isFinite(v) && v >= l[0] && v <= l[1] : Array.isArray(v) && v.length === 2 && v.every((x, i) => Number.isFinite(x) && x >= l[i][0] && x <= l[i][1]); };
const hexOf = (v) => { const s = String(v || '').replace('#', ''); return /^[a-f\d]{6}$/i.test(s) ? '#' + s.toLowerCase() : null; };

function paint(parts, uni) {
  const out = {};
  for (const [k, q] of Object.entries(parts)) { out[k] = {}; for (const [f, v] of Object.entries(q)) out[k][f] = typeof v === 'string' && /^@\d$/.test(v) ? (hexOf(uni[+v[1]]) || hexOf(uni[0]) || '#7a6a50') : v; }
  return out;
}
function normalizePart(slot, q) {
  if (!q || typeof q !== 'object') return null;
  const o = { ...q }; if (typeof o.type === 'string') { const t = o.type.trim().toLowerCase(); o.type = SYN[t] || t; }
  if (typeof o.material === 'string') o.material = o.material.trim().toLowerCase();
  if (o.color != null) o.color = hexOf(o.color) || undefined;
  for (const f of ['crest', 'trim', 'emblem']) if (o[f] != null) o[f] = hexOf(o[f]) || undefined;
  if (slot === 'weapon' && typeof o.length === 'string') o.length = parseFloat(o.length);
  return o;
}

// gộp phần AI viết lên mặc định: từng trường hợp lệ của AI được giữ, trường thiếu/sai lấy từ thư viện
function expandKit(unit, people, year, uni, given) {
  const lib = (LIB[people] || []).find(e => year >= e.from && year <= e.to) || (LIB[people] || [])[0];
  let base = paint(lib ? lib.parts : GENERIC, uni);
  const label = [unit.id, unit.label].filter(Boolean).join(' ');
  for (const [re, ov] of ROLES) if (re.test(label)) {
    const o = paint(Object.fromEntries(Object.entries(ov).filter(([k]) => k !== 'shieldFor')), uni); base = { ...base, ...o };
    if (ov.weapon && ov.weapon.type === 'bow') base.shield = ov.shieldFor && ov.shieldFor[people] ? base.shield : { type: 'none' };
  }
  // kỵ binh: giáo ngắn cầm một tay (xyston) và kiếm cong, không mang khiên bộ binh, trừ khi vai đã chọn cung/lao
  if (unit.kind === 'cavalry' && !ROLES.slice(0, 2).some(([re]) => re.test(label))) base = { ...base, weapon: { type: 'spear', material: 'cornel', color: '#6b4a2a', length: 3.0 }, shield: { type: 'none' }, sidearm: { type: 'kopis' } };
  const out = {};
  for (const slot of [...Object.keys(Spec.KIT_SLOTS), 'sidearm']) {
    const g = normalizePart(slot, given && given[slot]), b = base[slot];
    if (!g) { if (b) out[slot] = { ...b }; continue; }
    const d = Spec.KIT_SLOTS[slot], m = { ...b, ...Object.fromEntries(Object.entries(g).filter(([, v]) => v !== undefined)) };
    if (d && !d.types.includes(m.type)) m.type = b.type;   // loại AI viết không dựng được: dùng loại đúng thời kỳ
    if (slot === 'head' && b && m.type !== b.type && g.crest === undefined) delete m.crest;   // mào của mũ thư viện không theo sang loại mũ khác mà AI đã chọn (mũ chóp trung cổ không có mào lông ngựa kiểu Hy Lạp)
    if (d && !d.materials.includes(m.material)) m.material = b.material && d.materials.includes(b.material) ? b.material : d.materials[0];
    if (slot === 'shield' && m.type !== 'none' && !sizeOk(m.type, m.size)) { const lim = Spec.SHIELD_SIZE[m.type]; m.size = typeof lim[0] === 'number' ? +((lim[0] + lim[1]) / 2).toFixed(2) : lim.map(r => +((r[0] + r[1]) / 2).toFixed(2)); }
    if (slot === 'weapon' && m.type !== b.type && !(Number.isFinite(m.length) && m.length >= Spec.WEAPON_LEN[m.type][0] && m.length <= Spec.WEAPON_LEN[m.type][1])) { const l = Spec.WEAPON_LEN[m.type]; m.length = +((l[0] + l[1]) / 2).toFixed(2); }
    if (!m.color && b.color) m.color = b.color;
    out[slot] = m;
  }
  return out;
}

// Mở rộng và kiểm mọi bộ trang phục của trận thời trước thuốc súng; trả danh sách lỗi (rỗng nếu đạt)
function expandBattleKits(timeline) {
  const issues = [], era = timeline && timeline.era; if (!PRE_GUN.test(String(era || ''))) return issues;
  const sides = (timeline.sides || []);
  (timeline.scenes || []).forEach((sc, i) => {
    const ns = sc && sc.nativeStage, b = ns && ns.battle; if (!b || !ns.period) return;
    const items = Array.isArray(ns.period.items) ? ns.period.items : (ns.period.items = []), year = ns.period.year, region = (ns.period.regions || [])[0];
    for (const u of b.units || []) {
      if (!u || (u.kind !== 'infantry' && u.kind !== 'cavalry' && u.kind !== 'galley')) continue;
      const side = sides[u.side === 'b' ? 1 : 0] || {}, people = side.id || (u.side === 'b' ? 'host_b' : 'host_a');
      let k = items.find(it => it && it.kind === 'kit' && it.unit === u.id);
      const parts = expandKit(u, people, year, side.uniform || [], k && k.parts);
      if (!k) { k = { id: 'kit_' + u.id, kind: 'kit', unit: u.id }; items.push(k); }
      Object.assign(k, { region: region, from: Number.isInteger(year) ? year : k.from, to: Number.isInteger(year) ? year : k.to, parts });
      try { Spec.checkKitParts(parts, 'period.items[' + k.id + ']'); }
      catch (e) { issues.push(`Cảnh ${i + 1}: ${String(e.message).replace(/^Dựng cảnh 3D: /, '')}`); }
    }
  });
  return issues;
}

module.exports = { expandKit, expandBattleKits, LIB };
