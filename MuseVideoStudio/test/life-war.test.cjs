// Nhóm «Chiến tranh» trong tab «Truyện đời thường»: kế hoạch (thiết lập từng tập, prompt, đọc dàn ý, chuẩn hóa, dòng thời gian, bộ đăng) và bộ dựng Blender (nguồn).
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Plan = require('../src/life-plan.js');

const WAR_PLACES = Object.keys(Plan.PLACES).filter(p => Plan.PLACES[p].war);
const seeded = seed => { let x = seed >>> 0; return () => ((x = (Math.imul(x, 1664525) + 1013904223) >>> 0) / 4294967296); };
const SENTENCES = ['We held the ridge road that morning with eleven people and one working radio.', 'The lamp on the table had been lit before dawn and nobody told us who had trimmed its wick.', '“Count them again,” the sergeant said, and I counted again, slowly.', 'Down in the valley a bell was ringing at the wrong hour.', 'I wrote the number on my wrist with a stub of chalk.', 'Then the radio gave one click, and the whole room stood very still.'];
const narration = n => SENTENCES.map((s, i) => (i === 0 ? `Scene ${n}: ` : '') + s).join(' ');

function warConfig(extra = {}) {
  const warSetup = Plan.selectWarSetup({ era: 'ww2', kind: 'human', rand: seeded(5) });
  const recipe = Plan.selectRecipe({ category: 'war', kind: 'human', history: [] });
  return Plan.options({ category: 'war', era: 'ww2', warKind: 'human', minutes: 6, storyRecipe: recipe.id, warSetup, history: [], ...extra });
}
function outlineJson(over = {}) {
  const places = ['warcamp', 'trench', 'warcamp', 'ruins', 'trench', 'battlefield', 'warroom', 'trench'];
  return JSON.stringify({
    title: 'Eleven Names Chalked on One Wrist', hook: 'The radio will click once more before dawn, and I still do not know whose wrist I am supposed to find.',
    premise: 'A signals corporal must find the one unit that missed the order to withdraw before the ridge road closes.',
    turn: 'The corporal learns the missing unit has been answering with lamps, not the radio, because its set was buried yesterday.',
    payoff: 'She lights the old trench lamp in the pattern of the missing unit and the eleven walk out before the road closes.',
    signature: 'A trench lamp trimmed by someone unseen every night, its wick pattern the unit’s private signal.',
    theme: 'The corporal trusts a small unglamorous habit over the radio and it saves the unit.', weather: 'thin fog at dawn',
    cast: [{ id: 'me', role: 'soldier', side: 'a', skin: 'olive', facial: 'mustache', note: 'Anh, signals corporal' }, { id: 'sgt', role: 'officer', side: 'a', skin: 'tan', facial: 'beard', note: 'the sergeant' }, { id: 'nurse', role: 'medic', side: 'a', skin: 'fair', note: 'field medic' }],
    scenes: Array.from({ length: 16 }, (_, i) => ({ n: i + 1, place: places[i % places.length], tod: ['morning', 'day', 'evening', 'night'][i % 4], title: `Moment ${i + 1}`, summary: `The corporal checks the lamp and counts the names again, scene ${i + 1}, and finds one more gap in the line.` })),
    ...over
  });
}

test('thiết lập tập chiến tranh: tôn trọng lựa chọn, đổi thời kỳ khi để trống và không lặp liền kề', () => {
  const fixed = Plan.selectWarSetup({ era: 'vietnam', kind: 'battle', rand: seeded(1) });
  assert.equal(fixed.era, 'vietnam'); assert.equal(fixed.kind, 'battle'); assert.ok(fixed.vantage && fixed.weather);
  const seen = new Set(); let hist = [];
  for (let i = 0; i < 12; i++) {
    const s = Plan.selectWarSetup({ history: hist, rand: seeded(100 + i) });
    assert.ok(Plan.WAR_ERAS[s.era]); assert.ok(Plan.WAR_KINDS.includes(s.kind));
    if (hist[0]) assert.notEqual(s.era, hist[0].era, 'hai tập liền nhau không cùng thời kỳ khi để Muse tự chọn');
    seen.add(s.era); hist = [{ era: s.era, warKind: s.kind, vantage: s.vantage, weather: s.weather }, ...hist];
  }
  assert.ok(seen.size >= 3, 'đủ các thời kỳ khác nhau');
});

