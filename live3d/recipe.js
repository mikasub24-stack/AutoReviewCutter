// Live3D: đọc mô tả cảnh bằng tiếng Việt thành các bước dựng. Mỗi bước là đúng một thao tác của bộ công cụ tay
// (thêm công trình, xe, cây, người, đặt động tác), nên cảnh dựng tự động mở ra vẫn sửa được từng vật như làm tay.
// Gõ có dấu hay không dấu đều được.
export const strip = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D');
const W = src => `(?<!\\p{L})(?:${src})(?!\\p{L})`, R = src => ({ a: new RegExp(W(src), 'iu'), b: new RegExp(W(strip(src)), 'iu') });
const has = (r, t) => r.a.test(t.o) || r.b.test(t.s);
const at = (r, t) => { let m = r.a.exec(t.o); if (m) return { i: m.index, end: m.index + m[0].length, o: true }; m = r.b.exec(t.s); return m ? { i: m.index, end: m.index + m[0].length, o: false } : null; };

const NUM = { 'một': 1, 'hai': 2, 'ba': 3, 'bốn': 4, 'tư': 4, 'năm': 5, 'sáu': 6, 'bảy': 7, 'tám': 8, 'chín': 9, 'mười': 10, 'vài': 3, 'mấy': 3, 'nhiều': 6, 'dăm': 5 };
for (const [k, v] of Object.entries(NUM)) NUM[strip(k)] = v;
const CLS = '(?:người|chiếc|cái|ngôi|căn|tảng|hòn|hàng|toán|tên|con|cỗ|khẩu|đoàn|tốp|nhóm|dãy)';
const COUNT_TAIL = new RegExp(`(\\d+|${Object.keys(NUM).join('|')})\\s+(?:${CLS}\\s+)?$`, 'i');
const COUNT_TAIL_S = new RegExp(`(\\d+|${Object.keys(NUM).map(strip).join('|')})\\s+(?:${strip(CLS)}\\s+)?$`, 'i');
function countBefore(t, m) { const pre = (m.o ? t.o : t.s).slice(0, m.i), x = (m.o ? COUNT_TAIL : COUNT_TAIL_S).exec(pre); if (x) { const v = /^\d+$/.test(x[1]) ? +x[1] : NUM[x[1].toLowerCase()]; return Math.max(1, Math.min(v || 1, 40)); }
  if (has(R('tiểu đội'), t)) return 8; if (has(R('trung đội|đại đội|cả đơn vị'), t)) return 12; if (has(R('một nhóm|nhóm|toán'), t)) return 4; return 1; }

const NATION = [['de', R('đức|phát xít|quốc xã|wehrmacht')], ['us', R('mỹ|hoa kỳ|đồng minh mỹ')], ['su', R('liên xô|hồng quân|nga|xô viết')], ['gb', R('(?:^|\\s)anh(?:\\s|$|,)|quân anh|lính anh')], ['jp', R('nhật')], ['fr', R('pháp')], ['vn', R('việt nam|bộ đội|việt minh|giải phóng|quân ta')]];
const nationOf = (t, dflt) => { for (const [id, r] of NATION) if (has(r, t)) return id; return dflt; };
const DAMAGE = t => has(R('đổ nát|bị phá|tan hoang|bị bom|cháy rụi|sụp|hoang tàn|bị đánh'), t) ? .75 : has(R('hư|cũ|sứt mẻ|bị hư'), t) ? .35 : null;
const POSE = [['throw_grenade', R('ném lựu đạn|ném')], ['prone_fire', R('nằm (?:bắn|nhả đạn)')], ['kneel_fire', R('quỳ (?:bắn|ngắm)')], ['prone_aim', R('nằm')], ['kneel', R('quỳ')], ['aim_rifle', R('ngắm|bắn|nhả đạn')], ['run_rifle', R('chạy|xung phong|tiến công|lao lên')], ['walk_rifle', R('đi tuần|hành quân|đi bộ|đi')], ['crouch', R('nấp|núp|ẩn nấp|khom')], ['salute', R('chào')], ['sit', R('ngồi')], ['point', R('chỉ tay|chỉ huy trận|ra lệnh')], ['hold_rifle', R('đứng gác|canh gác|gác|đứng')]];
const poseOf = t => { for (const [p, r] of POSE) if (has(r, t)) return p; return null; };
const WHERE = [['far', R('phía xa|đằng xa|ở xa|xa xa|cuối cảnh|chân trời')], ['left', R('bên trái|phía trái')], ['right', R('bên phải|phía phải')], ['front', R('phía trước|trước mặt|gần máy quay|gần')], ['behind', R('phía sau|đằng sau|phía sau cùng|tuyến sau')], ['center', R('chính giữa|ở giữa|giữa cảnh')], ['sky', R('trên trời|bay qua|bay trên|trên không|bay')]];
const whereOf = t => { for (const [w, r] of WHERE) if (has(r, t)) return w; return null; };

