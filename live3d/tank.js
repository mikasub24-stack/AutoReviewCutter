// Xe tăng chi tiết dựng bằng code (không dùng mô hình đồ chơi): thân đúc dốc, xích từng mắt chạy quanh bánh,
// bánh xe cao su + lõi thép, tháp pháo đúc, nòng có phanh hãm, thùng dầu, dụng cụ, cáp kéo, ăng-ten, sơn bẩn bụi.
// Mũi xe hướng -Z. Dùng: const t = makeTank({nation:'us'}); t.userData.update(quangDuong)
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { DecalGeometry } from 'three/addons/geometries/DecalGeometry.js';

const hash = (x, y, z) => { const s = Math.sin(x * 127.1 + y * 311.7 + z * 74.7) * 43758.5453; return s - Math.floor(s); };
const sm = t => t * t * (3 - 2 * t);
const vnoise = (x, y, z) => { const xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z), xf = sm(x - xi), yf = sm(y - yi), zf = sm(z - zi), l = (a, b, t) => a + (b - a) * t;
  return l(l(l(hash(xi, yi, zi), hash(xi + 1, yi, zi), xf), l(hash(xi, yi + 1, zi), hash(xi + 1, yi + 1, zi), xf), yf), l(l(hash(xi, yi, zi + 1), hash(xi + 1, yi, zi + 1), xf), l(hash(xi, yi + 1, zi + 1), hash(xi + 1, yi + 1, zi + 1), xf), yf), zf); };
const fbm = (x, y, z) => vnoise(x, y, z) * .5 + vnoise(x * 2.1, y * 2.1, z * 2.1) * .3 + vnoise(x * 4.3, y * 4.3, z * 4.3) * .2;
const ss = THREE.MathUtils.smoothstep;

const NAT = {
  us: { a: 0x434a2d, b: 0x434a2d, camo: 0, mark: 'us' }, gb: { a: 0x585b3e, b: 0x3a4430, camo: 1, mark: 'gb' },
  de: { a: 0x8b7b53, b: 0x424f2f, camo: 1, mark: 'de' }, su: { a: 0x3f5034, b: 0x3f5034, camo: 0, mark: 'su' },
  jp: { a: 0x6f6b44, b: 0x4f5934, camo: 1, mark: 'jp' }, vn: { a: 0x405136, b: 0x405136, camo: 0, mark: 'vn' }, it: { a: 0x6d6a4a, b: 0x4e5a3a, camo: 1, mark: 'it' } };

