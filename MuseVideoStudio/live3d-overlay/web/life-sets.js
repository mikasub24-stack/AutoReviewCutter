// Cảnh thật cho «Truyện đời thường»: phòng có sàn gỗ, tường, cửa sổ nắng, đèn ấm, đồ đạc; ngoài trời dùng cây thật của cảnh chiến tranh.
// Toạ độ khớp với chỗ đứng / chỗ ngồi của Story: ghế ở z = -0.54, máy quay nhìn từ phía +z.
import * as THREE from 'three';
import { fixWorldMats } from './battle.js';
import { chooser, roomLook, yardLook, mirror } from './life-variety.js';
import { drawProps } from './life-props.js';
import { contactShadows, wallShade, shaft, particles, road, puddles, leafGlow } from './life-fx.js';

const INDOOR = { home: 'living', bedroom: 'bedroom', kitchen: 'kitchen', cafe: 'cafe', office: 'office', library: 'library', clinic: 'clinic', classroom: 'classroom', museum: 'museum', workshop: 'workshop' };
const OUTDOOR = { porch: 'porch', park: 'park', garden: 'park', lakeside: 'lake', street: 'street', market: 'street' };
export const hasLifeSet = place => Boolean(INDOOR[place] || OUTDOOR[place]);
export const isIndoorSet = place => Boolean(INDOOR[place]);

// nạp sẵn ảnh mặt đất trước khi vẽ khung đầu tiên (nạp muộn thì đất đen)
const PHOTO = {};
export async function preloadLifeSets(base = './assets/env/textures/') {
  const L = new THREE.TextureLoader();
  for (const name of ['leafy_grass', 'stone_wall_03']) {
    try { const [diff, nor] = await Promise.all(['diff', 'nor'].map(f => L.loadAsync(`${base}${name}/${name}_${f}.jpg`))); diff.colorSpace = THREE.SRGBColorSpace; PHOTO[name] = { diff, nor }; }
    catch (e) { console.warn('Live3D: thiếu ảnh ' + name); }
  }
}
function photo(name, rx, ry) {
  const P = PHOTO[name]; if (!P) return {};
  const make = t => { const c = t.clone(); c.wrapS = c.wrapT = THREE.RepeatWrapping; c.repeat.set(rx, ry); c.anisotropy = 16; c.needsUpdate = true; return c; };
  return { map: make(P.diff), normalMap: make(P.nor) };
}

const rand = seed => () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;

// ---------- chất liệu vẽ bằng canvas (độ phân giải cao, có độ lồi) ----------
const CACHE = new Map();
function canvasTex(key, w, h, paint, { srgb = true, rep = [1, 1] } = {}) {
  let c = CACHE.get(key);
  if (!c) { c = document.createElement('canvas'); c.width = w; c.height = h; paint(c.getContext('2d'), w, h); CACHE.set(key, c); }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...rep); t.anisotropy = 16; if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
function normalFrom(key, strength = 2, rep = [1, 1]) {
  const src = CACHE.get(key), k = key + ':n' + strength;
  if (!CACHE.has(k)) {
    const w = src.width, h = src.height, s = src.getContext('2d').getImageData(0, 0, w, h).data, c = document.createElement('canvas'); c.width = w; c.height = h;
    const g = c.getContext('2d'), o = g.createImageData(w, h), H = (x, y) => { const i = (((y + h) % h) * w + ((x + w) % w)) * 4; return (s[i] + s[i + 1] + s[i + 2]) / 765; };
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const dx = (H(x + 1, y) - H(x - 1, y)) * strength, dy = (H(x, y + 1) - H(x, y - 1)) * strength, l = Math.hypot(dx, dy, 1), i = (y * w + x) * 4;
      o.data[i] = (-dx / l * .5 + .5) * 255; o.data[i + 1] = (dy / l * .5 + .5) * 255; o.data[i + 2] = (1 / l * .5 + .5) * 255; o.data[i + 3] = 255;
    }
    g.putImageData(o, 0, 0); CACHE.set(k, c);
  }
  const t = new THREE.CanvasTexture(CACHE.get(k)); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...rep); t.anisotropy = 16; return t;
}
const shade = (hex, f) => { const c = new THREE.Color(hex); c.multiplyScalar(f); return '#' + c.getHexString(); };
const speckle = (g, w, h, R, n, a) => { for (let i = 0; i < n; i++) { g.fillStyle = R() < .5 ? `rgba(0,0,0,${a * R()})` : `rgba(255,255,255,${a * R()})`; g.fillRect(R() * w, R() * h, 1 + R() * 2, 1 + R() * 2); } };

function woodPaint(base, planks = 8, seed = 3) {
  return (g, w, h) => {
    const R = rand(seed), ph = h / planks;
    for (let i = 0; i < planks; i++) {
      let x = -R() * w * .6;
      while (x < w) {
        const len = w * (.45 + R() * .6), f = .78 + R() * .42;
        g.fillStyle = shade(base, f); g.fillRect(x, i * ph, len, ph);
        for (let k = 0; k < 46; k++) {                       // vân gỗ
          const y = i * ph + R() * ph, amp = 1 + R() * 4, fr = .004 + R() * .012, p = R() * 7;
          g.strokeStyle = R() < .6 ? `rgba(45,22,8,${.06 + R() * .2})` : `rgba(255,225,180,${.04 + R() * .1})`; g.lineWidth = .6 + R() * 1.8; g.beginPath();
          for (let s = 0; s <= 24; s++) { const px = x + len * s / 24; const py = y + Math.sin(px * fr + p) * amp; s ? g.lineTo(px, py) : g.moveTo(px, py); } g.stroke();
        }
        if (R() < .35) { const kx = x + R() * len, ky = i * ph + ph * (.25 + R() * .5); for (let r = 9; r > 1; r -= 2) { g.strokeStyle = `rgba(50,26,10,${.5 - r * .03})`; g.beginPath(); g.ellipse(kx, ky, r * 2.2, r * .8, 0, 0, 7); g.stroke(); } }
        g.fillStyle = 'rgba(20,10,4,.7)'; g.fillRect(x, i * ph, 2.5, ph);
        x += len;
      }
      g.fillStyle = 'rgba(20,10,4,.65)'; g.fillRect(0, i * ph, w, 2.5); g.fillStyle = 'rgba(255,230,200,.16)'; g.fillRect(0, i * ph + 2.5, w, 1.5);
    }
  };
}
const plasterPaint = (col, seed = 5) => (g, w, h) => {
  const R = rand(seed); g.fillStyle = col; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 900; i++) { const x = R() * w, y = R() * h, r = 8 + R() * 60, gr = g.createRadialGradient(x, y, 0, x, y, r), a = .025 * R(); gr.addColorStop(0, R() < .5 ? `rgba(0,0,0,${a})` : `rgba(255,255,255,${a})`); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2); }
  speckle(g, w, h, R, 14000, .07);
};
const paperPaint = (col, mark, seed = 9) => (g, w, h) => {          // giấy dán tường hoa nhỏ
  plasterPaint(col, seed)(g, w, h);
  const step = w / 8; g.fillStyle = mark;
  for (let i = -1; i < 9; i++) for (let j = -1; j < 9; j++) {
    const x = i * step + (j % 2 ? step / 2 : 0), y = j * step; g.save(); g.translate(x, y); g.globalAlpha = .38;
    for (let p = 0; p < 5; p++) { g.rotate(Math.PI * 2 / 5); g.beginPath(); g.ellipse(0, 8, 3.4, 7.5, 0, 0, 7); g.fill(); }
    g.beginPath(); g.arc(0, 0, 3, 0, 7); g.fill(); g.restore();
  }
};
const stripePaint = (col, mark, seed = 9) => (g, w, h) => {
  plasterPaint(col, seed)(g, w, h); g.fillStyle = mark; const step = w / 12;
  for (let i = 0; i < 12; i++) { g.globalAlpha = .34; g.fillRect(i * step, 0, step * .34, h); g.globalAlpha = .55; g.fillRect(i * step + step * .52, 0, step * .06, h); }
  g.globalAlpha = 1;
};
const dotsPaint = (col, mark, seed = 9) => (g, w, h) => {
  plasterPaint(col, seed)(g, w, h); g.fillStyle = mark; const step = w / 10;
  for (let i = 0; i < 11; i++) for (let j = 0; j < 11; j++) { g.globalAlpha = .5; g.beginPath(); g.arc(i * step + (j % 2 ? step / 2 : 0), j * step, w / 150, 0, 7); g.fill(); }
  g.globalAlpha = 1;
};
const WALLPAINT = { paper: paperPaint, stripe: stripePaint, dots: dotsPaint, plaster: plasterPaint };
const weavePaint = (col, seed = 11) => (g, w, h) => {
  const R = rand(seed); g.fillStyle = col; g.fillRect(0, 0, w, h);
  for (let y = 0; y < h; y += 4) for (let x = 0; x < w; x += 4) { const v = ((x + y) / 4) % 2, f = (v ? 1.14 : .86) * (.9 + R() * .2); g.fillStyle = shade(col, f); g.fillRect(x, y, v ? 4 : 3, v ? 3 : 4); }
};
const tilePaint = (col, grout, n = 6, seed = 13) => (g, w, h) => {
  const R = rand(seed), s = w / n; g.fillStyle = grout; g.fillRect(0, 0, w, h);
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { g.fillStyle = shade(col, .9 + R() * .16); g.fillRect(i * s + 3, j * s + 3, s - 6, s - 6); const gr = g.createLinearGradient(i * s, j * s, i * s + s, j * s + s); gr.addColorStop(0, 'rgba(255,255,255,.16)'); gr.addColorStop(1, 'rgba(0,0,0,.08)'); g.fillStyle = gr; g.fillRect(i * s + 3, j * s + 3, s - 6, s - 6); }
  speckle(g, w, h, R, 5000, .08);
};
const rugPaint = (a, b, c, seed = 17) => (g, w, h) => {
  const R = rand(seed); g.fillStyle = a; g.fillRect(0, 0, w, h);
  [[18, b, 26], [58, c, 10], [80, b, 6]].forEach(([m, col, lw]) => { g.strokeStyle = col; g.lineWidth = lw; g.strokeRect(m, m, w - 2 * m, h - 2 * m); });
  for (let i = 0; i < 44; i++) { const x = 30 + (w - 60) * i / 43; for (const y of [37, h - 37]) { g.fillStyle = c; g.beginPath(); g.moveTo(x, y - 9); g.lineTo(x + 7, y); g.lineTo(x, y + 9); g.lineTo(x - 7, y); g.fill(); } }
  g.save(); g.translate(w / 2, h / 2);
  for (let k = 5; k > 0; k--) { g.fillStyle = [b, a, c][k % 3]; g.beginPath(); for (let i = 0; i <= 16; i++) { const t = i / 16 * Math.PI * 2, r = (i % 2 ? .78 : 1) * k * 30; g[i ? 'lineTo' : 'moveTo'](Math.cos(t) * r * 1.5, Math.sin(t) * r); } g.fill(); }
  g.restore();
  for (let i = 0; i < 26000; i++) { g.fillStyle = R() < .5 ? 'rgba(0,0,0,.14)' : 'rgba(255,240,220,.08)'; g.fillRect(R() * w, R() * h, 2, 3); }
};
const paintingPaint = seed => (g, w, h) => {                        // tranh phong cảnh
  const R = rand(seed), sky = g.createLinearGradient(0, 0, 0, h * .7); sky.addColorStop(0, ['#6f8fae', '#8a7f9c', '#7a9a9a'][seed % 3]); sky.addColorStop(1, '#e8cfa0'); g.fillStyle = sky; g.fillRect(0, 0, w, h);
  [['#6d7f73', '#4f6a4c', '#37502f', '#5a4a2c'], ['#a88a62', '#a8602c', '#7a3c22', '#4a3420'], ['#6a8aa0', '#3f6c88', '#2c4f6a', '#b8a478']][seed > 9 ? seed % 3 : 0].forEach((c, i) => { g.fillStyle = c; g.beginPath(); g.moveTo(0, h); const y = h * (.48 + i * .13); for (let x = 0; x <= w; x += 16) g.lineTo(x, y + Math.sin(x * .02 + i * 2 + seed) * 18 + R() * 8); g.lineTo(w, h); g.fill(); });
  for (let i = 0; i < 2600; i++) { g.fillStyle = `rgba(${90 + R() * 150},${90 + R() * 120},${60 + R() * 80},.18)`; g.fillRect(R() * w, R() * h, 3 + R() * 8, 2 + R() * 3); }
};
const photoPaint = seed => (g, w, h) => {                           // ảnh gia đình cũ, dáng người mờ
  const R = rand(seed); g.fillStyle = '#b9a483'; g.fillRect(0, 0, w, h); const n = 2 + seed % 2;
  for (let i = 0; i < n; i++) { const x = w * (i + 1) / (n + 1), y = h * (.44 + R() * .1); g.fillStyle = `rgba(74,54,36,${.6 + R() * .2})`; g.beginPath(); g.arc(x, y, w * .09, 0, 7); g.fill(); g.beginPath(); g.ellipse(x, y + h * .33, w * .15, h * .23, 0, Math.PI, 0); g.fill(); g.fillRect(x - w * .15, y + h * .33, w * .3, h); }
  speckle(g, w, h, R, 3000, .14);
};
const skyViewPaint = tod => (g, w, h) => {                         // cảnh nhìn qua cửa sổ: trời, cây, vườn (mờ như ngoài tiêu điểm)
  const R = rand(23), top = { morning: '#a8c8e8', day: '#8fbbe8', evening: '#6a6d9c', night: '#0d1430' }[tod], low = { morning: '#ffe6bd', day: '#e8f2fa', evening: '#ffab62', night: '#26325a' }[tod];
  const sky = g.createLinearGradient(0, 0, 0, h); sky.addColorStop(0, top); sky.addColorStop(.75, low); g.fillStyle = sky; g.fillRect(0, 0, w, h);
  const dim = tod === 'night' ? .25 : tod === 'evening' ? .6 : 1;
  g.filter = 'blur(4px)';
  for (const [y, cols, n, r] of [[.62, ['#5f7f58', '#6f9062', '#54704e'], 260, 44], [.76, ['#466838', '#5a7c40', '#3a5830'], 300, 40], [.93, ['#7a9a48', '#5f8038', '#9aaa58'], 420, 22]]) {
    for (let i = 0; i < n; i++) { const x = R() * w, yy = h * y + (R() - .5) * h * .22 + Math.sin(x * .012) * 30; g.fillStyle = shade(cols[i % cols.length], dim * (.8 + R() * .5)); g.beginPath(); g.ellipse(x, yy, r * (.4 + R()), r * (.3 + R() * .7), R() * 3, 0, 7); g.fill(); }
    g.fillStyle = shade(cols[0], dim); g.fillRect(0, h * (y + .08), w, h);
  }
  g.filter = 'none';
};

