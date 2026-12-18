// Bộ trang phục chi tiết theo thời kỳ cho lính trong trận (Muse soạn, Live3D dựng từng phần).
// Muse giữ bản sao y hệt: MuseVideoStudio/src/life-kit-spec.js. Sửa bên này thì chép sang.
// Một bộ là một mục period.items {id, kind:"kit", unit:<id đơn vị trong battle>, region, from, to, parts:{...}}.
// Thiếu phần nào thì báo đúng tên trường thiếu, không dựng hình khối thay thế.
const KIT_SLOTS = {
  head: { types: ['corinthian', 'attic', 'phrygian', 'boeotian', 'conical', 'pilos', 'tiara', 'bare'], materials: ['bronze', 'iron', 'felt', 'linen', 'leather', 'wool', 'none'], say: 'mũ' },
  torso: { types: ['linothorax', 'muscle', 'scale', 'mail', 'tunic', 'robe'], materials: ['linen', 'bronze', 'iron', 'wool', 'leather', 'felt'], say: 'thân (giáp/áo)' },
  legs: { types: ['greaves', 'trousers', 'bare', 'wraps'], materials: ['bronze', 'wool', 'linen', 'leather', 'none'], say: 'chân' },
  feet: { types: ['sandals', 'boots', 'bare'], materials: ['leather', 'felt', 'none'], say: 'giày dép' },
  shield: { types: ['aspis', 'spara', 'pelte', 'thureos', 'scutum', 'round', 'none'], materials: ['bronze', 'wicker', 'wood', 'hide', 'none'], say: 'khiên' },
  weapon: { types: ['spear', 'sarissa', 'javelin', 'bow', 'sword', 'axe'], materials: ['wood', 'cornel', 'horn', 'iron', 'bronze'], say: 'vũ khí chính' },
};
// kích thước bắt buộc (mét): khiên tròn cần đường kính, khiên chữ nhật cần [rộng, cao]; vũ khí cần chiều dài
const SHIELD_SIZE = { aspis: [.8, 1.0], pelte: [.5, .8], round: [.4, 1.0], spara: [[.5, 1.2], [.9, 1.8]], thureos: [[.45, .9], [.8, 1.3]], scutum: [[.5, .8], [.9, 1.3]] };
const WEAPON_LEN = { spear: [1.8, 3.2], sarissa: [4.5, 7], javelin: [1.2, 2.2], bow: [.9, 1.8], sword: [.45, 1.0], axe: [.5, 1.2] };
const SIDEARMS = ['xiphos', 'kopis', 'akinakes', 'gladius', 'dagger', 'none'];
const PRE_GUN_ERA = /ancient|medieval|classic|bronze|iron|fiction/;
const kitDie = (p) => { throw new Error('Dựng cảnh 3D: ' + p); };
const isHex = (v) => typeof v === 'string' && /^#[a-f\d]{6}$/i.test(v);

function checkKitParts(parts, where) {
  if (!parts || typeof parts !== 'object' || Array.isArray(parts)) kitDie(where + '.parts thiếu (cần head, torso, legs, feet, shield, weapon)');
  for (const k of Object.keys(parts)) if (!KIT_SLOTS[k] && k !== 'sidearm') kitDie(where + '.parts.' + k + ' không hỗ trợ');
  for (const [slot, d] of Object.entries(KIT_SLOTS)) {
    const q = parts[slot], p = where + '.parts.' + slot;
    if (!q || typeof q !== 'object') kitDie(p + ' thiếu (' + d.say + ')');
    if (!d.types.includes(q.type)) kitDie(p + '.type thiếu hoặc chưa hỗ trợ «' + (q.type ?? '') + '» (chọn ' + d.types.join(', ') + ')');
    const none = q.type === 'none' || q.type === 'bare';
    if (!none && !d.materials.includes(q.material)) kitDie(p + '.material thiếu hoặc chưa hỗ trợ «' + (q.material ?? '') + '» (chọn ' + d.materials.join(', ') + ')');
    if (!none && !isHex(q.color)) kitDie(p + '.color thiếu (mã màu #rrggbb)');
    if (q.crest != null && !isHex(q.crest)) kitDie(p + '.crest phải là mã màu #rrggbb');
    if (q.trim != null && !isHex(q.trim)) kitDie(p + '.trim phải là mã màu #rrggbb');
    if (q.emblem != null && !isHex(q.emblem)) kitDie(p + '.emblem phải là mã màu #rrggbb');
  }
  const t = parts.torso; if (t.length != null && !['hip', 'thigh', 'knee'].includes(t.length)) kitDie(where + '.parts.torso.length phải là hip, thigh hoặc knee');
  const sh = parts.shield, lim = SHIELD_SIZE[sh.type];
  if (lim) {
    const p = where + '.parts.shield.size';
    if (typeof lim[0] === 'number') { if (!Number.isFinite(sh.size) || sh.size < lim[0] || sh.size > lim[1]) kitDie(p + ' thiếu: đường kính ' + lim[0] + '–' + lim[1] + ' m cho khiên ' + sh.type); }
    else if (!Array.isArray(sh.size) || sh.size.length !== 2 || sh.size.some((v, i) => !Number.isFinite(v) || v < lim[i][0] || v > lim[i][1])) kitDie(p + ' thiếu: [rộng ' + lim[0].join('–') + ', cao ' + lim[1].join('–') + '] m cho khiên ' + sh.type);
  }
  const w = parts.weapon, wl = WEAPON_LEN[w.type];
  if (!Number.isFinite(w.length) || w.length < wl[0] || w.length > wl[1]) kitDie(where + '.parts.weapon.length thiếu: ' + wl[0] + '–' + wl[1] + ' m cho ' + w.type);
  if (parts.sidearm != null && (typeof parts.sidearm !== 'object' || !SIDEARMS.includes(parts.sidearm.type))) kitDie(where + '.parts.sidearm.type chọn ' + SIDEARMS.join(', '));
  return parts;
}

// Trận thời trước thuốc súng: mỗi đơn vị bộ binh và kỵ binh phải có một bộ trang phục chi tiết.
function checkBattleKits(stage, era) {
  const b = stage && stage.battle; if (!b || !PRE_GUN_ERA.test(String(era || ''))) return;
  const items = (stage.period && stage.period.items) || [];
  for (const u of b.units || []) {
    if (!u || (u.kind !== 'infantry' && u.kind !== 'cavalry' && u.kind !== 'galley')) continue;
    const k = items.find(it => it && it.kind === 'kit' && it.unit === u.id);
    if (!k) kitDie('battle.' + u.id + ': chưa có bộ trang phục chi tiết (period.items kind:"kit" unit:"' + u.id + '" với mũ, thân, chân, giày dép, khiên, vũ khí: loại, chất liệu, màu, kích thước)');
    checkKitParts(k.parts, 'period.items[' + k.id + ']');
  }
}

if (typeof module === 'object' && module.exports) module.exports = { KIT_SLOTS, SHIELD_SIZE, WEAPON_LEN, SIDEARMS, checkKitParts, checkBattleKits };
else globalThis.Live3DKitSpec = Object.freeze({ KIT_SLOTS, SHIELD_SIZE, WEAPON_LEN, SIDEARMS, checkKitParts, checkBattleKits });
