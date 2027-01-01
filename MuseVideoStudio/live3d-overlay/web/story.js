// Bộ dựng truyện: đọc timeline đã biên dịch của Muse (cảnh, diễn viên, tư thế, góc máy) và dựng bằng bộ vẽ thời gian thực.
import * as THREE from 'three';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { buildEnv, rng } from './env.js';
import * as NAT from './nature.js';
import { Battle, fixWorldMats, crossMode } from './battle.js';
import { buildLifeSet, hasLifeSet, isIndoorSet } from './life-sets.js';
import { planShots, lifeCamera } from './life-shots.js';
import { actingPlan } from './life-acting.js';
import { NativeBattle } from './native-battle.js';
import { buildKit, bareLegGeometry, footGeometry } from './kit-build.js';
import { FX } from './fx.js';
import { foliageLift, scenicAirHeight } from './auto-film.js';
import { NativeFilm } from './native-film.js';
import { buildNativeScene } from './native-stage.js';
import { flattenFightHills, moveBlockersOffFight } from './native-sight.js';
import { nativeLegRig, nativeHandRig, nativeWristPose, stabilizePlantedFoot, calibrateBoots, levelNativeBoots, keepToeAboveDeck, makeNativeGaze, restoreGaze, nativeStageGaze, makeNativeHumanPolish, resetNativeHuman, nativeHumanPosture, nativeRelaxedArms, nativeDisplacementGait, straightenStandingLegs } from './native-rig.js';
import { flagTexture } from './flags.js';
import { makeBridge, makeVillage, houseStyleFor, makeFortress } from './build.js';

const SLOT_X = [-1.05, 1.06, -2.42, 2.50, 0, 3.62, -3.65, 4.55], SEAT_X = [-.62, .7, -1.95, 1.91, -3.28, 3.18, -4.30, 4.26];
// hố cá nhân, hố chông, hố hổ, cửa hầm cho trận rừng Việt Nam (vị trí tất định theo cảnh)
export function vcPits(seed) { const R = rng(seed * 5 + 1), L = []; const spots = [[-9, -2.5, 'spider'], [7, -4, 'spider'], [-3.5, -9, 'punji'], [4.5, -11, 'punji'], [-14, -10, 'tiger'], [13, -8, 'mound']]; spots.forEach(([x, z, k]) => L.push(k === 'mound' ? { x: x + (R() - .5) * 2, z, r: 3.6, d: 1.9, kind: 'mound' } : { x: x + (R() - .5) * 2, z: z + (R() - .5), r: k === 'spider' ? .55 : k === 'tiger' ? 1.1 : .85, d: k === 'spider' ? 1.5 : k === 'tiger' ? 2.0 : 1.4, kind: k })); return L; }
const MOVE_NAT = { run_plain:2.7, run_rifle: 3.8, run_fire: 3.3, crouch_run: 2.3, walk_rifle: 1.35, walk: 1.3, walk_bag: 1.2, walk_cane: 1.0, walk_spear: 1.35, creep: .9, crawl: .4, crawl_high: .65, roll: 1.0 };
const MOVE_SPEED = { run_plain:2.45, run_rifle: 3.2, run_fire: 2.6, crouch_run: 2.1, creep: .85, crawl: .38, crawl_high: .62, roll: .95 };
const WAR_ROLES = ['soldier', 'officer', 'medic'];
const CIV = { elder_man: ['4F7F9E', '4A4638'], elder_woman: ['5C8A66', '3E3A34'], young_man: ['7A7A80', '3A4558'], young_woman: ['B86F86', '3A3F4A'], man: ['8A6A4A', '4A4A44'], woman: ['9A5A4E', '45423C'], friend: ['A04A44', '4A463C'], clerk: ['D8D4C8', '3A3C44'], colleague: ['6E8A9A', '3A3A40'], child: ['C8A04A', '4A5A6A'] };
const SKIN = { pale: '#e3b9a0', fair: '#d9a98c', tan: '#c08a64', olive: '#b0805a', brown: '#8a5a3c', dark: '#5e3b26' };
const HSCALE = { child: .70, young_woman: .95, woman: .95, elder_woman: .93, elder_man: .97 };
const hex = h => new THREE.Color('#' + String(h).replace('#', ''));
const smooth = (a, b, t) => a + (b - a) * (t * t * (3 - 2 * t));

export function slotPos(at, i = 0) {
  const j = (parseInt(String(at).replace(/\D/g, '') || '1') - 1) % 8, seat = /^(seat|sofa)/.test(at);
  if (at === 'door') return { x: 3.12, z: -1.10, seat: false };
  const x = (seat ? SEAT_X : SLOT_X)[j], y = seat ? .54 : -.30 + (j % 3) * .09;
  return { x, z: -y, seat };   // z của three = -y của Blender (camera ở +z)
}

