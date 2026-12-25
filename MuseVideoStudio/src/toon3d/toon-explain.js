// Hình giải thích của tab «Hoạt hình» (vẽ 2D lên khung đã dựng): nhãn ngày, đếm người, bản đồ có mũi tên, thẻ nhân chứng, câu trích trên giấy, cận vật trên nền tối.
// Tất cả do mã này vẽ; bản đồ dùng đường biên Natural Earth (public domain) đã có trong Muse (assets/maphist/world.json.gz).
import { drawChibi, KITS } from './toon3d.js';

const INK = '#2a2420';
const ease = k => k < 0 ? 0 : k > 1 ? 1 : k * k * (3 - 2 * k);
let WORLD = null;
export async function loadWorld(url = 'assets/maphist/world.json.gz') {
  try { const r = await fetch(url); const ds = r.body.pipeThrough(new DecompressionStream('gzip')); WORLD = JSON.parse(await new Response(ds).text()); } catch { WORLD = null; }
  return Boolean(WORLD);
}
function font(c, px, w = 800, fam = '"Segoe UI", "Noto Sans", "DejaVu Sans", sans-serif') { c.font = `${w} ${px}px ${fam}`; }
function wrap(c, text, maxW) { const words = String(text).split(/\s+/), lines = []; let cur = ''; for (const w of words) { const n = cur ? cur + ' ' + w : w; if (cur && c.measureText(n).width > maxW) { lines.push(cur); cur = w; } else cur = n; } if (cur) lines.push(cur); return lines; }
function rr(c, x, y, w, h, r) { c.beginPath(); c.roundRect(x, y, w, h, r); }

