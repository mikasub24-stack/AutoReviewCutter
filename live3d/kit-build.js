// Dựng bộ trang phục chi tiết theo thời kỳ (kit-spec.js) lên người lính: mũ, giáp/áo, váy giáp, giáp ống chân,
// quai dép, khiên, giáo/sarissa/lao/cung, bao tên, kiếm đeo hông. Tất cả dựng bằng code theo số đo của xương,
// đúng loại, chất liệu, màu và kích thước Muse gửi; không có mục nào thì không dựng thay bằng khối trơn.
import * as THREE from 'three';

// Vải nhuộm thời cổ (thuốc nhuộm cây, ốc, đất): màu trầm, không rực như vải công nghiệp; giữ sắc nhưng hạ độ bão hoà.
const CLOTH = /^(wool|linen|felt|cotton|silk|hemp)$/;
export function dye(c) { const k = new THREE.Color(c), h = {}; k.getHSL(h, THREE.SRGBColorSpace); const s = h.s > .08 ? .08 + (h.s - .08) * .3 : h.s; return k.setHSL(h.h, s, Math.min(.82, h.l * .96 + .03), THREE.SRGBColorSpace); }
// Màu da thật của thân người mẫu: màu vật liệu human.body nhân màu trung bình của ảnh da (đọc một lần qua canvas nhỏ).
const skinCache = new Map();
function bodySkin(model, skinHex) {
  let mt = null; model.traverse(o => { if (!mt && o.isMesh && o.name === 'base') for (const q of [].concat(o.material)) if (/human\.body/i.test(q.name || '')) mt = q; });
  const fallback = new THREE.Color(skinHex).lerp(new THREE.Color('#e8c0a0'), .35); if (!mt) return fallback;
  const img = mt.map?.image; let avg = skinCache.get(img);
  if (img && avg === undefined) { avg = null; try { const c = document.createElement('canvas'); c.width = c.height = 16; const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0, 16, 16);
    const d = x.getImageData(0, 0, 16, 16).data; let r = 0, g = 0, b = 0, n = 0; for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200) { r += d[i]; g += d[i + 1]; b += d[i + 2]; n++; }
    if (n) avg = new THREE.Color().setRGB(r / n / 255, g / n / 255, b / n / 255, THREE.SRGBColorSpace); } catch { avg = null; } skinCache.set(img, avg); }
  return avg ? mt.color.clone().multiply(avg) : mt.color.clone().multiply(fallback);
}
const MAT_LOOK = { bronze: { r: .42, m: .35 }, iron: { r: .5, m: .3 }, linen: { r: .9, m: 0 }, felt: { r: .97, m: 0 }, wool: { r: .95, m: 0 }, leather: { r: .78, m: 0 },
  wicker: { r: .9, m: 0 }, wood: { r: .8, m: 0 }, hide: { r: .85, m: 0 }, cornel: { r: .7, m: 0 }, horn: { r: .6, m: 0 }, none: { r: .9, m: 0 } };
