// Vân gỗ vẽ bằng code (mặt dọc thớ, đầu thớ, mặt bàn thợ) và hình khối tấm gỗ có vát cạnh.
import * as THREE from 'three';

export const rng = seed => () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
export const TEX_U = 720, TEX_V = 270;   // một tấm vân phủ 720 × 270 mm

const SPECIES = {
  pine: { base: [229, 190, 128], late: [176, 112, 56], alpha: 0.62, gap: [16, 52], knots: 2, pores: 0 },
  oak: { base: [196, 150, 94], late: [128, 86, 46], alpha: 0.55, gap: [9, 26], knots: 1, pores: 2600 },
  walnut: { base: [118, 78, 50], late: [52, 31, 20], alpha: 0.6, gap: [10, 34], knots: 1, pores: 1400 },
  maple: { base: [232, 203, 158], late: [186, 146, 98], alpha: 0.38, gap: [14, 40], knots: 0, pores: 300 },
  cherry: { base: [190, 116, 74], late: [122, 64, 38], alpha: 0.48, gap: [14, 38], knots: 0, pores: 600 },
  plywood: { base: [222, 188, 138], late: [176, 134, 88], alpha: 0.42, gap: [26, 70], knots: 1, pores: 0 },
  bench: { base: [142, 96, 62], late: [86, 52, 30], alpha: 0.5, gap: [14, 46], knots: 1, pores: 220 }
};
const rgb = (c, a = 1) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;
const mix = (a, b, k) => a.map((v, i) => Math.round(v + (b[i] - v) * k));
const canvas = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };

function grain(ctx, w, h, sp, rand, y0 = 0) {
  ctx.fillStyle = rgb(sp.base); ctx.fillRect(0, y0, w, h);
  // dải sáng tối rộng
  for (let i = 0; i < 26; i++) {
    const y = y0 + rand() * h, t = 14 + rand() * 90, c = rand() < 0.5 ? mix(sp.base, [255, 236, 200], 0.35) : mix(sp.base, sp.late, 0.45);
    const g = ctx.createLinearGradient(0, y - t, 0, y + t);
    g.addColorStop(0, rgb(c, 0)); g.addColorStop(0.5, rgb(c, 0.32)); g.addColorStop(1, rgb(c, 0));
    ctx.fillStyle = g; ctx.fillRect(0, Math.max(y0, y - t), w, Math.min(2 * t, y0 + h - y + t));
  }
  // mắt gỗ dồn về hai đầu, sát mép: ở giữa tấm trông như lỗ khoan thừa
  const knots = Array.from({ length: sp.knots }, () => ({ x: w * (rand() < 0.5 ? 0.03 + rand() * 0.07 : 0.9 + rand() * 0.07), y: y0 + h * ((rand() < 0.5 ? 0.12 : 0.72) + rand() * 0.16), r: 8 + rand() * 11 }));
  const phase = rand() * 9, amp = 3 + rand() * 9, freq = 1.3 + rand() * 1.8;
  const bend = (x, y) => {
    let off = Math.sin(x / w * Math.PI * freq + phase + y * 0.006) * amp + Math.sin(x / w * Math.PI * 7.3 + y * 0.05) * 1.6;
    for (const k of knots) {
      const dx = (x - k.x) / (k.r * 5), dy = y - k.y;
      const push = k.r * 1.5 * Math.exp(-dx * dx) * Math.exp(-Math.abs(dy) / (k.r * 3));
      off += dy >= 0 ? push : -push;
    }
    return off;
  };
  for (let y = y0 - 30; y < y0 + h + 30;) {
    y += sp.gap[0] + rand() * (sp.gap[1] - sp.gap[0]);
    const thick = 1.6 + rand() * 7, a = sp.alpha * (0.45 + rand() * 0.55), wob = rand() * 9;
    for (const [dy, width, alpha] of [[-thick * 0.9, thick * 2.2, a * 0.28], [0, thick * 0.55, a]]) {
      ctx.beginPath();
      for (let x = 0; x <= w; x += 16) { const yy = y + dy + bend(x, y) + Math.sin(x * 0.011 + wob) * 1.4; x ? ctx.lineTo(x, yy) : ctx.moveTo(x, yy); }
      ctx.lineWidth = width; ctx.strokeStyle = rgb(sp.late, alpha); ctx.stroke();
    }
  }
  // thớ mịn
  for (let i = 0; i < w * h / 160; i++) {
    const x = rand() * w, y = y0 + rand() * h, len = 6 + rand() * 46;
    ctx.fillStyle = rand() < 0.5 ? rgb(sp.late, 0.05 + rand() * 0.13) : 'rgba(255,240,210,' + (0.03 + rand() * 0.08) + ')';
    ctx.fillRect(x, y + bend(x, y), len, 1);
  }
  for (let i = 0; i < sp.pores; i++) {
    const x = rand() * w, y = y0 + rand() * h;
    ctx.fillStyle = rgb(mix(sp.late, [20, 10, 4], 0.4), 0.25 + rand() * 0.35);
    ctx.fillRect(x, y + bend(x, y), 2 + rand() * 7, 1.2);
  }
  for (const k of knots) {
    ctx.save(); ctx.translate(k.x, k.y); ctx.scale(1.9, 1);
    const g = ctx.createRadialGradient(0, 0, 1, 0, 0, k.r);
    g.addColorStop(0, rgb(mix(sp.late, [30, 14, 6], 0.7))); g.addColorStop(0.7, rgb(mix(sp.late, [60, 30, 12], 0.35), 0.92)); g.addColorStop(1, rgb(sp.late, 0));
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, k.r, 0, 7); ctx.fill();
    ctx.strokeStyle = rgb(mix(sp.late, [30, 14, 6], 0.5), 0.55); ctx.lineWidth = 1.2;
    for (let r = k.r * 0.3; r < k.r; r += 3.4) { ctx.beginPath(); ctx.arc(0.6, 0.4, r, 0, 7); ctx.stroke(); }
    ctx.restore();
  }
}

