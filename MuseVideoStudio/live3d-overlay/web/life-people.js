// Người thật cho «Truyện đời thường»: mô hình Microsoft Rocketbox (giấy phép MIT) mượn nguyên chuyển động của khung h01.
// h01 vẫn đi, ngồi, quay đầu như cũ nhưng được ẩn đi; mỗi khung hình chép tư thế của nó sang người thật.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js';
import { clothTint, tintGLSL } from './life-variety.js';
import { blob } from './life-fx.js';
import { setupActing, act } from './life-acting.js';
import { setupGait, gait } from './life-gait.js';

// vai -> mô hình (chọn theo mã nhân vật khi một vai có nhiều mô hình), chiều cao (m), độ còng lưng, kính
export const CAST = {
  elder_man: [{ file: 'elder_man', height: 1.73, stoop: 1 }],
  elder_woman: [{ file: 'elder_woman', height: 1.62, stoop: 1.15, glasses: false }],
  man: [{ file: 'man', height: 1.78 }], woman: [{ file: 'woman', height: 1.66 }],
  young_man: [{ file: 'young_man', height: 1.79 }], young_woman: [{ file: 'young_woman', height: 1.66 }],
  friend: [{ file: 'man', height: 1.76 }, { file: 'woman', height: 1.65 }],
  colleague: [{ file: 'colleague', height: 1.75 }, { file: 'young_woman', height: 1.66 }],
  clerk: [{ file: 'clerk', height: 1.66 }, { file: 'young_man', height: 1.76 }],
  child: [{ file: 'girl', height: 1.2 }, { file: 'boy', height: 1.22 }],
};
const hash = s => Array.from(String(s)).reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);
export const pickLook = (role, id) => { const list = CAST[role]; return list ? list[hash(id) % list.length] : null; };

// xương h01 (Mixamo) -> xương Rocketbox (3ds Max Biped); cột 3: xương con dùng để bù khác biệt giữa dáng chữ T và chữ A
const PAIRS = [['Hips', 'Pelvis', null], ['Spine', 'Spine', 'Spine1'], ['Spine1', 'Spine1', 'Spine2'], ['Spine2', 'Spine2', 'Neck'], ['Neck', 'Neck', 'Head'], ['Head', 'Head', null]];
for (const [S, s] of [['Left', 'L'], ['Right', 'R']]) {
  PAIRS.push([S + 'Shoulder', s + '_Clavicle', S + 'Arm'], [S + 'Arm', s + '_UpperArm', S + 'ForeArm'], [S + 'ForeArm', s + '_Forearm', S + 'Hand'], [S + 'Hand', s + '_Hand', S + 'HandMiddle1']);
  ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky'].forEach((f, i) => PAIRS.push(
    [S + 'Hand' + f + '1', s + '_Finger' + i, S + 'Hand' + f + '2'], [S + 'Hand' + f + '2', s + '_Finger' + i + '1', S + 'Hand' + f + '3'], [S + 'Hand' + f + '3', s + '_Finger' + i + '2', 'prev']));
  PAIRS.push([S + 'UpLeg', s + '_Thigh', S + 'Leg'], [S + 'Leg', s + '_Calf', S + 'Foot'], [S + 'Foot', s + '_Foot', null], [S + 'ToeBase', s + '_Toe0', null]);
}
const STOOP = { Spine1: .03, Spine2: .07, Neck: .06, Head: 0 };

export async function loadPeople(tl, base = './assets/people/') {
  if (!tl || tl.era || tl.look === 'toon') return null;
  const files = new Set();
  for (const s of tl.scenes || []) { if (s.war) continue; for (const a of s.actors || []) { const look = pickLook(a.role, a.id); if (look) files.add(look.file); } }
  const models = {};
  for (const f of files) {
    try { const r = await fetch(base + f + '.glb'); if (r.ok) models[f] = await new GLTFLoader().parseAsync(await r.arrayBuffer(), './'); }
    catch (e) { console.warn('Live3D: không nạp được người «' + f + '»: ' + e.message); }
  }
  return Object.keys(models).length ? new People(models) : null;
}

