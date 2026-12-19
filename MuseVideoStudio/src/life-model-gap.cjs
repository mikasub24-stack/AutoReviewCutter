'use strict';
// Xe / pháo / máy bay thiếu mẫu 3D có sẵn của một nước (vd. pháo lựu của Nhật, xe tải của Anh): Muse không thay mẫu nước khác
// và không vẽ hình khối cho có. Thay vào đó:
//   1. nhận ra «hình này chưa có» ở bước viết truyện (collect),
//   2. nhờ ChatMuse viết LỆNH VẼ chi tiết (chuỗi bước của bộ dựng hình Live3D, đúng mẫu thật của nước đó, đúng thời) (buildRequest),
//   3. kiểm bằng chính bộ dựng hình thật: chạy được, đúng cỡ, đủ chi tiết (parseModel),
//   4. lưu vào truyện (script.drawnModels) và thư viện chung để bài sau dùng lại,
//   5. lúc dựng video, gắn vào cảnh: đơn vị thay bằng vật «model» chạy đúng đường, quay đúng hướng, bắn thì đạn nổ ở chỗ trúng (applyDrawn).
// Bảng mẫu có sẵn phải khớp VEH_NAT / VEH_ALIAS trong live3d-overlay/web/auto-film.js (test/life-model-gap.test.cjs so hai bảng).
const MK = require('./life-mesh-kit.js');
const Nations = require('./life-nations.js');

const VEH_NAT = { tank: ['us', 'de', 'su', 'jp', 'vn', 'gb'], truck: ['us', 'de', 'su'], jeep: ['us', 'de', 'su'], halftrack: ['us', 'de'], howitzer: ['us', 'de', 'su'], helicopter: ['us', 'sv'] };
const VEH_ALIAS = { gb: 'gb', fr: 'us', pl: 'su', it: 'de', au: 'us', ca: 'us', nl: 'us', gr: 'us', fi: 'su', cn: 'su', sv: 'us', kr: 'us', nz: 'us' };
const FREE = ['galley', 'destroyer', 'patrol_boat', 'landing_craft', 'sampan'];
const FOOT = ['infantry', 'cavalry'];
const FINISH = ['wood', 'stone', 'ground', 'fabric', 'metal', 'water', 'leaf', 'glass', 'matte', 'brick', 'paint'];
const GUNS = new Set(['howitzer', 'tank']);   // loại này khi «fire» thì có đạn nổ ở chỗ trúng

