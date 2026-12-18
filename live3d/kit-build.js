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
    // pteruges: dải da/vải treo quanh hông, hai lớp so le (áo giáp xích thời trung cổ không có: vạt xích dài tới đùi/gối thay thế, dựng ở phần váy bên dưới)
    if (tr.type !== 'mail') { const pg = new THREE.Group(), n = 16, pm = mat(tr.trim || tr.color, tr.trim ? 'linen' : tr.material);
    for (let L = 0; L < 2; L++) for (let i = 0; i < n; i++) { const a = (i + L * .5) / n * Math.PI * 2, s = new THREE.Mesh(new THREE.BoxGeometry(.058, .2 - L * .05, .012), pm); s.position.set(Math.sin(a) * rx * 1.05, -.1 + L * .03, Math.cos(a) * rz * 1.12); s.rotation.y = a; s.rotation.x = -.12; pg.add(s); }
    put(B.hips, pg, new THREE.Vector3(cx, hipY + .02, cz)); }
  }
  { // váy áo: áo chẽn dài (tunic/robe) hoặc áo lót dưới giáp
    const len = { hip: .1, thigh: .26, knee: .44 }[tr.length || (tr.type === 'robe' ? 'knee' : 'thigh')] + (tr.type === 'robe' ? .1 : 0), hauberk = tr.type === 'mail', col = hauberk ? tr.color : armour ? (P.legs.type === 'trousers' ? P.legs.color : '#d9cfb6') : tr.color;
    const sk = new THREE.Mesh(skirtGeo(1, tr.type === 'robe' ? 1.45 : 1.3, len, armour ? 18 : 13), hauberk ? mat(col, tr.material, look) : mat(col, armour ? 'linen' : tr.material)); sk.scale.set(rx * .95, 1, rz * 1.15);
    put(B.hips, wrap(sk), new THREE.Vector3(cx, hipY + .02 - len / 2, cz));
    if (!armour && tr.trim) { const hem = new THREE.Mesh(new THREE.CylinderGeometry(1.29, 1.3, .03, 28, 1, true), mat(tr.trim, 'linen')); hem.scale.copy(sk.scale); put(B.hips, wrap(hem), new THREE.Vector3(cx, hipY + .02 - len + .015, cz)); }
    if (!armour) { const belt = new THREE.Mesh(new THREE.CylinderGeometry(1.03, 1.03, .04, 28, 1, true), mat('#5a3e24', 'leather')); belt.scale.set(rx * .95, 1, rz * 1.08); put(B.hips, wrap(belt), new THREE.Vector3(cx, hipY + .07, cz)); }
  }

  // ---- giáp ống chân, quai dép
  if (P.legs.type === 'greaves') for (const [k, f] of [['ll', 'lft'], ['rl', 'rft']]) { if (!W[k] || !W[f]) continue;
    const a = W[k].clone().add(new THREE.Vector3(0, -.075, 0)), b = W[f].clone().add(new THREE.Vector3(0, .075, 0)), h = a.distanceTo(b), gr = new THREE.Mesh(new THREE.CylinderGeometry(.08, .062, h, 18, 2, true, -Math.PI * .62, Math.PI * 1.24), mat(P.legs.color, P.legs.material));
    const g = new THREE.Group();   /* xà cạp ôm mặt trước ống chân, hở phía sau */ g.add(gr); put(B[k], g, a.clone().lerp(b, .5).add(new THREE.Vector3(0, 0, .008)), along(b, a)); }
  if (P.legs.type === 'wraps') for (const k of ['ll', 'rl']) { if (!W[k]) continue; const f = k === 'll' ? W.lft : W.rft; if (!f) continue; for (let i = 0; i < 5; i++) { const y = W[k].clone().lerp(f, .15 + i * .15), band = new THREE.Mesh(new THREE.TorusGeometry(.055, .008, 5, 16), mat(P.legs.color, P.legs.material)); band.rotation.x = Math.PI / 2 + .2; put(B[k], wrap(band), y); } }
  /* dép quai: quai vẽ thẳng lên mặt bàn chân trong story.js (footGeometry + shader), không còn vòng nổi lơ lửng */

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
  out.hideHair = hideHair; out.bareLegs = P.legs.type === 'bare' || P.legs.type === 'greaves'; out.skin = '#' + bodySkin(m, skinHex).getHexString(); out.feet = P.feet.type; out.feetColor = P.feet.color; out.top = CLOTH.test(P.torso.material || 'linen') ? '#' + dye(P.torso.color).getHexString() : P.torso.color; out.pants = P.legs.type === 'trousers' || P.legs.type === 'wraps' ? '#' + dye(P.legs.color).getHexString() : '#' + bodySkin(m, skinHex).getHexString();   /* chân trần: màu da sáng hơn một chút để không giống quần đỏ */
  return out;
}