// Đèn riêng cho người: nâng vùng tối của da, quần áo (mũ < 1) và hắt sáng từ phía máy quay (mặt nào quay về máy thì sáng hơn,
// nên vẫn nổi khối). Chỉ vật liệu của người đổi, phòng phía sau giữ nguyên.
function brighten(m, lift, glow, tint) {
  m.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <map_fragment>', `#include <map_fragment>${tint ? tintGLSL(tint) : ''}\n diffuseColor.rgb = pow(max(diffuseColor.rgb, vec3(0.)), vec3(${lift.toFixed(3)}));\n diffuseColor.rgb = max(mix(vec3(dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722))), diffuseColor.rgb, 1.16), vec3(0.));`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>\n totalEmissiveRadiance += diffuseColor.rgb * ${glow.toFixed(3)} * (0.35 + 0.65 * clamp(dot(normal, normalize(vViewPosition)), 0.0, 1.0));`);
  };
  m.customProgramCacheKey = () => 'life-person ' + lift.toFixed(3) + ' ' + glow.toFixed(3) + ' ' + (tint || '');
}

const find = (root, name) => root.getObjectByName(name);
const V = () => new THREE.Vector3(), Q = () => new THREE.Quaternion();

class People {
  constructor(models) { this.models = models; this.srcRest = null; }

  // tư thế gốc của h01 lấy từ ma trận liên kết (không phụ thuộc hoạt ảnh đang chạy)
  restOfSource(gltf) {
    if (this.srcRest) return this.srcRest;
    const rest = new Map();
    gltf.scene.traverse(o => {
      if (!o.isSkinnedMesh) return;
      o.skeleton.bones.forEach((b, i) => {
        if (rest.has(b.name)) return;
        const m = o.skeleton.boneInverses[i].clone().invert(), p = V(), q = Q(), s = V(); m.decompose(p, q, s);
        rest.set(b.name, { p, q });
      });
    });
    return (this.srcRest = rest);
  }

  attach(story, a, row) {
    const look = pickLook(row.role, row.id), g = look && this.models[look.file];
    if (!g) return;
    const src = this.restOfSource(story.gltf), body = cloneSkinned(g.scene);
    body.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(g.scene), height = box.max.y - box.min.y;
    const k = look.height / (height || 1.75);
    const rest = new Map();
    body.traverse(o => { if (o.isBone) { const p = o.getWorldPosition(V()), q = o.getWorldQuaternion(Q()); rest.set(o.name, { p, q }); } });
    const links = [];
    const adjOf = new Map();
    for (const [from, to, child] of PAIRS) {
      const sb = find(a.m, 'mixamorig' + from), tb = find(body, 'Bip01_' + to), sr = src.get('mixamorig' + from), tr = rest.get('Bip01_' + to);
      if (!sb || !tb || !sr || !tr) continue;
      let adj = Q();
      if (child === 'prev') adj = (links.length ? links[links.length - 1].adj : Q()).clone();
      else if (child && !/^(Spine|Neck)/.test(from)) {   // lưng, cổ giữ độ cong của chính người đó: ép theo h01 thì gù lưng, rụt cổ
        const sc = src.get('mixamorig' + child), pair = PAIRS.find(x => x[0] === child), tc = pair ? rest.get('Bip01_' + pair[1]) : null;
        if (sc && tc) adj.setFromUnitVectors(tc.p.clone().sub(tr.p).normalize(), sc.p.clone().sub(sr.p).normalize());
      }
      adjOf.set(from, adj);
      links.push({ from, sb, tb, restLocal: tb.quaternion.clone(), adj, srcRestInv: sr.q.clone().invert(), tgtRest: adj.clone().multiply(tr.q), thigh: /UpLeg$/.test(from) ? tr.p.clone() : null });
    }
    if (!links.length || links[0].from !== 'Hips') return;
    // Người hay đứng ngược sáng (nắng chiếu từ cửa sổ phía sau): cho da, quần áo sáng thêm, cảnh phía sau giữ nguyên.
    const glow = story.lifeIndoor ? ({ night: .3, evening: .4 }[story.lifeTod] ?? .44) : ({ night: .22, evening: .25 }[story.lifeTod] ?? .24);   // ngoài trời đã sáng sẵn
    body.traverse(o => {
      if (!o.isMesh) return;
      o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false;
      const fix = mt => {
        const m = mt.clone(); m.metalness = 0; m.envMapIntensity = .8;
        const hair = /opacity/i.test(m.name);
        if (m.map) brighten(m, hair ? .9 : .62, hair ? glow * .3 : glow, /body/i.test(m.name) ? clothTint(story.videoSeed || 1, row.id, story.videoLook?.outfits?.[row.id]) : null);
        if (/opacity/i.test(m.name)) { m.transparent = true; m.alphaTest = .04; m.depthWrite = false; m.side = THREE.DoubleSide; m.roughness = .75; }   // sợi tóc mảnh: hòa trộn mới không vằn
        return m;
      };
      o.material = Array.isArray(o.material) ? o.material.map(fix) : fix(o.material);
    });
    if (look.glasses) addGlasses(body, rest);
    body.scale.setScalar(k);
    const foot = blob(.62, .62, .5); a.root.add(foot);
    a.m.traverse(o => { if (o.isSkinnedMesh) o.visible = false; });
    a.root.add(body);
    const hips = src.get('mixamorigHips'), pelvis = rest.get('Bip01_Pelvis');
    a.person = {
      foot, body, links, k, stoop: look.stoop || 0, hipsRest: hips.p.clone(), pelvisRest: pelvis.p.clone(), 
      update: story2 => this.update(story2, a), legs: null, T: 0, by: Object.fromEntries(links.map(l => [l.from, l])), kneeY: rest.get('Bip01_L_Calf').p.y,
    };
    setupActing(a.person, body, row.id);
    setupGait(a.person, body, rest, /^elder/.test(row.role || ''));
    a.fade = .8;   /* đổi dáng chậm rãi, không bật sang dáng mới */
    a.m.updateMatrixWorld(true);
  }