// thời tiết RIÊNG từng cảnh: Muse ghi trong war.weather (hoặc sc.weather); không có thì đọc lời kể của chính cảnh đó; không nói gì thì trời quang
// (không còn lấy một kiểu thời tiết của cả tập phủ lên mọi cảnh)
const stripV = x => String(x || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').toLowerCase();
export function sceneWeather(sc) {
  const w = String(sc.weather || sc.war?.weather || '').toLowerCase();
  if (w) return /storm/.test(w) ? 'storm' : /rain/.test(w) ? 'rain' : /fog|mist/.test(w) ? 'fog' : /snow/.test(w) ? 'snow' : /dust/.test(w) ? 'dust' : /overcast|cloud/.test(w) ? 'overcast' : '';
  const raw = (sc.captions || []).map(c => c.text).join(' ').toLowerCase(), t = stripV(raw);
  if (/thunder|lightning|\bstorm|sam set|giong bao|\bbao (to|lon|noi)/.test(t)) return 'storm';
  const r2 = raw.replace(/mưa (bom|đạn|pháo|lửa|tên)|rain(?:s|ed|ing)? (of|down)|(shell|bomb|bullet|fire|arrow)s? rain\w*/g, ' ');
  if (/\brain(?:s|ed|ing|y)?\b|drizzl|downpour|pouring|mưa/.test(r2)) return 'rain';
  if (/\bfog|\bmist|haze|suong mu|suong day/.test(t)) return 'fog';
  if (/\bsnow|blizzard|sleet|tuyet roi|bang tuyet/.test(t)) return 'snow';
  return ''; }

// lời kể nói người chạy / bò / đi TỚI ĐÂU: tìm chỗ đó trong cảnh (lô cốt, bao cát, tường, hố, hào, cầu, sông, bìa rừng, lều, cổng, dây thép)
const GOALS = [
  ['bunker', /bunker|pillbox|blockhouse|lo cot|ham ngam|cong su|\bslit\b/], ['sandbags', /sandbag|bao cat/], ['wall', /\bwalls?\b|ruins?\b|doorway|window|\bhouse|building|tuong|nha do|doorstep/],
  ['crater', /crater|shell.?holes?|foxhole|\bholes?\b|ho bom|ho dan|ho ca nhan/], ['trench', /trench|chien hao|giao hao|\bhao\b/], ['bridge', /bridge|\bcau\b/],
  ['river', /river|water|\bbank|ford|\bsong\b|bo song|\bsuoi\b/], ['trees', /tree ?line|woods|forest|\btrees\b|bia rung|\brung\b/], ['tent', /\btents?\b|camp ?fire|\bfire\b|\bleu\b|lua trai/],
  ['gate', /\bgate|fortress|\bcong (thanh|don)/], ['wire', /\bwire|thep gai|hang rao/]];
const MOVE_RX = /\b(march\w*|cross\w*|advanc\w*|retreat\w*|fell back|pull\w* back|ran|run|runs|running|sprint\w*|dash\w*|rush\w*|crawl\w*|crept|creep\w*|moved?|moving|walk\w*|went|go|goes|climb\w*|dove|dived?|jump\w*|wad\w*|rowed|hurr\w*|scrambl\w*|headed|made (?:it|our way|his way|my way)|reached|charg\w*)\b|\bchay\b|\bbo (toi|den|ve|vao|qua|sat)|\btruon\b|\blao (toi|vao|len|ve)|\bdi (toi|den|ve|vao|qua)|\btien (toi|ve|len)|\bvuot\b|\bnhay (xuong|vao)/;
function goalOf(text) { const t = stripV(text); if (!MOVE_RX.test(t)) return null; let best = null, at = 1e9; const m0 = t.search(MOVE_RX);
  /* «trèo RA KHỎI chiến hào rồi chạy TỚI lô cốt»: chỗ đi tới là lô cốt, không phải chiến hào; chỗ có «tới / về phía / vào» được ưu tiên */
  for (const [k, rx] of GOALS) { const r = new RegExp(rx.source, 'g'); let m; while ((m = r.exec(t))) { if (m.index < m0 - 2) continue; const pre = t.slice(Math.max(0, m.index - 16), m.index);
      if (/(out of|from|away from|left|leaving|ra khoi|roi khoi|tu)\s+(the\s+|our\s+|their\s+)?$/.test(pre)) continue; const sc2 = m.index - (/(toward|towards|to|into|reached|for|behind|toi|den|vao|ve phia|sau)\s+(the\s+|a\s+|our\s+|an\s+)?$/.test(pre) ? 1000 : 0);
      if (sc2 < at) { at = sc2; best = k; } } }
  const back = /\bback\b|retreat|\baway\b|\brear\b|rut lui|quay (ve|lai)|lui ve/.test(t), fwd = /forward|toward(?:s)? the enemy|\bahead\b|xung phong|\btien len/.test(t);
  return best || back || fwd ? { k: best, back, fwd } : null; }
// Muse chưa gửi danh sách cú máy (shotPlan): tự chia cảnh thành nhiều cú như phim — mở bằng toàn cảnh, rồi cắt theo từng nhịp hành động
// (người chạy thì bám theo, chào/đọc thư/ngồi thì cận mặt, bắn/núp thì cảnh vừa hoặc góc thấp, qua vai khi hai người nhìn nhau)
function autoShots(sc, S) {
  const acts = sc.actors || [], focus = sc.cam?.focus || acts[0]?.id, war = S.isWar, many = /many/.test(sc.war?.troops || ''), mode = sc.cam?.mode;
  const out = [{ p: 0, type: war && (many || /armor|air|naval|march/.test(sc.war?.battle || '')) ? 'high' : 'wide', focus }];
  const beats = []; for (const a of acts) for (const k of a.keys || []) if (k.f > .05 && k.f < .92) beats.push({ f: k.f, id: a.id, pose: String(k.pose || '') });
  beats.sort((x, y) => x.f - y.f); let last = 0, n = 0;
  /* trận có máy bay/tàu/xe tăng: cú thứ hai đứng cạnh người lính nhìn theo máy bay, tàu hay xe tăng gần nhất */
  /* lời kể nhắc xe tăng / máy bay / tàu ở câu nào thì cú máy nhìn theo chúng đặt đúng câu đó (xe chỉ xuất hiện từ câu đó) */
  const dur = Math.max(.1, sc.t1 - sc.t0), vehAt = [];
  for (const o of (S.battle && S.battle.olist) || []) if (/^(tank|air|naval|landing)$/.test(o.kind)) { const p = Math.round(o.t / dur * 100) + (o.kind === 'air' ? 5 : 3); if (p > 4 && p < 90 && !vehAt.some(q => Math.abs(q - p) < 14)) vehAt.push(p); }
  if (war && vehAt.length) for (const p of vehAt) out.push({ p, type: 'veh', focus, cue: 1 });
  else if (war && (/armor|air|naval/.test(sc.war?.battle || '') || /plane|helicopter|ship|boat|tank/.test(String(sc.war?.vehicles || '')) || sc.place === 'sea' || sc.place === 'sky')) { out.push({ p: 20, type: 'veh', focus }); last = 20; }
  for (const b of beats) { if (b.f * 100 - last < 18 || vehAt.some(q => b.f * 100 >= q - 6 && b.f * 100 < q + 14)) continue; const ps = b.pose, type = /^(run|crouch_run|crawl|creep|walk)/.test(ps) ? 'track' : /salute|letter|photo|sit|hug|chest|cup|sip|phone/.test(ps) ? 'close' : /prone|kneel|crouch|duck|hit_dirt/.test(ps) ? 'low' : acts.length > 1 && n % 2 ? 'over' : 'medium';
    out.push({ p: Math.round(b.f * 100), type, focus: b.id }); last = b.f * 100; n++; }
  out.sort((x, y) => x.p - y.p);
  if (out.length === 1) { out.push({ p: 38, type: acts.length > 1 ? 'medium' : 'low', focus }); out.push({ p: 70, type: mode === 'close' || !war ? 'close' : 'over', focus }); }
  else if (out[out.length - 1].p < 68) out.push({ p: Math.min(82, out[out.length - 1].p + 24), type: 'close', focus });
  /* mỗi cú dài ít nhất ~1,6 giây (phim không cắt liên tục như game); cú cuối không quá sát cuối cảnh */
  const minP = Math.min(40, 160 / dur), kept = [out[0]]; for (const o of out.slice(1)) if (o.p - kept[kept.length - 1].p >= minP && 100 - o.p >= minP * .7) kept.push(o);
  return kept; }

// dáng chiến đấu theo thứ tự người: người 0 giữ đúng dáng kịch bản, người sau đổi sang dáng cùng loại
const BATTLE_VARY = {
  stand: ['hold_rifle', 'crouch', 'kneel', 'duck'], hold_rifle: ['hold_rifle', 'crouch', 'kneel', 'duck'],
  aim_rifle: ['aim_rifle', 'kneel_fire', 'prone_aim', 'crouch'], fire_rifle: ['fire_rifle', 'kneel_fire', 'prone_fire', 'duck'],
  kneel_fire: ['kneel_fire', 'prone_fire', 'aim_rifle', 'crouch'], crouch: ['crouch', 'kneel', 'duck', 'aim_rifle'],
  walk_rifle: ['walk_rifle', 'run_rifle', 'crouch_run', 'walk_rifle'], run_rifle: ['run_rifle', 'crouch_run', 'run_fire', 'run_rifle'],
};
function battleVary(ai, row) {
  const R = rng(7000 + ai * 53 + (row.id || 'a').charCodeAt(0) * 3), slot = ai % 4, shift = (ai >> 2) % 4;
  const dx = (R() - .5) * .9, dz = ai === 0 ? 0 : (R() - .5) * 2.4, ry = ai === 0 ? null : (R() - .5) * 1.1;
  return { dx, dz, ry, pose: p => { const v = BATTLE_VARY[p]; return v && ai > 0 ? v[(slot + shift) % v.length] : p; } };
}

export class Story {
  constructor({ scene, renderer, cam, gltf, POSES, gear, guns, kits, world, hdri, groundTex, mtex, places }) { Object.assign(this, { scene, renderer, cam, gltf, POSES, gear, guns, kits, world, hdri, groundTex, mtex, places }); this.clips = Object.fromEntries(gltf.animations.map(a => [a.name, a])); this.actors = []; this.T = 0; this.sceneIx = -1; this.env = null; this.camState = null; }
  canon(p) { p = String(p || 'stand'); return this.POSES.alias[p] || p; }
  has(n) { return !!this.clips[n]; }

  load(tl) { this.tl = tl; this.sides = Object.fromEntries((tl.sides || []).map((s, i) => [s.id, s])); this.sideIds = (tl.sides || []).map(s => s.id); }
  sceneAt(t) { const S = this.tl.scenes; for (let i = 0; i < S.length; i++) if (t < S[i].t1) return i; return S.length - 1; }

  dispose() {
    if (this.battle) { this.battle.dispose(); this.battle = null; }
    this.fxl = null; this.nades = [];
    for (const o of [...this.scene.children]) { this.scene.remove(o); o.traverse?.(q => { q.geometry?.dispose?.(); const m = q.material; if (m) (Array.isArray(m) ? m : [m]).forEach(x => { x.map?.dispose?.(); if(x.userData?.nativeOwnedPbr){x.normalMap?.dispose?.();x.roughnessMap?.dispose?.();} x.dispose?.(); }); }); }
    this.actors = []; this.mixers = []; this.flags = [];
  }

  // Cờ từng phe trong cảnh trận dựng theo kịch bản (kịch bản không ghi cờ): quốc kỳ đúng nước, cắm phía sau đội hình của phe đó, bay theo gió.
  addNativeFlags(native) {
    const sides = this.tl.sides || [], units = native.battle?.units || []; this.flags = [];
    if (sides.length < 2 || !units.length) return;
    const centre = side => { const us = units.filter(u => (u.side === 'b') === side && u.keys?.[0]?.at); if (!us.length) return null; const c = [0, 0]; for (const u of us) { c[0] += u.keys[0].at[0]; c[1] += u.keys[0].at[1]; } return [c[0] / us.length, c[1] / us.length]; };
    const A = centre(false), B = centre(true); if (!A && !B) return;
    const hgt = this.env?.hgt || (() => 0), era = this.tl.era || 'ww2';
    sides.slice(0, 2).forEach((sd, k) => {
      const me = k ? B : A, you = k ? A : B; if (!me) return;
      const away = you ? [me[0] - you[0], me[1] - you[1]] : [0, -1], L = Math.hypot(away[0], away[1]) || 1, ux = away[0] / L, uz = away[1] / L;
      const x = me[0] + ux * 6 + -uz * 3.5, z = me[1] + uz * 6 + ux * 3.5, y0 = hgt(x, z), hh = 5.6, tx = flagTexture(sd.flag || sd.id, era);
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(.035, .05, hh, 10), new THREE.MeshStandardMaterial({ color: 0x6b4a2a, roughness: .7 })); pole.position.set(x, y0 + hh / 2, z); pole.castShadow = true;
      const ball = new THREE.Mesh(new THREE.SphereGeometry(.07, 12, 8), new THREE.MeshStandardMaterial({ color: 0xc9a227, metalness: .8, roughness: .35 })); ball.position.set(x, y0 + hh + .05, z);
      const fw = hh * .38, fh = fw * .625, g = new THREE.PlaneGeometry(fw, fh, 28, 10), col = sd.banner ? new THREE.Color('#' + sd.banner) : new THREE.Color(0xb03a2e);
      const cl = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: tx ? 0xffffff : col, map: tx, side: THREE.DoubleSide, roughness: .85 })); cl.position.set(x + fw / 2 + .04, y0 + hh - fh / 2 - .15, z); cl.userData.base = g.attributes.position.array.slice(); cl.castShadow = true;
      cl.userData.pole = [x, y0, z, hh]; this.scene.add(pole, ball, cl); this.flags.push(cl);   // cột cờ: máy quay không đứng sát cột
    });
  }

  startScene(i) {
    this.dispose(); this._airCameraLift = null; this._airCameraSide = null; this.covers = []; this.scenerySolids = []; this._airViewSubject = null; const tl = this.tl, sc = tl.scenes[i]; this.sceneIx = i; this.t0 = sc.t0; this.T = Number.isFinite(sc.t0) ? sc.t0 : (this.T || 0); /* T là giờ trên cả video: tiếng súng, nổ, bước chân ghi theo T; vẽ một phần các cảnh (nhiều cửa sổ, tiếp tục dựng) mà không đặt T thì giờ sự kiện lệch và Muse bỏ hết */ this.dur = Math.max(.1, sc.t1 - sc.t0); this.sc = sc; this.local = 0; this.mixers = [];
    const war = this.POSES.warPlaces.includes(sc.place), weather = sceneWeather(sc); this.weather = weather;
    const rough = ['battlefield', 'ruins', 'fortress', 'jungle', 'mountain', 'hamlet', 'trench', 'warcamp', 'landing'].includes(sc.place);
    this.lifePlan = null; this._shot = null; if (this.cam.fov !== (this._fov0 ??= this.cam.fov)) { this.cam.fov = this._fov0; this.cam.updateProjectionMatrix(); }
    const native = this.autoFilm && sc.nativeStage && flattenFightHills(sc.nativeStage);   /* đồi cao nằm đúng chỗ đánh nhau thì hạ thành gò: thấy lính, không chỉ thấy vách đồi */
    this.env = native ? buildNativeScene(this.scene,this.renderer,native,sc.actors.map(a=>a.id),this.hdri?.(sc.tod||"day",""),this.world,fixWorldMats,this.mtex) : sc.noenv ? { hgt: () => 0, groundY: 0, update() { }, flatR: 60, sun: null, hemi: null } : buildEnv(this.scene, this.renderer, { aerialCamera: this.autoFilm && sc.place === 'sky', tod: sc.tod || 'day', weather, terrain: ['mountain', 'jungle', 'landing'].includes(sc.place) ? 'mountain' : 'plain', river: sc.place === 'river' || sc.place === 'lakeside', riverDeep: sc.place === 'river' && crossMode(sc, (sc.war && sc.war.vehicles) || []) !== 'wade',   /* qua bằng thuyền / cầu thì sông phải sâu; lội thì sông cạn */ indoor: sc.place === 'warroom', enclosedSet: this.autoFilm && sc.place === 'warroom', riverZ: sc.place === 'river' ? (crossMode(sc, (sc.war && sc.war.vehicles) || []) !== 'wade' ? -14 : -8) : 9,   /* bến sông thời chiến: sông chảy trước mặt người diễn, không nằm sau lưng máy quay */ seed: 11 + i * 7, craters: ['battlefield', 'ruins', 'trench', 'hamlet'].includes(sc.place) ? 10 : 0, jungle: sc.place === 'jungle' || (this.autoFilm && sc.place === 'sky' && sc.aerialTerrain === 'forest'), sea: sc.place === 'sea', pits: sc.place === 'jungle' ? vcPits(11 + i * 7) : [], trench: sc.place === 'trench' ? (sc.trench || {}) : null, world: this.world, fixMats: fixWorldMats, hdri: this.hdri ? this.hdri(sc.tod || 'day', weather) : null, groundTex: this.groundTex ? this.groundTex(this.autoFilm && sc.place === 'sky' && sc.aerialTerrain === 'forest' ? 'jungle' : sc.place) : null });
    if (native && this.env && this.env.solids) moveBlockersOffFight(this.env, native);   /* khối đá, vách cao nằm đúng chỗ lính đứng thì dời ra làm phông nền phía sau bên đang tiến */
    if (!native && !sc.noenv) buildPlace(this.scene, sc.place, sc.tod, this);
    const seatSet = new Set(); this.actors = [];
    sc.actors.forEach((row, ai) => this.actors.push(this.makeActor(row, ai, sc, tl)));
    if (this.people && !native && !war && hasLifeSet(sc.place)) { this.lifePlan = planShots(sc, this.dur, i); this.lifeIndoor = isIndoorSet(sc.place); this.lifeTod = sc.tod || 'day'; }
    this.lifeActing = this.lifePlan ? actingPlan(sc) : null;
    /* ngoài trời: vài cảnh có người đi vào chỗ đứng của mình thay vì đứng sẵn */
    if (this.lifePlan && !this.lifeIndoor && i % 3 !== 0) { const a = this.actors.find(a => /^stand/.test(a.keys[0].at || '') && /^(stand|point|offer|wave|chest|shrug)$/.test(a.keys[0].pose)); if (a) a.pos.x += (a.pos.x >= 0 ? 1 : -1) * 1.5; }
    this.camState = null; this.autoPlan = null; this.fxOn = sc.fx; this.blasts = []; this.rig = null; this._lastMove = null;
    { const ev = window.__ev = window.__ev || [], rain = /rain|storm/.test(weather), storm = /storm/.test(weather), water = /sea|beach|river|coast|harbo|port|ship/.test(sc.place || '') || !!(this.env && this.env.riverZ != null), ph = Math.random(); for (let tt = 0; tt < this.dur; tt += 37.5) ev.push({ t: this.T + tt, kind: 'warbed', seconds: Math.min(38, this.dur - tt + .6), tod: sc.tod, place: sc.place, rain, storm, water, phase: (i * 1.7 + tt) % 6.28, gain: 1 }); }
    if (native) { if (native.battle) { this.battle = new NativeBattle(this, sc, this.sides[this.sideIds[0]], this.sides[this.sideIds[1]], native.battle); this.battle.stage = native; this.addNativeFlags(native); } }   /* cách dựng mới: chỉ có trận khi kịch bản ghi rõ từng đơn vị đi đâu, làm gì, lúc nào */
    else if ((war || sc.war) && !(this.autoFilm && sc.place === 'warroom' && sc.war?.battle === 'quiet') && !/nb=1/.test(location.search) && !window.__nb) this.battle = new Battle(this, sc, this.sides[this.sideIds[0]], this.sides[this.sideIds[1]]);
  }

  makeActor(row, ai, sc, tl) {
    const stable=Array.from(row.id).reduce((h,c)=>Math.imul(h^c.charCodeAt(0),16777619),2166136261);
    const G = this.gltf, R = rng(this.autoFilm && sc.nativeStage ? stable : 1000 + ai * 31 + (this.sceneIx + 1) * 7 + row.id.charCodeAt(0));
    const m = SkeletonUtils.clone(G.scene), sid = row.side === 'a' ? this.sideIds[0] : row.side === 'b' ? this.sideIds[1] : row.side, side = this.sides[sid] || this.sides[this.sideIds[ai % Math.max(1, this.sideIds.length)]] || null,   /* kịch bản Muse ghi phe 'a' / 'b' = phe thứ nhất / thứ hai; trước đây không khớp nên nhân vật chính lẫn quân phục hai nước */ war = WAR_ROLES.includes(row.role), era = tl.era || 'fiction';
    const helmet = !war || row.ancientKit ? null : era === 'ancient' ? (R() < .5 ? 'corinthian' : 'casco') : era === 'medieval' ? 'casco' : (era === 'fiction' ? null : 'm1');
    const kit0 = war && (era === 'ww2' || era === 'vietnam') ? pickKit(this, row, era, side, R) : null; if (kit0 && row.kit) Object.assign(kit0, row.kit);   /* nhân vật tạo tay trong Live3D Studio: mũ, súng, ba lô chọn sẵn */ const helmetM = kit0 ? (kit0.head === 'm1' ? 'm1' : null) : helmet;
    const uni = side?.uniform || ['6a6a4a', '5a5a3a', '60604a'];
    const top = war ? uni[ai % uni.length] : (CIV[row.role] || CIV.man)[0], pants = war ? uni[(ai + 1) % uni.length] : (CIV[row.role] || CIV.man)[1];
    const skin = SKIN[row.skin] || SKIN.tan, cT = hex(top), cP = hex(pants), uBare = { value: 0 }, hs = row.height ? row.height / 1.78 : (HSCALE[row.role] || 1) * (.95 + R() * .1);
    m.scale.setScalar(hs);
    if (row.build != null) m.scale.set(hs * row.build, hs, hs * (.5 + row.build * .5));
    else if (war) { const sx = .93 + R() * .14, sz = .94 + R() * .12; m.scale.set(hs * sx, hs, hs * sz); cT.offsetHSL((R() - .5) * .025, (R() - .5) * .08, (R() - .5) * .07); cP.offsetHSL((R() - .5) * .025, (R() - .5) * .08, (R() - .5) * .06); }
    const officerDye = sc.namedOfficerLook?.[row.id];
    if(this.autoFilm&&sc.nativeStage&&era==='ancient'&&row.role==='officer'&&!row.ancientKit&&/^#[0-9a-f]{6}$/i.test(officerDye||'')) cT.lerp(new THREE.Color(officerDye),.63);
    const naturalCivilian=this.autoFilm&&!!sc.nativeStage&&sc.nativeStage.actorMotion!=='legacy'&&!war;
    m.traverse(o => {
      if (!o.isMesh) return; o.castShadow = true; o.frustumCulled = false; const n = o.name.toLowerCase();
      const fix = mt => { mt = mt.clone(); mt.transparent = false; mt.depthWrite = true; mt.side = THREE.FrontSide; mt.alphaTest = 0; mt.metalness = 0; mt.roughness = Math.max(mt.roughness, .6);
        if (/eyebrow|eyelash|short02/.test(n)) { mt.alphaTest = .5; mt.side = THREE.DoubleSide; }
        if (o.name === 'base' && /human\.(body|ears|lips|nipple|fingernails|toenails)/i.test(mt.name)) mt.color = new THREE.Color(1, 1, 1).lerp(new THREE.Color(skin), .42);
        return mt; };
      o.material = Array.isArray(o.material) ? o.material.map(fix) : fix(o.material);
      if (/helmet|casco/.test(n)) o.visible = !!helmetM && n.includes(helmetM);
      if (n.includes('short02')) { o.visible = !(helmetM || kit0); if (o.visible) o.material.color = new THREE.Color(['#2a1b12', '#3a2a1c', '#15110e', '#5a4128', '#7a7a78'][row.role?.startsWith('elder') ? 4 : (R() * 4 | 0)]); }
      if (n.includes('casualsuit')) {
        const textureFinish=this.autoFilm&&sc.nativeStage?.actorFinish==='textured'&&!war&&!!o.material.map;
        if(textureFinish){o.material.normalScale.multiplyScalar(.38);o.material.userData.nativeTexturedCloth=true;}
        else o.material.map=null;
        if(naturalCivilian){
          o.material.normalScale.multiplyScalar(textureFinish?.42:.24);
          if(Number.isFinite(o.material.clearcoat))o.material.clearcoat*=.07;
          o.material.userData.nativeSoftCloth=true;
        }
        o.material.roughness = .92; o.material.onBeforeCompile = sh => { sh.uniforms.cT = { value: cT }; sh.uniforms.cP = { value: cP }; sh.uniforms.uBare = uBare;
        sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying float vRY;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvRY = position.y;');
        sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vRY; uniform vec3 cT; uniform vec3 cP; uniform float uBare;').replace('#include <color_fragment>', '#include <color_fragment>\nfloat bareLeg = uBare * (1.0 - smoothstep(.90, .95, vRY));\ndiffuseColor.rgb = mix(cP, cT, smoothstep(.90, .95, vRY)) * mix('+(textureFinish?'clamp(.53 + .94 * pow(max(.0001,dot(diffuseColor.rgb,vec3(.2126,.7152,.0722))),.38),.55,1.08)':'(.75 + .25 * diffuseColor.r)')+', .96, bareLeg);').replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(mix(normal, nonPerturbedNormal, uBare * (1.0 - smoothstep(.90, .95, vRY))));').replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix(roughnessFactor, .6, uBare * (1.0 - smoothstep(.90, .95, vRY)));'); };   /* chân trần: da trơn (hình chân dựng lại ở kit-build bareLegGeometry) */
        if(textureFinish)o.material.customProgramCacheKey=()=> 'native-textured-cloth-1';
        o.material.needsUpdate = true; }
    });
    const root = new THREE.Group(); root.add(m); this.scene.add(root);
    const mixer = new THREE.AnimationMixer(m); this.mixers.push(mixer);
    if(this.autoFilm&&sc.nativeStage&&!this.clips.move_run_plain){
      // Borrow the biped running leg cycle only; arms use the relaxed walk
      // cycle, not the baked held-prop grip.
      const run=this.clips.move_run_rifle,walk=this.clips.move_walk;
      if(run&&walk){
        const upper=t=>/Shoulder|Arm|Hand|Finger/.test(t.name);
        const arms=walk.tracks.filter(upper).map(t=>{const c=t.clone();c.scale(run.duration/walk.duration);return c;});
        this.clips.move_run_plain=new THREE.AnimationClip('move_run_plain',run.duration,[...run.tracks.filter(t=>!upper(t)).map(t=>t.clone()),...arms]);
      }
    }
    if(!this.clips.move_run_spear&&this.clips.move_run_rifle&&this.clips.move_walk_spear){
      // chạy cầm giáo: chân lấy nhịp chạy, tay giữ giáo theo nhịp đi cầm giáo (không có sẵn clip chạy cầm giáo)
      const run=this.clips.move_run_rifle,walk=this.clips.move_walk_spear,upper=t=>/Shoulder|Arm|Hand|Finger/.test(t.name);
      const arms=walk.tracks.filter(upper).map(t=>{const c=t.clone();c.scale(run.duration/walk.duration);return c;});
      this.clips.move_run_spear=new THREE.AnimationClip('move_run_spear',run.duration,[...run.tracks.filter(t=>!upper(t)).map(t=>t.clone()),...arms]);
    }
    if(!this.clips.move_walk_carry&&this.clips.move_walk&&this.clips.move_walk_rifle){
      // đi hành quân thẳng người: chân, hông, lưng lấy nhịp đi bộ thường (không khom); tay giữ súng theo nhịp đi cầm súng
      const walk=this.clips.move_walk,grip=this.clips.move_walk_rifle,upper=t=>/Shoulder|Arm|Hand|Finger/.test(t.name);
      const arms=grip.tracks.filter(upper).map(t=>{const c=t.clone();c.scale(walk.duration/grip.duration);return c;});
      this.clips.move_walk_carry=new THREE.AnimationClip('move_walk_carry',walk.duration,[...walk.tracks.filter(t=>!upper(t)).map(t=>t.clone()),...arms]);
    }
    // chiến trường: lính không đứng thẳng hàng cùng một dáng — mỗi người một dáng (quỳ bắn, nằm ngắm, núp, chạy), lệch chỗ và lệch hướng
    const BV = !sc.nativeStage && this.isWar && row.role === 'soldier' ? battleVary(ai, row) : null;
    const keys = (row.keys || [{ f: 0, at: 'stand1', pose: 'stand' }]).map(k => ({ ...k, pose: this.autoFilm&&sc.nativeStage&&k.pose==='run' ? 'run_plain' : BV ? BV.pose(this.canon(k.pose)) : this.canon(k.pose), ...slotPos(k.at, ai), ...(k.px != null ? { x: k.px, z: k.pz } : {}) })).map(k => BV && k.px == null ? { ...k, x: k.x + BV.dx, z: k.z + BV.dz, ry: k.ry ?? BV.ry } : k).map(k => this.env && this.env.trench && k.px == null ? { ...k, z: this.env.trench.zcAt(k.x) - .1 } : k).sort((a, b) => a.f - b.f);
    // lời kể «chạy / bò / đi» mà kịch bản không cho chỗ mới: người vẫn phải di chuyển thật trong lúc nhịp đó kéo dài (không chạy tại chỗ)
    if (!(this.env && this.env.trench) && !(this.people && !war && !sc.nativeStage && hasLifeSet(sc.place))) { let ox = 0, oz = 0; const dur = this.dur || 5, side = (this.sceneIx | 0) % 2 ? -1 : 1;   /* cả nhóm đi cùng một hướng (lệch làn chút ít), không ai đi ngược đâm xuyên qua người kia */
      for (let i = 0; i < keys.length; i++) { const k = keys[i], nx = keys[i + 1], same = !nx || (nx.x === k.x && nx.z === k.z); k.x += ox; k.z += oz;
        const sp = MOVE_SPEED[k.pose] || (/^walk/.test(k.pose) ? 1.1 : 0); if (!sp || !same || k.px != null) continue;
        const span = ((nx ? nx.f : 1) - k.f) * dur; let L = Math.min(this.isWar ? 11 : 4, sp * span * .9), dir = this.isWar ? new THREE.Vector3(side * (.75 + (ai % 3) * .1), 0, -.55 + (ai % 2) * .25).normalize() : new THREE.Vector3(side, 0, .15).normalize();
        /* câu kể đang đọc lúc nhịp này bắt đầu nói chạy tới đâu: đi tới đúng chỗ đó (lô cốt, bao cát, tường, hố, cầu, sông, lều, cổng...); nói «lùi / về» thì chạy ngược khỏi địch, «tiến / xung phong» thì về phía địch */
        let ln = this.lineAt(sc, k.f), g = goalOf(ln); for (const ff of [.25, .5, .75]) { if (g && g.k) break; const l2 = this.lineAt(sc, k.f + ((nx ? nx.f : 1) - k.f) * ff), g2 = goalOf(l2); if (g2 && g2.k) { ln = l2; g = g2; } }   /* nhịp chạy bắt đầu cuối câu trước: lấy chỗ đến ở câu kế tiếp trong lúc đang chạy */ const cm = crossMode(sc, (sc.war && sc.war.vehicles) || []); this._cross = cm; this._wade = cm ? cm === 'wade' && /\bwad\w*|cross\w* the (river|stream|water)|through the water|loi (qua|song|nuoc)|vuot song/.test(stripV(ln)) : /\bwad\w*|cross\w* the (river|stream|water)|through the water|loi (qua|song|nuoc)|vuot song/.test(stripV(ln));   /* cảnh đã có thuyền thì không ai lội: cả đơn vị một cách qua sông */ const tg = g && g.k ? this.goalPoint(g.k, k.x, k.z) : null;
        if (tg) { const d = new THREE.Vector3(tg.x - k.x, 0, tg.z - k.z), dl = d.length(); if (dl > .5) { dir = d.normalize(); L = Math.min(dl, Math.max(L, sp * span * 1.15), 16); } k.goal = g.k; }
        else if (g && g.back) dir = new THREE.Vector3(side * .35, 0, 1).normalize(); else if (g && g.fwd) dir = new THREE.Vector3(side * .3, 0, -1).normalize();
        k.drift = { dx: dir.x * L, dz: dir.z * L, t1: nx ? nx.f : 1 }; ox += k.drift.dx; oz += k.drift.dz; } }
    const a = { id: row.id, row, root, m, mixer, keys, war, era, side, cur: null, act: null, pos: new THREE.Vector3(keys[0].x, 0, keys[0].z), yaw: 0, hs, moving: false };
    { const G = gearFor(this, m, row, era, war && !!kit0, keys, side, R, kit0); a.gear = G.out; a.kit = G.kit; a.nade = G.out.nade || null; }
    if (war && !kit0 && row.ancientKit) {   /* bộ trang phục chi tiết Muse gửi (kit-spec.js): dựng từng phần theo loại, chất liệu, màu, kích thước */
      const K = buildKit(m, row.ancientKit, R, SKIN[row.skin] || SKIN.tan); a.gear.push(...K); a.spear = true; a.bow = row.ancientKit.parts.weapon.type === 'bow';
      cT.set(K.top).offsetHSL(0, 0, (R() - .5) * .05); cP.set(K.pants).offsetHSL(0, 0, (R() - .5) * .04); uBare.value = K.bareLegs ? 1 : 0;
      m.traverse(o => { if (!o.isSkinnedMesh) return; const nm = o.name.toLowerCase();
        if (K.bareLegs && nm.includes('casualsuit')) o.geometry = bareLegGeometry(o, .1, .905, .8);
        if (nm.includes('shoes') && K.feet !== 'boots') {   /* dép quai, chân đất: bỏ giày đen của mẫu, cổ chân thon, mu bàn chân màu da, đế da */
          o.geometry = footGeometry(K.bareLegs ? bareLegGeometry(o, .13, .32, .31, 8) : o.geometry); const zr = o.geometry.userData.zr || [-.1, .15];
          const sk = new THREE.Color(K.skin), so = new THREE.Color(K.feetColor || '#6a4a2a'), mode = K.feet === 'bare' ? 1 : 0, mt = o.material; mt.map = null; mt.color.set('#ffffff'); mt.roughness = .66;
          mt.onBeforeCompile = sh => { sh.uniforms.uSk = { value: sk }; sh.uniforms.uSo = { value: so }; sh.uniforms.uZr = { value: new THREE.Vector2(zr[0], zr[1]) };
            sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying float vFY; varying float vFZ;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvFY = position.y; vFZ = position.z;');
            sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vFY; varying float vFZ; uniform vec3 uSk; uniform vec3 uSo; uniform vec2 uZr;')
              .replace('#include <color_fragment>', '#include <color_fragment>\nfloat ft = clamp((vFZ - uZr.x) / max(uZr.y - uZr.x, 1e-3), 0., 1.); float band = max(max(1. - smoothstep(.012, .02, abs(ft - .47)), 1. - smoothstep(.012, .02, abs(ft - .64))), (1. - smoothstep(.006, .011, abs(vFY - .082))) * (1. - smoothstep(.4, .48, ft))); band = max(band, (1. - smoothstep(.05, .07, vFY)) * (1. - smoothstep(.1, .16, ft)));\nfloat skinF = ' + (mode ? '1.0' : 'smoothstep(.026, .04, vFY) * (1. - band)') + ';\ndiffuseColor.rgb = mix(uSo * .9, uSk, skinF);')
              .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\nnormal = normalize(mix(normal, nonPerturbedNormal, skinF));'); };
          mt.customProgramCacheKey = () => 'kit-foot-' + mode; mt.needsUpdate = true; }
        else if (nm.includes('shoes')) { o.material.color.set(K.feetColor || '#5a3a22'); o.material.map = null; o.material.needsUpdate = true; } });
      if (K.hideHair) m.traverse(o => { if (o.isMesh && o.name.toLowerCase().includes('short02')) o.visible = false; }); }
    else if (war && !kit0 && PRE_GUN.test(era)) { a.gear.push(...ancientArms(m, side, R)); a.spear = true; }   /* thời trước thuốc súng: giáo và khiên dựng tại chỗ, màu khiên theo phe */
    root.position.copy(a.pos); a.baseY = keys[0].py || 0; root.position.y = a.baseY;
    a.lifeSeat = Boolean(this.people && !war && /^(seat|sofa)/.test(keys[0].at));
    const staged = this.autoFilm && !!sc.nativeStage;
    if(staged){
      const k=keys[0], next=keys[1];
      const walk=Boolean(next&&/^walk/.test(k.pose)&&Math.hypot(next.x-k.x,next.z-k.z)>.02);
      a.yaw=walk?Math.atan2(next.x-k.x,next.z-k.z):k.ry||0; root.rotation.y=a.yaw;
      a.stageLegs=[];a.stageFeet=[];a.stageSpine=[];a.nativeLegs=nativeLegRig(root);calibrateBoots(root,a.nativeLegs);a.nativeHands=nativeHandRig(root);a.nativeLow=[];
      root.traverse(b=>{
        if(!b.isBone)return;
        if(/(?:Left|Right)(?:UpLeg|Leg|Foot|ToeBase)$/.test(b.name))a.stageLegs.push([b,b.quaternion.clone()]);
        if(/(?:Left|Right)ToeBase$/.test(b.name))a.stageFeet.push(b);
        // Tên xương có thể là «mixamorig:Spine» hoặc «mixamorigSpine» tùy bộ nhân vật.
        if(/(?:^|:|mixamorig)Spine[123]?$/.test(b.name))a.stageSpine.push([b,b.quaternion.clone()]);
        if(/(?:^|:|mixamorig)Hips$/.test(b.name))a.stageHips=[b,b.position.clone()];
        const body=/(?:^|:|mixamorig)Hips$/.test(b.name)||/(?:^|:|mixamorig)Spine2$/.test(b.name), knee=/(?:Left|Right)Leg$/.test(b.name), limb=/(?:Left|Right)(?:Hand|Foot|ForeArm)$/.test(b.name);
        if(body||knee||limb)a.nativeLow.push([b,body?.12:knee?.065:.047]);
      });
      if(naturalCivilian)a.humanPolish=makeNativeHumanPolish(root);
      if(keys.some(key=>key.gaze))a.nativeGaze=makeNativeGaze(root);
      a.pose=k.pose;a.walking=walk;
      this.pose(a,k.pose,walk,true);
    } else this.pose(a, keys[0].pose, false, true);
    if (this.people && !war && !row.ancientKit) this.people.attach(this, a, row);   /* đời thường: người thật thay h01 */
    return a;
  }

  // người đứng giữ chỗ vẫn sống: thở, nghiêng người, đảo mắt nhìn quanh, nòng súng nhích theo (cộng thêm lên dáng đang chạy)
  idleLife(a) { const T = this.T, ph = (a.row?.id || a.id || 'x').charCodeAt(0) * 1.37 + (a.ph = a.ph ?? Math.random() * 6), b = a.bn = a.bn || { sp: a.m.getObjectByName('mixamorigSpine1') || a.m.getObjectByName('mixamorigSpine'), nk: a.m.getObjectByName('mixamorigNeck'), hd: a.m.getObjectByName('mixamorigHead') };
    const look = Math.sin(T * .37 + ph) * .5 + Math.sin(T * .91 + ph * 2) * .25, war = this.isWar;
    if (b.sp) { b.sp.rotation.x += Math.sin(T * 1.7 + ph) * .018; b.sp.rotation.y += look * (war ? .08 : .04); }
    if (b.nk) b.nk.rotation.y += look * (war ? .22 : .12); if (b.hd) b.hd.rotation.x += Math.sin(T * .53 + ph) * .04; }

  pose(a, pose, moving, instant = false) {
    if (a.spear && SPEAR_POSE[pose] && this.has((moving ? 'move_' : 'pose_') + SPEAR_POSE[pose])) pose = SPEAR_POSE[pose];   /* lính cầm giáo không đứng dáng cầm súng */
    let want = moving && this.has('move_' + pose) ? 'move_' + pose : (this.has('once_' + pose) ? 'once_' + pose : (this.has('pose_' + pose) ? 'pose_' + pose : 'pose_stand'));
    if (a.lifeSeat && !moving && !/^sit|kneel/.test(pose)) { const s = /hold|letter|photo|order|offer|read/.test(pose) ? 'sit_hold_up' : /cup|sip/.test(pose) ? 'sit_cup' : /phone/.test(pose) ? 'sit_phone' : 'sit'; if (this.has('pose_' + s)) want = 'pose_' + s; }   /* đang ngồi ghế thì mọi cử chỉ đều làm trong tư thế ngồi */
    if (a.cur === want) { if (a.lifeSeat) this.handProp(a, pose); return; } const cl = this.clips[want], act = a.mixer.clipAction(cl); const once = want.startsWith('once_') || (a.nativeLegs?.length && want==='move_roll');
    act.reset(); act.setLoop(once ? THREE.LoopOnce : (want.startsWith('move_') ? THREE.LoopRepeat : THREE.LoopPingPong), Infinity); act.clampWhenFinished = once; act.time = once ? 0 : (a.row.id.charCodeAt(0) % 7) * .1; act.play();
    if (a.act && !instant) { act.crossFadeFrom(a.act, a.fade ?? .25, false); } else if (a.act) a.act.stop(); a.act = act; a.cur = want; this.handProp(a, pose);
  }
  /* đồ cầm tay theo tư thế: thư / giấy, ảnh, cốc, điện thoại, thực đơn (tư thế cầm mà tay trống thì người xem không hiểu) */
  radioPose(a, mix) {
    if (!(mix > 0)) return;
    if (!a._radioRig) {
      const bones={}; a.root.traverse(o=>{ if(!o.isBone)return; for(const n of ['Head','LeftArm','RightArm','RightForeArm','RightHand']) if(o.name.endsWith(n)) bones[n]=o; });
      a._radioRig=bones;
    }
    const {Head,LeftArm,RightArm,RightForeArm,RightHand}=a._radioRig;
    if(!Head || !LeftArm || !RightArm || !RightForeArm || !RightHand) return;
    const point=b=>b.getWorldPosition(new THREE.Vector3());
    a.root.updateMatrixWorld(true);
    const A=point(RightArm), B=point(RightForeArm), C=point(RightHand);
    const right=A.clone().sub(point(LeftArm)).normalize();
    const ear=point(Head).addScaledVector(right,.105*(a.hs||1)); ear.y+=.03*(a.hs||1);
    const target=C.clone().lerp(ear,mix), dir=target.clone().sub(A);
    const upper=A.distanceTo(B), lower=B.distanceTo(C);
    if(upper<.04 || lower<.04 || dir.length()<.02) return;
    const reach=THREE.MathUtils.clamp(dir.length(),Math.abs(upper-lower)+.005,upper+lower-.005); dir.normalize();
    const along=(upper*upper+reach*reach-lower*lower)/(2*reach);
    const pole=B.clone().sub(A).addScaledVector(dir,-B.clone().sub(A).dot(dir));
    if(pole.lengthSq()<1e-6) pole.copy(right).addScaledVector(dir,-right.dot(dir));
    if(pole.lengthSq()<1e-6) return;
    const elbow=A.clone().addScaledVector(dir,along).addScaledVector(pole.normalize(),Math.sqrt(Math.max(0,upper*upper-along*along)));
    const aim=(bone,child,dst)=>{
      const root=point(bone), from=point(child).sub(root), to=dst.clone().sub(root);
      if(from.lengthSq()<1e-8||to.lengthSq()<1e-8)return;
      const q=new THREE.Quaternion().setFromUnitVectors(from.normalize(),to.normalize());
      const world=q.multiply(bone.getWorldQuaternion(new THREE.Quaternion()));
      bone.quaternion.copy(bone.parent.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(world));
      bone.updateWorldMatrix(false,true);
    };
    aim(RightArm,RightForeArm,elbow);
    aim(RightForeArm,RightHand,A.clone().addScaledVector(dir,reach));
  }
  handProp(a, pose) {
    const kind = this.autoFilm && this.sc?.roomAction === 'receive' && /phone/.test(pose) ? 'handset' : /letter|paper|order/.test(pose) ? 'letter' : /photo/.test(pose) ? 'photo' : /cup|sip/.test(pose) ? 'cup' : /phone/.test(pose) ? 'phone' : /menu/.test(pose) ? 'menu' : null;
    a.props = a.props || {}; for (const [k, o] of Object.entries(a.props)) o.visible = k === kind; if (!kind || a.props[kind]) return;
    let hand = null; a.root.traverse(o => { if (o.isBone && /RightHand$/.test(o.name)) hand = o; }); if (!hand) return;
    const ws = new THREE.Vector3(); hand.getWorldScale(ws); const k = 1 / (ws.x || 1), g = new THREE.Group(); g.scale.setScalar(k);
    const M = (c, r = .9) => new THREE.MeshStandardMaterial({ color: c, roughness: r, side: THREE.DoubleSide });
    if (kind === 'letter') { const m = new THREE.Mesh(new THREE.PlaneGeometry(.16, .22, 4, 4), M(0xe9e0c8)); const pa = m.geometry.attributes.position; for (let i = 0; i < pa.count; i++) pa.setZ(i, Math.sin(pa.getX(i) * 18) * .006); m.geometry.computeVertexNormals(); m.position.set(0, .1, .03); g.add(m); }
    else if (kind === 'photo' || kind === 'menu') { const w = kind === 'menu' ? .2 : .1, h = kind === 'menu' ? .3 : .14; const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, .003), M(kind === 'menu' ? 0x5a3a24 : 0xf2efe6)); m.position.set(0, .08, .03); g.add(m); }
    else if (kind === 'handset') {
      const shell=M(0x252723,.64), rim=M(0x393d32,.78);
      const handle=new THREE.Mesh(new THREE.CapsuleGeometry(.016,.115,5,12),shell);
      handle.position.set(0,.084,.032); g.add(handle);
      for(const side of [-1,1]){
        const end=new THREE.Mesh(new THREE.SphereGeometry(.028,14,10),shell);
        end.scale.set(1.22,.93,.65); end.position.set(0,.084+side*.068,.047); g.add(end);
        const seal=new THREE.Mesh(new THREE.CylinderGeometry(.022,.022,.007,16),rim);
        seal.rotation.x=Math.PI*.5; seal.position.copy(end.position); seal.position.z+=.016; g.add(seal);
      }
    }
    else if (kind === 'cup') { const m = new THREE.Mesh(new THREE.CylinderGeometry(.04, .034, .09, 16), M(0xe8e4dc, .5)); m.position.set(0, .07, .05); g.add(m); }
    else { const m = new THREE.Mesh(new THREE.BoxGeometry(.07, .145, .009), M(0x1a1c1e, .35)); m.position.set(0, .08, .03); g.add(m); }
    g.traverse(q => { if (q.isMesh) { q.castShadow = true; q.frustumCulled = false; } }); hand.add(g); a.props[kind] = g;
  }

  step(dt) {
    this.T += dt; this.local += dt; this.stepNades(dt); if (this.fxl) this.fxl.update(dt); const u = Math.min(1, this.local / this.dur), sc = this.sc;
    for (const a of this.actors) {
      const nativeBlock=this.autoFilm&&Boolean(sc.nativeStage);
      const ks = a.keys; let i = 0; while (i + 1 < ks.length && u >= ks[i + 1].f) i++; const k = ks[i], nx = ks[i + 1];
      // đang đi từ chỗ k tới chỗ nx nếu hai chỗ khác nhau và tư thế k là tư thế đi
      let tx = k.x, tz = k.z, moving = false; const mv = MOVE_SPEED[k.pose] || (k.pose.startsWith('walk') ? (k.drift ? 1.1 : .8) : 0);
      if (k.drift) { const p = Math.min(1, (u - k.f) / Math.max(.01, k.drift.t1 - k.f)); tx = k.x + k.drift.dx * p; tz = k.z + k.drift.dz * p; moving = p < 1; }
      if (k.drift) { }
      else if (nx && (nx.x !== k.x || nx.z !== k.z) && mv) { const span = Math.max(.2, (nx.f - k.f) * this.dur); const p = Math.min(1, (u - k.f) * this.dur / span); tx = k.x + (nx.x - k.x) * p; tz = k.z + (nx.z - k.z) * p; moving = p < 1; }
      else if (nx && (nx.x !== k.x || nx.z !== k.z) && u >= nx.f - .0001) { tx = nx.x; tz = nx.z; }
      /* hai người không đứng / đi cùng một chỗ: đích trùng (hoặc sát) đích của người đã xét thì lệch sang ngang 1 m, đi sát nhau thì đẩy ra, không ai lồng vào ai */
      if(!nativeBlock)for (const o of this.actors) { if (o === a) break; if (!o._tgt) continue; const ex = tx - o._tgt.x, ez = tz - o._tgt.z, de = Math.hypot(ex, ez); if (de < 1.0) { const dx0 = (nx ? nx.x - k.x : 0) || 1, dz0 = (nx ? nx.z - k.z : 0), dl = Math.hypot(dx0, dz0) || 1, px = -dz0 / dl, pz = dx0 / dl, sg = de > .01 && (ex * px + ez * pz) < 0 ? -1 : 1; tx += px * sg * (1.05 - de); tz += pz * sg * (1.05 - de); } }
      a._tgt = { x: tx, z: tz };
      const target = new THREE.Vector3(tx, 0, tz), d = target.clone().sub(a.pos); const len = d.length();
      a.vel = 0;
      const life = Boolean(this.lifePlan) && !nativeBlock && a.person;
      let rising = false, going = false, here = k, turning = null;
      if (life) {
        /* đời thường: đi bằng tốc độ người thật rồi mới làm việc tiếp theo; ghế thì đi tới trước ghế (bàn thì bên hông), xoay người rồi ngồi xuống */
        const isSeat = at => /^(seat|sofa)/.test(at || ''), table = /kitchen|cafe|office|classroom|library|clinic/.test(sc.place);
        const beside = q => table ? { x: q.x + (q.x >= 0 ? .58 : -.58), z: q.z - .04 } : { x: q.x, z: q.z + .52 };
        const onward = Boolean(nx && /^walk/.test(k.pose) && (nx.x !== k.x || nx.z !== k.z));
        let want = onward ? nx : k;
        /* kịch bản bảo đi mà không cho chỗ mới: bước lại gần người đang nói chuyện rồi đứng đó */
        if (!onward && /^walk/.test(k.pose) && !isSeat(k.at) && a.stepKey !== i) {
          a.stepKey = i; const o = this.actors.find(o => o !== a && o.id === k.look) || this.actors.find(o => o !== a);
          if (o) { const vx = o.pos.x - k.x, vz = o.pos.z - k.z, far = Math.hypot(vx, vz), go = THREE.MathUtils.clamp(far - 1.15, 0, .9); if (go > .2) a.off = { at: k.at, dx: vx / far * go, dz: vz / far * go }; }
        }
        if (a.off && want.at === a.off.at) want = { ...want, x: want.x + a.off.dx, z: want.z + a.off.dz };
        if (a.chair === undefined) a.chair = isSeat(a.keys[0].at) ? a.keys[0] : null;
        if (a.chair && !a.trans && (!isSeat(want.at) || want.at !== a.chair.at)) { a.trans = { up: true, t: 0, from: a.pos.clone(), to: beside(a.chair), ry: a.chair.ry || 0 }; a.chair = null; }
        let goal = null;
        if (!a.trans) {
          if (!a.chair) {
            const seat = isSeat(want.at), q = seat ? beside(want) : { x: want.x, z: want.z };
            const left = Math.hypot(q.x - a.pos.x, q.z - a.pos.z);
            if (left > (a.going ? .012 : .1)) goal = q;
            else if (seat && Math.abs(Math.atan2(Math.sin((want.ry || 0) - a.yaw), Math.cos((want.ry || 0) - a.yaw))) < .4) { a.trans = { up: false, t: 0, from: a.pos.clone(), to: want, ry: want.ry || 0 }; a.chair = want; }
          }
        }
        if (a.trans) {
          const m = a.trans; m.t = Math.min(1, m.t + dt / 1.05); const e = m.t * m.t * (3 - 2 * m.t);
          a.pos.set(m.from.x + (m.to.x - m.from.x) * e, 0, m.from.z + (m.to.z - m.from.z) * e);
          rising = m.up; turning = m.ry; if (m.t >= 1) a.trans = null;
        }
        let first = null;   // đích lệch hướng đang đứng: xoay người cho xong rồi mới bước, không vừa xoay vừa đi (chân xoắn)
        if (goal && !a.going) { const to = Math.atan2(goal.x - a.pos.x, goal.z - a.pos.z); if (Math.abs(Math.atan2(Math.sin(to - a.yaw), Math.cos(to - a.yaw))) > .45) { first = to; goal = null; } }
        if (goal && (!a.going || !a.walkPlan || Math.hypot(a.walkPlan.x1 - goal.x, a.walkPlan.z1 - goal.z) > .15)) a.walkPlan = { x1: goal.x, z1: goal.z, id: (a.planN = (a.planN || 0) + 1) };
        going = Boolean(goal); a.going = going;
        if (going) {
          d.set(goal.x - a.pos.x, 0, goal.z - a.pos.z); const left = d.length(), top = k.pose === 'walk_cane' ? .56 : /^elder/.test(a.row.role || '') ? .68 : .95;
          a.speed = Math.min((a.speed || 0) + 1.1 * dt, top, Math.sqrt(2 * .9 * left) + .08);
          const stepLen = Math.min(left, a.speed * dt); if (left > 1e-4) a.pos.addScaledVector(d.clone().divideScalar(left), stepLen); a.vel = dt > 0 ? stepLen / dt : 0;
        } else { a.speed = 0; if (first != null) turning = first; else if (!a.trans && isSeat(want.at) && !a.chair) turning = want.ry || 0; }
        if (onward && !going && !a.trans && (isSeat(nx.at) ? a.chair?.at === nx.at : Math.hypot(a.pos.x - want.x, a.pos.z - want.z) <= .1)) here = nx;
        if (a.trans && !a.trans.up) here = a.trans.to;
        a.lifeKey = here;
      }else if(nativeBlock){
        // The authored path is already a function of time. Do not run a
        // second speed-limited follower that keeps moving under a stand pose.
        a.pos.set(tx,0,tz);a.vel=dt>0&&moving?len/dt:0;
      }else if (len > .001) { const stepLen = Math.min(len, (mv || 1.2) * dt * 1.0); a.pos.addScaledVector(d.normalize(), stepLen); a.vel = dt > 0 ? stepLen / dt : 0; }
      if(!nativeBlock)for (const o of this.actors) { if (o === a || !o.pos) continue; const sx = a.pos.x - o.pos.x, sz = a.pos.z - o.pos.z, sd = Math.hypot(sx, sz); if (sd < .9) { const k2 = (.9 - sd) * .6; if (sd > .001) { a.pos.x += sx / sd * k2; a.pos.z += sz / sd * k2; } else a.pos.x += k2; } }
      /* đời thường: người còn đang dời chỗ thì phải bước, không trượt trong dáng đứng */
      const catching = false;
      const walking = life ? going : moving && (len > .02 || (a.stageLegs && nx && Math.hypot(nx.x-k.x,nx.z-k.z)>.03));
      if (walking) { a.stepT = (a.stepT ?? 0) - dt; if (a.stepT <= 0) { a.stepT = 1.44; (window.__ev = window.__ev || []).push({ t: this.T, kind: 'steps', gain: .42, pan: Math.max(-1, Math.min(1, (a.pos.x - this.cam.position.x) / 12)) }); } }
      const look = here.look && this.actors.find(o => o.id === here.look);
      let yaw = 0; if (walking) yaw = Math.atan2(d.x || 0, d.z || 0); else if (turning != null) yaw = turning; else if (look) yaw = Math.atan2(look.pos.x - a.pos.x, look.pos.z - a.pos.z); else if (here.ry != null) yaw = here.ry;
      if (this.lifePlan && !walking && turning == null) yaw = THREE.MathUtils.clamp(Math.atan2(Math.sin(yaw), Math.cos(yaw)), -1.02, 1.02);   /* đời thường: quay vừa đủ về nhau, vẫn thấy mặt */
      let dy = yaw - a.yaw; dy = Math.atan2(Math.sin(dy), Math.cos(dy));
      if (!this.lifePlan) a.yaw += dy * Math.min(1, dt * 6);
      else if (!a.turned) { a.turned = true; a.yaw = yaw; }   /* đầu cảnh đã đứng đúng hướng, không quay người ngay khi vừa cắt cảnh */
      else a.yaw += THREE.MathUtils.clamp(dy * Math.min(1, dt * (walking || turning != null ? 6 : 2.6)), -dt * (walking || turning != null ? 3.2 : 1.8), dt * (walking || turning != null ? 3.2 : 1.8)); a.root.rotation.y = a.yaw; a.root.position.set(a.pos.x, (this.autoFilm && sc.nativeStage ? ((k.py||0) + (walking&&nx ? ((nx.py||0)-(k.py||0))*Math.min(1,(u-k.f)/Math.max(.001,nx.f-k.f)) : 0)) : (a.baseY || 0)) + (this.autoFilm && sc.place === 'warroom' ? .20 : 0) + ((this.env && this.env.hgt && !this.env.sea ? this.env.hgt(a.pos.x, a.pos.z) : 0) + (this.env && this.env.sea ? 2.3 : 0)), a.pos.z);
      const plannedY=a.root.position.y;
      const supportDeck=nativeBlock?this.env.floorAt?.(a.pos.x,a.pos.z,plannedY+1.12):null;
      if(supportDeck!=null)a.root.position.y=supportDeck;
      const turnStep=Boolean(a.stageLegs?.length && !walking && k.pose==='stand' && Math.abs(dy)>.34);
      let displayPose=turnStep||(catching&&!/^walk/.test(k.pose))?'walk':k.pose, stepping=walking||turnStep;
      if (life) displayPose = rising || (!a.chair && !walking && /^(seat|sofa)/.test(here.at)) ? 'stand' : walking ? (/^walk/.test(here.pose) ? here.pose : /^walk/.test(k.pose) ? k.pose : 'walk') : here.pose === 'walk' || here.pose === 'walk_bag' ? 'stand' : here.pose;
      const lifeSeat=life ? Boolean(a.chair) : Boolean(this.people && !this.isWar && /^(seat|sofa)/.test(here.at));
      if (a.cur !== null && (a.pose !== displayPose || a.walking !== stepping || Boolean(a.lifeSeat) !== lifeSeat)) { a.lifeSeat=lifeSeat; this.pose(a, displayPose, stepping); a.pose = displayPose; a.walking = stepping; if (a.nade) a.nade.visible = /grenade/.test(k.pose || ''); }
      if (a.act && /^move_/.test(a.cur || '')) { const nat = MOVE_NAT[a.cur.slice(5)] || 1.3; a.act.timeScale = a.nativeLegs?.length && k.pose==='roll' && nx ? a.act.getClip().duration/Math.max(.25,(nx.f-k.f)*this.dur) : walking ? Math.max(.55, Math.min(1.45, (a.vel || mv || .8) / nat)) : turnStep ? .67 : 1; }   // nhịp bước khớp tốc độ đi: chân không trượt
      if(a.nativeGaze)restoreGaze(a);
      if(a.humanPolish)resetNativeHuman(a);
      a.mixer.update(dt); if (!walking && !this.lifePlan) this.idleLife(a);
      if(a.humanPolish)nativeHumanPosture(a,k.pose,walking||turnStep);
      if(a.humanPolish&&(k.pose==='walk'||a.gait)){
        const g=a.root.position.y;
        const floor=(x,z)=>this.env.floorAt?.(x,z,g+.24)??this.env.hgt?.(x,z)??g;
        nativeDisplacementGait(a,dt,g,walking&&k.pose==='walk',floor);
        if(walking&&k.pose==='walk')levelNativeBoots(a,floor,walking,stepping,dt);
      }
      if(turnStep&&a.stageSpine?.length) {
        for(const [bone,rest] of a.stageSpine)bone.quaternion.slerp(rest,.27);
        // Keep the walking clip, but soften its exaggerated crouch before
        // constraining the weight-bearing foot.
        for(const [bone,rest] of a.stageLegs)if(/(?:UpLeg|Leg)$/.test(bone.name))bone.quaternion.slerp(rest,.19);
      }
      if(a.stageLegs?.length && /^(stand|point|offer|stand_phone|hold_letter|wave)$/.test(k.pose) && !stepping){
        // These upright gestures use the upper body only. Remove the baked
        // deep squat in the reused pose without changing torso, hands or face.
        a.stanceWeight=Math.min(.9,(a.stanceWeight||0)+Math.max(dt,0)*3.6);
        for(const [bone,rest] of a.stageLegs)bone.quaternion.slerp(rest,a.stanceWeight);
        // Clip đứng tái dùng còn hạ hông (dáng ngồi xổm): duỗi chân mà không nâng hông thì bàn chân lún, bộ đặt chân lại gập gối thành dáng khom. Trả hông về độ cao đứng thẳng.
        if(a.stageHips){const [hip,rest]=a.stageHips;hip.position.y=THREE.MathUtils.lerp(hip.position.y,rest.y,a.stanceWeight);}
        straightenStandingLegs(a,a.stanceWeight);
      }else if(a.stageLegs?.length)a.stanceWeight=Math.max(0,(a.stanceWeight||0)-dt*5);
      if(a.stageFeet?.length && !walking && /^(walk|stand|point|offer|stand_phone|hold_letter|wave)$/.test(k.pose)){
        const targetHeight=a.root.position.y;
        a.root.updateMatrixWorld(true);
        const sole=Math.min(...a.stageFeet.map(b=>b.getWorldPosition(new THREE.Vector3()).y));
        if(Number.isFinite(sole)){
          const lift=THREE.MathUtils.clamp(targetHeight+.035-sole,-.16,.16);
          a.floorAdjust=THREE.MathUtils.lerp(a.floorAdjust??lift,lift,1-Math.exp(-Math.max(0,dt)*22));
          a.root.position.y+=a.floorAdjust;
        }
        const localFloor=(x,z)=>this.env.floorAt?.(x,z,targetHeight+1.12)??targetHeight;
        stabilizePlantedFoot(a,dt,targetHeight,walking);
        levelNativeBoots(a,localFloor,walking,stepping,dt);
      }
      if(nativeBlock && supportDeck!=null && /^(walk|stand|point|offer|stand_phone|hold_letter|wave)$/.test(k.pose))
        keepToeAboveDeck(a,this.env,supportDeck);
      if(a.nativeLow?.length){
        const low=/^(crawl|crawl_high|roll)$/.test(k.pose);
        let y=0;
        if(low){
          a.root.updateMatrixWorld(true);
          const lowest=Math.min(...a.nativeLow.map(([b,r])=>b.getWorldPosition(new THREE.Vector3()).y-r*(a.hs||1)));
          y=THREE.MathUtils.clamp(a.root.position.y+.016-lowest,-.31,.14);
        }
        const alpha=1-Math.exp(-Math.max(0,dt)*(low?20:12));
        a.lowOffset=THREE.MathUtils.lerp(a.lowOffset||0,y,alpha);a.root.position.y+=a.lowOffset;
      }
      if(a.humanPolish)nativeRelaxedArms(a,k.pose,stepping,this.T);
      if(a.nativeHands)nativeWristPose(a,k.pose,stepping,this.T,dt);
      if(this.autoFilm && sc.roomAction==='receive' && k.pose==='stand_phone') {
        this.radioPose(a,Math.min(1,Math.max(0,(u-k.f)*this.dur/.23)));
      }
      if(a.nativeGaze)nativeStageGaze(a,stepping?null:k.gaze,dt);
      this.updateRifle(a, k);
      this.dieFX(a, k, u); this.throwFX(a, k, u);
      a.person?.update(this);
    }
    for (const f of this.flags || []) { const pa = f.geometry.attributes.position, b = f.userData.base; for (let i = 0; i < pa.count; i++) { const px = b[i * 3] + 1.2; pa.array[i * 3 + 2] = Math.sin(px * 2.6 - this.T * 5) * .11 * px / 2.4 + Math.sin(px * 5 - this.T * 7 + b[i * 3 + 1]) * .03; } pa.needsUpdate = true; f.geometry.computeVertexNormals(); const rz = f.userData.rise; if (rz) { if (rz.t0 == null) rz.t0 = this.T; const u = Math.min(1, Math.max(0, (this.T - rz.t0 - .6) / 4.2)); f.position.y = rz.lo + (rz.hi - rz.lo) * (u * u * (3 - 2 * u)); } }
    this.battle?.update(dt);
    if (this.autoFilm && sc.place === 'sky' && sc.aerialTerrain === 'forest' && this.battle) {
      const trees=this.env?.canopyBounds||[];
      for (const v of this.battle.vs) {
        const p=v.g?.position; if(!v.plane || !p) continue;
        v.aerialBaseY ??= p.y;
        const ground=this.env?.hgt?.(p.x,p.z) ?? 0;
        const stageHeight=scenicAirHeight(p.x,p.z,v.aerialBaseY,trees,ground);
        p.y=Math.max(stageHeight,p.y-Math.max(dt,0)*2.2);
      }
    }
    this.camera(u, dt); this.env?.update?.(dt, this.T, this.cam, u);
  }

  // hiệu ứng dùng chung: có chiến trường thì dùng FX của chiến trường, không thì tạo FX nhẹ
  getFX() { if (this.battle) return this.battle.fx; if (!this.fxl) { this.fxl = new FX(this.scene, 3); this.fxl.onEvent = (kind, p, g, off, info) => { const cp = this.cam.position, d = Math.hypot(p.x - cp.x, p.z - cp.z); (window.__ev = window.__ev || []).push({ t: Math.max(0, this.T + off), kind, pan: Math.max(-1, Math.min(1, (p.x - cp.x) / 24)), gain: g / (1 + d / 22) * 1.6, ...(info && info.gun ? { gun: info.gun } : {}), ...(info && info.nat ? { nat: info.nat } : {}) }); }; } return this.fxl; }
  /* báo cho Muse vật nào Live3D tự dựng, vật nào thay gần đúng (Muse ghi vào nhật ký và cảnh báo nếu hình lệch lời kể) */
  note(o) { (window.__ev = window.__ev || []).push({ t: Math.max(0, this.T || 0) + .01, kind: 'built', gain: 0, ...o }); }
  ev(kind, t, gain = 1, pos = null) { const cp = this.cam.position; (window.__ev = window.__ev || []).push({ t, kind, pan: pos ? Math.max(-1, Math.min(1, (pos.x - cp.x) / 24)) : 0, gain }); }
  // ném lựu đạn: bay vòng cung từ tay tới đích rồi nổ
  throwFX(a, k, u) {
    if (!/grenade/.test(k.pose || '')) return; const t = (u - k.f) * this.dur; a.thr = a.thr || {};
    if (t > .6 && !a.thr[k.f]) { a.thr[k.f] = 1; const bone = a.m.getObjectByName('mixamorigRightHand'); const p0 = bone.getWorldPosition(new THREE.Vector3()), yaw = a.yaw, tx = k.tx != null ? k.tx : a.pos.x + Math.sin(yaw) * 13, tz = k.tz != null ? k.tz : a.pos.z + Math.cos(yaw) * 13;
      const g = makeNade(this); g.scale.setScalar(2.2); g.position.copy(p0); this.scene.add(g); (this.nades = this.nades || []).push({ g, p0, p1: new THREE.Vector3(tx, a.baseY || 0, tz), t: 0, T: 1.05 + Math.hypot(tx - p0.x, tz - p0.z) * .03, spin: new THREE.Vector3(9, 3, 6) }); if (a.nade) a.nade.visible = false; this.ev('steps', this.T + .02, .15, a.pos); }
  }
  stepNades(dt) {
    for (const n of this.nades || []) { if (n.done) continue; n.t += dt; const s = Math.min(1, n.t / n.T); n.g.position.lerpVectors(n.p0, n.p1, s); n.g.position.y = n.p0.y + (n.p1.y - n.p0.y) * s + Math.sin(s * Math.PI) * (2.2 + n.T * 1.2) + .04; n.g.rotation.x += n.spin.x * dt; n.g.rotation.y += n.spin.y * dt; n.g.rotation.z += n.spin.z * dt;
      if (s >= 1 && !n.done) { n.done = true; const f = this.getFX(); n.g.position.y = n.p1.y + .04; this.scene.remove(n.g); f.explosion(n.p1.clone(), .9); this.ev('boom', this.T, 1.1, n.p1); this.shake = .6; } }
  }

  // trúng đạn: giật người, khuỵu gối, ngã (ra sau / ra trước / sang bên), tay buông, nằm yên. Không máu (nội dung phi bạo lực).
  dieFX(a, k, u) {
    const bone = n => a.m.getObjectByName('mixamorig' + n), E = THREE.MathUtils, rot = (n, x = 0, y = 0, z = 0) => { const b = bone(n); if (b) b.quaternion.multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(x, y, z))); };
    if (k.pose !== 'die') { if (a.drop) { a.root.attach(a.drop.rf); a.drop = null; } if (a.dead) { a.dead = false; a.root.rotation.set(0, a.yaw, 0, 'YXZ'); a.root.position.y = a.baseY || 0; } return; }
    const t = Math.max(0, (u - k.f) * this.dur), dir = k.dir === 'front' ? 1 : k.dir === 'left' ? 2 : k.dir === 'right' ? 3 : 0;
    const hit = E.smoothstep(t, 0, .12) * (1 - E.smoothstep(t, .12, .5)), fall = E.smoothstep(t, .1, .95), knee = Math.sin(Math.min(1, t / .95) * Math.PI) * .9 + E.smoothstep(t, .95, 1.6) * .0;
    const sgn = dir === 0 ? -1 : 1;
    if (!a.dieEv || a.dieEv !== k.f) { a.dieEv = k.f; if (!PRE_GUN.test(String(this.tl?.era || ''))) this.ev('rifle', this.T - .03, .5, { x: a.pos.x - 8, z: a.pos.z - 14 });   /* thời trước thuốc súng: không có tiếng súng trước khi ngã */ this.ev('hit', this.T, .8, a.pos); this.ev('thud', this.T + .8, .9, a.pos); }
    if (fall > .2 && !a.drop) { const rf = (a.gear || []).find(g => g.userData.rifle); if (rf) { this.scene.attach(rf); a.drop = { rf, v: new THREE.Vector3((Math.random() - .5) * .8, 1.1, (Math.random() - .5) * .8), w: new THREE.Vector3(3, 1, 2) }; } }
    if (a.drop) { const d = a.drop, dt = 1 / 30; if (d.rf.position.y > (a.baseY || 0) + .06) { d.v.y -= 9.8 * dt; d.rf.position.addScaledVector(d.v, dt); d.rf.rotation.x += d.w.x * dt; d.rf.rotation.z += d.w.z * dt; } else { d.rf.position.y = (a.baseY || 0) + .06; } }
    // giật lúc trúng
    rot('Spine', -sgn * .35 * hit, 0, 0); rot('Spine1', -sgn * .3 * hit, 0, 0); rot('Head', -sgn * .3 * hit, 0, 0);
    // khuỵu
    rot('LeftUpLeg', -knee * .7, 0, 0); rot('RightUpLeg', -knee * .5, 0, 0); rot('LeftLeg', knee * 1.1, 0, 0); rot('RightLeg', knee * .8, 0, 0);
    // tay buông ra
    rot('LeftArm', 0, 0, fall * .9); rot('RightArm', 0, 0, -fall * 1.0); rot('LeftForeArm', fall * .4, 0, 0); rot('RightForeArm', fall * .3, 0, 0);
    rot('Spine1', sgn * fall * .15, 0, 0); rot('Head', 0, fall * .2, fall * .15);
    // cả người đổ quanh chân
    const pitch = (dir === 0 ? -1 : dir === 1 ? 1 : 0) * fall * (Math.PI / 2 - .08), roll = (dir === 2 ? 1 : dir === 3 ? -1 : 0) * fall * (Math.PI / 2 - .08);
    a.root.rotation.set(pitch, a.yaw, roll, 'YXZ'); a.root.position.y = (a.baseY || 0) + fall * .14 + (1 - fall) * 0;
    a.dead = true; if (a.gunMesh) a.gunMesh.visible = fall < .6;
  }

  updateRifle(a, k) {
    if (a.drop) return;
    const rf = (a.gear || []).find(g => g.userData.rifle);
    if (rf) { a.root.updateMatrixWorld(true); const gun = HOLD_RIFLE.test(k.pose) && !/^(salute|stand|sit|talk|throw)/.test(k.pose), bone = n => a.m.getObjectByName('mixamorig' + n);
        let M;
        const cls = gun || k.pose === 'walk_carry' ? rifleHold(k.pose) : null;   /* walk_carry: chân đi bộ, tay ôm súng */
        if (cls) { const loc = n => a.root.worldToLocal(bone(n).getWorldPosition(new THREE.Vector3())), Rs = loc('RightArm'), Ls = loc('LeftArm'), up = new THREE.Vector3(0, 1, 0);
          const left = Ls.clone().sub(Rs).setY(0); if (left.lengthSq() < 1e-6) left.set(1, 0, 0); left.normalize(); const fwd = new THREE.Vector3().crossVectors(left, up).normalize(), hs = a.hs || 1, rF = new THREE.Vector3(0, 0, 1), rL = new THREE.Vector3(1, 0, 0);   /* ngực xoay nghiêng theo thế đứng bắn, nòng vẫn hướng về phía người lính nhìn (trục gốc +z) */
          const pocket = Rs.clone().addScaledVector(left, .07 * hs).addScaledVector(fwd, .05 * hs).addScaledVector(up, -.035 * hs); let d, base;
          if (cls === 'aim') { d = loc('LeftHand').sub(pocket).normalize(); const dy = d.y;   /* báng tì vai phải, nòng đi qua tay trái, mắt ngắm theo nòng */
            if (d.dot(rF) < .6 || dy < -.5 || dy > .45) d = rF.clone().addScaledVector(up, -.06).normalize(); base = pocket; }
          else if (cls === 'ready') { const tilt = /^(walk_rifle|walk_carry)$/.test(k.pose) ? .08 : k.pose === 'hold_rifle' ? .26 : .42; d = rF.clone().multiplyScalar(Math.cos(tilt)).addScaledVector(up, -Math.sin(tilt)).addScaledVector(rL, .1).normalize(); base = pocket.clone().addScaledVector(up, -.03 * hs); }   /* thủ súng: báng ở vai, nòng hướng thẳng ra trước (đi bộ gần ngang, đứng canh chúc nhẹ, quỳ chúc vừa) — không chúc xuống đất */
          else { d = up.clone().multiplyScalar(.74).addScaledVector(left, .62).addScaledVector(fwd, .2).normalize(); base = loc('Spine1').addScaledVector(fwd, .2 * hs).addScaledVector(left, -.12 * hs).addScaledVector(up, -.2 * hs); }   /* xách súng chéo ngực khi chạy */
          const ey = d, ex = new THREE.Vector3().crossVectors(ey, up).normalize(), ez = new THREE.Vector3().crossVectors(ex, ey), butt = rf.userData.butt ?? -.36;
          const O = cls === 'port' ? base.clone().addScaledVector(ey, -GRIP_R.y * hs).addScaledVector(ez, -GRIP_R.z * hs) : base.clone().addScaledVector(ey, -butt * hs);
          M = new THREE.Matrix4().makeBasis(ex, ey, ez).setPosition(O); rf.matrix.copy(M).scale(new THREE.Vector3(a.hs, a.hs, a.hs)); rf.matrixAutoUpdate = false; rf.updateMatrixWorld(true);
          const gw = g => g.clone().applyMatrix4(rf.matrixWorld), pole = (s) => a.root.localToWorld(Rs.clone().lerp(Ls, .5).addScaledVector(up, -1).addScaledVector(left, s * .9).addScaledVector(fwd, -.25)).sub(a.root.localToWorld(Rs.clone().lerp(Ls, .5)));
          armIK(bone('RightArm'), bone('RightForeArm'), bone('RightHand'), gw(GRIP_R), pole(-1)); armIK(bone('LeftArm'), bone('LeftForeArm'), bone('LeftHand'), gw(GRIP_L2), pole(.6));
          if (/^prone_/.test(k.pose)) liftHead(bone('Neck'), bone('Head'), a.root.localToWorld(Ls.clone()).sub(a.root.localToWorld(Rs.clone())).normalize(), PRONE_LIFT);   /* nằm bắn: ngóc đầu, mắt nhìn theo nòng */
          return; }
        if (gun) { const R = a.root.worldToLocal(bone('RightHand').getWorldPosition(new THREE.Vector3())), L = a.root.worldToLocal(bone('LeftHand').getWorldPosition(new THREE.Vector3()));
          const u = L.clone().sub(R), vz = GRIP_L.z - GRIP_R.z, yL = Math.sqrt(Math.max(1e-6, u.lengthSq() - vz * vz)), th = Math.atan2(vz, yL), ey0 = u.clone().normalize(); let ex0 = new THREE.Vector3().crossVectors(ey0, new THREE.Vector3(0, 1, 0)); if (ex0.length() < 1e-4) ex0.set(1, 0, 0); ex0.normalize();
          const ez0 = new THREE.Vector3().crossVectors(ex0, ey0), ey = ey0.clone().multiplyScalar(Math.cos(th)).addScaledVector(ez0, -Math.sin(th)), ez = ey0.clone().multiplyScalar(Math.sin(th)).addScaledVector(ez0, Math.cos(th));
          const O = R.clone().addScaledVector(ex0, -GRIP_R.x).addScaledVector(ey, -GRIP_R.y).addScaledVector(ez, -GRIP_R.z); M = new THREE.Matrix4().makeBasis(ex0, ey, ez).setPosition(O); }
        else { const sp = a.root.worldToLocal(bone('Spine1').getWorldPosition(new THREE.Vector3())), c = Math.cos(0), back = new THREE.Vector3(0, 0, -1), left = new THREE.Vector3(1, 0, 0), up = new THREE.Vector3(0, 1, 0);
          const ey = up.clone().multiplyScalar(.8).addScaledVector(left, .55).normalize(); let ez = back.clone(); const ex = new THREE.Vector3().crossVectors(ey, ez).normalize(); ez = new THREE.Vector3().crossVectors(ex, ey);
          const O = sp.clone().addScaledVector(back, .17).addScaledVector(ey, -.32); M = new THREE.Matrix4().makeBasis(ex, ey, ez).setPosition(O); }
        rf.matrix.copy(M).scale(new THREE.Vector3(a.hs, a.hs, a.hs)); rf.matrixAutoUpdate = false; rf.matrixWorldNeedsUpdate = true; }
  }
  lineAt(sc, f) { const T = sc.t0 + f * (sc.t1 - sc.t0) + .05, cs = sc.captions || []; const c = cs.find(c => T >= c.t0 && T < c.t1) || cs.filter(c => c.t0 <= T).pop() || cs[0]; return c ? c.text : ''; }
  goalPoint(k, x, z) { const env = this.env || {}, cands = [];
    for (const c of this.covers || []) if (c.k === k) cands.push({ x: c.x, z: c.z + (c.mark ? 1.2 : Math.max(1, c.r * .5 + .6)) });   /* nấp phía sau vật che (phía mình, +z), không chui vào trong */
    if (k === 'crater') for (const [cx, cz, r] of env.craters || []) cands.push({ x: cx, z: cz });
    if (k === 'river' && env.riverZ != null) { const rc = env.riverAt ? env.riverAt(x + 2) : env.riverZ; const RH = env.riverHalf || 5; cands.push(this._wade ? { x: x + 3, z: rc + (z < rc ? RH + 1.5 : -RH - 1.5) } : { x: x + 2, z: rc + (this._cross === 'boat' || env.riverDeep ? RH + 2.2 : 3.2) }); }   /* đơn vị đi thuyền: người đứng ở mép bờ khô chờ lên thuyền, không lội xuống nước */   /* lội qua: đích là bờ bên kia, nên cả đoạn đi lính lội giữa dòng */   /* «lội / băng qua sông» thì xuống nước (sông sâu tới gối), còn «tới bờ sông» thì đứng trên bờ */
    if (k === 'trench' && env.trench) cands.push({ x, z: env.trench.zcAt(x) });
    if (k === 'trees') cands.push({ x: x + (x > 0 ? 6 : -6), z: z - 13 });
    if (k === 'bunker' && !cands.length) for (const c of this.covers || []) if (c.k === 'wall' || c.k === 'cover') cands.push({ x: c.x, z: c.z + 1.4 });
    let best = null, bd = 1e9; for (const c of cands) { const d = Math.hypot(c.x - x, c.z - z) + (c.z > z + 4 ? 6 : 0); if (d > 1 && d < bd) { bd = d; best = c; } } return best; }
  focusOf(id) { return this.actors.find(a => a.id === id) || this.actors[0]; }
  camera(u, dt) {
    if (this.autoFilm && this.env?.cursor) {
      // Cảnh trận theo kịch bản: kịch bản chỉ ghi một góc mở cảnh (hoặc ghi rõ cameraMode:'film') thì máy quay tự cắt cú máy theo diễn biến.
      const ns = this.sc.nativeStage, bt = this.battle;
      if (bt?.plan && ns && (ns.cameraMode === 'film' || (ns.cameraMode !== 'script' && ns.cameras?.length === 1))) {
        bt.film = bt.film || new NativeFilm(this, bt, ns);
        this.camState = bt.film.camera(this.cam, u, dt); this.dof = false; this.shake = null; return;
      }
      this.camState=this.env.cursor(this.cam,u,this.actors);this.dof=false;this.shake=null;return;
    }
    const sc = this.sc, plan = (sc.shotPlan && sc.shotPlan.length ? sc.shotPlan : (this.autoPlan = this.autoPlan || autoShots(sc, this))), pct = u * 100;
    let s = plan[0]; for (const x of plan) if (pct >= x.p) s = x; const f = this.focusOf(s.focus), cen = this.actors.reduce((v, a) => v.add(a.pos), new THREE.Vector3()).multiplyScalar(1 / Math.max(1, this.actors.length));
    const mode = sc.cam?.mode || 'hold', k = mode === 'push' ? 1 - u * .22 : mode === 'pull' ? .86 + u * .22 : 1, pan = mode === 'pan_l' ? (.5 - u) * 2.2 : mode === 'pan_r' ? (u - .5) * 2.2 : 0;
    const follow = this.autoFilm && this.actors.length && !Array.isArray(sc.cam?.fix) && s.type !== "veh";
    const lockStoryCamera = this.autoFilm && (follow || sc.quietStage || sc.place === 'sky');
    let p, la; const fp = f ? f.pos : cen, h = (f?.hs || 1);
    // mặt đất dưới chân người được quay (đồi, hố, đáy chiến hào): máy quay nâng/hạ theo, không quay vào vách đất
    const gyOf = a => a ? a.root.position.y : 0, gy = f ? gyOf(f) : this.actors.reduce((v, a) => v + gyOf(a), 0) / Math.max(1, this.actors.length);
    const TR = this.env && this.env.trench, inTr = TR && TR.zcAt && f && Math.abs(fp.z - TR.zcAt(fp.x)) < 1.2 && gy < -.6;
    switch (s.type) {
      case 'close': p = new THREE.Vector3(fp.x + .6 * k, 1.58 * h, fp.z + 2.7 * k); la = new THREE.Vector3(fp.x, 1.5 * h, fp.z); break;
      case 'medium': p = new THREE.Vector3(fp.x + 1.1 * k, 1.4 * h, fp.z + 3.6 * k); la = new THREE.Vector3(fp.x, 1.25 * h, fp.z); break;
      case 'over': if (f) { /* qua vai: máy quay đứng SAU lưng người được quay (phía xa người kia), lệch sang vai, nhìn về mặt người kia */ const o = this.actors.find(a => a !== f) || f, dir = fp.clone().sub(o.pos).setY(0); if (dir.lengthSq() < 1e-4) dir.set(0, 0, 1); dir.normalize(); const sd = new THREE.Vector3(-dir.z, 0, dir.x); p = fp.clone().addScaledVector(dir, 1.15).addScaledVector(sd, .42); p.y = 1.6 * h; la = o.pos.clone().setY(1.45 * (o.hs || 1)); break; } else { p = new THREE.Vector3(pan,1.7,8.8*k); la = new THREE.Vector3(0,1.15,0); break; }
      case 'low': { const down = /prone|crawl|hit_dirt|creep|roll/.test(f?.cur || ''); p = new THREE.Vector3(fp.x + 1.0, down ? .45 : .35, fp.z + (down ? 2.4 : 3.2) * k); la = new THREE.Vector3(fp.x, down ? .3 : 1.3 * h, fp.z); break; }
      case 'table': p = new THREE.Vector3(2.8, 2.62, .2); la = new THREE.Vector3(-.25, 1.18, -2.42); break;
      case 'pair': {
        const span = this.actors.reduce((m, a) => Math.max(m, Math.abs(a.pos.x - cen.x)), 1);
        const room = this.autoFilm && sc.place === 'warroom';
        p = new THREE.Vector3(cen.x + .65, room ? 1.72 : 1.65, cen.z + Math.max(room ? 4.45 : 3.8, span * 2.7));
        la = new THREE.Vector3(cen.x, room ? 1.11 : 1.27, cen.z);
        break;
      }
      case 'high': p = new THREE.Vector3(fp.x + 1.8 * k, 2.4, fp.z + 4.6 * k); la = new THREE.Vector3(fp.x * .5 + cen.x * .5 - .5, 1.0, follow ? fp.z : fp.z - 7); break;   /* toàn cảnh mở đầu: đứng sau-chéo người lính chính, nhìn qua vai ra chiến trường; lính chính ở tiền cảnh, không còn bé ở góc */
      default: p = new THREE.Vector3(cen.x * .4 + pan, 1.7, 8.8 * k); la = new THREE.Vector3(cen.x * .8, 1.15, cen.z);
    }
    if (inTr) { // trong chiến hào: cảnh rộng đứng trên bờ sau nhìn xuống lòng hào; cận/vừa đứng trong hào nhìn dọc theo hào
      const zc = TR.zcAt, H0 = this.env.hgt;
      if (['close', 'medium', 'low', 'over'].includes(s.type)) { /* hào chữ chi: chọn phía còn thẳng (đường nhìn không cắt góc vách), đứng gần hơn để không kẹt sau cột ván */
        const L = (s.type === 'close' ? 1.7 : 2.4), bend = sg => { let m = 0; const z0 = zc(fp.x), z1 = zc(fp.x + sg * L); for (let u = .1; u < 1; u += .1) m = Math.max(m, Math.abs(zc(fp.x + sg * L * u) - (z0 + (z1 - z0) * u))); return m; };
        const bend2 = (sg, LL) => { let m = 0; const z0 = zc(fp.x), z1 = zc(fp.x + sg * LL); for (let u = .1; u < 1; u += .1) m = Math.max(m, Math.abs(zc(fp.x + sg * LL * u) - (z0 + (z1 - z0) * u))); return m; };
        let sg = bend(1) <= bend(-1) ? 1 : -1, LL = L; while (LL > 1.05 && bend2(sg, LL) > .3) LL -= .15;   /* đoạn hào thẳng ngắn: đứng gần lại cho tới khi đường nhìn không cắt vách */
        if (bend2(sg, LL) > .3) { sg = -sg; LL = L; while (LL > 1.05 && bend2(sg, LL) > .3) LL -= .15; }
        const cx = fp.x + sg * LL; p = new THREE.Vector3(cx, gy + (s.type === 'low' ? 1.6 * h : 1.4 * h), zc(cx)); la = new THREE.Vector3(fp.x, gy + (s.type === 'low' ? 1.0 * h : 1.2 * h), zc(fp.x)); }   /* trong hào hẹp, góc thấp ngang ngực bị người đứng trước che kín: đặt máy cao hơn đầu, nhìn dọc hào */
      else { /* cảnh rộng trong hào: đứng ở đoạn hào thẳng, lùi xa nhất có thể mà không cắt góc vách, cao ngang miệng hào nhìn chéo xuống lính (không nhìn thẳng từ trên xuống) */
        const c0 = cen.x, bendAt = (sg, L) => { let m = 0; const z0 = zc(c0), z1 = zc(c0 + sg * L); for (let u = .1; u < 1; u += .1) m = Math.max(m, Math.abs(zc(c0 + sg * L * u) - (z0 + (z1 - z0) * u))); return m; };
        let best = null; for (const L of [5, 4.2, 3.5, 2.8, 2.2]) { for (const sg of [1, -1]) if (!best && bendAt(sg, L) < .3) best = [sg, L]; if (best) break; }
        if (best) { const cx = c0 + best[0] * best[1] * k + pan * .3; p = new THREE.Vector3(cx, gy + 1.95, zc(cx)); la = new THREE.Vector3(c0, gy + .9, zc(c0)); }
        else { /* không có đoạn hào thẳng đủ dài (gần góc chữ chi): đứng trên bờ sau, chéo một chút, nhìn xuống lòng hào */ const bx = c0 + 1.6 + pan * .3, bz = zc(c0) + 2.6; p = new THREE.Vector3(bx, H0(bx, bz) + 1.65, bz); la = new THREE.Vector3(c0, gy + .7, zc(c0)); } }   /* cảnh rộng: đứng trên bờ sau nhìn xuống lòng hào (hào chữ chi, nhìn dọc bị vách che) */
    } else if (Math.abs(gy) > .05) { p.y += gy; la.y += gy; }
    if (s.type === 'veh' && this.battle) { /* nhìn theo xe/máy bay/tàu: chọn chiếc gần giữa khung nhất, máy quay thấp cạnh người lính */
      const vs = this.battle.vs.filter(v => v.g && v.g.visible !== false && (v.plane ? Math.abs(v.g.position.x) < 70 : Math.abs(v.g.position.x - fp.x) < 90));
      const tg = vs.sort((a, b) => Math.abs(a.g.position.x - fp.x) - Math.abs(b.g.position.x - fp.x))[0];
      if (tg) { const tp = tg.g.position, d = tp.clone().sub(fp).setY(0).normalize(), sd = new THREE.Vector3(-d.z, 0, d.x); p = fp.clone().addScaledVector(d, -3.2).addScaledVector(sd, 1.4); p.y = gy + (tg.plane ? .9 : 1.7); la = tp.clone(); if (!tg.plane) la.y = Math.max(gy + 1, tp.y + 1.5); } }
    if (s.type === 'track' && f && !inTr) { // bám theo người đang chạy: đứng ngang hướng chạy, lùi trước mặt một chút
      const v = f.root.getWorldDirection(new THREE.Vector3()).setY(0).normalize(), sd = new THREE.Vector3(v.z, 0, -v.x); if (sd.z < 0) sd.negate();
      p = fp.clone().addScaledVector(sd, 4.2).addScaledVector(v, 1.6); p.y = gy + 1.35; la = fp.clone().addScaledVector(v, 1.2); la.y = gy + 1.0; }
    /* quay như phim, không như máy quay game bám đuôi:
       - mỗi cú máy cắt dứt khoát (không trôi từ cú này sang cú kia), máy đặt chỗ cố định rồi chỉ di chuyển chậm theo kiểu máy (đẩy vào, trượt ngang, nâng cần), người quay lia theo người được quay hơi trễ
       - ống kính theo cỡ cảnh: cận dùng ống dài (hậu cảnh nén, mờ), toàn cảnh dùng ống rộng hơn; máy lùi xa tương ứng để giữ cỡ người trong khung
       - bố cục một phần ba: người được quay lệch sang một bên, chừa khoảng trống phía họ nhìn / chạy tới */
    const FOV = { table: 40, wide: 40, high: 36, medium: 30, close: 22, over: 27, low: 32, veh: 34, track: 30 }, fixCam = Array.isArray(sc.cam?.fix);
    let aerial = null;
    if (this.autoFilm && sc.place === 'sky' && !fixCam && this.battle) {
      // Give aircraft coverage its own lens and composition, independent of ground shots.
      const inFrame = v => v?.plane && !v.wait && !v.dead && v.g?.visible !== false && v.g?.position;
      if (this._airViewScene !== this.sceneIx || !inFrame(this._airViewSubject)) {
        this._airViewScene = this.sceneIx;
        this._airViewSubject = (this.battle.vs || []).filter(inFrame).sort((a,b) => a.g.position.lengthSq()-b.g.position.lengthSq())[0];
        this._airCameraSide = null;
        this._airCameraLift = null;
      }
      aerial = inFrame(this._airViewSubject) ? this._airViewSubject : null;
    }
    const fov = aerial ? 34 : inTr || fixCam ? 38 : (FOV[s.type] || 38);
    if (fov !== 38) { const kd = Math.tan(19 * Math.PI / 180) / Math.tan(fov / 2 * Math.PI / 180); p = la.clone().add(p.clone().sub(la).multiplyScalar(kd)); if (this.env && this.env.hgt) { const g2 = this.env.hgt(p.x, p.z); if (p.y < g2 + .35) p.y = g2 + .35; } }
    if (this.cam.fov !== fov) { this.cam.fov = fov; this.cam.updateProjectionMatrix(); }
    const thirds = f && ['close', 'medium', 'low', 'track'].includes(s.type) && !inTr;
    if (thirds) { const dv = la.clone().sub(p).setY(0), dist = Math.max(.5, dv.length()); dv.normalize(); const right = new THREE.Vector3(-dv.z, 0, dv.x), face = f.root.getWorldDirection(new THREE.Vector3()).setY(0);
      const sg = face.lengthSq() > 1e-4 ? Math.sign(face.normalize().dot(right)) || 1 : ((this._shotIx | 0) % 2 ? 1 : -1), hf = Math.atan(Math.tan(fov / 2 * Math.PI / 180) * (this.cam.aspect || 1.78)); la = la.clone().addScaledVector(right, sg * dist * Math.tan(hf) / 3.2); }
    const si = plan.indexOf(s);
    if (fixCam) this.rig = null;
    else if (this._shotIx !== si || !this.rig || this.rig.sc !== this.sceneIx) { /* cắt sang cú mới: đặt máy, chọn kiểu chuyển động máy cho cả cú */
      const dur = Math.max(.1, this.sc.t1 - this.sc.t0), nx = plan[si + 1], len = Math.max(.8, ((nx ? nx.p : 100) - s.p) / 100 * dur), d0 = la.clone().sub(p), dist = d0.length(), fw = d0.clone().setY(0).normalize(), sd = new THREE.Vector3(-fw.z, 0, fw.x), R2 = rng(si * 31 + (this.sceneIx | 0) * 7 + 3);
      /* kiểu chuyển động máy cho cú này: chọn theo cỡ cảnh, không lặp kiểu của cú ngay trước; kịch bản (shotPlan) có thể gọi tên kiểu bằng s.move */
      const MOVES = { wide: ['pull', 'truck', 'crane', 'drone'], high: ['drone', 'crane', 'orbit'], medium: ['push', 'orbit', 'truck', 'handheld'], close: ['push', 'orbit'], low: ['crane', 'push', 'orbit'], over: ['truck', 'push'], veh: ['under', 'truck', 'orbit'], track: ['track'] };
      let opts = s.move ? [s.move] : (MOVES[s.type] || ['push']).slice(); if (inTr) opts = ['push', 'handheld']; if (s.type === 'pair') opts = ['hold']; else if (follow && s.type !== 'wide') opts = opts.filter(m => m !== 'drone' && m !== 'crane');
      if (opts.includes('under')) { const tank = this.battle && this.battle.vs.some(v => v.g && !v.plane && /tank/.test(v.kind || v.type || 'tank')); if (!tank) opts = opts.filter(m => m !== 'under'); }
      if (!this.isWar || /quiet/.test(sc.war?.battle || '')) opts = opts.filter(m => m !== 'handheld' && m !== 'drone') ; if (!opts.length) opts = ['push'];
      const pool = opts.filter(m => m !== this._lastMove), move = (pool.length ? pool : opts)[Math.floor(R2() * (pool.length ? pool : opts).length)]; this._lastMove = move;
      const sgn = R2() < .5 ? -1 : 1, mv = new THREE.Vector3(); let p0 = p.clone(), ang = 0;
      if (move === 'push') mv.addScaledVector(fw, dist * .2);   /* đẩy máy vào mặt / vào người */
      else if (move === 'pull') { p0 = la.clone().add(p.clone().sub(la).multiplyScalar(.5)); mv.copy(p).sub(p0); mv.y += 1.2; }   /* bắt đầu sát rồi kéo lùi, nâng lên: lộ dần cả chiến trường */
      else if (move === 'truck') mv.addScaledVector(sd, sgn * Math.min(3.2, dist * .3));   /* trượt ngang trên ray */
      else if (move === 'crane') { p0.y = Math.max(p.y - .7, gy + .5); mv.y = 3.2 + dist * .1; }   /* cần cẩu nâng lên, máy vẫn nhìn người: chúc dần xuống */
      else if (move === 'drone') { p0 = la.clone().add(p.clone().sub(la).multiplyScalar(1.7)); p0.y = gy + 11; mv.addScaledVector(fw, Math.min(12, dist * .9)); mv.y = -3; }   /* bay cao qua phòng tuyến, sông: tiến tới và hạ dần */
      else if (move === 'orbit') ang = sgn * (s.type === 'close' ? .35 : .6);   /* xoay quanh khoảnh khắc chính */
      else if (move === 'under') { p0.y = gy + .22; p0.addScaledVector(fw, dist * .25); }   /* sát đất nhìn ngược lên xe tăng */
      this.rig = { sc: this.sceneIx, t0: this.T, len, p0, mv, ang, move, laC: la.clone(), la: la.clone(), track: s.type === 'track' && !inTr, whipAt: -1, whip: null, type: s.type };
      this._shotIx = si; this.camState = null; }
    if (this.rig) { const r = this.rig, u2 = Math.min(1, (this.T - r.t0) / r.len), e = u2 * u2 * (3 - 2 * u2);
      if (r.track) { r.p0.lerp(p, 1 - Math.exp(-dt * 2.2)); p = r.p0.clone(); }   /* máy chạy song song người đang chạy (như xe ray), mượt, không giật theo từng bước */
      else if (r.ang) { const v = r.p0.clone().sub(r.laC); v.applyAxisAngle(new THREE.Vector3(0, 1, 0), r.ang * e); p = r.laC.clone().add(v); }
      else p = r.p0.clone().addScaledVector(r.mv, e);
      if (r.move === 'under' && la.y < gy + .8) la.y = gy + .8;
      /* lia nhanh về tiếng nổ lớn (whip pan): chỉ ở cảnh rộng/vừa, mỗi cú một lần */
      if (!lockStoryCamera && !r.whip && ['wide', 'high', 'medium', 'over', 'low'].includes(r.type) && this.blasts) for (const b of this.blasts) if (b.t > r.t0 + .3 && b.t <= this.T && b.t > this.T - .2 && b.g > .7 && Math.hypot(b.x - p.x, b.z - p.z) < 70) { r.whip = { t: this.T, to: new THREE.Vector3(b.x, Math.max(gy + 1, b.y + 1.5), b.z) }; break; }
      if (r.whip) { const k2 = this.T - r.whip.t; la = la.clone().lerp(r.whip.to, Math.min(1, k2 / .25) * (k2 < 1.4 ? 1 : Math.max(0, 1 - (k2 - 1.4) / .8))); r.la.lerp(la, 1 - Math.exp(-dt * 16)); }
      else r.la.lerp(la, 1 - Math.exp(-dt * (r.track ? 3 : r.move === 'handheld' ? 2.6 : 1.8)));
      la = r.la.clone(); this.handheld = r.move === 'handheld'; }
    // máy quay cầm tay: luôn hơi trôi; giữa trận rung mạnh hơn, giật khi có tiếng nổ gần
    { const T = this.T, war = this.isWar && this.battle && !/quiet/.test(sc.war?.battle || ''), tight = ['close', 'medium', 'over', 'track', 'low'].includes(s.type);
      let kick = 0; for (const e of (window.__ev || [])) if (e.t <= T && e.t > T - .6 && /boom|explo|shell|tank|cannon|bomb/.test(e.kind || '')) kick = Math.max(kick, (e.gain || .5) * (1 - (T - e.t) / .6));
      const amp = ((tight ? .012 : .008) + (war ? (tight ? .03 : .02) : 0)) * (this.handheld ? 2.4 : 1) + Math.min(.12, kick * .08), n = (a, b) => Math.sin(T * a + b) * .6 + Math.sin(T * a * 2.3 + b * 1.7) * .3 + Math.sin(T * a * 5.1 + b * .3) * .1 * (war ? 2 : 1);
      this.shake = new THREE.Vector3(n(1.3, 1) * amp, n(1.7, 2) * amp * .8, n(1.1, 3) * amp * .5); this.dof = tight; }
    { const bt = this.battle, hn = bt && bt.hint; // lời kể nhắc tới đâu thì máy quay nghiêng/xoay về đó (cảnh rộng/cao)
      if (!lockStoryCamera && hn && bt.t < hn.until && !TR && !['close', 'medium', 'low', 'veh'].includes(s.type)) {   /* trong chiến hào không quay về phía tiếng nổ xa: sẽ nhìn thẳng vào vách đất */ const hp = hn.obj ? hn.obj.position : hn.p; la = la.clone().lerp(new THREE.Vector3(hp.x, Math.max(1.1, hp.y * .55), hp.z), .6); if (!this.rig) { p = p.clone(); p.x += (hp.x - p.x) * .3; } } }
    if (aerial) {
      la = aerial.g.position.clone();
      const trees = this.env?.canopyBounds || [];
      if (!this._airCameraSide) {
        const choices = [[10,6.5,18],[-10,6.5,18],[14,6.5,-12],[-14,6.5,-12]];
        const cost = (a, i) => foliageLift(la, la.clone().add(new THREE.Vector3(...a)), trees) + i * .6;
        const best = choices.map((v,i) => [v,cost(v,i)]).sort((a,b) => a[1]-b[1])[0][0];
        this._airCameraSide = new THREE.Vector3(...best);
      }
      p = la.clone().add(this._airCameraSide);
      const dy = foliageLift(la, p, trees);
      this._airCameraLift = Math.max(dy, (this._airCameraLift ?? 0) - Math.max(0, dt) * 1.8);
      p.y += this._airCameraLift;
    }
    /* không để máy quay chui vào người khác (đầu, vai, tờ giấy đang cầm): người nào đứng chắn ngay trước ống kính thì máy quay né sang bên */
    for (let it = 0; it < 2 && s.type !== 'high'; it++) { const dv = la.clone().sub(p), L = dv.length(); if (L < .01) break; dv.multiplyScalar(1 / L); let hit = null;
      for (const a of this.actors) { if (a === f || !a.root) continue; const ap = a.root.position, top = ap.y + 1.85 * (a.hs || 1);
        for (let d = 0; d <= Math.min(.9, L - .6); d += .15) { const q = p.clone().addScaledVector(dv, d); if (q.y > ap.y - .1 && q.y < top + .15 && Math.hypot(q.x - ap.x, q.z - ap.z) < .42) { hit = ap; break; } } if (hit) break; }
      if (!hit) break; if (TR) { /* trong chiến hào không né ngang (đâm vào vách đất): tiến qua người chắn, lại gần người được quay */ const hd = (hit.x - p.x) * dv.x + (hit.z - p.z) * dv.z; if (L - hd - .6 > 1.1) p = p.clone().addScaledVector(dv, hd + .6); else p = p.clone().setY(p.y + .45); continue; }
      const sd = new THREE.Vector3(-dv.z, 0, dv.x), sg = (hit.x - p.x) * sd.x + (hit.z - p.z) * sd.z > 0 ? -1 : 1; p = p.clone().addScaledVector(sd, sg * .75); }
    /* lưới an toàn cho mọi kiểu cảnh: máy quay không bao giờ nằm trong thân người (kể cả người được quay): lùi ra sau theo hướng nhìn tới khi cách ít nhất 0,6 m */
    const boneW = (a, nm) => { a._bn = a._bn || {}; if (a._bn[nm] === undefined) { let b = null; a.root.traverse(q => { if (!b && q.isBone && q.name.endsWith(nm)) b = q; }); a._bn[nm] = b; } const b = a._bn[nm]; return b ? b.getWorldPosition(new THREE.Vector3()) : null; };
    for (let it = 0; it < 6; it++) { let inside = null; for (const a of this.actors) { if (!a.root) continue; const ap = a.root.position;
        if (p.y > ap.y - .1 && p.y < ap.y + 1.95 * (a.hs || 1) && Math.hypot(p.x - ap.x, p.z - ap.z) < .6) { inside = ap; break; }
        for (const nm of ['Spine2', 'Head', 'Hips']) { const q = boneW(a, nm); if (q && q.distanceTo(p) < (nm === 'Head' ? .85 : .75)) { inside = q; break; } } if (inside) break; }   /* người đang cúi / nghiêng: thân lệch khỏi gốc, xét cả ngực, đầu, hông */
      if (!inside) break;
      const away = new THREE.Vector3(p.x - inside.x, 0, p.z - inside.z); if (away.lengthSq() < 1e-4) away.set(p.x - la.x, 0, p.z - la.z); if (away.lengthSq() < 1e-4) away.set(0, 0, 1); away.normalize(); p = p.clone().addScaledVector(away, .35); }
    /* máy quay không bao giờ chui xuống đất (đồi, bờ hố, vách hào) và không nhìn thẳng đứng (hình lộn ngược) */
    if (this.env && this.env.hgt) { const gh = this.env.hgt(p.x, p.z); if (p.y < gh + .35) { p = p.clone(); p.y = gh + .35; } }
    if (Math.hypot(la.x - p.x, la.z - p.z) < .5) { la = la.clone(); const dd = new THREE.Vector3(la.x - p.x, 0, la.z - p.z); if (dd.lengthSq() < 1e-4) dd.set(0, 0, -1); dd.normalize(); la.x = p.x + dd.x * .5; la.z = p.z + dd.z * .5; }
    if (this._shotDbg !== s) { this._shotDbg = s; console.log('SHOT ' + JSON.stringify({ sc: this.sceneIx, T: +this.T.toFixed(2), p: s.p, type: s.type, focus: s.focus, cam: [p.x, p.y, p.z].map(v => +v.toFixed(2)), la: [la.x, la.y, la.z].map(v => +v.toFixed(2)), fp: f ? [f.pos.x, f.pos.z].map(v => +v.toFixed(2)) : null, inTr: !!inTr })); }
    if (Array.isArray(sc.cam?.fix) && sc.cam.fix.length === 6) { p.set(sc.cam.fix[0], sc.cam.fix[1], sc.cam.fix[2]); la.set(sc.cam.fix[3], sc.cam.fix[4], sc.cam.fix[5]); this.camState = null; }   /* máy quay cố định (dùng cho ảnh kiểm tra / bìa) */
    if (!this.camState || this.rig) this.camState = { p: p.clone(), la: la.clone() }; else { const a = 1 - Math.exp(-dt * 3.2); this.camState.p.lerp(p, a); this.camState.la.lerp(la, a); }   /* có cú máy đặt sẵn thì không trôi thêm: chuyển động máy đã mượt, cắt cú là cắt hẳn */
    this.cam.position.copy(this.camState.p).add(this.shake || new THREE.Vector3()); this.cam.lookAt(this.camState.la.clone().addScaledVector(this.shake || new THREE.Vector3(), .6));
    if (this.lifePlan) lifeCamera(this);
  }
}