/* danh từ theo thứ tự ưu tiên: vật cụ thể trước, vật chung sau. Mỗi mục trả về một bước dựng. */
const NOUNS = [
  ['tank', R('xe tăng|thiết giáp|xe bọc thép'), (t, n) => ({ do: 'build', build: 'tank', n, opts: { nation: nationOf(t, 'us'), dirt: 1, seed: 1 }, say: `${n} xe tăng` })],
  ['bomber', R('máy bay ném bom|oanh tạc|pháo đài bay'), (t, n) => ({ do: 'build', build: 'bomber', n, opts: { nation: nationOf(t, 'us'), seed: 1 }, say: `${n} máy bay ném bom` })],
  ['helicopter', R('trực thăng'), (t, n) => ({ do: 'build', build: 'helicopter', n, opts: { nation: nationOf(t, 'us'), seed: 1 }, say: `${n} trực thăng` })],
  ['jet', R('phản lực'), (t, n) => ({ do: 'build', build: 'jet', n, opts: { nation: nationOf(t, 'us'), seed: 1 }, say: `${n} máy bay phản lực` })],
  ['fighter', R('máy bay'), (t, n) => ({ do: 'build', build: 'fighter', n, opts: { nation: nationOf(t, 'us'), seed: 1 }, say: `${n} máy bay chiến đấu` })],
  ['destroyer', R('tàu khu trục|chiến hạm|tàu chiến|khu trục hạm'), (t, n) => ({ do: 'build', build: 'destroyer', n, opts: { nation: nationOf(t, 'us'), seed: 1 }, say: `${n} tàu chiến` })],
  ['landing_craft', R('tàu đổ bộ|xuồng đổ bộ'), (t, n) => ({ do: 'build', build: 'landing_craft', n, opts: { nation: nationOf(t, 'us'), seed: 1 }, say: `${n} xuồng đổ bộ` })],
  ['patrol_boat', R('tàu tuần tra|ca nô|xuồng máy'), (t, n) => ({ do: 'build', build: 'patrol_boat', n, opts: { nation: nationOf(t, 'us'), seed: 1 }, say: `${n} tàu tuần tra` })],
  ['sampan', R('thuyền|ghe|xuồng'), (t, n) => ({ do: 'build', build: 'sampan', n, opts: { seed: 1 }, say: `${n} thuyền gỗ` })],
  ['aa', R('pháo phòng không|phòng không|pháo cao xạ'), (t, n) => ({ do: 'build', build: 'aa', n, opts: { seed: 1 }, say: `${n} pháo phòng không` })],
  ['fortress', R('pháo đài|thành cổ|thành trì|thành lũy|tường thành'), (t, n) => ({ do: 'build', build: 'fortress', n: 1, opts: { era: has(R('cổ|trung cổ|ngày xưa'), t) ? 'medieval' : 'ww2', damage: DAMAGE(t) ?? .4, seed: 9 }, say: 'pháo đài' })],
  ['bunker', R('lô cốt|công sự|hầm|ụ pháo|boong ke'), (t, n) => ({ do: 'build', build: 'bunker', n, opts: { kind: has(R('ụ pháo|boong ke|bê tông'), t) ? 'casemate' : has(R('hầm|hầm gỗ|hầm đất'), t) ? 'dugout' : 'pillbox', damage: DAMAGE(t) ?? .2, seed: 5 }, say: `${n} lô cốt` })],
  ['bridge', R('(?:cây )?cầu(?: (?:sắt|đá|gỗ|phao|vòm|treo|bê tông))?(?! tròn)'), (t, n) => ({ do: 'build', build: 'bridge', n: 1, opts: { type: has(R('cầu phao|phao'), t) ? 'pontoon' : has(R('cầu gỗ|gỗ'), t) ? 'wood' : has(R('cầu đá|vòm|đá'), t) ? 'stone' : 'steel', span: 22, width: 5.5, broken: has(R('sập|gãy|đổ|bị đánh'), t), waterY: -.3, bedY: -2, seed: 3 }, say: 'cây cầu' })],
  ['village', R('làng|xóm|thị trấn|phố'), (t, n) => { const h = at(R('nhà|căn'), t), k = h ? countBefore(t, h) : 1; return { do: 'build', build: 'village', n: 1, opts: { style: styleOf(t), n: k > 1 ? Math.max(3, Math.min(16, k)) : 6, spread: 40, damage: DAMAGE(t) ?? .25, seed: 21 }, say: `làng ${k > 1 ? k : 6} nhà` }; }],
  ['house', R('(?:ngôi |căn )?nhà(?: (?:gỗ|đá|gạch|tranh|ngói|sàn|hai tầng|ba tầng))?|túp lều|lều'), (t, n) => ({ do: 'build', build: 'house', n, opts: { style: styleOf(t), floors: floorsOf(t), damage: DAMAGE(t) ?? 0, seed: 7 }, say: `${n} ngôi nhà` })],
  ['forest', R('rừng|khu rừng|bìa rừng'), (t, n) => ({ do: 'build', build: 'forest', n: 1, opts: { kind: treeKind(t), n: 24, spread: 30, seed: 4 }, say: 'khu rừng' })],
  ['tree', R('hàng cây|cây'), (t, n) => ({ do: 'build', build: 'tree', n, opts: { kind: treeKind(t), seed: 2 }, say: `${n} cây` })],
  ['sandbags', R('bao cát'), (t, n) => ({ do: 'build', build: 'sandbags', n, opts: { len: 6, rows: 3, seed: 3 }, say: `${n} ụ bao cát` })],
  ['rock', R('tảng đá|hòn đá|đá tảng|mỏm đá|đống đá'), (t, n) => ({ do: 'build', build: 'rock', n, opts: { seed: 3 }, say: `${n} tảng đá` })],
  ['char', R('lính|bộ đội|binh sĩ|chiến sĩ|quân nhân|sĩ quan|chỉ huy|y tá|cứu thương|quân|người'), (t, n) => { const side = nationOf(t, 'us'), role = has(R('sĩ quan|chỉ huy'), t) ? 'officer' : has(R('y tá|cứu thương'), t) ? 'medic' : 'soldier';
    return { do: 'char', n, side, role, era: has(R('1968|196\\d|197\\d|chống mỹ'), t) ? 'vietnam' : null, pose: poseOf(t), charge: has(R('xung phong|tiến công|chạy tới|lao lên'), t), say: `${n} ${role === 'officer' ? 'sĩ quan' : role === 'medic' ? 'y tá' : 'lính'}` }; }],
  ['river', R('dòng sông|con sông|sông|suối|con kênh|kênh|bờ biển|biển|mặt hồ|hồ nước|hồ'), (t, n) => ({ do: 'prim', prim: 'plane', n: 1, water: true, color: '#3f5e66', scl: [90, 1, 14], say: has(R('biển'), t) ? 'mặt biển' : has(R('hồ'), t) ? 'mặt hồ' : 'dòng sông' })],
  ['wall', R('bức tường|tường|hàng rào'), (t, n) => ({ do: 'prim', prim: 'box', n, color: '#8d867b', scl: [8, 2.4, .4], say: `${n} bức tường` })],
  ['box', R('thùng|hộp|kiện hàng'), (t, n) => ({ do: 'prim', prim: 'box', n, color: '#7a6446', scl: [1, 1, 1], say: `${n} thùng` })],
  ['pole', R('cột|trụ'), (t, n) => ({ do: 'prim', prim: 'cylinder', n, color: '#6d665c', scl: [.4, 6, .4], say: `${n} cột` })],
];
function styleOf(t) { if (has(R('nhà tranh|mái tranh|túp lều|lều'), t)) return 'viet_thatch'; if (has(R('mái ngói|nhà ngói'), t) && has(R('việt|làng quê|quê'), t)) return 'viet_tile'; if (has(R('nhà gỗ|khung gỗ'), t)) return 'timber'; if (has(R('nhà đá|bằng đá'), t)) return 'euro_stone'; if (has(R('trát|vôi'), t)) return 'plaster'; if (has(R('việt|quê'), t)) return 'viet_tile'; return 'euro_brick'; }
function floorsOf(t) { const m = /(\d|hai|ba) tầng/i.exec(t.o) || /(\d|hai|ba) tang/i.exec(t.s); if (!m) return 1; return Math.max(1, Math.min(3, /^\d$/.test(m[1]) ? +m[1] : NUM[m[1]] || 1)); }
function treeKind(t) { return has(R('thông'), t) ? 'pine' : has(R('dừa|cọ|nhiệt đới'), t) ? 'palm' : 'broad'; }

