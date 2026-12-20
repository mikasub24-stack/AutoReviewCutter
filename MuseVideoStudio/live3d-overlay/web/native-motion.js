// Dàn diễn biến cho trận đánh mà kịch bản viết quá nghèo (AI thường chỉ ghi 2 đơn vị, 2–4 mốc, hai bên đứng nguyên một chỗ suốt cảnh).
// Hàm thuần (không THREE), chạy trước khi dựng trận: trả về BẢN SAO kế hoạch với thêm mốc; kế hoạch gốc không bị sửa.
//
// Mỗi cảnh một CÁCH ĐÁNH riêng (war.tactic do kịch bản chọn theo đúng trận; không ghi thì đoán từ war.action / war.battle):
//   assault   một bên tiến theo đợt: do thám bò lên, cánh trái bật lên trong khi cánh phải bắn yểm hộ, rồi cánh phải tiến,
//             bên giữ đổi chỗ bắn, quân dự bị chạy lên chặn, thương vong dần; kết cục: chọc thủng / bị đẩy lui / cầm cự
//   defense   như assault nhưng bên mình là bên giữ và giữ được (địch bị đẩy lui)
//   barrage   pháo dọn đường (nổ liên tiếp, khói che) rồi bộ binh mới xung phong
//   counter   địch tiến lên bị chặn, rồi bên giữ phản công đẩy địch lùi
//   relief    bên giữ bị ép, quân tiếp viện từ phía sau chạy lên vào lúc nguy nhất
//   meeting   hai bên cùng tiến vào giữa, đụng độ, một cánh vòng bên sườn, một bên vỡ trận
//   ambush    một bên nằm im hai bên sườn, đoàn quân đi vào rồi mới nổ súng đồng loạt
//   flank     một cánh ghìm chính diện, cánh kia vòng ra sau lưng bắn vào
//   delay     vừa đánh vừa lui: nửa này bắn thì nửa kia lui, bên kia đuổi theo từng đợt
//   recon     (cảnh yên) tổ nhỏ bò lên quan sát rồi quay về; nếu địch ở gần thì bị phát hiện
// Đơn vị bị chia nhỏ (cánh trái / cánh phải / trinh sát / dự bị) giữ ĐÚNG chỗ đứng cũ của từng người, tổng quân số không đổi.
// Mọi mốc sinh ra tuân đúng luật của native-validate.js (đi phải đi thật, tiến công phải lại gần mục tiêu, tốc độ dưới sức bộ binh, ≤14 mốc).
import { slot } from './native-battle-plan.js';

const SPEED_MAX = 3.6;         // m/s: bộ binh chạy bộ có súng, thấp hơn nhiều so với trần 7 m/s của bộ soát
const STATIC_PATH = 10;        // đi dưới ngần này mét cả cảnh thì coi là đứng yên
const MIN_SECS = 5;            // cảnh ngắn hơn không dàn thêm
const MIN_TACTIC_SECS = 14;    // dưới ngần này không đủ chỗ cho các giai đoạn: dùng cách dàn đơn giản
export const TACTICS = ['assault', 'defense', 'barrage', 'counter', 'relief', 'meeting', 'ambush', 'flank', 'delay', 'recon'];