const HOLD_RIFLE = /(^|_)(rifle|aim|fire)|^run_|crouch|crawl|prone|creep|roll|kneel|reload|grenade|hit_dirt|duck|get_up|plant/;
const GRIP_R = new THREE.Vector3(0, -.031, -.069), GRIP_L = new THREE.Vector3(0, .33, -.019); const GRIP_L2 = new THREE.Vector3(0, .21, -.03);   /* tay trái đỡ ốp lót tay gần hơn, cánh tay không duỗi thẳng */
/* cách cầm súng theo dáng: ngắm/bắn thì tì vai, đứng/đi thì thủ súng thấp, chạy thì xách chéo ngực; các dáng khác giữ cách cũ */
function rifleHold(p) { if (/^(aim_rifle|fire_rifle|kneel_fire|run_fire|prone_fire|prone_aim)$/.test(p)) return 'aim'; if (/^(hold_rifle|walk_rifle|walk_carry|kneel|crouch)$/.test(p)) return 'ready'; if (/^(run_rifle|run_plain|run|crouch_run|creep)$/.test(p)) return 'port'; return null; }
/* ngóc đầu khi nằm: ngửa cổ và đầu quanh trục vai (trái người lính), tổng góc ang; cổ gánh 60% */
const PRONE_LIFT = 1.0;
function liftHead(neck, head, leftW, ang) { const rot = (b, f) => { if (!b) return; const q = new THREE.Quaternion().setFromAxisAngle(leftW, -ang * f), w = b.getWorldQuaternion(new THREE.Quaternion()), pw = b.parent.getWorldQuaternion(new THREE.Quaternion()); b.quaternion.copy(pw.invert().multiply(q.multiply(w))); b.updateWorldMatrix(false, true); };
  rot(neck, .6); rot(head, .4); }
