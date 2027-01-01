// Diễn xuất cho người thật của «Truyện đời thường»: các dáng của h01 gần như đứng im, nên cử động, tay diễn, nét mặt,
// mấp máy môi và ánh mắt được thêm ở đây. Mọi thứ tính theo giờ trong cảnh nên vẽ lại đoạn nào cũng ra đúng hình đó.
import * as THREE from 'three';

const V = () => new THREE.Vector3(), Q = () => new THREE.Quaternion();
const X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0), Z = new THREE.Vector3(0, 0, 1);
const clamp = THREE.MathUtils.clamp;
const hash = s => Array.from(String(s)).reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);
const rand = (a, b = 0) => (hash(a + '|' + b) % 100000) / 100000;
const toward = (now, want, dt, rate) => now + (want - now) * (1 - Math.exp(-dt * rate));
const window01 = (t, t0, t1, ramp = .45) => clamp(Math.min((t - t0) / ramp, (t1 - t) / ramp), 0, 1);

// ---- ai đang nói, ai đang diễn tay, tính một lần cho mỗi cảnh
const SAY = '(said|says|asked|asks|told|answered|replied|whispered|called|shouted|added|murmured|laughed|insisted|admitted)';
export function actingPlan(sc) {
  const t0 = Number(sc.t0) || 0, actors = (sc.actors || []).map(a => ({ id: a.id, role: a.role || '' }));
  const caps = sc.captions || [];
  if (!caps.length || !actors.length) return { talk: [], move: [] };
  const shift = (Number(caps[0].t0) || 0) >= t0 - .05 ? t0 : 0;
  let text = '';
  const marks = caps.map(c => { if (text) text += ' '; const from = text.length; text += String(c.text || ''); return { from, to: text.length, a: Number(c.t0) - shift, b: Number(c.t1) - shift }; });
  const timeAt = i => { const m = marks.find(m => i <= m.to) || marks[marks.length - 1]; return m.a + (m.b - m.a) * clamp((i - m.from) / Math.max(1, m.to - m.from), 0, 1); };
  const named = actors.filter(a => a.id !== 'me').map(a => ({ id: a.id, re: new RegExp('\\b' + a.id.replace(/[^a-z0-9]/gi, '') + '\\b', 'i') }));
  const me = actors.find(a => a.id === 'me') || actors[0], other = id => (actors.find(a => a.id !== id) || actors[0]).id;
  const byGender = she => actors.find(a => a.id !== 'me' && (she ? /woman|girl/ : /(^|_)man$|boy/).test(a.role))?.id;
  const talk = [], quoted = /["“]([^"“”]{2,})["”]/g;
  let m, last = null;
  while ((m = quoted.exec(text))) {
    const after = text.slice(quoted.lastIndex, quoted.lastIndex + 48).split(/[.!?]/)[0], before = text.slice(Math.max(0, m.index - 48), m.index).split(/[.!?]/).pop();
    const near = after + ' ' + before;
    const who = new RegExp('\\bI\\s+' + SAY + '\\b').test(near) ? me.id
      : named.find(n => n.re.test(after))?.id || named.find(n => n.re.test(before))?.id
      || (new RegExp('\\bshe\\s+' + SAY, 'i').test(near) ? byGender(true) || me.id : new RegExp('\\bhe\\s+' + SAY, 'i').test(near) ? byGender(false) || me.id : other(last || me.id));
    last = who;
    talk.push({ t0: timeAt(m.index), t1: timeAt(quoted.lastIndex), who });
  }
  // tay diễn: từng câu kể, người được nhắc tên làm chính; câu không nhắc ai thì luân phiên
  const move = [], sentences = /[^.!?]+[.!?]+["”]?|[^.!?]+$/g;
  let s, n = 0;
  while ((s = sentences.exec(text))) {
    const t = s[0], who = named.find(x => x.re.test(t))?.id || (/\bI\b/.test(t) ? me.id : actors[n % actors.length].id);
    const a = timeAt(s.index), b = timeAt(s.index + t.length);
    if (b - a > 1) move.push({ t0: a + .25, t1: Math.min(b, a + 4.2), who, n });
    n++;
  }
  return { talk, move };
}

// ---- nét mặt: độ dời của xương mặt (mét), hàm (radian), mí (0 mở – 1 nhắm)
const FACE = {
  neutral: {},
  smile: { corner: .0055, wide: .003, cheek: .0035, lidB: .3 },
  grin: { corner: .008, wide: .006, cheek: .005, lidB: .45, jaw: .07 },
  laugh: { corner: .009, wide: .006, cheek: .006, lidB: .6, lid: .45, jaw: .15, shake: 1, pitch: -.06 },
  surprise: { browIn: .009, browMid: .009, browOut: .009, lid: -.35, jaw: .12, pitch: -.04 },
  worried: { browIn: .007, browMid: .004, browOut: -.002, corner: -.004, pitch: .05 },
  sad: { browIn: .007, browMid: .002, browOut: -.003, corner: -.007, lid: .28, pitch: .13 },
  stiff: { corner: .001, wide: .004, browIn: -.0025, browMid: -.0025, pitch: .04 },
  think: { browOutL: .007, browIn: -.0015, roll: .08, aside: 1 },
  sleepy: { lid: .85, pitch: .15 },
};
const KEYS = ['corner', 'wide', 'cheek', 'lidB', 'lid', 'jaw', 'browIn', 'browMid', 'browOut', 'browOutL', 'shake', 'pitch', 'roll', 'aside'];
const BONE = new Set(['corner', 'wide', 'cheek', 'browIn', 'browMid', 'browOut', 'browOutL']);
const FACE_BONES = ['LInnerEyebrow', 'RInnerEyebrow', 'LOuterEyebrow', 'ROuterEyebrow', 'MMiddleEyebrow', 'LMouthCorner', 'RMouthCorner', 'LCheek', 'RCheek', 'MUpperLip', 'MBottomLip',
  'LEyeBlinkTop', 'REyeBlinkTop', 'LEyeBlinkBottom', 'REyeBlinkBottom', 'MJaw', 'LEye', 'REye'];

export function setupActing(person, body, id) {
  body.updateMatrixWorld(true);
  const bodyQ = body.getWorldQuaternion(Q()), face = {};
  for (const name of FACE_BONES) {
    const b = body.getObjectByName('Bip01_' + name);
    if (!b) continue;
    const parent = b.parent.getWorldQuaternion(Q()).premultiply(bodyQ.clone().invert()).invert(), scale = b.parent.getWorldScale(V()).x || 1;
    face[name] = {
      b, p: b.position.clone(), q: b.quaternion.clone(),
      dx: X.clone().applyQuaternion(parent).divideScalar(scale), dy: Y.clone().applyQuaternion(parent).divideScalar(scale),
      ax: X.clone().applyQuaternion(parent).normalize(), ay: Y.clone().applyQuaternion(parent).normalize(),
    };
  }
  const bone = n => body.getObjectByName('Bip01_' + n);
  person.act = {
    face, id, ph: rand(id) * 10, w: Object.fromEntries(KEYS.map(k => [k, 0])), look: 0, last: null,
    spine1: bone('Spine1'), spine2: bone('Spine2'), neck: bone('Neck'), head: bone('Head'),
    arms: ['L', 'R'].map(s => ({ s, up: bone(s + '_UpperArm'), fore: bone(s + '_Forearm'), hand: bone(s + '_Hand'), clav: bone(s + '_Clavicle'), w: 0, t: V() })),
  };
}

// xoay một xương thêm một góc quanh trục tính trong hệ của thân người
function turn(bone, body, axis, angle) {
  if (!bone || Math.abs(angle) < 1e-5) return;
  const bodyQ = body.getWorldQuaternion(Q());
  const world = Q().setFromAxisAngle(axis.clone().applyQuaternion(bodyQ), angle);
  turnWorld(bone, world);
}
function turnWorld(bone, rotation) {
  const want = rotation.clone().multiply(bone.getWorldQuaternion(Q()));
  bone.quaternion.copy(bone.parent.getWorldQuaternion(Q()).invert().multiply(want));
  bone.updateWorldMatrix(false, true);
}

// đưa bàn tay tới một điểm (khớp vai và khuỷu tự gập), khuỷu chúc xuống và hơi chìa ra
function reach(arm, target, pole, w) {
  const S = arm.up.getWorldPosition(V()), E = arm.fore.getWorldPosition(V()), H = arm.hand.getWorldPosition(V());
  const a = S.distanceTo(E), b = E.distanceTo(H), want = H.clone().lerp(target, w);
  const dir = want.clone().sub(S), d = clamp(dir.length(), Math.abs(a - b) + .02, a + b - .004);
  dir.normalize();
  const along = H.clone().sub(S).normalize();
  const now = E.clone().sub(S); now.addScaledVector(along, -now.dot(along)).normalize();
  const bend = now.lerp(pole, w); bend.addScaledVector(dir, -bend.dot(dir)).normalize();
  const cos = clamp((a * a + d * d - b * b) / (2 * a * d), -1, 1);
  const elbow = S.clone().addScaledVector(dir, a * cos).addScaledVector(bend, a * Math.sqrt(1 - cos * cos));
  turnWorld(arm.up, Q().setFromUnitVectors(E.sub(S).normalize(), elbow.sub(S).normalize()));
  const E2 = arm.fore.getWorldPosition(V()), H2 = arm.hand.getWorldPosition(V());
  turnWorld(arm.fore, Q().setFromUnitVectors(H2.sub(E2).normalize(), S.addScaledVector(dir, d).sub(E2).normalize()));
}

export function act(story, a) {
  const P = a.person, A = P.act;
  if (!A) return;
  const body = P.body, t = story.local || 0, T = t + A.ph + (story.sceneIx || 0) * 3.7, dur = story.dur || 1;
  const dt = A.last == null ? 10 : clamp(t - A.last, 0, .25); A.last = t;
  const plan = story.lifeActing || { talk: [], move: [] };
  const u = Math.min(1, t / dur), keys = a.keys || [];
  let ki = 0; while (ki + 1 < keys.length && u >= keys[ki + 1].f) ki++;
  const key = a.lifeKey || keys[ki] || {}, pose = String(key.pose || ''), walking = Boolean(a.walking);
  const G = P.gait, stride = G ? G.move * G.w : 0;
  const sitting = Boolean(a.lifeSeat) || /^sit/.test(pose);
  const speaking = plan.talk.find(s => s.who === a.id && t >= s.t0 && t < s.t1);
  const listening = !speaking && plan.talk.some(s => t >= s.t0 && t < s.t1);

  // ---- nét mặt theo dáng đang diễn (chuyển dần)
  const want = FACE[key.face] || FACE.neutral, mood = String(story.sc?.mood || '');
  for (const k of KEYS) {
    let v = want[k] || 0;
    if (!want.corner && k === 'corner') v = mood === 'warm' ? .002 : mood === 'sad' ? -.0025 : 0;
    A.w[k] = toward(A.w[k], BONE.has(k) ? v * 1.6 : v, dt, 5);   // độ dời xương nhân 1,6 để nhìn rõ ở cỡ cảnh trung
  }
  const W = A.w;

  // ---- thân: thở, đổi trọng tâm
  turn(A.spine2, body, X, -.016 * Math.sin(T * 1.55));
  if (!walking) {
    turn(A.spine1, body, Z, (sitting ? .018 : .028) * Math.sin(T * .71));
    turn(A.spine1, body, X, (sitting ? .055 : .022) * Math.sin(T * .43 + 1.7) + (speaking && sitting ? .05 : 0));
    turn(A.spine1, body, Y, .045 * Math.sin(T * .29 + 4));
  }

  // ---- đầu: nhìn người đối diện, thỉnh thoảng nhìn chỗ khác, gật khi nghe, nhịp đầu khi nói
  const head = A.head, le = A.face.LEye?.b, re = A.face.REye?.b;
  if (head && le && re) {
    let aim = 0;
    const partner = story.actors.find(o => o !== a && o.id === key.look && o.person) || story.actors.find(o => o !== a && o.person);
    const away = ((T * 1) % 6.8) > 5.4;
    if (partner && !away && !walking) {
      body.updateMatrixWorld(true);
      const inv = body.getWorldQuaternion(Q()).invert(), at = head.getWorldPosition(V());
      const to = partner.person.act.head.getWorldPosition(V()).sub(at).applyQuaternion(inv);
      const now = le.getWorldPosition(V()).add(re.getWorldPosition(V())).multiplyScalar(.5).sub(at).applyQuaternion(inv);
      const off = Math.atan2(Math.sin(Math.atan2(to.x, to.z) - Math.atan2(now.x, now.z)), Math.cos(Math.atan2(to.x, to.z) - Math.atan2(now.x, now.z)));
      if (Math.abs(off) < 2.2) aim = clamp(off, -.95, .95) * .8;
    } else if (away && !walking) aim = (rand(A.id, Math.floor(T / 6.8)) - .5) * .7;
    A.look = dt > 1 ? aim : toward(A.look, aim, dt, 3.2);
    turn(A.neck, body, Y, A.look * .42); turn(head, body, Y, A.look * .58);
    const nod = listening && ((T % 3.1) < 1.15) ? .085 * Math.max(0, Math.sin((T % 3.1) * 11)) : 0;
    const bob = speaking ? .04 * Math.sin(T * 5.3) + .025 * Math.sin(T * 2.2) : .012 * Math.sin(T * .9);
    const side = X.clone().applyAxisAngle(Y, A.look), front = Z.clone().applyAxisAngle(Y, A.look);
    turn(head, body, side, W.pitch + nod + bob + W.shake * .03 * Math.sin(T * 14));
    turn(head, body, front, W.roll + .03 * Math.sin(T * .47) + (speaking ? .03 * Math.sin(T * 3.1) : 0));
  }

  // ---- tay: việc đang làm theo dáng, và tay diễn lúc nói / lúc được kể tới
  body.updateMatrixWorld(true);
  const bodyQ = body.getWorldQuaternion(Q()), dirB = (x, y, z) => new THREE.Vector3(x, y, z).applyQuaternion(bodyQ);
  const both = /hold_photo|hold_up/.test(pose), rightBusy = /cup|sip|phone|letter|menu|cane|bag/.test(pose);
  const beat = plan.move.find(s => s.who === a.id && t >= s.t0 && t < s.t1) || null;
  const talkW = speaking ? window01(t, speaking.t0 - .15, speaking.t1 + .35) : beat ? window01(t, beat.t0, beat.t1, .55) * .85 : 0;
  const n = speaking ? Math.floor(speaking.t0 * 3) : beat ? beat.n : 0, handPick = rand(A.id, n);
  for (const arm of A.arms) {
    if (!arm.up || !arm.fore || !arm.hand) continue;
    const S = arm.up.getWorldPosition(V()), right = arm.s === 'R';
    const sx = Math.sign(S.clone().sub(A.spine2.getWorldPosition(V())).applyQuaternion(bodyQ.clone().invert()).x) || (right ? -1 : 1);
    let w = 0, target = null;
    const at = (x, y, z) => S.clone().add(dirB(x * sx, y, z));
    let pole = null, elbow = null;
    const long = S.distanceTo(arm.fore.getWorldPosition(V())) + arm.fore.getWorldPosition(V()).distanceTo(arm.hand.getWorldPosition(V()));
    const free = Boolean(a.trans) || (!a.chair && !both && !(right && rightBusy) && !/sit|kneel|crouch|lie|prone|crawl|duck|pick|get_up|roll/.test(a.cur || ''));   // chưa ngồi (hoặc đang ngồi xuống, đứng lên) và tay không bận — xét người thật đang ra sao, không xét kịch bản
    if (stride > .02) {   // đang đi: tay buông, đánh ngược với chân cùng bên
      const cane = right && /cane/.test(pose), swing = clamp(-(G.fwd[arm.s] || 0) * .55, -.12, .13);
      target = cane ? at(.13, -long * .9, .16) : at(.08, -long * .975, swing);
      w = free ? 1 : stride; pole = dirB(.25 * sx, -.2, -1).normalize();
    } else if (!walking) {
      if (pose === 'wave' && right) { w = window01(t % 5.2, .2, 3.4); target = at(.24 + .09 * Math.sin(T * 9), .13, .17); }
      else if (/^shrug/.test(pose)) { w = window01(t % 4.4, .3, 2); target = at(.22, -.24, .26); turn(arm.clav, body, Z, -sx * .16 * w); }
      else if (pose === 'chest' && !right) { w = window01(T % 7.6, .2, 3.2, .8); target = A.spine2.getWorldPosition(V()).add(dirB(.04 * sx, -.04, .17 + .008 * Math.sin(T * 1.5))); elbow = dirB(.75 * sx, -1, .18).normalize(); }   // đặt tay lên ngực một lúc rồi buông, khuỷu không chìa ra sau lưng
      else if (pose === 'point' && right) { const out = window01(T % 5.4, .4, 3, .7); w = .92 * window01(T % 5.4, .2, 3.4, .8); target = at(.11, -.37, .2).lerp(at(.07 + .05 * Math.sin(T * 1.7), -.11 + .035 * Math.sin(T * 3.9), .39), out); }
      else if (/^offer/.test(pose) && right) { const out = window01(T % 6.2, .5, 3.4, .8); w = .92 * window01(T % 6.2, .2, 3.9, .9); target = at(.11, -.38, .2).lerp(at(.03, -.27 + .02 * Math.sin(T * 2), .36), out); }
      else if (/cup|sip/.test(pose) && right && head) {
        const cycle = (T % 7.4);
        if (cycle < 2.6) { w = window01(cycle, 0, 2.6, .8); target = head.getWorldPosition(V()).add(dirB(.06 * sx, -.09, .19)); }
      }
      if (!target && talkW > 0 && !both && !(right && rightBusy) && (rightBusy || handPick < .34 ? !right : handPick < .68 ? right : true)) {
        w = talkW;
        const p = right ? 0 : 2.3;
        target = at(.1 + .09 * Math.sin(T * 2.3 + p), -.25 + .1 * Math.sin(T * 3.4 + p), .31 + .07 * Math.sin(T * 2.8 + p));
      }
      if (!target && both) { w = 1; const lift = .025 * Math.sin(T * 1.3) + .012 * Math.sin(T * 3.1); target = arm.hand.getWorldPosition(V()).add(dirB(0, lift, 0)); }
    }
    const gesture = pole ? 0 : w;
    if (free && !pole) {   // không diễn gì thì tay buông xuôi; diễn thì đi từ chỗ buông ra, không mượn tay của dáng cũ (chuyển dáng làm tay thò ra sau lưng)
      const down = at(.09, -long * .975, .02 + .008 * Math.sin(T * 1.1 + (right ? 0 : 1.7)));
      target = target ? down.lerp(target, w) : down; w = 1;
    }
    arm.w = dt > 1 ? w : toward(arm.w, w, dt, pole ? 14 : 5);
    // đích lưu theo hệ của thân người, đi theo người khi xoay
    if (target) { const local = target.sub(S).applyQuaternion(bodyQ.clone().invert()); if (arm.w < .03 || dt > 1) arm.t.copy(local); else arm.t.lerp(local, 1 - Math.exp(-dt * (pole ? 16 : 9))); }
    if (arm.w > .01 && arm.t.lengthSq() > 0) {
      reach(arm, S.clone().add(arm.t.clone().applyQuaternion(bodyQ)), pole || elbow || dirB(.6 * sx, -1, -.3).normalize(), arm.w);
      if (!pole) turn(arm.hand, body, X, -.12 * gesture * Math.sin(T * 3.4));
    }
  }

  // ---- mặt: xương mặt cộng độ dời, chớp mắt, mấp máy môi khi nói
  const F = A.face;
  const cycle = T % 3.7, blink = cycle < .17 ? Math.sin(cycle / .17 * Math.PI) : 0;
  const shut = clamp(Math.max(W.lid, blink), -.5, 1);
  const syl = speaking ? Math.max(0, Math.sin(T * 27)) * (.55 + .45 * Math.sin(T * 7.3)) + .25 * Math.max(0, Math.sin(T * 15.7)) : 0;
  const side = name => (name[0] === 'L' ? 1 : name[0] === 'R' ? -1 : 0);
  const move = (name, x, y) => { const f = F[name]; if (f) f.b.position.copy(f.p).addScaledVector(f.dx, x * side(name)).addScaledVector(f.dy, y); };
  for (const s of ['L', 'R']) {
    move(s + 'InnerEyebrow', 0, W.browIn + (speaking ? .0015 * Math.sin(T * 2.9) : 0));
    move(s + 'OuterEyebrow', 0, W.browOut + (s === 'L' ? W.browOutL : 0));
    move(s + 'MouthCorner', W.wide - (speaking ? .0015 * Math.max(0, Math.sin(T * 9)) : 0), W.corner);
    move(s + 'Cheek', 0, W.cheek);
    move(s + 'EyeBlinkTop', 0, -.0075 * shut);
    move(s + 'EyeBlinkBottom', 0, .002 * Math.max(0, shut) + .0016 * W.lidB);
  }
  move('MMiddleEyebrow', 0, W.browMid);
  move('MUpperLip', 0, .0012 * syl);
  move('MBottomLip', 0, -.0016 * syl);
  const jaw = F.MJaw;
  if (jaw) jaw.b.quaternion.copy(Q().setFromAxisAngle(jaw.ax, W.jaw * (1 + W.shake * .45 * Math.sin(T * 13)) + .11 * syl).multiply(jaw.q));
  const slot = Math.floor(T / 1.6), ex = (rand(A.id, slot) - .5) * .16 + W.aside * .1, ey = (rand(A.id, slot + 999) - .5) * .06 - W.aside * .07;
  for (const name of ['LEye', 'REye']) { const f = F[name]; if (f) f.b.quaternion.copy(Q().setFromAxisAngle(f.ay, ex).multiply(Q().setFromAxisAngle(f.ax, ey)).multiply(f.q)); }
  body.updateMatrixWorld(true);
}
