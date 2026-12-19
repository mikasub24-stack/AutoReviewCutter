// Dàn động tác cho trận đánh mà kịch bản viết quá nghèo: AI thường chỉ ghi 2 đơn vị, 2–4 mốc, hai bên đứng nguyên một chỗ suốt cảnh.
// Hàm thuần (không THREE), chạy trước khi dựng trận: trả về BẢN SAO kế hoạch với thêm mốc; kế hoạch gốc không bị sửa.
//   - đơn vị đã có chuyển động đủ (đi từ 10 m trở lên) hoặc có người đứng trên tường / có chỗ nấp ghi sẵn: giữ nguyên;
//   - trận có giao tranh: bên tiến công tiến theo đợt (chạy một đoạn, dừng bắn, chạy tiếp), bên giữ đổi chỗ bắn rồi nằm bắn, có thương vong dần;
//   - cảnh yên tĩnh (không ai bắn): đơn vị đi tuần chậm qua lại, không đứng trơ.
// Mọi mốc sinh ra tuân đúng luật của native-validate.js (đi phải đi thật, tiến công phải lại gần mục tiêu, tốc độ dưới sức bộ binh).
const SPEED_MAX = 3.6;         // m/s: bộ binh chạy bộ có súng, thấp hơn nhiều so với trần 7 m/s của bộ soát
const STATIC_PATH = 10;        // đi dưới ngần này mét cả cảnh thì coi là đứng yên
const MIN_SECS = 5;            // cảnh ngắn hơn không dàn thêm