// Cỡ thật (m) theo loại: dài (trục z), rộng (x), cao (y); số bước và số bộ phận gốc tối thiểu để không phải hình khối sơ sài.
const SPEC = {
  howitzer:   { name: 'pháo lựu / pháo dã chiến', len: [3.2, 8.5], wid: [1.2, 3.4], hgt: [1.0, 2.9], steps: 34, roots: 16,
    parts: 'nòng pháo (revolve thuôn dần, có phanh đầu nòng hoặc đầu nòng loe nếu mẫu thật có), khóa nòng, giá nòng, ống đệm giật / ống hồi lực, giáp che có khoét lỗ cho nòng (boolean subtract), trục và HAI bánh xe (lốp, vành, moay-ơ; mirror cho đối xứng), HAI càng pháo mở chữ V kèm cuốc cắm đất, tay quay nâng và xoay nòng, ống ngắm' },
  truck:      { name: 'xe tải quân sự', len: [4.8, 9.8], wid: [1.9, 3.0], hgt: [2.0, 3.8], steps: 38, roots: 18,
    parts: 'khung gầm, cabin có kính chắn gió và cửa, nắp ca-pô, lưới tản nhiệt, đèn pha, cản trước, chắn bùn, thùng xe có thành xe / khung bạt, các bánh (lốp, vành, moay-ơ) đủ trục, bình nhiên liệu, ống xả' },
  jeep:       { name: 'xe jeep / xe chỉ huy nhẹ', len: [2.9, 4.9], wid: [1.4, 2.3], hgt: [1.3, 2.6], steps: 30, roots: 14,
    parts: 'thân xe hở, nắp ca-pô, lưới tản nhiệt, đèn pha, kính chắn gió gập, hai hàng ghế, vô-lăng, cản trước sau, chắn bùn, bốn bánh (lốp, vành, moay-ơ), bánh dự phòng, thùng nhiên liệu' },
  halftrack:  { name: 'xe bán xích chở quân', len: [4.8, 7.8], wid: [1.9, 3.1], hgt: [1.8, 3.4], steps: 42, roots: 20,
    parts: 'thân bọc giáp, cabin, nắp ca-pô, lưới tản nhiệt, hai bánh trước, bộ xích sau (bánh sao, bánh đỡ, xích có mắt), thùng chở quân có thành giáp, giá súng máy' },
  tank:       { name: 'xe tăng', len: [4.6, 11.0], wid: [2.1, 4.0], hgt: [1.9, 3.9], steps: 46, roots: 22,
    parts: 'thân xe có mũi nghiêng, tháp pháo xoay có nắp chỉ huy, nòng pháo (revolve), súng máy, hai bộ xích (mắt xích, bánh sao, bánh xe đỡ, bánh dẫn hướng), chắn bùn, cửa thoát khí, đèn, ống xả' },
  helicopter: { name: 'trực thăng', len: [5.0, 18.5], wid: [1.4, 4.2], hgt: [2.0, 5.2], steps: 38, roots: 18,
    parts: 'thân (loft hoặc revolve), cabin kính, đuôi dài kèm cánh đuôi, cánh quạt chính nhiều cánh trên trục, cánh quạt đuôi, càng đáp, cửa, động cơ, đèn' },
};
const KINDS = Object.keys(VEH_NAT);

const hasModel = (kind, nat) => {
  if (FOOT.includes(kind) || FREE.includes(kind)) return true;
  const list = VEH_NAT[kind];
  return !!list && (list.includes(nat) || list.includes(VEH_ALIAS[nat]));
};
const keyOf = (kind, nat, era) => [kind, nat, era].join('|');
const natName = id => (Nations.NATIONS[id] && Nations.NATIONS[id].name) || id;
const pt = a => Array.isArray(a) && a.length === 2 && a.every(Number.isFinite);

// Đơn vị của một trận không có mẫu: [{unit, nat}]
function missingModels(battle, sides) {
  if (!battle || !Array.isArray(battle.units) || !Array.isArray(sides) || sides.length !== 2) return [];
  return battle.units.filter(u => u && typeof u === 'object' && typeof u.kind === 'string' && KINDS.includes(u.kind) && !hasModel(u.kind, sides[u.side === 'b' ? 1 : 0]))
    .map(unit => ({ unit, nat: sides[unit.side === 'b' ? 1 : 0] }));
}

// Mọi chỗ thiếu mẫu của một truyện, gộp theo (loại, nước, thời): Map key → {kind, nat, era, year, region, scenes:[n]}
function collect(script) {
  const out = new Map();
  const era = script && script.era, sides = era ? Nations.validSides(era, script.sides) : [];
  if (sides.length !== 2) return out;
  (script.scenes || []).forEach((sc, i) => {
    const ns = sc && sc.nativeStage;
    for (const { unit, nat } of missingModels(ns && ns.battle, sides)) {
      const key = keyOf(unit.kind, nat, era);
      if (!out.has(key)) out.set(key, { key, kind: unit.kind, nat, era, year: ns.period && ns.period.year, region: ns.period && Array.isArray(ns.period.regions) ? ns.period.regions.join(', ') : '', scenes: [] });
      out.get(key).scenes.push(i + 1);
    }
  });
  return out;
}