  update(story, a) {
    const P = a.person, body = P.body;
    a.root.updateMatrixWorld(true);
    const srcInv = a.m.getWorldQuaternion(Q()).invert(), bodyQ = body.getWorldQuaternion(Q()), bodyInv = bodyQ.clone().invert();
    let pelvisDelta = null;
    // Clip đứng của h01 bị khuỵu gối sẵn (cảnh chiến tranh cũng phải sửa): đứng thì duỗi thẳng chân, đi thì bớt khuỵu.
    const dt = Math.max(0, (story.T || 0) - P.T); P.T = story.T || 0;
    const low = /sit|kneel|crouch|lie|prone|crawl|duck|pick|get_up|roll/.test(a.cur || '');
    const aim = low ? 0 : a.walking ? .42 : 1;
    const rate = a.trans ? 1.5 : 3;   // đứng lên, ngồi xuống thì chân và hông đi thong thả, khởi động êm
    P.legs = P.legs == null || dt <= 0 || dt > .5 ? aim : P.legs + THREE.MathUtils.clamp(aim - P.legs, -dt * rate, dt * rate);
    const soft = P.legs * P.legs * (3 - 2 * P.legs);
    // Các clip của h01 xoay lệch thân trên khoảng 55 độ so với hướng đi / ngồi của chân: xoay thân, đầu, tay về thẳng hướng.
    const sideYaw = (l, r) => { const L = P.by[l], R = P.by[r]; if (!L || !R) return 0; const v = L.sb.getWorldPosition(V()).sub(R.sb.getWorldPosition(V())).applyQuaternion(srcInv); return Math.atan2(-v.z, v.x); };
    const twist = (sideYaw('LeftUpLeg', 'RightUpLeg') + sideYaw('LeftArm', 'RightArm')) / 2;
    const fix = Q().setFromAxisAngle(new THREE.Vector3(0, 1, 0), -twist);
    for (const L of P.links) {
      const q = srcInv.clone().multiply(L.sb.getWorldQuaternion(Q()));          // tư thế h01 trong hệ của nhân vật
      const d = q.multiply(L.srcRestInv);                                       // đã xoay bao nhiêu so với dáng gốc
      const want = d.clone().multiply(L.tgtRest);
      const leg = /(UpLeg|Leg|Foot|ToeBase)$/.test(L.from);
      if (!leg) want.premultiply(fix);
      const mv = P.gait ? P.gait.move : 0;   // đang đi: lưng thẳng theo người thật, không theo dáng khom của h01
      const straight = Math.max(mv, low ? 0 : .65);   // đứng thì thân cũng gần thẳng như lúc đi: dừng chân không chúi người ra trước
      if (straight > 0 && /^(Spine|Spine1|Spine2|Neck|Head|LeftShoulder|RightShoulder)$/.test(L.from)) want.slerp(L.tgtRest, straight);
      const loose = /hold|cup|sip|phone|letter|menu|cane|bag/.test(a.cur || '') ? mv : Math.max(mv, .8);   // không cầm gì thì bàn tay buông tự nhiên, không xoè như vuốt
      if (loose > 0 && /Hand/.test(L.from)) want.slerp(d.identity().multiply(L.tb.parent.getWorldQuaternion(Q()).premultiply(bodyInv)).multiply(L.restLocal), loose);
      const s = P.stoop && STOOP[L.from];
      if (s) want.premultiply(Q().setFromAxisAngle(new THREE.Vector3(1, 0, 0), s * P.stoop * (1 - .6 * mv)));
      if (P.legs > 0 && leg) want.slerp(L.tgtRest, soft);
      else if (P.legs > 0 && L.from === 'Hips') want.slerp(L.tgtRest, soft * .7);
      const parent = L.tb.parent;
      const parentQ = bodyInv.clone().multiply(parent.getWorldQuaternion(Q()));
      L.tb.quaternion.copy(parentQ.invert().multiply(want));
      if (L.from === 'Hips') {
        pelvisDelta = want.clone().multiply(L.tgtRest.clone().invert());
        const now = a.m.worldToLocal(L.sb.getWorldPosition(V()));
        const r = P.pelvisRest.y / (P.hipsRest.y || 1);
        const moved = now.clone().sub(P.hipsRest).applyQuaternion(fix).multiplyScalar(r).add(P.pelvisRest);
        // đứng thì theo chiều dài chân của người thật; ngồi thì theo đúng mặt ghế mà h01 đang ngồi
        const standing = THREE.MathUtils.smoothstep(now.y / (P.hipsRest.y || 1), .62, .95);
        const seatY = now.y * a.m.scale.y / P.k;
        moved.y = THREE.MathUtils.lerp(seatY, moved.y, standing);
        const seated = a.lifeSeat && /sit/.test(a.cur || '');   // hông sát mặt ghế (trẻ con ngồi cao hơn đầu gối)
        if (seated) P.seatY = (Math.max(P.kneeY * P.k, .46) + .025 + (a.baseY || 0) - a.root.position.y) / P.k;
        P.seatW = dt <= 0 || dt > .5 || P.seatScene !== a ? (seated ? 1 : 0) : THREE.MathUtils.clamp(P.seatW + (seated ? dt : -dt) / .45, 0, 1);   // đứng lên, ngồi xuống thì hông đi dần, không nảy
        P.seatScene = a;
        if (P.seatW > 0 && P.seatY != null) moved.y = THREE.MathUtils.lerp(moved.y, P.seatY, P.seatW * P.seatW * (3 - 2 * P.seatW));
        if (P.legs > 0) moved.y = THREE.MathUtils.lerp(moved.y, P.pelvisRest.y + ((a.baseY || 0) - a.root.position.y) / P.k, soft);   // bàn chân đúng mặt sàn
        if (dt <= 0 || dt > .5 || P.hipOf !== a) { P.hipY = moved.y; P.hipV = 0; P.hipOf = a; }
        else for (let i = 0; i < 2; i++) { const h = dt / 2; P.hipV += (81 * (moved.y - P.hipY) - 18 * P.hipV) * h; P.hipY += P.hipV * h; }   // hông lên xuống như có sức nặng, không nảy phắt
        moved.y = P.hipY;
        L.tb.position.copy(parent.worldToLocal(body.localToWorld(moved)));
      } else if (L.thigh && pelvisDelta) {
        const pelvis = P.links[0].tb;
        const at = body.worldToLocal(pelvis.getWorldPosition(V())).add(L.thigh.clone().sub(P.pelvisRest).applyQuaternion(pelvisDelta));
        L.tb.position.copy(parent.worldToLocal(body.localToWorld(at)));
      }
      L.tb.updateWorldMatrix(false, false);
    }
    body.updateMatrixWorld(true);
    gait(story, a, !low, Boolean(a.trans));   // chân trụ đứng yên, bước thật, không trượt
    body.updateMatrixWorld(true);
    act(story, a);   // cử động, tay diễn, nét mặt, mắt, môi
    // bóng sẫm dưới chân, đi theo hông
    const at = P.links[0].tb.getWorldPosition(V()); at.y = (a.baseY || 0) + .018; P.foot.position.copy(a.root.worldToLocal(at));
    body.updateMatrixWorld(true);
    // đồ cầm tay (thư, cốc, ảnh...) đi theo tay của người thật
    if (a.props) {
      const hs = P.links.find(l => l.from === 'RightHand');
      if (!hs) return;
      const diff = hs.tb.getWorldPosition(V()).sub(hs.sb.getWorldPosition(V()));
      const inv = new THREE.Matrix3().setFromMatrix4(hs.sb.matrixWorld).invert();
      diff.applyMatrix3(inv);
      for (const prop of Object.values(a.props)) {
        if (!prop || prop.parent !== hs.sb) continue;
        prop.userData.personBase = prop.userData.personBase || prop.position.clone(); prop.userData.personQ = prop.userData.personQ || prop.quaternion.clone();
        prop.position.copy(prop.userData.personBase).add(diff);
        const hq = hs.sb.getWorldQuaternion(Q());
        prop.quaternion.copy(hq.clone().invert().multiply(fix).multiply(hq).multiply(prop.userData.personQ));
      }
    }
  }
}