// ---------- khối dựng ----------
function roundedBox(w, h, d, r = .03, seg = 3) {
  r = Math.min(r, w / 2.01, h / 2.01, d / 2.01);
  const g = new THREE.BoxGeometry(w, h, d, seg * 2 + 1, seg * 2 + 1, seg * 2 + 1), p = g.attributes.position, n = g.attributes.normal, v = new THREE.Vector3(), c = new THREE.Vector3();
  const half = [w / 2 - r, h / 2 - r, d / 2 - r], full = [w / 2, h / 2, d / 2];
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    for (let a = 0; a < 3; a++) {                                   // dồn lưới về cạnh để bo tròn
      const x = v.getComponent(a), s = Math.sign(x), t = Math.round((Math.abs(x) / full[a]) * (seg * 2 + 1));
      const k = (t - 1) / 2; v.setComponent(a, s * (k >= 0 ? half[a] + r * Math.min(1, (k + .5) / (seg - .5 || 1)) : half[a] * Math.abs(x) / full[a]));
    }
    c.set(THREE.MathUtils.clamp(v.x, -half[0], half[0]), THREE.MathUtils.clamp(v.y, -half[1], half[1]), THREE.MathUtils.clamp(v.z, -half[2], half[2]));
    const d2 = v.clone().sub(c);
    if (d2.lengthSq() > 1e-10) { d2.normalize(); p.setXYZ(i, c.x + d2.x * r, c.y + d2.y * r, c.z + d2.z * r); n.setXYZ(i, d2.x, d2.y, d2.z); } else p.setXYZ(i, v.x, v.y, v.z);
  }
  return g;
}

class Kit {
  constructor(scene) { this.scene = scene; this.group = new THREE.Group(); scene.add(this.group); this.mats = new Map(); }
  mat(color, rough = .75, extra = {}) {
    const key = color + ':' + rough + ':' + JSON.stringify(Object.keys(extra));
    if (!extra.map && !extra.emissive && this.mats.has(key)) return this.mats.get(key);
    const m = new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: 0, envMapIntensity: .6, ...extra });
    if (!extra.map && !extra.emissive) this.mats.set(key, m);
    return m;
  }
  wood(base, rough = .5, rep = [1, 1], planks = 5) {
    const key = 'wood' + base + planks, map = canvasTex(key, 1024, 1024, woodPaint(base, planks), { rep });
    return new THREE.MeshStandardMaterial({ map, normalMap: normalFrom(key, 2.2, rep), roughness: rough, metalness: 0, envMapIntensity: .7 });
  }
  fabric(base, rep = [4, 4]) {
    const key = 'weave' + base, map = canvasTex(key, 256, 256, weavePaint(base), { rep });
    return new THREE.MeshStandardMaterial({ map, normalMap: normalFrom(key, 1.6, rep), roughness: .95, metalness: 0, envMapIntensity: .4 });
  }
  add(o, parent = this.group) { o.traverse(q => { if (q.isMesh) { q.castShadow = true; q.receiveShadow = true; } }); parent.add(o); return o; }
  mesh(geo, material, x = 0, y = 0, z = 0, parent) { const m = new THREE.Mesh(geo, material); m.position.set(x, y, z); return this.add(m, parent); }
  box(w, h, d, material, x, y, z, parent, r = .012) { return this.mesh(r ? roundedBox(w, h, d, r) : new THREE.BoxGeometry(w, h, d), material, x, y, z, parent); }
  cyl(rt, rb, h, material, x, y, z, parent, seg = 24) { return this.mesh(new THREE.CylinderGeometry(rt, rb, h, seg), material, x, y, z, parent); }
  lathe(points, material, x, y, z, parent) { const m = this.mesh(new THREE.LatheGeometry(points.map(p => new THREE.Vector2(p[0], p[1])), 32), material, x, y, z, parent); m.material.side = THREE.DoubleSide; return m; }
  grp(x = 0, y = 0, z = 0, ry = 0, parent) { const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.y = ry; (parent || this.group).add(g); return g; }

  mug(x, y, z, color = '#e9e2d4', parent) {
    const m = this.mat(color, .25);
    this.lathe([[0, 0], [.036, 0], [.04, .01], [.04, .092], [.035, .092], [.034, .014], [0, .012]], m, x, y, z, parent);
    this.mesh(new THREE.TorusGeometry(.024, .007, 8, 20, Math.PI * 1.25), m, x + .045, y + .048, z, parent).rotation.z = -Math.PI * .62;
    this.mesh(new THREE.CircleGeometry(.034, 24), this.mat('#3a1f10', .15), x, y + .08, z, parent).rotation.x = -Math.PI / 2;
  }
  teapot(x, y, z, color = '#9a3b32', parent) {
    const m = this.mat(color, .18);
    this.lathe([[0, 0], [.065, 0], [.095, .035], [.1, .07], [.08, .115], [.045, .135], [.035, .14], [0, .14]], m, x, y, z, parent);
    this.mesh(new THREE.SphereGeometry(.018, 16, 12), m, x, y + .155, z, parent);
    const spout = this.cyl(.012, .022, .11, m, x - .12, y + .085, z, parent, 16); spout.rotation.z = .8;
    this.mesh(new THREE.TorusGeometry(.045, .01, 10, 24, Math.PI), m, x + .095, y + .075, z, parent).rotation.z = -Math.PI / 2;
  }
  vase(x, y, z, color, parent, flowers = true, seed = 1) {
    this.lathe([[0, 0], [.05, 0], [.075, .06], [.062, .13], [.032, .18], [.042, .21]], this.mat(color, .2), x, y, z, parent);
    if (!flowers) return;
    const R = rand(seed), stem = this.mat('#486a32', .8), head = ['#e4b23c', '#d9567a', '#f2efe6', '#b9486a'];
    for (let i = 0; i < 11; i++) {
      const a = R() * 7, r = .02 + R() * .1, h = .26 + R() * .14, s = this.cyl(.0035, .0035, h - .14, stem, x + Math.cos(a) * r * .5, y + .14 + (h - .14) / 2, z + Math.sin(a) * r * .5, parent, 6);
      s.rotation.set(Math.sin(a) * r * 2, 0, -Math.cos(a) * r * 2);
      const f = this.grp(x + Math.cos(a) * r, y + h, z + Math.sin(a) * r, 0, parent), pm = this.mat(head[(i + seed) % head.length], .7);
      for (let p = 0; p < 7; p++) { const t = p / 7 * Math.PI * 2; const pet = this.mesh(new THREE.SphereGeometry(.018, 10, 8), pm, Math.cos(t) * .02, 0, Math.sin(t) * .02, f); pet.scale.set(1, .32, 1); }
      this.mesh(new THREE.SphereGeometry(.011, 10, 8), this.mat('#8a5a1c', .8), 0, .006, 0, f);
    }
  }
  leaves(cx, cy, cz, rx, ry, count, color, seed, parent, size = .06) {
    const R = rand(seed), shape = new THREE.Shape(); shape.moveTo(0, -1); shape.quadraticCurveTo(.75, -.35, 0, 1); shape.quadraticCurveTo(-.75, -.35, 0, -1);
    const geo = new THREE.ShapeGeometry(shape, 6), mats = [0, 1, 2].map(i => new THREE.MeshStandardMaterial({ color: shade(color, .75 + i * .25), roughness: .6, side: THREE.DoubleSide, envMapIntensity: .5 }));
    const meshes = mats.map(m => new THREE.InstancedMesh(geo, m, Math.ceil(count / 3))), d = new THREE.Object3D(), n = [0, 0, 0];
    for (let i = 0; i < count; i++) {
      const u = R() * 2 - 1, a = R() * Math.PI * 2, r = Math.cbrt(R()), s = Math.sqrt(1 - u * u);
      d.position.set(cx + Math.cos(a) * s * r * rx, cy + u * r * ry, cz + Math.sin(a) * s * r * rx); d.rotation.set(R() * 2 - 1, R() * 7, R() * 2 - 1); d.scale.setScalar(size * (.6 + R() * .8)); d.updateMatrix();
      const k = i % 3; meshes[k].setMatrixAt(n[k]++, d.matrix);
    }
    meshes.forEach((m, k) => { m.count = n[k]; m.castShadow = true; m.receiveShadow = true; (parent || this.group).add(m); });
  }
  pot(x, y, z, seed = 2, big = 1, parent) {
    this.lathe([[0, 0], [.11, 0], [.15, .24], [.165, .25], [.165, .28], [.13, .28], [.12, .24]].map(p => [p[0] * big, p[1] * big]), this.mat('#a4583a', .85), x, y, z, parent);
    this.cyl(.13 * big, .13 * big, .02, this.mat('#3a2616', 1), x, y + .245 * big, z, parent);
    this.leaves(x, y + .52 * big, z, .22 * big, .28 * big, Math.round(190 * big), '#4c7a38', seed, parent, .065 * big);
  }
  frame(x, y, z, w, h, paint, key, parent, wood = '#4a2e18') {
    const g = this.grp(x, y, z, 0, parent);
    this.box(w + .07, h + .07, .04, this.wood(wood, .35, [.3, .3]), 0, 0, 0, g);
    this.box(w + .015, h + .015, .02, this.mat('#e8dfc8', .8), 0, 0, .018, g, 0);
    this.mesh(new THREE.PlaneGeometry(w - .04, h - .04), new THREE.MeshStandardMaterial({ map: canvasTex(key, 512, Math.round(512 * h / w), paint), roughness: .55 }), 0, 0, .03, g);
    return g;
  }
  books(x, y, z, width, seed, parent, depth = .22) {
    const R = rand(seed), cols = ['#7a2b26', '#2c4a66', '#3f5c3a', '#8a6a2c', '#d8cfb8', '#4a3550', '#9a5b34', '#26343a'];
    let at = 0;
    while (at < width - .03) {
      const w = .022 + R() * .035, h = .17 + R() * .1, c = cols[Math.floor(R() * cols.length)];
      if (R() < .07) { at += .06; continue; }
      const b = this.box(w, h, depth * (.75 + R() * .25), this.mat(c, .6), x + at + w / 2, y + h / 2, z, parent, .004);
      if (R() < .1) { b.rotation.z = .16; b.position.x += .015; at += .03; }
      this.box(w * 1.02, .012, .005, this.mat('#d9b866', .35), x + at + w / 2, y + h * .74, z + depth * .5, parent, 0);
      at += w + .003;
    }
  }
  lamp(x, z, { tall = true, y = 0, light = 6, color = '#ffb46a', parent } = {}) {
    const brass = this.mat('#8c6a34', .3, { metalness: .8 }), h = tall ? 1.5 : .36;
    this.cyl(tall ? .17 : .07, tall ? .19 : .09, .03, brass, x, y + .015, z, parent);
    if (tall) this.cyl(.014, .014, h, brass, x, y + h / 2, z, parent, 12);
    else this.lathe([[0, 0], [.04, .02], [.085, .11], [.05, .22], [.015, .26], [.012, .34]], this.mat('#3f6a72', .2), x, y, z, parent);
    const shadeMat = new THREE.MeshStandardMaterial({ color: '#f3dcb0', emissive: new THREE.Color(color), emissiveIntensity: .75, roughness: .9, side: THREE.DoubleSide });
    const s = this.mesh(new THREE.CylinderGeometry(tall ? .15 : .1, tall ? .25 : .165, tall ? .3 : .2, 32, 1, true), shadeMat, x, y + h + (tall ? .1 : .06), z, parent); s.castShadow = false;
    const L = new THREE.PointLight(color, light, 6, 1.8); L.position.set(x, y + h + .02, z + .05); (parent || this.group).add(L);
    return L;
  }
  // ghế bành bọc vải, mặt ngồi cao 0,47 m; lưng ở phía sau người ngồi
  armchair(x, z, ry, cloth, woodCol = '#4a2c16', arms = true) {
    const g = this.grp(x, 0, z, ry), f = this.fabric(cloth, [2, 2]), w = this.wood(woodCol, .4, [.4, .4]);
    for (const [lx, lz] of [[-.25, -.24], [.25, -.24], [-.25, .2], [.25, .2]]) this.cyl(.028, .018, .22, w, lx, .11, lz, g, 12);
    this.box(.6, .16, .56, f, 0, .29, -.03, g, .05);
    this.box(.52, .1, .46, f, 0, .415, .0, g, .048);
    const back = this.box(.6, .66, .15, f, 0, .72, -.34, g, .07); back.rotation.x = -.12;
    const head = this.box(.46, .2, .09, f, 0, .88, -.28, g, .044); head.rotation.x = -.12;
    if (arms) for (const s of [-1, 1]) { this.box(.12, .24, .54, f, s * .34, .47, -.04, g, .055); this.cyl(.066, .066, .54, f, s * .345, .59, -.04, g).rotation.x = Math.PI / 2; }
    return g;
  }
  chair(x, z, ry, woodCol = '#6b4022', cushion = '#8a3b34') {
    const g = this.grp(x, 0, z, ry), w = this.wood(woodCol, .4, [.4, .4]);
    for (const [lx, lz] of [[-.19, -.2], [.19, -.2], [-.19, .17], [.19, .17]]) this.cyl(.022, .017, .43, w, lx, .215, lz, g, 12);
    this.box(.45, .045, .43, w, 0, .43, -.01, g);
    this.box(.4, .045, .38, this.fabric(cushion, [2, 2]), 0, .47, 0, g, .02);
    for (const lx of [-.19, .19]) this.cyl(.022, .022, .56, w, lx, .71, -.21, g, 12);
    this.box(.44, .09, .035, w, 0, .95, -.22, g);
    for (const lx of [-.08, 0, .08]) this.cyl(.012, .012, .45, w, lx, .68, -.21, g, 8);
    return g;
  }
  table(x, z, w, d, woodCol = '#7a4a26', h = .73) {
    const g = this.grp(x, 0, z), m = this.wood(woodCol, .32, [1, .7], 4);
    this.box(w, .05, d, m, 0, h, 0, g, .016); this.box(w - .16, .08, d - .14, m, 0, h - .065, 0, g);
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) this.cyl(.04, .028, h - .04, m, sx * (w / 2 - .09), (h - .04) / 2, sz * (d / 2 - .08), g, 16);
    return g;
  }
  curtain(x, y, z, w, h, color) {
    const geo = new THREE.PlaneGeometry(w, h, 64, 24), p = geo.attributes.position;
    for (let i = 0; i < p.count; i++) { const u = p.getX(i) / w + .5, v = p.getY(i) / h + .5, tie = 1 - .42 * Math.exp(-((v - .34) ** 2) / .012);
      p.setX(i, (u - .5) * w * tie); p.setZ(i, Math.sin(u * Math.PI * 11) * .042 * (1.15 - v * .35)); }
    geo.computeVertexNormals();
    const m = this.fabric(color, [3, 8]); m.side = THREE.DoubleSide;
    this.mesh(geo, m, x, y, z);
  }
  // mảng tường có ô cửa sổ thật: nắng đi qua ô cửa, ngoài cửa là vườn
  wall(x0, x1, height, z, wallMat, holes, tod) {
    const seg = (a, b, y0, y1) => { if (b - a < .01 || y1 - y0 < .01) return; const g = new THREE.BoxGeometry(b - a, y1 - y0, .16), uv = g.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * (b - a) / 1.6 + a / 1.6, uv.getY(i) * (y1 - y0) / 1.6 + y0 / 1.6); this.mesh(g, wallMat, (a + b) / 2, (y0 + y1) / 2, z - .08); };
    let at = x0;
    for (const [cx, w, y0, y1] of holes) {
      seg(at, cx - w / 2, 0, height); seg(cx - w / 2, cx + w / 2, 0, y0); seg(cx - w / 2, cx + w / 2, y1, height); at = cx + w / 2;
      const white = this.mat('#efe8da', .45), cy = (y0 + y1) / 2, hh = y1 - y0;
      for (const [fw, fh, fx, fy] of [[w + .12, .08, 0, hh / 2], [w + .12, .08, 0, -hh / 2], [.08, hh, -w / 2, 0], [.08, hh, w / 2, 0], [.04, hh, 0, 0], [w, .035, 0, hh * .16]]) this.box(fw, fh, .08, white, cx + fx, cy + fy, z - .07, undefined, .008);
      this.box(w + .22, .05, .22, white, cx, y0 - .04, z + .02);
      const view = new THREE.Mesh(new THREE.PlaneGeometry(w * 1.9, hh * 1.8), new THREE.MeshBasicMaterial({ map: canvasTex('view' + tod, 1024, 1024, skyViewPaint(tod)), toneMapped: false, fog: false }));
      view.position.set(cx, cy + .05, z - .55); view.material.color.setScalar(tod === 'night' ? .8 : 1.15); this.group.add(view);
    }
    seg(at, x1, 0, height);
  }
}

