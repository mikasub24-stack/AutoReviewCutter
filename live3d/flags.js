// Cờ các nước vẽ bằng canvas, dùng chung cho cột cờ (story.js), tàu thuyền (boats.js). Không có cờ quốc xã, không có chữ vạn:
// phe Đức hai cuộc thế chiến dùng cờ ba sọc đen-trắng-đỏ có chữ thập sắt (de_bwr); cờ đen-đỏ-vàng chỉ cho thời hiện đại.
// Trung Quốc thời Thế chiến 2 là Trung Hoa Dân Quốc (tw), Muse ghi sẵn trong sides[].flag.
import * as THREE from 'three';

export function ironCross(x, cx, cy, r, fill = '#000', edge = '#fff') {
  const arm = (k, rr, w0, w1) => { const a = k * Math.PI / 2, ux = Math.cos(a), uy = Math.sin(a), vx = -uy, vy = ux; x.beginPath(); x.moveTo(cx + vx * w0, cy + vy * w0); x.lineTo(cx + ux * rr + vx * w1, cy + uy * rr + vy * w1); x.lineTo(cx + ux * rr - vx * w1, cy + uy * rr - vy * w1); x.lineTo(cx - vx * w0, cy - vy * w0); x.closePath(); x.fill(); };
  x.fillStyle = edge; for (let k = 0; k < 4; k++) arm(k, r + r * .08, r * .18, r * .56 + r * .08);
  x.fillStyle = fill; for (let k = 0; k < 4; k++) arm(k, r, r * .11, r * .56);
}