const STEP_SPEC = 'CÁC BƯỚC (bộ dựng hình tự do của Live3D, đơn vị mét): {op:"base",id,shape:"box"|"cylinder"|"cone"|"sphere"|"torus"|"plane"|"profile",size:[rộng,cao,sâu] hoặc r,h,r2,R,outline+depth,at?:[x,y,z],mat} (hộp, trụ đứng với đáy ở y=0; torus R vòng lớn, r ống); {op:"revolve",id,profile:[[bán_kính,cao],...],segments?,mat} (tiện quanh trục y: nòng, bánh, trục, tháp); {op:"sweep",id,path:[[x,y,z],...],radius,sides?,taper?,closed?,mat}; {op:"select",id,part,faces:"top"|"bottom"|"front"|"back"|"left"|"right"|[chỉ số],within?:{min,max}} rồi {op:"extrude",sel,distance,scale?} / {op:"inset",sel,amount,depth?} / {op:"material",sel,mat}; {op:"move",part,by:[dx,dy,dz]}; {op:"scale",part,by}; {op:"rotate",part,axis:"x"|"y"|"z",deg,pivot?:[x,y,z]} (CHÚ Ý: không ghi pivot thì quay quanh TÂM bộ phận; vật dựng ở gốc rồi xoay thì ghi pivot:[0,0,0] rồi mới move); {op:"bevel",part,width}; {op:"subdivide",part,levels}; {op:"mirror",part,axis,at?} (làm nửa bên kia đối xứng); {op:"array",part,count,offset:[dx,dy,dz] hoặc deg+axis} (lặp: mắt xích, nan hoa, bu-lông, cánh quạt; deg+axis quay quanh trục đi qua GỐC TỌA ĐỘ nên dựng vật lặp quanh gốc, array xong mới move tới chỗ đặt); {op:"solidify",part,thickness}; {op:"boolean",a,b,mode:"union"|"subtract"|"intersect"} (khoét lỗ thật hoặc gộp khối); {op:"join",part,to,from,at,offset?}; {op:"merge",id,parts:[...]}. Tối đa 200 bước, id bộ phận chữ thường/số/gạch dưới tối đa 31 ký tự, mọi mặt phải có vật liệu đã khai báo.';

function buildRequest(gap, { marker = '', fix = '' } = {}) {
  const s = SPEC[gap.kind], nation = natName(gap.nat);
  const when = gap.year ? `năm ${gap.year}` : `thời kỳ ${gap.era}`;
  return [
    `Bạn là họa sĩ dựng hình 3D quân sự cho phần mềm dựng phim Live3D. Phần mềm KHÔNG có sẵn mẫu «${gap.kind}» của ${nation}, nên bạn viết LỆNH VẼ để Live3D tự dựng đúng vật đó, chi tiết như mẫu có sẵn của các nước khác. Không dựng hình khối đơn giản cho có, không đổi sang mẫu nước khác.`,
    `VẬT CẦN VẼ: ${s.name} của ${nation}, ${when}${gap.region ? ', địa bàn ' + gap.region : ''}. Chọn ĐÚNG mẫu thật mà quân đội ${nation} dùng loại này vào lúc đó (ghi tên mẫu thật vào "name"), với kích thước, hình dáng, kết cấu, màu sơn / ngụy trang và ký hiệu đúng mẫu đó.`,
    `QUY ƯỚC: đầu xe / nòng pháo / mũi hướng +Z (phía trước), +X bên phải, +Y lên; mặt đất y=0 (đáy bánh, đế càng chạm y=0); thân đặt giữa x=0 và z gần 0; kích thước thật (mét): dài ${s.len[0]}–${s.len[1]} m theo z, rộng ${s.wid[0]}–${s.wid[1]} m, cao ${s.hgt[0]}–${s.hgt[1]} m.`,
    `CHI TIẾT BẮT BUỘC: ${s.parts}. Tối thiểu ${s.steps} bước và ${s.roots} bộ phận gốc (base / revolve / sweep), dùng ít nhất 5 loại thao tác khác nhau (revolve cho vật tròn xoay, boolean khoét lỗ, mirror / array cho vật đối xứng và lặp lại, bevel vát cạnh, extrude / inset cho mặt phẳng), ít nhất 3 vật liệu (kim loại, sơn, cao su / kính / gỗ...).`,
    'GHÉP THÀNH MỘT VẬT: cuối cùng mọi bộ phận phải được nối thành MỘT vật duy nhất bằng {op:"join"} hoặc bước {op:"merge",id:"...",parts:[tất cả id bộ phận còn lại]} (bộ phận đứng rời sẽ bị bộ dựng hình từ chối). Phần bị boolean khoét (b) tự biến mất, đừng đưa vào merge.',
    STEP_SPEC,
    'MATERIALS: {"id":{"finish":"wood"|"stone"|"ground"|"fabric"|"metal"|"water"|"leaf"|"glass"|"matte"|"brick"|"paint","color":"#RRGGBB"}} 3–12 vật liệu, id chữ thường / số / gạch dưới tối đa 24 ký tự.',
    'Trả về DUY NHẤT một JSON (không markdown, không giải thích): {"name":"tên mẫu thật","materials":{...},"steps":[...]}',
    ...(fix ? ['LẦN TRƯỚC CHƯA ĐẠT: ' + fix + ' Sửa lại và trả về JSON đầy đủ.'] : []),
    ...(marker ? [`(dòng cuối cùng của trả lời chỉ gồm đúng một từ: MSDONE${marker})`, `MSEND${marker}`] : []),
  ].join('\n');
}

