// Biển thật: sóng nhiều tầng (dịch chuyển đỉnh), pháp tuyến sóng nhỏ chạy hai hướng, phản chiếu trời, nước nông ven bờ
import * as THREE from 'three';
function waveNormal(S = 512, seed = 3) {
  const c = document.createElement('canvas'); c.width = c.height = S; const x = c.getContext('2d'), id = x.createImageData(S, S), h = new Float32Array(S * S);
  let st = seed * 9301 + 49297; const r = () => (st = (st * 9301 + 49297) % 233280) / 233280;
  const ph = []; for (let k = 0; k < 16; k++) { const a = r() * 6.283, f = 2 + Math.floor(r() * 12); ph.push([Math.round(Math.cos(a) * f) || 1, Math.round(Math.sin(a) * f), r() * 6.283, .5 / (1 + f * .22)]); }
  for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) { let s = 0; for (const [fx, fy, p, am] of ph) s += Math.sin((i / S * fx + j / S * fy) * 6.283 + p) * am; h[j * S + i] = s; }
  for (let j = 0; j < S; j++) for (let i = 0; i < S; i++) { const dx = h[j * S + (i + 1) % S] - h[j * S + (i + S - 1) % S], dy = h[((j + 1) % S) * S + i] - h[((j + S - 1) % S) * S + i]; const n = new THREE.Vector3(-dx * 1.5, -dy * 1.5, 1).normalize(), o = (j * S + i) * 4; id.data[o] = (n.x * .5 + .5) * 255; id.data[o + 1] = (n.y * .5 + .5) * 255; id.data[o + 2] = (n.z * .5 + .5) * 255; id.data[o + 3] = 255; }
  x.putImageData(id, 0, 0); const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 16; return t;
}
export function makeOcean(scene, { size = 1600, y = 0, color = '#0f3243', wave = .55, scale = 26, seg = 320 } = {}) {
  const nA = waveNormal(512, 3), nB = waveNormal(512, 11); nA.repeat.set(size / scale, size / scale); nB.repeat.set(size / scale * 2.7, size / scale * 2.7);
  const m = new THREE.MeshPhysicalMaterial({ color, roughness: .12, metalness: 0, clearcoat: .35, clearcoatRoughness: .12, envMapIntensity: .75, normalMap: nA, normalScale: new THREE.Vector2(1.2, 1.2), transparent: true, opacity: .97 });
  const U = { uT: { value: 0 }, uA: { value: wave } };
  m.onBeforeCompile = sh => { sh.uniforms.uT = U.uT; sh.uniforms.uA = U.uA; sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nuniform float uT; uniform float uA;\nfloat wv(vec2 p,float t){return sin(p.x*.11+t*.8)*.55+sin(p.y*.09-t*.65+1.3)*.4+sin((p.x+p.y)*.23+t*1.5)*.2+sin((p.x-p.y)*.5+t*2.1)*.08;}').replace('#include <begin_vertex>', '#include <begin_vertex>\nvec2 wp=(modelMatrix*vec4(transformed,1.)).xz; transformed.y+=wv(wp,uT)*uA;'); };
  const g = new THREE.PlaneGeometry(size, size, seg, seg); g.rotateX(-Math.PI / 2); const o = new THREE.Mesh(g, m); o.position.y = y; o.receiveShadow = true; o.frustumCulled = false; scene.add(o);
  return { mesh: o, update: (d, T) => { U.uT.value = T; nA.offset.set(T * .012, T * .007); nB.offset.set(-T * .009, T * .011); }, height: (x, z, T) => (Math.sin(x * .11 + T * .8) * .55 + Math.sin(z * .09 - T * .65 + 1.3) * .4 + Math.sin((x + z) * .23 + T * 1.5) * .2 + Math.sin((x - z) * .5 + T * 2.1) * .08) * wave + y };
}