const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _e = new THREE.Euler(), _v = new THREE.Vector3(), _s = new THREE.Vector3();
function put(arr, geo, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, sx = 1, sy = 1, sz = 1) {
  const g = geo.index ? geo.toNonIndexed() : geo.clone();
  for (const k of Object.keys(g.attributes)) if (k !== 'position' && k !== 'normal' && k !== 'uv') g.deleteAttribute(k);
  if (!g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
  _e.set(rx, ry, rz); _q.setFromEuler(_e); _m.compose(_v.set(x, y, z), _q, _s.set(sx, sy, sz)); g.applyMatrix4(_m); arr.push(g); return g;
}
const box = (a, w, h, d, x, y, z, rx, ry, rz) => put(a, new THREE.BoxGeometry(w, h, d), x, y, z, rx, ry, rz);
const cyl = (a, r0, r1, h, x, y, z, rx, ry, rz, seg = 16) => put(a, new THREE.CylinderGeometry(r0, r1, h, seg), x, y, z, rx, ry, rz);
const ball = (a, r, x, y, z, sx = 1, sy = 1, sz = 1) => put(a, new THREE.SphereGeometry(r, 18, 12), x, y, z, 0, 0, 0, sx, sy, sz);
const lathe = (pts, seg = 28) => new THREE.LatheGeometry(pts.map(p => new THREE.Vector2(p[0], p[1])), seg);

// sơn: màu đỉnh (camo) + shader: lốm đốm, bụi bám phần thấp, vệt nước chảy, bề mặt đúc sần, tối ở khe hẹp
const GL_NOISE = `
float h31(vec3 p){ p=fract(p*.3183099+.1); p*=17.0; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
float vn3(vec3 x){ vec3 i=floor(x), f=fract(x); f=f*f*(3.0-2.0*f);
  return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),
             mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z); }
float fb3(vec3 p){ return vn3(p)*.5+vn3(p*2.03)*.3+vn3(p*4.1)*.2; }
perturbNormalArb_decl
`;
function weather(mat, yoff, cast, dust, ns = 1) {
  mat.onBeforeCompile = sh => {
    sh.uniforms.uNS = { value: ns }; sh.uniforms.uYoff = { value: yoff }; sh.uniforms.uCast = { value: cast }; sh.uniforms.uDust = { value: dust };
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vObj;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvObj = position;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vObj; uniform float uYoff, uCast, uDust, uNS;
` + GL_NOISE.replace('perturbNormalArb_decl', `vec3 pNA(vec3 sp, vec3 sn, vec2 dH, float fd){ vec3 sx=normalize(dFdx(sp)), sy=normalize(dFdy(sp)); vec3 R1=cross(sy,sn), R2=cross(sn,sx); float det=dot(sx,R1)*fd; vec3 g=sign(det)*(dH.x*R1+dH.y*R2); return normalize(abs(det)*sn-g); }`))
      .replace('#include <color_fragment>', `#include <color_fragment>
{ vec3 P = vObj*uNS; float wy = vObj.y + uYoff;
  float m1 = fb3(P*2.3), m2 = fb3(P*9.0), st = fb3(vec3(P.x*7.0, P.y*.55, P.z*7.0));
  diffuseColor.rgb *= .78 + .44*m1;
  diffuseColor.rgb *= .9 + .2*m2;
  float dust = smoothstep(1.35, .05, wy) * (.3 + .7*m1) * uDust;
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.40,.33,.23), clamp(dust*.6,0.,.72));
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.05,.045,.04), smoothstep(.58,.8,st)*.5*uDust);   // vệt nước/dầu chảy
  diffuseColor.rgb *= mix(.68, 1.0, smoothstep(.25, 1.05, wy));                                       // gầm tối
}`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
{ float hh = fb3(vObj*uNS*(uCast>.5?30.0:36.0))*.6 + fb3(vObj*uNS*120.0)*.4; vec2 dh = vec2(dFdx(hh), dFdy(hh));
  normal = pNA(-vViewPosition, normal, dh*(uCast>.5?.2:.3), faceDirection); }`);
  };
  mat.customProgramCacheKey = () => 'tankw' + (yoff|0) + cast + ns;
}
function bake(arr, base, camoB, { wear = 1, camo = 0, rough = .9, metal = .06, yoff = 0, cast = 0 } = {}) {
  const g = mergeGeometries(arr, false), p = g.attributes.position, col = new Float32Array(p.count * 3);
  const c = new THREE.Color(), cb = new THREE.Color(camoB), bc = new THREE.Color(base);
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i) + yoff, z = p.getZ(i), n3 = fbm(x * .9 + 7, y * .9, z * .9 + 3);
    c.copy(bc); if (camo && n3 > .5) c.lerp(cb, ss(n3, .5, .54));
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
  }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3)); g.computeBoundingSphere();
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: rough, metalness: metal, side: THREE.DoubleSide }); weather(m, yoff, cast, wear);
  const mesh = new THREE.Mesh(g, m); mesh.castShadow = mesh.receiveShadow = true; return mesh;
}
const flat = (arr, hex, rough, metal, yoff = 0) => { const g = mergeGeometries(arr, false), mm = new THREE.MeshStandardMaterial({ color: hex, roughness: rough, metalness: metal, side: THREE.DoubleSide }); weather(mm, yoff, 0, .9); const m = new THREE.Mesh(g, mm); m.castShadow = m.receiveShadow = true; return m; };

