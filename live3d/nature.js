// Thiên nhiên dựng bằng hình học hữu cơ: cây có thân thon + cành + tán lá nhiều cụm, thông nhiều tầng rủ, cọ/chuối rừng, đá lồi lõm, bao cát, đất có chi tiết.
import * as THREE from 'three';
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
export function rng(s) { let a = s >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const hash = (x, y, z) => { const s = Math.sin(x * 127.1 + y * 311.7 + z * 74.7) * 43758.5453; return s - Math.floor(s); };
export function vnoise(x, y, z = 0) { const xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z), xf = x - xi, yf = y - yi, zf = z - zi, u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf), w = zf * zf * (3 - 2 * zf); const L = (a, b, t) => a + (b - a) * t;
  return L(L(L(hash(xi, yi, zi), hash(xi + 1, yi, zi), u), L(hash(xi, yi + 1, zi), hash(xi + 1, yi + 1, zi), u), v), L(L(hash(xi, yi, zi + 1), hash(xi + 1, yi, zi + 1), u), L(hash(xi, yi + 1, zi + 1), hash(xi + 1, yi + 1, zi + 1), u), v), w); }
export const fbm3 = (x, y, z, o = 4) => { let a = .5, s = 0, f = 1; for (let i = 0; i < o; i++) { s += a * vnoise(x * f, y * f, z * f); a *= .5; f *= 2.03; } return s; };
function paint(g, fn) { const p = g.attributes.position, c = new Float32Array(p.count * 3), v = new THREE.Vector3(), col = new THREE.Color(); for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); fn(v, col, i); c.set([col.r, col.g, col.b], i * 3); } g.setAttribute('color', new THREE.BufferAttribute(c, 3)); return g; }
const sm = g => { g.deleteAttribute('uv'); g.deleteAttribute('normal'); return mergeVertices(g, 1e-4); };
function strip(g) { if (g.index) g = g.toNonIndexed(); g.deleteAttribute('uv'); return g; }
// ống thon theo đường cong (bán kính đổi theo chiều dài)
export function tube(pts, r0, r1, seg = 8, flare = 0) { const curve = new THREE.CatmullRomCurve3(pts), n = Math.max(6, pts.length * 5), pos = [], idx = []; const fr = curve.computeFrenetFrames(n, false);
  for (let i = 0; i <= n; i++) { const t = i / n, p = curve.getPoint(t), N = fr.normals[i], B = fr.binormals[i]; let r = r0 + (r1 - r0) * t; r *= 1 + flare * Math.pow(1 - t, 6);
    for (let j = 0; j < seg; j++) { const a = j / seg * 6.2832, k = 1 + (vnoise(j * 1.7, t * 9) - .5) * .22; pos.push(p.x + (N.x * Math.cos(a) + B.x * Math.sin(a)) * r * k, p.y + (N.y * Math.cos(a) + B.y * Math.sin(a)) * r * k, p.z + (N.z * Math.cos(a) + B.z * Math.sin(a)) * r * k); } }
  for (let i = 0; i < n; i++) for (let j = 0; j < seg; j++) { const a = i * seg + j, b = i * seg + (j + 1) % seg, c = (i + 1) * seg + j, d = (i + 1) * seg + (j + 1) % seg; idx.push(a, c, b, b, c, d); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); return g; }
const bark = (g, base) => paint(strip(g), (v, c) => { const s = vnoise(v.x * 9, v.y * 2.2, v.z * 9); c.setRGB(base[0] * (.7 + s * .5), base[1] * (.7 + s * .5), base[2] * (.7 + s * .5)); });
// cụm lá: hình cầu chia nhỏ, đẩy lồi lõm bằng nhiễu
function clump(cx, cy, cz, r, R, hue, flat = .78) { const g = sm(new THREE.IcosahedronGeometry(r, 4)), p = g.attributes.position, v = new THREE.Vector3(); for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const n = fbm3(v.x * 1.6 + cx * 3, v.y * 1.6 + cy * 3, v.z * 1.6 + cz * 3, 4); const k = .62 + n * .85; p.setXYZ(i, cx + v.x * k, cy + v.y * k * flat, cz + v.z * k); }
  g.computeVertexNormals(); return paint(strip(g), (v2, c) => { const up = THREE.MathUtils.clamp((v2.y - cy) / (r * .9) * .5 + .5, 0, 1), n = fbm3(v2.x * 4, v2.y * 4, v2.z * 4, 3); c.setHSL(hue[0] + (n - .5) * .05, hue[1], hue[2] * (.55 + up * .55 + (n - .5) * .35)); }); }