/* IK hai đoạn cho tay: vai cố định, khuỷu ra theo hướng pole, bàn tay tới đích (toạ độ thế giới) */
function armIK(arm, fore, hand, target, pole) { if (!arm || !fore || !hand) return; arm.updateWorldMatrix(true, true);
  const S = arm.getWorldPosition(new THREE.Vector3()), E = fore.getWorldPosition(new THREE.Vector3()), Hn = hand.getWorldPosition(new THREE.Vector3()), la = S.distanceTo(E), lb = E.distanceTo(Hn);
  const st = target.clone().sub(S); let c = st.length(); if (c < 1e-4) return; const dir = st.clone().divideScalar(c); c = Math.min(c, (la + lb) * .999); const tg = S.clone().addScaledVector(dir, c);
  const x = (la * la - lb * lb + c * c) / (2 * c), h = Math.sqrt(Math.max(0, la * la - x * x)), pp = pole.clone().addScaledVector(dir, -pole.dot(dir)); if (pp.lengthSq() < 1e-8) pp.set(0, -1, 0); pp.normalize();
  const elbow = S.clone().addScaledVector(dir, x).addScaledVector(pp, h);
  const turn = (b, child, to) => { const a0 = b.getWorldPosition(new THREE.Vector3()), from = child.getWorldPosition(new THREE.Vector3()).sub(a0).normalize(), want = to.clone().sub(a0).normalize(); if (from.lengthSq() < 1e-8 || want.lengthSq() < 1e-8) return;
    const q = new THREE.Quaternion().setFromUnitVectors(from, want), w = b.getWorldQuaternion(new THREE.Quaternion()), pw = b.parent.getWorldQuaternion(new THREE.Quaternion()); b.quaternion.copy(pw.invert().multiply(q.multiply(w))); b.updateWorldMatrix(false, true); };
  turn(arm, fore, elbow); turn(fore, hand, tg); }