// huy hiệu quốc gia vẽ canvas
function markTex(kind) {
  const S = 256, cv = document.createElement('canvas'); cv.width = cv.height = S; const x = cv.getContext('2d'); x.translate(S / 2, S / 2);
  const star = (R, r, fill) => { x.beginPath(); for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? r : R; x.lineTo(Math.cos(a) * rr, Math.sin(a) * rr); } x.closePath(); x.fillStyle = fill; x.fill(); };
  const disc = (r, f) => { x.fillStyle = f; x.beginPath(); x.arc(0, 0, r, 0, 6.2832); x.fill(); };
  if (kind === 'us') star(100, 40, '#e8e6db');
  else if (kind === 'gb') { disc(100, '#b9322a'); disc(66, '#ecebe3'); disc(34, '#1e3a86'); }
  else if (kind === 'su') { star(100, 40, '#ece8dc'); star(86, 34, '#b32218'); }
  else if (kind === 'de') { const cross = col => { x.fillStyle = col; x.fillRect(-26, -104, 52, 208); x.fillRect(-104, -26, 208, 52); }; x.save(); x.scale(1.03, 1.03); cross('#e9e7dc'); x.restore(); x.save(); x.scale(.93, .93); cross('#0d0d0b'); x.restore(); }
  else if (kind === 'jp') { disc(86, '#ece8dc'); disc(74, '#c1271d'); }
  else if (kind === 'vn') { disc(100, '#cf2a1f'); star(76, 30, '#f5d02c'); }
  else if (kind === 'fr') { disc(100, '#1f3f8f'); disc(66, '#ecebe3'); disc(34, '#c0271f'); }
  else if (kind === 'pl') { x.fillStyle = '#ecebe3'; x.fillRect(-100, -100, 100, 100); x.fillRect(0, 0, 100, 100); x.fillStyle = '#c0271f'; x.fillRect(0, -100, 100, 100); x.fillRect(-100, 0, 100, 100); }
  else if (kind === 'cn' || kind === 'tw') { disc(100, '#1f3f8f'); star(70, 28, '#ecebe3'); }
  else if (kind === 'au' || kind === 'ca' || kind === 'nz') { disc(100, '#1e3a86'); disc(66, '#ecebe3'); disc(34, '#b9322a'); }   /* phù hiệu vòng tròn kiểu Khối Thịnh vượng chung */
  else if (kind === 'it') { disc(100, '#2a7a45'); disc(66, '#ecebe3'); disc(34, '#c0271f'); }
  else if (kind === 'nl') { disc(100, '#c0271f'); disc(66, '#ecebe3'); disc(34, '#1f3f8f'); }
  else if (kind === 'gr') { disc(100, '#1f5fae'); disc(66, '#ecebe3'); disc(34, '#1f5fae'); }
  else if (kind === 'fi') { disc(100, '#ecebe3'); disc(70, '#1f4a8c'); disc(36, '#ecebe3'); }   /* vòng xanh-trắng, không dùng phù hiệu cũ có chữ vạn */
  else if (kind === 'kr') { disc(100, '#ecebe3'); x.fillStyle = '#c0271f'; x.beginPath(); x.arc(0, 0, 70, Math.PI, 0); x.fill(); x.fillStyle = '#1f3f8f'; x.beginPath(); x.arc(0, 0, 70, 0, Math.PI); x.fill(); }
  else if (kind === 'sv') { disc(100, '#e8c33a'); x.fillStyle = '#c0271f'; for (let i = -1; i <= 1; i++) x.fillRect(-90, i * 26 - 8, 180, 16); }
  else { disc(70, '#e9e7dc'); }
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}