// Nhãn ngày / nơi / nhiệt độ ở góc trên trái, trượt vào.
function stamp(c, W, H, it, k) {
  // Bật ra như nhãn của phim mẫu: phóng từ 0 lên hơi quá cỡ rồi về đúng cỡ trong ~0,3 giây, tắt bằng thu nhỏ nhanh.
  const u = H / 1080, dur = Math.max(.001, (it.f1 - it.f0)), q = Math.min(1, k * 9), out = Math.min(1, (1 - k) * 12);
  const pop = q < 1 ? (q < .7 ? q / .7 * 1.15 : 1.15 - (q - .7) / .3 * .15) : 1, sc = pop * (out < 1 ? out : 1);
  font(c, 60 * u, 900); const w = c.measureText(it.text).width + 60 * u, h = 92 * u, x = 56 * u, y = 52 * u;
  c.save(); c.translate(x, y + h / 2); c.scale(sc, sc); c.fillStyle = '#1d2026'; rr(c, 0, -h / 2, w, h, 16 * u); c.fill(); c.lineWidth = 5 * u; c.strokeStyle = '#fff'; c.stroke();
  c.fillStyle = '#fff'; c.textBaseline = 'middle'; c.fillText(it.text, 30 * u, 2 * u); c.restore();
  return false;
}
// Hàng người tượng trưng: n người (tối đa 20 hình), mờ dần còn «left».
function count(c, W, H, it, k, kit) {
  // Bộ đếm kiểu phim mẫu: cảnh phía sau mờ đi, từng người lính nhỏ bật ra lần lượt (nảy), con số to đếm lên, nhãn trên dải tối; người «mất» mờ dần còn «left».
  const u = H / 1080;
  c.save(); c.filter = `blur(${Math.round(14 * u)}px)`; c.drawImage(c.canvas, 0, 0, W, H); c.filter = 'none'; c.fillStyle = 'rgba(244,240,230,.72)'; c.fillRect(0, 0, W, H); c.restore();
  const icons = Math.min(20, it.n), keep = it.n ? Math.max(it.left ? 1 : 0, Math.round(icons * it.left / it.n)) : icons, cols = Math.min(10, icons), rows = Math.ceil(icons / cols);
  const rh = Math.min(290 * u, (H * .74 - 96 * u - H * .3) / rows), ic = rh / (290 * u), cw = Math.min(220 * u * ic, (W - 300 * u) / cols), x0 = W / 2 - cw * cols / 2, y0 = H * .3, fade = ease((k - .55) / .3), kitDef = kit || { tunic: '#6b7d45', tunic2: '#56653a', skin: '#f7ebe0', helmet: 'helmet', helmetCol: '#5d6b45', modern: true, glove: '#f6f2ec' };
  const cv = count.cv || (count.cv = document.createElement('canvas')); cv.width = 256; cv.height = 400; const cc = cv.getContext('2d');
  for (let i = 0; i < icons; i++) { const at = .06 + i * (.35 / icons), q = Math.max(0, Math.min(1, (k - at) / .08)); if (q <= 0) continue;
    const pop = q < 1 ? (q < .7 ? q / .7 * 1.18 : 1.18 - (q - .7) / .3 * .18) : 1, gone = i >= keep, cx = x0 + (i % cols + .5) * cw, cy = y0 + Math.floor(i / cols) * rh;
    drawChibi(cc, { kitDef, pose: 'stand', face: gone && fade > .5 ? 'worry' : 'calm', phase: i * .7, spear: false, mus: i % 3 === 1 }, k * 6);
    c.save(); c.globalAlpha *= gone ? 1 - .85 * fade : 1; const h = 300 * u * ic * pop, w = h * 256 / 400; c.drawImage(cv, cx - w / 2, cy + 260 * u * ic - h, w, h); c.restore(); }
  const cnt = Math.max(0, Math.min(1, (k - .02) / .3)), shown = Math.round(fade > 0 ? it.n - (it.n - it.left) * fade : it.n * ease(cnt)), bump = 1 + .12 * Math.max(0, 1 - Math.abs(cnt - 1) * 8);
  c.save(); c.translate(W / 2, H * .22); c.scale(bump, bump); font(c, 140 * u, 900); c.textAlign = 'center'; c.textBaseline = 'alphabetic'; c.lineWidth = 14 * u; c.strokeStyle = '#fff'; c.lineJoin = 'round';
  const txt = shown.toLocaleString('en-US'); c.strokeText(txt, 0, 0); c.fillStyle = fade > .3 && it.left < it.n ? '#b3262f' : INK; c.fillText(txt, 0, 0); c.restore();
  const lab = (it.left < it.n && fade > .1 ? `${it.left.toLocaleString('en-US')} of ${it.n.toLocaleString('en-US')} ${it.label || ''}` : `${it.label || ''}`).trim().toUpperCase();
  if (lab) { font(c, 46 * u, 800); const lw = c.measureText(lab).width + 70 * u, ly = Math.min(H * .74 - 76 * u, y0 + rows * rh + 10 * u); c.fillStyle = '#1d2026'; rr(c, W / 2 - lw / 2, ly, lw, 76 * u, 38 * u); c.fill(); c.fillStyle = '#fff'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(lab, W / 2, ly + 40 * u); }
  c.textAlign = 'left'; c.textBaseline = 'alphabetic'; return true;
}
// Bản đồ phẳng: đất liền, biên giới (bỏ biên giới hiện đại khi chuyện trước 1800), hai điểm và mũi tên đỏ chạy dần.
function map(c, W, H, it, k, era) {
  const u = H / 1080, A = it.fromLL, B = it.toLL; c.fillStyle = '#a9cfe3'; c.fillRect(0, 0, W, H);
  const lat0 = (A[0] + B[0]) / 2, lon0 = (A[1] + B[1]) / 2, cosl = Math.cos(lat0 * Math.PI / 180);
  const d0 = Math.max(Math.abs(A[0] - B[0]), Math.abs(A[1] - B[1]) * cosl), span = Math.max(d0, d0 < 1.5 ? 4.5 : 3) * 1.9,   /* một điểm (hay hai điểm sát nhau): lùi ra cho thấy đất liền quanh đó, không chỉ biển */ zoom = 1 - .06 * ease(k), sc = H / (span * zoom);
  const P = (lat, lon) => [W / 2 + (lon - lon0) * cosl * sc, H * .42 - (lat - lat0) * sc];   /* hai điểm và tên nằm trên dải phụ đề */
  const borders = !/ancient|medieval|classical|napole|1[0-7]\d\d/.test(String(era || ''));
  if (WORLD) for (const ct of WORLD.countries || []) for (const ring of [].concat(ct.p && typeof ct.p[0] === 'number' ? [ct.p] : (ct.p || []))) {
    if (!ring || ring.length < 6) continue; c.beginPath();
    for (let i = 0; i < ring.length; i += 2) { const [x, y] = P(ring[i + 1] / 100, ring[i] / 100); i ? c.lineTo(x, y) : c.moveTo(x, y); }
    c.closePath(); c.fillStyle = '#ece4cf'; c.fill(); if (borders) { c.lineWidth = 1.6 * u; c.strokeStyle = '#b9ab8e'; c.stroke(); } }
  else { c.fillStyle = '#ece4cf'; c.fillRect(W * .05, H * .05, W * .9, H * .9); }
  const [ax, ay] = P(...A), [bx, by] = P(...B), mx = (ax + bx) / 2 - (by - ay) * .25, my = (ay + by) / 2 + (bx - ax) * .25, g = ease(Math.min(1, k * 1.6));
  const one = Math.hypot(bx - ax, by - ay) < 40 * u;   // một nơi: một chấm có vòng toả, không mũi tên, không hai nhãn chồng nhau
  if (one) { const r = (20 + 60 * ((k * 2.5) % 1)) * u; c.lineWidth = 6 * u; c.strokeStyle = `rgba(210,58,46,${1 - (k * 2.5) % 1})`; c.beginPath(); c.arc(bx, by, r, 0, 7); c.stroke(); }
  if (!one) { c.lineWidth = 16 * u; c.lineCap = 'round'; c.strokeStyle = '#d23a2e'; c.beginPath(); c.moveTo(ax, ay);
  const N = 40; let px = ax, py = ay, qx = ax, qy = ay; for (let i = 1; i <= N * g; i++) { const t = i / N; qx = px; qy = py; px = (1 - t) * (1 - t) * ax + 2 * (1 - t) * t * mx + t * t * bx; py = (1 - t) * (1 - t) * ay + 2 * (1 - t) * t * my + t * t * by; c.lineTo(px, py); } c.stroke();
  if (g > .05) { const an = Math.atan2(py - qy, px - qx); c.fillStyle = '#d23a2e'; c.beginPath(); c.moveTo(px + Math.cos(an) * 34 * u, py + Math.sin(an) * 34 * u); c.lineTo(px + Math.cos(an + 2.4) * 30 * u, py + Math.sin(an + 2.4) * 30 * u); c.lineTo(px + Math.cos(an - 2.4) * 30 * u, py + Math.sin(an - 2.4) * 30 * u); c.closePath(); c.fill(); } }
  for (const [x, y, name] of one ? [[bx, by, it.to || it.from]] : [[ax, ay, it.from], [bx, by, it.to]]) { c.fillStyle = '#fff'; c.strokeStyle = INK; c.lineWidth = 5 * u; c.beginPath(); c.arc(x, y, 13 * u, 0, 7); c.fill(); c.stroke();
    if (name) { font(c, 36 * u, 800); const w = c.measureText(name).width + 28 * u; c.fillStyle = '#fff'; rr(c, x + 20 * u, y - 52 * u, w, 52 * u, 8 * u); c.fill(); c.stroke(); c.fillStyle = INK; c.textBaseline = 'middle'; c.fillText(name, x + 34 * u, y - 26 * u); } }
  return true;
}
// Thẻ nhân chứng: tấm ảnh trắng nghiêng (chân dung vẽ của Muse, không phải ảnh thật) và nhãn tên.
// Số liệu bật lên trên hình (như phim mẫu: nhiệt độ, tấn, cỡ nòng, số máy bay…): ô bo tròn số to + nhãn nhỏ, bật nảy rồi thu lại.
// it.value (chuỗi số thật, vd «76 mm»), it.label, it.x / it.y (0–1, chỗ đặt), it.tone 'cold' | 'warn' | ''
function fact(c, W, H, it, k) {
  const u = H / 1080 * 1.4, q = Math.min(1, k * 7), out = Math.min(1, (1 - k) * 10), pop = q < 1 ? (q < .65 ? q / .65 * 1.18 : 1.18 - (q - .65) / .35 * .18) : 1, sc = pop * Math.min(1, out);
  const x = (it.x ?? .78) * W, y = (it.y ?? .3) * H, bg = it.tone === 'cold' ? '#2f6fb3' : it.tone === 'warn' ? '#c0392b' : '#1d2026';
  font(c, 78 * u, 900); const vw = c.measureText(it.value || '').width; font(c, 30 * u, 800); const lw = c.measureText(String(it.label || '').toUpperCase()).width;
  const w = Math.max(vw, lw) + 70 * u, h = (it.label ? 150 : 108) * u;
  c.save(); c.translate(x, y); c.scale(sc, sc); c.rotate(-.035); c.fillStyle = 'rgba(0,0,0,.25)'; rr(c, -w / 2 + 8 * u, -h / 2 + 10 * u, w, h, 22 * u); c.fill();
  c.fillStyle = bg; rr(c, -w / 2, -h / 2, w, h, 22 * u); c.fill(); c.lineWidth = 6 * u; c.strokeStyle = '#fff'; c.stroke();
  c.fillStyle = '#fff'; c.textAlign = 'center'; c.textBaseline = 'middle'; font(c, 78 * u, 900); c.fillText(it.value || '', 0, it.label ? -18 * u : 0);
  if (it.label) { font(c, 30 * u, 800); c.fillStyle = 'rgba(255,255,255,.85)'; c.fillText(String(it.label).toUpperCase(), 0, 44 * u); }
  c.restore(); c.textAlign = 'left'; c.textBaseline = 'alphabetic'; return false;
}
function card(c, W, H, it, k, kit, frame) {
  const u = H / 1080; c.save(); if (frame) c.drawImage(frame, 0, 0, W, H); c.fillStyle = 'rgba(20,24,30,.45)'; c.fillRect(0, 0, W, H);
  const q = Math.min(1, k * 5), back = 1 + 1.7 * Math.pow(q - 1, 3) + .7 * Math.pow(q - 1, 2), cx = W * .5 + (1 - back) * W * .7, cy = H * .5; c.translate(cx, cy); c.rotate(-.05 + (1 - Math.min(1, q)) * .2);
  c.fillStyle = '#fbfaf6'; c.shadowColor = 'rgba(0,0,0,.35)'; c.shadowBlur = 30 * u; c.fillRect(-250 * u, -320 * u, 500 * u, 600 * u); c.shadowBlur = 0;
  c.fillStyle = '#cfd9e2'; c.fillRect(-215 * u, -285 * u, 430 * u, 440 * u);
  const pc = document.createElement('canvas'); pc.width = 256; pc.height = 400; drawChibi(pc.getContext('2d'), { kitDef: kit || KITS.mac, face: 'calm' }, 0);
  c.save(); c.beginPath(); c.rect(-215 * u, -285 * u, 430 * u, 440 * u); c.clip(); c.drawImage(pc, 0, 0, 256, 300, -230 * u, -320 * u, 460 * u, 540 * u); c.restore();
  font(c, 46 * u, 800); c.fillStyle = INK; c.textAlign = 'center'; c.fillText(it.name || '', 0, 220 * u); font(c, 30 * u, 600); c.fillStyle = '#5a5f66'; c.fillText(it.note || '', 0, 262 * u); c.restore();
  return true;
}
// Câu trích: tờ giấy trên bàn gỗ tối, ngọn nến ấm.
function quote(c, W, H, it, k) {
  const u = H / 1080, g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#2b1e16'); g.addColorStop(1, '#4a3424'); c.fillStyle = g; c.fillRect(0, 0, W, H);
  const glow = c.createRadialGradient(W * .82, H * .3, 10, W * .82, H * .3, H * .7); glow.addColorStop(0, 'rgba(255,200,120,.35)'); glow.addColorStop(1, 'rgba(255,200,120,0)'); c.fillStyle = glow; c.fillRect(0, 0, W, H);
  c.fillStyle = '#e9e1cf'; c.fillRect(W * .82 - 16 * u, H * .36, 32 * u, 150 * u); c.fillStyle = '#ffd27a'; c.beginPath(); c.ellipse(W * .82, H * .33, 12 * u, 26 * u, 0, 0, 7); c.fill();
  c.save(); c.translate(W * .45, H * .42); c.scale(.86, .86); c.rotate(-.03); c.fillStyle = '#f1e8d2'; c.shadowColor = 'rgba(0,0,0,.4)'; c.shadowBlur = 24 * u; c.fillRect(-560 * u, -340 * u, 1120 * u, 640 * u); c.shadowBlur = 0;
  font(c, 54 * u, 600, 'Georgia, "DejaVu Serif", serif'); c.fillStyle = '#2b2522';
  const lines = wrap(c, '“' + it.text + '”', 960 * u), shown = Math.ceil(lines.length * Math.min(1, k * 2.2));
  lines.slice(0, shown).forEach((l, i) => c.fillText(l, -490 * u, (-250 + i * 76) * u));
  if (it.who) { font(c, 40 * u, 700, 'Georgia, "DejaVu Serif", serif'); c.fillStyle = '#6a4a2c'; c.fillText('— ' + it.who, -490 * u, (-250 + lines.length * 76 + 50) * u); }
  c.restore(); return true;
}
// Cận một vật trên nền tối có quầng sáng.
const OBJ = {
  bread(c, u) { c.fillStyle = '#c98a45'; c.beginPath(); c.ellipse(0, 0, 220 * u, 120 * u, 0, 0, 7); c.fill(); c.stroke(); c.strokeStyle = '#8a5a2a'; for (const x of [-90, 0, 90]) { c.beginPath(); c.moveTo((x - 30) * u, -60 * u); c.lineTo((x + 30) * u, 40 * u); c.stroke(); } },
  helmet(c, u) { c.fillStyle = '#5d6b45'; c.beginPath(); c.moveTo(-230 * u, 60 * u); c.quadraticCurveTo(-220 * u, -200 * u, 0, -200 * u); c.quadraticCurveTo(220 * u, -200 * u, 230 * u, 60 * u); c.quadraticCurveTo(0, 20 * u, -230 * u, 60 * u); c.fill(); c.stroke(); },
  shield(c, u) { c.fillStyle = '#c99a3e'; c.beginPath(); c.arc(0, 0, 220 * u, 0, 7); c.fill(); c.stroke(); c.beginPath(); c.arc(0, 0, 150 * u, 0, 7); c.stroke(); c.fillStyle = '#e4c27a'; c.beginPath(); c.arc(0, 0, 40 * u, 0, 7); c.fill(); c.stroke(); },
  spear(c, u) { c.rotate(-.6); c.fillStyle = '#7a5432'; c.fillRect(-420 * u, -10 * u, 700 * u, 20 * u); c.strokeRect(-420 * u, -10 * u, 700 * u, 20 * u); c.fillStyle = '#d7dade'; c.beginPath(); c.moveTo(280 * u, -34 * u); c.lineTo(420 * u, 0); c.lineTo(280 * u, 34 * u); c.closePath(); c.fill(); c.stroke(); },
  rifle(c, u) { c.rotate(-.1); const P = (pts, col) => { c.fillStyle = col; c.beginPath(); pts.forEach(([x, y], i) => i ? c.lineTo(x * u, y * u) : c.moveTo(x * u, y * u)); c.closePath(); c.fill(); c.stroke(); };
    P([[180, -22], [470, -22], [470, -6], [180, -6]], '#3b3d40');                                   // nòng
    P([[470, -30], [482, -30], [482, -2], [470, -2]], '#3b3d40');                                   // đầu ruồi
    P([[-470, 6], [-450, -44], [-250, -22], [-120, -26], [200, -22], [210, 8], [-60, 14], [-150, 40], [-250, 26], [-450, 92], [-480, 78]], '#8a5a32');   // báng và ốp gỗ liền
    P([[-130, -40], [40, -40], [60, -22], [-120, -22]], '#4a4c50');                                 // hộp khoá nòng
    c.beginPath(); c.arc(-60 * u, 34 * u, 26 * u, 0, Math.PI); c.stroke();                           // vòng cò
    c.strokeStyle = '#5a3b22'; c.lineWidth = 7 * u; c.beginPath(); c.moveTo(-380 * u, 60 * u); c.quadraticCurveTo(-80 * u, 130 * u, 150 * u, 8 * u); c.stroke(); },
  letter(c, u) { c.fillStyle = '#f1e8d2'; c.fillRect(-200 * u, -260 * u, 400 * u, 520 * u); c.strokeRect(-200 * u, -260 * u, 400 * u, 520 * u); c.strokeStyle = '#9a8e78'; for (let y = -200; y < 220; y += 46) { c.beginPath(); c.moveTo(-160 * u, y * u); c.lineTo(160 * u, y * u); c.stroke(); } },
  lamp(c, u) { c.fillStyle = '#b08a3a'; c.fillRect(-40 * u, -40 * u, 80 * u, 240 * u); c.strokeRect(-40 * u, -40 * u, 80 * u, 240 * u); c.fillStyle = '#ffcf6a'; c.beginPath(); c.ellipse(0, -90 * u, 30 * u, 60 * u, 0, 0, 7); c.fill(); },
  coin(c, u) { c.fillStyle = '#d9b04a'; c.beginPath(); c.arc(0, 0, 200 * u, 0, 7); c.fill(); c.stroke(); c.beginPath(); c.arc(0, 0, 160 * u, 0, 7); c.stroke(); },
  bullet(c, u) { c.fillStyle = '#c9a24a'; c.fillRect(-50 * u, -120 * u, 100 * u, 320 * u); c.strokeRect(-50 * u, -120 * u, 100 * u, 320 * u); c.fillStyle = '#b87333'; c.beginPath(); c.moveTo(-50 * u, -120 * u); c.quadraticCurveTo(0, -300 * u, 50 * u, -120 * u); c.closePath(); c.fill(); c.stroke(); },
  boot(c, u) { c.fillStyle = '#4a3324'; c.beginPath(); c.moveTo(-120 * u, -240 * u); c.lineTo(60 * u, -240 * u); c.lineTo(60 * u, 60 * u); c.lineTo(240 * u, 100 * u); c.lineTo(240 * u, 180 * u); c.lineTo(-120 * u, 180 * u); c.closePath(); c.fill(); c.stroke(); },
  map(c, u) { c.fillStyle = '#e9dcb4'; c.fillRect(-320 * u, -220 * u, 640 * u, 440 * u); c.strokeRect(-320 * u, -220 * u, 640 * u, 440 * u); c.strokeStyle = '#d23a2e'; c.lineWidth = 12 * u; c.beginPath(); c.moveTo(-220 * u, 120 * u); c.quadraticCurveTo(0, -160 * u, 220 * u, -60 * u); c.stroke(); },
  medal(c, u) { c.fillStyle = '#b8342c'; c.fillRect(-70 * u, -260 * u, 140 * u, 160 * u); c.strokeRect(-70 * u, -260 * u, 140 * u, 160 * u); c.fillStyle = '#d9b04a'; c.beginPath(); c.arc(0, 20 * u, 130 * u, 0, 7); c.fill(); c.stroke(); },
};
function object(c, W, H, it, k) {
  const u = H / 1080, bg = c.createRadialGradient(W / 2, H * .45, 20, W / 2, H * .45, H * .8); bg.addColorStop(0, '#3a3226'); bg.addColorStop(1, '#0d0b09'); c.fillStyle = bg; c.fillRect(0, 0, W, H);
  c.save(); c.translate(W / 2, H * .4); const s = (.9 + .1 * ease(k)) * .82; c.scale(s, s); c.lineWidth = 8 * u; c.strokeStyle = INK; c.lineJoin = 'round'; (OBJ[it.what] || OBJ.letter)(c, u); c.restore();
  if (it.label) { font(c, 48 * u, 800); c.fillStyle = '#f2ece0'; c.textAlign = 'center'; c.fillText(it.label, W / 2, H * .7); c.textAlign = 'left'; }   // nhãn ngay dưới vật, chừa dải dưới cho phụ đề
  return true;
}
// Vẽ hình giải thích đang chạy (nếu có) lên ctx; trả true nếu che kín cả khung.
export function drawExplain(c, W, H, sc, f, frame, ctx = {}) {
  const it = (sc.explain || []).find(x => f >= x.f0 && f < x.f1); if (!it || it.kind === 'xray') return false;
  const k = (f - it.f0) / Math.max(1e-3, it.f1 - it.f0);
  const fade = Math.min(1, k * 8, (1 - k) * 8);
  c.save();
  if (it.kind !== 'stamp') c.globalAlpha = Math.max(0, Math.min(1, fade));
  if (/^(map|quote|object|count)$/.test(it.kind)) { const z = 1 + .07 * k; c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-W / 2, -H / 2 - H * .01 * k); }   // thẻ toàn khung đẩy máy chậm vào, không đứng yên như ảnh tĩnh
  const full = it.kind === 'stamp' ? stamp(c, W, H, it, k) : it.kind === 'count' ? count(c, W, H, it, k, ctx.kitA) : it.kind === 'map' ? map(c, W, H, it, k, ctx.era) : it.kind === 'card' ? card(c, W, H, it, k, ctx.kitOf && ctx.kitOf(it.who), frame) : it.kind === 'quote' ? quote(c, W, H, it, k) : it.kind === 'object' ? object(c, W, H, it, k) : it.kind === 'fact' ? fact(c, W, H, it, k) : false;
  c.restore(); return full;
}
export const xrayActive = (sc, f) => (sc.explain || []).some(x => x.kind === 'xray' && f >= x.f0 && f < x.f1);