export function broadleaf(seed, hue = [.27, .5, .22]) { const R = rng(seed), parts = []; const h = 3.2 + R() * 1.4, lean = (R() - .5) * .5;
  parts.push(bark(tube([new THREE.Vector3(0, 0, 0), new THREE.Vector3(lean * .3, h * .35, 0), new THREE.Vector3(lean * .7, h * .7, .1), new THREE.Vector3(lean, h, 0)], .24, .08, 9, 1.4), [.30, .22, .15]));
  const top = new THREE.Vector3(lean, h, 0), nb = 4 + (R() * 3 | 0);
  for (let i = 0; i < nb; i++) { const a = R() * 6.28 + i, up = .35 + R() * .5, len = 1.4 + R() * 1.4, s = new THREE.Vector3(lean * (.5 + R() * .4), h * (.55 + R() * .35), 0), e = new THREE.Vector3(s.x + Math.cos(a) * len, s.y + len * up, Math.sin(a) * len), mid = s.clone().lerp(e, .5).add(new THREE.Vector3(0, .25, 0));
    parts.push(bark(tube([s, mid, e], .07, .02, 6), [.28, .2, .14])); parts.push(clump(e.x, e.y + .35, e.z, 1.0 + R() * .7, R, hue)); }
  parts.push(clump(top.x, top.y + .9, top.z, 1.6 + R() * .5, R, hue)); return mergeGeometries(parts); }