// ---------- ánh sáng ----------
function lights(kit, scene, tod, indoor, flip = false) {
  const P = {
    morning: { sun: '#ffd7a0', sunI: 4.2, fill: '#fff1e0', fillI: .75, sky: '#d8e6ff', ground: '#7a5a3c', hemi: .55, env: .35, lamp: 2.5, exp: 1 },
    day: { sun: '#fff1d8', sunI: 4, fill: '#fff6ec', fillI: .85, sky: '#dcebff', ground: '#7d6245', hemi: .65, env: .4, lamp: 1.5, exp: 1 },
    evening: { sun: '#ff9446', sunI: 4.6, fill: '#ffd9b4', fillI: .6, sky: '#a8a4d0', ground: '#6a4630', hemi: .42, env: .25, lamp: 7, exp: 1.02 },
    night: { sun: '#7890d8', sunI: 1.1, fill: '#ffcf9a', fillI: .55, sky: '#52609a', ground: '#3a2a20', hemi: .34, env: .14, lamp: 11, exp: 1.08 },
  }[tod];
  for (const o of [...scene.children]) if (o.isLight) scene.remove(o);
  const sun = new THREE.DirectionalLight(P.sun, P.sunI);
  const side = flip ? -1 : 1; if (indoor) sun.position.set(-2.6 * side, 4.2, -6.5); else sun.position.set(-5 * side, tod === 'evening' || tod === 'morning' ? 3.4 : 7, -4.5);
  sun.target.position.set(0, .4, 0); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -.0004; sun.shadow.normalBias = .025; sun.shadow.radius = 4; sun.shadow.intensity = indoor ? .42 : .55;   // bóng đổ nhạt: truyện đời thường cần sáng, dễ nhìn
  Object.assign(sun.shadow.camera, { left: -7, right: 7, top: 7, bottom: -7, near: .5, far: 24 }); scene.add(sun, sun.target);
  const key = new THREE.DirectionalLight(P.fill, P.fillI * (indoor ? 2 : 1.45)); key.position.set(1.4, 2.6, 4.2); key.target.position.set(0, 1, -.3);
  key.castShadow = true; key.shadow.mapSize.set(1024, 1024); key.shadow.bias = -.0004; key.shadow.normalBias = .025; key.shadow.radius = 6; key.shadow.intensity = .25;
  Object.assign(key.shadow.camera, { left: -4, right: 4, top: 4, bottom: -4, near: .5, far: 12 }); scene.add(key, key.target);
  scene.add(new THREE.HemisphereLight(P.sky, P.ground, P.hemi * (indoor ? 1 : 1.35)));
  scene.environmentIntensity = indoor ? P.env : P.env + .35;
  return P;
}

// ---------- chỗ ngồi của cảnh ----------
function seating(story, slotPos) {
  const seats = new Map(); let standing = false;
  for (const a of story.sc.actors || []) for (const k of a.keys || []) {
    if (/^(seat|sofa)/.test(k.at)) {
      if (seats.has(k.at)) continue;
      const p = slotPos(k.at), other = (story.sc.actors || []).find(o => o.id === k.look), ok = other?.keys?.[0];
      let yaw = k.ry || 0; if (ok) { const q = slotPos(ok.at); yaw = Math.atan2(q.x - p.x, q.z - p.z); }
      seats.set(k.at, { x: p.x, z: p.z, yaw: THREE.MathUtils.clamp(Math.atan2(Math.sin(yaw), Math.cos(yaw)), -.6, .6) });
    } else standing = true;
  }
  return { seats: [...seats.values()], standing };
}

// ---------- trong nhà ----------
const ROOMS = {
  living: { wall: ['paper', '#a9b39a', '#e8e0c8'], floor: '#8a5a32', cloth: ['#7c3f36', '#3f5a5c'], curtain: '#a8532f', rug: ['#6e2a24', '#d8b878', '#24424a'] },
  bedroom: { wall: ['paper', '#b7a5a0', '#f0e6da'], floor: '#7a4c2c', cloth: ['#6a5a7a', '#8a6a4a'], curtain: '#cdbfa6', rug: ['#3a4a62', '#d0c0a0', '#7a3a3a'] },
  kitchen: { wall: ['plaster', '#d9cdaa'], floor: '#9a6a3c', cloth: ['#8a3b34', '#3a5a46'], curtain: '#c9a84a', rug: ['#3a5a46', '#e0d0a8', '#8a3b34'] },
  cafe: { wall: ['plaster', '#b98a68'], floor: '#5a3a22', cloth: ['#2f4a3c', '#6a2a28'], curtain: '#3a2a22', rug: null },
  office: { wall: ['plaster', '#a4aaa8'], floor: '#6a5442', cloth: ['#33404e', '#4a4038'], curtain: '#5a6068', rug: null },
  library: { wall: ['paper', '#5f7058', '#a8a488'], floor: '#5a3820', cloth: ['#4a3a2a', '#2c3e55'], curtain: '#6a2f28', rug: ['#2c3e55', '#c8a868', '#6a2a28'] },
  classroom: { wall: ['plaster', '#d8d2b8'], floor: '#9a7648', cloth: ['#3a5a6a', '#6a5a3a'], curtain: '#8aa0a8', rug: null },
  museum: { wall: ['plaster', '#7d3f3a'], floor: '#4a2f1c', cloth: ['#2f4a3c', '#4a3a2a'], curtain: '#3a1f1c', rug: null },
  clinic: { wall: ['plaster', '#d8e0dc'], floor: '#b8a688', cloth: ['#4a6a7a', '#5a7a6a'], curtain: '#a8c0c4', rug: null },
  workshop: { wall: ['plaster', '#9a8a70'], floor: '#6a5238', cloth: ['#5a4a32', '#3a4a52'], curtain: '#6a5a3a', rug: null },
};

