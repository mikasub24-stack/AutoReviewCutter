// Live3D «hoạt hình 2,5D» (thử nghiệm): cùng cảnh 3D, cùng máy quay, nhưng vẽ như tranh hoạt hình —
// vật liệu tô màu theo bậc (MeshToonMaterial, 3 nấc sáng / tối), trời chuyển màu phẳng theo giờ trong ngày, đèn trời bù khi bỏ ánh sáng ảnh HDRI,
// và một lượt hậu kỳ vẽ nét viền mực theo mép màu / mép sâu rồi gom màu cho phẳng. Bật bằng timeline.look === 'toon' hoặc ?toon=1.
import * as THREE from 'three';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';

const SKY = { morning: ['#f2a676', '#f8d7a6'], day: ['#7fb6df', '#d5ebf2'], evening: ['#7a6596', '#f3b487'], night: ['#0e1733', '#2f3d66'] };
let ramp = null;
function gradientMap() {
  if (ramp) return ramp;
  const d = new Uint8Array([70, 70, 70, 255, 160, 160, 160, 255, 255, 255, 255, 255]);   // 3 nấc: tối / giữa / sáng
  ramp = new THREE.DataTexture(d, 3, 1, THREE.RGBAFormat); ramp.minFilter = ramp.magFilter = THREE.NearestFilter; ramp.needsUpdate = true; return ramp;
}
const cache = new WeakMap();
// Màu trung bình của ảnh vân (đá nứt, vải...): hoạt hình tô phẳng một màu, không vẽ vân ảnh.
const avgCache = new WeakMap();
function avgColor(tex) {
  const img = tex && tex.image; if (!img || !(img.width > 0)) return null;
  if (avgCache.has(img)) return avgCache.get(img);
  let c = null; try { const cv = document.createElement('canvas'); cv.width = cv.height = 8; const x = cv.getContext('2d'); x.drawImage(img, 0, 0, 8, 8); const d = x.getImageData(0, 0, 8, 8).data; let r = 0, g = 0, b = 0, n = 0; for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 128) { r += d[i]; g += d[i + 1]; b += d[i + 2]; n++; } if (n) c = new THREE.Color().setRGB(r / n / 255, g / n / 255, b / n / 255, THREE.SRGBColorSpace); } catch { }
  avgCache.set(img, c); return c;
}
const plainHook = THREE.Material.prototype.onBeforeCompile;
function toonOf(m) {
  if (!m || m.userData.__toon || !(m.isMeshStandardMaterial || m.isMeshPhysicalMaterial || m.isMeshLambertMaterial || m.isMeshPhongMaterial)) return m;
  if (m.onBeforeCompile !== plainHook) return m;      // vật liệu có shader riêng (đất trộn cỏ/đá, nước...) giữ nguyên; lượt hậu kỳ làm phẳng sau
  if (cache.has(m)) return cache.get(m);
  const keepMap = m.transparent || m.alphaTest > 0 || m.userData.keepMap;      // lá cây, khói, chữ trên cờ: cần ảnh để có hình
  const col = m.color ? m.color.clone() : new THREE.Color(1, 1, 1); if (m.map && !keepMap) { const a = avgColor(m.map); if (a) col.multiply(a); }
  const t = new THREE.MeshToonMaterial({ color: col, map: keepMap ? m.map : null, gradientMap: gradientMap(), transparent: m.transparent, opacity: m.opacity, alphaTest: m.alphaTest, side: m.side, vertexColors: m.vertexColors, depthWrite: m.depthWrite, emissive: m.emissive ? m.emissive.clone() : 0x000000, emissiveMap: m.emissiveMap || null, emissiveIntensity: m.emissiveIntensity ?? 1, alphaMap: m.alphaMap || null });
  t.userData.__toon = true; cache.set(m, t); return t;
}
// Đổi vật liệu mọi lưới trong cảnh (gọi mỗi khung: vật mới sinh ra như khói, tên bay cũng được đổi; vật đã đổi thì bỏ qua rất nhanh).
export function applyToon(scene) {
  scene.traverse(o => {
    if (!o.isMesh || o.userData.__toonDone === o.material) return;
    o.material = Array.isArray(o.material) ? o.material.map(toonOf) : toonOf(o.material); o.userData.__toonDone = o.material;
  });
}
const skyCache = {};
export function toonSky(scene, tod) {
  const key = SKY[tod] ? tod : 'day';
  if (!skyCache[key]) { const cv = document.createElement('canvas'); cv.width = 4; cv.height = 256; const c = cv.getContext('2d'), g = c.createLinearGradient(0, 0, 0, 256); g.addColorStop(0, SKY[key][0]); g.addColorStop(.75, SKY[key][1]); g.addColorStop(1, SKY[key][1]); c.fillStyle = g; c.fillRect(0, 0, 4, 256); const tx = new THREE.CanvasTexture(cv); tx.colorSpace = THREE.SRGBColorSpace; skyCache[key] = tx; }
  scene.background = skyCache[key];
  if (scene.fog && scene.fog.color) scene.fog.color.set(SKY[key][1]);
  if (!scene.userData.__toonHemi) { const h = new THREE.HemisphereLight(0xfff4e0, 0x6a5a4a, 1.1); h.name = 'toonHemi'; scene.add(h); scene.userData.__toonHemi = h; }
}
// Hậu kỳ làm phẳng (Kuwahara): mỗi điểm lấy màu của góc ít lốm đốm nhất quanh nó → mảng màu phẳng, giữ mép sắc như tranh tô.
export function flatPass(W, H, R = 6) {
  return new ShaderPass({
    uniforms: { tDiffuse: { value: null }, uPx: { value: new THREE.Vector2(1 / W, 1 / H) } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `uniform sampler2D tDiffuse; uniform vec2 uPx; varying vec2 vUv;
      void main(){ vec3 m[4]; vec3 s[4]; for (int k = 0; k < 4; k++) { m[k] = vec3(0.); s[k] = vec3(0.); }
        for (int j = 0; j <= ${R}; j++) for (int i = 0; i <= ${R}; i++) {
          vec3 a = texture2D(tDiffuse, vUv + vec2(-i, -j) * uPx).rgb; m[0] += a; s[0] += a * a;
          vec3 b = texture2D(tDiffuse, vUv + vec2(i, -j) * uPx).rgb; m[1] += b; s[1] += b * b;
          vec3 c = texture2D(tDiffuse, vUv + vec2(-i, j) * uPx).rgb; m[2] += c; s[2] += c * c;
          vec3 d = texture2D(tDiffuse, vUv + vec2(i, j) * uPx).rgb; m[3] += d; s[3] += d * d; }
        float n = float((${R} + 1) * (${R} + 1)), best = 1e9; vec3 outc = m[0] / n;
        for (int k = 0; k < 4; k++) { vec3 mu = m[k] / n, v = abs(s[k] / n - mu * mu); float vv = v.r + v.g + v.b; if (vv < best) { best = vv; outc = mu; } }
        gl_FragColor = vec4(outc, 1.); }`
  });
}
// Hậu kỳ: nét mực ở chỗ màu đổi gắt (Sobel trên độ sáng) + gom màu thành ít bậc → mặt phẳng như tranh vẽ.
export function inkPass(W, H) {
  return new ShaderPass({
    uniforms: { tDiffuse: { value: null }, uPx: { value: new THREE.Vector2(1 / W, 1 / H) }, uInk: { value: .55 }, uSteps: { value: 7 } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `uniform sampler2D tDiffuse; uniform vec2 uPx; uniform float uInk; uniform float uSteps; varying vec2 vUv;
      float L(vec2 o){ vec3 c = texture2D(tDiffuse, vUv + o * uPx).rgb; return dot(pow(max(c, 0.), vec3(1. / 2.2)), vec3(.299, .587, .114)); }
      void main(){
        float tl = L(vec2(-1., 1.)), t = L(vec2(0., 1.)), tr = L(vec2(1., 1.)), l = L(vec2(-1., 0.)), r = L(vec2(1., 0.)), bl = L(vec2(-1., -1.)), b = L(vec2(0., -1.)), br = L(vec2(1., -1.));
        float gx = -tl - 2. * l - bl + tr + 2. * r + br, gy = -tl - 2. * t - tr + bl + 2. * b + br, e = sqrt(gx * gx + gy * gy);
        vec3 c = pow(max(texture2D(tDiffuse, vUv).rgb, 0.), vec3(1. / 2.2));
        { float l = dot(c, vec3(.299, .587, .114)), q = floor(l * uSteps + .5) / uSteps; c *= mix(1., q / max(l, .001), .35); }   // gom độ sáng (không gom từng kênh màu: gom từng kênh làm xám ngả hồng / xanh)
        float ink = smoothstep(.30, .55, e) * uInk;
        c = mix(c, vec3(.11, .09, .08), ink);
        gl_FragColor = vec4(pow(c, vec3(2.2)), 1.); }`
  });
}