// Bản đồ pháp tuyến nhẹ từ độ sáng: thớ sẫm hơi lõm xuống.
function normalFrom(src, strength) {
  const w = src.width >> 1, h = src.height >> 1, c = canvas(w, h), ctx = c.getContext('2d');
  ctx.drawImage(src, 0, 0, w, h);
  const im = ctx.getImageData(0, 0, w, h), d = im.data, lum = new Float32Array(w * h);
  for (let i = 0; i < w * h; i++) lum[i] = (d[i * 4] * 0.3 + d[i * 4 + 1] * 0.6 + d[i * 4 + 2] * 0.1) / 255;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = y * w + x, dx = (lum[y * w + Math.min(w - 1, x + 1)] - lum[y * w + Math.max(0, x - 1)]) * strength;
    const dy = (lum[Math.min(h - 1, y + 1) * w + x] - lum[Math.max(0, y - 1) * w + x]) * strength;
    const len = Math.hypot(dx, dy, 1);
    d[i * 4] = (-dx / len * 0.5 + 0.5) * 255; d[i * 4 + 1] = (dy / len * 0.5 + 0.5) * 255; d[i * 4 + 2] = (1 / len * 0.5 + 0.5) * 255; d[i * 4 + 3] = 255;
  }
  ctx.putImageData(im, 0, 0);
  return c;
}