function indoorSet(kit, story, style, tod, slotPos) {
  const S = roomLook(style, ROOMS[style], chooser(story.videoSeed || 1, 'room|' + style), story.videoLook), { seats, standing } = seating(story, slotPos), scene = kit.scene;
  const P = lights(kit, scene, tod, true, S.mirror);
  scene.fog = null;
  // sàn
  const fkey = 'floor' + S.floor + S.planks, floor = new THREE.Mesh(new THREE.PlaneGeometry(11, 10), new THREE.MeshStandardMaterial({ map: canvasTex(fkey, 2048, 2048, woodPaint(S.floor, S.planks, 5), { rep: [3, 3] }), normalMap: normalFrom(fkey, 2, [3, 3]), roughness: .42, envMapIntensity: .6 }));
  floor.rotation.x = -Math.PI / 2; if (S.turned) { floor.rotation.z = Math.PI / 2; floor.scale.set(1.2, 1.2, 1); } floor.position.set(0, .002, 1.4); floor.receiveShadow = true; kit.group.add(floor);
  // tường
  const [kind, col, mark] = S.wall, wkey = 'wall' + kind + col + (mark || '');
  const wallMat = new THREE.MeshStandardMaterial({ map: canvasTex(wkey, 1024, 1024, WALLPAINT[kind](col, mark)), normalMap: normalFrom(wkey, 1.2), roughness: .92, envMapIntensity: .35 });
  const Z = -2.35, holes = style === 'kitchen' ? [[-1.45, 1.25, 1.1, 2.15]] : [[-1.55, 1.3, .9, 2.25]];
  kit.wall(-4.6, 4.6, 3.4, Z, wallMat, holes, tod);
  for (const s of [-1, 1]) { const side = kit.mesh(new THREE.PlaneGeometry(7, 3.4), wallMat, s * 4.5, 1.7, 1.15); side.rotation.y = -s * Math.PI / 2; side.castShadow = false; }
  const ceil = new THREE.Mesh(new THREE.PlaneGeometry(9.2, 10), kit.mat('#efe6d6', 1)); ceil.rotation.x = Math.PI / 2; ceil.position.set(0, 3.4, 2.65); kit.group.add(ceil);
  // nẹp chân tường, ốp gỗ nửa tường
  const trim = kit.mat('#e9dfcb', .5), panel = kit.wood(['cafe', 'library', 'museum'].includes(style) ? '#4a2c18' : '#b9a27c', .5, [2, .4]);
  const inHole = x => holes.some(h => Math.abs(x - h[0]) < h[1] / 2 + .1);
  kit.box(9.2, .12, .03, trim, 0, .06, Z + .02);
  if (style !== 'living' && style !== 'bedroom') return finishRoom(kit, story, style, S, P, tod, Z, seats, standing, holes);
  kit.box(9.2, .06, .045, trim, 0, .82, Z + .025);
  for (let x = -4.4; x <= 4.4; x += .22) if (!(inHole(x) && holes[0][2] < .85)) kit.box(.2, .66, .016, panel, x, .45, Z + .01);
  return finishRoom(kit, story, style, S, P, tod, Z, seats, standing, holes);
}

function finishRoom(kit, story, style, S, P, tod, Z, seats, standing, holes) {
  const [wx, ww, wy0, wy1] = holes[0];
  kit.curtain(wx - ww / 2 - .14, (wy0 + wy1) / 2 - .06, Z + .11, .46, wy1 - wy0 + .45, S.curtain);
  kit.curtain(wx + ww / 2 + .14, (wy0 + wy1) / 2 - .06, Z + .11, .46, wy1 - wy0 + .45, S.curtain);
  const brass = kit.mat('#8c6a34', .3, { metalness: .8 });
  const rod = kit.cyl(.016, .016, ww + .86, brass, wx, wy1 + .19, Z + .13); rod.rotation.z = Math.PI / 2;
  const fixedFrom = kit.group.children.length;
  if (S.rug) { const rug = new THREE.Mesh(new THREE.PlaneGeometry(3.4 * S.rugSize, 2.3 * S.rugSize), new THREE.MeshStandardMaterial({ map: canvasTex('rug' + S.rug.join(''), 768, 512, rugPaint(...S.rug)), roughness: 1 })); rug.rotation.x = -Math.PI / 2; rug.position.set(0, .008, -.15); rug.receiveShadow = true; kit.group.add(rug); }

  // chỗ ngồi đúng nơi người diễn ngồi
  const atTable = ['kitchen', 'cafe', 'office', 'library', 'classroom'].includes(style);
  seats.forEach((s, i) => {
    if (atTable) kit.chair(s.x, s.z - .02, s.yaw, S.seatWood, S.cloth[i % 2]);
    else kit.armchair(s.x, s.z - .02, s.yaw, S.cloth[i % 2], S.seatWood);
  });
  if (atTable && seats.length && !standing) {
    const xs = seats.map(s => s.x), x0 = Math.min(...xs), x1 = Math.max(...xs), cx = (x0 + x1) / 2, w = Math.min(2, Math.max(.9, x1 - x0 + .1));
    kit.table(cx, .12, w, .68, S.seatWood);
    if (style === 'kitchen') { kit.box(w * .7, .004, .34, kit.fabric(S.variant ? S.accent : '#e8dcc0', [6, 2]), cx, .758, .12, undefined, 0); kit.teapot(cx - .08, .76, .08, S.cloth[1]); }
    else kit.vase(cx, .755, .08, S.accent, undefined, true, S.plant);
    seats.forEach((s, i) => kit.mug(s.x + (s.x < cx ? .2 : -.2), .755, .24, i % 2 ? '#3f6a72' : '#e9e2d4'));
    if (style === 'kitchen') { kit.lathe([[0, 0], [.07, 0], [.14, .06], [.15, .07]], kit.mat('#d8c8a8', .3), cx + .28, .755, .04); for (let i = 0; i < 6; i++) kit.mesh(new THREE.SphereGeometry(.042, 20, 16), kit.mat(['#b8402c', '#d89a2c', '#8aa03a'][i % 3], .35), cx + .28 + Math.cos(i * 1.1) * .06 * (i > 0), .82 + (i === 5 ? .045 : 0), .04 + Math.sin(i * 1.1) * .06 * (i > 0)); }
  } else if (seats.length) {
    // bàn trà nhỏ giữa các ghế, đứng sau để người đi lại không xuyên qua
    const t = kit.table(0, -1.05, .6, .42, S.seatWood, .5);
    kit.teapot(-.08, .53, -1.05, S.accent); kit.mug(.14, .525, -1.0);
    t.position.x = 0;
  }

  // mảng sau: kệ sách, tủ, tranh, đèn, cây
  const decorFrom = kit.group.children.length;
  const dark = kit.wood(S.wood, .42, [.6, 1]);
  const shelf = (x, w, h, seed) => {
    const g = kit.grp(x, 0, Z + .2);
    for (const s of [-1, 1]) kit.box(.05, h, .32, dark, s * w / 2, h / 2, 0, g);
    kit.box(w, h, .02, dark, 0, h / 2, -.15, g);
    for (let y = .08, k = 0; y < h; y += .36, k++) { kit.box(w, .035, .32, dark, 0, y, 0, g); if (y + .3 < h) { if (k === 2) { kit.vase(-w * .22, y + .018, .02, '#c8b48a', g, false); kit.books(0, y + .02, .02, w / 2 - .05, seed + k, g); } else kit.books(-w / 2 + .05, y + .02, .02, w - .1, seed + k, g); } }
    kit.box(w + .1, .05, .36, dark, 0, h + .02, 0, g);
    return g;
  };
  const sideboard = (x, w) => {
    const g = kit.grp(x, 0, Z + .25);
    for (const lx of [-w / 2 + .06, w / 2 - .06]) for (const lz of [-.14, .14]) kit.cyl(.025, .018, .14, dark, lx, .07, lz, g, 10);
    kit.box(w, .6, .42, dark, 0, .44, 0, g, .02); kit.box(w + .06, .035, .46, dark, 0, .755, 0, g);
    for (let i = 0; i < 3; i++) { const dx = -w / 3 + i * w / 3; kit.box(w / 3 - .04, .5, .015, dark, dx, .44, .215, g); kit.mesh(new THREE.SphereGeometry(.016, 14, 10), brass, dx + .06, .47, .235, g); }
    return g;
  };
  const clock = (x, y) => { const g = kit.grp(x, y, Z + .05); kit.cyl(.2, .2, .05, dark, 0, 0, 0, g, 40).rotation.x = Math.PI / 2; kit.mesh(new THREE.CircleGeometry(.165, 40), kit.mat('#f2ead6', .5), 0, 0, .027, g); const hand = (l, a, t) => { const m = kit.box(t, l, .006, kit.mat('#221a12', .4), Math.sin(a) * l / 2, Math.cos(a) * l / 2, .034, g, 0); m.rotation.z = -a; }; hand(.09, -1.0, .014); hand(.135, 1.05, .009); for (let i = 0; i < 12; i++) kit.box(.008, .022, .004, kit.mat('#221a12', .4), Math.sin(i / 12 * 7.283) * .143, Math.cos(i / 12 * 7.283) * .143, .031, g, 0).rotation.z = -i / 12 * 6.283; };

  if (style === 'kitchen') {
    const cab = kit.mat(S.cabinet, .45), top = kit.wood('#8a5a30', .28, [2, .3], 3);
    for (let x = -2.35; x <= 1.35; x += .62) { kit.box(.6, .82, .55, cab, x, .45, Z + .3); kit.box(.5, .52, .02, cab, x, .4, Z + .585); kit.box(.5, .14, .02, cab, x, .76, Z + .585); kit.box(.16, .018, .02, brass, x, .76, Z + .61); kit.box(.018, .14, .02, brass, x + .18, .45, Z + .61); }
    kit.box(3.76, .05, .62, top, -.5, .885, Z + .32);
    const tile = new THREE.MeshStandardMaterial({ map: canvasTex('splash' + S.tile, 512, 256, tilePaint(S.tile, '#8a8478', 8), { rep: [3, 1] }), normalMap: normalFrom('splash' + S.tile, 1.5, [3, 1]), roughness: .2, envMapIntensity: .7 });
    for (const [x, w] of [[.28, 2.0], [-2.28, .36]]) kit.box(w, .58, .02, tile, x, 1.2, Z + .03, undefined, 0);
    if (S.variant) for (const x of [-.05, .62, 1.29]) { kit.box(.64, .66, .34, cab, x, 1.93, Z + .19); kit.box(.54, .54, .02, cab, x, 1.93, Z + .37); kit.box(.018, .14, .02, brass, x - .2, 1.78, Z + .39); }
    else for (const [y, n] of [[1.68, 7], [2.12, 6]]) {                                   // kệ mở: hũ, đĩa, ấm
      kit.box(1.9, .035, .26, dark, .62, y, Z + .15);
      for (let i = 0; i < n; i++) { const x = -.2 + i * (1.65 / (n - 1)), h = .13 + ((i + S.plant) % 3) * .05; if ((i + S.plant) % 4 === 3) kit.cyl(.1, .1, .018, kit.mat('#efeadc', .25), x, y + .12, Z + .07).rotation.x = Math.PI / 2 - .12; else kit.cyl(.055, .055, h, kit.mat([S.accent, '#d8cfb8', S.cloth[0], '#c9b070'][(i + S.plant) % 4], .22), x, y + .018 + h / 2, Z + .15); }
    }
    kit.teapot(.15, .912, Z + .34, S.accent); kit.vase(-.62, .912, Z + .3, '#d8d0bc', undefined, true, S.plant);
    for (let i = 0; i < 3; i++) kit.cyl(.055, .055, .2 - i * .03, kit.mat(['#d8cfb8', '#b0603a', '#c9b070'][i], .25), .55 + i * .14, 1.01 - i * .015, Z + .22);
    const fridge = kit.grp(2.1, 0, Z + .36); kit.box(.74, 1.75, .66, kit.mat(S.fridge, .22), 0, .875, 0, fridge, .05); kit.box(.74, .012, .67, kit.mat('#8a867a', .4), 0, 1.22, 0, fridge, 0); for (const y of [1.45, .95]) kit.box(.03, .3, .045, brass, -.27, y, .35, fridge);
    clock(-2.55, 2.1); kit.frame(2.1, 2.2, Z + .03, .5, .36, paintingPaint(S.art), 'paint' + S.art);
    kit.pot(-3.1, 0, Z + .5, S.plant, 1.2);
  } else if (DRESS[style]) {
    DRESS[style]({ kit, Z, P, S, dark, brass, shelf, clock });
  } else {
    const art = (x, y, w, h, k) => kit.frame(x, y, Z + .04, w, h, paintingPaint(S.art + k), 'paint' + (S.art + k));
    const pic = (x, y, z, w, h, k, parent) => kit.frame(x, y, z, w, h, photoPaint(S.photo + k), 'photo' + (S.photo + k), parent);
    const radio = x => { kit.box(.42, .26, .2, kit.wood('#8a5a30', .35, [.5, .5]), x, .905, Z + .28, undefined, .04); kit.box(.24, .14, .012, kit.fabric('#c8b48a', [2, 1]), x - .06, .92, Z + .385); for (const dy of [.04, -.05]) kit.mesh(new THREE.SphereGeometry(.022, 14, 10), brass, x + .14, .9 + dy, Z + .39); };
    if (style === 'living' && S.variant === 1) {                                     // lò sưởi
      const stone = kit.mat(['#b8a890', '#a8624a', '#d8d2c4', '#8a8a86'][S.plant % 4], .85), black = kit.mat('#14100e', .9), fx = .75;
      kit.box(1.7, 1.12, .34, stone, fx, .56, Z + .2); kit.box(.84, .68, .02, black, fx, .38, Z + .38);
      kit.box(1.95, .09, .48, dark, fx, 1.17, Z + .25); kit.box(1.9, .05, .55, stone, fx, .025, Z + .3);
      for (let i = 0; i < 3; i++) kit.cyl(.045, .045, .5, kit.mat('#4a2a14', .9), fx, .08 + i * .04, Z + .42 + (i % 2) * .05).rotation.z = Math.PI / 2 + (i - 1) * .22;
      for (let i = 0; i < 7; i++) { const h = .16 + ((i * 7 + S.plant) % 5) * .04, f = kit.mesh(new THREE.ConeGeometry(.055, h, 10), kit.mat(i % 2 ? '#ff9a2a' : '#ffd06a', .6, { emissive: new THREE.Color(i % 2 ? '#ff6a10' : '#ffb030'), emissiveIntensity: 2.2 }), fx - .24 + i * .08, .14 + h / 2, Z + .41); f.castShadow = false; }
      const glow = new THREE.PointLight('#ff8a30', 3.5, 4.5, 1.8); glow.position.set(fx, .45, Z + .7); kit.group.add(glow);
      kit.vase(fx - .62, 1.215, Z + .25, S.accent, undefined, true, S.plant); pic(fx + .45, 1.34, Z + .25, .17, .22, 1); pic(fx + .7, 1.31, Z + .28, .13, .17, 2);
      art(fx, 1.92, .9, .62, 0); clock(fx, 2.72);
      shelf(2.55, .85, 1.9, S.books); kit.lamp(-2.75, Z + .55, { tall: true, light: P.lamp * 1.4 });
      kit.pot(-3.3, 0, -1.1, S.plant, 1.5);
    } else if (style === 'living' && S.variant === 2) {                              // tủ thấp dài, tường treo tranh
      sideboard(.35, 1.9); radio(-.15); kit.vase(1.0, .775, Z + .28, S.accent, undefined, true, S.plant); pic(.45, .915, Z + .3, .16, .21, 1).rotation.x = -.14;
      art(-.1, 1.62, .74, .54, 0); art(.78, 1.86, .46, .58, 1); pic(.78, 1.3, Z + .04, .3, .24, 2); pic(-.25, 2.2, Z + .04, .34, .26, 3); art(1.5, 1.5, .36, .28, 2);
      kit.lamp(1.95, Z + .6, { tall: true, light: P.lamp * 1.2 }); kit.pot(2.75, 0, Z + .55, S.plant, 1.8); kit.pot(-3.1, 0, Z + .55, S.plant + 3, 1.3);
      shelf(-3.55, .7, 1.6, S.books); clock(1.55, 2.4);
    } else {                                                                         // kệ sách và tủ
      if (style === 'bedroom' && S.variant) {                                        // tủ quần áo thay kệ sách
        const g = kit.grp(.2, 0, Z + .3); kit.box(1.2, 2.15, .52, dark, 0, 1.075, 0, g, .02); for (const dx of [-.29, .29]) { kit.box(.52, 1.88, .02, kit.wood(S.seatWood, .4, [.5, 1]), dx, 1.12, .27, g); kit.box(.022, .2, .03, brass, dx * .18, 1.15, .29, g); }
      } else shelf(.15, 1.15, 2.0, S.books);
      sideboard(1.65, 1.15);
      art(1.4, 1.62, .62, .46, 0);
      pic(2.05, 1.72, Z + .04, .26, .34, 1);
      kit.lamp(1.95, Z + .27, { tall: false, y: .775, light: P.lamp });
      pic(1.28, .915, Z + .3, .16, .21, 2).rotation.x = -.14;
      pic(1.5, .9, Z + .38, .14, .17, 3).rotation.y = -.25;
      kit.lamp(-2.75, Z + .55, { tall: true, light: P.lamp * 1.4 });
      kit.pot(-3.3, 0, -1.1, S.plant, 1.5); kit.pot(3.0, 0, Z + .5, S.plant + 4, 1.35);
      clock(.15, 2.45);
      pic(-2.95, 1.75, Z + .04, .36, .46, 4);
    }
    if (style === 'bedroom') { const bed = kit.grp(3.1, 0, -.9); kit.box(1.3, .3, 1.9, dark, 0, .22, 0, bed, .03); kit.box(1.24, .22, 1.84, kit.fabric('#d8cdb8', [3, 4]), 0, .46, 0, bed, .09); kit.box(1.27, .1, 1.2, kit.fabric(S.accent, [3, 3]), 0, .56, .34, bed, .05); kit.box(.9, .16, .42, kit.fabric('#efe8d8', [2, 1]), 0, .63, -.62, bed, .08); kit.box(1.36, .9, .09, dark, 0, .6, -.98, bed, .03); }
  }
  if (S.mirror) { mirror(kit.group, 0, fixedFrom); mirror(kit.group, decorFrom); }
  orderedProps(kit, story, { slotPos: kit.slotPos, side: S.mirror ? -1 : 1, seats, mainTable: ['kitchen', 'cafe', 'office', 'library', 'classroom'].includes(style) && seats.length && !standing, wood: S.seatWood });
  contactShadows(kit.group, { strength: .55 }); wallShade(kit.group, Z);
  const rain = /rain|storm/.test(story.sc.weather || ''), flip = S.mirror ? -1 : 1, cx = wx * flip;
  if (rain) particles(kit.group, story, 'rain', { count: 150, box: [cx - 1.2, cx + 1.2, .2, 3.0, Z - .5, Z - .2], seed: S.art });
  else if (tod !== 'night') {                                                // nắng chiếu xiên qua cửa sổ
    const color = { morning: '#ffd9a0', day: '#fff0d0', evening: '#ff9a48' }[tod], dir = [2.6 * flip, -3.8, 6.5], k = tod === 'day' ? .055 : .085;
    for (const [i, y] of [[0, wy1 - .08], [1, (wy0 + wy1) / 2], [2, wy0 + .22]]) shaft(kit.group, [cx - ww * .46, y, Z + .05], [cx + ww * .46, y, Z + .05], dir, Math.min(4.2, y * 2), color, k * (i === 1 ? 1.2 : 1), 1.25);
    particles(kit.group, story, 'dust', { count: 90, box: [cx - .4, cx + 2.2 * flip, .3, 2.0, Z + .4, Z + 2.6], seed: S.books });
  }
}