test('chọn công thức: nhóm chiến tranh chỉ lấy công thức chiến tranh, nhóm khác không bao giờ lấy', () => {
  for (const kind of ['human', 'battle']) for (let i = 0; i < 8; i++) {
    const r = Plan.selectRecipe({ category: 'war', kind, history: [], rand: seeded(i) });
    assert.ok(r.groups.includes('war') && r.kind === kind, `${r.id} thuộc loại ${kind}`);
  }
  for (const cat of ['aging', 'kindness', 'friends']) for (let i = 0; i < 6; i++) assert.ok(!Plan.selectRecipe({ category: cat, history: [], rand: seeded(i) }).groups.includes('war'));
});

test('prompt dàn ý chiến tranh có đủ ràng buộc: điểm nhấn, độc, không đồ họa, thời kỳ và thời tiết từ công cụ', () => {
  const cfg = warConfig();
  const ins = Plan.buildOutlineInstruction(cfg);
  for (const must of ['signature', 'KHÔNG ĐỒ HỌA', 'ĐỘC, KHÔNG CHUNG CHUNG', cfg.warSetup.vantage, cfg.warSetup.weather]) assert.ok(ins.includes(must), 'prompt có: ' + must);
  assert.ok(/Thế chiến|World War|Second World War|1939|1945/i.test(ins), 'nêu thời kỳ');
  for (const role of Plan.WAR_ROLES) assert.ok(ins.includes(role));
  const scenes = Plan.buildScenesInstruction(warConfig(), Plan.parseOutline(outlineJson(), warConfig()), { marker: 'w1w2', range: [1, 4] });
  for (const must of ['9a.', '9d.', '9e.', 'aim_rifle', 'fire_rifle', 'gunfire', 'shelling']) assert.ok(scenes.includes(must), 'lượt cảnh có: ' + must);
});

test('prompt đời thường không lộ từ vựng chiến tranh', () => {
  const normal = Plan.buildOutlineInstruction(Plan.options({ category: 'aging', minutes: 6, history: [] }));
  for (const w of ['aim_rifle', 'fire_rifle', 'trench', 'signature', 'soldier']) assert.ok(!normal.includes(w), 'không có ' + w);
});

test('đọc dàn ý chiến tranh: người kể không bị ép thành ông già, giữ phe, da, râu và điểm nhấn', () => {
  const o = Plan.parseOutline(outlineJson(), warConfig());
  const me = o.cast.find(c => c.id === 'me');
  assert.equal(me.role, 'soldier'); assert.equal(me.side, 'a'); assert.equal(me.skin, 'olive'); assert.equal(me.facial, 'mustache');
  assert.equal(o.cast.find(c => c.id === 'nurse').facial, undefined);
  assert.ok(o.signature.length > 20 && o.theme.length > 20); assert.equal(o.era, Plan.parseOutline(outlineJson(), warConfig()).era);
  assert.ok(o.scenes.every(s => WAR_PLACES.includes(s.place)));
});

test('đọc dàn ý chiến tranh: thiếu điểm nhấn, từ đồ họa và mô-típ phổ biến đều bị trả lại để viết lại', () => {
  const cfg = warConfig();
  assert.throws(() => Plan.parseOutline(outlineJson({ signature: '' }), cfg), e => e.fixable || /signature/i.test(e.message + (e.hint || '')));
  assert.throws(() => Plan.parseOutline(outlineJson({ theme: 'x' }), cfg));
  assert.throws(() => Plan.parseOutline(outlineJson({ premise: 'A signals corporal finds a soldier lying in a pool of blood near the ridge road tonight.' }), cfg), e => /đồ họa/.test(e.message));
  assert.throws(() => Plan.parseOutline(outlineJson({ turn: 'A quiet Christmas truce opens on the ridge and both lines trade stories about home.' }), cfg), e => /phổ biến|Mô-típ|fixable/.test(e.message + (e.hint || '')) || e.fixable);
  assert.throws(() => Plan.parseOutline(outlineJson({ hook: 'It was the winter of 1943 and the ridge road was closing.' }), cfg));
});