function texture(source, srgb, aniso) {
  const t = new THREE.CanvasTexture(source);
  t.wrapS = t.wrapT = THREE.MirroredRepeatWrapping; t.anisotropy = aniso;   // lật gương để không lộ đường nối
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export function createWoods(aniso = 8) {
  const cache = new Map();
  return function wood(name) {
    const sp = SPECIES[name] || SPECIES.pine;
    if (cache.has(name)) return cache.get(name);
    if (name === 'tile') {   // gạch men: mặt men bóng có đốm nhẹ, cạnh cắt màu xương gốm
      const c = canvas(1024, 1024), x = c.getContext('2d'), rand = rng(4242);
      x.fillStyle = '#e6cda2'; x.fillRect(0, 0, 1024, 1024);
      for (let i = 0; i < 90; i++) { const px = rand() * 1024, py = rand() * 1024, r = 40 + rand() * 120, g = x.createRadialGradient(px, py, 0, px, py, r), c2 = i % 2 ? '176,134,84' : '255,244,224'; g.addColorStop(0, `rgba(${c2},${0.07 + rand() * 0.08})`); g.addColorStop(1, `rgba(${c2},0)`); x.fillStyle = g; x.fillRect(px - r, py - r, 2 * r, 2 * r); }
      for (let i = 0; i < 26000; i++) { x.fillStyle = `rgba(${rand() < 0.6 ? '122,92,60' : '255,248,232'},${rand() * 0.34})`; const d = 2 + rand() * 2.5; x.fillRect(rand() * 1024, rand() * 1024, d, d); }
      const made = { face: new THREE.MeshStandardMaterial({ map: texture(c, true, aniso), roughness: 0.2, metalness: 0.02 }), end: new THREE.MeshStandardMaterial({ color: 0xa4522f, roughness: 0.92 }) };
      cache.set(name, made); return made;
    }
    if (name === 'screed') {   // nền vữa xám (sàn chưa lát)
      const c = canvas(1024, 1024), x = c.getContext('2d'), rand = rng(77);
      x.fillStyle = '#9e9a92'; x.fillRect(0, 0, 1024, 1024);
      for (let i = 0; i < 40000; i++) { x.fillStyle = `rgba(${rand() < 0.5 ? '60,58,54' : '205,200,192'},${rand() * 0.25})`; x.fillRect(rand() * 1024, rand() * 1024, 2, 2); }
      const made = { face: new THREE.MeshStandardMaterial({ map: texture(c, true, aniso), roughness: 0.95 }), end: new THREE.MeshStandardMaterial({ color: 0x8e8a82, roughness: 0.95 }) };
      cache.set(name, made); return made;
    }
    if (name === 'white') {   // hộp ốp ống: sơn xám xanh nhạt, mặt bên tối hơn để thấy rõ khối nổi trên tường
      const made = { face: new THREE.MeshStandardMaterial({ color: 0xc4ccd3, roughness: 0.8 }), end: new THREE.MeshStandardMaterial({ color: 0x96a0a9, roughness: 0.85 }) };
      cache.set(name, made); return made;
    }
    const rand = rng(name.split('').reduce((v, c) => v * 31 + c.charCodeAt(0), 7) % 2147483000 + 1);
    const face = canvas(2048, 768); grain(face.getContext('2d'), 2048, 768, sp, rand);
    const end = canvas(512, 512), e = end.getContext('2d');
    e.fillStyle = rgb(mix(sp.base, sp.late, 0.24)); e.fillRect(0, 0, 512, 512);
    const cx = 110 + rand() * 260, cy = 560 + rand() * 200;
    for (let r = 40; r < 1100; r += sp.gap[0] * 0.7 + rand() * sp.gap[1] * 0.5) {
      e.beginPath(); e.arc(cx, cy, r, 0, 7); e.lineWidth = 2 + rand() * 7; e.strokeStyle = rgb(sp.late, 0.35 + rand() * 0.45); e.stroke();
    }
    for (let i = 0; i < 9000; i++) { e.fillStyle = rgb(mix(sp.late, [20, 10, 0], 0.3), rand() * 0.4); e.fillRect(rand() * 512, rand() * 512, 2, 2); }
    if (name === 'plywood') for (let y = 0; y < 512; y += 64) { e.fillStyle = 'rgba(96,66,38,.55)'; e.fillRect(0, y, 512, 7); e.fillStyle = y % 128 ? 'rgba(120,86,50,.28)' : 'rgba(255,230,190,.2)'; e.fillRect(0, y + 7, 512, 57); }
    const normal = texture(normalFrom(face, 2.2), false, aniso);
    const made = {
      face: new THREE.MeshStandardMaterial({ map: texture(face, true, aniso), normalMap: normal, normalScale: new THREE.Vector2(0.55, 0.55), roughness: 0.58 }),
      end: new THREE.MeshStandardMaterial({ map: texture(end, true, aniso), roughness: 0.82 })
    };
    cache.set(name, made);
    return made;
  };
}

// Mặt bàn thợ: nhiều thanh ghép, có khe và lỗ chốt.
export function benchTop(aniso = 8) {
  const c = canvas(2048, 2048), ctx = c.getContext('2d'), rand = rng(9127);
  const planks = 7, h = 2048 / planks;
  for (let i = 0; i < planks; i++) {
    const tone = canvas(2048, Math.ceil(h));
    const sp = { ...SPECIES.bench, base: mix(SPECIES.bench.base, rand() < 0.5 ? [170, 124, 82] : [112, 72, 46], rand() * 0.5) };
    grain(tone.getContext('2d'), 2048, Math.ceil(h), sp, rand);
    ctx.drawImage(tone, 0, i * h);
    ctx.fillStyle = 'rgba(30,16,8,.72)'; ctx.fillRect(0, i * h, 2048, 3);
    ctx.fillStyle = 'rgba(255,225,180,.22)'; ctx.fillRect(0, i * h + 3, 2048, 2);
  }
  // vết dao, vết sơn cũ
  for (let i = 0; i < 260; i++) {
    ctx.strokeStyle = rand() < 0.6 ? 'rgba(40,22,10,' + (0.1 + rand() * 0.25) + ')' : 'rgba(255,228,190,' + (0.08 + rand() * 0.16) + ')';
    ctx.lineWidth = 0.6 + rand() * 1.8; const x = rand() * 2048, y = rand() * 2048, a = (rand() - 0.5) * 1.3, l = 8 + rand() * 70;
    ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); ctx.stroke();
  }
  const map = texture(c, true, aniso), normalMap = texture(normalFrom(c, 2.6), false, aniso);
  return new THREE.MeshStandardMaterial({ map, normalMap, roughness: 0.66 });
}