const fail = fix => Object.assign(Error(fix), { fixable: true, fix });
const size = (lo, hi, k) => hi[k] - lo[k];
const inside = (v, r) => v >= r[0] && v <= r[1];

// Các «khối» liền nhau (chung đỉnh) của lưới đã dựng; khối nào không chạm (cách ≤ 6 cm) vào cụm thân chính là khối lơ lửng / rơi rời.
function looseShells(r) {
  const key = (x, y, z) => Math.round(x * 1e4) + ',' + Math.round(y * 1e4) + ',' + Math.round(z * 1e4);
  const id = new Map(), par = [];
  const find = i => { while (par[i] !== i) { par[i] = par[par[i]]; i = par[i]; } return i; };
  const idOf = (x, y, z) => { const k = key(x, y, z); let v = id.get(k); if (v === undefined) { v = par.length; id.set(k, v); par.push(v); } return v; };
  const tris = [];
  for (const buf of MK.toBuffers(r)) {
    const P = buf.positions;
    for (let i = 0; i + 8 < P.length; i += 9) { const a = idOf(P[i], P[i + 1], P[i + 2]), b = idOf(P[i + 3], P[i + 4], P[i + 5]), c = idOf(P[i + 6], P[i + 7], P[i + 8]); tris.push([a, i, P, buf]); par[find(b)] = find(a); par[find(c)] = find(a); }
  }
  const sh = new Map();
  for (const [a, i, P] of tris) {
    const root = find(a); let o = sh.get(root);
    if (!o) sh.set(root, o = { lo: [1e9, 1e9, 1e9], hi: [-1e9, -1e9, -1e9], n: 0 });
    o.n++;
    for (let v = 0; v < 3; v++) for (let k = 0; k < 3; k++) { const x = P[i + v * 3 + k]; if (x < o.lo[k]) o.lo[k] = x; if (x > o.hi[k]) o.hi[k] = x; }
  }
  const list = [...sh.values()];
  if (list.length < 2) return { shells: list.length, loose: [], body: list[0] || null };
  const gapOf = (a, b) => Math.hypot(...[0, 1, 2].map(k => Math.max(0, a.lo[k] - b.hi[k], b.lo[k] - a.hi[k])));
  const grp = list.map((_, i) => i), gf = i => { while (grp[i] !== i) { grp[i] = grp[grp[i]]; i = grp[i]; } return i; };
  for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++) if (gapOf(list[i], list[j]) <= .06) grp[gf(j)] = gf(i);
  const weight = new Map(); list.forEach((o, i) => weight.set(gf(i), (weight.get(gf(i)) || 0) + o.n));
  const main = [...weight.entries()].sort((a, b) => b[1] - a[1])[0][0];
  const body = { lo: [1e9, 1e9, 1e9], hi: [-1e9, -1e9, -1e9], n: 0 };
  list.forEach((o, i) => { if (gf(i) === main) for (let k = 0; k < 3; k++) { body.lo[k] = Math.min(body.lo[k], o.lo[k]); body.hi[k] = Math.max(body.hi[k], o.hi[k]); body.n += o.n; } });
  const loose = list.filter((_, i) => gf(i) !== main).map(o => ({ ...o, away: Math.min(...list.filter((_, i) => gf(i) === main).map(m => gapOf(o, m))) })).sort((a, b) => Math.hypot(...[0, 1, 2].map(k => b.hi[k] - b.lo[k])) - Math.hypot(...[0, 1, 2].map(k => a.hi[k] - a.lo[k])));
  return { shells: list.length, loose, body };
}