function wchoice(R, rows) { let t = rows.reduce((a, r) => a + r[r.length - 1], 0), x = R() * t; for (const r of rows) { x -= r[r.length - 1]; if (x <= 0) return r; } return rows[rows.length - 1]; }
const jit = (h, R, a = .07) => { const c = hex(h); c.offsetHSL(0, (R() - .5) * a, (R() - .5) * a); return c; };

function pickKit(S, row, era, side, R) {
  const base = ((S.kits.KITS[side?.id] || {})[era]) || S.kits.DEFAULT, role = row.role;
  let head = wchoice(R, base.heads), gun = wchoice(R, base.guns)[0], pack = wchoice(R, base.packs)[0], style = head[0];
  if (/panzerschreck|bazooka|rpg/.test(gun) && !/^[cv]\d/.test(String(row.id || ''))) gun = base.guns[0][0];   /* súng phóng rocket chỉ cho lính trong đám đông trận đánh; nhân vật chính mang súng trường (khỏi ống đen dài chắn khung hình ở trại, phòng họp) */
  if (role === 'officer') { style = 'peaked'; pack = 'none'; gun = era === 'ww2' ? ['carbine', 'smg_stick', 'smg_side'][R() * 3 | 0] : (side?.id === 'vn' ? 'ak' : 'm16'); head = ['peaked', base.pack]; }
  if (role === 'medic') { pack = 'medic'; gun = era === 'ww2' ? 'carbine' : (side?.id === 'vn' ? 'ak' : 'm16'); }
  return { head: style, headCol: head[1] || base.pack, gun, pack, web: base.web, packCol: base.pack, straps: role === 'medic' ? 'h' : base.straps, legs: base.legs, role };
}

