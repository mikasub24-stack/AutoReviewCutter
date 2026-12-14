import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
export function makePost(renderer, scene, cam, W, H) {
const comp = new EffectComposer(renderer, new THREE.WebGLRenderTarget(W, H, { samples: +(new URLSearchParams(location.search).get('ms') ?? 4), type: THREE.HalfFloatType })); comp.setSize(W, H); comp.addPass(new RenderPass(scene, cam));
const bokeh = new BokehPass(scene, cam, { focus: 6, aperture: .00005, maxblur: .006 }); bokeh.enabled = false; comp.addPass(bokeh);

const grade = new ShaderPass({ uniforms: { tDiffuse: { value: null }, uT: { value: 0 }, uAsp: { value: W / H } }, vertexShader: 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
  fragmentShader: `uniform sampler2D tDiffuse; uniform float uT; uniform float uAsp; varying vec2 vUv;
  float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233)) + uT * 37.7) * 43758.5453); }
  void main(){ vec2 c = vUv - .5; float r = dot(c * vec2(uAsp, 1.), c * vec2(uAsp, 1.)); vec2 o = c * 0.;
    vec2 px = vec2(1. / 1280., 1. / 720.); vec3 col = vec3(texture2D(tDiffuse, vUv + o).r, texture2D(tDiffuse, vUv).g, texture2D(tDiffuse, vUv - o).b); vec3 bl = (texture2D(tDiffuse, vUv + px * vec2(1., 0.)).rgb + texture2D(tDiffuse, vUv - px * vec2(1., 0.)).rgb + texture2D(tDiffuse, vUv + px * vec2(0., 1.)).rgb + texture2D(tDiffuse, vUv - px * vec2(0., 1.)).rgb) * .25; col += (col - bl) * .55;
    float l = dot(col, vec3(.2126, .7152, .0722));
    float gr = max(0., col.g - max(col.r, col.b)); col.g -= gr * .42; col.r += gr * .12; col.b -= gr * .04;
    l = dot(col, vec3(.2126, .7152, .0722)); col = mix(vec3(l), col, .80);
    col = col / (1. + col * .12);
    col = mix(col * vec3(.92, 1.0, 1.06), col * vec3(1.06, 1.0, .92), smoothstep(.1, .8, l));
    col = (col - .5) * 1.08 + .5;
    col = pow(max(col, 0.), vec3(1.06)) * 1.0;
    { float lm = dot(col, vec3(.2126, .7152, .0722)), kn = .62; if (lm > kn) { float nl = kn + (lm - kn) / (1. + (lm - kn) * 2.6); col *= nl / lm; } }   /* vai sáng mềm như phim: trời, nước, áo sáng không bị cháy trắng */
    col *= 1. - .18 * smoothstep(.3, .95, r * 1.5);
    
    gl_FragColor = vec4(max(col, 0.), 1.); }` }); comp.addPass(grade); comp.addPass(new OutputPass());
  return { comp, grade, bokeh };
}