const texCache = new Map();
function canvasTex(key, w, h, draw) {
  if (texCache.has(key)) return texCache.get(key);
  if (typeof document === 'undefined') return null;
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; texCache.set(key, t); return t;
}
// mây đan: nan dọc dày, lạt ngang đan so le (khiên spara của Ba Tư)
const wickerTex = () => canvasTex('wicker', 128, 256, (g, w, h) => {
  g.fillStyle = '#b89a62'; g.fillRect(0, 0, w, h);
  for (let x = 0; x < w; x += 8) { g.fillStyle = x % 16 ? '#a98a52' : '#c4a870'; g.fillRect(x, 0, 6, h); }
  for (let y = 0; y < h; y += 12) for (let x = 0; x < w; x += 16) { g.fillStyle = 'rgba(70,50,25,.55)'; g.fillRect(x + ((y / 12) % 2 ? 8 : 0), y, 8, 5); }
  g.fillStyle = 'rgba(60,40,20,.6)'; for (const y of [h * .12, h * .5, h * .88]) g.fillRect(0, y, w, 4);
});
// vảy giáp: hàng vảy chồng nhau
const scaleTex = () => canvasTex('scale', 128, 128, (g, w, h) => {
  g.fillStyle = '#6a6a66'; g.fillRect(0, 0, w, h);
  for (let r = 0, y = 0; y < h + 16; y += 12, r++) for (let x = (r % 2) * 8; x < w + 16; x += 16) { const gr = g.createRadialGradient(x, y, 1, x, y + 4, 10); gr.addColorStop(0, '#ffffff'); gr.addColorStop(1, '#5a5a56'); g.fillStyle = gr; g.beginPath(); g.ellipse(x, y + 4, 7.5, 9, 0, 0, Math.PI); g.fill(); g.strokeStyle = 'rgba(30,30,30,.6)'; g.stroke(); }
});
// vải lanh ép lớp: thớ vải nhạt và đường khâu
const linenTex = () => canvasTex('linen', 128, 128, (g, w, h) => {
  g.fillStyle = '#e8e2d2'; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 900; i++) { g.fillStyle = `rgba(120,110,90,${Math.random() * .12})`; g.fillRect(Math.random() * w, Math.random() * h, 1 + Math.random() * 3, 1); }
  g.strokeStyle = 'rgba(90,80,60,.35)'; g.setLineDash([3, 3]); for (const y of [10, 64, 118]) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }
});

// váy/vạt áo: hình nón loe, nếp gấp sâu dần xuống gấu, gấu hơi gợn (không phải ống trụ trơn)
function skirtGeo(r0, r1, len, folds) {
  const g = new THREE.CylinderGeometry(r0, r1, len, 64, 8, true), p = g.attributes.position, v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const t = (len / 2 - v.y) / len, a = Math.atan2(v.z, v.x), k = 1 + (.03 + .09 * t) * Math.sin(a * folds) + .02 * t * Math.sin(a * folds * 2.3 + 1);
    v.x *= k; v.z *= k; v.y += t * t * .025 * Math.sin(a * 3 + .5); p.setXYZ(i, v.x, v.y, v.z); }
  g.computeVertexNormals(); return g;
}

