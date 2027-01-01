// Hiệu ứng phim cho «Truyện đời thường»: bóng tiếp xúc, tia nắng, hạt bay (lá, cánh hoa, mưa, bụi, đom đóm),
// đường nhựa có vết nứt, vũng nước soi gương, lá xuyên nắng. Mọi chuyển động tính từ giờ của phim (story.T),
// nên vẽ lại khung nào cũng ra đúng khung đó.
import * as THREE from 'three';
import { Reflector } from './life-reflector.js';

const CACHE = new Map();
function canvas(key, w, h, paint) {
  let c = CACHE.get(key);
  if (!c) { c = document.createElement('canvas'); c.width = w; c.height = h; paint(c.getContext('2d'), w, h); CACHE.set(key, c); }
  return c;
}
const rand = seed => () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;

// ---------- bóng tiếp xúc (dưới gầm bàn ghế, chân người, chân tường) ----------
const blobTex = () => new THREE.CanvasTexture(canvas('blob', 128, 128, (g, w, h) => {
  const r = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2); r.addColorStop(0, '#ffffff'); r.addColorStop(.45, '#b8b8b8'); r.addColorStop(1, '#000000'); g.fillStyle = r; g.fillRect(0, 0, w, h);
}));
export function blob(w, d, opacity = .5) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshBasicMaterial({ color: 0x000000, alphaMap: blobTex(), transparent: true, opacity, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 }));
  m.rotation.x = -Math.PI / 2; m.renderOrder = 1; return m;
}
export function contactShadows(group, { floor = .012, strength = .5, near = 99 } = {}) {
  const box = new THREE.Box3(), size = new THREE.Vector3(), mid = new THREE.Vector3(), add = [];
  group.updateMatrixWorld(true);
  for (const o of group.children) {
    if (o.isLight || o.userData.noShadow) continue;
    box.setFromObject(o); if (box.isEmpty()) continue;
    box.getSize(size); box.getCenter(mid);
    if (box.min.y > .09 || size.y < .12 || size.x > 2.9 || size.z > 2.4 || size.x < .1 || Math.abs(mid.z) > near) continue;
    const b = blob(size.x * 1.35 + .1, size.z * 1.35 + .12, strength); b.position.set(mid.x, floor, mid.z); add.push(b);
  }
  for (const b of add) group.add(b);
}
// bóng sẫm ở góc tường giáp sàn
export function wallShade(group, Z, width = 9) {
  const tex = new THREE.CanvasTexture(canvas('grad', 4, 128, (g, w, h) => { const r = g.createLinearGradient(0, 0, 0, h); r.addColorStop(0, '#000000'); r.addColorStop(1, '#ffffff'); g.fillStyle = r; g.fillRect(0, 0, w, h); }));
  const mat = new THREE.MeshBasicMaterial({ color: 0x000000, alphaMap: tex, transparent: true, opacity: .38, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1 });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(width, .55), mat); floor.rotation.x = Math.PI / 2; floor.material.side = THREE.DoubleSide; floor.position.set(0, .006, Z + .27); floor.userData.noShadow = true; group.add(floor);
}

// ---------- tia nắng ----------
function shaftMaterial(color, strength) {
  return new THREE.ShaderMaterial({
    uniforms: { uColor: { value: new THREE.Color(color) }, uK: { value: strength } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: 'uniform vec3 uColor; uniform float uK; varying vec2 vUv; void main(){ float edge = smoothstep(0., .22, vUv.x) * smoothstep(1., .78, vUv.x); float fall = pow(clamp(1. - vUv.y, 0., 1.), 1.35) * smoothstep(0., .08, vUv.y); float ray = .72 + .28 * sin(vUv.x * 31. + sin(vUv.x * 11.) * 3.); gl_FragColor = vec4(uColor * uK * edge * fall * ray, 1.); }',
    blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, side: THREE.DoubleSide, fog: false,
  });
}
// a, b: mép trên của tia; dir: hướng nắng đi (xuống dưới)
export function shaft(group, a, b, dir, length, color, strength, spread = 1.15) {
  const d = new THREE.Vector3(...dir).normalize().multiplyScalar(length), A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), half = B.clone().sub(A).multiplyScalar((spread - 1) / 2);
  const C = B.clone().add(d).add(half), D = A.clone().add(d).sub(half);
  const geo = new THREE.BufferGeometry().setFromPoints([A, B, C, A, C, D]);
  geo.setAttribute('uv', new THREE.Float32BufferAttribute([0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1], 2));
  const m = new THREE.Mesh(geo, shaftMaterial(color, strength)); m.renderOrder = 3; m.userData.noShadow = true; m.frustumCulled = false; group.add(m); return m;
}

