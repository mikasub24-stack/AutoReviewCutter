// Môi trường: địa hình, bầu trời theo giờ trong ngày, cỏ gió, cây, đá, nước, mưa. Mọi thứ dựng bằng mã, không cần tệp ngoài.
import { makeOcean } from './ocean.js';
import * as THREE from 'three';
import { Sky } from 'three/addons/objects/Sky.js';
import * as NAT from './nature.js';

export function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
function hash(ix, iz) { let h = ix * 374761393 + iz * 668265263; h = (h ^ (h >> 13)) * 1274126177; return ((h ^ (h >> 16)) >>> 0) / 4294967296; }
function vnoise(x, z) { const ix = Math.floor(x), iz = Math.floor(z), fx = x - ix, fz = z - iz; const u = fx * fx * (3 - 2 * fx), v = fz * fz * (3 - 2 * fz);
  return (hash(ix, iz) * (1 - u) + hash(ix + 1, iz) * u) * (1 - v) + (hash(ix, iz + 1) * (1 - u) + hash(ix + 1, iz + 1) * u) * v; }
export function fbm(x, z, o = 5) { let a = .5, f = 1, t = 0; for (let i = 0; i < o; i++) { t += a * vnoise(x * f, z * f); a *= .5; f *= 2.03; } return t; }

const TOD = {
  morning: { hdri: 'kloofendal_misty_morning_puresky', sunAz2: 55, sunH: 2.2, bg: .8, envI: .9, sunEl: 14, sunAz: 100, sun: 0xffd9a8, sunI: 2.4, hemi: [0xbcd0ea, 0x7a6a58, .75], fog: 0xcdbfb0, fogN: 120, fogF: 900, exp: .92, turb: 6, ray: 2.2 },
  day:     { hdri: 'kloofendal_48d_partly_cloudy_puresky', sunAz2: 60, sunH: 3.2, bg: .76, envI: .82, sunEl: 48, sunAz: 50, sun: 0xfff3dc, sunI: 2.0, hemi: [0xcfe0f5, 0x6a5a48, .5], fog: 0xaebbc4, fogN: 35, fogF: 380, exp: .9, turb: 2.5, ray: 1.8 },
  evening: { hdri: 'belfast_sunset_puresky', sunAz2: 235, sunH: 2.4, bg: .88, envI: 1.0, sunEl: 5, sunAz: 250, sun: 0xff9a52, sunI: 2.6, hemi: [0x9aa6c8, 0x5a4638, .6], fog: 0xc99a7a, fogN: 40, fogF: 240, exp: .9, turb: 9, ray: 3.0 },
  night:   { hdri: 'moonlit_golf', sunAz2: 70, sunH: .9, bg: .8, envI: .9, sunEl: -12, sunAz: 200, sun: 0x7f96d8, sunI: 1.5, hemi: [0x3a4a78, 0x1c1c22, 1.1], fog: 0x121a30, fogN: 25, fogF: 170, exp: 1.15, turb: 2, ray: .2 },
};