// Forest bamboo is generated as distinct jointed culms and real leaf planes,
// not a tinted crown on a tree trunk. These are two illustrative silhouettes.
function culmClump(seed,slender){
  // Tre và nứa khác nhau thấy được từ xa: tre bụi chặt, thân to sẫm, ngọn cong vồng ra ngoài, lá từ lưng chừng thân,
  // gốc có cành tăm gai; nứa mọc thưa, thân mảnh thẳng, lóng dài, vỏ xanh xám phấn trắng, lá chỉ chùm ở ngọn.
  const R=rng(seed),parts=[];
  const P=slender
    ?{stems:7+Math.floor(R()*4),hh:6.4,rr:.034,curve:.32,pow:2,base:[.45,1.05],joint:.78,skin:[.21,.27,.22],ring:[.19,.16,.36],cull:.72,branches:5,twig:0,leaf:[.205,.42,.36],leafLen:.52,leafW:.07,lean:.10}
    :{stems:11+Math.floor(R()*5),hh:7.4,rr:.072,curve:1.55,pow:3,base:[.10,.38],joint:.42,skin:[.26,.52,.21],ring:[.24,.45,.15],cull:.44,branches:7,twig:6,leaf:[.27,.55,.20],leafLen:.46,leafW:.12,lean:0};
  function blade(base,dir,len,span,hue,sat,light){
    const side=new THREE.Vector3(-dir.z*.93,.16,dir.x*.93).normalize();
    const p=[...base.toArray()],mid=base.clone().addScaledVector(dir,len*.53),tip=base.clone().addScaledVector(dir,len);
    mid.y+=len*.10;tip.y-=len*.13;
    p.push(...mid.clone().addScaledVector(side,-span).toArray(),...mid.clone().add(new THREE.Vector3(0,span*.24,0)).toArray(),
      ...mid.clone().addScaledVector(side,span).toArray(),...tip.toArray());
    const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(p,3));g.setIndex([0,1,2,0,2,3,1,4,2,2,4,3]);g.computeVertexNormals();
    return paint(strip(g),(_,co,i)=>co.setHSL(hue+i%2*.012,sat,light+(i%3)*.013));
  }
  for(let i=0;i<P.stems;i++){
    const az=6.283*i/P.stems+R()*.7,dx=Math.cos(az),dz=Math.sin(az),base=P.base[0]+R()*(P.base[1]-P.base[0]),h=P.hh*(.66+.40*R());
    const reach=P.curve*(.6+R()*.8)+P.lean*h,r=P.rr*(.75+R()*.5),x=dx*base,z=dz*base;
    const q=t=>new THREE.Vector3(x+dx*reach*Math.pow(t,P.pow),h*t-(slender?0:.08*h*Math.pow(t,6)),z+dz*reach*Math.pow(t,P.pow));
    const shaft=tube([q(0),q(.25),q(.5),q(.72),q(.88),q(1)],r,r*(slender?.42:.25),7);
    const joints=Math.max(6,Math.floor(h/P.joint)),[sh,ss,sl]=P.skin;
    parts.push(paint(strip(shaft),(v,co)=>{const f=v.y/h*joints,joint=1-Math.min(1,Math.abs(f-Math.round(f))*18),bloom=slender?.04*Math.sin(v.y*3.1)+.03:0;
      co.setHSL(sh+.015*Math.sin(v.y),ss,sl+R()*.02+bloom+joint*(slender?.12:.07));}));
    for(let j=1;j<joints;j+=(slender?1:2)){
      const t=j/joints,k=r*(1-.6*t),ring=new THREE.CylinderGeometry(k*(slender?1.12:1.07),k*1.05,slender?.03:.024,7,1,true);
      ring.translate(...q(t).toArray());
      parts.push(paint(strip(ring),(_,co)=>co.setHSL(...P.ring)));
    }
    // tre: cành tăm có gai ở gốc, không lá
    for(let j=0;j<P.twig;j++){
      const ht=.05+.22*j/P.twig,from=q(ht),a=az+(R()-.5)*3;
      const end=from.clone().add(new THREE.Vector3(Math.cos(a)*.55,(R()-.2)*.25,Math.sin(a)*.55));
      parts.push(paint(strip(tube([from,from.clone().lerp(end,.5).add(new THREE.Vector3(0,.05,0)),end],r*.13,r*.03,3)),(_,co)=>co.setHSL(.09,.32,.26)));
    }
    for(let j=0;j<P.branches;j++){
      const ht=P.cull+(1-P.cull)*(.06+.88*j/P.branches),from=q(ht),a=az+(R()-.5)*2.45+j*.9;
      const stemL=(slender?.7:1.3)*(.55+R()*.62),u=new THREE.Vector3(Math.cos(a),(slender?.35:.09)+R()*.21,Math.sin(a)),end=from.clone().addScaledVector(u,stemL);
      end.y-=slender?.02:.16;
      parts.push(paint(strip(tube([from,from.clone().lerp(end,.53),end],r*.22,r*.03,4)),(_,co)=>co.setHSL(sh,ss*.8,sl*.9)));
      const n=slender?9:13;
      for(let k=0;k<n;k++){
        const t=.25+k/(n+5), root=from.clone().lerp(end,t),a2=a+((k%2)?1:-1)*(.42+R()*.6);
        root.y+=(R()-.5)*.14;
        const dir=new THREE.Vector3(Math.cos(a2),(slender?-.55:.25)*(R()-.2),Math.sin(a2)).normalize();
        const len=P.leafLen*(.6+R()*.8),dry=R()<.07,[lh,ls,ll]=P.leaf;
        parts.push(blade(root,dir,len,len*P.leafW,dry?.124:lh+R()*.03,dry?.46:ls,ll+R()*.1));
      }
    }
  }
  return mergeGeometries(parts);
}
export function bamboo(seed){return culmClump(seed,false);}
export function nua(seed){return culmClump(seed,true);}