// Kiểm một mẫu do Muse viết; trả về {name, materials, steps}. Sai thì ném lỗi có thể sửa (fixable) kèm lời chỉ đúng chỗ.
function parseModel(raw, gap) {
  const s = SPEC[gap.kind];
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw fail('Trả về phải là một JSON {name, materials, steps}.');
  const mats = raw.materials, steps = raw.steps;
  if (!mats || typeof mats !== 'object' || Array.isArray(mats) || Object.keys(mats).length < 3 || Object.keys(mats).length > 12) throw fail('materials cần 3–12 vật liệu.');
  for (const [id, m] of Object.entries(mats)) {
    if (!/^[a-z][a-z0-9_]{0,23}$/.test(id)) throw fail(`vật liệu «${String(id).slice(0, 30)}»: id chữ thường / số / gạch dưới, bắt đầu bằng chữ, tối đa 24 ký tự.`);
    if (!m || !FINISH.includes(m.finish) || typeof m.color !== 'string' || !/^#[a-f\d]{6}$/i.test(m.color)) throw fail(`vật liệu «${id}»: cần finish (${FINISH.join(', ')}) và color dạng #RRGGBB.`);
  }
  if (!Array.isArray(steps) || !steps.length) throw fail('steps cần là danh sách bước dựng.');
  if (steps.length < s.steps) throw fail(`mới ${steps.length} bước, cần ít nhất ${s.steps} bước: vẽ thêm chi tiết (${s.parts}).`);
  if (steps.length > 200) throw fail('steps tối đa 200 bước.');
  const roots = steps.filter(x => x && ['base', 'revolve', 'sweep'].includes(x.op)).length, ops = new Set(steps.map(x => x && x.op));
  if (roots < s.roots) throw fail(`mới ${roots} bộ phận gốc, cần ít nhất ${s.roots}: vẽ thêm các bộ phận (${s.parts}).`);
  if (ops.size < 5) throw fail(`mới ${ops.size} loại thao tác (${[...ops].join(', ')}), cần ít nhất 5: dùng thêm revolve, boolean, mirror hoặc array, bevel, extrude / inset.`);
  let r;
  try { r = MK.run({ steps }, { materials: new Set(Object.keys(mats)) }); } catch (e) { throw fail('Live3D chạy chuỗi bước và báo: ' + e.message); }
  for (const [id, M] of r.parts) if (M.f.some(f => !f.m)) throw fail(`bộ phận «${id}» có mặt chưa có vật liệu: thêm mat vào bước tạo nó (hoặc bước material).`);
  const sh = looseShells(r);
  if (sh.loose.length) {
    const f = v => v.toFixed(2), c = o => `(${[0, 1, 2].map(k => f((o.lo[k] + o.hi[k]) / 2)).join(', ')})`, dims = o => [0, 1, 2].map(k => f(o.hi[k] - o.lo[k])).join('×');
    const ex = sh.loose.slice(0, 3).map(o => `khối cỡ ${dims(o)} m ở ${c(o)} cách thân ${f(o.away)} m`).join('; ');
    throw fail(`${sh.loose.length} khối lơ lửng / rơi rời, không chạm vào thân (thân chính chiếm x ${f(sh.body.lo[0])}…${f(sh.body.hi[0])}, y ${f(sh.body.lo[1])}…${f(sh.body.hi[1])}, z ${f(sh.body.lo[2])}…${f(sh.body.hi[2])}): ${ex}. Nguyên nhân hay gặp: «rotate» không ghi pivot thì quay quanh TÂM bộ phận rồi «move» đi lệch; vật dựng ở gốc (revolve / cylinder trục y) thì ghi pivot:[0,0,0] khi rotate rồi mới move tới chỗ đặt. «array» có deg+axis quay quanh trục đi qua GỐC TỌA ĐỘ (0,0,0): dựng vật lặp (bu-lông, nan hoa) quanh gốc, array xong mới move. Đặt lại để mọi khối chạm hoặc lồng vào thân.`);
  }
  const b = MK.bounds(r), L = size(b.lo, b.hi, 2), W = size(b.lo, b.hi, 0), H = size(b.lo, b.hi, 1);
  const got = `dài ${L.toFixed(2)} m (z), rộng ${W.toFixed(2)} m (x), cao ${H.toFixed(2)} m (y)`;
  if (!inside(L, s.len) || !inside(W, s.wid) || !inside(H, s.hgt)) throw fail(`cỡ vật sai: hiện ${got}; ${s.name} thật dài ${s.len.join('–')} m, rộng ${s.wid.join('–')} m, cao ${s.hgt.join('–')} m. Đổi kích thước các bộ phận cho đúng cỡ thật.`);
  if (b.lo[1] < -.2 || b.lo[1] > .3) throw fail(`đáy vật ở y=${b.lo[1].toFixed(2)}; đáy bánh / đế phải chạm mặt đất y=0 (dời cả vật lên hoặc xuống).`);
  if (Math.abs((b.lo[0] + b.hi[0]) / 2) > .3 * Math.max(W, 1)) throw fail(`vật lệch khỏi x=0 (giữa ở x=${((b.lo[0] + b.hi[0]) / 2).toFixed(2)}): đặt đối xứng quanh x=0.`);
  if (Math.abs((b.lo[2] + b.hi[2]) / 2) > .45 * L) throw fail(`vật lệch khỏi gốc theo z (giữa ở z=${((b.lo[2] + b.hi[2]) / 2).toFixed(2)}): đặt khoảng giữa thân gần z=0, đầu / nòng hướng +Z.`);
  return { name: String(raw.name || '').slice(0, 80), materials: mats, steps, kind: gap.kind, nat: gap.nat, era: gap.era, length: +L.toFixed(2) };
}

// ---- gắn mẫu đã vẽ vào dòng thời gian đã biên dịch (khóa mốc đã thành p = % thời lượng cảnh)
const wrap = a => { while (a > Math.PI) a -= 2 * Math.PI; while (a <= -Math.PI) a += 2 * Math.PI; return a; };
const fnv = s => { let h = 2166136261; for (const c of s) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return (h >>> 0).toString(36).slice(0, 5); };
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

function posAt(u, p) {   // vị trí đơn vị tại p (nội suy giữa hai mốc; đứng yên khi hold / fire / prone / fall)
  const k = u.keys; let i = 0; while (i + 1 < k.length && k[i + 1].p <= p) i++;
  const a = k[i], c = k[i + 1];
  if (!c || ['hold', 'fire', 'prone', 'fall'].includes(a.do)) return a.at;
  const t = (p - a.p) / (c.p - a.p);
  return [a.at[0] + (c.at[0] - a.at[0]) * t, a.at[1] + (c.at[1] - a.at[1]) * t];
}

function place(ns, unit, model, gap) {
  const battle = ns.battle, left = battle.units.filter(u => u !== unit);
  const keys = unit.keys;
  if (!Array.isArray(keys) || !keys.length || !keys.every(k => k && Number.isFinite(k.p) && pt(k.at))) return 'mốc của đơn vị chưa có p';
  // đơn vị này là phe duy nhất của một bên: cho một tổ lính đứng ở chỗ vật (pháo luôn có kíp pháo) để trận vẫn đủ hai phe
  let crew = null;
  if (new Set(left.map(u => u.side)).size < 2) {
    crew = { id: unit.id.slice(0, 29) + '_crew', side: unit.side, kind: 'infantry', count: Math.max(3, Math.min(6, (unit.count || 1) * 3)), formation: 'scatter', spacing: 2.5, keys: keys.map(k => ({ p: k.p, at: [k.at[0], k.at[1]], do: 'hold', ...(pt(k.face) ? { face: k.face } : {}) })) };
    left.push(crew);
  }
  if (left.length < 2 || left.length > 12) return 'trận không gắn được thêm vật (quá ít / quá nhiều đơn vị)';
  const count = Math.max(1, Math.min(unit.count || 1, 6)), objs = ns.objects || (ns.objects = []);
  if (objs.length + count > 110) return 'cảnh đã có quá nhiều đối tượng';
  const prefix = 'dm' + fnv(keyOf(gap.kind, gap.nat, gap.era)) + '_';
  const mats = ns.materials || (ns.materials = {});
  const need = Object.keys(model.materials).filter(id => !mats[prefix + id]);
  if (Object.keys(mats).length + need.length > 24) return 'cảnh không còn chỗ cho vật liệu';
  for (const id of need) mats[prefix + id] = { ...model.materials[id] };
  const steps = model.steps.map(s => (s && typeof s.mat === 'string' && model.materials[s.mat]) ? { ...s, mat: prefix + s.mat } : s);
  const first = Object.keys(model.materials)[0], ground = Number(ns.terrain && ns.terrain.height) || 0;
  const spacing = Number.isFinite(unit.spacing) ? unit.spacing : Math.max(4, (model.length || 5) * 1.3);
  const tgt = k => { const t = k.target && left.find(u => u.id === k.target); return t && Array.isArray(t.keys) && t.keys.length && t.keys.every(q => q && Number.isFinite(q.p) && pt(q.at)) ? posAt(t, k.p) : null; };
  const foes = left.filter(u => u.side !== unit.side && Array.isArray(u.keys) && u.keys.length && pt(u.keys[0].at));
  const foe = foes.length ? [foes.reduce((m, u) => m + u.keys[0].at[0], 0) / foes.length, foes.reduce((m, u) => m + u.keys[0].at[1], 0) / foes.length] : null;
  const angles = keys.map((k, i) => {
    const face = pt(k.face) ? k.face : tgt(k);
    const next = keys[i + 1];
    const moving = ['move', 'advance', 'retreat'].includes(k.do) && next && Math.hypot(next.at[0] - k.at[0], next.at[1] - k.at[1]) >= 1;
    let to = null;
    if (face && !moving) to = face; else if (moving) to = k.do === 'retreat' ? [2 * k.at[0] - next.at[0], 2 * k.at[1] - next.at[1]] : next.at;
    return to && Math.hypot(to[0] - k.at[0], to[1] - k.at[1]) > .5 ? Math.atan2(to[0] - k.at[0], to[1] - k.at[1]) : null;
  });
  // hướng theo mốc: mặt về chỗ nhắm / mục tiêu khi đứng bắn, theo hướng đi khi di chuyển; chưa rõ hướng thì giữ hướng trước; mốc đầu chưa rõ thì quay về phía địch (pháo không bao giờ quay lưng)
  let prev = angles.find(a => a != null);
  if (prev == null) prev = foe && Math.hypot(foe[0] - keys[0].at[0], foe[1] - keys[0].at[1]) > .5 ? Math.atan2(foe[0] - keys[0].at[0], foe[1] - keys[0].at[1]) : 0;
  const yaws = angles.map(a => { if (a != null) prev = prev + wrap(a - prev); return prev; });
  const names = [];
  for (let i = 0; i < count; i++) {
    const along = unit.formation === 'column', c = (i - (count - 1) / 2) * spacing;
    const at = (k, j) => { const y = yaws[j], dx = along ? -Math.sin(y) * c : Math.cos(y) * c, dz = along ? -Math.cos(y) * c : -Math.sin(y) * c; return [clamp(k.at[0] + dx, -100, 100), ground, clamp(k.at[1] + dz, -100, 100)]; };
    const id = (unit.id.slice(0, 33) + '_' + (i + 1));
    const o = { id, kind: 'model', mat: prefix + first, at: at(keys[0], 0), yaw: clamp(yaws[0], -6.28, 6.28), steps };
    const stays = keys.every((k, j) => Math.hypot(k.at[0] - keys[0].at[0], k.at[1] - keys[0].at[1]) < .5 && Math.abs(yaws[j] - yaws[0]) < .02);
    if (!stays && keys.length > 1) o.motion = keys.map((k, j) => ({ p: j ? k.p : 0, at: at(k, j), yaw: clamp(yaws[j], -6.28, 6.28) }));
    objs.push(o); names.push(id);
  }
  // pháo / xe tăng bắn: đạn nổ ở chỗ mục tiêu đúng lúc bắn (đơn vị có mẫu sẵn cũng được Live3D cho chớp nòng và vệt đạn; mẫu tự vẽ thì có đạn nổ)
  const events = Array.isArray(battle.events) ? battle.events.slice() : [];
  if (GUNS.has(gap.kind)) for (const k of keys) {
    if (k.do !== 'fire') continue; const t = tgt(k); if (!t) continue;
    events.push({ p: k.p, kind: 'shell', at: [clamp(t[0], -400, 400), clamp(t[1], -400, 400)], radius: 8, count: Math.min(3, count) });
  }
  if (events.length > 24) events.length = 24;
  events.sort((a, b) => a.p - b.p);
  if (events.length) battle.events = events;
  battle.units = left;
  for (const u of left) for (const k of Array.isArray(u.keys) ? u.keys : []) if (k && k.target === unit.id) { if (crew) k.target = crew.id; else { delete k.target; if (k.do === 'fire') k.do = 'hold'; else if (k.do === 'advance') k.do = 'move'; } }
  return '';
}

// Dòng thời gian đã biên dịch + thư viện mẫu của truyện (timeline.drawnModels): thay mọi đơn vị thiếu mẫu bằng vật tự vẽ.
// Trả về {notes, left}: ghi chú đã làm và danh sách chỗ vẫn thiếu (chưa có mẫu vẽ hoặc không gắn được).
function applyDrawn(timeline) {
  const notes = [], left = [], lib = (timeline && timeline.drawnModels) || {};
  const sides = Array.isArray(timeline && timeline.sides) ? timeline.sides.map(x => x && x.id) : [], era = timeline && timeline.era;
  if (!era || sides.length !== 2) return { notes, left };
  (timeline.scenes || []).forEach((sc, i) => {
    const ns = sc && sc.nativeStage;
    if (!ns || !ns.battle) return;
    for (const { unit, nat } of missingModels(ns.battle, sides)) {
      const gap = { kind: unit.kind, nat, era }, model = lib[keyOf(unit.kind, nat, era)], who = `Cảnh ${i + 1}: «${unit.id}» (${unit.kind} của ${natName(nat)})`;
      if (!model) { left.push(`${who} chưa có mẫu vẽ.`); continue; }
      const why = place(ns, unit, model, gap);
      if (why) left.push(`${who} có mẫu vẽ nhưng chưa gắn được: ${why}.`);
      else notes.push(`${who}: Muse tự vẽ «${model.name || unit.kind}» (${model.steps.length} bước) thay cho mẫu có sẵn, chạy theo đường đi của đơn vị.`);
    }
  });
  return { notes, left };
}

// Truyện đã có đủ mẫu vẽ bù cho mọi chỗ thiếu chưa (mẫu hợp lệ, kiểm lại bằng parseModel)?
function complete(script) {
  const need = collect(script), have = script && script.drawnModels && typeof script.drawnModels === 'object' ? script.drawnModels : {};
  for (const gap of need.values()) { try { parseModel(have[gap.key], gap); } catch { return false; } }
  return true;
}

module.exports = { looseShells, VEH_NAT, VEH_ALIAS, SPEC, KINDS, hasModel, keyOf, natName, missingModels, collect, complete, buildRequest, parseModel, applyDrawn };