// ---------- hạt bay ----------
const KINDS = {
  leaf: { w: .09, h: .11, fall: [.28, .55], sway: .45, spin: 2.4, colors: ['#e8862a', '#e0b030', '#c8542a'], lit: .9 },
  petal: { w: .045, h: .055, fall: [.18, .34], sway: .5, spin: 2.0, colors: ['#f8c8d8', '#fce8ee', '#f0a8c0'], lit: 1 },
  rain: { w: .006, h: .34, fall: [6.5, 8], sway: 0, spin: 0, colors: ['#b8cce0'], lit: .8, alpha: .38 },
  dust: { w: .007, h: .007, fall: [.012, .03], sway: .12, spin: 0, colors: ['#ffe8c0'], lit: 1, alpha: .55 },
  firefly: { w: .028, h: .028, fall: [-.05, .05], sway: .6, spin: 0, colors: ['#e8ff80'], lit: 2.6, alpha: .9 },
};
export function particles(group, story, kind, { count, box, seed = 5 }) {
  const K = KINDS[kind], R = rand(seed), [x0, x1, y0, y1, z0, z1] = box;
  const round = kind === 'dust' || kind === 'firefly';
  const leafShape = () => { const s = new THREE.Shape(); s.moveTo(0, -K.h / 2); s.quadraticCurveTo(K.w * .75, -K.h * .18, 0, K.h / 2); s.quadraticCurveTo(-K.w * .75, -K.h * .18, 0, -K.h / 2); return new THREE.ShapeGeometry(s, 6); };
  const geo = round ? new THREE.CircleGeometry(K.w, 8) : kind === 'rain' ? new THREE.PlaneGeometry(K.w, K.h) : leafShape();
  const start = new Float32Array(count * 3), move = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    start.set([x0 + R() * (x1 - x0), R(), z0 + R() * (z1 - z0)], i * 3);
    move.set([K.fall[0] + R() * (K.fall[1] - K.fall[0]), R() * 6.283, .6 + R() * .8], i * 3);
  }
  geo.setAttribute('aStart', new THREE.InstancedBufferAttribute(start, 3));
  geo.setAttribute('aMove', new THREE.InstancedBufferAttribute(move, 3));
  const time = { value: 0 };
  const mat = new THREE.MeshBasicMaterial({ color: 0xffffff, side: THREE.DoubleSide, transparent: K.alpha != null, opacity: K.alpha ?? 1, depthWrite: K.alpha == null });
  mat.onBeforeCompile = shader => {
    shader.uniforms.uT = time;
    shader.vertexShader = 'uniform float uT; attribute vec3 aStart; attribute vec3 aMove;\n' + shader.vertexShader.replace('#include <begin_vertex>', `
      float span = ${(y1 - y0).toFixed(3)};
      float y = ${y0.toFixed(3)} + mod(aStart.y * span - aMove.x * uT, span);
      float ph = aMove.y + uT * aMove.z;
      float a = ph * ${K.spin.toFixed(2)}, b = ph * ${(K.spin * .7).toFixed(2)};
      vec3 transformed = position;
      transformed.xz = mat2(cos(a), -sin(a), sin(a), cos(a)) * transformed.xz;
      transformed.yz = mat2(cos(b), -sin(b), sin(b), cos(b)) * transformed.yz;
      transformed += vec3(aStart.x + sin(ph) * ${K.sway.toFixed(2)}, y, aStart.z + cos(ph * .73) * ${(K.sway * .6).toFixed(2)});`);
  };
  mat.customProgramCacheKey = () => 'life-bits ' + kind + ' ' + y0 + ' ' + y1;
  const mesh = new THREE.InstancedMesh(geo, mat, count), m = new THREE.Matrix4(), c = new THREE.Color();
  for (let i = 0; i < count; i++) { mesh.setMatrixAt(i, m); mesh.setColorAt(i, c.set(K.colors[i % K.colors.length]).multiplyScalar(K.lit)); }
  mesh.frustumCulled = false; mesh.userData.noShadow = true; mesh.renderOrder = 4;
  mesh.onBeforeRender = () => { time.value = story.T || 0; };
  group.add(mesh); return mesh;
}