export function pine(seed, hue = [.33, .42, .13]) { const R = rng(seed), parts = [], H = 7 + R() * 3.5, n = 8 + (R() * 3 | 0);
  parts.push(bark(tube([new THREE.Vector3(0, 0, 0), new THREE.Vector3((R() - .5) * .2, H * .5, 0), new THREE.Vector3((R() - .5) * .2, H, 0)], .22, .03, 8, 1.3), [.26, .19, .13]));
  for (let t = 0; t < n; t++) { const u = t / (n - 1), y0 = 1.6 + u * (H - 2.1), Rt = (1 - u) * 2.1 + .35, ph = R() * 6.28, A = 22, B = 4, pos = [], idx = [];
    for (let i = 0; i <= A; i++) { const a = i / A * 6.2832, lobe = .72 + .45 * Math.abs(Math.sin(a * (3.5 + (R() * 2 | 0) * .5) + ph)) + (vnoise(a * 3 + t, t) - .5) * .5;
      for (let j = 0; j <= B; j++) { const w = j / B, r = Rt * lobe * w, droop = .85 * Rt * w * w + (vnoise(a * 5, w * 4 + t) - .5) * .25 * w; pos.push(Math.cos(a + ph) * r, y0 + (1 - w) * .55 - droop, Math.sin(a + ph) * r); } }
    for (let i = 0; i < A; i++) for (let j = 0; j < B; j++) { const a = i * (B + 1) + j, b = a + 1, c = a + B + 1, d = c + 1; idx.push(a, b, c, b, d, c); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
    parts.push(paint(strip(g), (v, c) => { const rr = Math.hypot(v.x, v.z) / Rt, n = vnoise(v.x * 6, v.y * 6, v.z * 6); c.setHSL(hue[0] + (n - .5) * .04, hue[1], hue[2] * (.5 + rr * .55 + n * .35)); })); }
  return mergeGeometries(parts); }
export function palm(seed) { const R = rng(seed), parts = [], H = 4.6 + R() * 2, lean = (R() - .5) * 1.4; const top = new THREE.Vector3(lean, H, 0);
  parts.push(bark(tube([new THREE.Vector3(0, 0, 0), new THREE.Vector3(lean * .25, H * .5, .05), top], .16, .08, 8, 1), [.42, .34, .24]));
  const nf = 9 + (R() * 3 | 0); for (let i = 0; i < nf; i++) { const a = i / nf * 6.2832 + R() * .3, len = 2.6 + R() * 1.3, pos = [], idx = [], N = 14;
    for (let k = 0; k <= N; k++) { const u = k / N, x = Math.cos(a) * len * u, z = Math.sin(a) * len * u, y = H + .35 * Math.sin(Math.min(u * 1.6, 1) * 1.5) * len * .5 - Math.pow(u, 2) * len * .55, w = (.04 + .34 * Math.sin(Math.PI * Math.pow(u, .7))) * (k % 2 ? .78 : 1);
      const nx = -Math.sin(a), nz = Math.cos(a); pos.push(lean + x + nx * w, y - w * .25, z + nz * w, lean + x - nx * w, y - w * .25, z - nz * w); }
    for (let k = 0; k < N; k++) { const a0 = k * 2; idx.push(a0, a0 + 1, a0 + 2, a0 + 1, a0 + 3, a0 + 2); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); parts.push(paint(strip(g), (v, c) => { const n = vnoise(v.x * 5, v.y * 5, v.z * 5); c.setHSL(.27 + (n - .5) * .04, .55, .2 + (v.y - H + 1) * .04 + n * .06); })); }
  return mergeGeometries(parts); }
export function rock(seed, sq = 1) { const R = rng(seed), g = sm(new THREE.IcosahedronGeometry(1, 3)), p = g.attributes.position, v = new THREE.Vector3(), ax = [.8 + R() * .6, .5 + R() * .4, .8 + R() * .6];
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const n = fbm3(v.x * 1.7 + seed, v.y * 1.7, v.z * 1.7, 5), ridge = Math.abs(fbm3(v.x * 3 + 9, v.y * 3, v.z * 3, 3) - .5); const k = .55 + n * .8 - ridge * .25; p.setXYZ(i, v.x * k * ax[0], Math.max(v.y * k * ax[1] * sq, -.25), v.z * k * ax[2]); }
  g.computeVertexNormals(); return paint(strip(g), (v2, c) => { const n = fbm3(v2.x * 5, v2.y * 5, v2.z * 5, 4), moss = THREE.MathUtils.smoothstep(v2.y, .1, .6) * (fbm3(v2.x * 3 + 4, v2.z * 3, 1, 3) > .5 ? 1 : 0); c.setHSL(.09 + moss * .13, .08 + moss * .3, .30 + n * .2 - moss * .05); }); }