// Chân trần từ chính phần quần của bộ đồ mẫu (đã gắn xương, gập gối đúng): làm trơn hết nếp vải rồi thu vào
// theo dáng đùi, gối, bắp chân, cổ chân quanh trục xương chân. Tính một lần cho mỗi hình gốc, các lính dùng chung.
const legCache = new WeakMap();
export function bareLegGeometry(mesh, yLo, yHi, fadeTop, smoothIters = 14) {
  const src = mesh.geometry, key = yLo + ':' + yHi, per = legCache.get(src) || {}; if (per[key]) return per[key];
  const sk = mesh.skeleton; if (!sk) return src;
  const g = src.clone(), P = g.attributes.position, n = P.count, S = THREE.MathUtils.smoothstep;
  const boneAt = re => { const i = sk.bones.findIndex(b => re.test(b.name)); return i < 0 ? null : new THREE.Vector3().setFromMatrixPosition(sk.boneInverses[i].clone().invert()); };
  const side = { l: [boneAt(/LeftUpLeg$/), boneAt(/LeftLeg$/), boneAt(/LeftFoot$/)], r: [boneAt(/RightUpLeg$/), boneAt(/RightLeg$/), boneAt(/RightFoot$/)] };
  if ([...side.l, ...side.r].some(v => !v)) return src;
  const bm = mesh.bindMatrix, bmi = mesh.bindMatrixInverse, v = new THREE.Vector3();
  // gộp đỉnh trùng (đường may UV) để làm trơn không nứt
  const keyOf = i => Math.round(P.getX(i) * 2e4) + ',' + Math.round(P.getY(i) * 2e4) + ',' + Math.round(P.getZ(i) * 2e4);
  const grp = new Int32Array(n), first = [], map = new Map();
  for (let i = 0; i < n; i++) { const k = keyOf(i); let gI = map.get(k); if (gI === undefined) { gI = first.length; map.set(k, gI); first.push(i); } grp[i] = gI; }
  const G = first.length, pos = new Float32Array(G * 3), w = new Float32Array(G);
  for (let a = 0; a < G; a++) { v.fromBufferAttribute(P, first[a]); const y = v.y; w[a] = y > yLo && y < yHi ? (1 - S(y, fadeTop, yHi)) * S(y, yLo, yLo + .04) : 0; v.applyMatrix4(bm); pos[a * 3] = v.x; pos[a * 3 + 1] = v.y; pos[a * 3 + 2] = v.z; }
  const nb = Array.from({ length: G }, () => new Set()), idx = g.index ? g.index.array : null, tri = idx ? idx.length : n;
  for (let t = 0; t < tri; t += 3) { const a = grp[idx ? idx[t] : t], b = grp[idx ? idx[t + 1] : t + 1], c = grp[idx ? idx[t + 2] : t + 2]; if (!w[a] && !w[b] && !w[c]) continue; nb[a].add(b).add(c); nb[b].add(a).add(c); nb[c].add(a).add(b); }
  const tmp = new Float32Array(G * 3);
  for (let it = 0; it < smoothIters * 2; it++) { const f = it % 2 ? -.53 : .5; tmp.set(pos);
    for (let a = 0; a < G; a++) { if (!w[a] || !nb[a].size) continue; let x = 0, y = 0, z = 0; for (const b of nb[a]) { x += tmp[b * 3]; y += tmp[b * 3 + 1]; z += tmp[b * 3 + 2]; } const k = nb[a].size, s = f * w[a];
      pos[a * 3] += s * (x / k - tmp[a * 3]); pos[a * 3 + 1] += s * (y / k - tmp[a * 3 + 1]); pos[a * 3 + 2] += s * (z / k - tmp[a * 3 + 2]); } }
  // thu về dáng chân thật quanh trục xương: đùi to dần lên hông, gối nhỏ, bắp chân phồng phía sau, cổ chân thon
  const R = s => s < 1 ? THREE.MathUtils.lerp(.084, .052, Math.pow(s, .8)) : (s -= 1, s < .28 ? THREE.MathUtils.lerp(.05, .058, s / .28) : THREE.MathUtils.lerp(.058, .033, Math.min(1, (s - .28) / .62)));
  const q = new THREE.Vector3(), d = new THREE.Vector3(), best = new THREE.Vector3();
  for (let a = 0; a < G; a++) { if (!w[a]) continue; v.set(pos[a * 3], pos[a * 3 + 1], pos[a * 3 + 2]);
    const L = Math.abs(v.x - side.l[0].x) < Math.abs(v.x - side.r[0].x) ? side.l : side.r; let bd = 1e9, bs = 0;
    for (let sgm = 0; sgm < 2; sgm++) { const A = L[sgm], Bp = L[sgm + 1]; d.subVectors(Bp, A); const u = THREE.MathUtils.clamp(q.subVectors(v, A).dot(d) / d.lengthSq(), 0, 1); q.copy(A).addScaledVector(d, u); const dd = q.distanceToSquared(v); if (dd < bd) { bd = dd; bs = sgm + u; best.copy(q); } }
    const r = q.subVectors(v, best), len = r.length(); if (len < 1e-5) continue;
    let target = R(bs); const back = r.z < 0 && bs > 1.05 && bs < 1.6 ? 1.12 : 1;   /* bắp chân phồng phía sau */
    target *= back; const nl = THREE.MathUtils.lerp(len, target, .85 * w[a] * S(len, .006, .02));
    v.copy(best).addScaledVector(r, nl / len); pos[a * 3] = v.x; pos[a * 3 + 1] = v.y; pos[a * 3 + 2] = v.z; }
  for (let i = 0; i < n; i++) { const a = grp[i]; if (!w[a]) continue; v.set(pos[a * 3], pos[a * 3 + 1], pos[a * 3 + 2]).applyMatrix4(bmi); P.setXYZ(i, v.x, v.y, v.z); }
  const N0 = src.attributes.normal; P.needsUpdate = true; g.computeVertexNormals(); if (N0) { const N = g.attributes.normal; for (let i = 0; i < n; i++) if (!w[grp[i]]) N.setXYZ(i, N0.getX(i), N0.getY(i), N0.getZ(i)); }   /* phần áo không đổi giữ pháp tuyến gốc */
  per[key] = g; legCache.set(src, per); return g;
}