function makeNade(S) { const pts = []; const prof = [[0, 0], [.018, 0], [.03, .012], [.034, .035], [.032, .058], [.024, .078], [.012, .088], [.011, .098], [0, .1]]; for (const [r, y] of prof) pts.push(new THREE.Vector2(r, y)); const g = new THREE.LatheGeometry(pts, 14); g.computeVertexNormals(); const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: 0x4a5236, roughness: .55, metalness: .25 })); const lev = new THREE.Mesh(new THREE.BoxGeometry(.008, .07, .012), new THREE.MeshStandardMaterial({ color: 0x6a6a60, roughness: .5, metalness: .6 })); lev.position.set(.036, .06, 0); const gr = new THREE.Group(); gr.add(m, lev); gr.traverse(q => { if (q.isMesh) { q.castShadow = true; q.frustumCulled = false; } }); return gr; }
const PRE_GUN = /ancient|medieval|classic|bronze|iron|fiction/;
const SPEAR_POSE = { hold_rifle: 'hold_spear', stand: 'hold_spear', aim_rifle: 'hold_spear', fire_rifle: 'hold_spear', kneel_fire: 'hold_spear', walk_rifle: 'walk_spear', walk: 'walk_spear', run_rifle: 'run_spear', run_fire: 'run_spear', run_plain: 'run_spear', crouch_run: 'run_spear' };
// Giáo và khiên dựng bằng hình khối có bo tròn, đặt theo tọa độ tư thế T gốc rồi gắn vào xương (như trang thử main.js)
function ancientArms(m, side, R) {
  const out = [], bone = re => { let b = null; m.traverse(o => { if (!b && o.isBone && re.test(o.name)) b = o; }); return b; };
  m.updateMatrixWorld(true); const inv = new THREE.Matrix4().copy(m.matrixWorld).invert();
  const wpos = b => new THREE.Vector3().setFromMatrixPosition(new THREE.Matrix4().multiplyMatrices(inv, b.matrixWorld));
  const putW = (b, obj, p, r = [0, 0, 0]) => { const bm = new THREE.Matrix4().multiplyMatrices(inv, b.matrixWorld), want = new THREE.Matrix4().compose(p, new THREE.Quaternion().setFromEuler(new THREE.Euler(...r)), new THREE.Vector3(1, 1, 1));
    new THREE.Matrix4().multiplyMatrices(bm.clone().invert(), want).decompose(obj.position, obj.quaternion, obj.scale); obj.traverse(q => { if (q.isMesh) { q.castShadow = true; q.frustumCulled = false; } }); b.add(obj); out.push(obj); };
  const mat = (c, r = .7, mt = 0) => new THREE.MeshStandardMaterial({ color: c, roughness: r, metalness: mt });
  const rh = bone(/RightHand$/), lf = bone(/LeftForeArm$/), lh = bone(/LeftHand$/);
  const uni = (side && side.uniform) || ['7a3a2a', '5a4636', 'a08a5a'], face = new THREE.Color('#' + String(side?.banner || uni[0]).replace('#', '')).offsetHSL((R() - .5) * .02, 0, (R() - .5) * .06), bronze = 0xa2793c;
  if (rh) { const g = new THREE.Group(), wood = mat(new THREE.Color(0x6b4a2a).offsetHSL(0, 0, (R() - .5) * .05).getHex(), .82);
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(.017, .021, 2.5, 8), wood); shaft.position.y = .35;
    const tip = new THREE.Mesh(new THREE.CylinderGeometry(0, .032, .3, 4), mat(0xb4b2a8, .35, .85)); tip.scale.z = .35; tip.position.y = 1.75;
    const butt = new THREE.Mesh(new THREE.CylinderGeometry(.022, .012, .12, 6), mat(bronze, .45, .7)); butt.position.y = -.96; g.add(shaft, tip, butt);
    { const ws = new THREE.Vector3(); rh.getWorldScale(ws); g.rotation.set(0, 0, Math.PI / 2); g.scale.setScalar(1 / (ws.x || 1)); g.traverse(q => { if (q.isMesh) { q.castShadow = true; q.frustumCulled = false; } }); rh.add(g); out.push(g); }   /* trục giữa nắm tay của xương bàn tay phải: giáo dựng đứng, mũi lên, đuôi chạm gần đất khi đứng (đã thử 6 hướng) */
    g.userData.spear = true; }
  if (lf && lh) { const g = new THREE.Group(), r0 = .4 + R() * .04;
    const disc = new THREE.Mesh(new THREE.SphereGeometry(r0, 28, 10, 0, Math.PI * 2, 0, .42), mat(face, .62)); disc.rotation.x = Math.PI / 2; disc.position.z = -r0 * .9;   /* khiên tròn hơi khum (kiểu hoplon), mặt quay ra ngoài */
    const rim = new THREE.Mesh(new THREE.TorusGeometry(r0 * Math.sin(.42), .022, 8, 32), mat(bronze, .45, .7)); rim.position.z = r0 * (Math.cos(.42) - .9);
    g.add(disc, rim); const p = wpos(lf).add(wpos(lh)).multiplyScalar(.5); p.z += .1; putW(lf, g, p); g.userData.shield = true; }
  return out;
}
function gearFor(S, m, row, era, war, keys, side, R, kit) {
  const out = []; if (!war || !kit) return { out, kit: null };
  const colors = { hat: jit(kit.headCol || kit.packCol, R, .06), web: jit(kit.web, R, .05), pouch: jit(kit.packCol, R, .06), canteen: jit(kit.packCol, R, .08), pack: jit(kit.packCol, R, .08), packroll: jit(kit.packCol, R, .1), legs: jit(kit.packCol, R, .07), hatband: hex('3A2E22'), fitting: hex('5A5648') };
  if (kit.pack === 'medic') { colors.pack = hex('D8D4C4'); colors.packroll = hex('C0301F'); }
  const bones = {}; m.traverse(o => { if (o.isBone) bones[o.name] = o; });
  const add = (name) => { const src = S.gear.scene.getObjectByName(name); if (!src) return; const bn = src.parent?.name; const bone = bones[bn]; if (!bone) return;
    const c = src.clone(true); c.traverse(q => { if (q.isMesh) { q.castShadow = true; q.frustumCulled = false; const mm = Array.isArray(q.material) ? q.material : [q.material]; q.material = mm.map(x => { x = x.clone(); const nm = x.name.replace(/\.\d+$/, '').replace(/^g_/, ''); if (colors[nm]) x.color = colors[nm].clone(); x.transparent = false; x.metalness = nm === 'fitting' ? .7 : 0; x.roughness = Math.max(.5, x.roughness); x.envMapIntensity = 1.5; return x; }); if (Array.isArray(q.material) && q.material.length === 1) q.material = q.material[0]; } });
    bone.add(c); out.push(c);
    if (name === 'G_hat_stahl') { const ws = new THREE.Vector3(); bone.getWorldScale(ws); c.position.y += .014 / (ws.y || 1); }   /* mũ sắt Đức: nhích lên 1,4 cm theo trục đầu, vành mũ không che mắt khi cúi */ };
  if (kit.head !== 'm1') { add('G_hat_' + kit.head); }
  add('G_belt_' + (row.role === 'officer' ? 'officer' : 'soldier'));
  if (!/ancient|medieval|classic|bronze|iron/.test(String(era || '')) && row.role !== 'medic') { const belt = out[out.length - 1]; let mesh = null; belt && belt.traverse(q => { if (q.isMesh && !mesh) mesh = q; });
    if (mesh) { mesh.geometry.computeBoundingBox(); const bb = mesh.geometry.boundingBox, ex = bb.max.x - bb.min.x, ez = bb.max.z - bb.min.z, ey = bb.max.y - bb.min.y, dim = [ex, ey, ez].sort((a, b) => a - b); const k = dim[2] / .38;
      for (const [sx, dz] of [[-1, .02], [-1, -.03], [1, .03]]) { const n = makeNade(S); n.scale.setScalar(k); n.position.set((sx > 0 ? bb.max.x : bb.min.x) + sx * .035 * k, (bb.min.y + bb.max.y) / 2 + .07 * k, (bb.min.z + bb.max.z) / 2 + dz * k * 1.6); mesh.add(n); } } }
  { const hand = bones['mixamorig:RightHand']; if (hand && war) { const ws = new THREE.Vector3(); hand.getWorldScale(ws); const n = makeNade(S); n.scale.setScalar(1 / (ws.x || 1)); n.position.set(0, .06 / (ws.x || 1), 0); n.visible = false; hand.add(n); out.push(n); out.nade = n; } }
  if (row.role === 'officer') add('G_chest_officer'); else if (kit.straps && row.role !== 'medic') add('G_straps_' + kit.straps);
  if (kit.pack && kit.pack !== 'none') add('G_pack_' + kit.pack);
  if (kit.legs) { add(`G_legs_${kit.legs}_Right`); add(`G_legs_${kit.legs}_Left`); }
  // súng
  const gs = S.guns.scene.getObjectByName('GUN_' + kit.gun) || S.guns.scene.getObjectByName('GUN_bolt');
  if (gs) { const w = new THREE.Group(), g2 = gs.clone(true); g2.position.set(0, 0, 0); g2.quaternion.identity(); g2.scale.set(1, 1, 1); g2.traverse(q => { if (q.isMesh) { q.castShadow = true; q.frustumCulled = false; q.material = q.material.clone(); q.material.roughness = Math.max(.35, q.material.roughness); } }); w.add(g2); w.userData.rifle = true; w.userData.butt = new THREE.Box3().setFromObject(g2).min.y; m.parent.add(w); out.push(w); }
  return { out, kit };
}
// ---- địa điểm: bố cục chung cho từng loại (chưa đủ mọi địa điểm của Muse)
function makeHut(S, x, z, ry = 0, sz = 1) { const y0 = Math.max(-.2, S.env && S.env.hgt ? S.env.hgt(x, z) : 0), g = new THREE.Group(); g.position.set(x, y0, z); g.rotation.y = ry; g.scale.setScalar(sz); const Wd = 4.4, Dp = 3.3, Hw = 1.95, rr = rng(Math.round(x * 17 + z * 5) + 9), M4 = new THREE.Matrix4(), Q = new THREE.Quaternion(), P = new THREE.Vector3(), Sv = new THREE.Vector3(1, 1, 1), up = new THREE.Vector3(0, 1, 0);
    const col = (h, s2, l) => new THREE.Color().setHSL(h, s2, l);
    const base = new THREE.Mesh(new THREE.BoxGeometry(Wd + .5, .22, Dp + .5), new THREE.MeshStandardMaterial({ color: 0x6b5238, roughness: 1 })); base.position.y = .1; base.receiveShadow = true; g.add(base);
    // vách phên tre đan: các nan dọc + thanh ngang
    const slatGeo = new THREE.BoxGeometry(.065, Hw, .04), slats = []; const opening = (wall, u) => (wall === 0 && Math.abs(u) < .5) || (wall === 2 && Math.abs(u - .6) < .45);
    for (let w = 0; w < 4; w++) { const len = w % 2 ? Dp : Wd, n = Math.round(len / .072); for (let i = 0; i < n; i++) { const u = -len / 2 + (i + .5) * len / n; if (opening(w, u)) continue; slats.push([w, u]); } }
    const sm = new THREE.InstancedMesh(slatGeo, new THREE.MeshStandardMaterial({ roughness: .9 }), slats.length); slats.forEach(([w, u], i) => { const hz = w % 2 ? Wd / 2 : Dp / 2; if (w === 0) P.set(u, .22 + Hw / 2, Dp / 2); else if (w === 1) P.set(Wd / 2, .22 + Hw / 2, u); else if (w === 2) P.set(u, .22 + Hw / 2, -Dp / 2); else P.set(-Wd / 2, .22 + Hw / 2, u); Q.setFromAxisAngle(up, w % 2 ? Math.PI / 2 : 0); Sv.set(1, .96 + rr() * .08, 1); sm.setMatrixAt(i, M4.compose(P, Q, Sv)); sm.setColorAt(i, col(.095 + rr() * .02, .38, .30 + rr() * .2)); }); sm.castShadow = sm.receiveShadow = true; g.add(sm);
    const bam = new THREE.MeshStandardMaterial({ color: 0x8c7a3e, roughness: .8 }), post = new THREE.MeshStandardMaterial({ color: 0x4b3a22, roughness: .95 });
    for (const [px, pz] of [[-1, -1], [1, -1], [-1, 1], [1, 1], [0, 1], [0, -1]]) { const p = new THREE.Mesh(new THREE.CylinderGeometry(.075, .09, Hw + .5, 8), post); p.position.set(px * Wd / 2, .22 + (Hw + .5) / 2, pz * Dp / 2); p.castShadow = true; g.add(p); }
    for (const yy of [.5, 1.2, Hw + .18]) for (const sgn of [-1, 1]) { const rl = new THREE.Mesh(new THREE.CylinderGeometry(.035, .035, Wd + .1, 6), bam); rl.rotation.z = Math.PI / 2; rl.position.set(0, .22 + yy, sgn * (Dp / 2 + .04)); g.add(rl); const rl2 = new THREE.Mesh(new THREE.CylinderGeometry(.035, .035, Dp + .1, 6), bam); rl2.rotation.x = Math.PI / 2; rl2.position.set(sgn * (Wd / 2 + .04), .22 + yy, 0); g.add(rl2); }
    const dark = new THREE.Mesh(new THREE.BoxGeometry(1.0, Hw - .15, .08), new THREE.MeshBasicMaterial({ color: 0x0a0806 })); dark.position.set(0, .22 + (Hw - .15) / 2, Dp / 2 - .05); g.add(dark);
    const mat2 = new THREE.Mesh(new THREE.PlaneGeometry(1.2, .8), new THREE.MeshStandardMaterial({ color: 0x9c8450, roughness: 1 })); mat2.rotation.x = -Math.PI / 2; mat2.position.set(0, .235, Dp / 2 + .45); g.add(mat2);
    // mái tranh nhiều lớp
    const ridge = Hw + .22 + 1.45, eaveY = Hw + .22 - .05, half = Dp / 2 + .75, Ls = Math.hypot(half, ridge - eaveY), dn = [new THREE.Vector3(0, -(ridge - eaveY) / Ls, half / Ls), new THREE.Vector3(0, -(ridge - eaveY) / Ls, -half / Ls)];
    const under = new THREE.MeshStandardMaterial({ color: 0x4f4126, roughness: 1 }); for (const sd of [1, -1]) { const ul = new THREE.Mesh(new THREE.BoxGeometry(Wd + 1.3, .09, Ls), under); ul.position.set(0, (ridge + eaveY) / 2, sd * half / 2); ul.rotation.x = -sd * Math.atan2(ridge - eaveY, half) * -1; ul.rotation.x = sd * Math.atan2(ridge - eaveY, half); g.add(ul); }
    const rows = 22, cols = 86, strawGeo = new THREE.CylinderGeometry(.011, .022, .62, 5), tm = new THREE.InstancedMesh(strawGeo, new THREE.MeshStandardMaterial({ roughness: .96, color: 0xffffff }), rows * cols * 2 + 400); let n = 0;
    for (let si = 0; si < 2; si++) { const d = dn[si], sd = si ? -1 : 1; for (let r = 0; r < rows; r++) { const s0 = (r + .5) / rows * Ls; for (let c = 0; c < cols; c++) { const u = -(Wd + 1.3) / 2 + (c + rr()) / cols * (Wd + 1.3), j = (rr() - .5) * .07, y = ridge - (ridge - eaveY) * (s0 / Ls) + .05 + r * .004; P.set(u, y + j * .2, sd * (half * (s0 / Ls)) + j); Q.setFromUnitVectors(up, d.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), 0)); const jq = new THREE.Quaternion().setFromAxisAngle(d, (rr() - .5) * .5), tilt = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), (rr() - .5) * .22); Q.premultiply(jq).premultiply(tilt); Sv.set(1, .85 + rr() * .5, 1); tm.setMatrixAt(n, M4.compose(P, Q, Sv)); tm.setColorAt(n++, col(.105 + rr() * .02, .42 - r * .004, .25 + rr() * .22 - (r / rows) * .06)); } } }
    // dải thân cây gác nóc + hai đầu hồi phủ rơm
    for (let i = 0; i < 400 && n < tm.count; i++) { const u = (rr() - .5) * (Wd + 1.45), a = rr() * 6.28; P.set(u, ridge + .06 + Math.sin(a) * .1, Math.cos(a) * .16); Q.setFromEuler(new THREE.Euler(rr() * .3, 0, (rr() - .5) * .4 + Math.PI / 2 * 0)); Sv.set(1, 1.2, 1); tm.setMatrixAt(n, M4.compose(P, Q, Sv)); tm.setColorAt(n++, col(.1, .4, .18 + rr() * .1)); }
    tm.count = n; tm.castShadow = true; tm.receiveShadow = true; g.add(tm);
    const ridgeBar = new THREE.Mesh(new THREE.CylinderGeometry(.09, .09, Wd + 1.6, 8), new THREE.MeshStandardMaterial({ color: 0x5a4527, roughness: 1 })); ridgeBar.rotation.z = Math.PI / 2; ridgeBar.position.set(0, ridge + .1, 0); g.add(ridgeBar);
    for (const sx of [-1, 1]) { const tri = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshStandardMaterial({ color: 0x6b5833, roughness: 1, side: THREE.DoubleSide })); const v = new Float32Array([0, ridge, 0, 0, eaveY, half, 0, eaveY, -half]); tri.geometry.setAttribute('position', new THREE.BufferAttribute(v, 3)); tri.geometry.computeVertexNormals(); tri.position.x = sx * (Wd / 2 + .02); g.add(tri); }
    g.traverse(q => { if (q.isMesh) { q.castShadow = true; q.receiveShadow = true; } }); return g; }