// id: mã cờ (sides[].flag) hoặc mã nước; era: 'ww1' | 'ww2' | 'vietnam' | 'modern' ...; trả về canvas 512x320 hoặc null nếu chưa có cờ đó
export function flagCanvas(id, era = 'ww2') {
  const W = 512, H = 320, c = document.createElement('canvas'); c.width = W; c.height = H; const x = c.getContext('2d'); const bands = (cols, vert) => cols.forEach((col, i) => { x.fillStyle = col; vert ? x.fillRect(W * i / cols.length, 0, W / cols.length + 1, H) : x.fillRect(0, H * i / cols.length, W, H / cols.length + 1); });
  if (id === 'de' && era !== 'modern') id = 'de_bwr';
  if (id === 'cn' && (era === 'ww2' || era === 'ww1')) id = 'tw';
  const star = (cx, cy, r, col, rot = -Math.PI / 2) => { x.fillStyle = col; x.beginPath(); for (let i = 0; i < 10; i++) { const rr = i % 2 ? r * .382 : r, an = rot + i * Math.PI / 5; x.lineTo(cx + Math.cos(an) * rr, cy + Math.sin(an) * rr); } x.closePath(); x.fill(); };
  const union = (x0, y0, w, h) => { x.save(); x.beginPath(); x.rect(x0, y0, w, h); x.clip(); x.fillStyle = '#012169'; x.fillRect(x0, y0, w, h); x.strokeStyle = '#fff'; x.lineWidth = h * .2; x.beginPath(); x.moveTo(x0, y0); x.lineTo(x0 + w, y0 + h); x.moveTo(x0 + w, y0); x.lineTo(x0, y0 + h); x.stroke(); x.strokeStyle = '#c8102e'; x.lineWidth = h * .07; x.stroke(); x.fillStyle = '#fff'; x.fillRect(x0 + w / 2 - h * .17, y0, h * .34, h); x.fillRect(x0, y0 + h / 2 - h * .17, w, h * .34); x.fillStyle = '#c8102e'; x.fillRect(x0 + w / 2 - h * .1, y0, h * .2, h); x.fillRect(x0, y0 + h / 2 - h * .1, w, h * .2); x.restore(); };
  switch (id) {
    case 'us': bands(Array.from({ length: 13 }, (_, i) => i % 2 ? '#ffffff' : '#b22234'), false); x.fillStyle = '#3c3b6e'; x.fillRect(0, 0, W * .4, H * 7 / 13); for (let r = 0; r < 5; r++) for (let q = 0; q < 6; q++) star(W * .4 * (q + .5) / 6, H * 7 / 13 * (r + .5) / 5, 9, '#fff'); break;
    case 'gb': union(0, 0, W, H); break;
    case 'fr': bands(['#0055a4', '#ffffff', '#ef4135'], true); break;
    case 'de': bands(['#000000', '#dd0000', '#ffce00'], false); break;   /* chỉ thời hiện đại */
    case 'it': bands(['#009246', '#ffffff', '#ce2b37'], true); if (era === 'ww2' || era === 'ww1') { x.fillStyle = '#1f4fa8'; x.fillRect(W / 2 - 38, H / 2 - 50, 76, 96); x.fillStyle = '#c8102e'; x.fillRect(W / 2 - 32, H / 2 - 44, 64, 84); x.fillStyle = '#fff'; x.fillRect(W / 2 - 8, H / 2 - 44, 16, 84); x.fillRect(W / 2 - 32, H / 2 - 12, 64, 16); } break;   /* Vương quốc Ý: ba sọc có khiên Savoy */
    case 'de_bwr': bands(['#000000', '#ffffff', '#dd0000'], false); ironCross(x, W / 2, H / 2, H * .34); break;
    case 'tw': x.fillStyle = '#fe0000'; x.fillRect(0, 0, W, H); x.fillStyle = '#000095'; x.fillRect(0, 0, W / 2, H / 2); { const cx = W / 4, cy = H / 4; x.fillStyle = '#fff'; x.beginPath(); for (let i = 0; i < 24; i++) { const a = -Math.PI / 2 + i * Math.PI / 12, rr = i % 2 ? 30 : 60; x.lineTo(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr); } x.closePath(); x.fill(); x.fillStyle = '#000095'; x.beginPath(); x.arc(cx, cy, 32, 0, 6.283); x.fill(); x.fillStyle = '#fff'; x.beginPath(); x.arc(cx, cy, 27, 0, 6.283); x.fill(); } break;
    case 'pl': bands(['#ffffff', '#dc143c'], false); break;
    case 'nl': bands(['#ae1c28', '#ffffff', '#21468b'], false); break;
    case 'su': x.fillStyle = '#cc0000'; x.fillRect(0, 0, W, H); star(80, 46, 22, '#ffd700'); x.strokeStyle = '#ffd700'; x.lineCap = 'round'; x.lineWidth = 9; x.beginPath(); x.arc(84, 104, 30, Math.PI * .75, Math.PI * 1.95); x.stroke(); x.lineWidth = 8; x.beginPath(); x.moveTo(58, 136); x.lineTo(108, 82); x.stroke(); x.lineWidth = 16; x.beginPath(); x.moveTo(52, 92); x.lineTo(70, 74); x.stroke(); break;   /* sao vàng, búa liềm đơn giản */
    case 'jp': x.fillStyle = '#fff'; x.fillRect(0, 0, W, H); x.fillStyle = '#bc002d'; x.beginPath(); x.arc(W / 2, H / 2, H * .3, 0, 6.283); x.fill(); break;
    case 'vn': x.fillStyle = '#da251d'; x.fillRect(0, 0, W, H); star(W / 2, H / 2 + 8, 100, '#ffff00'); break;
    case 'cn': x.fillStyle = '#de2910'; x.fillRect(0, 0, W, H); star(90, 80, 56, '#ffde00'); [[170, 30], [200, 70], [200, 120], [170, 160]].forEach(([a, b]) => star(a, b, 18, '#ffde00', 0)); break;
    case 'kr': x.fillStyle = '#fff'; x.fillRect(0, 0, W, H); x.fillStyle = '#cd2e3a'; x.beginPath(); x.arc(W / 2, H / 2, 70, Math.PI, 0); x.fill(); x.fillStyle = '#0047a0'; x.beginPath(); x.arc(W / 2, H / 2, 70, 0, Math.PI); x.fill(); break;
    case 'au': case 'nz': x.fillStyle = '#012169'; x.fillRect(0, 0, W, H); union(0, 0, W / 2, H / 2); star(W / 4, H * .76, 34, '#fff'); [[.75, .22], [.64, .5], [.86, .46], [.75, .82]].forEach(([a, b]) => star(W * a, H * b, id === 'nz' ? 20 : 18, id === 'nz' ? '#c8102e' : '#fff')); break;
    case 'ca': if (era === 'ww2' || era === 'ww1') { x.fillStyle = '#c8102e'; x.fillRect(0, 0, W, H); union(0, 0, W / 2, H / 2); x.fillStyle = '#e8e2c8'; x.fillRect(W * .68, H * .36, 64, 76); x.fillStyle = '#2a6a3a'; x.fillRect(W * .68 + 8, H * .36 + 42, 48, 26); x.fillStyle = '#c8102e'; x.fillRect(W * .68 + 8, H * .36 + 8, 48, 14); break; }   /* Thế chiến: cờ Red Ensign của Canada; lá phong chỉ từ 1965 */
    x.fillStyle = '#fff'; x.fillRect(0, 0, W, H); x.fillStyle = '#d52b1e'; x.fillRect(0, 0, W * .25, H); x.fillRect(W * .75, 0, W * .25, H); x.beginPath(); x.moveTo(W / 2, H * .18); x.lineTo(W * .6, H * .45); x.lineTo(W * .66, H * .4); x.lineTo(W * .62, H * .68); x.lineTo(W * .5, H * .62); x.lineTo(W * .38, H * .68); x.lineTo(W * .34, H * .4); x.lineTo(W * .4, H * .45); x.closePath(); x.fill(); break;
    case 'fi': x.fillStyle = '#fff'; x.fillRect(0, 0, W, H); x.fillStyle = '#003580'; x.fillRect(W * .25, 0, 90, H); x.fillRect(0, H / 2 - 45, W, 90); break;
    case 'gr': bands(Array.from({ length: 9 }, (_, i) => i % 2 ? '#fff' : '#0d5eaf'), false); x.fillStyle = '#0d5eaf'; x.fillRect(0, 0, H * 5 / 9, H * 5 / 9); x.fillStyle = '#fff'; x.fillRect(H * 5 / 18 - 12, 0, 24, H * 5 / 9); x.fillRect(0, H * 5 / 18 - 12, H * 5 / 9, 24); break;
    case 'sv': x.fillStyle = '#ffd200'; x.fillRect(0, 0, W, H); x.fillStyle = '#da251d'; for (let k = 0; k < 3; k++) x.fillRect(0, H * (.375 + k * .1), W, H * .05); break;   /* sv = Nam Việt Nam (Muse), không phải Thụy Điển */
    // Thời cổ: cờ hiệu vẽ tay bằng canvas (Ba Tư: đĩa mặt trời có cánh, vua Achaemenid; Macedonia: sao mặt trời Vergina của nhà Argead)
    case 'persia': case 'persian': case 'achaemenid': {
      x.fillStyle = '#4a2358'; x.fillRect(0, 0, W, H);
      x.strokeStyle = '#d9ac3a'; x.lineWidth = 14; x.strokeRect(12, 12, W - 24, H - 24); x.lineWidth = 3; x.strokeRect(30, 30, W - 60, H - 60);
      const cx = W / 2, cy = H / 2 + 4, gold = '#e3b73e', deep = '#a8801f';
      for (const s of [-1, 1]) for (let l = 0; l < 3; l++) { x.fillStyle = l % 2 ? deep : gold; x.beginPath(); x.moveTo(cx + s * 34, cy - 26 + l * 15); x.lineTo(cx + s * (212 - l * 30), cy - 40 + l * 14); x.lineTo(cx + s * (198 - l * 30), cy - 18 + l * 14); x.lineTo(cx + s * 34, cy - 8 + l * 15); x.closePath(); x.fill(); }
      x.fillStyle = gold; for (let k = -1; k <= 1; k++) { x.beginPath(); x.moveTo(cx + k * 8, cy + 30); x.lineTo(cx + k * 40 - 10, cy + 92); x.lineTo(cx + k * 40 + 10, cy + 92); x.closePath(); x.fill(); }
      x.fillStyle = gold; x.beginPath(); x.arc(cx, cy, 38, 0, 6.283); x.fill(); x.strokeStyle = '#4a2358'; x.lineWidth = 5; x.beginPath(); x.arc(cx, cy, 27, 0, 6.283); x.stroke(); x.fillStyle = deep; x.beginPath(); x.arc(cx, cy, 15, 0, 6.283); x.fill();
      break; }
    case 'macedon': case 'macedonia': case 'macedonian': {
      x.fillStyle = '#8c1d2a'; x.fillRect(0, 0, W, H);
      x.strokeStyle = '#e8c04a'; x.lineWidth = 12; x.strokeRect(12, 12, W - 24, H - 24);
      const cx = W / 2, cy = H / 2, gold = '#f0c53a';
      x.fillStyle = gold; for (let i = 0; i < 16; i++) { const a = i * Math.PI / 8, r = i % 2 ? 86 : 118, w = .12; x.beginPath(); x.moveTo(cx + Math.cos(a - w) * 34, cy + Math.sin(a - w) * 34); x.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r); x.lineTo(cx + Math.cos(a + w) * 34, cy + Math.sin(a + w) * 34); x.closePath(); x.fill(); }
      x.beginPath(); x.arc(cx, cy, 38, 0, 6.283); x.fill(); x.fillStyle = '#8c1d2a'; x.beginPath(); x.arc(cx, cy, 25, 0, 6.283); x.fill(); x.fillStyle = gold; x.beginPath(); x.arc(cx, cy, 13, 0, 6.283); x.fill();
      break; }
    default: return null;
  }

  return c;
}

export function flagTexture(id, era) { const c = flagCanvas(id, era); if (!c) return null; const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; }