/* dáng bàn chân cho giày mẫu khi đi dép hay chân đất: hạ mu giày, thu bề ngang về sát bàn chân; trả thêm khoảng gót-mũi (userData.zr) để vẽ quai */
const footCache = new WeakMap();
export function footGeometry(src) {
  const c = footCache.get(src); if (c) return c;
  const g = src.clone(), P = g.attributes.position, n = P.count, S = THREE.MathUtils.smoothstep;
  let sl = [0, 0], sr = [0, 0], z0 = 1e9, z1 = -1e9;
  for (let i = 0; i < n; i++) { const x = P.getX(i), y = P.getY(i), z = P.getZ(i); if (y < .04) { const s = x > 0 ? sl : sr; s[0] += x; s[1]++; } if (y < .1) { z0 = Math.min(z0, z); z1 = Math.max(z1, z); } }
  const cl = sl[1] ? sl[0] / sl[1] : .1, cr = sr[1] ? sr[0] / sr[1] : -.1;
  for (let i = 0; i < n; i++) { const x = P.getX(i), y = P.getY(i), z = P.getZ(i), cx = x > 0 ? cl : cr, k = 1 - S(y, .11, .16);
    if (!k) continue; const top = y > .03 ? .03 + (y - .03) * .74 : y, toe = S((z - z0) / Math.max(1e-3, z1 - z0), .55, 1);
    P.setXYZ(i, cx + (x - cx) * (1 - .14 * k), THREE.MathUtils.lerp(y, top - toe * Math.max(0, y - .03) * .18, k), z); }
  P.needsUpdate = true; g.computeVertexNormals(); g.userData.zr = [z0, z1]; footCache.set(src, g); return g;
}