export function buildKit(m, kit, R, skinHex) {
  const P = kit.parts, out = [];
  const bone = re => { let b = null; m.traverse(o => { if (!b && o.isBone && re.test(o.name)) b = o; }); return b; };
  m.updateMatrixWorld(true); const inv = new THREE.Matrix4().copy(m.matrixWorld).invert();
  const wpos = b => new THREE.Vector3().setFromMatrixPosition(new THREE.Matrix4().multiplyMatrices(inv, b.matrixWorld));
  const put = (b, obj, p, q = new THREE.Quaternion()) => { if (!b) return; const bm = new THREE.Matrix4().multiplyMatrices(inv, b.matrixWorld), want = new THREE.Matrix4().compose(p, q, new THREE.Vector3(1, 1, 1));
    new THREE.Matrix4().multiplyMatrices(bm.clone().invert(), want).decompose(obj.position, obj.quaternion, obj.scale); obj.traverse(o => { if (o.isMesh) { o.castShadow = true; o.frustumCulled = false; } }); b.add(obj); out.push(obj); };
  const wrap = (o) => { const g = new THREE.Group(); g.add(o); return g; };   /* put() đặt lại scale của vật gắn vào xương: bọc vào nhóm để giữ hình dạng đã co giãn */
  const along = (a, b) => new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
  const jit = (c, l = .05) => new THREE.Color(c).offsetHSL((R() - .5) * .02, 0, (R() - .5) * l);
  const mat = (col, material, extra = {}) => { const L = MAT_LOOK[material] || MAT_LOOK.linen; return new THREE.MeshStandardMaterial({ color: CLOTH.test(material || 'linen') ? dye(jit(col)) : jit(col), roughness: L.r, metalness: L.m, side: THREE.DoubleSide, ...extra }); };
  const B = { hips: bone(/Hips$/), sp1: bone(/Spine1$/), sp2: bone(/Spine2$/), neck: bone(/Neck$/), head: bone(/Head$/), top: bone(/HeadTop_End$/), la: bone(/LeftArm$/), ra: bone(/RightArm$/),
    lf: bone(/LeftForeArm$/), lh: bone(/LeftHand$/), rh: bone(/RightHand$/), ll: bone(/LeftLeg$/), rl: bone(/RightLeg$/), lft: bone(/LeftFoot$/), rft: bone(/RightFoot$/), lul: bone(/LeftUpLeg$/), rul: bone(/RightUpLeg$/) };
  const W = {}; for (const [k, b] of Object.entries(B)) if (b) W[k] = wpos(b);
  if (!W.hips || !W.neck || !W.head) return out;
  const shW = W.la && W.ra ? W.la.distanceTo(W.ra) : .3, fwd = new THREE.Vector3(0, 0, 1);

  // ---- mũ
  const hd = P.head; let hideHair = false;
  if (hd.type !== 'bare') {
    hideHair = true; const top = W.top || W.head.clone().add(new THREE.Vector3(0, .2, 0)), c = W.head.clone().lerp(top, .55).add(new THREE.Vector3(0, 0, .012)), r = Math.max(.1, Math.min(.14, top.distanceTo(W.head) * .55)) + (hd.material === 'felt' || hd.material === 'linen' ? .012 : .008);
    const g = new THREE.Group(), M = hd.material === 'bronze' ? mat(hd.color, 'bronze', { map: null }) : mat(hd.color, hd.material);
    const cap = (frac = .56) => { const s = new THREE.Mesh(new THREE.SphereGeometry(r, 28, 14, 0, Math.PI * 2, 0, Math.PI * frac), M); return s; };
    if (hd.type === 'tiara') {   // mũ phớt mềm Ba Tư: chỏm tròn, hai dải che má và dải che gáy
      const dome = cap(.6); dome.scale.set(1, 1.18, 1.05); const fold = new THREE.Mesh(new THREE.TorusGeometry(r * 1.0, .014, 6, 28), M); fold.rotation.x = Math.PI / 2; fold.position.y = r * .02; g.add(dome, fold);
      const flap = (w, h) => { const sh = new THREE.Shape(); sh.moveTo(-w / 2, 0); sh.lineTo(w / 2, 0); sh.quadraticCurveTo(w * .45, -h * .8, 0, -h); sh.quadraticCurveTo(-w * .45, -h * .8, -w / 2, 0); return new THREE.ShapeGeometry(sh, 8); };
      for (const sx of [-1, 1]) { const f = new THREE.Mesh(flap(r * .7, r * 1.55), M); f.position.set(sx * r * .97, r * .05, -r * .05); f.rotation.y = sx * Math.PI / 2; g.add(f); }   /* dải che má, buộc dưới cằm */
      const nk = new THREE.Mesh(flap(r * 1.3, r * 1.1), M); nk.position.set(0, r * .05, -r * .97); nk.rotation.y = Math.PI; g.add(nk);
    } else {
      const dome = cap(hd.type === 'pilos' || hd.type === 'conical' ? .5 : .58); g.add(dome);
      if (hd.type === 'conical' || hd.type === 'pilos') { const h = hd.type === 'pilos' ? r * 1.2 : r * 1.5, cone = new THREE.Mesh(new THREE.ConeGeometry(r * 1.005, h, 24, 1, true), M); cone.position.y = h / 2; g.add(cone); }
      if (hd.type === 'phrygian') { const tip = new THREE.Mesh(new THREE.ConeGeometry(r * .6, r * 1.1, 18), M); tip.position.set(0, r * 1.05, r * .35); tip.rotation.x = .95; g.add(tip); }
      if (hd.type === 'boeotian') { const brim = new THREE.Mesh(new THREE.CylinderGeometry(r * 1.55, r * 1.7, .012, 28, 1, true), M); brim.position.y = -r * .05; const fold = new THREE.Mesh(new THREE.TorusGeometry(r * 1.62, .01, 6, 32), M); fold.rotation.x = Math.PI / 2; fold.position.y = -r * .1; g.add(brim, fold); }
      if (['attic', 'phrygian', 'corinthian'].includes(hd.type)) {   // vành trán, má che hai bên, che gáy
        const brow = new THREE.Mesh(new THREE.TorusGeometry(r * .99, .011, 6, 28, Math.PI * .9), M); brow.rotation.set(Math.PI / 2, 0, Math.PI * .05); brow.position.y = r * .08; g.add(brow);
        for (const sx of [-1, 1]) { const ch = new THREE.Mesh(new THREE.SphereGeometry(r * 1.02, 10, 8, sx > 0 ? -.15 : Math.PI - .75, .9, Math.PI * .5, Math.PI * (hd.type === 'corinthian' ? .32 : .24)), M); g.add(ch); }
        const nk = new THREE.Mesh(new THREE.SphereGeometry(r * 1.04, 16, 6, Math.PI * .7, Math.PI * .6, Math.PI * .45, Math.PI * .22), M); g.add(nk);
        if (hd.type === 'corinthian') { const nose = new THREE.Mesh(new THREE.BoxGeometry(.018, r * .7, .012), M); nose.position.set(0, -r * .22, r * .99); g.add(nose); }
      }
      if (hd.crest) {   // mào lông ngựa trên đế, chạy dọc từ trán ra gáy
        const cm = new THREE.MeshStandardMaterial({ color: jit(hd.crest), roughness: 1 }), ridge = new THREE.Mesh(new THREE.TorusGeometry(r * 1.05, .02, 6, 22, Math.PI), cm); ridge.rotation.y = Math.PI / 2; ridge.scale.set(1, 1.15, 1);
        const hair = new THREE.Mesh(new THREE.CylinderGeometry(r * 1.32, r * 1.32, .022, 26, 1, false, 0, Math.PI), cm); hair.rotation.set(0, Math.PI / 2, Math.PI / 2); hair.position.y = r * .25; g.add(ridge, hair);
      }
    }
    put(B.head, g, c);
  }

  // ---- thân: giáp hoặc áo, váy giáp (pteruges), váy áo trong
  const tr = P.torso, hipY = W.hips.y, chestTop = W.neck.y - .07, cx = (W.la && W.ra ? (W.la.x + W.ra.x) / 2 : W.neck.x), cz = W.sp2 ? W.sp2.z : W.neck.z;
  const rx = shW * .62, rz = shW * .44, armour = ['linothorax', 'muscle', 'scale', 'mail'].includes(tr.type);
  const look = tr.type === 'scale' || tr.type === 'mail' ? { map: scaleTex() } : tr.type === 'linothorax' ? { map: linenTex() } : {};
  if (armour) {
    const h = chestTop - (hipY + .05), body = new THREE.Mesh(new THREE.CylinderGeometry(1, .9, h, 28, 4, true), mat(tr.color, tr.material, look)); body.scale.set(rx, 1, rz);
    if (look.map) { look.map.repeat.set(4, 2); }
    const g = new THREE.Group(); g.add(body);
    if (tr.trim) for (const y of [h / 2 - .015, -h / 2 + .02]) { const band = new THREE.Mesh(new THREE.CylinderGeometry(1.02, 1.02, .035, 28, 1, true), mat(tr.trim, 'linen')); band.scale.set(rx, 1, rz); band.position.y = y; g.add(band); }
    if (tr.type === 'muscle') { for (const sx of [-1, 1]) { const pec = new THREE.Mesh(new THREE.SphereGeometry(.07, 12, 8, 0, Math.PI * 2, 0, Math.PI / 2), mat(tr.color, tr.material)); pec.rotation.x = Math.PI / 2; pec.scale.set(1, .35, .7); pec.position.set(sx * rx * .42, h * .22, rz * .86); g.add(pec); } }
    put(B.sp1 || B.hips, g, new THREE.Vector3(cx, hipY + .05 + h / 2, cz));
    // pteruges: dải da/vải treo quanh hông, hai lớp so le
    const pg = new THREE.Group(), n = 16, pm = mat(tr.trim || tr.color, tr.trim ? 'linen' : tr.material);
    for (let L = 0; L < 2; L++) for (let i = 0; i < n; i++) { const a = (i + L * .5) / n * Math.PI * 2, s = new THREE.Mesh(new THREE.BoxGeometry(.058, .2 - L * .05, .012), pm); s.position.set(Math.sin(a) * rx * 1.05, -.1 + L * .03, Math.cos(a) * rz * 1.12); s.rotation.y = a; s.rotation.x = -.12; pg.add(s); }
    put(B.hips, pg, new THREE.Vector3(cx, hipY + .02, cz));
  }
  { // váy áo: áo chẽn dài (tunic/robe) hoặc áo lót dưới giáp
    const len = { hip: .1, thigh: .26, knee: .44 }[tr.length || (tr.type === 'robe' ? 'knee' : 'thigh')] + (tr.type === 'robe' ? .1 : 0), col = armour ? (P.legs.type === 'trousers' ? P.legs.color : '#d9cfb6') : tr.color;
    const sk = new THREE.Mesh(skirtGeo(1, tr.type === 'robe' ? 1.45 : 1.3, len, armour ? 18 : 13), mat(col, armour ? 'linen' : tr.material)); sk.scale.set(rx * .95, 1, rz * 1.15);
    put(B.hips, wrap(sk), new THREE.Vector3(cx, hipY + .02 - len / 2, cz));
    if (!armour && tr.trim) { const hem = new THREE.Mesh(new THREE.CylinderGeometry(1.29, 1.3, .03, 28, 1, true), mat(tr.trim, 'linen')); hem.scale.copy(sk.scale); put(B.hips, wrap(hem), new THREE.Vector3(cx, hipY + .02 - len + .015, cz)); }
    if (!armour) { const belt = new THREE.Mesh(new THREE.CylinderGeometry(1.03, 1.03, .04, 28, 1, true), mat('#5a3e24', 'leather')); belt.scale.set(rx * .95, 1, rz * 1.08); put(B.hips, wrap(belt), new THREE.Vector3(cx, hipY + .07, cz)); }
  }

  // ---- chân trần dưới váy (story.js bỏ phần quần của bộ đồ mẫu): đùi và bắp chân tròn trơn theo xương, màu đúng màu da thân người
  if (P.legs.type === 'bare' || P.legs.type === 'greaves') {
    const skinM = new THREE.MeshStandardMaterial({ color: bodySkin(m, skinHex), roughness: .62 });
    const limb = (b0, k0, ka, top, mid, low, bulge) => { if (!W[b0] || !W[k0]) return; const a = W[b0].clone(), b = W[k0].clone(), h = a.distanceTo(b);
      const pts = []; for (let i = 0; i <= 12; i++) { const u = i / 12, r = THREE.MathUtils.lerp(top, low, u) + mid * Math.sin(Math.PI * Math.min(1, u / bulge * .5)) * (1 - u) ; pts.push(new THREE.Vector2(Math.max(.012, r), h / 2 - u * h)); }
      pts.unshift(new THREE.Vector2(.001, h / 2 + top * .6)); pts.push(new THREE.Vector2(.001, -h / 2 - low * .6));
      const g = new THREE.Mesh(new THREE.LatheGeometry(pts, 20), skinM); g.scale.set(1, 1, .9); const w = new THREE.Group(); w.add(g); put(B[b0], w, a.clone().lerp(b, .5), along(b, a)); };
    for (const s of ['l', 'r']) { limb(s + 'ul', s + 'l', null, .078, .006, .052, .4); limb(s + 'l', s + 'ft', null, .05, .016, .032, .55); }
  }
  // ---- giáp ống chân, quai dép
  if (P.legs.type === 'greaves') for (const [k, f] of [['ll', 'lft'], ['rl', 'rft']]) { if (!W[k] || !W[f]) continue;
    const a = W[k].clone().add(new THREE.Vector3(0, -.03, 0)), b = W[f].clone().add(new THREE.Vector3(0, .07, 0)), h = a.distanceTo(b), gr = new THREE.Mesh(new THREE.CylinderGeometry(.062, .05, h, 18, 2, true, -Math.PI * .75, Math.PI * 1.5), mat(P.legs.color, P.legs.material));
    gr.rotation.y = Math.PI; const g = new THREE.Group(); g.add(gr); put(B[k], g, a.clone().lerp(b, .5).add(new THREE.Vector3(0, 0, .008)), along(b, a)); }
  if (P.legs.type === 'wraps') for (const k of ['ll', 'rl']) { if (!W[k]) continue; const f = k === 'll' ? W.lft : W.rft; if (!f) continue; for (let i = 0; i < 5; i++) { const y = W[k].clone().lerp(f, .15 + i * .15), band = new THREE.Mesh(new THREE.TorusGeometry(.055, .008, 5, 16), mat(P.legs.color, P.legs.material)); band.rotation.x = Math.PI / 2 + .2; put(B[k], wrap(band), y); } }
  if (P.feet.type === 'sandals') for (const k of ['lft', 'rft']) { if (!W[k]) continue; for (const dy of [.02, .07]) { const s = new THREE.Mesh(new THREE.TorusGeometry(.05, .006, 5, 14), mat(P.feet.color, 'leather')); s.rotation.x = Math.PI / 2; put(B[k], wrap(s), W[k].clone().add(new THREE.Vector3(0, dy, 0))); } }

  // ---- khiên ở cẳng tay trái
  const sh = P.shield;
  if (sh.type !== 'none' && B.lf && B.lh) {
    const g = new THREE.Group(), M = sh.material === 'wicker' ? new THREE.MeshStandardMaterial({ map: wickerTex(), color: jit(sh.color, .03), roughness: .95, side: THREE.DoubleSide }) : mat(sh.color, sh.material);
    if (sh.type === 'aspis' || sh.type === 'round' || sh.type === 'pelte') {
      const d = sh.size, r0 = d / 2, deep = sh.type === 'aspis' ? .42 : .26, rs = r0 / Math.sin(deep);
      const disc = new THREE.Mesh(new THREE.SphereGeometry(rs, 32, 8, 0, Math.PI * 2, 0, deep), M); disc.rotation.x = Math.PI / 2; disc.position.z = -rs * Math.cos(deep) + .02;
      if (sh.type === 'pelte') disc.scale.set(1, .82, 1);
      const rim = new THREE.Mesh(new THREE.TorusGeometry(r0, sh.type === 'aspis' ? .03 : .015, 8, 36), mat(sh.material === 'bronze' ? sh.color : '#9a7840', 'bronze')); rim.position.z = .02; if (sh.type === 'pelte') rim.scale.set(1, .82, 1);
      g.add(disc, rim);
      if (sh.emblem) { const em = new THREE.Mesh(new THREE.CircleGeometry(r0 * .32, 24), new THREE.MeshStandardMaterial({ color: jit(sh.emblem, .03), roughness: .7 })); em.position.z = .022 + rs * (1 - Math.cos(deep)) * .0 + .001; g.add(em); }
    } else if (sh.type === 'spara') {
      const [w, h] = sh.size, panel = new THREE.Mesh(new THREE.BoxGeometry(w, h, .035), M); M.map && M.map.repeat.set(w / .35, h / .7); panel.position.y = -h * .22;
      const frame = new THREE.Mesh(new THREE.BoxGeometry(w + .03, .03, .045), mat('#6b4a2a', 'wood')); for (const y of [h / 2, -h / 2]) { const f = frame.clone(); f.position.y = y - h * .22; g.add(f); } g.add(panel);
    } else {   // thureos, scutum: khiên dài cong, gờ giữa và núm
      const [w, h] = sh.size, R0 = .55, th = w / R0, body = new THREE.Mesh(new THREE.CylinderGeometry(R0, R0, h, 20, 1, true, -th / 2, th), M); body.position.z = -R0 + .02;
      const spine = new THREE.Mesh(new THREE.BoxGeometry(.04, h * .92, .02), mat('#8a6a40', 'wood')); spine.position.z = .03; const boss = new THREE.Mesh(new THREE.SphereGeometry(.07, 14, 8, 0, Math.PI * 2, 0, Math.PI / 2), mat('#8a7a60', 'iron')); boss.rotation.x = Math.PI / 2; boss.position.z = .03;
      g.add(body, spine, boss); if (sh.emblem) { const em = new THREE.Mesh(new THREE.PlaneGeometry(w * .5, h * .12), new THREE.MeshStandardMaterial({ color: jit(sh.emblem, .03), roughness: .7, side: THREE.DoubleSide })); em.position.set(0, h * .28, .03); g.add(em); }
    }
    if (sh.type === 'spara' || sh.type === 'thureos' || sh.type === 'scutum') {   // khiên cao: dựng thẳng trước người phía trái, theo thân (không xoay theo cẳng tay)
      const h = sh.size[1], p = new THREE.Vector3(cx + Math.sign((W.la ? W.la.x : cx + 1) - cx) * shW * .32, W.hips.y - .02 + h * (sh.type === 'spara' ? .22 : 0), cz + rz + .2); put(B.hips, g, p, new THREE.Quaternion().setFromEuler(new THREE.Euler(-.06, .18, 0)));
    } else { const p = W.lf.clone().lerp(W.lh, .5); p.z += .1; put(B.lf, g, p); }
  }

  // ---- vũ khí chính ở tay phải (bằng thì cung ở tay trái)
  const wp = P.weapon, wood = mat(wp.material === 'cornel' || wp.material === 'wood' ? '#6b4a2a' : '#5a4632', wp.material === 'cornel' ? 'cornel' : 'wood'), steel = mat('#b4b2a8', wp.material === 'bronze' ? 'bronze' : 'iron');
  const inHand = (g) => { if (!B.rh) return; const ws = new THREE.Vector3(); B.rh.getWorldScale(ws); g.rotation.set(0, 0, Math.PI / 2); g.scale.setScalar(1 / (ws.x || 1)); g.traverse(q => { if (q.isMesh) { q.castShadow = true; q.frustumCulled = false; } }); B.rh.add(g); out.push(g); };
  if (wp.type === 'spear' || wp.type === 'sarissa' || wp.type === 'javelin') {
    const L = wp.length, low = wp.type === 'javelin' ? .55 : .95, g = new THREE.Group(), rad = wp.type === 'sarissa' ? .019 : wp.type === 'javelin' ? .011 : .016;
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(rad, rad * 1.2, L, 8), wood); shaft.position.y = L / 2 - low;
    const tipL = wp.type === 'sarissa' ? .5 : wp.type === 'javelin' ? .2 : .32, tip = new THREE.Mesh(new THREE.CylinderGeometry(0, rad * 2.1, tipL, 4), steel); tip.scale.z = .35; tip.position.y = L - low + tipL / 2 - .02;
    const butt = new THREE.Mesh(new THREE.CylinderGeometry(rad * 1.3, 0, wp.type === 'sarissa' ? .4 : .14, 6), mat('#a2793c', 'bronze')); butt.position.y = -low - (wp.type === 'sarissa' ? .2 : .07);
    g.add(shaft, tip, butt);
    if (wp.type === 'sarissa') { const sleeve = new THREE.Mesh(new THREE.CylinderGeometry(rad * 1.4, rad * 1.4, .18, 8), mat('#a2793c', 'bronze')); sleeve.position.y = L / 2 - low; g.add(sleeve); }
    if (wp.type === 'javelin') { const loop = new THREE.Mesh(new THREE.TorusGeometry(.02, .004, 4, 10), mat('#5a3e24', 'leather')); loop.position.y = .05; g.add(loop); }
    inHand(g); g.userData.spear = true;
  } else if (wp.type === 'sword' || wp.type === 'axe') {
    const g = new THREE.Group(), L = wp.length;
    if (wp.type === 'sword') { const blade = new THREE.Mesh(new THREE.BoxGeometry(.045, L * .8, .008), steel); blade.position.y = L * .4 + .06; const guard = new THREE.Mesh(new THREE.BoxGeometry(.12, .02, .03), mat('#a2793c', 'bronze')); guard.position.y = .06; g.add(blade, guard); }
    else { const haft = new THREE.Mesh(new THREE.CylinderGeometry(.015, .018, L, 8), wood); haft.position.y = L / 2 - .1; const head = new THREE.Mesh(new THREE.BoxGeometry(.14, .1, .012), steel); head.position.set(.06, L - .16, 0); g.add(haft, head); }
    inHand(g);
  } else if (wp.type === 'bow' && B.lh) {   // cung hợp kiểu sừng, dây cung, ở tay trái; bao tên sau lưng
    const L = wp.length, th = 1.9, Rb = L / 2 / Math.sin(th / 2), g = new THREE.Group();
    const limb = new THREE.Mesh(new THREE.TorusGeometry(Rb, .013, 6, 28, th), mat(wp.material === 'horn' ? '#4a3220' : '#6b4a2a', wp.material)); limb.rotation.z = -th / 2; limb.position.x = -Rb * Math.cos(th / 2);
    const str = new THREE.Mesh(new THREE.CylinderGeometry(.0025, .0025, L, 4), new THREE.MeshStandardMaterial({ color: 0xd8d0b8, roughness: .9 })); str.position.x = -Rb * Math.cos(th / 2) + Rb * Math.cos(th / 2) - .0;
    const grip = new THREE.Mesh(new THREE.CylinderGeometry(.02, .02, .12, 8), mat('#3a2a1c', 'leather')); grip.position.x = Rb - Rb * Math.cos(th / 2); grip.rotation.z = 0;
    g.add(limb, str, grip); put(B.lh, g, W.lh.clone().add(new THREE.Vector3(0, 0, .04)), new THREE.Quaternion().setFromEuler(new THREE.Euler(0, Math.PI / 2, 0)));
  }
  if (wp.type === 'bow' || wp.type === 'javelin') {   // bao tên / bao lao sau lưng
    const g = new THREE.Group(), q = new THREE.Mesh(new THREE.CylinderGeometry(.055, .045, .62, 14), mat('#7a5534', 'leather')); g.add(q);
    for (let i = 0; i < 7; i++) { const a = new THREE.Mesh(new THREE.CylinderGeometry(.004, .004, .2, 4), wood); a.position.set((R() - .5) * .06, .38, (R() - .5) * .06); const f = new THREE.Mesh(new THREE.BoxGeometry(.03, .07, .002), new THREE.MeshStandardMaterial({ color: 0xe8e0cc, roughness: 1 })); f.position.copy(a.position).add(new THREE.Vector3(0, .07, 0)); g.add(a, f); }
    put(B.sp2 || B.sp1, g, new THREE.Vector3(cx + .08, (W.sp2 || W.neck).y - .1, cz - rz - .07), new THREE.Quaternion().setFromEuler(new THREE.Euler(0, 0, -.35)));
  }
  if (P.sidearm && P.sidearm.type !== 'none') {   // kiếm đeo hông trái trong bao
    const L = { xiphos: .6, kopis: .65, akinakes: .45, gladius: .65, dagger: .3 }[P.sidearm.type], g = new THREE.Group(), sc = new THREE.Mesh(new THREE.BoxGeometry(.06, L, .025), mat('#3a2a1c', 'leather')), hilt = new THREE.Mesh(new THREE.CylinderGeometry(.014, .014, .12, 6), mat('#5a3e24', 'wood'));
    hilt.position.y = L / 2 + .06; g.add(sc, hilt); put(B.hips, g, new THREE.Vector3(cx - rx * 1.02, hipY - .05, cz + .02), new THREE.Quaternion().setFromEuler(new THREE.Euler(.5, 0, .12)));
  }
  out.hideHair = hideHair; out.bareLegs = P.legs.type === 'bare' || P.legs.type === 'greaves'; out.top = CLOTH.test(P.torso.material || 'linen') ? '#' + dye(P.torso.color).getHexString() : P.torso.color; out.pants = P.legs.type === 'trousers' || P.legs.type === 'wraps' ? '#' + dye(P.legs.color).getHexString() : '#' + new THREE.Color(skinHex).lerp(new THREE.Color('#e8c0a0'), .3).getHexString();   /* chân trần: màu da sáng hơn một chút để không giống quần đỏ */
  return out;
}