// ---------- đồ đặc riêng của từng nơi ----------
const board = (kit, key, x, y, Z, w, h, paint, edge = '#5a361c') => {
  kit.box(w + .08, h + .08, .035, kit.wood(edge, .45, [1, 1]), x, y, Z + .035);
  const m = kit.mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshStandardMaterial({ map: canvasTex(key, Math.round(512 * w), Math.round(512 * h), paint), roughness: .85 }), x, y, Z + .056);
  m.castShadow = false; m.userData.noMirror = true; return m;
};
const words = (bg, ink, lines, size = .11) => (g, w, h) => {
  g.fillStyle = bg; g.fillRect(0, 0, w, h); speckle(g, w, h, rand(5), 900, .06);
  g.fillStyle = ink; g.textAlign = 'center'; g.textBaseline = 'middle';
  lines.forEach(([t, k = 1], i) => { g.font = `600 ${Math.round(h * size * k)}px Georgia, serif`; g.fillText(t, w / 2, h * (i + .8) / (lines.length + .6)); });
};
const DRESS = {
  cafe({ kit, Z, S, dark, brass }) {
    const top = kit.wood(S.seatWood, .25, [2, .3], 3), steel = kit.mat('#b8bcc0', .25, { metalness: .85 }), cream = kit.mat('#e9e2d4', .35);
    kit.box(2.3, .92, .5, dark, 1.75, .47, Z + .34, undefined, .02); kit.box(2.4, .06, .58, top, 1.75, .96, Z + .34);
    for (let x = .75; x <= 2.8; x += .25) kit.box(.04, .78, .015, top, x, .48, Z + .6);
    kit.box(.52, .38, .34, steel, 2.45, 1.18, Z + .3, undefined, .04); kit.box(.42, .06, .36, dark, 2.45, 1.39, Z + .3);
    for (const dx of [-.12, .12]) { kit.cyl(.025, .025, .08, dark, 2.45 + dx, 1.12, Z + .49); kit.mug(2.45 + dx, .99, Z + .5); }
    for (let i = 0; i < 4; i++) kit.cyl(.045, .038, .075, cream, 1.9 + (i % 2) * .11, 1.03 + (i > 1) * .078, Z + .42);
    kit.cyl(.2, .2, .03, cream, 1.2, 1.005, Z + .36);
    for (let i = 0; i < 5; i++) kit.mesh(new THREE.SphereGeometry(.052, 16, 12), kit.mat(['#c98a3a', '#a8602a', '#d8a85a'][i % 3], .6), 1.2 + Math.cos(i * 1.26) * .1, 1.055, Z + .36 + Math.sin(i * 1.26) * .1).scale.y = .6;
    kit.mesh(new THREE.SphereGeometry(.23, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2), new THREE.MeshStandardMaterial({ color: '#dceaf0', transparent: true, opacity: .22, roughness: .03, depthWrite: false }), 1.2, 1.02, Z + .36);
    board(kit, 'menu' + S.variant, 1.45, 2.02, Z, 1.25, .82, words(['#23302a', '#2a2622', '#1f2c3a'][S.variant], '#ece6d2', [[['MENU', 1.6], ['Coffee  ·  Tea'], ['Soup of the day'], ['Apple pie']], [['TODAY', 1.6], ['Fresh bread'], ['Lemon cake'], ['Hot chocolate']], [['BAKERY', 1.6], ['Cinnamon rolls'], ['Blueberry muffins'], ['Black coffee']]][S.variant], .13));
    for (const y of [1.45, 1.86]) { kit.box(.8, .035, .2, dark, 2.75, y, Z + .12); for (let i = 0; i < 5; i++) kit.cyl(.055, .055, .17 - (i % 3) * .03, kit.mat(['#7a4a2a', '#c9b070', '#8a3b34', '#e0d8c0'][(i + (y > 1.5)) % 4], .2), 2.45 + i * .15, y + .1, Z + .12); }
    for (const x of [.8, 2.4]) { kit.cyl(.004, .004, .8, dark, x, 3.0, Z + .8); kit.cyl(.06, .15, .16, brass, x, 2.55, Z + .8); kit.mesh(new THREE.SphereGeometry(.045, 14, 10), kit.mat('#ffe2a8', .4, { emissive: new THREE.Color('#ffb860'), emissiveIntensity: 2.2 }), x, 2.47, Z + .8); }
    kit.table(-2.9, -1.35, .7, .6, S.seatWood); kit.chair(-3.35, -1.35, 1.2, S.seatWood, S.cloth[0]); kit.chair(-2.45, -1.35, -1.2, S.seatWood, S.cloth[1]); kit.vase(-2.9, .755, -1.35, S.accent, undefined, true, S.plant);
    kit.pot(-3.9, 0, Z + .5, S.plant, 1.4); kit.frame(-2.95, 1.8, Z + .04, .6, .44, paintingPaint(S.art), 'paint' + S.art);
  },
  office({ kit, Z, S, dark, brass, shelf, clock, P }) {
    const grey = kit.mat(['#8a9098', '#a89a82', '#5a6a6a'][S.variant], .45, { metalness: .4 }), black = kit.mat('#16181c', .4);
    kit.box(1.5, .05, .68, dark, 1.35, .74, Z + .45); for (const x of [.65, 2.05]) kit.box(.05, .72, .6, dark, x, .36, Z + .45);
    kit.box(.62, .38, .03, black, 1.35, 1.09, Z + .32); kit.mesh(new THREE.PlaneGeometry(.57, .33), kit.mat('#5a7a9a', .3, { emissive: new THREE.Color('#33566e'), emissiveIntensity: .9 }), 1.35, 1.09, Z + .337);
    kit.cyl(.02, .02, .14, black, 1.35, .84, Z + .3); kit.box(.22, .012, .14, black, 1.35, .772, Z + .32); kit.box(.44, .018, .15, black, 1.35, .775, Z + .6); kit.mug(1.9, .768, Z + .5, '#3f6a72');
    for (let i = 0; i < 4; i++) kit.box(.21, .012, .29, kit.mat('#efeadc', .8), .85, .772 + i * .013, Z + .5 + (i % 2) * .012);
    kit.lamp(1.95, Z + .25, { tall: false, y: .765, light: P.lamp });
    for (const x of [2.55, 3.05]) { kit.box(.46, 1.3, .5, grey, x, .65, Z + .3, undefined, .012); for (let y = .25; y < 1.3; y += .31) { kit.box(.42, .006, .01, black, x, y + .15, Z + .552); kit.box(.14, .025, .025, brass, x, y, Z + .56); } }
    board(kit, 'cork' + S.art, .15, 1.75, Z, 1.0, .68, (g, w, h) => { const R = rand(S.art); g.fillStyle = '#b08858'; g.fillRect(0, 0, w, h); speckle(g, w, h, R, 2500, .25); for (let i = 0; i < 9; i++) { const x = (i % 5) * w / 5 + 14, y = Math.floor(i / 5) * h / 2 + 24 + R() * 20; g.fillStyle = ['#f4eeda', '#e8d870', '#b8d8e0', '#f0c0b0'][i % 4]; g.fillRect(x, y, w / 6, h / 3); g.fillStyle = '#5a5248'; for (let k = 1; k < 5; k++) g.fillRect(x + 8, y + k * h / 18, w / 9 - R() * 20, 3); } });
    shelf(3.75, .8, 2.1, S.books); clock(1.35, 2.25); kit.pot(-3.2, 0, Z + .5, S.plant, 1.5); kit.lamp(-2.75, Z + .55, { tall: true, light: P.lamp * 1.2 });
  },
  library({ kit, Z, S, P, shelf, clock }) {
    [-3.65, -2.7].forEach((x, i) => shelf(x, .92, 2.75, S.books + i * 7));
    [-.25, .8, 1.85, 2.9, 3.95].forEach((x, i) => shelf(x, 1.02, 2.75, S.books + 20 + i * 9));
    clock(-1.55, 2.75); kit.lamp(-1.85, Z + .6, { tall: true, light: P.lamp * 1.5 }); kit.pot(-1.0, 0, Z + .55, S.plant, 1.1);
  },
  classroom({ kit, Z, S, dark, clock, shelf }) {
    board(kit, 'chalk' + S.variant, 1.25, 1.7, Z, 2.5, 1.2, words(['#2c4a3a', '#23302a', '#2a3a48'][S.variant], '#e8eee4', [[['The Seasons', 1.35], ['spring  ·  summer  ·  autumn  ·  winter'], ['12 × 3 = 36'], ['Read pages 14 – 18']], [['Reading Circle', 1.35], ['a good story begins with a question'], ['Who  ·  What  ·  Where  ·  Why'], ['Bring your notebook']], [['Nature Study', 1.35], ['seed  ·  root  ·  stem  ·  leaf'], ['48 ÷ 6 = 8'], ['Garden visit on Friday']]][S.variant], .1), S.seatWood);
    kit.box(2.5, .03, .1, dark, 1.25, 1.06, Z + .09); for (let i = 0; i < 4; i++) kit.box(.07, .018, .018, kit.mat(['#f4f0e4', '#e8d870'][i % 2], .8), .5 + i * .13, 1.085, Z + .11);
    const globe = kit.grp(3.35, 0, Z + .42); kit.box(.5, .7, .42, dark, 0, .35, 0, globe, .02); kit.cyl(.03, .09, .12, dark, 0, .77, 0, globe);
    kit.mesh(new THREE.SphereGeometry(.2, 32, 20), new THREE.MeshStandardMaterial({ map: canvasTex('globe', 512, 256, (g, w, h) => { const R = rand(77); g.fillStyle = '#3a6a9a'; g.fillRect(0, 0, w, h); g.fillStyle = '#7a9a52'; for (let i = 0; i < 70; i++) { g.beginPath(); g.ellipse(R() * w, h * .15 + R() * h * .7, 6 + R() * 34, 5 + R() * 20, R() * 3, 0, 7); g.fill(); } }), roughness: .45 }), 0, 1.01, 0, globe);
    board(kit, 'abc', -3.1, 1.75, Z, .9, .62, words('#f0e8d0', '#3a4a6a', [['A B C D E', 1.2], ['F G H I J', 1.2], ['K L M N O', 1.2]], .2));
    shelf(-3.7, .8, 1.1, S.books); clock(1.25, 2.7); kit.pot(4.1, 0, Z + .5, S.plant, 1.2);
  },
  museum({ kit, Z, S, dark, brass, P }) {
    const gold = kit.mat('#b8923c', .35, { metalness: .75 });
    [[-3.15, 1.0, .74, 3], [.25, 1.0, .74, 13], [1.65, .82, 1.04, 25], [3.1, 1.1, .74, 41]].forEach(([x, w, h, n]) => { const seed = S.art + n;
      kit.box(w + .16, h + .16, .05, gold, x, 1.75, Z + .04, undefined, .02); kit.frame(x, 1.75, Z + .08, w, h, paintingPaint(seed), 'art' + seed, undefined, '#3a2414');
      kit.box(.2, .11, .008, kit.mat('#e8e0cc', .6), x, 1.75 - h / 2 - .2, Z + .04);
      kit.box(.34, .035, .09, brass, x, 1.75 + h / 2 + .24, Z + .1);
    });
    for (const x of [-3.9, -2.4, -.5, .95, 2.35, 3.85]) { kit.cyl(.02, .02, .9, brass, x, .45, Z + .75); kit.mesh(new THREE.SphereGeometry(.035, 14, 10), brass, x, .92, Z + .75); kit.cyl(.09, .11, .025, brass, x, .012, Z + .75); }
    for (const [x0, x1] of [[-3.9, -2.4], [-.5, .95], [.95, 2.35], [2.35, 3.85]]) { const r = kit.cyl(.018, .018, x1 - x0, kit.mat('#8a1f2a', .8), (x0 + x1) / 2, .82, Z + .75); r.rotation.z = Math.PI / 2; }
    kit.box(.42, .95, .42, kit.mat('#e6e0d2', .5), -.75, .475, Z + .35, undefined, .012); kit.vase(-.75, .955, Z + .35, S.accent, undefined, false);
    kit.lamp(4.15, Z + .45, { tall: true, light: P.lamp });
  },
  clinic({ kit, Z, S, dark, brass, clock }) {
    const white = kit.mat('#eef0ee', .35), steel = kit.mat('#b8bcc0', .25, { metalness: .85 });
    const bed = kit.grp(2.75, 0, Z + .55);
    for (const x of [-.8, .8]) for (const z of [-.26, .26]) kit.cyl(.022, .022, .55, steel, x, .275, z, bed, 10);
    kit.box(1.75, .06, .62, steel, 0, .57, 0, bed); kit.box(1.7, .13, .6, kit.fabric(['#5a8a96', '#5a8a6a', '#6a6a96'][S.variant], [4, 2]), 0, .66, 0, bed, .05); kit.box(1.1, .012, .62, kit.fabric('#eef0ee', [3, 2]), .15, .732, 0, bed); kit.box(.36, .12, .5, kit.fabric('#f4f4f0', [1, 1]), -.62, .79, 0, bed, .06);
    kit.box(.9, 1.55, .36, white, .55, .775, Z + .22, undefined, .015);
    for (let y = .82; y < 1.5; y += .32) { kit.box(.8, .02, .02, steel, .55, y, Z + .41); for (let i = 0; i < 6; i++) { const h = .1 + (i % 3) * .035; kit.cyl(.035, .035, h, kit.mat(['#7a4a2a', '#3a6a8a', '#e8e4d8', '#4a7a5a'][(i + Math.round(y * 3)) % 4], .25), .22 + i * .13, y + h / 2 + .012, Z + .43); } }
    for (const x of [.36, .74]) kit.box(.02, .16, .025, steel, x, .42, Z + .42); kit.box(.01, .7, .01, steel, .55, .4, Z + .41);
    board(kit, 'eyes', 1.52, 1.72, Z, .46, .7, words('#f6f4ec', '#181818', [['E', 3], ['F P', 2.2], ['T O Z', 1.7], ['L P E D', 1.25], ['P E C F D', .95], ['E D F C Z P', .7]], .075), '#c8ccc8');
    const screen = kit.grp(4.05, 0, Z + .9); for (const x of [-.42, 0, .42]) { kit.box(.38, 1.5, .025, kit.fabric('#a8c8cc', [2, 6]), x, .95, x === 0 ? .05 : 0, screen); kit.cyl(.012, .012, 1.75, steel, x - .19, .875, 0, screen, 8); }
    clock(1.52, 2.45); kit.pot(-3.3, 0, Z + .5, S.plant, 1.4); kit.frame(-2.9, 1.8, Z + .04, .56, .42, paintingPaint(S.art), 'paint' + S.art);
  },
  workshop({ kit, Z, S, dark, brass, clock, P }) {
    const top = kit.wood(S.seatWood, .55, [2, .4], 3), steel = kit.mat('#9aa0a6', .3, { metalness: .85 }), grip = kit.mat(S.accent, .55);
    board(kit, 'peg', 1.2, 1.72, Z, 2.4, 1.05, (g, w, h) => { g.fillStyle = '#c0a070'; g.fillRect(0, 0, w, h); speckle(g, w, h, rand(8), 1500, .12); g.fillStyle = '#4a3418'; for (let x = 30; x < w; x += 44) for (let y = 28; y < h; y += 44) { g.beginPath(); g.arc(x, y, 5, 0, 7); g.fill(); } });
    for (let i = 0; i < 3; i++) { const x = .3 + i * .27; kit.box(.04, .34, .035, grip, x, 1.72, Z + .09); kit.box(.18 - i * .02, .06, .05, steel, x, 1.91, Z + .09); }
    for (let i = 0; i < 5; i++) { const x = 1.2 + i * .12, l = .22 + i * .04; kit.box(.028, l, .012, steel, x, 2.0 - l / 2, Z + .08); kit.mesh(new THREE.TorusGeometry(.035, .012, 8, 18), steel, x, 2.0 - l, Z + .08); }
    kit.box(.5, .14, .012, steel, 2.0, 1.6, Z + .08); kit.box(.14, .18, .03, grip, 2.31, 1.6, Z + .09);
    kit.box(2.5, .08, .62, top, 1.2, .86, Z + .42); for (const x of [.05, 2.35]) for (const z of [.18, .66]) kit.box(.09, .84, .09, dark, x, .42, Z + z); kit.box(2.4, .05, .5, top, 1.2, .28, Z + .4);
    kit.box(.22, .1, .18, steel, .3, .95, Z + .55); kit.box(.46, .2, .24, grip, 1.9, 1.0, Z + .36, undefined, .03); kit.box(.5, .05, .2, top, 1.15, .93, Z + .5);
    for (let i = 0; i < 5; i++) { const x = .35 + i * .42; kit.cyl(.11, .11, .24, kit.mat(['#3a6a8a', '#c8a23a', '#8a3b34', '#5a7a4a', '#e0d8c0'][(i + S.plant) % 5], .3), x, .43, Z + .4); }
    for (let i = 0; i < 5; i++) { const pl = kit.box(.12, 2.1 - i * .12, .04, kit.wood(['#b08a58', '#8a6438', '#c09a68'][i % 3], .6, [.3, 2]), 3.25 + i * .15, 1.02 - i * .06, Z + .22); pl.rotation.x = -.08; }
    clock(-2.9, 2.2); kit.box(.6, .5, .5, top, -3.2, .25, Z + .45); kit.box(.46, .36, .4, dark, -3.12, .68, Z + .45); kit.lamp(-2.3, Z + .5, { tall: true, light: P.lamp * 1.3 });
  },
};