export function sandbag(seed) { const R = rng(seed), g = new THREE.SphereGeometry(1, 16, 10), p = g.attributes.position, v = new THREE.Vector3(); for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const k = 1 + (vnoise(v.x * 3 + seed, v.y * 3, v.z * 3) - .5) * .18; const s = Math.sign(v.y) * Math.pow(Math.abs(v.y), .7); p.setXYZ(i, v.x * .34 * k * (1 + (1 - Math.abs(v.y)) * .15), s * .105 * k, v.z * .17 * k); }
  g.computeVertexNormals(); return paint(strip(g), (v2, c) => { const n = vnoise(v2.x * 40, v2.y * 40, v2.z * 40); const mud = THREE.MathUtils.smoothstep(-v2.y, .1, .6); c.setHSL(.085 + n * .025 - mud * .02, .34 + mud * .06, .27 + n * .08 + THREE.MathUtils.clamp(v2.y * 1.2, -.08, .06) - mud * .07);   /* vải bố màu đất, đáy bao lấm bùn */ }); }
// đất: ảnh màu + ảnh pháp tuyến sinh từ nhiễu, có lá mục, sỏi, vệt cỏ
export function groundTex() { const S = 1024, c = document.createElement('canvas'); c.width = c.height = S; const x = c.getContext('2d'), r = rng(9), id = x.createImageData(S, S), h = new Float32Array(S * S);
  for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) { const u = i / S * 8, v = j / S * 8; let n = 0, a = .5, f = 1; for (let o = 0; o < 6; o++) { n += a * vnoise((u * f) % (8 * f) , (v * f) % (8 * f), o); a *= .5; f *= 2; } h[j * S + i] = n;
    const k = (j * S + i) * 4, m = vnoise(u * .7, v * .7, 3), t = .5 + n * .55; id.data[k] = (150 + m * 50) * t; id.data[k + 1] = (125 + m * 45) * t; id.data[k + 2] = (95 + m * 30) * t; id.data[k + 3] = 255; }
  x.putImageData(id, 0, 0); for (let i = 0; i < 2600; i++) { x.fillStyle = `hsla(${25 + r() * 20},${30 + r() * 30}%,${18 + r() * 28}%,${.35 + r() * .4})`; x.save(); x.translate(r() * S, r() * S); x.rotate(r() * 6.28); x.beginPath(); x.ellipse(0, 0, 2 + r() * 6, 1 + r() * 2.5, 0, 0, 6.29); x.fill(); x.restore(); }
  for (let i = 0; i < 1800; i++) { const v = 90 + r() * 120 | 0; x.fillStyle = `rgba(${v},${v - 6},${v - 18},.8)`; x.beginPath(); x.arc(r() * S, r() * S, .8 + r() * 2.2, 0, 6.29); x.fill(); }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16;
  const nd = new Uint8Array(S * S * 4); for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) { const dx = h[j * S + (i + 1) % S] - h[j * S + (i + S - 1) % S], dy = h[((j + 1) % S) * S + i] - h[((j + S - 1) % S) * S + i], k = (j * S + i) * 4; nd[k] = 128 + dx * 420; nd[k + 1] = 128 + dy * 420; nd[k + 2] = 235; nd[k + 3] = 255; }
  const nt = new THREE.DataTexture(nd, S, S); nt.wrapS = nt.wrapT = THREE.RepeatWrapping; nt.needsUpdate = true; nt.anisotropy = 16; return { map: t, normal: nt }; }