// ---------- khối gỗ ----------
// Đa giác lồi trong hệ (u dọc, v ngang) tính bằng mm; khối đặt từ độ cao 0 tới top. Cạnh ngoài được vát 1,3 mm.
const BEVEL = 1.3;
export function blockGeometry(piece, block, blocks, inside, seed) {
  const L = piece.L, W = piece.W;
  let poly = block.poly;
  let signed = 0; for (let i = 0; i < poly.length; i++) { const a = poly[i], b = poly[(i + 1) % poly.length]; signed += a[0] * b[1] - b[0] * a[1]; }
  if (signed < 0) poly = poly.slice().reverse();                // ngược chiều kim đồng hồ trong (u, v)
  const n = poly.length, edges = [], vat = piece.wood === 'tile' ? 3.2 : BEVEL;
  for (let i = 0; i < n; i++) {
    const a = poly[i], b = poly[(i + 1) % n], len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    const out = [(b[1] - a[1]) / len, -(b[0] - a[0]) / len];
    const probe = [(a[0] + b[0]) / 2 + out[0] * 0.6, (a[1] + b[1]) / 2 + out[1] * 0.6];
    let neighbour = null;
    for (const other of blocks) if (other !== block && inside(other.poly, probe)) neighbour = neighbour == null ? other.top : Math.max(neighbour, other.top);
    const floor = neighbour == null ? 0 : Math.min(neighbour, block.top);
    edges.push({ a, b, out, len, floor, bevel: neighbour == null || neighbour < block.top - 0.5 ? Math.min(vat, block.top * 0.32) : 0 });
  }
  // thu mặt trên vào theo độ vát của từng cạnh
  const topPoly = poly.map((p, i) => {
    const e0 = edges[(i + n - 1) % n], e1 = edges[i];
    const c0 = e0.out[0] * p[0] + e0.out[1] * p[1] - e0.bevel, c1 = e1.out[0] * p[0] + e1.out[1] * p[1] - e1.bevel;
    const det = e0.out[0] * e1.out[1] - e0.out[1] * e1.out[0];
    if (Math.abs(det) < 0.02) return [p[0] - e1.out[0] * e1.bevel, p[1] - e1.out[1] * e1.bevel];
    return [(c0 * e1.out[1] - e0.out[1] * c1) / det, (e0.out[0] * c1 - c0 * e1.out[0]) / det];
  });
  const pos = [], uvs = [], groups = [[], []];
  const su = (seed % 97) / 97, sv = (seed % 89) / 89;
  const P = (u, v, h) => [(u - L / 2) / 1000, h / 1000, -(v - W / 2) / 1000];
  const vert = (p, t) => { pos.push(...p); uvs.push(...t); return pos.length / 3 - 1; };
  const faceUv = (u, v) => [u / TEX_U + su, v / TEX_V + sv];
  const quad = (g, p, t) => { const i = p.map((q, k) => vert(q, t[k])); groups[g].push(i[0], i[1], i[2], i[0], i[2], i[3]); };
  const fan = (points, h, up) => {
    const idx = points.map(q => vert(P(q[0], q[1], h), faceUv(q[0], q[1])));
    for (let i = 1; i + 1 < idx.length; i++) groups[0].push(...(up ? [idx[0], idx[i], idx[i + 1]] : [idx[0], idx[i + 1], idx[i]]));
  };
  fan(topPoly, block.top, true);
  fan(poly, 0, false);
  edges.forEach((e, i) => {
    const alongGrain = Math.abs(e.b[0] - e.a[0]) / e.len > 0.72;
    const g = alongGrain ? 0 : 1;
    const t = (q, h) => alongGrain ? [q[0] / TEX_U + su, (h + 40) / TEX_V + sv] : [q[1] / 110 + su, h / 110 + sv];
    const low = e.floor, high = block.top - e.bevel;
    if (high - low > 0.3) quad(g, [P(e.a[0], e.a[1], low), P(e.b[0], e.b[1], low), P(e.b[0], e.b[1], high), P(e.a[0], e.a[1], high)], [t(e.a, low), t(e.b, low), t(e.b, high), t(e.a, high)]);
    if (e.bevel) {
      const a2 = topPoly[i], b2 = topPoly[(i + 1) % n];
      quad(0, [P(e.a[0], e.a[1], high), P(e.b[0], e.b[1], high), P(b2[0], b2[1], block.top), P(a2[0], a2[1], block.top)], [faceUv(e.a[0], e.a[1] - 2), faceUv(e.b[0], e.b[1] - 2), faceUv(b2[0], b2[1]), faceUv(a2[0], a2[1])]);
    }
  });
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geo.setIndex([...groups[0], ...groups[1]]);
  geo.addGroup(0, groups[0].length, 0);
  geo.addGroup(groups[0].length, groups[1].length, 1);
  geo.computeVertexNormals();
  return geo;
}