export function buildEnv(scene, renderer, { tod = 'day', weather = '', terrain = 'plain', river = false, riverZ = 9, seed = 7, flatR = 16, craters = 0, jungle = false, world = null, fixMats = null, hdri = null, groundTex: GTX = null, trench = null, sea = false, pits = [], indoor = false, riverDeep = false, aerialCamera = false } = {}) {
  /* sông sâu (qua bằng thuyền / cầu): rộng ~20 m, lòng sâu, nước sẫm chảy; sông cạn (lội qua): hẹp, nước nông sáng màu, lộ bãi cát */
  const RH = river ? (riverDeep ? 10 : 5) : 0, WY = riverDeep ? -.3 : -.25;
  const P = TOD[tod] || TOD.day, R = rng(seed), upd = [];
  renderer.toneMappingExposure = P.exp;
  // ---- bầu trời + mặt trời
  const sunDir = new THREE.Vector3().setFromSphericalCoords(1, THREE.MathUtils.degToRad(90 - P.sunEl), THREE.MathUtils.degToRad(P.sunAz)); let sky = null;
  if (hdri) { // bầu trời thật (HDRI Poly Haven): mây, ánh sáng môi trường thật; xoay để mặt trời ở phía sau-bên máy quay
    const pm = new THREE.PMREMGenerator(renderer); hdri.tex.mapping = THREE.EquirectangularReflectionMapping; scene.environment = pm.fromEquirectangular(hdri.tex).texture; scene.background = hdri.tex; pm.dispose();
    const T0 = new THREE.Vector3(-hdri.meta.sun_dir[0], hdri.meta.sun_dir[2], hdri.meta.sun_dir[1]).normalize(), a0 = Math.atan2(T0.z, T0.x), a1 = THREE.MathUtils.degToRad(P.sunAz2 ?? 55), th = a0 - a1;
    scene.backgroundRotation.set(0, th, 0); scene.environmentRotation.set(0, th, 0); scene.backgroundIntensity = P.bg ?? 1; scene.environmentIntensity = P.envI ?? .9;
    const el = Math.max(2, hdri.meta.elev); sunDir.set(Math.cos(a1) * Math.cos(THREE.MathUtils.degToRad(el)), Math.sin(THREE.MathUtils.degToRad(el)), Math.sin(a1) * Math.cos(THREE.MathUtils.degToRad(el))).normalize();
    scene.fog = new THREE.Fog(P.fog, P.fogN, P.fogF); }
  else { sky = new Sky(); sky.scale.setScalar(450); scene.add(sky);
  const su = sky.material.uniforms; su.turbidity.value = P.turb; su.rayleigh.value = P.ray; su.mieCoefficient.value = .005; su.mieDirectionalG.value = .8; su.sunPosition.value.copy(sunDir);
  scene.fog = new THREE.Fog(P.fog, P.fogN, P.fogF); scene.background = null;
  { const pm = new THREE.PMREMGenerator(renderer), es = new THREE.Scene(); scene.remove(sky); es.add(sky); scene.environment = pm.fromScene(es, 0, .1, 1000).texture; es.remove(sky); scene.add(sky); scene.environmentIntensity = tod === 'night' ? .22 : tod === 'day' ? .22 : .5; pm.dispose(); } }
  if (tod === 'night') { const n = 900, pos = new Float32Array(n * 3); for (let i = 0; i < n; i++) { const v = new THREE.Vector3().setFromSphericalCoords(400, Math.acos(R() * .95), R() * 6.283); pos.set([v.x, v.y, v.z], i * 3); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); scene.add(new THREE.Points(g, new THREE.PointsMaterial({ color: 0xdfe8ff, size: 1.6, sizeAttenuation: false, fog: false })));
    const moon = new THREE.Mesh(new THREE.SphereGeometry(9, 24, 16), new THREE.MeshBasicMaterial({ color: 0xeaf0ff, fog: false })); moon.position.copy(sunDir.clone().multiplyScalar(-1).setY(.55).normalize().multiplyScalar(380)); scene.add(moon); }
  const hemi = new THREE.HemisphereLight(P.hemi[0], P.hemi[1], hdri ? P.hemi[2] * .6 : P.hemi[2]); scene.add(hemi);
  /* ánh sáng phụ từ phía máy quay (như tấm hắt sáng khi quay phim): mặt, da và quân phục không bị tối khi nắng chiếu ngược; không đổ bóng */
  const fill = new THREE.DirectionalLight(tod === 'night' ? 0x8090c0 : 0xe4e8ee, tod === 'night' ? .35 : tod === 'evening' ? .7 : .85); fill.castShadow = false; scene.add(fill, fill.target);
  const fd = new THREE.Vector3(); upd.push((d, T, cam) => { if (!cam) return; cam.getWorldDirection(fd); fill.position.copy(cam.position).addScaledVector(fd, -6).add(new THREE.Vector3(0, 5, 0)); fill.target.position.copy(cam.position).addScaledVector(fd, 20); fill.target.updateMatrixWorld(); });
  const sun = new THREE.DirectionalLight(P.sun, hdri ? (P.sunH ?? P.sunI) : P.sunI); const sp = tod === 'night' ? sunDir.clone().multiplyScalar(-1).setY(.8).normalize() : sunDir.clone();
  sun.position.copy(sp.multiplyScalar(40)); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -16, right: 16, top: 14, bottom: -14, near: 1, far: 90 }); sun.shadow.bias = -.0004; sun.shadow.normalBias = .03; scene.add(sun);

  // ---- địa hình: phẳng ở giữa (chỗ nhân vật đứng), đồi núi ở xa, sông (nếu có)
  const SZ = 260, SEG = 260; const CR = []; { const rr = rng(seed * 13 + 5); for (let i = 0; i < craters; i++) { const a = rr() * 6.283, d = 3 + rr() * 16; CR.push([Math.cos(a) * d, Math.sin(a) * d * .8 - 2, .9 + rr() * 1.6, .35 + rr() * .6]); } }
  // chiến hào đào thật: đường zíc zắc, đáy sâu, bệ đứng bắn ở thành trước, đất đắp phía trước và sau
  const TR = trench ? { x0: trench.x0 ?? -22, x1: trench.x1 ?? 22, zc: trench.zc ?? -6, A: trench.A ?? 1.25, P: trench.P ?? 7.5, depth: trench.depth ?? 1.75 } : null;
  const zcAt = x => { if (!TR) return 0; const u = (x / TR.P) % 1, t = u < 0 ? u + 1 : u, tri = t < .5 ? t * 4 - 1 : 3 - t * 4; return TR.zc + tri * TR.A; };
  const smooth01 = t => t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t);
  const trenchH = (x, z) => { if (!TR) return 0; const ex = Math.min(smooth01((x - TR.x0) / 3.5), smooth01((TR.x1 - x) / 3.5)); if (ex <= 0 && Math.abs(z - TR.zc) > 9) return 0;
    const zc = zcAt(x), s = (zcAt(x + .05) - zc) / .05, dz = z - zc, d = Math.abs(dz) / Math.sqrt(1 + s * s), front = dz < 0, D = TR.depth; let h = 0;
    if (front) { if (d < .2) h = -D; else if (d < .3) h = -D + (D - 1.2) * smooth01((d - .2) / .1); else if (d < .72) h = -1.2; else if (d < 1.2) h = -1.2 * (1 - smooth01((d - .72) / .48)); h += .75 * Math.exp(-Math.pow((d - 1.85) / .75, 2)) * smooth01((d - .9) / .5); }
    else { if (d < .55) h = -D; else if (d < 1.1) h = -D * (1 - smooth01((d - .55) / .55)); h += .38 * Math.exp(-Math.pow((d - 1.7) / .65, 2)) * smooth01((d - .9) / .5); }
    return h * ex; };
  // hố sâu / gò đất: hố cá nhân, hố chông, cửa hầm. Khoét thật vào địa hình (lưới mịn bên dưới)
  const pitH = (x, z) => { let h = 0; for (const p of pits) { const dd = Math.hypot(x - p.x, z - p.z); if (dd > p.r * 2.4) continue; if (p.kind === 'mound') h += p.d * smooth01(1 - dd / p.r) * (1 + .06 * Math.sin(x * 3 + z * 2)); else { const inn = dd < p.r * 1.15 ? -p.d * (1 - smooth01((dd - p.r * .72) / (p.r * .42))) : 0; h += inn + .1 * Math.exp(-Math.pow((dd - p.r * 1.3) / (p.r * .35), 2)); } } return h; };
  let hgt0 = null, base0 = 0;
  const hgt = (x, z) => { const d = Math.hypot(x, z), k = THREE.MathUtils.smoothstep(d, flatR, flatR + 40); const big = fbm(x * .018 + 11, z * .018 + 5) - .35;
    const mount = terrain === 'mountain' ? Math.pow(Math.max(0, fbm(x * .012 + 3, z * .012 + 9, 6) - .3), 1.4) * 150 : 0;
    let h = k * (big * (jungle ? 46 : 26) + mount * (jungle ? 1.35 : 1)) + (1 - k) * (fbm(x * .35, z * .35, 3) - .5) * .08;
    if (jungle || terrain === 'mountain') { const m2 = THREE.MathUtils.smoothstep(d, 80, 340); if (m2 > 0) { const rn = fbm(x * .0055 + 20 + seed, z * .0055 + 40, 5); h += m2 * (Math.pow(1 - Math.abs(2 * rn - 1), 2.0) * 190 + (fbm(x * .035, z * .035, 4) - .5) * 14); } }
    if (river) { const c = Math.sin(x * .05) * 6 + riverZ, w = Math.abs(z - c); const f = riverDeep ? THREE.MathUtils.smoothstep(w, RH - 3.5, RH + 2.5) : THREE.MathUtils.smoothstep(w, 2.6, 7); h = h * f + ((riverDeep ? -3.4 : -.55) * (1 - f)) * 1; }
    for (const cr of CR) { const d = Math.hypot(x - cr[0], z - cr[1]) / cr[2]; if (d < 1.6) h += d < 1 ? -cr[3] * (1 - d * d) * (1 - d * d * .3) : cr[3] * .28 * Math.exp(-(d - 1) * 6) * (1.6 - d); }
    if (sea) return -40 + (fbm(x * .02, z * .02, 3) - .5) * 6;
    base0 = h; return h + trenchH(x, z) + pitH(x, z); };
  hgt0 = (x, z) => { hgt(x, z); return base0; };
  // màu mặt đất vùng núi: rừng xanh sẫm theo mảng, đất đỏ lộ ở sườn dốc, đá xám trên đỉnh và vách (sl1 = 1 - ny)
  const colAtJ = (x, z, y, sl1) => { const n = fbm(x * .03 + 4, z * .03 + 9, 4), n2 = fbm(x * .2, z * .2, 3), f = fbm(x * .012 + 40, z * .012 + 2, 4), c = new THREE.Color();
    if (sl1 > .27 || y > 300) c.setHSL(.075, .10, .30 + n2 * .16); else if (sl1 > .18) c.setHSL(.045 + n * .03, .42, .26 + n2 * .1); else c.setHSL(.26 + n * .06, .50 + (f - .5) * .25, .24 + n2 * .1 + (f > .55 ? .04 : 0)); return c; };
  const g = new THREE.PlaneGeometry(SZ, SZ, SEG, SEG); g.rotateX(-Math.PI / 2); const pa = g.attributes.position, col = new Float32Array(pa.count * 3);
  for (let i = 0; i < pa.count; i++) pa.setY(i, hgt(pa.getX(i), pa.getZ(i)));
  g.computeVertexNormals(); const na = g.attributes.normal;
  for (let i = 0; i < pa.count; i++) { const y = pa.getY(i), sl = 1 - na.getY(i), n = fbm(pa.getX(i) * .2, pa.getZ(i) * .2, 3);
    const c = new THREE.Color(); if (jungle && Math.hypot(pa.getX(i), pa.getZ(i)) < flatR + 6) c.setHSL(.085, .30, .56 + n * .10); else if (jungle) c.copy(colAtJ(pa.getX(i), pa.getZ(i), y, sl)); else if (sl > .28 || y > 38) c.setHSL(.08, .06, .30 + n * .16); else if (y > 20) c.setHSL(.12, .12, .34 + n * .1); else if (Math.hypot(pa.getX(i), pa.getZ(i)) < flatR + 6) c.setHSL(.09, .28, .30 + n * .08); else c.setHSL(.25, .42, .24 + n * .12);
    col.set([c.r, c.g, c.b], i * 3); }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const GT = GTX ? { map: GTX.diff, normal: GTX.nor, rough: GTX.rough } : NAT.groundTex(); for (const t of [GT.map, GT.normal, GT.rough]) if (t) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(GTX ? 60 : 46, GTX ? 60 : 46); t.anisotropy = 16; }
  const ground = new THREE.MeshStandardMaterial({ vertexColors: !GTX || jungle, color: GTX ? (jungle ? 0xffffff : 0xe8d2b4) : 0xffffff, map: GT.map, normalMap: GT.normal, roughnessMap: GT.rough || null, normalScale: new THREE.Vector2(1.2, 1.2), roughness: 1 }); const groundM = new THREE.Mesh(g, ground); groundM.receiveShadow = true; scene.add(groundM);
  const RECTS = []; if (TR) RECTS.push([Math.floor(TR.x0 - 4), Math.ceil(TR.x1 + 4), Math.floor(TR.zc - 9), Math.ceil(TR.zc + 9), .16]);
  for (const p of pits) { const rr = Math.ceil(p.r * (p.kind === 'mound' ? 1.1 : 2.4)) + 1; RECTS.push([Math.floor(p.x) - rr, Math.floor(p.x) + rr, Math.floor(p.z) - rr, Math.floor(p.z) + rr, .1]); }
  if (RECTS.length) { const ix = g.index, keep = [];
    for (let t = 0; t < ix.count; t += 3) { let drop = false; for (const [x0, x1, z0, z1] of RECTS) { let inside = true; for (let q = 0; q < 3; q++) { const vi = ix.getX(t + q), x = pa.getX(vi), z = pa.getZ(vi); if (x < x0 - 1e-6 || x > x1 + 1e-6 || z < z0 - 1e-6 || z > z1 + 1e-6) { inside = false; break; } } if (inside) { drop = true; break; } } if (!drop) keep.push(ix.getX(t), ix.getX(t + 1), ix.getX(t + 2)); }
    g.setIndex(keep);
    for (const [X0, X1, Z0, Z1, st] of RECTS) { const nx = Math.round((X1 - X0) / st), nz = Math.round((Z1 - Z0) / st), pg = new THREE.PlaneGeometry(X1 - X0, Z1 - Z0, nx, nz); pg.rotateX(-Math.PI / 2); pg.translate((X0 + X1) / 2, 0, (Z0 + Z1) / 2);
      const pp = pg.attributes.position, puv = pg.attributes.uv, pc = new Float32Array(pp.count * 3), DD = TR ? TR.depth : 1.6;
      for (let i = 0; i < pp.count; i++) { const x = pp.getX(i), z = pp.getZ(i), th = hgt(x, z) - (hgt0 ? hgt0(x, z) : 0), n = fbm(x * 2.2, z * 2.2, 3) - .5; pp.setY(i, hgt(x, z) + n * .04 * (th < -.3 ? 1 : .4)); puv.setXY(i, (x + SZ / 2) / SZ, (-z + SZ / 2) / SZ); const inT = th < -.2, wall = th < -.05 && !inT, c = new THREE.Color(); const mud = THREE.MathUtils.clamp(-th / DD, 0, 1); const L = inT ? .5 + n * .35 - (th < -1.5 ? .12 : 0) : wall ? .72 + n * .3 : .95 + n * .25; c.setRGB(L * (1 - mud * .1), L * (1 - mud * .22), L * (1 - mud * .35)); pc.set([c.r, c.g, c.b], i * 3); }
      pg.setAttribute('color', new THREE.BufferAttribute(pc, 3)); pg.computeVertexNormals();
      const pm = ground.clone(); pm.vertexColors = true; pm.color = new THREE.Color(GTX ? 0xe8d2b4 : 0xffffff); const patch = new THREE.Mesh(pg, pm); patch.receiveShadow = true; patch.castShadow = true; scene.add(patch); } }
  const groundY = hgt;
  if (!sea && (jungle || terrain === 'mountain')) {
    const RR = rng(seed * 31 + 7), sstep = THREE.MathUtils.smoothstep, gradAt = (x, z) => { const q = 3; return Math.hypot(hgt(x + q, z) - hgt(x - q, z), hgt(x, z + q) - hgt(x, z - q)) / (2 * q); }, sl1Of = gr => 1 - 1 / Math.sqrt(1 + gr * gr);
    // họa tiết tán rừng nhìn từ trên cao (lát liền mạch): hàng nghìn tán cây xanh đậm nhạt, sáng ở phía mặt trời
    const canopyTex = () => { const S = 1024, cv = document.createElement('canvas'); cv.width = cv.height = S; const g2 = cv.getContext('2d'); g2.fillStyle = '#10200c'; g2.fillRect(0, 0, S, S); const Rn = rng(77);
      const dot = (x, y, r, h, s, l) => { g2.fillStyle = `hsl(${h},${s}%,${l}%)`; g2.beginPath(); g2.arc(x, y, r, 0, 6.2832); g2.fill(); };
      const wrap = (x, y, r, f) => { for (const dx of [-S, 0, S]) for (const dy of [-S, 0, S]) { if (x + dx + r < 0 || x + dx - r > S || y + dy + r < 0 || y + dy - r > S) continue; f(x + dx, y + dy); } };
      // tán cây: mỗi tán là một cụm lá nhỏ, màu gốc riêng, sáng phía trên-trái
      for (let i = 0; i < 1500; i++) { const cx = Rn() * S, cy = Rn() * S, R0 = 14 + Rn() * Rn() * 30, h = 82 + Rn() * 46, s = 28 + Rn() * 24, l = 10 + Rn() * 12, n = 16 + (Rn() * 22 | 0);
        wrap(cx, cy, R0 + 8, (X, Y) => { for (let k = 0; k < n; k++) { const a = Rn() * 6.2832, d = Math.sqrt(Rn()) * R0, r = 3 + Rn() * 6, lit = Math.cos(a - 3.9) * .5 + .5; dot(X + Math.cos(a) * d, Y + Math.sin(a) * d, r, h + (Rn() - .5) * 14, s + (Rn() - .5) * 10, l + lit * 9 + (Rn() - .5) * 6); } }); }
      // lá li ti và khe tối
      for (let i = 0; i < 26000; i++) { const x = Rn() * S, y = Rn() * S, r = .8 + Rn() * 2.2, dk = Rn() < .45; wrap(x, y, r, (X, Y) => dot(X, Y, r, 85 + Rn() * 45, 26 + Rn() * 24, dk ? 5 + Rn() * 7 : 20 + Rn() * 14)); }
      const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t; };
    const CT = canopyTex();
    if (jungle) { ground.onBeforeCompile = sh => { sh.uniforms.tCan = { value: CT }; sh.uniforms.uFlat = { value: flatR };
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvWP = position;');
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP;\nuniform sampler2D tCan;\nuniform float uFlat;').replace('#include <color_fragment>', '#include <color_fragment>\nvec3 cn = texture2D(tCan, vWP.xz / 120.0).rgb * 1.35; float wC = smoothstep(uFlat + 6.0, uFlat + 46.0, length(vWP.xz)) * 0.8; diffuseColor.rgb = mix(diffuseColor.rgb, cn, wC);'); ground.needsUpdate = true; }; }
    // lưới núi xa: cùng hàm độ cao, hai tầng lưới thưa dần, mờ dần vào sương
    const ringTier = (half, cell, hole, yoff) => { const N = Math.round(2 * half / cell), pos = new Float32Array((N + 1) * (N + 1) * 3), col = new Float32Array((N + 1) * (N + 1) * 3), rk = new Float32Array((N + 1) * (N + 1)), uv = new Float32Array((N + 1) * (N + 1) * 2), idx = [];
      for (let iz = 0; iz <= N; iz++) for (let ix = 0; ix <= N; ix++) { const i = iz * (N + 1) + ix, x = -half + ix * cell, z = -half + iz * cell, y = hgt(x, z); pos[i * 3] = x; pos[i * 3 + 1] = y + yoff; pos[i * 3 + 2] = z; uv[i * 2] = x / 120; uv[i * 2 + 1] = z / 120; const s1 = sl1Of(gradAt(x, z)), tn = .78 + fbm(x * .01 + 9, z * .01 + 4, 3) * .5, rock = Math.max(sstep(s1, .2, .3), sstep(y, 260, 330)), earth = sstep(s1, .13, .19) * (1 - rock); rk[i] = rock; col[i * 3] = tn * (1 + .35 * earth); col[i * 3 + 1] = tn * (1 - .32 * earth); col[i * 3 + 2] = tn * (1 - .5 * earth); }
      for (let iz = 0; iz < N; iz++) for (let ix = 0; ix < N; ix++) { const x0 = -half + ix * cell, z0 = -half + iz * cell, x1 = x0 + cell, z1 = z0 + cell; if (x0 >= -hole - 1e-6 && x1 <= hole + 1e-6 && z0 >= -hole - 1e-6 && z1 <= hole + 1e-6) continue; const a0 = iz * (N + 1) + ix, a1 = a0 + 1, a2 = a0 + N + 1, a3 = a2 + 1; idx.push(a0, a2, a1, a1, a2, a3); }
      const gg = new THREE.BufferGeometry(); gg.setAttribute('position', new THREE.BufferAttribute(pos, 3)); gg.setAttribute('color', new THREE.BufferAttribute(col, 3)); gg.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); gg.setAttribute('aRock', new THREE.BufferAttribute(rk, 1)); gg.setIndex(idx); gg.computeVertexNormals();
      const mt = new THREE.MeshStandardMaterial({ vertexColors: true, color: 0xffffff, map: CT, roughness: 1 }); mt.onBeforeCompile = sh => { sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute float aRock;\nvarying float vRock;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvRock = aRock;'); sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vRock;').replace('#include <color_fragment>', '#include <color_fragment>\nfloat lm = dot(diffuseColor.rgb, vec3(.3,.45,.25)); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(lm * 2.2) * vec3(1.0,.95,.88), vRock);'); }; const m = new THREE.Mesh(gg, mt); m.receiveShadow = false; scene.add(m); return m; };
    ringTier(260, 6.5, SZ / 2, -.12); ringTier(1300, 26, 260, -.5);
    // tán rừng: cụm lá nhấp nhô phủ kín sườn đồi núi (gần: chi tiết hơn, xa: cụm lớn)
    const blobGeo = det => { const gb = new THREE.IcosahedronGeometry(1, det), p = gb.attributes.position, cl = new Float32Array(p.count * 3), v = new THREE.Vector3(); for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).normalize(); const nn = .78 + .5 * fbm(v.x * 2.3 + 5, v.z * 2.3 + v.y * 2, 3); v.multiplyScalar(nn); v.y *= .66; p.setXYZ(i, v.x, v.y, v.z); const t = THREE.MathUtils.clamp((v.y + .6) / 1.1, 0, 1), s = .42 + .62 * t * t + (fbm(v.x * 5, v.z * 5 + v.y * 3, 2) - .5) * .25; cl[i * 3] = s; cl[i * 3 + 1] = s; cl[i * 3 + 2] = s; } gb.setAttribute('color', new THREE.BufferAttribute(cl, 3)); gb.computeVertexNormals(); return gb; };
    const forestP = (x, z, y, gr) => sstep(fbm(x * .011 + 70, z * .011 + 1, 4), .20, .34) * (1 - sstep(y, 250, 320)) * (gr < 1.5 ? 1 : 0);
    const canopy = (count, det, rmin, rmax, smin, smax, tries) => { const gb = blobGeo(det), im = new THREE.InstancedMesh(gb, new THREE.MeshStandardMaterial({ vertexColors: true, map: CT, roughness: .96, metalness: 0 }), count), m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), pp = new THREE.Vector3(), ss = new THREE.Vector3(), eu = new THREE.Euler(); let n = 0;
      for (let t = 0; t < tries && n < count; t++) { const a = RR() * 6.2832, r = rmin + Math.sqrt(RR()) * (rmax - rmin), x = Math.cos(a) * r, z = Math.sin(a) * r; if (Math.max(Math.abs(x), Math.abs(z)) < rmin * .0 + (rmin < 200 ? 118 : 0)) continue; const y = hgt(x, z), gr = gradAt(x, z); if (RR() > forestP(x, z, y, gr)) continue; const s = smin + RR() * (smax - smin);
        eu.set(0, RR() * 6.28, 0); q.setFromEuler(eu); pp.set(x, y + s * .42, z); ss.set(s * (1 + RR() * .3), s * (.85 + RR() * .4), s * (1 + RR() * .3)); im.setMatrixAt(n, m4.compose(pp, q, ss)); const gg2 = .95 + RR() * .55; im.setColorAt(n++, new THREE.Color(gg2 * (.85 + RR() * .35), gg2 * 1.05, gg2 * (.8 + RR() * .3))); }
      im.count = n; im.frustumCulled = true; scene.add(im); return im; };
    
    // đá vách / tảng lớn trên sườn dốc
    { const rg = new THREE.IcosahedronGeometry(1, 2), p = rg.attributes.position, v = new THREE.Vector3(); for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).normalize(); const nn = .7 + .6 * fbm(v.x * 2 + 9, v.z * 2 + v.y * 3, 4); v.multiplyScalar(nn); v.y *= .8; p.setXYZ(i, v.x, v.y, v.z); } rg.computeVertexNormals();
      const im = new THREE.InstancedMesh(rg, new THREE.MeshStandardMaterial({ color: 0x7d776c, roughness: 1, flatShading: true }), 450), m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), pp = new THREE.Vector3(), ss = new THREE.Vector3(), eu = new THREE.Euler(); let n = 0;
      for (let t = 0; t < 12000 && n < 450; t++) { const a = RR() * 6.2832, r = 90 + RR() * 700, x = Math.cos(a) * r, z = Math.sin(a) * r, gr = gradAt(x, z); if (gr < .75 && RR() > .02) continue; const y = hgt(x, z), s = .9 + RR() * RR() * (r > 200 ? 7 : 3.2); eu.set((RR() - .5) * .5, RR() * 6.28, (RR() - .5) * .5); q.setFromEuler(eu); pp.set(x, y - s * .22, z); ss.set(s * (1 + RR() * .6), s * (.55 + RR() * .35), s * (1 + RR() * .6)); im.setMatrixAt(n, m4.compose(pp, q, ss)); const c = new THREE.Color().setHSL(.08 + RR() * .03, .08 + RR() * .08, .24 + RR() * .12); im.setColorAt(n++, c); }
      im.count = n; scene.add(im); }
    // sương: núi xa nhạt dần, màu xanh lam nhẹ
    if (scene.fog && tod !== 'night') { scene.fog.near = 55; scene.fog.far = Math.max(scene.fog.far, 820); if (tod === 'day') scene.fog.color.set(0xb4c5cf); }
  }

  let ocean = null; if (sea) { ocean = makeOcean(scene, { size: 1800, y: 0, wave: .6 }); upd.push((d, T) => ocean.update(d, T)); groundM.visible = false; }

  // ---- nước
  let water = null;
  /* mặt nước thật: bản đồ pháp tuyến gợn sóng (tự sinh, lặp lại) trôi theo dòng chảy, phản chiếu trời ở góc xiên, lòng sông sâu màu sẫm xanh nâu */
  const rip = (() => { const N = 256, d = new Uint8Array(N * N * 4), ht = (x, y) => { let h = 0; for (const [fx, fy, a, ph] of [[1, 0, 1, 0], [2, 1, .6, 1.3], [3, -2, .45, 2.1], [5, 3, .3, .7], [7, -5, .22, 4.2], [11, 6, .14, 2.9], [13, -9, .1, 5.1]]) h += a * Math.sin(6.2832 * (fx * x + fy * y) / N + ph); return h; };
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const dx = ht(x + 1, y) - ht(x - 1, y), dy = ht(x, y + 1) - ht(x, y - 1), nx = -dx * 1.6, ny = -dy * 1.6, l = Math.hypot(nx, ny, 1), i = (y * N + x) * 4; d[i] = (nx / l * .5 + .5) * 255; d[i + 1] = (ny / l * .5 + .5) * 255; d[i + 2] = (1 / l * .5 + .5) * 255; d[i + 3] = 255; }
    const t = new THREE.DataTexture(d, N, N, THREE.RGBAFormat); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(SZ / 6, SZ / 6); t.needsUpdate = true; return t; })();
  if (river) { water = new THREE.Mesh(new THREE.PlaneGeometry(SZ, SZ, 120, 120), new THREE.MeshStandardMaterial({ color: riverDeep ? 0x122a24 : 0x4a5f50, roughness: riverDeep ? .14 : .22, metalness: .05, normalMap: rip, normalScale: new THREE.Vector2(riverDeep ? .55 : .35, riverDeep ? .55 : .35), envMapIntensity: /rain|storm|fog|overcast|snow/.test(weather) ? .35 : .65 })); water.rotation.x = -Math.PI / 2; water.position.y = WY; scene.add(water);
    upd.push((dt_, T) => { rip.offset.set(-T * (riverDeep ? .09 : .04), T * .012); });
    const wp = water.geometry.attributes.position, base = Float32Array.from(wp.array); upd.push((dt_, T) => { for (let i = 0; i < wp.count; i++) wp.setZ(i, riverDeep ? Math.sin(base[i * 3] * .45 - T * 2.4) * .07 + Math.sin(base[i * 3] * 1.3 + base[i * 3 + 1] * .7 - T * 3.1) * .035 : Math.sin(base[i * 3] * .6 + T * 1.6) * .03 + Math.cos(base[i * 3 + 1] * .8 + T * 1.2) * .03);   /* sông sâu: sóng chạy theo dòng chảy */ wp.needsUpdate = true; water.geometry.computeVertexNormals(); }); }

  // ---- cỏ (đung đưa theo gió), cây, đá
  // cỏ thật: lá thon cong, mỗi bụi 5-9 lá, cao thấp khác nhau, màu từ gốc tối tới ngọn vàng khô, rải theo cụm đất và rừng
  const blade = (() => { const pos = [], col = [], nor = []; const H = 1, S = 6; for (let k = 0; k <= S; k++) { const u = k / S, w = .5 * Math.pow(1 - u, .7) * (u < .08 ? .6 + u * 5 : 1) * .036, bend = .55 * u * u; pos.push(-w, u * H, bend * .22, w, u * H, bend * .22); const c = [.045 + u * .34, .075 + u * .30, .02 + u * .07]; col.push(...c, ...c); }
    const idx = []; for (let k = 0; k < S; k++) { const a0 = k * 2; idx.push(a0, a0 + 1, a0 + 2, a0 + 1, a0 + 3, a0 + 2); } const g2 = new THREE.BufferGeometry(); g2.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g2.setAttribute('color', new THREE.Float32BufferAttribute(col, 3)); g2.setIndex(idx); g2.computeVertexNormals(); return g2; })();
  const NG = 150000, grass = new THREE.InstancedMesh(blade, new THREE.MeshStandardMaterial({ vertexColors: true, side: THREE.DoubleSide, roughness: .9 }), NG); const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), s = new THREE.Vector3(), p = new THREE.Vector3(), cc = new THREE.Color(); let ng = 0;
  const wind = { value: 0 }; grass.material.onBeforeCompile = sh => { sh.uniforms.uW = wind; sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nuniform float uW;').replace('#include <begin_vertex>', '#include <begin_vertex>\nfloat hh = position.y; transformed.x += sin(uW * 1.6 + instanceMatrix[3].x * .5 + instanceMatrix[3].z * .35) * .12 * hh * hh; transformed.z += cos(uW * 1.3 + instanceMatrix[3].z * .45) * .07 * hh * hh;'); };
  const grassDen = (x, z) => { const d = Math.hypot(x, z), g = fbm(x * .05 + seed * 2.3, z * .05 + 11, 3), patch = fbm(x * .22 + 5, z * .22 + 9, 2); let den = .35 + (g - .4) * 1.4; if (d < flatR * .45) den *= .55; return Math.max(.04, Math.min(1, den * (.55 + patch * .9))); };
  const GR = jungle ? 85 : 75;   /* cỏ phủ cả mép rừng phía sau, không chỉ quanh chỗ người diễn */ for (let i = 0; i < NG * 6 && ng < NG - 9; i++) { const cx = (R() - .5) * 2 * GR, cz = (R() - .5) * 2 * GR, y0 = hgt(cx, cz); if (y0 < -.1 || (river && y0 < .05) || sea) continue; if (R() > grassDen(cx, cz)) continue; if (trench && Math.abs(cz - (trench.zc ?? -6)) < 3 && cx > (trench.x0 ?? -22) - 3 && cx < (trench.x1 ?? 22) + 3 && hgt(cx, cz) < .05) continue;
    const nb = 5 + ((R() * 5) | 0), tone = fbm(cx * .3 + 2, cz * .3, 2), hMul = .6 + fbm(cx * .09, cz * .09 + 4, 2) * 1.0; for (let k = 0; k < nb && ng < NG; k++) { const x = cx + (R() - .5) * .22, z = cz + (R() - .5) * .22, y = hgt(x, z); p.set(x, y - .01, z); e.set((R() - .5) * .35, R() * 6.28, (R() - .5) * .5); q.setFromEuler(e); const hh = (.14 + R() * .30) * hMul * (Math.abs(x) < 6 && Math.abs(z) < 3.5 ? .4 : 1), ww = .75 + R() * .6;   /* cỏ thấp ở chỗ người diễn: người nằm/quỳ không bị cỏ che mất */ s.set(ww, hh, ww); grass.setMatrixAt(ng, m4.compose(p, q, s)); cc.setHSL(.15 + tone * .05 - R() * .03, .30 + R() * .25, .55 + R() * .25 - tone * .1); grass.setColorAt(ng++, cc); } }
  grass.count = indoor ? 0 : ng;   /* trong nhà: không mọc cỏ xuyên sàn */ grass.receiveShadow = true; scene.add(grass); upd.push((d, T) => { wind.value = T; });
  const canopyBounds = [];
  const NT = terrain === 'plain' ? 260 : jungle ? 1900 : 1500;
  // rừng theo từng cụm (nhiễu), thưa dần vào khu giao tranh, có cây lẻ và bụi rải khắp nơi
  const grove = (x, z) => { const g = fbm(x * .028 + seed * 3.1, z * .028 + 7), core = Math.abs(x) < 17 && z > -32 && z < 9; let pr = Math.min(1, Math.max(.05, (g - .40) * 4.2)); const dd = Math.hypot(x, z); if (core) pr = Math.abs(x) < 12 && z > -16 && z < 16 ? 0 : Math.min(pr, .035);   /* không cây nào mọc giữa máy quay và người diễn */ else if (terrain !== 'plain') { pr = dd < 30 ? Math.min(pr, .08) : dd < 48 ? Math.max(pr * .6, .32) : Math.max(pr, jungle ? .88 : .6); } else if (dd < flatR + 6) pr *= .35; return pr; };
  const pick = () => { for (let t = 0; t < 40; t++) { const x = (R() * 2 - 1) * 124, z = (R() * 2 - 1) * 124; if (Math.hypot(x, z) < 8) continue; if (R() < grove(x, z)) return [x, z]; } return null; };
  if (world && fixMats) { const names = jungle ? [['W_palm', 3], ['W_tree_broad_0', 1], ['W_tree_broad_1', 1], ['W_bamboo', 2], ['W_tree_pine_0', 1]] : terrain === 'mountain' ? [['W_tree_pine_0', 3], ['W_tree_pine_1', 3], ['W_tree_pine_2', 3], ['W_tree_broad_0', 1]] : [['W_tree_broad_0', 2], ['W_tree_broad_1', 2], ['W_tree_broad_2', 2], ['W_tree_pine_0', 1], ['W_tree_pine_1', 1]]; const tot = names.reduce((a2, b2) => a2 + b2[1], 0);
    for (const [nm, w] of names) { const src = world.scene.getObjectByName(nm); if (!src) continue; const per = Math.max(3, Math.round(NT * w / tot)), spots = []; for (let i = 0; i < per * 14 && spots.length < per; i++) { const pk = pick(); if (!pk) continue; const x = pk[0], z = pk[1], y = hgt(x, z); if (y < (river ? .15 : -60) || y > (jungle ? 170 : 95) || (!jungle && y > 55 && R() < (y - 55) / 40) || (river && Math.abs(z - (Math.sin(x * .05) * 6 + riverZ)) < RH + 3)) continue; const bush = R() < .22; spots.push([x, y, z, bush ? .28 + R() * .3 : .55 + R() * 1.0, R() * 6.28, .85 + R() * .3, .9 + R() * .2, (R() - .5) * .1, (R() - .5) * .1, R(), R()]); }
      src.updateMatrixWorld(true); const clone = src.clone(true); fixMats(clone); clone.updateMatrixWorld(true);
      if (aerialCamera) {
        const bounds = new THREE.Box3().setFromObject(clone), size = bounds.getSize(new THREE.Vector3());
        for (const sp of spots) canopyBounds.push({x:sp[0], z:sp[2], r:Math.hypot(size.x,size.z)*.55*sp[3]*sp[6], top:sp[1]+bounds.max.y*sp[3]*sp[5]+.4});
      }
      clone.traverse(ch => { if (!ch.isMesh) return; const im = new THREE.InstancedMesh(ch.geometry, ch.material, spots.length), local = ch.matrixWorld.clone(), mn = (Array.isArray(ch.material) ? ch.material[0] : ch.material).name || '', leaf = /foliage|leaf|leaves|needle|palm|bamboo/i.test(mn);
        // mỗi cây một khác: cao/thấp, tán rộng/hẹp, hơi nghiêng; lá đậm nhạt và ngả vàng khác nhau, thân sẫm màu (không trắng bệch)
        spots.forEach((sp, k) => { e.set(sp[7], sp[4], sp[8]); q.setFromEuler(e); p.set(sp[0], sp[1] - .05, sp[2]); s.set(sp[3] * sp[6], sp[3] * sp[5], sp[3] * sp[6] * (.92 + sp[10] * .16)); im.setMatrixAt(k, m4.compose(p, q, s).multiply(local));
          const a = sp[9], b = sp[10]; im.setColorAt(k, leaf ? new THREE.Color(.5 + a * .3 + (b > .85 ? .25 : 0), .62 + a * .3, .32 + b * .22) : new THREE.Color(.3 + a * .1, .24 + a * .07, .18 + a * .05)); });   /* nhân với màu gốc của lá/thân */ im.castShadow = true; im.receiveShadow = true; scene.add(im); }); } }
  /* tầng thấp của rừng: dương xỉ, bụi cây (mô hình thật trong world.glb) mọc dưới tán và ở mép rừng, không mọc giữa chỗ người diễn và máy quay */
  if (world && fixMats && !sea && !indoor) { const under = [['W_fern', jungle ? 900 : 620, .55, 1.15], ['W_bush', jungle ? 420 : 300, .5, 1.05]];
    for (const [nm, N, s0, s1] of under) { const src = world.scene.getObjectByName(nm); if (!src) continue; const spots = [];
      for (let i = 0; i < N * 10 && spots.length < N; i++) { let x, z; if (R() < .6) { const pk = pick(); if (!pk) continue; x = pk[0] + (R() - .5) * 9; z = pk[1] + (R() - .5) * 9; } else { const a = R() * 6.283, d = 14 + Math.pow(R(), 1.6) * 70; x = Math.cos(a) * d; z = Math.sin(a) * d; }
        if (Math.abs(x) < 13 && z > -18 && z < 17) continue; const y = hgt(x, z); if (y < (river ? .15 : -.3) || y > 95) continue; if (river && Math.abs(z - (Math.sin(x * .05) * 6 + riverZ)) < RH + 2.5) continue;
        if (TR && Math.abs(z - zcAt(x)) < 4 && x > TR.x0 - 4 && x < TR.x1 + 4) continue; for (const [cx, cz, r] of CR) if (Math.hypot(x - cx, z - cz) < r + .8) { x = null; break; } if (x == null) continue;
        spots.push([x, y, z, s0 + R() * (s1 - s0), R() * 6.28, R(), R()]); }
      src.updateMatrixWorld(true); const clone = src.clone(true); fixMats(clone); clone.updateMatrixWorld(true);
      clone.traverse(ch => { if (!ch.isMesh || !spots.length) return; const im = new THREE.InstancedMesh(ch.geometry, ch.material, spots.length), local = ch.matrixWorld.clone();
        spots.forEach((sp, k) => { e.set((sp[5] - .5) * .12, sp[4], (sp[6] - .5) * .12); q.setFromEuler(e); p.set(sp[0], sp[1] - .04, sp[2]); s.set(sp[3], sp[3] * (.85 + sp[6] * .3), sp[3]); im.setMatrixAt(k, m4.compose(p, q, s).multiply(local));
          im.setColorAt(k, new THREE.Color(.62 + sp[5] * .3 + (sp[6] > .82 ? .22 : 0), .7 + sp[5] * .25, .45 + sp[6] * .2)); });   /* xanh đậm nhạt khác nhau, vài bụi ngả vàng úa */
        im.castShadow = true; im.receiveShadow = true; scene.add(im); }); } }
  else { const kinds = jungle ? [['palm', 4], ['broad', 4], ['pine', 1]] : terrain === 'mountain' ? [['pine', 6], ['broad', 2]] : [['broad', 3], ['pine', 3]];
  const mats = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .92, side: THREE.DoubleSide });
  for (const [kind, w] of kinds) { const V = 3, per = Math.round(NT * w / kinds.reduce((a2, b2) => a2 + b2[1], 0) / V); for (let vv = 0; vv < V; vv++) { const geo = kind === 'palm' ? NAT.palm(seed * 7 + vv) : kind === 'pine' ? NAT.pine(seed * 5 + vv) : NAT.broadleaf(seed * 3 + vv, jungle ? [.27, .36, .11] : [.22 + vv * .02, .30, .14]);
      const im = new THREE.InstancedMesh(geo, mats, per); let n = 0;
      for (let i = 0; i < per * 12 && n < per; i++) { const pk = pick(); if (!pk) continue; const x = pk[0], z = pk[1], y = hgt(x, z); if (y < (river ? .15 : -60) || y > (jungle ? 170 : 95) || (!jungle && y > 55 && R() < (y - 55) / 40) || (river && Math.abs(z - (Math.sin(x * .05) * 6 + riverZ)) < RH + 3)) continue; const sc = R() < .2 ? .25 + R() * .3 : .75 + R() * .9;
        e.set((R() - .5) * .08, R() * 6.28, (R() - .5) * .08); q.setFromEuler(e); p.set(x, y - .05, z); s.set(sc, sc * (.9 + R() * .3), sc); im.setMatrixAt(n, m4.compose(p, q, s)); im.setColorAt(n++, new THREE.Color().setHSL(0, 0, .85 + R() * .3)); }
      im.count = n; im.castShadow = true; im.receiveShadow = true; scene.add(im); } } }
  { const NR = 150, CAP = Math.ceil(NR / 4); for (let vv = 0; vv < 4; vv++) { const im = new THREE.InstancedMesh(NAT.rock(seed + vv * 17), new THREE.MeshStandardMaterial({ vertexColors: true, color: 0x8d867d, roughness: 1 }), CAP); let n = 0;
      for (let i = 0; i < NR * 3 && n < CAP; i++) { const a = R() * 6.283, d = 11 + R() * 100, x = Math.cos(a) * d, z = Math.sin(a) * d, y = hgt(x, z); if (river && y < 0) continue; const sc = .12 + Math.pow(R(), 3) * 1.3; e.set(0, R() * 6.28, 0); q.setFromEuler(e); p.set(x, y + sc * .05, z); s.set(sc, sc * (.7 + R() * .5), sc); im.setMatrixAt(n++, m4.compose(p, q, s)); }
      im.count = n; im.instanceMatrix.needsUpdate = true; im.castShadow = im.receiveShadow = true; scene.add(im); } }

  // ---- mưa: các vệt rơi quanh camera
  let rain = null;
  if ((weather === 'rain' || weather === 'storm') && !indoor) {   /* trong nhà không có mưa rơi */ const N = 5000, pos = new Float32Array(N * 6), vel = new Float32Array(N), box = [34, 22, 34];
    for (let i = 0; i < N; i++) { pos[i * 6] = (R() - .5) * box[0]; pos[i * 6 + 1] = R() * box[1]; pos[i * 6 + 2] = (R() - .5) * box[2]; vel[i] = 17 + R() * 8; }
    const rg = new THREE.BufferGeometry(); rg.setAttribute('position', new THREE.BufferAttribute(pos, 3)); rain = new THREE.LineSegments(rg, new THREE.LineBasicMaterial({ color: 0xb8c8e0, transparent: true, opacity: .32, fog: true })); rain.frustumCulled = false; scene.add(rain);
    scene.fog.far *= .55; hemi.intensity *= .8; sun.intensity *= .45;
    upd.push((d, T, cam) => { const a = rg.attributes.position.array; for (let i = 0; i < N; i++) { const b = i * 6; a[b + 1] -= vel[i] * d; a[b] -= 2.2 * d; if (a[b + 1] < 0) { a[b] = (R() - .5) * box[0]; a[b + 1] = box[1]; a[b + 2] = (R() - .5) * box[2]; } a[b + 3] = a[b] + .07; a[b + 4] = a[b + 1] + .55; a[b + 5] = a[b + 2]; } rg.attributes.position.needsUpdate = true; rain.position.set(cam.position.x, 0, cam.position.z); }); }
  /* thời tiết riêng của từng cảnh (không còn một kiểu cho cả video) */
  if (!indoor && weather === 'storm') {   /* giông: tối hơn mưa, chớp loé sáng cả trời từng đợt */
    sun.intensity *= .55; hemi.intensity *= .8; scene.fog.far *= .8; const h0 = hemi.intensity, b0 = scene.backgroundIntensity ?? 1, fl = new THREE.DirectionalLight(0xd8e2ff, 0); fl.position.set(-20, 60, -40); scene.add(fl); let nx = 1.5 + R() * 2, on = 0;
    upd.push((d, T) => { if (T > nx && on <= 0) { on = .28; nx = T + 3 + R() * 5; } if (on > 0) { on -= d; const k = (on > .2 || (on > .06 && on < .12)) ? 1 : .15; fl.intensity = 5 * k; hemi.intensity = h0 * (1 + 3 * k); scene.backgroundIntensity = b0 * (1 + 1.6 * k); } else { fl.intensity = 0; hemi.intensity = h0; scene.backgroundIntensity = b0; } }); }
  if (!indoor && weather === 'fog') { scene.fog.color.set(tod === 'night' ? 0x2a3038 : 0xaeb4b8); scene.fog.near = 3; scene.fog.far = Math.min(scene.fog.far, 46); sun.intensity *= .45; hemi.intensity *= 1.1; if (scene.background && scene.background.isTexture) scene.backgroundIntensity = (scene.backgroundIntensity ?? 1) * .55; }
  if (!indoor && weather === 'dust') { scene.fog.color.set(0xa48a66); scene.fog.near = 4; scene.fog.far = Math.min(scene.fog.far, 70); sun.color.lerp(new THREE.Color(0xffc890), .5); sun.intensity *= .7; }
  if (!indoor && weather === 'overcast') { sun.intensity *= .5; scene.fog.far *= .8; }
  if (!indoor && weather === 'snow') { const N = 4000, pos = new Float32Array(N * 3), box = [36, 20, 36], ph = new Float32Array(N); for (let i = 0; i < N; i++) { pos[i * 3] = (R() - .5) * box[0]; pos[i * 3 + 1] = R() * box[1]; pos[i * 3 + 2] = (R() - .5) * box[2]; ph[i] = R() * 6.28; }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); const sn = new THREE.Points(g, new THREE.PointsMaterial({ color: 0xf4f6fa, size: .07, transparent: true, opacity: .9, fog: true })); sn.frustumCulled = false; scene.add(sn);
    scene.fog.color.set(0xc8cdd2); scene.fog.far *= .6; sun.intensity *= .5;
    upd.push((d, T, cam) => { const a = g.attributes.position.array; for (let i = 0; i < N; i++) { const b = i * 3; a[b + 1] -= (1.1 + (i % 7) * .08) * d; a[b] += Math.sin(T * .8 + ph[i]) * .35 * d; if (a[b + 1] < 0) { a[b] = (R() - .5) * box[0]; a[b + 1] = box[1]; a[b + 2] = (R() - .5) * box[2]; } } g.attributes.position.needsUpdate = true; if (cam) sn.position.set(cam.position.x, 0, cam.position.z); }); }
  return { sun, hemi, groundY, hgt, pits, ocean, sea, canopyBounds, craters: CR, riverZ: river ? riverZ : null, riverHalf: RH, waterY: WY, riverDeep: !!(river && riverDeep), riverAt: river ? (x => Math.sin(x * .05) * 6 + riverZ) : null, trench: TR ? { ...TR, zcAt } : null, update: (d, T, cam) => upd.forEach(f => f(d, T, cam)), flatR };
}
