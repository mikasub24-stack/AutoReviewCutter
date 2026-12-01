/* Tab «Truyện đời thường»: bộ vẽ canvas đọc dòng thời gian (JSON) rồi vẽ từng khung hình.
   Phong cách tranh minh họa phẳng: nét mực hơi lệch, màu loang viền đậm, giấy có hạt. Chạy trong cửa sổ ẩn hoặc trình duyệt thường.
   Dùng:  const R = lifeDraw.create({ canvas }); R.setTimeline(tl); R.drawFrame(t);   (tl: xem life-plan.js, compile) */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.lifeDraw = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';
  const FLOOR = 980;
  const TRANS = 0.75;          // giây chuyển giữa hai tư thế liên tiếp
  const FADE = 0.4;            // giây mờ vào/ra giữa hai cảnh

  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const ease = t => { t = clamp(t); return t * t * (3 - 2 * t); };
  const lerp = (a, b, t) => a + (b - a) * t;
  const seg = (t, a, b) => ease((t - a) / (b - a));
  const lerp2 = (p, q, t) => [lerp(p[0], q[0], t), lerp(p[1], q[1], t)];
  function rng(s) { return function () { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function jit(seed, i) { const v = Math.sin(seed * 127.1 + i * 311.7) * 43758.5453; return (v - Math.floor(v)) * 2 - 1; }
  function hashStr(s) { let h = 2166136261; for (const c of String(s)) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return (h >>> 0) % 100000; }
  function shade(col, k) {
    const n = parseInt(String(col).slice(1), 16); let r = n >> 16, g = (n >> 8) & 255, b = n & 255;
    const f = k >= 0 ? (1 - k) : 1, add = k < 0 ? -k : 0;
    return 'rgb(' + Math.round(r * f + 255 * add) + ',' + Math.round(g * f + 255 * add) + ',' + Math.round(b * f + 255 * add) + ')';
  }

  // ------------------------------------------------------------------ vai: ngoại hình
  const SKINS = ['#ecc2a0', '#d9a77f', '#c9946f', '#e6b995', '#f0c9a8', '#b9825e'];
  const TOPS = ['#c97f86', '#6a9a97', '#d1a24d', '#8a6a8f', '#7f9bb5', '#a8745a', '#7a8f5a', '#b5646b'];
  const ROLES = {
    elder_man: { top: '#32506f', legs: '#4c4c55', shoe: '#4a3426', skin: '#ecc2a0', hair: '#bdbbb4', brow: '#8d8a84', hairStyle: 'short', old: true, scarf: '#d9a441', satchel: true, hem: 64, armL: [150, 140] },
    elder_woman: { top: '#2f7f86', legs: '#5a5560', shoe: '#3b3238', skin: '#f0c9a8', hair: '#cfcfd2', brow: '#9a9a9e', hairStyle: 'bob', old: true, hem: 40, cane: true },
    young_man: { top: '#5a5d66', legs: '#4f6f9c', shoe: '#e8e2d4', skin: '#d9a77f', hair: '#2b2623', hairStyle: 'messy', backpack: '#2f5d4a', hp: true },
    young_woman: { top: '#c97f86', legs: '#4a4552', shoe: '#e8e2d4', skin: '#f0c9a8', hair: '#4a2f26', hairStyle: 'long' },
    man: { top: '#7a8f5a', legs: '#4a4f5c', shoe: '#3b3238', skin: '#e6b995', hair: '#3a2e28', hairStyle: 'short' },
    woman: { top: '#8a6a8f', legs: '#4a4552', shoe: '#3b3238', skin: '#e2b48f', hair: '#6b4a3a', hairStyle: 'long' },
    friend: { top: '#b5464b', legs: '#4a4552', shoe: '#3b3238', skin: '#f0c9a8', hair: '#c9c6c0', hairStyle: 'bob', old: true, glasses: true, scarf: '#c0392b' },
    clerk: { top: '#f1e8d6', legs: '#4a4f5c', shoe: '#3b3238', skin: '#e2b48f', hair: '#2e2926', hairStyle: 'bun', lanyard: '#3f6fa6' },
    colleague: { top: '#efe5d0', legs: '#4a4f5c', shoe: '#f2f0ea', skin: '#e9bf9c', hair: '#8a4a2c', hairStyle: 'ponytail' },
    child: { top: '#e0a23c', legs: '#4f6f9c', shoe: '#c9564a', skin: '#ecc2a0', hair: '#3a2b24', hairStyle: 'short', scale: 0.72 }
  };
  const ROLE_ALIAS = { narrator: 'elder_man', me: 'elder_man', grandpa: 'elder_man', old_man: 'elder_man', elderly_man: 'elder_man', grandma: 'elder_woman', old_woman: 'elder_woman', elderly_woman: 'elder_woman', boy: 'young_man', teen: 'young_man', girl: 'young_woman', teenager: 'young_man', waiter: 'man', friend_woman: 'friend', staff: 'clerk', kid: 'child' };
  function roleOf(name, id) {
    const key = ROLES[name] ? name : (ROLE_ALIAS[String(name || '').toLowerCase()] || ((/wom|girl|she|lady|mother|mom|wife/i.test(name + ' ' + id)) ? 'woman' : 'man'));
    const base = ROLES[key], h = hashStr(id + key), out = Object.assign({}, base);
    if (!base.fixed && (key === 'man' || key === 'woman')) { out.top = TOPS[h % TOPS.length]; out.skin = SKINS[(h >> 3) % SKINS.length]; }
    return Object.assign({ key }, out);
  }

  // ------------------------------------------------------------------ nét mặt
  const FACES = {
    neutral: { mouth: 'flat', brow: 0, eye: 1 }, smile: { mouth: 'smile', brow: 0.15, eye: 1 }, grin: { mouth: 'grin', brow: 0.55, eye: 1.05 },
    surprise: { mouth: 'o', brow: 1, eye: 1.35 }, worried: { mouth: 'flat', brow: 0.1, eye: 1, worry: 1 }, stiff: { mouth: 'stiff', brow: 0.1, eye: 1, worry: 1 },
    sad: { mouth: 'sad', brow: 0.2, eye: 1, worry: 1 }, laugh: { mouth: 'grin', brow: 0.7, eye: 1, shut: true }, think: { mouth: 'flat', brow: 0.5, eye: 1, worry: 0 },
    sleepy: { mouth: 'flat', brow: 0, eye: 1, shut: true }
  };
  const FACE_ALIAS = { happy: 'smile', glad: 'smile', shocked: 'surprise', surprised: 'surprise', embarrassed: 'stiff', awkward: 'stiff', angry: 'stiff', upset: 'sad', tired: 'sleepy', laughing: 'laugh', thoughtful: 'think', nervous: 'worried', warm: 'smile', proud: 'smile', calm: 'neutral', curious: 'think' };
  const faceOf = name => FACES[name] || FACES[FACE_ALIAS[name]] || FACES.neutral;

  // ------------------------------------------------------------------ tư thế (số liệu đã chuẩn hóa)
  // hl/hr: vị trí tay (tính trong handAt); sit: 0 đứng .. 1 ngồi; down: cúi nhìn xuống; walk: bước đi
  const POSES = {
    stand: { sit: 0, hl: 'rest', hr: 'rest' },
    stand_rail: { sit: 0, hl: 'rail', hr: 'rest' },
    stand_cup: { sit: 0, hl: 'rest', hr: 'cup', hold: 'cup' },
    stand_rail_cup: { sit: 0, hl: 'rail', hr: 'cup', hold: 'cup' },
    stand_phone: { sit: 0, hl: 'phone_s', hr: 'phone_s', down: 1, hold: 'phone' },
    sit: { sit: 1, hl: 'lap', hr: 'lap' },
    sit_phone: { sit: 1, hl: 'phone', hr: 'phone', down: 1, hold: 'phone' },
    sit_table: { sit: 1, hl: 'table', hr: 'table' },
    sit_cup: { sit: 1, hl: 'table', hr: 'cup_t', hold: 'cup' },
    offer: { sit: 0, hl: 'offer', hr: 'rest' },
    offer_seated: { sit: 1, hl: 'reach', hr: 'table' },
    wave: { sit: 0, hl: 'rest', hr: 'wave' },
    wave_rail_cup: { sit: 0, hl: 'rail', hr: 'wave', hold: 'cup' },
    shrug: { sit: 0, hl: 'shrug', hr: 'shrug', shrug: 1 },
    point: { sit: 0, hl: 'rest', hr: 'point' },
    chest: { sit: 0, hl: 'rest', hr: 'chest' },
    hold_up: { sit: 0, hl: 'rest', hr: 'up' },
    sit_hold_up: { sit: 1, hl: 'table', hr: 'up' },
    hold_photo: { sit: 0, hl: 'up2', hr: 'up' },
    walk: { sit: 0, hl: 'swing', hr: 'swing', walk: 1 },
    walk_cane: { sit: 0, hl: 'rest', hr: 'cane', walk: 1, hold: 'cane' },
    stand_cane: { sit: 0, hl: 'rest', hr: 'cane', hold: 'cane' },
    walk_bag: { sit: 0, hl: 'swing', hr: 'bag', walk: 1, hold: 'bag' },
    stand_bag: { sit: 0, hl: 'rest', hr: 'bag', hold: 'bag' },
    hold_menu: { sit: 1, hl: 'up2', hr: 'up2', hold: 'menu' },
    hug_self: { sit: 0, hl: 'chest', hr: 'chest' },
    sit_slump: { sit: 1, hl: 'lap', hr: 'lap', down: 0.6 }
  };
  const POSE_ALIAS = { standing: 'stand', sitting: 'sit', holding_rail: 'stand_rail', hold_rail: 'stand_rail', hold_cup: 'stand_cup', coffee: 'stand_cup', phone: 'sit_phone', look_phone: 'stand_phone', offer_seat: 'offer', gesture: 'offer', refuse: 'wave', say_no: 'wave', shake: 'wave', walking: 'walk', cane: 'walk_cane', talk: 'point', eat: 'sit_table', drink: 'sit_cup', read_menu: 'hold_menu', show: 'hold_up', photo: 'hold_photo', hand_on_chest: 'chest' };
  const poseOf = name => POSES[name] || POSES[POSE_ALIAS[name]] || POSES.stand;

  // ------------------------------------------------------------------ nguồn bối cảnh (đăng ký ở life-places.js)
  const placeFactories = {};
  function registerPlace(name, factory) { placeFactories[name] = factory; }

  // ------------------------------------------------------------------ bộ vẽ
  function create({ canvas, W = 1920, H = 1080 } = {}) {
    canvas.width = W; canvas.height = H;
    const x = canvas.getContext('2d');
    let tl = null;
    const places = {};
    const mk = () => { const c = canvas.ownerDocument.createElement('canvas'); return c; };

    // giấy có hạt
    const grain = mk(); grain.width = grain.height = 512;
    { const g = grain.getContext('2d'), im = g.createImageData(512, 512), r = rng(5);
      for (let i = 0; i < 512 * 512; i++) { const v = 226 + r() * 29; im.data[i * 4] = v; im.data[i * 4 + 1] = v - 2; im.data[i * 4 + 2] = v - 7; im.data[i * 4 + 3] = 255; }
      g.putImageData(im, 0, 0); g.globalAlpha = 0.07; g.strokeStyle = '#8a7a66';
      for (let i = 0; i < 260; i++) { const px = r() * 512, py = r() * 512, a = r() * 6.28, l = 6 + r() * 16; g.beginPath(); g.moveTo(px, py); g.lineTo(px + Math.cos(a) * l, py + Math.sin(a) * l); g.stroke(); } }
    const grainPat = x.createPattern(grain, 'repeat');

    // ---------- nét vẽ
    function blob(pts, seed, amp, closed = true) {
      const n = pts.length, p = pts.map((q, i) => [q[0] + jit(seed, i * 2) * amp, q[1] + jit(seed, i * 2 + 1) * amp]);
      const path = new Path2D(), mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
      if (closed) {
        const m0 = mid(p[n - 1], p[0]); path.moveTo(m0[0], m0[1]);
        for (let i = 0; i < n; i++) { const a = p[i], b = p[(i + 1) % n], m = mid(a, b); path.quadraticCurveTo(a[0], a[1], m[0], m[1]); }
        path.closePath();
      } else {
        path.moveTo(p[0][0], p[0][1]);
        for (let i = 1; i < n - 1; i++) { const a = p[i], b = p[i + 1]; path.quadraticCurveTo(a[0], a[1], (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); }
        path.lineTo(p[n - 1][0], p[n - 1][1]);
      }
      return path;
    }
    const rectPts = (x0, y0, x1, y1, k = 0.5) => { const mx = (x0 + x1) / 2, my = (y0 + y1) / 2; return [[x0, y0], [mx, y0 - k], [x1, y0], [x1 + k, my], [x1, y1], [mx, y1 + k], [x0, y1], [x0 - k, my]]; };
    const ellPts = (cx, cy, rx, ry, n = 10) => { const a = []; for (let i = 0; i < n; i++) { const t = i / n * 6.2832; a.push([cx + Math.cos(t) * rx, cy + Math.sin(t) * ry]); } return a; };
    function limbPts(a, b, w0, w1) {
      const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L, nx = -uy, ny = ux;
      return [[a[0] - ux * w0 * .45, a[1] - uy * w0 * .45], [a[0] + nx * w0 * .5, a[1] + ny * w0 * .5], [b[0] + nx * w1 * .5, b[1] + ny * w1 * .5],
        [b[0] + ux * w1 * .45, b[1] + uy * w1 * .45], [b[0] - nx * w1 * .5, b[1] - ny * w1 * .5], [a[0] - nx * w0 * .5, a[1] - ny * w0 * .5]];
    }
    function wash(path, col, o = {}) {
      x.save();
      x.globalAlpha = o.a ?? 0.95; x.fillStyle = col; x.fill(path);
      x.clip(path);
      x.globalAlpha = 0.26; x.strokeStyle = shade(col, 0.38); x.lineWidth = o.edge ?? 16; x.lineJoin = 'round'; x.stroke(path);
      x.globalAlpha = 0.13; x.fillStyle = '#fff'; x.translate(-9, -12); x.fill(path);
      x.restore();
      if (o.ink !== false) {
        x.save(); x.lineJoin = 'round'; x.lineCap = 'round';
        x.strokeStyle = o.inkc || 'rgba(58,44,40,.72)'; x.lineWidth = o.lw ?? 2.6; x.stroke(path);
        x.translate(1.7, 1.3); x.globalAlpha = 0.28; x.stroke(path); x.restore();
      }
    }
    function line(pts, col, w, a = 1) { x.save(); x.strokeStyle = col; x.lineWidth = w; x.globalAlpha = a; x.lineCap = 'round'; x.lineJoin = 'round'; x.stroke(blob(pts, 3, 0.6, false)); x.restore(); }
    function ik(S, T, L1, L2, score) {
      let dx = T[0] - S[0], dy = T[1] - S[1], d = Math.hypot(dx, dy);
      const mx = L1 + L2 - 1; if (d > mx) { dx *= mx / d; dy *= mx / d; d = mx; }
      d = Math.max(d, 30);
      const a = Math.atan2(dy, dx), A = Math.acos(clamp((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d), -1, 1));
      const c1 = [S[0] + Math.cos(a + A) * L1, S[1] + Math.sin(a + A) * L1], c2 = [S[0] + Math.cos(a - A) * L1, S[1] + Math.sin(a - A) * L1];
      return { e: score(c1) >= score(c2) ? c1 : c2, h: [S[0] + dx, S[1] + dy] };
    }
    const G = { x, W, H, FLOOR, clamp, ease, lerp, seg, lerp2, rng, jit, shade, blob, rectPts, ellPts, limbPts, wash, line, ik, grainPat };

    // ---------- đầu + mặt
    function head(o, hc) {
      const P = o.pal, e = o.expr, fx = o.f * 9;
      x.save(); x.translate(hc[0], hc[1]); x.rotate(o.tilt || 0);
      const hs = P.hairStyle;
      if (hs === 'long' || hs === 'bob') { const dn = hs === 'long' ? 138 : 72; for (const sx of [-1, 1]) wash(blob([[sx * 54, -14], [sx * 76, 40], [sx * 74, dn - 10], [sx * 56, dn], [sx * 44, dn - 40], [sx * 46, 10]], o.seed + 1 + sx, 2), P.hair, { edge: 9 }); }
      if (hs === 'ponytail') wash(blob([[-56, -20], [-96, 20], [-92, 100], [-62, 70], [-50, 10]], o.seed + 1, 2), P.hair, { edge: 8 });
      for (const sx of [-1, 1]) wash(blob(ellPts(sx * 60, 8, 11, 14, 6), o.seed + 4 + sx, 1), shade(P.skin, 0.08), { edge: 5, lw: 2 });
      wash(blob(ellPts(0, 0, 58, 66, 10), o.seed + 2, 1.6), P.skin, { edge: 12 });
      if (o.hold === 'phone' && o.down > 0.3) { x.save(); x.globalAlpha = 0.22; const g = x.createRadialGradient(0, 70, 5, 0, 60, 90); g.addColorStop(0, '#cfe6ff'); g.addColorStop(1, 'rgba(207,230,255,0)'); x.fillStyle = g; x.fillRect(-80, -20, 160, 160); x.restore(); }
      wash(blob([[-62, 8], [-60, -36], [-34, -68], [8, -78], [46, -62], [63, -14], [60, 14], [44, -26], [4, -44], [-30, -34], [-46, -8]], o.seed + 3, 2), P.hair, { edge: 10 });
      if (P.old) for (let i = 0; i < 6; i++) line([[-44 + i * 17, -62 + Math.abs(i - 2.5) * 5], [-40 + i * 17, -40], [-36 + i * 17, -14 + (i % 2) * 6]], shade(P.hair, 0.22), 2.4, 0.55);
      if (hs === 'messy') for (let i = 0; i < 4; i++) wash(blob([[-40 + i * 26, -62], [-34 + i * 26, -92 - (i % 2) * 8], [-24 + i * 26, -60]], o.seed + 9 + i, 1), P.hair, { edge: 4, lw: 2 });
      if (hs === 'bun') wash(blob(ellPts(8, -92, 24, 22, 7), o.seed + 8, 1), P.hair, { edge: 6 });
      const br = clamp(e.brow), es = e.eye, down = o.down;
      for (const sx of [-1, 1]) {
        const bx = sx * 22 + fx, by = -22 - br * 12 - down * 2;
        line([[bx - 13, by + 4 - br * 3 * sx * -1 + (e.worry ? sx * 3 : 0)], [bx, by - 4 - br * 4], [bx + 13, by + 3 + br * 3 * sx * -1 - (e.worry ? sx * 3 : 0)]], P.brow || shade(P.hair, 0.25), 4.6, 0.9);
      }
      const shut = e.shut || down > 0.5 || o.blink;
      for (const sx of [-1, 1]) {
        const ex = sx * 22 + fx + o.look[0] * 3, ey = 4 + o.look[1] * 3 + down * 6;
        if (shut) line([[ex - 9, ey - 1], [ex, ey + (e.shut ? 5 : 3)], [ex + 9, ey - 1]], '#2b2623', 4);
        else {
          x.fillStyle = '#fffdf6'; x.beginPath(); x.ellipse(ex - o.look[0] * 2, ey, 9 * es, 10 * es, 0, 0, 6.283); x.fill();
          x.fillStyle = '#2b2623'; x.beginPath(); x.ellipse(ex, ey + 1, 5 * es, 6 * es, 0, 0, 6.283); x.fill();
          x.lineWidth = 1.6; x.strokeStyle = 'rgba(58,44,40,.6)'; x.beginPath(); x.ellipse(ex - o.look[0] * 2, ey, 9 * es, 10 * es, 0, 0, 6.283); x.stroke();
        }
      }
      if (P.old) {
        for (const sx of [-1, 1]) { line([[sx * 38 + fx, -2], [sx * 46 + fx, -6]], shade(P.skin, 0.45), 2.4, 0.7); line([[sx * 38 + fx, 6], [sx * 47 + fx, 8]], shade(P.skin, 0.45), 2.4, 0.7); line([[sx * 16 + fx, 26], [sx * 24 + fx, 44]], shade(P.skin, 0.4), 2.4, 0.6); }
        line([[-22 + fx, -42], [0 + fx, -46], [22 + fx, -42]], shade(P.skin, 0.4), 2.4, 0.5);
        if (P.key === 'elder_man') { x.globalAlpha = 0.16; x.fillStyle = '#7d7468'; for (let i = 0; i < 26; i++) { x.beginPath(); x.arc(-30 + (i % 9) * 7.5 + fx * 0.4, 38 + Math.floor(i / 9) * 7 + (i % 2) * 2, 1.7, 0, 6.28); x.fill(); } x.globalAlpha = 1; }
      }
      if (P.glasses) { x.save(); x.strokeStyle = '#5a4636'; x.lineWidth = 3.2; for (const sx of [-1, 1]) { x.beginPath(); x.ellipse(sx * 22 + fx, 4, 17, 15, 0, 0, 6.283); x.stroke(); } x.beginPath(); x.moveTo(-5 + fx, 3); x.lineTo(5 + fx, 3); x.stroke(); x.restore(); }
      line([[fx + 1, 12], [fx + 7, 26], [fx - 1, 29]], shade(P.skin, 0.4), 3, 0.8);
      x.globalAlpha = 0.28; x.fillStyle = '#e48a7e'; for (const sx of [-1, 1]) { x.beginPath(); x.ellipse(sx * 37 + fx, 28, 12, 8, 0, 0, 6.283); x.fill(); } x.globalAlpha = 1;
      const m = e.mouth, my = 44 + down * 4;
      x.lineCap = 'round'; x.strokeStyle = '#6b3a34'; x.lineWidth = 4;
      if (m === 'flat') { x.beginPath(); x.moveTo(fx - 12, my); x.quadraticCurveTo(fx, my + 2, fx + 12, my); x.stroke(); }
      else if (m === 'smile') { x.beginPath(); x.moveTo(fx - 16, my - 5); x.quadraticCurveTo(fx, my + 14, fx + 16, my - 5); x.stroke(); }
      else if (m === 'sad') { x.beginPath(); x.moveTo(fx - 14, my + 4); x.quadraticCurveTo(fx, my - 8, fx + 14, my + 4); x.stroke(); }
      else if (m === 'grin') { x.beginPath(); x.moveTo(fx - 24, my - 8); x.quadraticCurveTo(fx, my + 26, fx + 24, my - 8); x.quadraticCurveTo(fx, my - 2, fx - 24, my - 8); x.fillStyle = '#fffdf6'; x.fill(); x.stroke(); }
      else if (m === 'o') { x.beginPath(); x.ellipse(fx, my + 3, 8, 12, 0, 0, 6.283); x.fillStyle = '#8a4a44'; x.fill(); x.stroke(); }
      else if (m === 'stiff') { x.beginPath(); x.moveTo(fx - 13, my + 1); x.lineTo(fx + 13, my - 1); x.stroke(); }
      x.restore();
    }

    // ---------- vật cầm tay
    function propCup(h, tilt, t) {
      x.save(); x.translate(h[0], h[1] - 4); x.rotate(tilt);
      wash(blob([[-20, -34], [20, -34], [15, 30], [-15, 30]], 71, 1), '#f6efe2', { edge: 6, lw: 2.4 });
      wash(blob([[-18, -8], [18, -8], [16, 12], [-16, 12]], 72, 0.6), '#c28a52', { edge: 4, lw: 2 });
      wash(blob(rectPts(-23, -44, 23, -32, 1), 73, 0.6), '#7a5a43', { edge: 3, lw: 2 });
      x.restore();
      for (let i = 0; i < 3; i++) {
        const ph = (t * 0.7 + i / 3) % 1, sx = h[0] - 9 + i * 9, sy = h[1] - 56 - ph * 54;
        x.save(); x.globalAlpha = 0.45 * Math.sin(ph * 3.14); x.strokeStyle = '#fffaf0'; x.lineWidth = 5; x.lineCap = 'round';
        x.beginPath(); x.moveTo(sx, sy + 20); x.quadraticCurveTo(sx + 9 * Math.sin(t * 3 + i), sy + 8, sx, sy - 6); x.stroke(); x.restore();
      }
    }
    function propPhone(a, b) {
      const m = lerp2(a, b, 0.5);
      x.save(); x.translate(m[0], m[1] - 8); x.rotate(-0.12);
      wash(blob(rectPts(-20, -34, 20, 34, 1), 77, 0.8), '#e9f1f6', { edge: 5, lw: 2.2 });
      x.fillStyle = 'rgba(160,200,235,.8)'; x.fillRect(-14, -27, 28, 52); x.restore();
    }
    function propMenu(a, b) {
      const m = lerp2(a, b, 0.5);
      x.save(); x.translate(m[0], m[1] - 30); x.rotate(-0.05);
      wash(blob(rectPts(-46, -52, 46, 52, 1.5), 79, 1), '#d9c19a', { edge: 7, lw: 2.4 });
      for (let i = 0; i < 5; i++) line([[-30, -32 + i * 16], [30 - (i % 2) * 14, -32 + i * 16]], '#6b5238', 3, 0.6);
      x.restore();
    }
    function propGlasses(h) {
      x.save(); x.translate(h[0], h[1] - 4); x.strokeStyle = '#5a4636'; x.lineWidth = 4;
      for (const sx of [-1, 1]) { x.beginPath(); x.ellipse(sx * 17, 0, 14, 12, 0, 0, 6.283); x.stroke(); }
      x.beginPath(); x.moveTo(-4, -2); x.lineTo(4, -2); x.stroke(); x.restore();
    }
    function propCane(h, f) {
      x.save(); x.strokeStyle = '#6b4a2f'; x.lineWidth = 11; x.lineCap = 'round';
      x.beginPath(); x.moveTo(h[0], h[1] + 4); x.lineTo(h[0] + f * 6, FLOOR - 4); x.stroke();
      x.strokeStyle = '#3d2a1a'; x.lineWidth = 4; x.stroke();
      x.strokeStyle = '#6b4a2f'; x.lineWidth = 12; x.beginPath(); x.arc(h[0] - f * 14, h[1] - 2, 14, Math.PI, Math.PI * 2); x.stroke(); x.restore();
    }
    function propBag(h) {
      x.save(); x.translate(h[0], h[1] + 50);
      wash(blob([[-34, -30], [34, -30], [38, 50], [-38, 50]], 83, 1.5), '#c9a063', { edge: 8, lw: 2.4 });
      line([[-20, -30], [-10, -62], [10, -62], [20, -30]], '#6b4a2f', 5, 0.9); x.restore();
    }
    function propPhoto(h) {
      x.save(); x.translate(h[0], h[1] - 30);
      wash(blob(rectPts(-52, -44, 52, 44, 2), 84, 1), '#8a6240', { edge: 8, lw: 2.6 });
      x.fillStyle = '#e6d8b8'; x.fillRect(-42, -34, 84, 68);
      x.fillStyle = '#7c8fa6'; x.fillRect(-42, -34, 84, 28); x.fillStyle = '#9ab07e'; x.fillRect(-42, -6, 84, 40); x.restore();
    }

    // ---------- một người
    function drawPerson(o) {
      const P = o.pal, f = o.f, X = o.x, hipY = o.hipY, sc = P.scale || 1;
      const S = hipY - 210 * sc + (o.slump || 0);
      const hips = [[X - 30 * sc, hipY], [X + 30 * sc, hipY]];
      if (P.backpack) wash(blob(rectPts(X - f * 80 - 44, S - 10, X - f * 80 + 44, S + 200 * sc, 4), o.seed + 30, 3), P.backpack, { edge: 12 });
      const L = o.legs;
      for (let i = 0; i < 2; i++) {
        wash(blob(limbPts(hips[i], L.k[i], 58 * sc, 50 * sc), o.seed + 40 + i, 2), P.legs, { edge: 10 });
        wash(blob(limbPts(L.k[i], L.f[i], 50 * sc, 40 * sc), o.seed + 44 + i, 2), P.legs, { edge: 10 });
        wash(blob([[L.f[i][0] - 24, L.f[i][1] - 18], [L.f[i][0] + 6 + f * 14, L.f[i][1] - 22], [L.f[i][0] + 12 + f * 30, L.f[i][1] + 2], [L.f[i][0] - 24, L.f[i][1] + 6]], o.seed + 48 + i, 1.2), P.shoe, { edge: 6, lw: 2.2 });
      }
      const hem = (P.hem ?? 20) * sc, sh = o.shrug || 0, br = Math.sin(o.t * 1.9 + o.seed) * 1.6;
      wash(blob([[X - 66 * sc, S - 6 - sh], [X - 28 * sc, S - 20], [X + 28 * sc, S - 20], [X + 66 * sc, S - 6 - sh], [X + 74 * sc, S + 80 * sc], [X + 70 * sc, hipY + hem], [X, hipY + hem + 6], [X - 70 * sc, hipY + hem], [X - 74 * sc, S + 80 * sc - br]], o.seed + 50, 2.4), P.top, { edge: 18 });
      line([[X, S - 8], [X + 2, hipY + hem - 10]], shade(P.top, 0.35), 3.5, 0.6);
      if (P.lanyard) { line([[X - 20, S - 12], [X, S + 110], [X + 20, S - 12]], P.lanyard, 5, 0.9); wash(blob(rectPts(X - 17, S + 108, X + 17, S + 150, 1), o.seed + 33, 1), '#f4f4f4', { edge: 3, lw: 2 }); }
      if (P.satchel) {
        line([[X + f * 44, S - 14], [X - f * 52, hipY - 6]], '#6b4528', 9, 0.9);
        wash(blob(rectPts(X - f * 52 - 46, hipY - 12, X - f * 52 + 46, hipY + 62, 3), o.seed + 55, 2), '#8c5a35', { edge: 9 });
        line([[X - f * 52 - 38, hipY + 8], [X - f * 52 + 38, hipY + 8]], '#5e3a21', 3.5, 0.8);
      }
      if (P.scarf) {
        wash(blob([[X - 52, S - 16 - sh], [X, S + 10], [X + 52, S - 16 - sh], [X + 42, S - 38], [X - 42, S - 38]], o.seed + 60, 2), P.scarf, { edge: 10 });
        wash(blob([[X + f * 6, S + 4], [X + f * 36, S + 14], [X + f * 30, S + 116], [X - f * 2, S + 104]], o.seed + 61, 2), P.scarf, { edge: 9 });
      }
      const hc = [X + (o.headDx || 0), S - 86 + (o.headDy || 0) + br * 0.5];
      wash(blob(limbPts([X, S - 8], [hc[0], hc[1] + 36], 40, 36), o.seed + 62, 1), shade(P.skin, 0.06), { edge: 6, lw: 2 });
      const sL = [X - 62 * sc, S + 8 - sh], sR = [X + 62 * sc, S + 8 - sh], AL = (P.armL || [128, 118]).map(v => v * sc), arms = [];
      for (const [side, sp, tgt] of [[-1, sL, o.hl], [1, sR, o.hr]]) {
        const r = ik(sp, tgt, AL[0], AL[1], e => (e[1] - (sp[1] + tgt[1]) / 2) * 0.95 + side * (e[0] - X) * 0.3);
        arms.push({ sp, r, side });
      }
      for (const a of arms) {
        wash(blob(limbPts(a.sp, a.r.e, 50 * sc, 40 * sc), o.seed + 70 + a.side, 2), P.top, { edge: 10 });
        wash(blob(limbPts(a.r.e, a.r.h, 40 * sc, 30 * sc), o.seed + 72 + a.side, 2), P.top, { edge: 9 });
      }
      head(o, hc);
      if (P.hp) {
        const k = o.hpOn, ear = 62, neck = 46;
        x.save(); x.translate(hc[0], hc[1]); x.rotate(o.tilt || 0);
        const cl = lerp2([-neck, 96], [-ear, 8], k), cr = lerp2([neck, 96], [ear, 8], k), top = lerp(150, -102, k);
        x.strokeStyle = '#3a3036'; x.lineWidth = 10; x.lineCap = 'round'; x.beginPath(); x.moveTo(cl[0], cl[1]); x.quadraticCurveTo(0, top, cr[0], cr[1]); x.stroke();
        wash(blob(ellPts(cl[0], cl[1], 17, 24, 7), 91, 1), '#c9564a', { edge: 7, lw: 2.2 }); wash(blob(ellPts(cr[0], cr[1], 17, 24, 7), 92, 1), '#c9564a', { edge: 7, lw: 2.2 });
        x.restore();
      }
      for (const a of arms) wash(blob(ellPts(a.r.h[0], a.r.h[1], 19 * sc, 20 * sc, 7), o.seed + 80 + a.side, 1), P.skin, { edge: 6, lw: 2.2 });
      // vật cầm tay
      const hR = arms[1].r.h, hL = arms[0].r.h;
      if (o.hold === 'cup') propCup(hR, o.cupTilt || 0, o.t);
      else if (o.hold === 'phone') propPhone(hL, hR);
      else if (o.hold === 'menu') propMenu(hL, hR);
      else if (o.hold === 'cane') propCane(hR, f);
      else if (o.hold === 'bag') propBag(hR);
      else if (o.hold === 'glasses') propGlasses(hR);
      if (o.photo) propPhoto(lerp2(hL, hR, 0.5));
      return { hc, arms, S };
    }

    // ---------- chân
    const seatLegs = (X, hipSit, f) => ({ k: [[X - 38, hipSit + 56], [X + 38, hipSit + 56]], f: [[X - 40 + f * 4, FLOOR - 6], [X + 40 + f * 4, FLOOR - 6]] });
    function standLegs(X, hipY, f, walkPh, stride, sc = 1) {
      const out = { k: [], f: [] };
      for (let i = 0; i < 2; i++) {
        const hp = [X + (i ? 30 : -30) * sc, hipY], ph = walkPh + i * Math.PI;
        const ft = [X + (i ? 34 : -26) * sc + f * 6 + Math.sin(ph) * stride, FLOOR - 4 - Math.max(0, Math.cos(ph)) * stride * 0.45];
        const r = ik(hp, ft, 140 * sc, 132 * sc, e => f * e[0]); out.k.push(r.e); out.f.push(ft);
      }
      return out;
    }
    const mixLegs = (a, b, s) => ({ k: a.k.map((p, i) => lerp2(p, b.k[i], s)), f: a.f.map((p, i) => lerp2(p, b.f[i], s)) });

    // ---------- bối cảnh
    function placeOf(name) {
      if (!places[name]) {
        const fac = placeFactories[name] || placeFactories.street || placeFactories.home;
        places[name] = fac(G);
      }
      return places[name];
    }
    function slotOf(place, at, fallbackIdx) {
      if (typeof at === 'number') return { x: at };
      if (place.slots[at]) return place.slots[at];
      const m = /^([a-z]+)(\d+)$/i.exec(String(at || ''));
      if (m) { const list = Object.keys(place.slots).filter(k => k.startsWith(m[1])); if (list.length) return place.slots[list[(Number(m[2]) - 1) % list.length]]; }
      const stand = Object.keys(place.slots).filter(k => !place.slots[k].seat);
      return place.slots[stand[fallbackIdx % stand.length]] || { x: 960 };
    }

    // ---------- vị trí tay theo tên
    function handAt(spec, c, side) {
      const { X, hipY, S, f, place, t } = c;
      switch (spec) {
        case 'rest': return [X + side * 62, hipY + 40];
        case 'lap': return [X + side * 40, hipY - 36];
        case 'phone': return [X + side * 22, hipY - 74];
        case 'phone_s': return [X + side * 24 + f * 20, S + 130];
        case 'table': return [X + f * 36 + side * 40, (place.tableY || 800) - 8];
        case 'rail': return [X - 56 + (side > 0 ? 112 : 0), (place.railY || 240) + 8];
        case 'cup': return [X + f * 78, hipY - 35];
        case 'cup_t': return [X + f * 70 + 20, (place.tableY || 800) - 30];
        case 'offer': return [X + f * 165, hipY + 50];
        case 'reach': return [X + f * 150, (place.tableY || 800) - 30];
        case 'wave': return [X + f * 112 + Math.sin(t * 13) * 24, S + 55];
        case 'shrug': return [X + side * 140, hipY - 110];
        case 'point': return [X + f * 190, S + 40];
        case 'chest': return [X + f * 40 + side * (side > 0 ? 0 : 30), S + 118];
        case 'up': return [X + f * 90, S - 20];
        case 'up2': return [X + side * 36 + f * 40, S + 30];
        case 'cane': return [X + f * 70, hipY - 55];
        case 'bag': return [X + side * 80 + f * 10, hipY + 5];
        case 'swing': return [X + side * 62 + Math.sin(t * 7 + (side > 0 ? 0 : Math.PI)) * 34, hipY + 30];
        default: return [X + side * 62, hipY + 40];
      }
    }

    // ---------- trạng thái từng diễn viên theo thời gian
    function actorState(a, scene, tl_, placeObj) {
      const dur = scene.t1 - scene.t0, lt = tl_;
      const keys = a.keys;
      let i = 0; for (let k = 0; k < keys.length; k++) if (keys[k].t <= lt) i = k;
      const cur = keys[i], prev = keys[Math.max(0, i - 1)];
      const kk = i === 0 ? 1 : ease((lt - cur.t) / Math.max(0.05, cur.trans ?? TRANS));
      const ev = key => {
        const pose = poseOf(key.pose), slot = slotOf(placeObj, key.at, a.idx);
        const X0 = slot.x + (key.dx || 0);
        const seat = slot.seat ? 1 : 0;
        return { pose, X: X0, sitK: pose.sit && seat ? 1 : 0, key, slot };
      };
      const A = ev(prev), B = ev(cur);
      const X = lerp(A.X, B.X, kk), sitK = lerp(A.sitK, B.sitK, kk);
      const moving = Math.abs(B.X - A.X) > 8 && kk < 1;
      // hướng nhìn: tới người được nhắc, hoặc hướng di chuyển
      const f = a.faceSign(lt, cur, X);
      const hipSit = placeObj.hipSit || 846, hipStand = FLOOR - 264 * (a.pal.scale || 1);
      const hipY = lerp(hipStand, hipSit, sitK);
      const ctx = { X, hipY, S: hipY - 210 * (a.pal.scale || 1), f, place: placeObj, t: scene._t };
      const A_hl = handAt(A.pose.hl, ctx, -1), A_hr = handAt(A.pose.hr, ctx, 1), B_hl = handAt(B.pose.hl, ctx, -1), B_hr = handAt(B.pose.hr, ctx, 1);
      const hl = lerp2(A_hl, B_hl, kk), hr = lerp2(A_hr, B_hr, kk);
      const down = lerp(A.pose.down || 0, B.pose.down || 0, kk), shrugK = lerp(A.pose.shrug ? 1 : 0, B.pose.shrug ? 1 : 0, kk);
      const walking = (A.pose.walk || B.pose.walk) ? 1 : 0;
      const speed = moving ? 1 : 0.35;
      const legsStand = standLegs(X, hipY, f, moving || B.pose.walk ? scene._t * 7 : 0, (moving || B.pose.walk) ? 34 * speed + 8 : 0, a.pal.scale || 1);
      const legs = mixLegs(legsStand, seatLegs(X, hipY, f), sitK);
      const face = cur.face ? faceOf(cur.face) : FACES.neutral, pface = prev.face ? faceOf(prev.face) : FACES.neutral;
      const expr = { mouth: kk > 0.4 ? face.mouth : pface.mouth, brow: lerp(pface.brow, face.brow, kk), eye: lerp(pface.eye, face.eye, kk), worry: kk > 0.4 ? face.worry : pface.worry, shut: kk > 0.4 ? face.shut : pface.shut };
      const hold = kk > 0.3 ? (B.key.hold || B.pose.hold) : (A.key.hold || A.pose.hold);
      const wave = (B.pose.hr === 'wave' ? kk : 0);
      return { X, hipY, f, legs, hl, hr, down, shrug: shrugK * 12, expr, hold, sitK, tilt: (cur.tilt ?? 0) * kk + (prev.tilt ?? 0) * (1 - kk) + (down * 0.16) + Math.sin(scene._t * 13) * 0.05 * wave, cupTilt: wave * Math.sin(scene._t * 13) * 0.25, photo: B.key.hold === 'photo', hpOn: lerp(A.key.hp === 'on' ? 1 : 0, B.key.hp === 'on' ? 1 : 0, kk), key: cur };
    }

    // ---------- chú thích
    function wrap(text, maxW) {
      const words = String(text).split(/\s+/), lines = []; let cur = '';
      for (const w of words) { const t2 = cur ? cur + ' ' + w : w; if (x.measureText(t2).width > maxW && cur) { lines.push(cur); cur = w; } else cur = t2; }
      if (cur) lines.push(cur);
      return lines.slice(0, 3);
    }
    function drawCaption(text, k) {
      if (k <= 0.01 || !text) return;
      x.save(); x.globalAlpha = k;
      x.font = 'italic ' + Math.round(44 * W / 1920) + 'px "LifeLora", "DejaVu Serif", Georgia, serif'; x.textAlign = 'center'; x.textBaseline = 'middle';
      const lines = wrap(text, W * 0.78), lh = 58 * W / 1920, wmax = Math.max(...lines.map(s => x.measureText(s).width)), bh = 28 + lines.length * lh, by = H - 40 - bh;
      x.fillStyle = 'rgba(46,34,30,.62)'; x.beginPath(); x.roundRect(W / 2 - wmax / 2 - 44, by, wmax + 88, bh, 22); x.fill();
      x.fillStyle = '#fbf3e3'; lines.forEach((s, i) => x.fillText(s, W / 2, by + 14 + lh / 2 + i * lh));
      x.restore();
    }

    // ---------- hiệu ứng nhỏ trên đầu (dấu hỏi, mồ hôi…)
    function drawFx(kind, hc, k, t) {
      if (k <= 0.01) return;
      if (kind === 'question' || kind === 'exclaim' || kind === 'idea') {
        const bob = Math.sin(t * 6) * 3;
        x.save(); x.translate(hc[0] + 70, hc[1] - 110 + bob); x.scale(k, k); x.rotate(0.12);
        wash(blob(ellPts(0, 0, 40, 40, 9), 888, 2), kind === 'idea' ? '#fbe9a8' : '#f7efe0', { edge: 8 });
        x.fillStyle = '#7a5a43'; x.font = 'bold 54px "LifeLora", "DejaVu Serif", serif'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(kind === 'question' ? '?' : kind === 'exclaim' ? '!' : '*', 0, 3); x.restore();
      } else if (kind === 'sweat') {
        x.save(); x.globalAlpha = k; x.translate(hc[0] + 62, hc[1] - 40 + (1 - k) * 14);
        x.beginPath(); x.moveTo(0, -18); x.quadraticCurveTo(14, 4, 0, 14); x.quadraticCurveTo(-14, 4, 0, -18); x.fillStyle = '#9ccbe8'; x.fill(); x.strokeStyle = 'rgba(58,44,40,.6)'; x.lineWidth = 2; x.stroke(); x.restore();
      } else if (kind === 'heart') {
        x.save(); x.translate(hc[0] + 66, hc[1] - 96 - (1 - k) * 12); x.scale(k, k); x.globalAlpha = k;
        x.beginPath(); x.moveTo(0, 14); x.bezierCurveTo(-34, -10, -14, -34, 0, -14); x.bezierCurveTo(14, -34, 34, -10, 0, 14); x.fillStyle = '#d9606b'; x.fill(); x.strokeStyle = 'rgba(58,44,40,.6)'; x.lineWidth = 2; x.stroke(); x.restore();
      } else if (kind === 'sparkle') {
        x.save(); x.translate(hc[0] + 70, hc[1] - 90); x.globalAlpha = k; x.fillStyle = '#f4cf5a';
        for (let i = 0; i < 3; i++) { const a = i * 2.1 + t * 2, r = 22 + i * 6; x.beginPath(); x.arc(Math.cos(a) * r, Math.sin(a) * r * 0.7 - i * 8, 5 - i, 0, 6.28); x.fill(); } x.restore();
      }
    }

    // ---------- khung hình
    function compileScene(sc) {
      if (sc._ok) return sc;
      sc._ok = true;
      const pl = placeOf(sc.place || 'home'); sc._place = pl;
      sc.actors.forEach((a, i) => {
        a.idx = i; a.pal = roleOf(a.role, a.id); a.seed = hashStr(a.id) % 900 + 100;
        a.keys = (a.keys || [{ f: 0, pose: 'stand', face: 'neutral' }]).slice().sort((p, q) => p.f - q.f).map(k => Object.assign({}, k, { t: clamp(k.f) * (sc.t1 - sc.t0) }));
        if (a.keys[0].t > 0) a.keys.unshift(Object.assign({}, a.keys[0], { t: 0, fx: null }));
        a.faceSign = (lt, cur, X) => {
          const look = cur.look;
          if (look === 'left') return -1; if (look === 'right') return 1;
          if (look) { const o = sc.actors.find(z => z.id === look); if (o && o.keys) { const k2 = o.keys.filter(k => k.t <= lt).pop() || o.keys[0]; const sx = slotOf(pl, k2.at, o.idx).x; if (Math.abs(sx - X) > 4) return sx > X ? 1 : -1; } }
          const base = a.keys[0]; if (a._f == null) a._f = (slotOf(pl, base.at, a.idx).x < 960) ? 1 : -1;
          return cur.f2 ?? a._f;
        };
      });
      return sc;
    }
    function sceneAt(t) { if (!tl) return null; for (const s of tl.scenes) if (t >= s.t0 && t < s.t1) return s; return tl.scenes[tl.scenes.length - 1] || null; }

    function cameraOf(sc, lt, dur, actStates) {
      const cam = sc.cam || {}, mode = cam.mode || 'push', amt = cam.amount ?? 0.16, p = ease(lt / Math.max(0.1, dur));
      const fa = actStates.find(s => s.id === cam.focus) || actStates[0];
      const fxp = fa ? fa.X : 960, fyp = fa ? fa.hipY - 260 : 520;
      const cx0 = 960, cy0 = 540;
      const fcx = lerp(960, fxp, 0.75), fcy = lerp(540, fyp + 20, 0.55);
      if (mode === 'hold') return { S: 1.0, cx: cx0, cy: cy0 };
      if (mode === 'pull') return { S: lerp(1 + amt, 1.0, p), cx: lerp(fcx, cx0, p), cy: lerp(fcy, cy0, p) };
      if (mode === 'pan_l') return { S: 1.12, cx: lerp(1100, 820, p), cy: 560 };
      if (mode === 'pan_r') return { S: 1.12, cx: lerp(820, 1100, p), cy: 560 };
      if (mode === 'close') { const q = ease((lt / dur - 0.55) / 0.35); return { S: lerp(1.05, 2.1, q), cx: lerp(cx0, fxp, q), cy: lerp(cy0, fyp - 10, q) }; }
      return { S: lerp(1.0, 1 + amt, p), cx: lerp(cx0, fcx, p), cy: lerp(cy0, fcy, p) };
    }

    function drawFrame(t) {
      const sc0 = sceneAt(t);
      x.setTransform(1, 0, 0, 1, 0, 0); x.globalAlpha = 1; x.globalCompositeOperation = 'source-over'; x.fillStyle = '#efe2c9'; x.fillRect(0, 0, W, H);
      if (!sc0) return;
      const sc = compileScene(sc0), pl = sc._place, dur = sc.t1 - sc.t0, lt = clamp(t - sc.t0, 0, dur);
      sc._t = t;
      // trạng thái các diễn viên (làm trước để máy quay biết chỗ nhìn)
      const states = sc.actors.map(a => Object.assign({ id: a.id, a }, actorState(a, sc, lt, pl)));
      const cam = cameraOf(sc, lt, dur, states);
      const sway = Math.sin(t * 2.1) * 3 + Math.sin(t * 5.3) * 1.1, roll = Math.sin(t * 2.1 + 0.6) * 0.0022;
      x.setTransform(cam.S * W / 1920, 0, 0, cam.S * W / 1920, W / 2 - cam.S * cam.cx * W / 1920, H / 2 - cam.S * cam.cy * W / 1920);
      x.save(); x.translate(960 + (pl.sway === false ? 0 : sway), 540); x.rotate(pl.sway === false ? 0 : roll); x.translate(-960, -540);
      const tod = sc.tod || 'day';
      pl.bg(t, tod);
      // người đứng thế chỗ: ngồi vẽ trước, đứng vẽ sau
      const occupied = new Set(sc.actors.map(a => (slotOf(pl, a.keys[0].at, a.idx) || {}).x));
      if (pl.extras) pl.extras(t, sc.extras ?? 0, occupied, { drawPerson, standLegs, seatLegs, roleOf, hashStr, ROLES, faceOf });
      const order = states.slice().sort((p, q) => (q.sitK - p.sitK) || (p.X - q.X));
      const fxQueue = [];
      for (const s of order) {
        const a = s.a, sway2 = Math.sin(t * 2.1 + a.idx) * 4 * (1 - s.sitK * 0.4);
        const blink = (Math.sin(t * 0.9 + a.idx * 3.1) > 0.985);
        const key = s.key;
        const o = { x: s.X + sway2, hipY: s.hipY, f: s.f, pal: a.pal, seed: a.seed, legs: s.legs, hl: s.hl, hr: s.hr, hold: s.hold, down: s.down, expr: s.expr, look: [s.f * 0.4, s.down ? 0.9 : 0.1], tilt: s.tilt, blink,
          t, shrug: s.shrug, cupTilt: s.cupTilt, slump: s.down * 8, headDy: s.down * 24, headDx: 0, hpOn: s.hpOn, photo: s.photo };
        // chân theo thân (lệch sway)
        const dx = sway2; if (dx) { o.legs = { k: s.legs.k.map(p => [p[0] + dx, p[1]]), f: s.legs.f.map(p => [p[0] + dx, p[1]]) }; o.hl = [s.hl[0] + dx, s.hl[1]]; o.hr = [s.hr[0] + dx, s.hr[1]]; }
        s.res = drawPerson(o);
        if (key.fx) {
          const t0 = key.t, k = Math.min(seg(lt, t0, t0 + 0.3), 1 - seg(lt, t0 + (key.fxDur || 1.8) - 0.4, t0 + (key.fxDur || 1.8)));
          fxQueue.push([key.fx, s.res.hc, k]);
        }
      }
      if (pl.fg) pl.fg(t, tod);
      for (const [kind, hc, k] of fxQueue) drawFx(kind, hc, k, t);
      x.restore();
      x.setTransform(1, 0, 0, 1, 0, 0);
      // giấy, viền tối, màu theo giờ
      x.save(); x.globalCompositeOperation = 'multiply'; x.globalAlpha = 0.55; x.fillStyle = grainPat; x.fillRect(0, 0, W, H);
      const v = x.createRadialGradient(W / 2, H / 2, H * 0.4, W / 2, H / 2, H * 1.15); v.addColorStop(0, 'rgba(255,255,255,0)'); v.addColorStop(1, 'rgba(120,92,70,.42)');
      x.globalAlpha = 1; x.fillStyle = v; x.fillRect(0, 0, W, H);
      const mood = sc.mood || '';
      const tint = tod === 'evening' ? ['#e59a5a', 0.18] : tod === 'night' ? ['#3a4a78', 0.34] : mood === 'cool' || mood === 'sad' ? ['#7f93b0', 0.2] : mood === 'warm' ? ['#f0b46a', 0.1] : null;
      if (tint) { x.globalAlpha = tint[1]; x.fillStyle = tint[0]; x.fillRect(0, 0, W, H); }
      x.restore();
      // chú thích
      for (const c of (sc.captions || [])) drawCaption(c.text, Math.min(seg(t, c.t0, c.t0 + 0.35), 1 - seg(t, c.t1 - 0.3, c.t1)));
      // mờ qua giấy giữa các cảnh
      const fin = 1 - seg(t, sc.t0, sc.t0 + FADE), fout = seg(t, sc.t1 - FADE, sc.t1), fade = sc.noFadeIn && !fout ? 0 : Math.max(sc.noFadeIn ? 0 : fin, sc.noFadeOut ? 0 : fout);
      if (fade > 0.01) { x.save(); x.globalAlpha = fade; x.fillStyle = '#efe2c9'; x.fillRect(0, 0, W, H); x.restore(); }
    }

    function setTimeline(t) { tl = t; for (const k of Object.keys(places)) delete places[k]; }
    return { setTimeline, drawFrame, sceneAt, helpers: G, placeSlots: name => Object.assign({}, placeOf(name).slots) };
  }

  return { create, registerPlace, ROLES, FACES, POSES, roleOf, faceOf, poseOf, FLOOR, TRANS, vocabulary: () => ({ roles: Object.keys(ROLES), faces: Object.keys(FACES), poses: Object.keys(POSES), places: Object.keys(placeFactories) }) };
});