export function makeTank({ nation = 'us', dirt = 1, scale = 1, mark = null } = {}) {   /* mark: huy hiệu của nước thật khi dùng mẫu xe nước khác (xe tăng Pháp dùng thân xe Mỹ nhưng mang phù hiệu Pháp) */
  const N = NAT[nation] || NAT.us, root = new THREE.Group(), body = new THREE.Group(); root.add(body);
  const paint = [], dark = [], steel = [], glass = [], HW = 1.2;
  // ---- thân: tiết diện cạnh (x=tiến, y=cao) đùn theo bề ngang, vát cạnh ----
  const sh = new THREE.Shape(); [[-2.95, .40], [2.95, .42], [3.08, .78], [1.58, 1.42], [.28, 1.46], [-.02, 1.37], [-2.55, 1.34], [-3.0, .86]].forEach((p, i) => i ? sh.lineTo(p[0], p[1]) : sh.moveTo(p[0], p[1]));
  const hg = new THREE.ExtrudeGeometry(sh, { depth: HW * 2 - .1, bevelEnabled: true, bevelThickness: .05, bevelSize: .05, bevelSegments: 2, steps: 1 }); hg.rotateY(Math.PI / 2); hg.translate(-(HW - .05), 0, 0); put(paint, hg);
  for (const s of [-1, 1]) box(paint, .1, .8, 5.5, s * (HW + .03), .9, -.1, 0, 0, 0); // ốp giáp sườn
  // chi tiết mặt dốc trước (dốc ~23°, mũi thấp hơn): hộc lái, súng máy thân, đèn, mắt xích dự phòng, mối hàn
  const gy = z => .78 + (3.08 + z) / 1.5 * .64, gt = -.42;
  box(paint, .66, .1, .52, -.45, gy(-2.1) + .05, -2.1, gt, 0, 0); box(dark, .44, .03, .08, -.45, gy(-2.2) + .105, -2.2, gt, 0, 0); // hộc lái + khe nhìn
  box(paint, .5, .06, .4, -.45, gy(-2.1) + .12, -2.06, gt, 0, 0);
  ball(paint, .13, .62, gy(-2.5) + .06, -2.5); ball(dark, .07, .62, gy(-2.58) + .03, -2.58); cyl(dark, .028, .028, .5, .62, gy(-2.72) + .06, -2.74, Math.PI / 2 + gt, 0, 0, 8); // súng máy thân
  for (const s of [-1, 1]) { put(dark, new THREE.TorusGeometry(.1, .025, 8, 14), s * .95, .6, -3.1); cyl(steel, .09, .09, .07, s * .88, gy(-2.55) + .04, -2.55, gt, 0, 0, 14); cyl(dark, .07, .07, .02, s * .88, gy(-2.58) + .075, -2.58, gt, 0, 0, 14); }
  for (const s of [-1, 1]) for (let k = 0; k < 8; k++) { const z = -2.85 + k * .15; box(steel, .42, .03, .13, s * .95, gy(z) + .035, z, gt, 0, 0); box(dark, .04, .04, .13, s * .95 - .16, gy(z) + .05, z, gt, 0, 0); } // mắt xích dự phòng
  box(dark, 2.3, .015, .03, 0, gy(-1.62) + .02, -1.62, 0, 0, 0); box(dark, 2.3, .015, .03, 0, .6, -3.09, 0, 0, 0); // mối hàn
  // ---- boong động cơ ----
  box(dark, 1.5, .03, 1.3, 0, 1.36, 1.25, 0, 0, 0); for (let i = 0; i < 9; i++) box(paint, 1.5, .03, .07, 0, 1.39, .72 + i * .14, .3, 0, 0);
  for (const s of [-1, 1]) {
    cyl(steel, .16, .16, .38, s * .72, 1.52, 2.35, 0, 0, 0, 14); cyl(dark, .1, .1, .02, s * .72, 1.72, 2.35, 0, 0, 0, 12); // ống lọc gió
    cyl(dark, .05, .05, .6, s * .55, .97, 3.0, Math.PI / 2, 0, 0, 10); box(dark, .26, .22, .42, s * .78, .95, 2.92, 0, 0, 0); // ống xả + bầu
    const bx = s * 1.5; cyl(paint, .22, .22, .95, bx, 1.34, 1.9, Math.PI / 2, 0, 0, 20); for (let k = 0; k < 3; k++) cyl(steel, .235, .235, .035, bx, 1.34, 1.55 + k * .35, Math.PI / 2, 0, 0, 20); // thùng dầu + đai
    box(paint, .5, .22, .24, s * 1.52, 1.24, -.85, 0, 0, 0); box(dark, .36, .02, .1, s * 1.52, 1.355, -.85, 0, 0, 0); // hộp dụng cụ
    box(steel, .1, .012, .34, s * 1.55, 1.15, .35, 0, 0, 0); cyl(dark, .014, .014, .7, s * 1.55, 1.16, .75, Math.PI / 2, 0, 0, 6); // xẻng
    cyl(dark, .035, .035, 5.1, s * 1.8, 1.2, -.2, Math.PI / 2, 0, 0, 7); for (let k = 0; k < 6; k++) put(steel, new THREE.TorusGeometry(.05, .012, 6, 10), s * 1.8, 1.2, -2.4 + k * 1.0); // cáp kéo + kẹp
  }
  // chắn bùn: tấm dài, đầu cong trước, gờ ngoài, sườn gia cường
  for (const s of [-1, 1]) {
    box(paint, .62, .035, 5.55, s * 1.52, 1.12, .2, 0, 0, 0); box(paint, .62, .035, .7, s * 1.52, 1.02, -3.0, -.4, 0, 0); box(paint, .04, .17, 5.5, s * 1.82, 1.06, .2, 0, 0, 0);
    for (let k = 0; k < 7; k++) box(paint, .05, .12, .05, s * 1.3, 1.04, -2.4 + k * .85, 0, 0, 0);
  }
  // đồ đạc: mắt xích dự phòng trên mặt dốc trước, cuộn bạt + thùng xăng trên boong sau, đèn hậu
  put(paint, new THREE.CylinderGeometry(.17, .17, 1.3, 14), 0, 1.5, 2.55, 0, 0, Math.PI / 2); for (const x of [-.4, .4]) put(dark, new THREE.TorusGeometry(.172, .012, 6, 18), x, 1.5, 2.55, 0, Math.PI / 2, 0);
  for (const s of [-1, 1]) { box(paint, .36, .5, .18, s * 1.62, 1.4, 2.7, 0, 0, 0); box(dark, .2, .03, .02, s * 1.62, 1.5, 2.8, 0, 0, 0); box(dark, .06, .1, .2, s * 1.62, 1.68, 2.7, 0, 0, 0); box(paint, .34, .4, .17, s * 1.62, 1.34, 2.4, 0, 0, 0); }
  box(paint, 2.4, .05, .5, 0, .98, 3.3, 0, 0, 0); // tấm chắn sau
  cyl(steel, .06, .06, .3, 0, .75, 3.18, Math.PI / 2, 0, 0, 10); for (const s of [-1, 1]) put(dark, new THREE.TorusGeometry(.09, .022, 8, 12), s * .85, .6, 3.08);
  // ---- bánh xe / bánh lái / bánh dẫn hướng ----
  const AX = .48, TX = 1.46, RR = .42, R0 = .45, uF = -3.02, uR = 3.02; // tâm bánh cao AX; xích ôm bán kính R0
  const tireG = (() => { const g = lathe([[.31, -.05], [.38, -.056], [RR, -.034], [RR, .034], [.38, .056], [.31, .05]]); g.rotateZ(Math.PI / 2); return g; })();
  const discG = (() => { const g = lathe([[0, -.07], [.06, -.078], [.085, -.05], [.27, -.04], [.3, -.055], [.31, 0], [.3, .055], [.27, .04], [.085, .05], [.06, .078], [0, .07]]); g.rotateZ(Math.PI / 2); return g; })();
  const spun = []; // phần quay
  const mk = (x, z, scl = 1) => { // bánh đôi: 2 vành cao su + 2 đĩa thép có lỗ giảm trọng
    for (const dx of [-.095, .095]) {
      const wg = new THREE.Group(); wg.position.set(x + dx, AX, z);
      const a = [], b = []; put(a, tireG, 0, 0, 0, 0, 0, 0, 1, scl, scl); put(b, discG, 0, 0, 0, 0, 0, 0, 1, scl, scl);
      for (let k = 0; k < 6; k++) { const th = k / 6 * 6.2832; cyl(b, .035, .035, .09, Math.sign(dx) * .02, Math.cos(th) * .2 * scl, Math.sin(th) * .2 * scl, 0, 0, Math.PI / 2, 8); }
      wg.add(flat(a, 0x1b1b19, .94, 0)); wg.add(bake(b, N.a, N.b, { wear: dirt, rough: .65, metal: .3 })); body.add(wg); spun.push(wg);
    }
  };
  const stations = [-2.15, -1.08, 0, 1.08, 2.15];
  for (const s of [-1, 1]) {
    for (const u of stations) mk(s * TX, u);
    mk(s * TX, uF, .96); // bánh dẫn hướng trước
    // bánh lái sau có răng
    const sp = new THREE.Group(); sp.position.set(s * TX, AX, uR); const sa = []; put(sa, discG, 0, 0, 0, 0, 0, 0, 1, .98, .98);
    for (const dx of [-.1, .1]) put(sa, discG, dx, 0, 0, 0, 0, 0, 1, .94, .94);
    for (let k = 0; k < 13; k++) { const th = k / 13 * 6.2832; for (const dx of [-.075, .075]) box(sa, .035, .09, .075, dx, Math.cos(th) * .38, Math.sin(th) * .38, th, 0, 0); }
    sp.add(flat(sa, 0x2b2a26, .55, .6)); body.add(sp); spun.push(sp);
    for (const u of [-1.6, 0, 1.6]) put(dark, new THREE.CylinderGeometry(.095, .095, .12, 12), s * TX, .78, u, 0, 0, Math.PI / 2); // con lăn đỡ
    box(dark, .1, .1, 5.6, s * 1.2, .5, .1, 0, 0, 0); // khung gầm lộ ra sau bánh
  }
  // ---- xích: từng mắt chạy quanh hai bánh. d chạy dọc đường khép kín (nhánh trên từ sau ra trước) ----
  const L = uR - uF, arc = Math.PI * R0, pathLen = 2 * L + 2 * arc, nLink = Math.round(pathLen / .165), pitch = pathLen / nLink;
  const pos = (d, o) => {
    d = ((d % pathLen) + pathLen) % pathLen;
    if (d < L) { o.z = uR - d; o.y = AX + R0 - .045 * Math.sin(d / L * Math.PI); o.a = Math.PI; return; }
    d -= L; if (d < arc) { const th = d / R0; o.z = uF - Math.sin(th) * R0; o.y = AX + Math.cos(th) * R0; o.a = Math.PI - th; return; }
    d -= arc; if (d < L) { o.z = uF + d; o.y = AX - R0; o.a = 0; return; }
    d -= L; const th = d / R0; o.z = uR + Math.sin(th) * R0; o.y = AX - Math.cos(th) * R0; o.a = -th;
  };
  // mắt xích: tấm + sừng dẫn hướng phía trong(+y) + gai bám phía ngoài(-y) + chốt
  const linkG = (() => { const a = []; box(a, .52, .03, .15, 0, 0, 0); box(a, .06, .06, .08, 0, .045, 0); for (const sx of [-1, 1]) { box(a, .05, .04, .15, sx * .235, .015, 0); cyl(a, .02, .02, .07, sx * .245, 0, .075, 0, 0, Math.PI / 2, 6); } for (let k = 0; k < 4; k++) box(a, .02, .02, .11, -.15 + k * .1, -.024, 0); return mergeGeometries(a, false); })();
  const trackMat = new THREE.MeshStandardMaterial({ color: 0x4a4036, roughness: .75, metalness: .45 }), tracks = []; weather(trackMat, 0, 0, 1.2);
  const M4 = new THREE.Matrix4(), Q = new THREE.Quaternion(), PV = new THREE.Vector3(), SV = new THREE.Vector3(1, 1, 1), AXX = new THREE.Vector3(1, 0, 0), tmp = {}, cc = new THREE.Color();
  for (const s of [-1, 1]) { const im = new THREE.InstancedMesh(linkG, trackMat, nLink); im.castShadow = im.receiveShadow = true; im.frustumCulled = false; im.userData.s = s; body.add(im); tracks.push(im); for (let i = 0; i < nLink; i++) { cc.setHSL(.075, .28, .17 + hash(i, s, 3) * .1 + (i % 2) * .03); im.setColorAt(i, cc); } }
  let lastDist = null;
  const setTracks = dist => { for (const im of tracks) { for (let i = 0; i < nLink; i++) { pos(i * pitch + dist, tmp); Q.setFromAxisAngle(AXX, tmp.a); PV.set(im.userData.s * TX, tmp.y, tmp.z); M4.compose(PV, Q, SV); im.setMatrixAt(i, M4); } im.instanceMatrix.needsUpdate = true; } lastDist = dist; };
  setTracks(0);
  // ---- tháp pháo đúc ----
  const tur = new THREE.Group(); tur.position.set(0, 1.45, -.3); body.add(tur);
  const tp = [], tl = lathe([[1.0, 0], [1.08, .06], [1.07, .32], [.99, .5], [.82, .65], [.5, .75], [.2, .78], [0, .78]], 48);
  { const p = tl.attributes.position; for (let i = 0; i < p.count; i++) { let x = p.getX(i), y = p.getY(i), z = p.getZ(i); z *= 1.16; const f = Math.max(0, -z); x *= 1 - .16 * Math.min(1.2, f) / 1.2; y -= .07 * Math.min(1, f / 1.2); const nz = (fbm(x * 6, y * 6, z * 6) - .5) * .03; x += nz * Math.sign(x); z += nz * Math.sign(z); p.setXYZ(i, x, y, z); } tl.computeVertexNormals(); }
  put(tp, tl);
  put(tp, new THREE.TorusGeometry(1.04, .014, 6, 48), 0, .28, 0, Math.PI / 2, 0, 0, 1, 1.16, 1); // đường hàn
  ball(tp, .42, 0, .4, -1.12, 1.05, .8, .55); // mặt nạ nòng
  box(tp, 1.15, .42, .5, 0, .26, 1.12, 0, 0, 0); box(tp, 1.0, .05, .44, 0, .5, 1.12, 0, 0, 0); // hộp sau tháp
  put(tp, lathe([[.3, 0], [.3, .13], [.26, .18], [0, .18]], 22), .38, .66, .35); for (let k = 0; k < 6; k++) { const th = k / 6 * 6.2832; box(glass, .09, .05, .02, .38 + Math.sin(th) * .295, .75, .35 + Math.cos(th) * .295, 0, th, 0); } // tháp chỉ huy + khe nhìn
  put(tp, new THREE.CylinderGeometry(.24, .26, .06, 20), -.42, .72, .25); put(steel, new THREE.TorusGeometry(.2, .018, 8, 18), -.42, .76, .25, Math.PI / 2, 0, 0); // hộc nạp đạn
  for (const s of [-1, 1]) { cyl(steel, .012, .012, .35, s * .8, .64, .45, 0, 0, 0, 6); put(steel, new THREE.TorusGeometry(.17, .014, 6, 14, Math.PI), s * .94, .53, .5, 0, Math.PI / 2, 0); } // tay vịn
  cyl(dark, .045, .05, .11, -.8, .62, .85, 0, 0, 0, 10); cyl(dark, .008, .012, 2.4, -.8, 1.8, .85, .12, 0, -.1, 5); // đế + ăng-ten
  cyl(dark, .02, .02, .5, .22, .98, .22, Math.PI / 2 + .1, 0, 0, 8); box(dark, .09, .1, .2, .22, .95, .52, 0, 0, 0); // súng máy phòng không
  const turMesh = bake(tp, N.a, N.b, { wear: dirt, camo: N.camo, rough: .8, yoff: 1.45, cast: 1 }); tur.add(turMesh);
  const gun = new THREE.Group(); gun.position.set(0, .4, -1.2); tur.add(gun); const gp = [], gd = [];
  cyl(gp, .052, .043, 3.7, 0, 0, -1.98, Math.PI / 2, 0, 0, 18); cyl(gp, .08, .08, .36, 0, 0, -1.5, Math.PI / 2, 0, 0, 16); cyl(gp, .055, .055, .3, 0, 0, -.16, Math.PI / 2, 0, 0, 14);
  cyl(gd, .092, .092, .34, 0, 0, -3.72, Math.PI / 2, 0, 0, 18); cyl(gd, .1, .1, .03, 0, 0, -3.56, Math.PI / 2, 0, 0, 18); cyl(gd, .1, .1, .03, 0, 0, -3.88, Math.PI / 2, 0, 0, 18); for (const s of [-1, 1]) box(gd, .02, .07, .14, s * .095, 0, -3.72, 0, 0, 0);
  cyl(gd, .018, .018, .5, .15, -.02, -.5, Math.PI / 2, 0, 0, 8); ball(gd, .07, .15, -.02, -.2);
  gun.add(bake(gp, N.a, N.b, { wear: dirt * .5, rough: .55, metal: .45, yoff: 1.85 })); gun.add(flat(gd, 0x1b1c1a, .5, .7));
  const tip = new THREE.Object3D(); tip.position.set(0, 0, -3.95); gun.add(tip);
  body.add(bake(paint, N.a, N.b, { wear: dirt, camo: N.camo })); body.add(flat(dark, 0x1f201c, .6, .5)); body.add(flat(steel, 0x4a4a45, .5, .7)); if (glass.length) tur.add(flat(glass, 0x070b0e, .1, .6));
  // ---- huy hiệu chiếu lên mặt tháp ----
  root.updateMatrixWorld(true);
  const dm = new THREE.MeshStandardMaterial({ map: markTex(mark || N.mark), transparent: true, roughness: .8, polygonOffset: true, polygonOffsetFactor: -4, depthWrite: false }), inv = tur.matrixWorld.clone().invert();
  for (const s of [-1, 1]) {
    const dg = new DecalGeometry(turMesh, new THREE.Vector3(s * 1.0, 1.45 + .27, -.3), new THREE.Euler(0, s * Math.PI / 2, 0), new THREE.Vector3(.8, .8, .7)); dg.applyMatrix4(inv);
    const dmesh = new THREE.Mesh(dg, dm); tur.add(dmesh);
  }
  const wheelAng = d => -d / RR;
  root.userData = { body, turret: tur, gun, tip, nation, slots: [{ p: [.38, -.36, .35], r: Math.PI, pose: 'stand', parent: 'turret' }], update(dist = 0) { if (lastDist !== null && Math.abs(dist - lastDist) < .004) return; setTracks(dist); const a = wheelAng(dist); for (const w of spun) w.rotation.x = a; } };
  root.scale.setScalar(scale); root.traverse(o => { if (o.isMesh) o.castShadow = o.receiveShadow = true; });
  return root;
}

export { put, box, cyl, ball, lathe, bake, flat, weather, fbm, ss, markTex, hash, vnoise, DecalGeometry };