test('đọc dàn ý chiến tranh: signature trùng tập trước bị từ chối', () => {
  const cfg = warConfig({ history: [{ title: 'Another Night', hook: 'x', premise: 'y', turn: 'z', signature: 'A trench lamp trimmed by someone unseen every night, its wick pattern the unit’s private signal.', era: 'ww2', createdAt: 1 }] });
  assert.throws(() => Plan.parseOutline(outlineJson(), cfg));
});

test('soát cảnh: lời đọc có từ đồ họa bị bắt, pose bắn súng hợp lệ', () => {
  const o = Plan.parseOutline(outlineJson(), warConfig());
  const scene = (n, text) => ({ n, narration: text, cam: 'push', mood: 'cool', actors: [{ id: 'me', at: 'stand1', beats: [{ s: 0, pose: 'aim_rifle', face: 'stiff' }, { s: 1, pose: 'shoot', face: 'stiff' }] }] });
  const ok = new Map([[1, scene(1, narration(1))]]);
  assert.deepEqual(Plan.checkScenes(ok, [1, 1], o).issues.filter(Boolean).filter(t => /pose/.test(t.text || t)), []);
  const bad = new Map([[1, scene(1, narration(1).replace('eleven people', 'a pool of blood'))]]);
  const res = Plan.checkScenes(bad, [1, 1], o);
  assert.ok(JSON.stringify(res).includes('đồ họa'));
});

test('chuẩn hóa và dòng thời gian: thời kỳ, phe, da, râu, thời tiết và fx đi tới Blender; fx bị bỏ ở bối cảnh thường', () => {
  const o = Plan.parseOutline(outlineJson(), warConfig());
  const items = new Map();
  o.scenes.forEach((s, i) => items.set(i + 1, {
    n: i + 1, narration: narration(i + 1), cam: ['push', 'pull', 'pan_l', 'hold'][i % 4], mood: 'cool', ...(i === 3 ? { fx: 'shelling' } : i === 5 ? { fx: 'gunfire' } : i === 6 ? { fx: 'Fire!' } : {}),
    actors: [{ id: 'me', at: Plan.PLACES[s.place].stands[0], beats: [{ s: 0, pose: i === 5 ? 'fire_rifle' : 'hold_rifle', face: 'stiff' }, { s: 2, pose: 'salute', face: 'neutral' }] }]
  }));
  const script = Plan.assemble(o, items);
  const { script: norm, issues } = Plan.normalizeScript(script);
  assert.ok(!issues.some(i => /pose|bối cảnh/.test(i.text)), JSON.stringify(issues));
  const tl = Plan.compile(norm, { durations: norm.scenes.map(() => 20) });
  assert.equal(tl.era, 'ww2'); assert.ok(tl.scenes.every(sc => WAR_PLACES.includes(sc.place)));
  const me = tl.scenes[0].actors.find(a => a.id === 'me');
  assert.equal(me.side, 'a'); assert.equal(me.skin, 'olive'); assert.equal(me.facial, 'mustache');
  assert.equal(tl.scenes[3].fx, 'shelling'); assert.equal(tl.scenes[5].fx, 'gunfire'); assert.equal(tl.scenes[6].fx, undefined, 'fx lạ bị bỏ');
  assert.ok(tl.scenes[5].actors[0].keys.some(k => k.pose === 'fire_rifle'));
  const everyday = Plan.normalizeScript({ ...script, scenes: script.scenes.map(s => ({ ...s, place: 'cafe', fx: 'shelling', actors: s.actors.map(a => ({ ...a, keys: undefined, beats: [{ s: 0, pose: 'stand', face: 'neutral' }], at: 'stand1' })) })) }).script;
  assert.ok(everyday.scenes.every(s => s.fx === undefined), 'fx chỉ có ở bối cảnh chiến tranh');
});