const hash = s => { let h = 2166136261; for (const c of String(s)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
const rngOf = seed => { let s = seed >>> 0 || 1; return () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296; };
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const lerp = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
const round1 = v => Math.round(v * 10) / 10;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const norm = v => { const d = Math.hypot(v[0], v[1]) || 1; return [v[0] / d, v[1] / d]; };
const neg = v => [-v[0], -v[1]];
const mv = (p, f, fa, l, la) => [p[0] + fa[0] * f + la[0] * l, p[1] + fa[1] * f + la[1] * l];   // p + tiến f theo fa + sang bên l theo la
const pathLen = u => { let d = 0; for (let i = 0; i + 1 < u.keys.length; i++) d += dist(u.keys[i].at, u.keys[i + 1].at); return d; };
const FIGHT = new Set(['fire', 'advance', 'prone', 'fall', 'retreat']);

const posAt = (u, p) => {
  const k = u.keys; if (p <= k[0].p) return k[0].at; if (p >= k[k.length - 1].p) return k[k.length - 1].at;
  let i = 0; while (k[i + 1].p < p) i++;
  return lerp(k[i].at, k[i + 1].at, (p - k[i].p) / (k[i + 1].p - k[i].p));
};
// Cùng luật với checkBattle trong native-validate.js. Trả về null nếu hợp lệ, ngược lại {i, kind}: mốc sai và loại lỗi
// ('adv' tiến mà không lại gần, 'ret' lùi mà không xa ra: sửa được bằng cách đổi thành «move»; 'bad': không sửa được).
function why(u, units, secs) {
  const keys = u.keys; if (!keys.length || keys.length > 14 || keys[0].p !== 0) return { i: 0, kind: 'bad' };
  let lost = 0;
  for (let i = 0; i < keys.length; i++) {
    const k = keys[i];
    if (!(k.p >= 0 && k.p <= 100) || (i && k.p <= keys[i - 1].p)) return { i, kind: 'bad' };
    if (k.losses != null) { if (!Number.isInteger(k.losses) || k.losses < 1) return { i, kind: 'bad' }; lost += k.losses; }
    if (k.target) { const tg = units.find(o => o.id === k.target); if (!tg || tg.side === u.side) return { i, kind: 'bad' }; }
    if ((k.do === 'fire' || k.do === 'advance') && !k.target) return { i, kind: 'bad' };
    if (i + 1 >= keys.length) break;
    const c = keys[i + 1], d = dist(k.at, c.at), moving = k.do === 'move' || k.do === 'advance' || k.do === 'retreat';
    if (!moving && d > .5) return { i, kind: 'bad' };
    if (moving) {
      if (d < 1) return { i, kind: 'bad' };
      if (d / ((c.p - k.p) / 100 * secs) > SPEED_MAX) return { i, kind: 'bad' };
      const tg = k.target && units.find(o => o.id === k.target);
      if (tg && k.do === 'advance' && dist(posAt(tg, c.p), c.at) >= dist(posAt(tg, k.p), k.at) - 1) return { i, kind: 'adv' };
      if (k.do === 'retreat') {
        if (tg) { if (dist(posAt(tg, c.p), c.at) <= dist(posAt(tg, k.p), k.at) + 1) return { i, kind: 'ret' }; }
        else { const foes = units.filter(o => o.side !== u.side), near = (q, p) => Math.min(...foes.map(o => dist(posAt(o, p), q))); if (near(c.at, c.p) <= near(k.at, k.p) + 1) return { i, kind: 'ret' }; }
      }
    }
  }
  return lost <= u.count ? null : { i: keys.length - 1, kind: 'bad' };
}
const legal = (u, units, secs) => !why(u, units, secs);
// Sửa nhẹ: tiến/lùi sai hướng do đối phương đổi chỗ thì đổi thành «move» (đi thật, không ràng buộc hướng); sai khác thì bỏ cả đội hình.
function repair(groups, all, secs) {
  for (let pass = 0; pass < 3; pass++) {
    let any = false;
    for (const u of groups) for (let g = 0; g < 10; g++) {
      const w = why(u, all, secs); if (!w) break;
      if (w.kind === 'bad') return false;
      u.keys[w.i].do = 'move'; delete u.keys[w.i].target; any = true;
    }
    if (!any) break;
  }
  return groups.every(u => legal(u, all, secs));
}

export function pathOf(unit) { return pathLen(unit); }

// ---------- chia đơn vị thành các nhóm giữ nguyên chỗ đứng từng người ----------
// counts: quân số từng nhóm theo thứ tự từ trái sang phải của hàng (người số 0 ở bên trái nhìn về phía địch); fd: hướng nhìn về phía địch (vectơ đơn vị)
function carve(u, counts, names, fd, taken, keep = 0) {
  const n = u.count, yaw = Math.atan2(fd[0], fd[1]), st = u.keys[0].at, out = []; let j0 = 0;
  const mean = (unit, a, b, nn) => { let sx = 0, sz = 0; for (let j = a; j < b; j++) { const [ox, oz] = slot(unit, j, nn, yaw); sx += ox; sz += oz; } return [sx / (b - a), sz / (b - a)]; };
  counts.forEach((cnt, i) => {
    const part = { id: i === keep ? u.id : '', side: u.side, kind: u.kind, count: cnt, ...(u.formation ? { formation: u.formation } : {}), ...(u.spacing != null ? { spacing: u.spacing } : {}), ...(u.label ? { label: u.label } : {}), keys: [] };
    const mo = mean(u, j0, j0 + cnt, n), mn = mean(part, 0, cnt, cnt);
    part.start = [round1(st[0] + mo[0] - mn[0]), round1(st[1] + mo[1] - mn[1])];
    if (i !== keep) { let id = (u.id.slice(0, 30) + '_' + names[i]).slice(0, 36), q = 2; while (taken.has(id)) id = (u.id.slice(0, 28) + '_' + names[i] + q++).slice(0, 36); part.id = id; }
    else part.id = u.id;
    taken.add(part.id); j0 += cnt; out.push(part);
  });
  return out;
}

// ---------- đường đi của một nhóm: chuỗi đoạn, mỗi đoạn là một mốc ----------
function Route(T, start, face) {
  const segs = []; let t = 0, pos = start;
  const r = {
    get t() { return t; }, get pos() { return pos; },
    wait(t1, doo = 'hold', ex = {}) { if (t1 - t > .3) { segs.push({ t0: t, at: pos, do: doo, ...ex }); t = t1; } return r; },
    go(to, doo, ex = {}, dur = 3) {
      const d = dist(pos, to); if (d < 1.05) return r;
      dur = Math.max(dur, d / 3.3, 1.1); segs.push({ t0: t, at: pos, do: doo, ...ex }); t += dur; pos = to; return r;
    },
    end(doo = 'hold', ex = {}) {
      if (T * .985 - t > .3) { segs.push({ t0: t, at: pos, do: doo, ...ex }); t = T; }
      else if (t > T * 1.001) return null;
      else { const last = segs[segs.length - 1]; if (last) { last.do = doo; Object.assign(last, ex); } }   // hết giờ: mốc cuối chuyển sang trạng thái kết
      const keys = []; let prev = -1;
      for (const s of segs) {
        const p = clamp(round1(s.t0 / T * 100), 0, 99.5); if (p <= prev) continue;
        const { t0, ...k } = s; keys.push({ p, ...k }); prev = p;
      }
      if (!keys.length) return null; keys[0].p = 0;
      const l = keys[keys.length - 1]; keys.push({ p: 100, at: l.at, do: ['move', 'advance', 'retreat'].includes(l.do) ? 'hold' : l.do, ...(l.target ? { target: l.target } : {}) });
      keys.forEach(k => { k.at = [round1(k.at[0]), round1(k.at[1])]; });
      if (face && !['move', 'advance', 'retreat'].includes(keys[0].do)) keys[0].face = [round1(face[0]), round1(face[1])];
      return keys.length > 14 ? null : keys;
    },
  };
  return r;
}

// ---------- bối cảnh chung cho các cách đánh ----------
function makeCtx(units, T, war, hint, rnd) {
  const taken = new Set(units.map(u => u.id));
  const mainOf = sd => units.filter(u => u.side === sd && u.kind === 'infantry' && u.count >= 4 && !u.keys.some(k => k.high != null || k.cover != null) && pathLen(u) < STATIC_PATH).sort((a, b) => b.count - a.count)[0] || null;
  const foeOf = (u) => mainOf(u.side === 'a' ? 'b' : 'a') || units.filter(o => o.side !== u.side && o.kind === 'infantry').sort((a, b) => b.count - a.count)[0] || units.find(o => o.side !== u.side) || null;
  return { units, T, war, hint, rnd, taken, mainOf, foeOf, pre: !!(hint && hint.pre), f: x => x * T };
}
// kết cục của cảnh: do kịch bản ghi (war.result: breach | repulse | stall), không ghi thì theo hành động của phe mình
function resultOf(X, att) {
  const r = String((X.war && X.war.result) || ''); if (/^(breach|repulse|stall)$/.test(r)) return r;
  const act = X.war && X.war.action;
  if (act === 'attack') return att === 'a' ? 'breach' : 'repulse';
  if (act === 'defend') return att === 'a' ? 'breach' : 'repulse';
  return ['breach', 'repulse', 'stall'][hash(X.units.map(u => u.id).join() + X.T) % 3];
}
const share = (n, ...fr) => { const a = fr.map(f => Math.max(1, Math.round(n * f))); let s = a.reduce((x, y) => x + y, 0); while (s > n) { const i = a.indexOf(Math.max(...a)); a[i]--; s--; } a[a.length - 1] += n - s; return a; };
const lossSched = (u, ...n) => { let left = Math.max(0, Math.floor(u.count * .45)); return n.map(x => { const v = Math.min(x, left); left -= v; return v; }); };
const L = (v) => (v > 0 ? { losses: v } : {});

// ---------- các cách đánh ----------
// Kết quả mỗi cách: { groups: [{orig, parts: [unit...]}], events: [...] } hoặc null nếu không đủ chỗ.
function assault(X, o) {
  const { T, f, rnd } = X, att = X.mainOf(o.att), defU = X.foeOf(att);
  if (!att || !defU) return null;
  const A0 = att.keys[0].at, B0 = defU.keys[0].at, D = dist(A0, B0), fa = norm([B0[0] - A0[0], B0[1] - A0[1]]), la = [-fa[1], fa[0]];
  const F = clamp(D - 9.5, 0, 22), legs = F >= 7 ? 2 : F >= 3.5 ? 1 : 0, W = clamp(D * .3, 5, 13), result = o.result || resultOf(X, o.att);
  if (att.count < 4 || D < 11) return null;
  const nS = o.scouts !== false && att.count >= 9 && D >= 15 ? (att.count >= 14 ? 3 : 2) : 0, rest = att.count - nS, nL = Math.ceil(rest / 2), nR = rest - nL;
  const ap = nS ? carve(att, [nL, nS, nR], ['l', 'sc', 'r'], fa, X.taken) : carve(att, [nL, nR], ['l', 'r'], fa, X.taken);
  const [gl, gs, gr] = nS ? ap : [ap[0], null, ap[1]];
  // bên giữ: thân chính + quân dự bị phía sau
  const defIsMain = defU === X.mainOf(defU.side), nRv = defIsMain && defU.count >= 8 ? Math.max(2, Math.round(defU.count * (o.reserve === 'relief' ? .3 : .22))) : 0;
  const dp = nRv ? carve(defU, [defU.count - nRv, nRv], ['d', 'rv'], neg(fa), X.taken) : null;
  const gd = dp ? dp[0] : defU, rv = dp ? dp[1] : null, Dn = gd.id;
  const away = neg(fa), side = rnd() < .5 ? 1 : -1;     // bên giữ dịch về phía cánh nào trước
  const tg = x => x.id;
  const dstart = p => (p === gd ? (dp ? gd.start : B0) : p.start);
  const fire = (r, t1, target, ex = {}) => r.wait(t1, 'fire', { target, ...ex });
  // --- hai cánh tiến công
  const open = o.barrage ? .46 : .17, bL = legs === 2 ? [[.27, .39], [.49, .60]] : legs === 1 ? [[.38, .52]] : [], bR = legs === 2 ? [[.58, .69], [.77, .87]] : legs === 1 ? [[.60, .74]] : [];
  const step = (g, bounds, sgn, lastFrac) => {
    const r = Route(T, g.start, [g.start[0] + fa[0] * 30, g.start[1] + fa[1] * 30]); let pos = g.start;
    r.wait(f(open), 'hold');
    bounds.forEach(([a, b], i) => {
      fire(r, f(a), Dn);
      const fr = (i + 1) / bounds.length * lastFrac, to = mv(g.start, F * fr, fa, sgn * W * (.45 + .55 * Math.min(1, fr * 1.1)), la);   // hai cánh càng gần càng dạt ra hai bên để vây
      r.go(to, 'advance', { target: Dn }, f(b - a));
    });
    return r;
  };
  const rL = step(gl, bL, +1, .92), rR = step(gr, bR, -1, .92);
  // kết cục
  const tR = o.counterFlag ? .7 : .84, tail = (r, mode, g) => {
    if (mode === 'breach') { r.wait(f(.86), 'fire', { target: Dn }); if (F >= 5) r.go(mv(r.pos, 3.2, fa, (g === gl ? -1 : 1) * W * .35, la), 'advance', { target: Dn }, f(.1)); return r.end('fire', { target: Dn }); }   // ôm vào từ hai sườn
    if (mode === 'repulse') { r.wait(f(tR + rnd() * .03), 'fire', { target: Dn, ...L(lossSched(g, 1)[0]) }); r.go(mv(r.pos, -5.5, fa, g === gl ? .6 : -.6, la), 'retreat', { target: Dn }, f(.1)); return r.end('fire', { target: Dn, ...L(lossSched(g, 0, 1)[1]) }); }
    return r.end('fire', { target: Dn });
  };
  const kL = tail(rL, result, gl), kR = tail(rR, result, gr);
  // --- trinh sát: bò lên trước, nằm quan sát (cánh trái chỉ bật lên sau khi họ báo)
  let kS = null;
  if (gs) {
    const vant = mv(gs.start, clamp(F * .55, 4, 9), fa, side * 1.5, la), r = Route(T, gs.start, [gs.start[0] + fa[0] * 30, gs.start[1] + fa[1] * 30]);
    r.wait(f(.05), 'hold').go(vant, 'move', {}, f(.16)).wait(f(.36), 'prone', { target: Dn }).wait(f(.58), 'prone', { target: Dn }).wait(f(.99), 'fire', { target: Dn });
    kS = r.end('fire', { target: Dn });
  }
  // --- bên giữ: bắn, đổi chỗ theo hướng cánh đang áp sát, mất người dần
  const d0 = dstart(gd), shiftL = mv(d0, 0, fa, side * 5.2, la), shiftR = mv(d0, 0, fa, -side * 5.2, la);
  const [l1, l2, l3] = lossSched(gd, 1, Math.min(2, Math.floor(gd.count * .15) || 1), 1);
  const rd = Route(T, d0, [d0[0] + away[0] * 0 - fa[0] * 30, d0[1] - fa[1] * 30]);
  rd.wait(f(o.barrage ? .07 : .12), 'hold');
  if (o.barrage) rd.wait(f(.44), 'prone', L(l1));     // nằm nép dưới pháo
  fire(rd, f(.30), gl.id).go(shiftL, 'move', {}, 2.2).wait(f(.50), 'fire', { target: gl.id, ...L(o.barrage ? 0 : l1) });
  if (o.counterFlag) rd.wait(f(.56), 'fire', { target: gl.id }).go(mv(rd.pos, 5, fa, 0, la), 'advance', { target: gr.id }, f(.12)).wait(f(.76), 'fire', { target: gr.id, ...L(l2) });
  else rd.wait(f(.58), 'fire', { target: gl.id }).wait(f(.76), 'fire', { target: gr.id, ...L(l2) });   // quay súng sang cánh thứ hai, không chạy qua chạy lại
  let kD;
  if (o.counterFlag) kD = rd.end('fire', { target: gr.id, ...L(l3) });
  else if (result === 'breach') { rd.wait(f(.84), 'fire', { target: gr.id, ...L(l3) }); rd.go(mv(rd.pos, -6, fa, 0, la), 'retreat', { target: gr.id }, f(.1)); kD = rd.end('prone', { target: gr.id }); }
  else kD = rd.end('fire', { target: gr.id, ...L(l3) });
  // --- quân dự bị chạy lên chặn (hoặc tiếp viện từ xa)
  let kRv = null;
  if (rv) {
    const relief = o.reserve === 'relief', back = relief ? 15 : 10;
    rv.start = mv(rv.start, back, fa, 0, la);
    const meet = mv(d0, 1.8, fa, (side > 0 ? 1 : -1) * 4.5, la), r = Route(T, rv.start, [rv.start[0] + fa[0] * 30, rv.start[1] + fa[1] * 30]);
    r.wait(f(relief ? .46 : .36), 'hold').go(meet, 'move', {}, f(.14));
    if (o.counterFlag) r.wait(f(.62), 'fire', { target: gr.id }).go(mv(meet, 4.5, fa, 0, la), 'advance', { target: gr.id }, f(.12)).wait(f(.99), 'fire', { target: gr.id });
    else r.wait(f(.99), 'fire', { target: gr.id });
    kRv = r.end('fire', { target: gl.id });
  }
  // --- phản công (chỉ khi bị chặn): bên giữ đẩy ngược lên
  const res = [[att, [[gl, kL], ...(gs ? [[gs, kS]] : []), [gr, kR]]], [defU, dp ? [[gd, kD], [rv, kRv]] : [[defU, kD]]]];
  const events = [];
  if (o.barrage && !X.pre) {
    for (let i = 0; i < 5; i++) events.push({ p: round1(5 + i * 7.5), kind: 'shell', at: [round1(B0[0] + (rnd() - .5) * 8 - fa[0] * (i % 2) * 2), round1(B0[1] + (rnd() - .5) * 8 - fa[1] * (i % 2) * 2)], radius: 6, count: 3 + (i % 2) });
    events.push({ p: 41, kind: 'smoke', at: [round1((A0[0] + B0[0]) / 2), round1((A0[1] + B0[1]) / 2)], radius: 8, count: 4 });
  }
  return { res, events, att, def: defU };
}

function meeting(X, o) {
  const { T, f, rnd } = X, A = X.mainOf('a'), B = X.mainOf('b');
  if (!A || !B || A.count < 5 || B.count < 5) return null;
  const A0 = A.keys[0].at, B0 = B.keys[0].at, D = dist(A0, B0), ax = norm([B0[0] - A0[0], B0[1] - A0[1]]);
  if (D < 18) return null;
  const win = o.win || (X.war && X.war.action === 'retreat' ? 'b' : X.war && X.war.action === 'attack' ? 'a' : rnd() < .5 ? 'a' : 'b');
  const e = clamp((D - Math.max(10, D * .4)) / 2, 3, 12), taken = X.taken;
  const mk = (u, fa) => { const [n1, n2] = share(u.count, .6, .4); return carve(u, [n1, n2], ['w', 'x'], fa, taken); };
  const pa = mk(A, ax), pb = mk(B, neg(ax)), sides = [[A, pa, ax], [B, pb, neg(ax)]];
  const winner = win === 'a' ? 0 : 1, res = [], flank = rnd() < .5 ? 1 : -1;
  const out = sides.map(([u, [w1, w2], fa], si) => {
    const la = [-fa[1], fa[0]], foe = sides[1 - si][1], won = si === winner, tgt = foe[0].id, tgt2 = foe[1].id;
    const build = (g, lag, flankRole) => {
      const r = Route(T, g.start, [g.start[0] + fa[0] * 30, g.start[1] + fa[1] * 30]);
      r.wait(f(.08 + lag), 'hold');
      r.go(mv(g.start, e * .55, fa, 0, la), 'advance', { target: tgt }, f(.11)).wait(f(.27 + lag / 2), 'fire', { target: tgt });
      r.go(mv(g.start, e, fa, 0, la), 'advance', { target: tgt }, f(.1)).wait(f(.42), 'fire', { target: tgt, ...L(!won ? lossSched(g, 1)[0] : 0) });
      if (won && flankRole) { r.go(mv(r.pos, 3, fa, flank * 7.5, la), 'move', {}, f(.14)).wait(f(.66), 'fire', { target: tgt2 }); }
      else r.wait(f(.62), 'fire', { target: won ? tgt : tgt, ...L(!won ? lossSched(g, 0, 1)[1] : 0) });
      if (won) { r.wait(f(.8), 'fire', { target: tgt }); if (!flankRole) r.go(mv(r.pos, 3.2, fa, 0, la), 'advance', { target: tgt }, f(.12)); return r.end('fire', { target: flankRole ? tgt2 : tgt }); }
      r.wait(f(lag ? .74 : .70), 'fire', { target: tgt, ...L(lossSched(g, 0, 0, 1)[2]) }).go(mv(r.pos, -7.5 - lag * 8, fa, (flankRole ? -1 : 1) * 1.5, la), 'retreat', { target: tgt }, f(.15));
      return r.end('fire', { target: tgt });
    };
    return [u, [[w1, build(w1, 0, false)], [w2, build(w2, .03, true)]]];
  });
  return { res: out, events: [], att: A, def: B };
}

function ambush(X, o) {
  const { T, f, rnd } = X, zId = o.amb || (X.war && /^(attack|march|cross)$/.test(X.war.action) ? 'b' : 'a'), Z = X.mainOf(zId), Y = X.mainOf(zId === 'a' ? 'b' : 'a');
  if (!Z || !Y || Z.count < 5 || Y.count < 5) return null;
  const Z0 = Z.keys[0].at, Y0 = Y.keys[0].at, D = dist(Z0, Y0), fz = norm([Y0[0] - Z0[0], Y0[1] - Z0[1]]), fy = neg(fz), lz = [-fz[1], fz[0]], ly = [-fy[1], fy[0]];
  const F = clamp(D - 13, 0, 26); if (D < 19 || F < 6) return null;
  const zp = carve(Z, share(Z.count, .5, .5), ['h', 'k'], fz, X.taken), yp = carve(Y, share(Y.count, .55, .45), ['f', 'r'], fy, X.taken);
  const [h1, h2] = zp, [yf, yr] = yp, trig = .42;
  // đoàn quân hành quân vào bẫy theo hàng dọc
  yp.forEach(g => { g.formation = 'column'; });
  const [la1, la2] = lossSched(yf, 2, 1);
  const rf = Route(T, yf.start, null).go(mv(yf.start, F, fy, 0, ly), 'move', {}, f(trig - .02));
  rf.wait(f(trig + .05), 'hold', L(la1)).wait(f(.62), 'prone', { target: h1.id, ...L(la2) }).wait(f(.99), 'prone', { target: h1.id });
  const rr = Route(T, yr.start, null).go(mv(yr.start, F - 5.5, fy, 0, ly), 'move', {}, f(trig - .02));
  rr.wait(f(trig + .06), 'hold').go(mv(rr.pos, -5.5, fy, 2.5, ly), 'retreat', { target: h2.id }, f(.12)).wait(f(.99), 'prone', { target: h2.id });
  const lz1 = lossSched(yr, 0, 1, 1);
  // bên phục kích: nằm im, nổ súng đồng loạt, rồi một cánh bật lên dồn tới
  const kh1 = Route(T, h1.start, [h1.start[0] + fz[0] * 30, h1.start[1] + fz[1] * 30]).wait(f(trig), 'prone').wait(f(.99), 'fire', { target: yf.id });
  const h2r = Route(T, h2.start, [h2.start[0] + fz[0] * 30, h2.start[1] + fz[1] * 30]).wait(f(trig), 'prone').wait(f(.62), 'fire', { target: yr.id });
  h2r.go(mv(h2.start, clamp(F * .3, 3.5, 8), fz, 1.5, lz), 'advance', { target: yf.id }, f(.12)).wait(f(.84), 'fire', { target: yf.id }).go(mv(h2r.pos, 3.5, fz, 0, lz), 'advance', { target: yf.id }, f(.1));
  void lz1; void rnd;
  return { res: [[Z, [[h1, kh1.end('fire', { target: yf.id })], [h2, h2r.end('fire', { target: yf.id })]]], [Y, [[yf, rf.end('prone', { target: h1.id })], [yr, rr.end('prone', { target: h2.id, ...L(lz1[1]) })]]]], events: [], att: Z, def: Y };
}

function flank(X, o) {
  const { T, f, rnd } = X, att = X.mainOf(o.att), defU = att && X.foeOf(att);
  if (!att || !defU || att.count < 6 || defU.count < 4) return null;
  const A0 = att.keys[0].at, B0 = defU.keys[0].at, D = dist(A0, B0), fa = norm([B0[0] - A0[0], B0[1] - A0[1]]), la = [-fa[1], fa[0]];
  if (D < 16) return null;
  const side = rnd() < .5 ? 1 : -1, F = clamp(D - 9.5, 0, 14);
  const [pin, hook] = carve(att, share(att.count, .55, .45), ['p', 'h'], fa, X.taken);
  const defIsMain = defU === X.mainOf(defU.side), dp = defIsMain && defU.count >= 6 ? carve(defU, share(defU.count, .65, .35), ['d', 'g'], neg(fa), X.taken) : null;
  const gd = dp ? dp[0] : defU, guard = dp ? dp[1] : null, tgt = gd.id;
  // cánh vòng đi ngoài mút hàng địch (hàng 14 người dài ~30 m): tới sườn rồi bắn dọc hàng, không đi xuyên qua đội hình
  const hw = (defU.count - 1) * (defU.spacing ?? 2.2) / 2 + 6, lam = p => (p[0] - A0[0]) * la[0] + (p[1] - A0[1]) * la[1];
  const at = (fw, lam1) => { const p = mv(A0, fw, fa, lam1, la); return p; };
  const sd = lam(hook.start) >= 0 ? 1 : -1, way1 = at(clamp(D * .42, 5, 14), sd * hw), way2 = at(D - 1.5, sd * (hw + 1));   // vòng về phía mút hàng gần mình nhất
  if (dist(hook.start, way1) + dist(way1, way2) > T * .5 * 3.0) return null;   // không đủ giờ để vòng
  const rH = Route(T, hook.start, [hook.start[0] + fa[0] * 30, hook.start[1] + fa[1] * 30]).wait(f(.1), 'hold').go(way1, 'move', {}, f(.24)).go(way2, 'move', {}, f(.2)).wait(f(.99), 'fire', { target: tgt });
  const rP = Route(T, pin.start, [pin.start[0] + fa[0] * 30, pin.start[1] + fa[1] * 30]).wait(f(.14), 'hold').wait(f(.5), 'fire', { target: tgt });
  rP.go(mv(pin.start, clamp(F * .4, 2.5, 6), fa, 0, la), 'advance', { target: tgt }, f(.1)).wait(f(.99), 'fire', { target: tgt });
  const [l1, l2] = lossSched(gd, 1, 2);
  const rD = Route(T, gd.start || B0, [B0[0] - fa[0] * 30, B0[1] - fa[1] * 30]).wait(f(.15), 'hold').wait(f(.62), 'fire', { target: pin.id, ...L(l1) }).wait(f(.99), 'fire', { target: hook.id, ...L(l2) });
  const dk = rD.end('prone', { target: hook.id });
  let kg = null;
  if (guard) { const rg = Route(T, guard.start, [guard.start[0] - fa[0] * 30, guard.start[1] - fa[1] * 30]).wait(f(.15), 'hold').wait(f(.6), 'fire', { target: pin.id }); kg = rg.end('fire', { target: hook.id }); }
  return { res: [[att, [[pin, rP.end('fire', { target: tgt })], [hook, rH.end('fire', { target: tgt })]]], [defU, dp ? [[gd, dk], [guard, kg]] : [[defU, dk]]]], events: [], att, def: defU };
}

function delay(X, o) {
  const { T, f, rnd } = X, rId = o.ret || 'a', Rn = X.mainOf(rId), P = Rn && X.foeOf(Rn);
  if (!Rn || !P || Rn.count < 6 || P.count < 6) return null;
  const R0 = Rn.keys[0].at, P0 = P.keys[0].at, D = dist(R0, P0), fr = norm([R0[0] - P0[0], R0[1] - P0[1]]), fp = neg(fr), lr = [-fp[1], fp[0]];
  if (D < 14) return null;
  const rp = carve(Rn, share(Rn.count, .5, .5), ['a', 'b'], fp, X.taken), pp = carve(P, share(P.count, .5, .5), ['a', 'b'], fr, X.taken);
  const [r1, r2] = rp, [p1, p2] = pp, step = 5.2;
  const depth = (k) => mv(R0, k * step, fr, 0, lr);
  const mkR = (g, firstRetreat) => { const r = Route(T, g.start, [g.start[0] + fp[0] * 30, g.start[1] + fp[1] * 30]); r.wait(f(.08), 'hold');
    for (let c = 0; c < 3; c++) { const retreatNow = firstRetreat ? c % 2 === 0 : c % 2 === 1; if (retreatNow) { r.go(mv(r.pos, step * 1.6, fr, 0, lr), 'retreat', { target: p1.id }, f(.12)).wait(f(.26 + c * .22), 'fire', { target: p2.id }); } else r.wait(f(.2 + c * .22), 'fire', { target: p1.id }); }
    return r; };
  void depth;
  const a = mkR(r1, false), b = mkR(r2, true), [q1, q2] = lossSched(r1, 1, 1), [q3] = lossSched(r2, 1);
  const mkP = (g, first) => { const r = Route(T, g.start, [g.start[0] + fr[0] * 30, g.start[1] + fr[1] * 30]); r.wait(f(.14), 'hold');
    for (let c = 0; c < 3; c++) { if (first ? c % 2 === 0 : c % 2 === 1) r.go(mv(r.pos, step * 1.3, fr, 0, lr), 'advance', { target: r1.id }, f(.14)).wait(f(.3 + c * .22), 'fire', { target: r1.id }); else r.wait(f(.26 + c * .22), 'fire', { target: r2.id }); }
    return r; };
  const c1 = mkP(p1, true), c2 = mkP(p2, false);
  void rnd; void o;
  const ka = a.end('fire', { target: p1.id, ...L(q1 ? 1 : 0) }), kb = b.end('fire', { target: p2.id, ...L(q3 ? 1 : 0) });
  void q2;
  return { res: [[Rn, [[r1, ka], [r2, kb]]], [P, [[p1, c1.end('fire', { target: r1.id })], [p2, c2.end('fire', { target: r2.id })]]]], events: [], att: P, def: Rn };
}

function recon(X, o) {
  const { T, f, rnd } = X, zId = o.scout || (rnd() < .6 ? 'a' : 'b'), Z = X.mainOf(zId), E = Z && X.foeOf(Z);
  if (!Z || !E || Z.count < 6) return null;
  const Z0 = Z.keys[0].at, E0 = E.keys[0].at, D = dist(Z0, E0), fa = norm([E0[0] - Z0[0], E0[1] - Z0[1]]), la = [-fa[1], fa[0]];
  if (D < 12) return null;
  const nS = Z.count >= 12 ? 3 : 2, [sc, main] = carve(Z, [nS, Z.count - nS], ['sc', 'm'], fa, X.taken, 1);   // thân chính giữ id gốc (địch nhắm vào đó); tổ trinh sát lấy id mới
  const side = rnd() < .5 ? 1 : -1, V = mv(sc.start, clamp(D * .5, 4, 11), fa, side * 2.2, la), spotted = o.spotted ?? (X.war && X.war.enemy === 'close');
  const r = Route(T, sc.start, [sc.start[0] + fa[0] * 30, sc.start[1] + fa[1] * 30]);
  r.wait(f(.07), 'hold').go(mv(sc.start, clamp(D * .25, 2.5, 5), fa, side * 1, la), 'move', {}, f(.2)).go(V, 'move', {}, f(.2)).wait(f(spotted ? .66 : .62), 'prone');
  const ks = spotted ? r.go(mv(V, -7, fa, side * 1, la), 'retreat', { target: E.id }, f(.2)).end('fire', { target: E.id, ...L(lossSched(sc, 1)[0]) }) : r.go(mv(sc.start, 1.2, fa, -side * 1.5, la), 'move', {}, f(.24)).end('hold');
  const rm = Route(T, main.start, [main.start[0] + fa[0] * 30, main.start[1] + fa[1] * 30]).wait(f(.1), 'hold');
  rm.go(mv(main.start, 2.4, fa, side * 3, la), 'move', {}, f(.3));
  if (spotted) rm.wait(f(.68), 'hold').wait(f(.99), 'fire', { target: E.id });
  const km = rm.end(spotted ? 'fire' : 'hold', spotted ? { target: E.id } : {});
  const evs = [];
  const res = [[Z, [[sc, ks], [main, km]]]];
  if (spotted) {   // địch đang đi lại, tuần canh; thấy tổ trinh sát thì quay súng bắn
    const re = Route(T, E0, [E0[0] - fa[0] * 30, E0[1] - fa[1] * 30]).wait(f(.08), 'hold').go(mv(E0, 0, fa, -side * 4, la), 'move', {}, f(.16)).wait(f(.4), 'hold').go(mv(E0, -1, fa, 0, la), 'move', {}, f(.16)).wait(f(.68), 'hold').wait(f(.99), 'fire', { target: sc.id });
    res.push([E, [[E, re.end('fire', { target: sc.id })]]]);
  }
  return { res, events: evs, att: Z, def: E, quiet: !spotted };
}

const PLAYBOOK = {
  assault: (X, o) => assault(X, { ...o }),
  defense: (X, o) => assault(X, { ...o, result: 'repulse' }),
  barrage: (X, o) => assault(X, { ...o, barrage: true, result: o.result || 'breach' }),
  relief: (X, o) => assault(X, { ...o, reserve: 'relief', result: o.result || 'repulse', scouts: false }),
  counter: (X, o) => assault(X, { ...o, result: 'repulse', counterFlag: true, scouts: false }),
  meeting, ambush, flank, delay, recon,
};

// chọn cách đánh: kịch bản ghi war.tactic thì theo đó; không ghi thì đoán từ hành động của phe mình, mỗi cảnh một kiểu (băm theo cảnh)
function chooseTactic(X, combat, units) {
  const w = X.war || {}, t = String(w.tactic || '');
  if (TACTICS.includes(t)) return { t, explicit: true };
  const h = hash(units.map(u => u.id + u.count).join() + X.T), pick = a => a[h % a.length];
  const act = w.action, bat = w.battle;
  if (!combat) return { t: pick(['recon', 'recon', 'patrol']), explicit: false };
  if (bat === 'shelling') return { t: X.pre ? 'assault' : pick(['barrage', 'barrage', 'assault']), explicit: false };
  if (act === 'attack') return { t: pick(['assault', 'flank', 'barrage', 'assault']), explicit: false };
  if (act === 'defend') return { t: pick(['defense', 'counter', 'relief', 'defense']), explicit: false };
  if (act === 'retreat') return { t: 'delay', explicit: false };
  if (act === 'firefight') return { t: pick(['meeting', 'ambush', 'flank']), explicit: false };
  return { t: pick(['assault', 'meeting', 'flank', 'ambush']), explicit: false };
}

// cách dàn đơn giản cho từng đơn vị riêng lẻ (dùng khi cảnh quá ngắn hoặc đơn vị không vào được cách đánh nào)
function legacy(u, units, secs, combat, rnd) {
  if (u.kind !== 'infantry' || u.keys.some(k => k.high != null || k.cover != null) || pathLen(u) >= STATIC_PATH) return null;
  const foes = units.filter(o => o.side !== u.side);
  if (!foes.length) return null;
  const s0 = u.keys[0].at, p0 = u.keys[0].p;
  const wanted = (u.keys.find(k => k.target) || {}).target;
  const foe = foes.find(o => o.id === wanted) || foes.slice().sort((a, b) => dist(a.keys[0].at, s0) - dist(b.keys[0].at, s0))[0];
  const f0 = foe.keys[0].at, D = dist(s0, f0);
  if (D < 6) return null;
  const dir = [(f0[0] - s0[0]) / D, (f0[1] - s0[1]) / D], perp = [-dir[1], dir[0]];
  const T = secs, toP = t => Math.max(p0, Math.min(99.5, round1(t / T * 100)));
  const keys = [];
  const push = (t, at, doo, extra) => { const p = toP(t); if (keys.length && p <= keys[keys.length - 1].p) return false; keys.push({ p, at: [round1(at[0]), round1(at[1])], do: doo, ...extra }); return true; };
  const attacker = u.keys.some(k => k.do === 'advance') || (!foe.keys.some(k => k.do === 'advance') && u.side === 'b');
  if (combat && attacker) {
    const total = Math.min(Math.max(D * .4, 7), 20, Math.max(0, D - 9)), n = Math.max(2, Math.min(4, Math.floor(T / 5)));
    if (total < 2 * n) return null;
    const leg = total / n, runT = Math.max(1.4, leg / 2.8), cycle = (T * .9 - 1.2) / n;
    if (leg / runT > SPEED_MAX || cycle <= runT + .8) return null;
    let at = s0, lost = Math.min(3, Math.floor(u.count * .2));
    const oblique = (rnd() < .5 ? -1 : 1) * clamp(D * .14, 3, 9);   // tiến chếch về một sườn địch (vây đánh) chứ không chỉ lao thẳng
    push(0, at, 'fire', { target: foe.id });
    for (let i = 0; i < n; i++) {
      const ta = 1.2 + i * cycle, lat = oblique * (i + 1) / n, c0 = lerp(s0, f0, (leg * (i + 1)) / D), to = [c0[0] + perp[0] * lat, c0[1] + perp[1] * lat];
      push(ta, at, 'advance', { target: foe.id });
      const arrive = push(ta + runT, to, 'fire', { target: foe.id, ...(i >= 1 && lost > 0 ? (lost--, { losses: 1 }) : {}) });
      if (!arrive) break; at = to;
    }
    if (keys.length < 3) return null;
  } else if (combat) {
    const side = rnd() < .5 ? -1 : 1, shift = 4.5 + rnd() * 3, a = [s0[0] + perp[0] * side * shift, s0[1] + perp[1] * side * shift];
    const b = [a[0] - dir[0] * 2.5, a[1] - dir[1] * 2.5];
    const t1 = T * (.28 + rnd() * .1), t2 = T * (.62 + rnd() * .08), run = Math.max(1.3, shift / 2.4);
    if (T * .24 < run + .3) return null;
    push(0, s0, 'fire', { target: foe.id });
    push(t1, s0, 'move');
    push(t1 + run, a, 'fire', { target: foe.id });
    push(t2, a, 'move');
    push(t2 + Math.max(1.3, 2.5 / 2.4), b, 'prone', { target: foe.id, ...(u.count >= 6 ? { losses: Math.min(2, Math.floor(u.count * .12)) || 1 } : {}) });
    if (keys.length < 5) return null;
  } else if (u.count >= 3) {
    const side = rnd() < .5 ? -1 : 1, v = 1.1, t1 = T * .06 + rnd() * .8, pause = 1.2 + rnd() * 1.2;
    const len = Math.min(5 + rnd() * 3, Math.max(0, (T * .88 - t1 - pause) * v / 2.3));
    if (len < 2.5) return null;
    const a = [s0[0] + perp[0] * side * len, s0[1] + perp[1] * side * len], b = [s0[0] + perp[0] * side * len * .2 + dir[0] * 2, s0[1] + perp[1] * side * len * .2 + dir[1] * 2];
    const t2 = t1 + len / v, t3 = t2 + pause, t4 = t3 + dist(a, b) / v;
    push(0, s0, 'hold'); push(t1, s0, 'move'); push(t2, a, 'hold'); push(t3, a, 'move'); push(t4, b, 'hold');
    if (keys.length < 4) return null;
  } else return null;
  return keys;
}

export function enrichBattleMotion(plan, secsIn, hint = {}) {
  const secs = Number(secsIn) || Number(plan && plan.seconds) || 30;
  if (!plan || !Array.isArray(plan.units) || secs < MIN_SECS) return plan;
  let units = plan.units.map(u => ({ ...u, keys: Array.isArray(u.keys) ? u.keys.map(k => ({ ...k })) : [] }));
  if (units.some(u => !u || u.keys.length < 1 || u.keys.some(k => !k || !Array.isArray(k.at) || !Number.isFinite(k.p)))) return plan;   // dữ liệu lạ: không đụng
  const combat = units.some(u => u.keys.some(k => FIGHT.has(k.do) || k.losses)) || (plan.events || []).some(e => e && /shell|airstrike|napalm/.test(String(e.kind)));
  const war = (hint && hint.war) || {}, seed = hash(units.map(u => u.id + u.count).join() + secs + JSON.stringify(war)), rnd = rngOf(seed);
  const notes = [], handled = new Set(); let events = (plan.events || []).map(e => ({ ...e })), quiet = false;
  const X = makeCtx(units, secs, war, hint, rnd);
  const { t: tactic, explicit } = chooseTactic(X, combat, units);
  // ---- cách đánh nhiều giai đoạn
  if (secs >= MIN_TACTIC_SECS && PLAYBOOK[tactic]) {
    const o = { att: war.action === 'attack' ? 'a' : units.some(u => u.side === 'a' && u.keys.some(k => k.do === 'advance')) ? 'a' : 'b' };
    if (tactic === 'defense' || tactic === 'counter' || tactic === 'relief') o.att = war.action === 'defend' || !war.action ? 'b' : (war.action === 'attack' ? 'b' : o.att);
    if (tactic === 'delay') o.ret = war.action === 'retreat' ? 'a' : (hash(seed) % 2 ? 'a' : 'b');
    let built = null;
    try { built = PLAYBOOK[tactic](X, o); } catch (e) { if (hint && hint.debug) console.log("tactic error", tactic, e.stack.split("\n").slice(0, 3).join(" ")); built = null; }
    // không đủ chỗ cho cách đã chọn (đơn vị quá nhỏ, hai bên quá gần…): thử các cách khác theo thứ tự, rồi mới dùng cách đơn giản
    if (!built && !explicit) for (const t2 of ['assault', 'meeting', 'flank']) { if (t2 === tactic) continue; try { built = PLAYBOOK[t2](X, o); } catch (e) { built = null; } if (built) break; }
    if (built) {
      const out = units.slice(), groups = [], idx = new Map();
      const final = [];
      for (const [orig, pairs] of built.res) for (const [g, keys] of pairs) {
        if (!keys) { final.push(null); continue; }
        const ng = { id: g.id, side: g.side, kind: g.kind, count: g.count, ...(g.formation ? { formation: g.formation } : {}), ...(g.spacing != null ? { spacing: g.spacing } : {}), ...(g.label ? { label: g.label } : {}), keys };
        if (g.id !== orig.id) Object.defineProperty(ng, 'parent', { value: orig.id });   // không liệt kê: bộ soát cấm thuộc tính lạ; dùng để tìm bộ trang phục của đơn vị gốc
        final.push([orig, ng]);
      }
      if (!final.includes(null)) {
        const origs = new Set(final.map(q => q[0])), cand = out.filter(u => !origs.has(u)); const newOnes = final.map(q => q[1]);
        // nhóm bị chia giữ vị trí của đơn vị gốc trong danh sách (đơn vị đầu tiên thay chỗ gốc)
        const merged = []; for (const u of out) { if (origs.has(u)) { for (const q of final) if (q[0] === u) merged.push(q[1]); } else merged.push(u); }
        void cand; void groups; void idx;
        const ok = repair(newOnes, merged, secs);
        const side = new Set(merged.map(u => u.side)); const men = merged.reduce((n, u) => n + (u.kind === 'infantry' || u.kind === 'cavalry' ? u.count : 0), 0);
        if (ok && side.size >= 2 && merged.length <= 12 && men <= 90) {
          units = merged; newOnes.forEach(u => handled.add(u.id)); quiet = !!built.quiet;   // trinh sát chưa bị lộ: những đơn vị còn lại chỉ đi tuần, không bắn
          // sự kiện (pháo, khói) chèn theo thứ tự thời gian, tối đa 24
          const evs = built.events || []; if (evs.length && events.length + evs.length <= 24) events = [...events, ...evs].sort((a, b) => a.p - b.p);
          notes.push(`${tactic}: ${newOnes.map(u => `${u.id}(${u.count})`).join(' ')}`);
        }
      }
    }
  }
  // ---- đơn vị chưa vào cách đánh nào: dàn đơn giản như trước
  const done = new Map();
  for (const u of units.slice().sort((x, y) => x.keys.some(k => k.do === 'advance') - y.keys.some(k => k.do === 'advance'))) {
    if (handled.has(u.id)) continue;
    const keys = legacy(u, units, secs, combat && !quiet, rngOf(hash(u.id)));
    if (!keys) continue;
    const before = u.keys; u.keys = keys;
    if (!legal(u, units, secs)) { u.keys = before; continue; }
    done.set(u, before); notes.push(`${u.id}: ${keys.length} mốc, đi ${Math.round(pathLen(u))} m`);
  }
  for (let n = 0; n < 3; n++) {   // đơn vị khác đổi chỗ sau có thể làm hỏng luật «tiến lại gần»: đơn vị nào sai thì trả về mốc gốc
    const bad = [...done.keys()].filter(u => !legal(u, units, secs));
    if (!bad.length) break;
    for (const u of bad) { u.keys = done.get(u); done.delete(u); }
  }
  if (!done.size && !handled.size) return plan;
  const out = { ...plan, units, ...(events.length || plan.events ? { events } : {}) };
  Object.defineProperty(out, '__motion', { value: notes });   // không liệt kê: bộ soát cấm thuộc tính lạ
  return out;
}