/* mô tả → { era, tod, steps }. Mỗi câu (ngăn bằng dấu chấm, phẩy, chấm phẩy, xuống dòng hoặc chữ «và») là một bước. */
export function parseScene(text) {
  text = String(text || '').normalize('NFC'); const out = { era: null, tod: null, steps: [] }, all = { o: text.toLowerCase(), s: strip(text.toLowerCase()) };
  if (has(R('194\\d|thế chiến|đệ nhị|ww2'), all)) out.era = 'ww2'; if (has(R('196\\d|197\\d|chiến tranh việt nam|chống mỹ'), all)) out.era = 'vietnam';
  if (has(R('ban đêm|buổi tối|đêm'), all)) out.tod = 'night'; else if (has(R('hoàng hôn|chiều tà|buổi chiều'), all)) out.tod = 'evening'; else if (has(R('sáng sớm|bình minh|sương sớm'), all)) out.tod = 'morning'; else if (has(R('trời âm u|u ám|nhiều mây'), all)) out.tod = 'overcast';
  text = String(text || '').normalize('NFC'); const parts = text.split(/[.;\n]+|,|\s+và\s+|\s+va\s+|\s+rồi\s+/i).map(x => x.trim()).filter(Boolean);
  const rel = r => has(R('trên'), r) ? 'on' : has(R('trước|phía trước'), r) ? 'front' : has(R('sau|phía sau|đằng sau'), r) ? 'behind' : 'beside';
  const finish = (st, t) => {
    if (st.do === 'char') { st.say = st.say.replace(/^(\d+ \S+(?: \S+)?)/, `$1 ${NAT_SAY[st.side] || ''}`); if (st.pose) st.say += `, ${POSE_SAY[st.pose] || st.pose}`; }
    if (st.opts && st.opts.nation && /xe tăng|máy bay|tàu|trực thăng/.test(st.say)) st.say += ` ${NAT_SAY[st.opts.nation] || st.opts.nation}`;
    if (st.opts && st.opts.damage >= .7) st.say += ', bị phá'; if (st.opts && st.opts.broken) st.say += ', bị sập';
    if (st.near != null) st.say += `, ${REL_SAY[st.rel]} ${out.steps[st.near].say.replace(/^\d+ /, '').split(',')[0].toLowerCase()}`; else if (st.where) st.say += `, ${WHERE_SAY[st.where]}`;
    st.say = st.say.replace(/\s+,/g, ',').replace(/\s+/g, ' ').trim().replace(/^1 /, ''); st.say = st.say[0].toUpperCase() + st.say.slice(1); out.steps.push(st); return out.steps.length - 1; };
  for (const p of parts) { const t = { o: p.toLowerCase(), s: strip(p.toLowerCase()) };
    /* vật nói tới trước trong câu là chủ thể; vật nói sau là chỗ đứng («lính … cạnh cầu») */
    const hits = []; NOUNS.forEach((N, k) => { const m = at(N[1], t); if (m) hits.push({ N, m, k }); }); hits.sort((a, b) => a.m.i - b.m.i || a.k - b.k);
    const used = []; for (const h of hits) if (!used.some(u => h.m.i < u.m.end && h.m.end > u.m.i)) used.push(h);
    if (!used.length) { if (!has(R('năm \\d+|\\d{4}|buổi \\S+|ban đêm|đêm|sáng sớm|hoàng hôn|chiều tà|trời \\S+|có|cảnh'), t) || p.split(/\s+/).length > 4) out.steps.push({ do: 'note', say: `Chưa hiểu: «${p}»`, text: p }); continue; }
    const [main, ...others] = used, n = countBefore(t, main.m), st = main.N[2](t, n); st.text = p; st.type = main.N[0]; st.where = whereOf(t);
    const rest = { o: t.o.slice(0, main.m.i) + ' ' + t.o.slice(main.m.end), s: t.s.slice(0, main.m.i) + ' ' + t.s.slice(main.m.end) };
    for (const h of others) { if (h.N[0] === st.type || !PREP.test(t.o.slice(0, h.m.i)) && !PREP_S.test(t.s.slice(0, h.m.i))) continue; let j = -1; for (let q = out.steps.length - 1; q >= 0; q--) if (out.steps[q].type === h.N[0]) { j = q; break; }
      if (j < 0) { /* vật làm chỗ đứng chưa có: dựng nó trước */ const k2 = h.N[0] === 'char' ? null : h.N[2](t, 1); if (!k2) continue; k2.type = h.N[0]; k2.text = p; k2.where = st.where === 'sky' ? null : st.where; if (k2.do === 'build' && k2.opts) k2.n = 1; j = finish(k2, t); }
      if (st.near == null) { st.near = j; st.rel = rel(rest); } }
    if (st.type === 'river' && st.near == null) { for (let q = out.steps.length - 1; q >= 0; q--) if (out.steps[q].type === 'bridge') { st.near = q; st.rel = 'under'; break; } }
    if (st.type === 'bridge' && st.near != null && out.steps[st.near].type === 'river') st.rel = 'over';
    finish(st, t); }
  return out;
}
const PREPS = 'cạnh|bên|gần|trước|sau|trên|dưới|trong|ở|qua|giữa|quanh|sát|ven|bờ|tới|đến|về phía|sau lưng|phía sau|phía trước';
const PREP = new RegExp(`(?<!\\p{L})(?:${PREPS})\\s+(?:\\S+\\s+){0,2}$`, 'iu'), PREP_S = new RegExp(`(?<!\\p{L})(?:${strip(PREPS)})\\s+(?:\\S+\\s+){0,2}$`, 'iu');
const POSE_SAY = { throw_grenade: 'ném lựu đạn', prone_fire: 'nằm bắn', kneel_fire: 'quỳ bắn', prone_aim: 'nằm ngắm', kneel: 'quỳ', aim_rifle: 'ngắm bắn', run_rifle: 'chạy', walk_rifle: 'đi', crouch: 'nấp', salute: 'chào', sit: 'ngồi', point: 'chỉ tay', hold_rifle: 'đứng gác' };
const WHERE_SAY = { behind: 'phía sau', far: 'ở phía xa', left: 'bên trái', right: 'bên phải', front: 'phía trước', center: 'ở giữa', sky: 'trên trời' };
const REL_SAY = { on: 'trên', front: 'trước', behind: 'sau', beside: 'cạnh', under: 'dưới', over: 'bắc qua' };
const NAT_SAY = { de: 'Đức', us: 'Mỹ', su: 'Liên Xô', gb: 'Anh', jp: 'Nhật', fr: 'Pháp', vn: 'Việt Nam' };