// ---------- nhà phố: tường vữa, mái ngói, cửa sổ khung gỗ (tối thì sáng đèn), cửa ra vào, bồn hoa ----------
const roofPaint = col => (g, w, h) => {
  const R = rand(29), ph = h / 12, pw = w / 14; g.fillStyle = shade(col, .6); g.fillRect(0, 0, w, h);
  for (let j = 0; j < 13; j++) for (let i = -1; i < 15; i++) { const x = i * pw + (j % 2 ? pw / 2 : 0), y = j * ph; g.fillStyle = shade(col, .82 + R() * .36); g.beginPath(); g.moveTo(x + 1, y); g.lineTo(x + pw - 1, y); g.lineTo(x + pw - 1, y + ph * .7); g.quadraticCurveTo(x + pw / 2, y + ph * 1.25, x + 1, y + ph * .7); g.fill(); }
};
const brickPaint = (col, mortar = '#d8ccbc') => (g, w, h) => {
  const R = rand(37), bh = h / 20, bw = w / 8; g.fillStyle = mortar; g.fillRect(0, 0, w, h);
  for (let j = 0; j < 20; j++) for (let i = -1; i < 9; i++) { g.fillStyle = shade(col, .8 + R() * .4); g.fillRect(i * bw + (j % 2 ? bw / 2 : 0) + 2, j * bh + 2, bw - 4, bh - 4); }
  speckle(g, w, h, R, 6000, .1);
};
const WALLCOL = ['#e8dcc0', '#d8a878', '#c86a50', '#a8bcc8', '#b8c8a0', '#e8c870', '#d8b0a8', '#c8c4bc', '#9ab0a0'];
function house(kit, x, z, ry, tod, R, i) {
  const pick = l => l[Math.floor(R() * l.length)], W = 3.6 + R() * 1.4, D = 2.4, floors = R() < .6 ? 2 : 1, H = floors * 1.65 + .25;
  const col = WALLCOL[(Math.floor(R() * 3) + i * 3) % WALLCOL.length], brick = R() < .35, roofCol = pick(['#a8452f', '#6a3a2c', '#4a5566', '#7a5a3a', '#3f5a4a']);
  const key = (brick ? 'brick' : 'stucco') + col, map = canvasTex(key, 512, 512, brick ? brickPaint(['#a8563c', '#b8704a', '#8a4a3a'][i % 3]) : plasterPaint(col), { rep: brick ? [2, 2] : [2, 2] });
  const wall = new THREE.MeshStandardMaterial({ map, normalMap: normalFrom(key, brick ? 2.4 : 1.4, [2, 2]), roughness: .92 });
  const roofKey = 'roof' + roofCol, roof = new THREE.MeshStandardMaterial({ map: canvasTex(roofKey, 512, 512, roofPaint(roofCol), { rep: [1, 1] }), normalMap: normalFrom(roofKey, 3, [1, 1]), roughness: .75, side: THREE.DoubleSide });
  const g = kit.grp(x, 0, z, ry), white = kit.mat(pick(['#f0ead8', '#f4f2ea', '#5a3a26', '#2f4a56']), .5), trim = kit.mat('#8a7a68', .8);
  kit.box(W, H, D, wall, 0, H / 2, 0, g, 0); kit.box(W + .1, .2, D + .1, trim, 0, .1, 0, g, 0);
  const rise = .8 + R() * .5, run = D / 2 + .28, slope = Math.hypot(run, rise), tilt = Math.atan2(rise, run);
  for (const s of [-1, 1]) { const r = kit.box(W + .4, .07, slope, roof, 0, H + rise / 2, s * run / 2, g, 0); r.rotation.x = s * tilt; }
  for (const s of [-1, 1]) { const tri = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, -D / 2), new THREE.Vector3(0, rise - .1, 0), new THREE.Vector3(0, 0, D / 2)]); tri.computeVertexNormals(); tri.setAttribute('uv', new THREE.Float32BufferAttribute([0, 0, .5, .5, 1, 0], 2)); const m = wall.clone(); m.side = THREE.DoubleSide; kit.mesh(tri, m, s * W / 2, H, 0, g); }
  kit.box(.34, .7, .34, new THREE.MeshStandardMaterial({ map: canvasTex('chimney', 256, 256, brickPaint('#9a4a38')), roughness: .9 }), (R() - .5) * W * .6, H + rise * .85, -.2, g, 0);
  const lit = tod === 'night' ? 1.3 : tod === 'evening' ? .8 : 0, front = D / 2;
  const glass = () => { const on = lit && R() < .65; return kit.mat(on ? '#ffd9a0' : '#30485c', on ? .5 : .12, on ? { emissive: new THREE.Color('#ffb860'), emissiveIntensity: lit } : { metalness: .4, envMapIntensity: 1.3 }); };
  const door = -W / 2 + .7 + R() * (W - 1.4);
  kit.box(.74, 1.3, .06, kit.wood(pick(['#6a3a20', '#3a5a46', '#7a2f28', '#2f4458']), .45, [.4, 1]), door, .74, front + .02, g); kit.box(.86, .08, .1, white, door, 1.43, front + .03, g); kit.box(.9, .12, .34, trim, door, .06, front + .16, g); kit.mesh(new THREE.SphereGeometry(.03, 10, 8), kit.mat('#c8a23a', .3, { metalness: .8 }), door + .24, .74, front + .07, g);
  for (let f = 0; f < floors; f++) for (let wx = -W / 2 + .65; wx <= W / 2 - .6; wx += 1.05) {
    if (f === 0 && Math.abs(wx - door) < .85) continue;
    const y = .98 + f * 1.65;
    kit.box(.66, .8, .04, glass(), wx, y, front + .01, g, 0);
    for (const [bw, bh, dx, dy] of [[.76, .06, 0, .42], [.8, .08, 0, -.43], [.06, .86, -.35, 0], [.06, .86, .35, 0], [.035, .8, 0, 0], [.66, .03, 0, .08]]) kit.box(bw, bh, .07, white, wx + dx, y + dy, front + .03, g, 0);
    if (R() < .45) { kit.box(.72, .13, .16, kit.mat('#7a4a2c', .8), wx, y - .55, front + .1, g); for (let k = 0; k < 7; k++) kit.mesh(new THREE.SphereGeometry(.052, 8, 6), kit.mat(k % 2 ? '#4c7a38' : pick(['#d9567a', '#e4b23c', '#f2efe6']), .8), wx - .28 + k * .093, y - .46 + (k % 2) * .02, front + .11, g); }
  }
  g.userData.noShadow = true;
}