test('tư thế bắn súng: có trong từ vựng chiến tranh, có bí danh, không lộ ở truyện đời thường', () => {
  for (const p of ['aim_rifle', 'fire_rifle']) assert.ok(Plan.POSES[p] && Plan.POSES[p].war);
  for (const a of ['shoot', 'firing', 'fire', 'aim', 'take_aim']) assert.ok(['aim_rifle', 'fire_rifle'].includes(Plan.poseOf(a)), a);
  const normal = Plan.buildScenesInstruction(Plan.options({ category: 'aging', minutes: 6 }), { title: 't', hook: 'h', premise: 'p', turn: 't', payoff: 'p', cast: [{ id: 'me', role: 'elder_man', note: '' }], scenes: Array.from({ length: 16 }, () => ({ place: 'cafe', tod: 'day', title: 't', summary: 's' })) }, { marker: 'n1n2', range: [1, 4] });
  assert.ok(!normal.includes('fire_rifle'));
});

test('bộ đăng chiến tranh nói rõ đây là dựng lại, không đồ họa', () => {
  const o = Plan.parseOutline(outlineJson(), warConfig());
  const items = new Map(o.scenes.map((s, i) => [i + 1, { n: i + 1, narration: narration(i + 1), cam: 'push', mood: 'cool', actors: [{ id: 'me', at: Plan.PLACES[s.place].stands[0], beats: [{ s: 0, pose: 'hold_rifle', face: 'stiff' }] }] }]));
  const { script } = Plan.normalizeScript(Plan.assemble(o, items));
  const pack = Plan.publishPack(script, Plan.compile(script, { durations: script.scenes.map(() => 20) }));
  assert.ok(/dramatized/i.test(pack.description) && /No graphic violence/i.test(pack.description));
  assert.ok(pack.tags.includes('war stories'));
});

test('Blender: bối cảnh chiến tranh, tư thế bắn, hiệu ứng xa và vòng đời máy quay có trong mã nguồn', () => {
  const src = fs.readFileSync(path.join(__dirname, '../src/life-blender.py'), 'utf8');
  for (const p of WAR_PLACES) assert.ok(src.includes(`'${p}'`), p);
  for (const w of ['aim_rifle', 'fire_rifle', 'WarFX', "'gunfire'", "'shelling'", "'smoke'", 'fire_clock', 'aim_dir', 'facial', "data.get('skin')"]) assert.ok(src.includes(w), w);
  assert.ok(/FIN=sc\['place'\] in WAR_SETS/.test(src), 'hoàn thiện hình chỉ cho nhóm chiến tranh');
});