function addGlasses(body, rest) {
  const le = rest.get('Bip01_LEye'), re = rest.get('Bip01_REye'), head = find(body, 'Bip01_Head');
  if (!le || !re || !head) return;
  const frame = new THREE.MeshStandardMaterial({ color: 0x5a4632, roughness: .35, metalness: .6 });
  const glass = new THREE.MeshStandardMaterial({ color: 0xdfe8ee, roughness: .05, metalness: 0, transparent: true, opacity: .1, depthWrite: false });
  const g = new THREE.Group(), z = le.p.z + .03;
  const bar = (a, b, r = .0012) => {
    const d = b.clone().sub(a), m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, d.length(), 6), frame);
    m.position.copy(a).addScaledVector(d, .5); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); g.add(m);
  };
  for (const e of [le.p, re.p]) {
    const side = Math.sign(e.x) || 1, cx = e.x + side * .003, cy = e.y - .003;
    const ring = new THREE.Mesh(new THREE.TorusGeometry(.021, .0013, 8, 28), frame); ring.position.set(cx, cy, z); ring.scale.y = .78; g.add(ring);
    const lens = new THREE.Mesh(new THREE.CircleGeometry(.021, 28), glass); lens.position.set(cx, cy, z - .0005); lens.scale.y = .78; g.add(lens);
    bar(new THREE.Vector3(cx + side * .021, cy + .004, z), new THREE.Vector3(side * .074, cy + .006, z - .035));
    bar(new THREE.Vector3(side * .074, cy + .006, z - .035), new THREE.Vector3(side * .077, cy - .004, z - .105));
  }
  bar(new THREE.Vector3(le.p.x - Math.sign(le.p.x) * .018, le.p.y + .002, z), new THREE.Vector3(re.p.x - Math.sign(re.p.x) * .018, re.p.y + .002, z));
  body.add(g); body.updateMatrixWorld(true); head.attach(g);
}