const hash = s => { let h = 2166136261; for (const c of String(s)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
const rngOf = seed => { let s = seed >>> 0 || 1; return () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296; };
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const lerp = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
const round1 = v => Math.round(v * 10) / 10;
const pathLen = u => { let d = 0; for (let i = 0; i + 1 < u.keys.length; i++) d += dist(u.keys[i].at, u.keys[i + 1].at); return d; };
const FIGHT = new Set(['fire', 'advance', 'prone', 'fall', 'retreat']);

const posAt = (u, p) => {
  const k = u.keys; if (p <= k[0].p) return k[0].at; if (p >= k[k.length - 1].p) return k[k.length - 1].at;
  let i = 0; while (k[i + 1].p < p) i++;
  return lerp(k[i].at, k[i + 1].at, (p - k[i].p) / (k[i + 1].p - k[i].p));
};
// Cùng luật với checkBattle trong native-validate.js (đi phải đi thật, đứng thì không dời, tiến công phải lại gần mục tiêu THEO CHỖ MỤC TIÊU ĐANG Ở lúc đó, tốc độ trong sức bộ binh).
function legal(u, units, secs) {
  const keys = u.keys; let lost = 0;
  for (let i = 0; i < keys.length; i++) {
    const k = keys[i];
    if (!(k.p >= 0 && k.p <= 100) || (i && k.p <= keys[i - 1].p)) return false;
    if (k.losses) lost += k.losses;
    if (i + 1 >= keys.length) break;
    const c = keys[i + 1], d = dist(k.at, c.at), moving = k.do === 'move' || k.do === 'advance' || k.do === 'retreat';
    if (!moving && d > .5) return false;
    if (moving) {
      if (d < 1) return false;
      if (d / ((c.p - k.p) / 100 * secs) > SPEED_MAX) return false;
      const tg = k.target && units.find(o => o.id === k.target);
      if (tg && k.do === 'advance' && dist(posAt(tg, c.p), c.at) >= dist(posAt(tg, k.p), k.at) - 1) return false;
    }
  }
  return lost <= u.count;
}

export function pathOf(unit) { return pathLen(unit); }

export function enrichBattleMotion(plan, secsIn) {
  const secs = Number(secsIn) || Number(plan && plan.seconds) || 30;
  if (!plan || !Array.isArray(plan.units) || secs < MIN_SECS) return plan;
  const units = plan.units.map(u => ({ ...u, keys: Array.isArray(u.keys) ? u.keys.map(k => ({ ...k })) : [] }));
  if (units.some(u => !u || u.keys.length < 1 || u.keys.some(k => !k || !Array.isArray(k.at) || !Number.isFinite(k.p)))) return plan;   // dữ liệu lạ: không đụng
  const combat = units.some(u => u.keys.some(k => FIGHT.has(k.do) || k.losses)) || (plan.events || []).some(e => e && /shell|airstrike|napalm/.test(String(e.kind)));
  const notes = [], done = new Map();
  const isAtt = u => u.keys.some(k => k.do === 'advance');
  for (const u of units.slice().sort((x, y) => isAtt(x) - isAtt(y))) {
    if (u.kind !== 'infantry' || u.keys.some(k => k.high != null || k.cover != null) || pathLen(u) >= STATIC_PATH) continue;
    const foes = units.filter(o => o.side !== u.side);
    if (!foes.length) continue;
    const s0 = u.keys[0].at, p0 = u.keys[0].p, rnd = rngOf(hash(u.id));
    const wanted = (u.keys.find(k => k.target) || {}).target;
    const foe = foes.find(o => o.id === wanted) || foes.slice().sort((a, b) => dist(a.keys[0].at, s0) - dist(b.keys[0].at, s0))[0];
    const f0 = foe.keys[0].at, D = dist(s0, f0);
    if (D < 6) continue;
    const dir = [(f0[0] - s0[0]) / D, (f0[1] - s0[1]) / D], perp = [-dir[1], dir[0]];
    const T = secs, toP = t => Math.max(p0, Math.min(99.5, round1(t / T * 100)));
    const keys = [];
    const push = (t, at, doo, extra) => { const p = toP(t); if (keys.length && p <= keys[keys.length - 1].p) return false; keys.push({ p, at: [round1(at[0]), round1(at[1])], do: doo, ...extra }); return true; };
    const attacker = u.keys.some(k => k.do === 'advance') || (!foe.keys.some(k => k.do === 'advance') && u.side === 'b');
    if (combat && attacker) {
      // tiến công theo đợt: chạy – dừng bắn – chạy tiếp, mỗi đợt tiến gần mục tiêu
      const total = Math.min(Math.max(D * .4, 7), 20, Math.max(0, D - 9)), n = Math.max(2, Math.min(4, Math.floor(T / 5)));
      if (total < 2 * n) continue;
      const leg = total / n, runT = Math.max(1.4, leg / 2.8), cycle = (T * .9 - 1.2) / n;
      if (leg / runT > SPEED_MAX || cycle <= runT + .8) continue;
      let at = s0, t = 0, lost = Math.min(3, Math.floor(u.count * .2));
      push(0, at, 'fire', { target: foe.id });
      for (let i = 0; i < n; i++) {
        const ta = 1.2 + i * cycle, to = lerp(s0, f0, (leg * (i + 1)) / D);
        push(ta, at, 'advance', { target: foe.id });
        const arrive = push(ta + runT, to, 'fire', { target: foe.id, ...(i >= 1 && lost > 0 ? (lost--, { losses: 1 }) : {}) });
        if (!arrive) break; at = to; t = ta + runT;
      }
      if (keys.length < 3) continue;
    } else if (combat) {
      // bên giữ: bắn từ chỗ cũ, đổi sang chỗ bắn bên cạnh, rồi nằm bắn; mất người dần
      const side = rnd() < .5 ? -1 : 1, shift = 4.5 + rnd() * 3, a = [s0[0] + perp[0] * side * shift, s0[1] + perp[1] * side * shift];
      const b = [a[0] - dir[0] * 2.5, a[1] - dir[1] * 2.5];
      const t1 = T * (.28 + rnd() * .1), t2 = T * (.62 + rnd() * .08), run = Math.max(1.3, shift / 2.4);
      if (T * .24 < run + .3) continue;
      push(0, s0, 'fire', { target: foe.id });
      push(t1, s0, 'move');
      push(t1 + run, a, 'fire', { target: foe.id });
      push(t2, a, 'move');
      push(t2 + Math.max(1.3, 2.5 / 2.4), b, 'prone', { target: foe.id, ...(u.count >= 6 ? { losses: Math.min(2, Math.floor(u.count * .12)) || 1 } : {}) });
      if (keys.length < 5) continue;
    } else if (u.count >= 3) {
      // cảnh yên: đi tuần chậm sang bên rồi quay lại gần chỗ cũ
      const side = rnd() < .5 ? -1 : 1, v = 1.1, t1 = T * .06 + rnd() * .8, pause = 1.2 + rnd() * 1.2;
      const len = Math.min(5 + rnd() * 3, Math.max(0, (T * .88 - t1 - pause) * v / 2.3));
      if (len < 2.5) continue;
      const a = [s0[0] + perp[0] * side * len, s0[1] + perp[1] * side * len], b = [s0[0] + perp[0] * side * len * .2 + dir[0] * 2, s0[1] + perp[1] * side * len * .2 + dir[1] * 2];
      const t2 = t1 + len / v, t3 = t2 + pause, t4 = t3 + dist(a, b) / v;
      push(0, s0, 'hold'); push(t1, s0, 'move'); push(t2, a, 'hold'); push(t3, a, 'move'); push(t4, b, 'hold');
      if (keys.length < 4) continue;
    } else continue;
    const before = u.keys; u.keys = keys;
    if (!legal(u, units, secs)) { u.keys = before; continue; }   // sai luật bộ soát (đi quá nhanh, tiến mà không lại gần…): bỏ, giữ mốc gốc
    done.set(u, before); notes.push(`${u.id}: ${keys.length} mốc, đi ${Math.round(pathLen(u))} m`);
  }
  for (let n = 0; n < 3; n++) {   // đơn vị khác đổi chỗ sau có thể làm hỏng luật «tiến lại gần»: đơn vị nào sai thì trả về mốc gốc
    const bad = [...done.keys()].filter(u => !legal(u, units, secs));
    if (!bad.length) break;
    for (const u of bad) { u.keys = done.get(u); done.delete(u); }
  }
  if (!done.size) return plan;
  const out = { ...plan, units };
  Object.defineProperty(out, '__motion', { value: notes });   // không liệt kê: bộ soát cấm thuộc tính lạ
  return out;
}