// ---------- đồ vật theo lệnh vẽ của Muse ----------
// Bếp, quán, lớp... có bàn ăn giữa hai ghế thì đặt ngay lên bàn đó; cảnh khác kê thêm một bàn con ở rìa, ngoài đường người đi.
function orderedProps(kit, story, { slotPos, side, seats, mainTable, wood }) {
  const list = story.sc.props || [];
  if (!list.length) return;
  if (mainTable) {
    const xs = seats.map(s => s.x), x0 = Math.min(...xs), x1 = Math.max(...xs), cx = (x0 + x1) / 2, w = Math.min(2, Math.max(.9, x1 - x0 + .1));
    drawProps(kit, list, [[cx - w * .22, .76, .31], [cx + w * .16, .76, .31], [cx + w * .42, .76, .1]], [[x0 - .65, 0, .1], [x1 + .65, 0, .1]]);
    return;
  }
  const used = [0];
  for (const a of story.sc.actors || []) for (const k of a.keys || []) used.push(slotPos(k.at).x);
  const edge = side > 0 ? Math.max(...used) + .85 : Math.min(...used) - .85, x = side * Math.min(2.3, Math.max(1.25, Math.abs(edge))), z = -.3;
  kit.table(x, z, .72, .46, wood, .56);
  drawProps(kit, list, [[x - .2, .585, z + .03], [x + .18, .585, z + .06], [x, .585, z - .13]], [[x - side * .05, 0, z + .42], [x + side * .55, 0, z + .15]]);
}