export function stone(seed) { const g = sm(new THREE.BoxGeometry(1, 1, 1, 7, 7, 7)), p = g.attributes.position, v = new THREE.Vector3(); for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const l = v.length() || 1, sph = v.clone().multiplyScalar(.62 / l * 1.0); v.lerp(sph, .22); const n = fbm3(v.x * 3 + seed, v.y * 3, v.z * 3, 4); v.multiplyScalar(.9 + n * .22); p.setXYZ(i, v.x, v.y, v.z); }
  g.computeVertexNormals(); return paint(strip(g), (v2, c) => { const n = fbm3(v2.x * 6, v2.y * 6, v2.z * 6, 4); c.setHSL(.08 + n * .03, .10 + n * .08, .10 + n * .10); }); }

// Dây leo rừng nhiệt đới: sợi thân gỗ rủ từ tán (độ võng kiểu xích), xoắn nhẹ, lá hình tim dọc sợi.
export function lianas(R,o,ground,blocked){
  const parts=[];let made=0;
  for(let t=0;made<o.vines&&t<o.vines*12;t++){
    const x=(R()-.5)*o.area[0],z=(R()-.5)*o.area[1];if(blocked(x,z))continue;
    const top=o.height[0]*.6+R()*(o.height[1]*.9-o.height[0]*.6),g0=ground(x,z),a=R()*6.283,span=1.2+R()*3.2;
    const ex=x+Math.cos(a)*span,ez=z+Math.sin(a)*span,reach=R()<.65?ground(ex,ez)+.05+R()*.3:g0+top*(.25+R()*.4);
    const pts=[];for(let i=0;i<=10;i++){const u=i/10,sag=Math.sin(u*Math.PI)*(.4+R()*.15)*span*.5,w=Math.sin(u*9+a)*.06;
      pts.push(new THREE.Vector3(x+(ex-x)*Math.pow(u,1.5)+w,g0+top+(reach-g0-top)*Math.pow(u,.8)-sag*(1-u),z+(ez-z)*Math.pow(u,1.5)-w));}
    const r=.018+R()*.03,hue=[.08+R()*.04,.32,.17+R()*.06];
    parts.push(paint(strip(tube(pts,r,r*.55,5)),(v,c)=>{const n=vnoise(v.x*6,v.y*6,v.z*6);c.setHSL(hue[0],hue[1],hue[2]*(.75+n*.5));}));
    const curve=new THREE.CatmullRomCurve3(pts),nl=6+(R()*10|0);
    for(let j=0;j<nl;j++){const u=.05+R()*.9,p=curve.getPoint(u),sz=.09+R()*.13,ang=R()*6.283,d=new THREE.Vector3(Math.cos(ang),-.35-R()*.4,Math.sin(ang)).normalize();
      const side=new THREE.Vector3(-d.z,0,d.x).normalize(),m=p.clone().addScaledVector(d,sz*.55),tip=p.clone().addScaledVector(d,sz);
      const gg=new THREE.BufferGeometry();gg.setAttribute('position',new THREE.Float32BufferAttribute([...p.toArray(),...m.clone().addScaledVector(side,sz*.42).toArray(),...tip.toArray(),...m.clone().addScaledVector(side,-sz*.42).toArray()],3));
      gg.setIndex([0,1,2,0,2,3]);gg.computeVertexNormals();const L=.18+R()*.12;parts.push(paint(strip(gg),(_,c)=>c.setHSL(.26+R()*.05,.48,L)));}
    made++;
  }
  return parts.length?mergeGeometries(parts):null;
}