// ---------- đường nhựa: hạt sỏi, vết nứt nổi, chỗ ướt bóng ----------
function asphaltPaint(g, w, h) {
  const R = rand(91); g.fillStyle = '#4a4c50'; g.fillRect(0, 0, w, h);
  for (let i = 0; i < 26000; i++) { const v = 40 + R() * 100; g.fillStyle = `rgba(${v},${v},${v + 4},.55)`; g.fillRect(R() * w, R() * h, 1 + R() * 2.4, 1 + R() * 2.4); }
  for (let k = 0; k < 14; k++) {
    let x = R() * w, y = R() * h, a = R() * 7; g.strokeStyle = 'rgba(8,8,10,.85)'; g.lineWidth = 1 + R() * 2.2; g.beginPath(); g.moveTo(x, y);
    for (let s = 0; s < 22; s++) { a += (R() - .5) * 1.4; x += Math.cos(a) * 11; y += Math.sin(a) * 11; g.lineTo(x, y); }
    g.stroke();
  }
}
const puddlePaint = seed => (g, w, h) => {
  const R = rand(seed); g.fillStyle = '#000'; g.fillRect(0, 0, w, h);
  g.filter = 'blur(5px)'; g.fillStyle = '#fff';
  for (let i = 0; i < 9; i++) { const x = (.06 + R() * .88) * w, y = (.2 + R() * .62) * h, rx = 14 + R() * 40; for (let k = 0; k < 5; k++) { g.beginPath(); g.ellipse(x + (R() - .5) * rx * 1.5, y + (R() - .5) * rx * .5, rx * (.4 + R() * .6), rx * (.14 + R() * .2), 0, 0, 7); g.fill(); } }
  g.filter = 'none';
};
function normalOf(key, src, strength) {
  return canvas(key, src.width, src.height, g => {
    const w = src.width, h = src.height, s = src.getContext('2d').getImageData(0, 0, w, h).data, o = g.createImageData(w, h), H = (x, y) => s[(((y + h) % h) * w + ((x + w) % w)) * 4] / 255;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const dx = (H(x + 1, y) - H(x - 1, y)) * strength, dy = (H(x, y + 1) - H(x, y - 1)) * strength, l = Math.hypot(dx, dy, 1), i = (y * w + x) * 4;
      o.data[i] = (-dx / l * .5 + .5) * 255; o.data[i + 1] = (dy / l * .5 + .5) * 255; o.data[i + 2] = (1 / l * .5 + .5) * 255; o.data[i + 3] = 255;
    }
    g.putImageData(o, 0, 0);
  });
}
const tex = (c, rep, srgb) => { const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...rep); t.anisotropy = 16; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t; };
export function road(group, z, depth, { wet = false, night = false } = {}) {
  const base = canvas('asphalt', 512, 512, asphaltPaint), rep = [10, depth / 2.6];
  const mat = new THREE.MeshStandardMaterial({ map: tex(base, rep, true), normalMap: tex(normalOf('asphalt:n', base, 3), rep, false), color: night ? '#8090a8' : wet ? '#a8acb4' : '#d8d8d8', roughness: wet ? .38 : .92, envMapIntensity: wet ? 1.1 : .35 });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(26, depth), mat); m.rotation.x = -Math.PI / 2; m.position.set(0, .006, z); m.receiveShadow = true; m.userData.noShadow = true; group.add(m);
  const paint = new THREE.MeshStandardMaterial({ color: night ? '#a8a890' : '#e8e4d0', roughness: wet ? .3 : .7 });
  for (let x = -12; x < 12; x += 1.7) { const line = new THREE.Mesh(new THREE.PlaneGeometry(.85, .09), paint); line.rotation.x = -Math.PI / 2; line.position.set(x, .009, z); line.receiveShadow = true; line.userData.noShadow = true; group.add(line); }
  return m;
}
// vũng nước: gương phẳng thật (soi cây, đèn, người), chỉ hiện trong các vệt nước
export function puddles(group, story, { z, width, depth, seed = 3, ripples = false }) {
  const mask = tex(canvas('puddle' + (seed % 7), 1024, 256, puddlePaint(100 + seed % 7)), [1, 1], false);
  const shader = {
    uniforms: { color: { value: null }, tDiffuse: { value: null }, textureMatrix: { value: null }, uMask: { value: null }, uT: { value: 0 }, uRain: { value: 0 } },
    vertexShader: 'uniform mat4 textureMatrix; varying vec4 vUv; varying vec2 vM; void main(){ vM = uv; vUv = textureMatrix * vec4(position, 1.); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: `uniform vec3 color; uniform sampler2D tDiffuse; uniform sampler2D uMask; uniform float uT; uniform float uRain; varying vec4 vUv; varying vec2 vM;
      void main(){ float a = smoothstep(.22, .7, texture2D(uMask, vM).r); if (a < .01) discard; vec4 q = vUv;
        vec2 p = vM * vec2(90., 22.); q.xy += (.0006 + .0016 * uRain) * q.w * vec2(sin(p.x + uT * 2.3 + sin(p.y * 1.7)), cos(p.y * 1.3 + uT * 1.9));
        vec3 r = texture2DProj(tDiffuse, q).rgb; gl_FragColor = vec4(r * color * .85 + vec3(.045, .058, .075), a * .8); }`,
  };
  const mirror = new Reflector(new THREE.PlaneGeometry(width, depth), { textureWidth: 1024, textureHeight: 576, clipBias: .003, color: 0xb8c0cc, shader, multisample: 0 });
  mirror.material.uniforms.uMask.value = mask; mirror.material.uniforms.uRain.value = ripples ? 1 : 0; mirror.material.transparent = true; mirror.material.depthWrite = false;
  mirror.rotation.x = -Math.PI / 2; mirror.position.set(0, .014, z); mirror.userData.noShadow = true; mirror.renderOrder = 2;
  const draw = mirror.onBeforeRender;
  mirror.onBeforeRender = function (renderer, scene, camera, ...rest) {
    this.material.uniforms.uT.value = story.T || 0;
    if (!scene.overrideMaterial) draw.call(this, renderer, scene, camera, ...rest);
  };
  group.add(mirror); (story.lifeMirrors = story.lifeMirrors || []).push(mirror); return mirror;
}

// ---------- lá xuyên nắng: nhìn ngược nắng thì tán lá sáng lên ----------
export function leafGlow(shader) {
  shader.fragmentShader = shader.fragmentShader.replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
#if NUM_DIR_LIGHTS > 0
 { float back = pow(clamp(dot(geometryViewDir, -directionalLights[0].direction), 0.0, 1.0), 2.0);
   reflectedLight.indirectDiffuse += diffuseColor.rgb * directionalLights[0].color * (0.05 + back * 0.16); }
#endif`);
}