// ---------- ngoài trời ----------
// đổi màu lá theo mùa: giữ vân và độ trong của ảnh lá, thay màu
function seasonLeaf(m, color, glow) {
  const t = new THREE.Color(color), v = [t.r, t.g, t.b].map(x => (x * 2.4).toFixed(3)).join(', ');
  m.emissive = new THREE.Color(0x000000); m.emissiveMap = null;
  m.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <map_fragment>', `#include <map_fragment>\n { float l = dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722)); diffuseColor.rgb = (0.07 + l * 2.2) * vec3(${v}) * 0.6; }`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>\n totalEmissiveRadiance += diffuseColor.rgb * ${glow.toFixed(2)};`);
    leafGlow(shader);
  };
  m.customProgramCacheKey = () => 'leaf ' + color + glow;
}
function plant(kit, story, name, x, z, sc, ry, y = 0, tint = null) {
  const src = story.world?.scene.getObjectByName(name); if (!src) return null;
  const o = src.clone(true); o.userData.noShadow = /grass|fern/i.test(name); fixWorldMats(o); o.position.set(x, y, z); o.scale.setScalar(sc); o.rotation.y = ry;
  o.traverse(q => { if (!q.isMesh) return; q.castShadow = true; q.receiveShadow = true; q.frustumCulled = true; const nm = q.material?.name || ''; if (/trunk|bark/i.test(nm)) { q.material = q.material.clone(); q.material.color.set('#9c8774'); q.material.roughnessMap = null; q.material.roughness = 1; q.material.envMapIntensity = .2;   /* vỏ cây nhám, không bóng trời thành màu xám */ } else if (/foliage/i.test(nm)) { q.material = q.material.clone(); q.material.emissive = new THREE.Color(/grass/i.test(nm) ? '#2c3c10' : '#16240c'); q.material.emissiveMap = q.material.map; q.material.emissiveIntensity = kit.night ? .15 : 1; if (tint) seasonLeaf(q.material, tint, kit.night ? .06 : .3); else if (!kit.night) { q.material.onBeforeCompile = leafGlow; q.material.customProgramCacheKey = () => 'leaf sun'; } } }); kit.group.add(o); return o;
}
function outdoorSet(kit, story, style, tod, slotPos) {
  const { seats } = seating(story, slotPos), scene = kit.scene, V = chooser(story.videoSeed || 1, 'yard|' + style), Y = yardLook(V, story.videoLook), R = rand(1 + Math.floor(V() * 1e9));
  const L = lights(kit, scene, tod, false, Y.mirror); kit.night = tod === 'night';
  const rain = /rain|storm/.test(story.sc.weather || ''), wet = rain || (Y.wet && style !== 'porch');
  if (rain) for (const o of scene.children) if (o.isDirectionalLight) o.intensity *= .55;
  const effects = () => {
    const autumn = Y.season === 'autumn', spring = Y.season === 'spring', porch = style === 'porch';
    if (rain) particles(kit.group, story, 'rain', { count: 900, box: [-8, 8, 0, 5.5, porch ? -9 : -7, porch ? -3 : 3.5], seed: 7 });
    else if (tod === 'night') { if (!autumn) particles(kit.group, story, 'firefly', { count: 26, box: [-6, 6, .4, 1.8, -6, porch ? -3 : -1], seed: 13 }); }
    else {
      if (autumn || spring) particles(kit.group, story, autumn ? 'leaf' : 'petal', { count: autumn ? 70 : 110, box: [-6.5, 6.5, 0, 4.2, -7, porch ? -3 : 1.6], seed: 17 + Y.trees });
      if (tod !== 'day') for (let i = 0; i < 5; i++) { const x = -8 + i * 3.8 + R() * 1.6, side = Y.mirror ? -1 : 1; shaft(kit.group, [x, 5.6, -8.2], [x + .7 + R() * .5, 5.6, -8.2], [.42 * side, -1, .18], 6.2, tod === 'evening' ? '#ff9a48' : '#ffe0a8', .06, 1.7); }
    }
    contactShadows(kit.group, { floor: .016, strength: .42, near: 3.2 });
  };
  if (scene.backgroundRotation) { scene.backgroundRotation.set(0, Y.sky, 0); scene.environmentRotation.set(0, Y.sky, 0); }
  const tint = { morning: '#d8d2c4', day: '#c3ced6', evening: '#d1a284', night: '#141c34' }[tod];
  scene.fog = new THREE.Fog(tint, 14, 75);
  // mặt đất: cỏ thật của cảnh chiến tranh
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(140, 140), new THREE.MeshStandardMaterial({ ...photo('leafy_grass', 45, 45), color: tod === 'night' ? '#4a6a6a' : Y.grass, roughness: 1 }));
  ground.rotation.x = -Math.PI / 2; ground.position.y = -.004; ground.receiveShadow = true; kit.group.add(ground);
  // cây cỏ
  const trees = ['W_tree_broad_0', 'W_tree_broad_1', 'W_tree_broad_2'];
  const yard = style === 'porch';
  const leaf = () => Y.leaves[Math.floor(R() * Y.leaves.length)];
  for (let i = 0; i < Y.trees; i++) {
    const row = i % 3, x = -22 + (i * 44 / Y.trees) + (R() - .5) * 2.5, z = -(yard ? 10 : 9) - Y.depth - row * 6 - R() * 3;
    plant(kit, story, trees[Math.floor(R() * 3)], x, z, .75 + R() * .55, R() * 7, 0, leaf());
  }
  const onRoad = z => style === 'street' && z < -2.6 && z > -6.3;   // mặt đường nhựa không mọc cỏ, cây
  for (const [x, z, s] of [[-6.2, -4.6, .8], [6.6, -5.4, .9]]) plant(kit, story, trees[Math.floor(R() * 3)], x + (R() - .5), (style === 'street' ? z - 2.2 : z) - R() * 1.5, s * (.85 + R() * .35), R() * 7, 0, leaf());
  // đồi xa: mỗi video một đường chân trời
  for (let i = 0; i < Y.hills; i++) {
    const hill = new THREE.Mesh(new THREE.SphereGeometry(1, 40, 16, 0, Math.PI * 2, 0, Math.PI / 2), new THREE.MeshStandardMaterial({ color: tod === 'night' ? '#16243a' : Y.season === 'autumn' ? ['#8a7444', '#7a6a4a', '#9a7a3c'][i % 3] : ['#5f7a54', '#708a68', '#86a070'][i % 3], roughness: 1 }));
    hill.position.set(-42 + (i + R() * .8) * (84 / Y.hills), -.5, -46 - R() * 16); hill.scale.set(12 + R() * 16, 4 + R() * 8, 8 + R() * 6); kit.group.add(hill);
  }
  for (let i = 0; i < 46; i++) { const x = (R() - .5) * 26, z = -3.6 - R() * 5.5; if ((Math.abs(x) < 2 && z > -4.5) || onRoad(z)) continue; plant(kit, story, R() < .65 ? 'W_bush' : 'W_fern', x, z, .45 + R() * .6, R() * 7, 0, Y.tuft); }
  for (let i = 0; i < 520; i++) { const x = (R() - .5) * 22, z = -9 + R() * 11.5; if ((Math.abs(x) < 4.6 && z > -2.6) || onRoad(z)) continue; plant(kit, story, 'W_grass', x, z, .25 + R() * .35, R() * 7, 0, Y.tuft); }
  const flowers = (x, z, seed) => { const Q = rand(seed), cols = Y.flowers; for (let i = 0; i < 30; i++) { const fx = x + (Q() - .5) * 1.5, fz = z + (Q() - .5) * .6, h = .14 + Q() * .2; kit.cyl(.004, .004, h, kit.mat('#48682c', .8), fx, h / 2, fz, undefined, 5); const m = kit.mesh(new THREE.SphereGeometry(.026 + Q() * .018, 10, 8), kit.mat(cols[(seed + (i % 2)) % 4], .7), fx, h, fz); m.scale.y = .45; } };
  const fzOff = style === 'street' ? .55 : 0;
  flowers(-3.0 - R(), -2.6 + fzOff - R() * .5, 2); flowers(3.1 + R(), -2.8 + fzOff - R() * .5, 5); flowers(R() < .5 ? -4.6 : 4.6, -1.4, 9);

  if (style === 'porch') {
    const porchFrom = kit.group.children.length, deck = kit.wood(Y.deck, .6, [2.4, 1.2], 12);
    kit.box(7.6, .12, 5.2, deck, 0, -.062, -.2, undefined, 0);
    const white = kit.mat(Y.rail, .5), rail = (x0, x1, z) => { kit.box(x1 - x0, .07, .1, white, (x0 + x1) / 2, .92, z); kit.box(x1 - x0, .05, .07, white, (x0 + x1) / 2, .14, z); for (let x = x0 + .1; x < x1; x += .17) kit.box(.045, .76, .045, white, x, .53, z); };
    rail(-3.7, 1.0, -2.75); rail(2.2, 3.7, -2.75);
    for (const x of [-3.7, -1.3, 1.0, 2.2, 3.7]) { kit.box(.13, 2.75, .13, white, x, 1.37, -2.75); }
    kit.box(7.7, .16, .16, white, 0, 2.78, -2.75);
    // vách nhà gỗ bên trái, có cửa sổ sáng đèn
    const siding = kit.mat(Y.house, .7);
    for (let y = .08; y < 3; y += .16) kit.box(.09, .15, 4.6, siding, -3.85, y, -.35);
    kit.box(.05, 1.15, 1.05, white, -3.79, 1.5, -1.1); kit.box(.02, 1.0, .9, kit.mat('#ffd9a0', .3, { emissive: new THREE.Color('#ffb860'), emissiveIntensity: tod === 'night' ? 1.4 : tod === 'evening' ? .8 : .15 }), -3.75, 1.5, -1.1); kit.box(.03, 1.0, .04, white, -3.74, 1.5, -1.1); kit.box(.03, .04, .9, white, -3.74, 1.5, -1.1);
    kit.pot(-3.2, 0, -2.25, 4 + Math.floor(R() * 20), 1.25); kit.pot(3.25, 0, -2.3, 6 + Math.floor(R() * 20), 1.5); kit.pot(1.15, 0, -2.5, 14, .9); if (R() < .6) kit.pot(2.05, 0, -2.5, 16, .9);
    kit.lamp(-3.45, -2.4, { tall: true, light: tod === 'night' ? 12 : tod === 'evening' ? 6 : .6 });
    if (Y.mirror) mirror(kit.group, porchFrom);
    orderedProps(kit, story, { slotPos, side: Y.mirror ? -1 : 1, seats, wood: Y.deck });
    seats.forEach((s, i) => kit.armchair(s.x, s.z - .02, s.yaw, Y.cloth[i % 2], '#8a6a42'));
    if (seats.length) { kit.table(0, -1.02, .55, .45, Y.deck, .52); kit.teapot(-.06, .55, -1.02, '#d8d0bc'); kit.mug(.14, .545, -.95, '#9a4a3a'); }
    effects();
    return;
  }

  // lối đi lát đá
  const path = new THREE.Mesh(new THREE.PlaneGeometry(26, Y.pathW), new THREE.MeshStandardMaterial({ ...photo('stone_wall_03', 9, 1.6), color: Y.path, roughness: .95 }));
  path.rotation.x = -Math.PI / 2; path.position.set(0, .004, -.1); path.receiveShadow = true; kit.group.add(path);
  const iron = kit.mat(Y.iron, .45, { metalness: .6 });
  const bench = (x, z, ry, w) => { const g = kit.grp(x, 0, z, ry), wd = kit.wood(Y.bench, .45, [1.5, .2], 2); for (let i = 0; i < 4; i++) kit.box(w, .035, .1, wd, 0, .44, -.17 + i * .12, g); for (let i = 0; i < 3; i++) { const b = kit.box(w, .09, .03, wd, 0, .62 + i * .13, -.26 - i * .018, g); b.rotation.x = -.14; } for (const s of [-1, 1]) { const lx = s * (w / 2 - .06); kit.box(.05, .44, .05, iron, lx, .22, -.18, g); kit.box(.05, .44, .05, iron, lx, .22, .18, g); kit.box(.05, .52, .05, iron, lx, .7, -.26, g).rotation.x = -.14; kit.box(.06, .035, .42, iron, lx, .62, -.03, g); kit.box(.05, .18, .05, iron, lx, .53, .15, g); } };
  if (seats.length) { const xs = seats.map(s => s.x), x0 = Math.min(...xs), x1 = Math.max(...xs); bench((x0 + x1) / 2, -.58, 0, Math.max(1.5, x1 - x0 + .75)); } else bench(0, -1.6, 0, 1.7);
  const lampPost = (x, z) => { kit.cyl(.035, .06, 2.7, iron, x, 1.35, z); kit.cyl(.14, .09, .22, kit.mat('#ffe6b8', .3, { emissive: new THREE.Color('#ffc070'), emissiveIntensity: tod === 'night' || tod === 'evening' ? 2 : .2 }), x, 2.8, z); kit.cyl(0, .19, .12, iron, x, 2.98, z); if (tod === 'night' || tod === 'evening') { const l = new THREE.PointLight('#ffbe72', tod === 'night' ? 18 : 8, 9, 1.7); l.position.set(x, 2.72, z + .1); kit.group.add(l); } };
  const lx = Y.mirror ? -1 : 1; lampPost(-2.7 * lx, -2.1); lampPost((4.6 + R() * 1.6) * lx, -2.4);
  if (style === 'street') [[-8.2, -8.6, .22], [-2.6, -9.6, .04], [3.3, -9.2, -.06], [9.2, -8.4, -.26]].forEach(([x, z, ry], i) => house(kit, x + (R() - .5) * 1.4, z - R() * .8, ry, tod, R, Y.mirror ? 3 - i : i));
  if (style === 'lake') { const water = new THREE.Mesh(new THREE.PlaneGeometry(90, 24), new THREE.MeshStandardMaterial({ color: tod === 'night' ? '#0d1a34' : Y.water, roughness: .08, metalness: .5, envMapIntensity: 1.4 })); water.rotation.x = -Math.PI / 2; water.position.set(0, .03, -17); kit.group.add(water); for (const o of [...kit.group.children]) if (o.position.z < -5.2 && o.position.z > -28 && o !== water && o !== ground) kit.group.remove(o); }
  if (style === 'street') road(kit.group, -4.4, 3.4, { wet, night: tod === 'night' });
  if (wet) {
    if (style === 'street') puddles(kit.group, story, { z: -4.4, width: 18, depth: 3.2, seed: Y.trees, ripples: rain });
    puddles(kit.group, story, { z: -.1, width: 14, depth: Y.pathW - .2, seed: Y.trees + 3, ripples: rain });
    path.material.roughness = .45; path.material.color.multiplyScalar(.72);
  }
  orderedProps(kit, story, { slotPos, side: Y.mirror ? -1 : 1, seats, wood: Y.deck });
  effects();
}

export function buildLifeSet(scene, place, tod, story, slotPos) {
  const time = ['morning', 'day', 'evening', 'night'].includes(tod) ? tod : /dawn|sunrise/.test(tod) ? 'morning' : /dusk|sunset/.test(tod) ? 'evening' : 'day';
  // trả bộ nhớ của cảnh trước (gương vũng nước, ảnh vẽ tường, sàn) trước khi dựng cảnh mới
  for (const m of story.lifeMirrors || []) m.dispose(); story.lifeMirrors = [];
  story.lifeGroup?.traverse(o => { for (const m of [].concat(o.material || [])) { for (const t of [m.map, m.normalMap, m.alphaMap]) if (t?.isCanvasTexture) t.dispose(); } });
  for (const o of [...scene.children]) if (!o.isLight) scene.remove(o);
  const kit = new Kit(scene); story.lifeGroup = kit.group; kit.slotPos = slotPos;
  if (INDOOR[place]) indoorSet(kit, story, INDOOR[place], time, slotPos);
  else outdoorSet(kit, story, OUTDOOR[place], time, slotPos);
  story.flick = []; story.flags = [];
  return kit.group;
}