// vân gỗ ván sàn (boong tàu, sàn nhà): từng tấm ván lệch màu, có vân, khe trét đen, đinh, vết ố
function plankTex(seed, base = [118, 88, 58], rep = [5, 2.5]) { const cv = document.createElement('canvas'); cv.width = cv.height = 1024; const c = cv.getContext('2d'), rr = rng(seed); c.fillStyle = '#1a140e'; c.fillRect(0, 0, 1024, 1024);
  const pw = 32; for (let y = 0; y < 1024; y += pw) { let x = -rr() * 400; while (x < 1024) { const L = 260 + rr() * 380, v = .82 + rr() * .3; c.fillStyle = `rgb(${base[0] * v | 0},${base[1] * v | 0},${base[2] * v | 0})`; c.fillRect(x + 2, y + 2, L - 4, pw - 4);
    for (let k = 0; k < 14; k++) { const yy = y + 3 + rr() * (pw - 6); c.strokeStyle = `rgba(${40 + rr() * 30 | 0},${28 + rr() * 20 | 0},16,${.12 + rr() * .18})`; c.lineWidth = .6 + rr() * 1.2; c.beginPath(); c.moveTo(x + 2, yy); for (let xx = x; xx < x + L; xx += 40) c.lineTo(xx, yy + (rr() - .5) * 2.2); c.stroke(); }
    c.fillStyle = '#16110b'; c.fillRect(x + L - 3, y, 3, pw); for (const dx of [8, L - 14]) { c.fillStyle = 'rgba(25,20,14,.8)'; c.beginPath(); c.arc(x + dx, y + pw * .3, 1.6, 0, 7); c.arc(x + dx, y + pw * .7, 1.6, 0, 7); c.fill(); } x += L; } }
  for (let k = 0; k < 70; k++) { const x = rr() * 1024, y = rr() * 1024, rd = 30 + rr() * 140, gr = c.createRadialGradient(x, y, 0, x, y, rd), dk = rr() < .5; gr.addColorStop(0, dk ? 'rgba(30,26,22,.22)' : 'rgba(200,190,170,.13)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); c.fillStyle = gr; c.fillRect(x - rd, y - rd, rd * 2, rd * 2); }
  const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep[0], rep[1]); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; }
// tường vữa cũ: loang ố, nứt, mảng bong
function plasterTex(seed) { const cv = document.createElement('canvas'); cv.width = cv.height = 512; const c = cv.getContext('2d'), rr = rng(seed); c.fillStyle = '#b8a888'; c.fillRect(0, 0, 512, 512);
  for (let k = 0; k < 260; k++) { const x = rr() * 512, y = rr() * 512, rd = 8 + rr() * 70, gr = c.createRadialGradient(x, y, 0, x, y, rd), d = rr(); gr.addColorStop(0, d < .55 ? `rgba(90,75,55,${.05 + rr() * .12})` : `rgba(225,215,190,${.05 + rr() * .1})`); gr.addColorStop(1, 'rgba(0,0,0,0)'); c.fillStyle = gr; c.fillRect(x - rd, y - rd, rd * 2, rd * 2); }
  for (let k = 0; k < 9; k++) { let x = rr() * 512, y = rr() * 512; c.strokeStyle = 'rgba(60,48,34,.45)'; c.lineWidth = .8; c.beginPath(); c.moveTo(x, y); for (let j = 0; j < 12; j++) { x += (rr() - .5) * 26; y += rr() * 18; c.lineTo(x, y); } c.stroke(); }
  for (let y = 0; y < 512; y += 4) { c.fillStyle = `rgba(80,60,40,${rr() * .05})`; c.fillRect(0, y + rr() * 3, 512, 1); }
  const g = c.createLinearGradient(0, 380, 0, 512); g.addColorStop(0, 'rgba(70,55,38,0)'); g.addColorStop(1, 'rgba(70,55,38,.35)'); c.fillStyle = g; c.fillRect(0, 380, 512, 132);   // chân tường ẩm
  const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; return t; }
// bản đồ tác chiến vẽ tay: giấy ngả vàng, lưới tọa độ, bờ biển, sông, đường, mũi tên hai phe, ký hiệu đơn vị
function warMapTex(seed, w = 1024, h = 704) { const cv = document.createElement('canvas'); cv.width = w; cv.height = h; const c = cv.getContext('2d'), rr = rng(seed); c.fillStyle = '#d9c9a0'; c.fillRect(0, 0, w, h);
  for (let k = 0; k < 90; k++) { const x = rr() * w, y = rr() * h, rd = 20 + rr() * 120, gr = c.createRadialGradient(x, y, 0, x, y, rd); gr.addColorStop(0, `rgba(150,120,70,${rr() * .14})`); gr.addColorStop(1, 'rgba(0,0,0,0)'); c.fillStyle = gr; c.fillRect(x - rd, y - rd, rd * 2, rd * 2); }
  c.fillStyle = 'rgba(120,150,160,.55)'; c.beginPath(); c.moveTo(0, h * .62); for (let x = 0; x <= w; x += 16) c.lineTo(x, h * .62 + Math.sin(x * .013 + 1) * 40 + Math.sin(x * .05) * 12 + (rr() - .5) * 8); c.lineTo(w, h); c.lineTo(0, h); c.fill();
  c.strokeStyle = 'rgba(70,90,110,.8)'; c.lineWidth = 3; c.beginPath(); let x = w * .15, y = 0; c.moveTo(x, y); while (y < h * .66) { x += (rr() - .45) * 40; y += 22; c.lineTo(x, y); } c.stroke();
  for (let k = 0; k < 14; k++) { const cx = rr() * w, cy = rr() * h * .55; c.strokeStyle = 'rgba(120,95,60,.45)'; c.lineWidth = 1; for (let r = 10; r < 50; r += 9) { c.beginPath(); c.ellipse(cx, cy, r * 1.4, r, rr(), 0, 7); c.stroke(); } }
  c.strokeStyle = 'rgba(60,45,30,.35)'; c.lineWidth = 1; for (let gx = 0; gx < w; gx += 64) { c.beginPath(); c.moveTo(gx, 0); c.lineTo(gx, h); c.stroke(); } for (let gy = 0; gy < h; gy += 64) { c.beginPath(); c.moveTo(0, gy); c.lineTo(w, gy); c.stroke(); }
  c.strokeStyle = 'rgba(90,60,40,.7)'; c.setLineDash([10, 6]); c.lineWidth = 2; c.beginPath(); c.moveTo(0, h * .3); c.bezierCurveTo(w * .3, h * .2, w * .6, h * .45, w, h * .35); c.stroke(); c.setLineDash([]);
  const arrow = (x0, y0, x1, y1, col) => { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = 7; c.beginPath(); c.moveTo(x0, y0); c.quadraticCurveTo((x0 + x1) / 2 + (rr() - .5) * 120, (y0 + y1) / 2, x1, y1); c.stroke(); const a = Math.atan2(y1 - y0, x1 - x0); c.beginPath(); c.moveTo(x1 + Math.cos(a) * 18, y1 + Math.sin(a) * 18); c.lineTo(x1 + Math.cos(a + 2.4) * 22, y1 + Math.sin(a + 2.4) * 22); c.lineTo(x1 + Math.cos(a - 2.4) * 22, y1 + Math.sin(a - 2.4) * 22); c.fill(); };
  arrow(w * .2, h * .85, w * .45, h * .42, 'rgba(40,70,150,.85)'); arrow(w * .55, h * .9, w * .62, h * .4, 'rgba(40,70,150,.85)'); arrow(w * .9, h * .15, w * .7, h * .38, 'rgba(170,30,25,.85)'); arrow(w * .75, h * .08, w * .5, h * .3, 'rgba(170,30,25,.85)');
  for (let k = 0; k < 16; k++) { const ux = rr() * w, uy = rr() * h * .6, red = rr() < .5; c.strokeStyle = red ? 'rgba(160,30,25,.9)' : 'rgba(35,60,140,.9)'; c.lineWidth = 2.5; c.strokeRect(ux, uy, 34, 22); c.beginPath(); c.moveTo(ux, uy); c.lineTo(ux + 34, uy + 22); c.moveTo(ux + 34, uy); c.lineTo(ux, uy + 22); c.stroke(); }
  c.fillStyle = 'rgba(40,30,20,.75)'; c.font = 'bold 22px serif'; for (let k = 0; k < 8; k++) c.fillText(['HILL 112', 'SECTOR B', 'FORD', 'RIDGE', 'X-ROADS', 'BRIDGE', 'DEPOT', 'HQ'][k], rr() * (w - 120), 30 + rr() * (h * .55));
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; }
/* kịch bản nói cầu gì: war.bridge ('steel'|'stone'|'wood'|'pontoon'|'none', thêm 'broken'), không có thì đoán từ lời kể rồi theo thời kỳ */
export function bridgeSpec(sc = {}, era = 'ww2') { const w = (sc.war && sc.war.bridge) || '', t = stripV((sc.captions || []).map(c => c.text).join(' '));
  const broken = /broken|blown|destroy/.test(w) || (sc.war && sc.war.demolish === 'bridge') || /\b(blew|blown|blow up|destroyed|collapsed) (up )?(the )?bridge|bridge (was |had been )?(blown|destroyed|collapsed|down)|cau (bi )?(no|sap|gay|danh sap)|pha cau/.test(t);
  let type = /steel|stone|wood|pontoon|none/.exec(w)?.[0], why = type ? 'script' : '';
  if (!type) { if (/pontoon|floating bridge|cau phao/.test(t)) type = 'pontoon'; else if (/stone bridge|arch(ed)? bridge|cau da/.test(t)) type = 'stone'; else if (/wooden bridge|footbridge|cau go|cau tre/.test(t)) type = 'wood'; else if (/(iron|steel|railway|rail) bridge|cau sat/.test(t)) type = 'steel'; if (type) why = 'captions'; }
  if (!type) { type = /ancient|medieval|feudal|tamquoc|trinh|nguyen|napoleon|fiction/.test(era || '') ? 'stone' : 'steel'; why = 'era'; }
  return { type, broken, why }; }

function buildPlace(scene, place, tod, S) {
  S.isWar = S.POSES.warPlaces.includes(place);
  const addSeats = () => {
  const seats = new Set(); (S.sc.actors || []).forEach(a => (a.keys || []).forEach(k => { if (/^(seat|sofa)/.test(k.at)) seats.add(k.at); }));
  const TABLEP = new Set(['cafe', 'office', 'kitchen', 'classroom', 'library']);
  const put = (gl, x, z) => { if (!gl) return; const g = gl.scene.clone(true); g.position.set(x, 0, z); g.traverse(q => { if (q.isMesh) { q.castShadow = true; q.receiveShadow = true; } }); scene.add(g); };
  for (const at of seats) { const p = slotPos(at); put((S.places && (place === 'train' ? S.places['seat_train_nb'] : S.places['seat_' + place])) || S.places?.seat_home, p.x, p.z); if (TABLEP.has(place)) put(S.places?.table, p.x, p.z + .68); }
  };
  if (!S.isWar && S.people && hasLifeSet(place)) { buildLifeSet(scene, place, tod, S, slotPos); return; }   /* đời thường có người thật: dựng cảnh thật */
  if (!S.isWar && S.places && S.places[place]) { for (const o of [...scene.children]) if (!o.isLight) scene.remove(o); const g = S.places[place].scene.clone(true); g.traverse(q => { if (q.isMesh) { q.castShadow = true; q.receiveShadow = true; const ms = Array.isArray(q.material) ? q.material : [q.material]; ms.forEach(m => { if (!m) return; m.roughness = Math.max(m.roughness ?? .8, .8); m.metalness = 0; m.envMapIntensity = .3; if (m.map) m.map.anisotropy = 16; }); } }); scene.add(g); for (const o of scene.children) { if (o.isHemisphereLight) o.intensity *= .55; if (o.isDirectionalLight) o.intensity *= .7; } if ('environmentIntensity' in scene) scene.environmentIntensity = .35; S.flick = []; S.flags = []; addSeats(); return; }
  const R = rng(5), add = o => { o.traverse(q => { if (q.isMesh) { q.castShadow = true; q.receiveShadow = true; } }); scene.add(o); return o; };
  const mat = (c, r = .9, m = 0) => new THREE.MeshStandardMaterial({ color: c, roughness: r, metalness: m });
  const box = (w, h, d, c, x, y, z, ry = 0) => { const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat(c)); o.position.set(x, y, z); o.rotation.y = ry; return add(o); };
  const torch = (x, z) => { box(.1, 2.6, .1, 0x5a4125, x, 1.3, z); const fl = new THREE.Mesh(new THREE.SphereGeometry(.16, 10, 10), new THREE.MeshBasicMaterial({ color: 0xffb04a })); fl.position.set(x, 2.75, z); scene.add(fl); const L = new THREE.PointLight(0xff9a40, tod === 'night' ? 40 : 14, 14, 1.5); L.position.set(x, 2.8, z); scene.add(L); S.flick = S.flick || []; S.flick.push([L, fl, tod === 'night' ? 40 : 14]); };
  S.flick = []; S.flags = [];
  // cờ: đúng quốc kỳ từng nước, vị trí theo kịch bản (sc.flags) hoặc ngẫu nhiên theo cảnh, không cố định
  const flagTex = id => flagTexture(id, S.tl.era || 'ww2');
  const fl = (S.sc.flags && S.sc.flags.length ? S.sc.flags : []);
  const addFlag = (f, k) => { const sd = (S.tl.sides || []).find(q => q.id === f.side) || (S.tl.sides || [])[k % 2] || {}, hh = f.h || 5.2, x = f.x, z = f.z, y0 = f.y || 0, c = sd.banner ? hex(sd.banner) : new THREE.Color(0xb03a2e), tx = flagTex(sd.flag || sd.id);   /* cờ đúng thời: Đức hai cuộc thế chiến là đen-trắng-đỏ có chữ thập sắt (không chữ vạn), Trung Quốc 1937-45 là Trung Hoa Dân Quốc */
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(.035, .05, hh, 10), mat(0x6b4a2a, .7)); pole.position.set(x, y0 + hh / 2, z); add(pole); const ball = new THREE.Mesh(new THREE.SphereGeometry(.07, 12, 8), new THREE.MeshStandardMaterial({ color: 0xc9a227, metalness: .8, roughness: .35 })); ball.position.set(x, y0 + hh + .05, z); add(ball);
    const fw = hh * .38, fh = fw * .625, g = new THREE.PlaneGeometry(fw, fh, 28, 10), cl = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: tx ? 0xffffff : c, map: tx, side: THREE.DoubleSide, roughness: .85 })); cl.position.set(x + fw / 2 + .04, y0 + hh - fh / 2 - .15, z); cl.userData.base = g.attributes.position.array.slice(); add(cl); if (f.rise) cl.userData.rise = { lo: y0 + fh / 2 + .3, hi: cl.position.y }; S.flags.push(cl); };
  if (S.isWar) fl.forEach(addFlag);
  /* làng, thị trấn trong kịch bản (cover «houses» hoặc nơi «ruins»): Live3D tự dựng nhà theo nước và thời kỳ, đặt phía sau trận địa; đổ nát khi có pháo kích */
  if (S.isWar && ((S.sc.war && (S.sc.war.cover || []).includes('houses')) || place === 'ruins') && !/^(sea|sky|warroom|train)$/.test(place)) {
    const w = S.sc.war || {}, sides = S.tl.sides || [], own = (w.country || (w.action === 'attack' ? sides[1] : sides[0]) || {}), style = w.houseStyle || houseStyleFor(own.id || own, S.tl.era);
    const dmg = place === 'ruins' || (w.cover || []).includes('ruins') ? .75 : /shelling|armor|siege/.test(w.battle || '') ? .45 : /air/.test(w.battle || '') ? .5 : 0;
    const rz = S.env && S.env.riverZ, vz = place === 'river' && rz != null ? rz - (S.env.riverHalf || 5) - 14 : -30;
    const v = makeVillage({ style, n: 9, spread: 70, damage: dmg, seed: 41 + (S.sceneIx | 0) * 13, tex: S.mtex, avoid: (x, z, r) => S.env && S.env.riverAt && Math.abs(z + vz - S.env.riverAt(x)) < (S.env.riverHalf || 5) + r });
    v.position.set(0, 0, vz); add(v); S.note({ what: 'village', style, damage: dmg, made: 'built', why: (w.cover || []).includes('houses') ? 'script' : 'place' }); }
  /* không có cờ trong kịch bản: mỗi phe cắm cờ nước mình phía sau vị trí của phe đó (như bản Blender), để người xem nhận ra hai bên */
  if (S.isWar && !fl.length && (S.tl.sides || []).length === 2 && /^(battlefield|trench|ruins|warcamp|river|beach|jungle)$/.test(place)) { const Rf = rng(31 + (S.sceneIx | 0) * 7), j = () => (Rf() - .5) * 5; addFlag({ side: S.tl.sides[0].id, x: -9 + j(), z: -15 + j(), h: 5.6 }, 0); addFlag({ side: S.tl.sides[1].id, x: 10 + j(), z: -19 + j(), h: 5.6 }, 1); }
  const inst = (geo, mt, list, colFn) => { const im = new THREE.InstancedMesh(geo, mt, list.length), m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), p = new THREE.Vector3(), sc = new THREE.Vector3(); list.forEach((o, k) => { e.set(o.rx || 0, o.ry || 0, o.rz || 0); q.setFromEuler(e); p.set(o.x, o.y, o.z); sc.set(o.sx || 1, o.sy || 1, o.sz || 1); im.setMatrixAt(k, m4.compose(p, q, sc)); im.setColorAt(k, colFn ? colFn(k) : new THREE.Color().setHSL(0, 0, .8 + R() * .4)); }); im.castShadow = im.receiveShadow = true; scene.add(im); return im; };
  const vcol = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .95 });
  const bags = (x0, z0, len, rows, ry = 0) => { (S.covers = S.covers || []).push({ x: x0, z: z0, r: Math.max(1.4, len / 2), k: 'sandbags' }); const L = []; const c = Math.cos(ry), sn = Math.sin(ry); for (let r = 0; r < rows; r++) for (let i = 0; i < len / .62; i++) { const u = i * .62 - len / 2 + (r % 2) * .31 + (R() - .5) * .04; L.push({ x: x0 + u * c, y: .1 + r * .19, z: z0 - u * sn + (R() - .5) * .04, ry: ry + (R() - .5) * .25, rz: (R() - .5) * .12, sx: .95 + R() * .15, sy: .95 + R() * .2, sz: 1 }); } inst(NAT.sandbag(3), vcol, L, () => new THREE.Color(.55 + R() * .18, .56 + R() * .16, .44 + R() * .12)); };   // bao cát nhuốm bùn đất, không trắng
  const pbr = (name, rep = 1) => { const T = S.mtex(name); const m = new THREE.MeshStandardMaterial({ map: T.diff, normalMap: T.nor, roughnessMap: T.rough, roughness: 1, normalScale: new THREE.Vector2(1.3, 1.3), color: 0xd8d0c4 }); return m; };
  const wall = (x0, z0, len, hgt, th, ry = 0, tex = 'castle_brick_broken_06') => { if (S.autoFilm) S.scenerySolids.push({ x:x0, z:z0, hx:len/2, hz:th/2, yaw:ry }); (S.covers = S.covers || []).push({ x: x0, z: z0, r: Math.max(1, th), k: 'wall' }); const g = new THREE.BoxGeometry(len, hgt, th, Math.max(2, len * 3 | 0), Math.max(2, hgt * 3 | 0), 2), p = g.attributes.position, uv = g.attributes.uv; const rr = rng(Math.round(len * 31 + hgt * 17 + x0 * 7));
    for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), z = p.getZ(i); if (hgt < 8) { const u = (y + hgt / 2) / hgt, cut = (Math.pow(NAT.fbm3(x * .8 + 3, 0, 1, 4), 1.4) * 2.2 + (NAT.vnoise(x * 2.2, 5, 1) > .66 ? .6 : 0)) * hgt * .62; p.setY(i, y - cut * Math.pow(Math.max(0, u), 2.2) - (z > 0 ? .06 * u : 0)); p.setZ(i, z + (NAT.fbm3(x * 1.5, y, 2, 3) - .5) * .5 * u); } p.setX(i, p.getX(i) + (NAT.fbm3(x, y, z, 2) - .5) * .18); }
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * (len / 2.4), uv.getY(i) * (hgt / 2.4)); g.computeVertexNormals(); const o = new THREE.Mesh(g, pbr(tex)); o.position.set(x0, hgt / 2, z0); o.rotation.y = ry; return add(o); };
  const rubble = (x0, z0, rad, n) => { (S.covers = S.covers || []).push({ x: x0, z: z0, r: Math.max(1.5, rad * .6), k: 'wall' }); const L = [], gm = NAT.rock(31, 1); for (let i = 0; i < n; i++) { const a = R() * 6.28, d = Math.sqrt(R()) * rad, sc = .06 + R() * R() * .32; L.push({ x: x0 + Math.cos(a) * d, y: sc * .1, z: z0 + Math.sin(a) * d, rx: (R() - .5) * .6, ry: R() * 6, rz: (R() - .5) * .6, sx: sc * (.8 + R() * .8), sy: sc * (.5 + R() * .6), sz: sc * (.8 + R() * .8) }); } inst(gm, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 1, color: 0xa89c8e }), L); };
  S.covers = S.covers || [];
  const W = (nm, x, z, ry = 0, sc = 1, y = 0) => { if (/pillbox|bunker|hedgehog|sandbag|rock|wall|house|hut|barrel|crate|wreck/i.test(nm)) S.covers.push({ x, z, r: /pillbox|bunker|house/i.test(nm) ? 3.2 : 1.6, k: /pillbox|bunker/i.test(nm) ? 'bunker' : /sandbag/i.test(nm) ? 'sandbags' : /wall|house|hut/i.test(nm) ? 'wall' : 'cover' }); else if (/wire|bridge/i.test(nm)) S.covers.push({ x, z, r: 0, k: /wire/i.test(nm) ? 'wire' : 'bridge', mark: true }); const src = S.world && S.world.scene.getObjectByName(nm); if (!src) return null; const o = src.clone(true); fixWorldMats(o); o.position.set(x, y + (S.env && S.env.hgt ? Math.max(-.2, S.env.hgt(x, z)) : 0), z); o.rotation.y = ry; o.scale.setScalar(sc); o.traverse(q => { if (!q.isMesh) return; const ms = Array.isArray(q.material) ? q.material : [q.material]; ms.forEach(m => { if (nm.includes('bridge')) { m.normalMap = null; m.roughnessMap = null; m.roughness = .92; if (m.map) m.map.anisotropy = 16; } if (/^W_pillbox/.test(nm)) { m.transparent = false; m.opacity = 1; m.alphaTest = 0; m.alphaToCoverage = false; m.vertexColors = false; m.depthWrite = true; if (/conc|concrete/.test(m.name || '')) { m.roughness = .95; m.metalness = 0; m.normalMap = null; m.roughnessMap = null; } m.needsUpdate = true; }
 if (nm === 'W_bunker' && /Roof/.test(q.name)) { m.map = null; m.normalMap = null; m.roughnessMap = null; m.color.set(0x4a4332); m.roughness = 1; m.metalness = 0; }
 if (nm === 'W_hedgehog') { m.map = null; m.normalMap = null; m.color.set(0x3a3632); m.metalness = .5; m.roughness = .55; } }); }); return add(o); };
  const wireRun = (x0, x1, z) => { for (let x = x0; x < x1; x += 5.4) W('W_wire', x, z, 0); };
  const hedges = (list) => list.forEach(([x, z, r]) => W('W_hedgehog', x, z, r || 0));
  const bridge = (bx, zNear, zFar, zd = 1.5) => { const half = (zNear - zFar) / 2, zm = (zNear + zFar) / 2; const p = W('W_bridge_truss', bx, zNear, 0, half / 8 > 1 ? 1 : 1, zd); const q = W('W_bridge_truss', bx, zm, 0, 1, zd); W('W_bridge_pier', bx, zm, 0, 1, zd - 2.9);
    for (const [zz, sg] of [[zNear, 1], [zFar, -1]]) { const L = 11, Wd = 6.6, g = new THREE.PlaneGeometry(Wd, L, 8, 14), pa = g.attributes.position, uv = g.attributes.uv; for (let i = 0; i < pa.count; i++) { const v = (pa.getY(i) + L / 2) / L; const edge = Math.abs(pa.getX(i)) / (Wd / 2); pa.setZ(i, zd * (1 - v) - .1 - edge * edge * .5 * v + (NAT.fbm3(pa.getX(i) * .6, pa.getY(i) * .6, 3, 3) - .5) * .12 * v); pa.setX(i, pa.getX(i) * (1 + v * .5)); uv.setXY(i, uv.getX(i) * 3, uv.getY(i) * 4); } g.rotateX(-Math.PI / 2); g.computeVertexNormals(); const m = new THREE.Mesh(g, pbr('dry_ground_01')); m.position.set(bx, 0, zz + sg * L / 2 * (sg > 0 ? 0 : 0) + (sg > 0 ? -0 : 0)); m.rotation.y = sg > 0 ? Math.PI : 0; m.position.z = zz + (sg > 0 ? L / 2 : -L / 2) * 1 - (sg > 0 ? 0 : 0); add(m); }
    return [p, q]; };
  const stake = (x, z, h, lean = 0) => { const g = NAT.tube([new THREE.Vector3(0, 0, 0), new THREE.Vector3(lean * .5, h * .5, 0), new THREE.Vector3(lean, h, 0)], .045, .018, 6); const o = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: 0x5a4328, roughness: 1 })); o.position.set(x, 0, z); return add(o); };
  if (place === 'fortress') { S.covers.push({ x: 0, z: -7.2, r: 0, k: 'gate', mark: true }); hedges([[-7.5, -3], [7.5, -3]]); wireRun(-16, -2.6, -1); wireRun(3.2, 16, -1);
    /* pháo đài tự dựng theo thời kỳ: tường đá dày có chân dốc, cổng vòm, lỗ châu mai, vết đạn pháo (không còn hai tấm tường gạch đứng trơ) */
    { const era = S.tl && S.tl.era, war = (S.sc && S.sc.war) || {}, dmg = /siege|shelling|assault|storm/.test(String(war.battle || '') + ' ' + String(war.fire || '')) ? .65 : .4, ft = makeFortress({ era, damage: dmg, seed: 9 + (S.sceneIx | 0), tex: S.mtex });
      let gy = 0; if (S.env && S.env.hgt) { gy = 9; for (let x = -22; x <= 22; x += 4) gy = Math.min(gy, S.env.hgt(x, -9.6)); gy = Math.max(-.4, gy); } ft.position.set(0, gy, -9.6); add(ft);
      if (S.autoFilm) {
        // Solid sections on each side; the model's central gate remains open.
        for (const sg of [-1,1]) {
          S.scenerySolids.push({ x:sg*12.5, z:-9.6, hx:7.9, hz:2.3 });
          S.scenerySolids.push({ x:sg*3.65, z:-9.6, hx:1.35, hz:2.6 });
          S.scenerySolids.push({ x:sg*22, z:-9.1, hx:3.7, hz:3.1 });
        }
      }
      for (const x of [-12, -6, 6, 12]) S.covers.push({ x, z: -6.8, r: 1.4, k: 'wall' }); S.note && S.note({ what: 'fortress', made: 'built', old: !!ft.userData.old, damage: dmg }); }
    if (!fl.length && /\bflags?\b|\bbanner|\bco (len|bay|tung)|ha co|treo co/.test(stripV(((S.sc && S.sc.captions) || []).map(c => c.text).join(' ').toLowerCase()))) addFlag({ side: ((S.tl.sides || [])[0] || {}).id, x: 3.2, z: -6.9, h: 6.2, rise: true }, 0);   /* «cờ kéo lên» thì có cờ trước cổng, kéo lên dần */
    rubble(-6, -6, 2.5, 30); rubble(7, -6.5, 2.2, 24); }
  else if (place === 'sea') { const deckG = new THREE.Group(); deckG.position.y = 2.3; scene.add(deckG); // boong tàu chiến thật: sàn thép, mạn tàu, lan can, tháp pháo nhỏ, hầm, cuộn dây, phao
    const dg = o => { deckG.add(o); return o; }; const steel = mat(0x4e575c, .6, .35), steelD = mat(0x2f363a, .7, .4), paint = mat(0x5f686d, .62, .25), wood = mat(0x7a5c38, .85);
    const mk = (w, h, d, m, x, y, z, ry = 0) => { const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); o.position.set(x, y, z); o.rotation.y = ry; o.castShadow = o.receiveShadow = true; dg(o); return o; };
    /* sàn gỗ tếch của boong: từng tấm ván có vân, màu lệch nhau, khe trét hắc ín đen, vết mòn và ố nước (vẽ bằng canvas, không còn ô kẻ phẳng) */
    const plank = plankTex(77);
    mk(44, .5, 22, new THREE.MeshStandardMaterial({ map: plank, roughness: .82, metalness: 0, color: 0xc9bca8 }), 0, -.27, -2);
    mk(44, 1.3, .35, paint, 0, .6, -12.8); mk(44, .9, .12, steelD, 0, 1.6, -12.9);   // mạn tàu phía biển + gờ
    for (let x = -20; x <= 20; x += 2) { mk(.06, 1.0, .06, steelD, x, 1.2, -12.3); } mk(44, .05, .05, steelD, 0, 1.7, -12.3); mk(44, .05, .05, steelD, 0, 1.4, -12.3);
    for (const x of [-15, -3, 9, 18]) { const b = new THREE.Mesh(new THREE.CylinderGeometry(.16, .22, .6, 16), steelD); b.position.set(x, .3, -11.6); b.castShadow = true; dg(b); const t2 = new THREE.Mesh(new THREE.CylinderGeometry(.24, .16, .12, 16), steelD); t2.position.set(x, .66, -11.6); dg(t2); }
    mk(5.5, 1.8, 4, paint, -13, .9, -7); mk(5.7, .2, 4.2, steelD, -13, 1.9, -7); mk(.9, 1.1, .1, steelD, -13, .6, -4.9);   // nhà boong nhỏ
    { const base = new THREE.Mesh(new THREE.CylinderGeometry(1.5, 1.7, .5, 24), steelD); base.position.set(11, .25, -7.5); base.castShadow = true; dg(base); const house = new THREE.Mesh(new THREE.CylinderGeometry(1.15, 1.35, 1.0, 24), steel); house.position.set(11, 1.0, -7.5); house.castShadow = true; dg(house); for (const dz of [-.18, .18]) { const gun = new THREE.Mesh(new THREE.CylinderGeometry(.09, .12, 4.2, 14), steelD); gun.rotation.z = Math.PI / 2 - .12; gun.rotation.y = .5; gun.position.set(11 - 1.9 * Math.cos(.5), 1.35 + .35, -7.5 + 1.9 * Math.sin(.5) + dz); gun.castShadow = true; dg(gun); } }
    for (let i = 0; i < 4; i++) mk(.9, .6, .7, wood, -5.5 + i * 1.0 + R() * .2, .55 + (i % 2) * .6, -9.8 - R() * .4, R() * .3);
    mk(.8, .8, .8, mat(0x4a5230, .8), 3, .4, -10.5, .3); mk(.8, .8, .8, mat(0x4a5230, .8), 4, .4, -10.4, -.2);
    for (const x of [-8, 6]) { const ring = new THREE.Mesh(new THREE.TorusGeometry(.32, .08, 10, 28), mat(0xe8e0d0, .8)); ring.position.set(x, 1.15, -12.2); dg(ring); } }
  else if (place === 'trench') { const TRN = S.env.trench; if (TRN) { const H = S.env.hgt, zc = TRN.zcAt, D = TRN.depth, x0 = TRN.x0 + 3, x1 = TRN.x1 - 3;
      const nrm = x => { const sl = (zc(x + .05) - zc(x)) / .05, l = Math.sqrt(1 + sl * sl); return { sl, nz: 1 / l, nx: -sl / l, ang: Math.atan(sl) }; };
      /* gỗ hào ngấm nước, bạc màu, dính bùn: vân ván thật thay cho màu phẳng */
      const wT = (sd, c, rep) => new THREE.MeshStandardMaterial({ map: plankTex(sd, c, rep), roughness: .97, color: 0x7d756b });
      const timber = wT(41, [78, 64, 50], [.35, .06]), plank = wT(42, [96, 82, 64], [.45, .035]), plankD = wT(43, [72, 60, 46], [.45, .035]);
      for (let x = x0 + 2; x < x1; x += 7) { const L = new THREE.PointLight(0xe0d2bc, 2.2, 7, 1.6); L.position.set(x, -D + 1.7, zc(x)); scene.add(L); }   /* ánh trời hắt xuống lòng hào (đèn phụ dịu): lính trong hào không chìm vào bóng tối */
      // ván lát đáy hào
      for (let x = x0; x < x1; x += .42) { const n = nrm(x), z = zc(x), b = new THREE.Mesh(new THREE.BoxGeometry(.11, .035, .95), plank); b.position.set(x, -D + .03 + R() * .01, z); b.rotation.y = -n.ang + (R() - .5) * .05; b.castShadow = b.receiveShadow = true; add(b); }
      for (const off of [-.32, .32]) for (let x = x0; x < x1 - 1; x += 1.5) { const n = nrm(x), z = zc(x) + off * n.nz; const r = new THREE.Mesh(new THREE.BoxGeometry(1.5, .05, .07), timber); r.position.set(x + .75, -D + .018, zc(x + .75) + off); r.rotation.y = -nrm(x + .75).ang; add(r); }
      // cột chống và ván ốp thành hào (hai bên)
      for (const side of [-1, 1]) for (let x = x0; x < x1; x += 1.4) { const n = nrm(x), dd = side < 0 ? .72 : .6, z = zc(x) + side * dd * n.nz, x2 = x + side * dd * n.nx * -0 , yb = side < 0 ? -1.2 : -D, yt = side < 0 ? -.1 : -.15;
        const p = new THREE.Mesh(new THREE.CylinderGeometry(.045, .055, yt - yb + .25, 8), timber); p.position.set(x, (yb + yt) / 2, z); p.castShadow = true; add(p);
        if (x + 1.4 < x1) for (let k = 0; k < 4; k++) { const h = yb + .22 + k * ((yt - yb) / 4), pl = new THREE.Mesh(new THREE.BoxGeometry(1.42, .12, .045), k % 2 ? plank : plankD); pl.position.set(x + .7, h, zc(x + .7) + side * (dd - .01) * nrm(x + .7).nz); pl.rotation.y = -nrm(x + .7).ang + (R() - .5) * .03; pl.castShadow = pl.receiveShadow = true; add(pl); } }
      // bệ đứng bắn bằng ván
      for (let x = x0; x < x1 - 1; x += 1.5) { const n = nrm(x + .75), pl = new THREE.Mesh(new THREE.BoxGeometry(1.52, .05, .46), plank); pl.position.set(x + .75, -1.19, zc(x + .75) - .48 * n.nz); pl.rotation.y = -n.ang; pl.castShadow = pl.receiveShadow = true; add(pl); }
      // bao cát gia cố mép trước và đắp trên bờ đất
      { const L = []; for (let r = 0; r < 3; r++) for (let x = x0 - 1; x < x1 + 1; x += .6) { const n = nrm(x), zz = zc(x) - (1.25 - r * .08) * n.nz, y = H(x, zz) + .09 + r * .19; L.push({ x: x + (r % 2) * .3, y, z: zz, ry: -n.ang + (R() - .5) * .2, rz: (R() - .5) * .1, sx: 1 + R() * .12, sy: .95 + R() * .15, sz: 1 }); } inst(NAT.sandbag(3), vcol, L, () => new THREE.Color(.55 + R() * .18, .56 + R() * .16, .44 + R() * .12)); }
      // hộp đạn, thang, đèn bão trong hào
      for (let i = 0; i < 5; i++) { const x = x0 + 3 + i * 6 + R() * 2, z = zc(x) + .35, c = new THREE.Mesh(new THREE.BoxGeometry(.5, .28, .3), mat(0x4a5230, .8)); c.position.set(x, -D + .17, z); c.rotation.y = -nrm(x).ang; c.castShadow = true; add(c); }
      for (const lx of [x0 + 5, x0 + 21, x0 + 33]) { const z = zc(lx) + .66; for (const dx of [-.22, .22]) { const rail = new THREE.Mesh(new THREE.BoxGeometry(.05, D + .9, .05), timber); rail.position.set(lx + dx, (-D + .9) / 2 - .05, z + .22); rail.rotation.x = -.22; add(rail); } for (let k = 0; k < 7; k++) { const rg = new THREE.Mesh(new THREE.BoxGeometry(.5, .04, .04), timber); rg.position.set(lx, -D + .25 + k * .38, z + .22 - (-D + .25 + k * .38 + D) * .22 * .0 + (k * .38) * .22 * .0); add(rg); } } }
    wireRun(-18, 18, (TRN ? TRN.zc : -6) - 9); hedges([[-8, (TRN ? TRN.zc : -6) - 12], [3, (TRN ? TRN.zc : -6) - 11.5, 1], [11, (TRN ? TRN.zc : -6) - 12.4, 2]]); for (let i = -8; i <= 8; i++) stake(i * 2.2, (TRN ? TRN.zc : -6) - 6.5, 1.1 + R() * .3, (R() - .5) * .25); rubble(0, (TRN ? TRN.zc : -6) - 4.2, 9, 60); }
  else if (place === 'ruins') { for (let i = 0; i < 6; i++) wall(-13 + i * 5 + R() * 2, -7 - R() * 3, 2 + R() * 3.5, 1.6 + R() * 3.2, .5, (R() - .5) * .5, 'broken_brick_wall'); rubble(-6, -3, 7, 140); rubble(7, -4, 5, 90); }
  else if (place === 'warcamp' && S.autoFilm && S.tl.era === 'vietnam') {
    // Reuse the modeled regional assets, not the generic cone placeholders.
    for (const [name,x,z,r] of [['W_tent_a',-9,-7.4,.12],['W_tent_vn',-2,-9,-.2],['W_house_vn',7.4,-11,.18]]) W(name,x,z,r);
    for (const [x,z,len,yaw] of [[-4,-3.6,5,.12],[5,-6,4,-.25]]) bags(x,z,len,2,yaw);
    if (tod === 'night') {
      const fill = new THREE.DirectionalLight(0xa4bce4,.23);
      fill.position.set(-4,6,4); scene.add(fill);
      const bounce = new THREE.PointLight(0xe1ba88,9,7,2);
      bounce.position.set(-2.5,2.3,2.4); scene.add(bounce);
    }
  }
  else if (place === 'warcamp') { for (const x of [-9, -3, 7]) { const g = new THREE.ConeGeometry(2.3, 2.4, 20, 4, true); const pa = g.attributes.position; for (let i = 0; i < pa.count; i++) { const y = pa.getY(i); pa.setX(i, pa.getX(i) * (1 + Math.sin(pa.getZ(i) * 4 + i) * .01)); pa.setY(i, y); } g.computeVertexNormals(); const t = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: 0x8c8460, roughness: .95, side: THREE.DoubleSide })); t.position.set(x, 1.2, -6.5); t.rotation.y = R() * 3; add(t); } const f = new THREE.PointLight(0xff8a30, 22, 16, 1.4); f.position.set(0, 1, -3); scene.add(f); S.flick.push([f, null, 22]); const lg = new THREE.Mesh(new THREE.SphereGeometry(.3, 12, 10), new THREE.MeshBasicMaterial({ color: 0xff8a30 })); lg.scale.set(.8, 1.7, .8); lg.position.set(0, .55, -3); scene.add(lg); S.flick.push([f, lg, 22]); for (let i = 0; i < 9; i++) { const a = i / 9 * 6.28; stake(Math.cos(a) * .7, -3 + Math.sin(a) * .7, .5 + R() * .2, .25); } rubble(0, -3, .9, 14); for (const x of [-9, -3, 7]) S.covers.push({ x, z: -6.5, r: 0, k: 'tent', mark: true }); S.covers.push({ x: 0, z: -3, r: 0, k: 'tent', mark: true }); }
  else if (place === 'battlefield') { W('W_pillbox', 16, -14, -.35, 1); W('W_bunker', -11, -11, .2); W('W_bunker', 12, -13, -.3); hedges([[-3, -9, .3], [.8, -9.6, 1.1], [4.2, -8.8, 2.2], [-7, -8.4, 0]]); wireRun(-14, 14, -15); bags(-6, -2.3, 3.6, 3, .2); bags(5.5, -3.2, 4.4, 3, -.2); bags(-1, -6, 5, 2, 0); rubble(0, -2, 12, 40); for (let i = 0; i < 6; i++) stake((R() - .5) * 18, -6 - R() * 3, 1.2, (R() - .5) * .5); }
  else if (place === 'jungle') { const P = (S.env && S.env.pits) || [], H = S.env.hgt, bam = mat(0xb59a5a, .7), bamD = mat(0x7d6a3a, .8), lid = mat(0x5b4a2c, .9);
    const leaves = (x, y, z, r, n) => { for (let i = 0; i < n; i++) { const a = R() * 6.28, d = Math.sqrt(R()) * r, l = new THREE.Mesh(new THREE.PlaneGeometry(.22 + R() * .2, .08 + R() * .06), new THREE.MeshStandardMaterial({ color: new THREE.Color().setHSL(.22 + R() * .06, .35, .12 + R() * .1), side: THREE.DoubleSide, roughness: .9 })); l.position.set(x + Math.cos(a) * d, y + .015 + R() * .03, z + Math.sin(a) * d); l.rotation.set(-Math.PI / 2 + (R() - .5) * .5, 0, R() * 6.28); add(l); } };
    for (const p of P) { const gy = H(p.x + p.r * 1.5, p.z) ;
      if (p.kind === 'spider') { const l = new THREE.Mesh(new THREE.CylinderGeometry(p.r * 1.12, p.r * 1.12, .06, 20), lid); l.position.set(p.x + p.r * 1.3, gy + .12, p.z); l.rotation.set(.3, 0, .7); l.castShadow = true; add(l); leaves(p.x + p.r * 1.3, gy + .15, p.z, p.r, 24); W('W_bush', p.x - p.r * 1.4, p.z - .4, R() * 6, .5 + R() * .3); }
      else if (p.kind === 'punji' || p.kind === 'tiger') { const n = p.kind === 'tiger' ? 26 : 16, floor = H(p.x, p.z); for (let i = 0; i < n; i++) { const a = R() * 6.28, d = Math.sqrt(R()) * p.r * .7, h = .55 + R() * .5, st = new THREE.Mesh(new THREE.CylinderGeometry(.006, .02, h, 6), R() < .5 ? bam : bamD); st.position.set(p.x + Math.cos(a) * d, floor + h / 2 - .02, p.z + Math.sin(a) * d); st.rotation.set((R() - .5) * .35, 0, (R() - .5) * .35); st.castShadow = true; add(st); }
        for (let i = 0; i < 4; i++) { const a = i * 1.57 + R(), cover = new THREE.Mesh(new THREE.BoxGeometry(.5 + R() * .4, .02, .3), lid); cover.position.set(p.x + Math.cos(a) * p.r * .85, H(p.x + Math.cos(a) * p.r, p.z + Math.sin(a) * p.r) + .04, p.z + Math.sin(a) * p.r * .85); cover.rotation.y = a; add(cover); } leaves(p.x, H(p.x, p.z) + .05, p.z, p.r * 1.25, 16); }
      else if (p.kind === 'mound') { const top = H(p.x, p.z), fx = p.x, fz = p.z + p.r * .5; const gy2 = H(fx, fz);
        const frame = (w, h, d, x, y, z, m = lid) => { const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); o.position.set(x, y, z); o.castShadow = true; add(o); };
        frame(.14, 1.1, .14, fx - .55, gy2 + .45, fz); frame(.14, 1.1, .14, fx + .55, gy2 + .45, fz); frame(1.3, .14, .16, fx, gy2 + 1.0, fz); const dark = new THREE.Mesh(new THREE.BoxGeometry(1.0, .95, .3), new THREE.MeshBasicMaterial({ color: 0x050403 })); dark.position.set(fx, gy2 + .5, fz - .08); add(dark);
        for (let i = 0; i < 18; i++) { const a = R() * 6.28, d = R() * p.r * .8; W('W_fern', p.x + Math.cos(a) * d, p.z + Math.sin(a) * d, R() * 6, .5 + R() * .5); } W('W_bush', fx - 1.2, fz + .4, 1, .7); W('W_bush', fx + 1.3, fz + .5, 2, .6); } }
    add(makeHut(S, -16, -17, .5, 1)); add(makeHut(S, 15, -21, -.7, .9)); add(makeHut(S, -3, -33, .1, 1.1)); for (let i = 0; i < 10; i++) W('W_bamboo', -24 + R() * 48, -14 - R() * 20, R() * 6, .8 + R() * .5); }
  else if (place === 'river') { /* cầu tự dựng theo kịch bản: loại cầu, bắc đúng ngang con sông của cảnh, có thể đã bị phá */
    const sp = bridgeSpec(S.sc, S.tl && S.tl.era), E = S.env; if (sp.type !== 'none' && E && E.riverZ != null) { const bx = 9, zc = E.riverAt ? E.riverAt(bx) : E.riverZ, RH = E.riverHalf || 5;
      const b = makeBridge({ type: sp.type, broken: sp.broken, span: RH * 2 + 3, width: sp.type === 'pontoon' ? 4.4 : 5.6, waterY: E.waterY ?? -.3, bedY: E.riverDeep ? -3.4 : -.6, seed: 11 + (S.sceneIx | 0), tex: S.mtex });
      b.position.set(bx, 0, zc); add(b); S.covers.push({ x: bx, z: zc + RH + 4, r: 0, k: 'bridge', mark: true }); S.note({ what: 'bridge', type: sp.type, broken: sp.broken, made: 'built', why: sp.why }); } }
  else if (place === 'warroom') {
    if (S.autoFilm) {
      const faceLight = new THREE.PointLight(0xffe2b9, 29, 7, 1.65);
      faceLight.position.set(-1.65,2.65,.65); scene.add(faceLight);
      const backFill = new THREE.PointLight(0xd7e6e0, 12, 6, 1.65);
      backFill.position.set(2.7,2.45,.5); scene.add(backFill);
    } // phòng chỉ huy dã chiến: sàn ván, tường vữa cũ khung gỗ, trần xà, bàn bản đồ lớn, bản đồ treo tường, đèn treo, điện đài, hòm đạn
    const M = (o) => { o.castShadow = o.receiveShadow = true; scene.add(o); return o; }, Bx = (w, h, d, m, x, y, z, ry = 0) => { const o = M(new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m)); o.position.set(x, y, z); o.rotation.y = ry; return o; };
    const floorT = plankTex(31, [104, 78, 52], [3, 2.2]), floor = new THREE.MeshStandardMaterial({ map: floorT, roughness: .85, color: 0xb0a090 }); Bx(24, .2, 18, floor, 0, .1, -2);
    const pl = plasterTex(9); pl.repeat.set(3, 1); const pm = new THREE.MeshStandardMaterial({ map: pl, roughness: .95 }), plS = pl.clone(); plS.needsUpdate = true; plS.repeat.set(2.2, 1); const pmS = new THREE.MeshStandardMaterial({ map: plS, roughness: .95 });
    const timber = new THREE.MeshStandardMaterial({ map: plankTex(53, [80, 58, 38], [.3, 1]), roughness: .9, color: 0x9a8c7c }), HW = 4.3;
    Bx(20, HW, .3, pm, 0, HW / 2 + .2, -8); for (const sx of [-1, 1]) Bx(.3, HW, 14, pmS, sx * 10, HW / 2 + .2, -1);
    for (let x = -9; x <= 9; x += 3) Bx(.28, HW, .22, timber, x, HW / 2 + .2, -7.75); Bx(20, .3, .26, timber, 0, HW + .05, -7.7); Bx(20, .22, .12, timber, 0, 1.05, -7.78);   // cột và xà gỗ, nẹp chân tường
    Bx(20.6, .15, 14.6, new THREE.MeshStandardMaterial({ color: 0x3a2e22, roughness: 1 }), 0, HW + .3, -1); for (let z = -7; z <= 5; z += 2.4) Bx(20, .28, .3, timber, 0, HW + .1, z);   // trần và xà ngang
    const mapW = warMapTex(4); const wm = M(new THREE.Mesh(new THREE.PlaneGeometry(4.6, 3.1), new THREE.MeshStandardMaterial({ map: mapW, roughness: .9 }))); wm.position.set(-2.2, 2.6, -7.83);
    Bx(4.8, .08, .06, timber, -2.2, 4.17, -7.8); Bx(4.8, .08, .06, timber, -2.2, 1.04, -7.8);
    const tT = new THREE.MeshStandardMaterial({ map: plankTex(64, [92, 62, 38], [.8, .8]), roughness: .6, color: 0xa08a70 }); Bx(3.8, .1, 2.3, tT, 0, .98, -3.2);
    for (const [lx, lz] of [[-1.75, -4.2], [1.75, -4.2], [-1.75, -2.2], [1.75, -2.2]]) { const lg = M(new THREE.Mesh(new THREE.CylinderGeometry(.06, .05, .88, 10), tT)); lg.position.set(lx, .58, lz); } Bx(3.5, .12, .06, tT, 0, .86, -4.3); Bx(3.5, .12, .06, tT, 0, .86, -2.1);
    const tm = M(new THREE.Mesh(new THREE.PlaneGeometry(3.3, 2.0), new THREE.MeshStandardMaterial({ map: warMapTex(12), color: S.autoFilm ? 0xede4d6 : 0xffffff, roughness: S.autoFilm ? .98 : .95 }))); tm.rotation.x = -Math.PI / 2; tm.position.set(0, 1.035, -3.2);
    if (S.autoFilm && S.sc.roomAction) {
      const paper=new THREE.MeshStandardMaterial({color:0xcbb891,roughness:.93});
      const cover=new THREE.MeshStandardMaterial({color:0x55462f,roughness:.89});
      const binding=new THREE.MeshStandardMaterial({color:0x2d2920,roughness:.92});
      for(const [x,z,yaw] of [[1.27,-2.58,-.12],[1.14,-3.02,.27],[-.92,-3.64,-.3]]) {
        Bx(.32,.018,.245,cover,x,1.056,z,yaw);
        Bx(.305,.009,.232,paper,x,1.069,z,yaw+.04);
      }
      Bx(.19,.017,.014,binding,.96,1.068,-2.44,.28);
      if (S.sc.roomAction==='receive') {
        const body=new THREE.MeshStandardMaterial({color:0x444838,roughness:.7});
        const panel=new THREE.MeshStandardMaterial({color:0x31362e,roughness:.74});
        const metal=new THREE.MeshStandardMaterial({color:0x252522,roughness:.56,metalness:.35});
        Bx(.56,.36,.37,body,-1.2,1.23,-2.69);
        Bx(.52,.31,.022,panel,-1.2,1.23,-2.498);
        Bx(.23,.07,.025,paper,-1.27,1.305,-2.484);
        for(let i=0;i<4;i++){
          const dial=M(new THREE.Mesh(new THREE.CylinderGeometry(.018,.018,.02,14),metal));
          dial.rotation.x=Math.PI*.5;dial.position.set(-1.37+.1*i,1.15,-2.479);
        }
        for(let i=0;i<5;i++) Bx(.09,.008,.008,metal,-1.035,1.25+i*.014,-2.48);
      }
    } else for (let k = 0; k < 12; k++) { const red = k % 2, pc = M(new THREE.Mesh(new THREE.BoxGeometry(.09, .05, .06), new THREE.MeshStandardMaterial({ color: red ? 0x8a1e16 : 0x24407a, roughness: .5 }))); pc.position.set((R() - .5) * 2.8, 1.06, -3.2 + (R() - .5) * 1.6); pc.rotation.y = R() * 3; }   // quân cờ đánh dấu đơn vị
    { const cord = new THREE.Mesh(new THREE.CylinderGeometry(.012, .012, 1.2, 6), new THREE.MeshStandardMaterial({ color: 0x111111 })); cord.position.set(0, HW - .4, -3.2); scene.add(cord); const sh = M(new THREE.Mesh(new THREE.CylinderGeometry(.14, .42, .32, 24, 1, true), new THREE.MeshStandardMaterial({ color: 0x2f4030, roughness: .5, metalness: .4, side: THREE.DoubleSide }))); sh.position.set(0, HW - 1.1, -3.2); const bl = new THREE.Mesh(new THREE.SphereGeometry(.08, 12, 10), new THREE.MeshBasicMaterial({ color: 0xffe6b0 })); bl.position.set(0, HW - 1.2, -3.2); scene.add(bl); const L = new THREE.PointLight(0xffd29a, S.autoFilm ? 24 : 30, 12, 1.6); L.position.set(0, HW - 1.3, -3.2); L.castShadow = true; scene.add(L); }   // đèn treo trên bàn
    { const L2 = new THREE.PointLight(0xffc88a, 8, 14, 1.8); L2.position.set(-6, 3, 1); scene.add(L2); const L3 = new THREE.PointLight(0xffd8b0, 14, 16, 1.6); L3.position.set(1.5, 2.6, 4.5); scene.add(L3); }   /* đèn bàn phía trước soi rõ mặt người */
    { const rd = Bx(.9, .55, .45, new THREE.MeshStandardMaterial({ color: 0x3f4632, roughness: .6, metalness: .3 }), 6.2, 1.3, -7.2); const sideT = Bx(1.6, .08, .8, tT, 6.2, 1.0, -7.1); for (const sx of [-.7, .7]) Bx(.07, .95, .07, tT, 6.2 + sx, .55, -7.1); for (let k = 0; k < 3; k++) { const d = M(new THREE.Mesh(new THREE.CylinderGeometry(.05, .05, .03, 12), new THREE.MeshStandardMaterial({ color: 0x1a1a1a, roughness: .4 }))); d.rotation.x = Math.PI / 2; d.position.set(5.95 + k * .25, 1.38, -6.96); } const ant = M(new THREE.Mesh(new THREE.CylinderGeometry(.008, .012, 1.3, 6), new THREE.MeshStandardMaterial({ color: 0x222222 }))); ant.position.set(6.5, 2.2, -7.25); }   // điện đài dã chiến
    for (let k = 0; k < 4; k++) Bx(.75, .4, .42, new THREE.MeshStandardMaterial({ color: 0x4a5230, roughness: .8 }), -8.4 + (k % 2) * .8, .4 + (k >> 1) * .41, -6.6 + R() * .2, R() * .1);   // hòm đạn xếp góc
    for (const [cx, cz, ry] of (S.autoFilm && S.sc.roomAction ? [[-2.4,-2.95,.7],[2.4,-3.3,-.65]] : [[-1.3, -1.6, .2], [1.4, -1.5, -.3]])) { const ch = new THREE.Group(); for (const [a, b] of [[-.2, -.2], [.2, -.2], [-.2, .2], [.2, .2]]) { const lg = new THREE.Mesh(new THREE.CylinderGeometry(.025, .025, .46, 6), tT); lg.position.set(a, .23, b); ch.add(lg); } const st = new THREE.Mesh(new THREE.BoxGeometry(.48, .05, .46), tT); st.position.y = .47; ch.add(st); const bk = new THREE.Mesh(new THREE.BoxGeometry(.48, .5, .04), tT); bk.position.set(0, .72, -.22); ch.add(bk); ch.position.set(cx, .2, cz); ch.rotation.y = ry; ch.traverse(q => { if (q.isMesh) q.castShadow = q.receiveShadow = true; }); scene.add(ch); }   // ghế gỗ
  }
  else if (['cafe', 'home', 'office', 'kitchen', 'bedroom', 'classroom', 'library', 'museum', 'clinic', 'workshop', 'train'].includes(place)) { box(30, .2, 22, 0x6a5848, 0, .1, -2); box(30, 6, .3, 0xc9bfa8, 0, 3, -8.5); box(.3, 6, 22, 0xb9af98, -9, 3, -2); box(.3, 6, 22, 0xb9af98, 9, 3, -2); const L = new THREE.PointLight(0xfff0d0, 28, 22, 1.5); L.position.set(0, 4.5, -1); scene.add(L); }

  // ghế/chỗ ngồi cho các chỗ seat*
  addSeats();
}