test('mô tả trận địa từng cảnh («war»): AI được yêu cầu viết, được chuẩn hóa, đi tới Blender; bỏ ở bối cảnh thường', () => {
  const o = Plan.parseOutline(outlineJson(), warConfig());
  const ins = Plan.buildScenesInstruction(Plan.options(warConfig()), o, { marker: 'w1', range: [1, 4] });
  assert.match(ins, /9f\./); assert.match(ins, /"war":\{"battle"/);
  for (const f of ['trench', 'bunker', 'riverbank', 'naval', 'fog']) assert.ok(ins.includes(f), f);
  assert.deepEqual(Plan.warSpecOf({ battle: 'Artillery', troops: 'lots', terrain: 'hilly', cover: 'trenches, barbed wire, castle', weather: 'Foggy', vehicles: ['tanks', 'warship', 'ufo'] }),
    { battle: 'shelling', troops: 'many', terrain: 'hills', weather: 'fog', cover: ['trench', 'wire'], vehicles: ['tank', 'ship'] });
  assert.equal(Plan.warSpecOf({ battle: 'dance' }), null);
  assert.deepEqual(Plan.warSpecOf({ battle: 'infantry', demolish: 'Blow_Bridge' }), { battle: 'infantry', demolish: 'bridge' });
  assert.deepEqual(Plan.warSpecOf({ demolish: 'highway' }), { demolish: 'road' });
  assert.equal(Plan.warSpecOf({ demolish: 'dam' }), null);
  assert.ok(ins.includes('demolish'));
  const items = new Map();
  o.scenes.forEach((s, i) => items.set(i + 1, {
    n: i + 1, narration: narration(i + 1), cam: 'hold', mood: 'cool', war: i === 2 ? { battle: 'armor', troops: 'few', terrain: 'craters', cover: ['ruins'], weather: 'rain', vehicles: ['tank'] } : undefined,
    actors: [{ id: 'me', at: Plan.PLACES[s.place].stands[0], beats: [{ s: 0, pose: 'hold_rifle', face: 'stiff' }] }]
  }));
  const { script: norm } = Plan.normalizeScript(Plan.assemble(o, items));
  const tl = Plan.compile(norm, { durations: norm.scenes.map(() => 20) });
  assert.deepEqual(tl.scenes[2].war, { battle: 'armor', troops: 'few', terrain: 'craters', weather: 'rain', cover: ['ruins'], vehicles: ['tank'], enemy: 'distant', action: 'defend' });
  assert.equal(tl.scenes[1].war, undefined);
  const everyday = Plan.normalizeScript({ ...Plan.assemble(o, items), scenes: Plan.assemble(o, items).scenes.map(s => ({ ...s, place: 'cafe', actors: s.actors.map(a => ({ ...a, beats: [{ s: 0, pose: 'stand', face: 'neutral' }], at: 'stand1' })) })) }).script;
  assert.ok(everyday.scenes.every(s => s.war === undefined));
});

test('chiến trường 1.26.43: lô cốt, nhà cửa, thép gai, bộc phá, thay đạn, lính trúng đạn ngã', () => {
  for (const p of ['reload', 'plant_charge']) assert.ok(Plan.POSES[p] && Plan.POSES[p].war, p);
  assert.equal(Plan.poseOf('change_mag'), 'reload');
  assert.equal(Plan.poseOf('place_charge'), 'plant_charge');
  const w = Plan.warSpecOf({ cover: ['blockhouse', 'village', 'barbed_wire'], demolish: 'satchel_charge' });
  assert.deepEqual(w.cover.slice(0, 2), ['pillbox', 'houses']);
  assert.equal(w.demolish, 'bunker');
  const clips = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'assets', 'humans', 'clips.json'), 'utf8')).clips;
  for (const c of ['plant', 'fall_back', 'reload']) assert.ok(clips[c], `clip ${c}`);
  const battle = fs.readFileSync(path.join(__dirname, '..', 'src', 'life-battle.py'), 'utf8');
  for (const f of ['def pillbox', 'def _pillbox_ruin', 'def concertina', 'def barbed_wire', 'def war_houses', 'class Sapper', 'def demo_pillbox', 'def bunker_assault', 'def _conc_age'])
    assert.ok(battle.includes(f), f);
  assert.match(battle, /'sapper': \{/);
  assert.match(battle, /'fall_back': \d+/);
});

test('cảnh đánh ghi rõ hành động: ai tiến, có địch không, cả đơn vị qua sông một cách', () => {
  assert.deepEqual(Plan.WAR_SPEC.action, ['attack', 'defend', 'firefight', 'cross', 'march', 'wait', 'retreat']);
  assert.deepEqual(Plan.warSpecOf({ action: 'Assault', enemy: 'near', cross: 'ford' }), { action: 'attack', enemy: 'close', cross: 'wade' });
  const river = Plan.warSpecFrom({ battle: 'air', vehicles: ['boat', 'plane'] }, 'A week later the whole company crossed the river. Every man rowed, rifles held high above the water. Planes passed low overhead.');
  assert.equal(river.cross, 'boat'); assert.equal(river.action, 'cross'); assert.equal(river.enemy, 'none');
  const tanks = Plan.warSpecFrom({ battle: 'armor', vehicles: ['tank'] }, 'The tanks came out of the tree line in a slow grey row. Our men fired from the shell holes.');
  assert.equal(tanks.action, 'defend'); assert.equal(tanks.enemy, 'close'); assert.equal(tanks.cross, undefined);   // «row» của xe tăng không phải chèo thuyền
  assert.equal(Plan.warSpecFrom({ battle: 'quiet' }, 'That night the men sat around a small fire.').enemy, 'none');   // lửa trại không phải tiếng súng
  assert.deepEqual(Plan.crossCues('Some waded, some rowed, rifles held high.'), { boat: true, wade: true });
  const src = fs.readFileSync(path.join(__dirname, '..', 'src', 'life-plan.js'), 'utf8');
  assert.match(src, /vừa nói lội vừa nói đi thuyền/);
  assert.match(src, /9g\. Trận đánh phải RÕ RÀNG/);
});
