// Automatic rendering only. Do not mutate the authored script or the Studio editor.
const GESTURE = /^(point|signal|salute|wave)$/;
const MASONRY = /\b(?:castle|citadel|stone (?:fortress|walls?)|masonry|brick (?:fort|walls?))\b/i;
const CAMP = /\b(?:camp|base|outpost|perimeter|compound)\b/i;
const obj = x => x && typeof x === 'object';
// These are storytelling intents, not changes to the historical narrative.
const CALM_TITLE = /\b(?:calls? for help|plans? relief|coordinates?|watch(?:es|ing)?|scouts?|reconnaissance|search(?:es|ing)?|resupply|airlift|lift|arriv(?:e|es|al)|read(?:s|y)|reports?|lessons?|rests?|sleep(?:s|ing)?)\b/i;
const SCREEN_CONFLICT = /\b(?:opens? fire|gunfire|shoot(?:s|ing)?|shots rang|shell(?:s|ing)?|explosions?|under fire|firefight|attack(?:s|ed|ing)?|ambush(?:es|ed)?|bomb(?:s|ed|ing)?)\b/i;
export function quietNarrativeStage(scene, title, prose) {
  if (!scene.war || scene.film) return false;
  if (scene.place === 'warroom' && scene.war.battle === 'quiet') return true;
  if (scene.fx && /gunfire|shelling/i.test(scene.fx)) return false;
  if (SCREEN_CONFLICT.test(prose)) return false;
  return scene.war.battle === 'quiet' || CALM_TITLE.test(title);
}
const percent = x => Number.isFinite(x) && x >= 0 && x < 100;
const neutral = k => ({ ...k, pose: 'stand' });
function safeActors(rows) {
  return (Array.isArray(rows) ? rows : []).filter(a => obj(a) && typeof a.id === 'string' && a.id.length).map(a => {
    const keys = (Array.isArray(a.keys) ? a.keys : []).filter(k => obj(k) && Number.isFinite(k.f) && k.f >= 0 && k.f <= 1).sort((a,b) => a.f-b.f);
    return { ...a, keys: keys.length ? keys : [{ f: 0, at: 'stand1', pose: 'stand', face: 'neutral' }] };
  });
}
export function prepareAutomaticTimeline(t) {
  return { ...t, scenes: t.scenes.map((s, i) => {
    const actors = safeActors(s.actors);
    const cam = { ...s.cam };
    if (!Array.isArray(cam.fix) || cam.fix.length !== 6 || !cam.fix.every(Number.isFinite)) delete cam.fix;
    const ids = new Set(actors.map(a => a.id));
    if (!ids.has(cam.focus)) cam.focus = actors[0]?.id;
    let shotPlan = Array.isArray(s.shotPlan) ? s.shotPlan.filter(x => obj(x) && percent(x.p) && typeof x.type === 'string').map(x => ({ ...x, focus: ids.has(x.focus) ? x.focus : cam.focus })).sort((a,b) => a.p-b.p) : undefined;
    if (shotPlan?.length && shotPlan[0].p !== 0) shotPlan.unshift({ p: 0, type: 'wide', focus: cam.focus });
    const prose = (s.captions || []).map(c => c.text || '').join(' ');
    const place = t.era === 'vietnam' && s.place === 'fortress' && CAMP.test(prose) && !MASONRY.test(prose) ? 'warcamp' : s.place;
    let war = t.era === 'vietnam' && s.war && Array.isArray(s.war.cover) && s.war.cover.includes('houses') && !s.war.houseStyle && !MASONRY.test(prose) ? { ...s.war, houseStyle: 'viet_thatch' } : s.war;
    const isQuiet = quietNarrativeStage(s, t.eras?.[i]?.title || s.title || '', prose);
    // Keep the travel subject visible. Quiet beats do not invent an opposing side or a crowd reaction.
    if (isQuiet) war = { ...war, enemy:'none', action:'', battle: (place === 'sky' || place === 'airfield') ? 'air' : 'quiet', vehicles: (place === 'sky' || place === 'airfield') ? (war?.vehicles || []).filter(v => /plane|helicopter/.test(v)) : [] };
    const warroom = s.place === 'warroom' && !s.film && actors.length > 1;
    if (!warroom) {
      const opener = actors.find(a => a.id === cam.focus);
      const pose = opener?.keys[0].pose;
      const duplicates = !s.film && /^(point|signal)$/.test(pose || '') && actors.some(a => a !== opener && a.keys[0].pose === pose);
      const dur = Math.max(.1, s.t1 - s.t0);
      const cast = !duplicates ? actors : actors.map(a => {
        const [k, ...rest] = a.keys;
        if (k.pose !== pose) return a;
        if (a !== opener) return { ...a, keys: [{ ...neutral(k), look: opener.id }, ...rest] };
        const end = Math.min((rest[0]?.f ?? 1)-.002,k.f + 1.35/dur,.98);
        return end > k.f ? { ...a, keys: [k, neutral({ ...k, f:end }), ...rest] } : a;
      });
      if (i === 0 && !s.film && !cam.fix && !shotPlan?.length && cam.focus && /^(warcamp|fortress|hamlet)$/.test(place) && dur >= 5) {
        // Show whose story this is first, then give the audience the geography.
        const reveal = Math.round(Math.min(.54, 2.55/dur)*100);
        shotPlan = [{p:0,type:'close',move:'hold',focus:cam.focus},{p: Math.max(6,reveal),type:'wide',move:'hold',focus:cam.focus}];
      }
      return { ...s, actors:cast, cam, shotPlan, place, war, quietStage:isQuiet };
    }
    // An authored instruction to gesture is a beat, not a pose to hold for the scene.
    // Keep deliberate head turns, assign eye-lines when none were supplied, and avoid
    // opening a second competing gesture while the first person still has the floor.
    const first = actors.find(a => a.id === cam.focus) || actors[0], dur = Math.max(.1, s.t1 - s.t0);
    const cap = Math.min(.28, 1.3 / dur);
    const deskContext = /\b(?:plan\w*|report\w*|map|request\w*|call\w*|brief\w*|coordinat\w*)\b/i.test(prose);
    const staged = actors.map((a, order) => {
      const look = actors.find(b => b.id !== a.id)?.id;
      let keys = a.keys.map(k => ({ ...k, look: ids.has(k.look) ? k.look : look }));
      if (keys.every(k => /^(stand|point|signal|salute|wave)$/.test(k.pose))) {
        const turn = a === first ? keys.find(k => GESTURE.test(k.pose)) : undefined;
        keys = keys.map(neutral);
        if (turn) {
          keys = keys.filter(k => k.f !== turn.f);
          keys.push({ ...turn, pose: 'offer', look }, neutral({ ...turn, f: Math.min(.98, turn.f + cap), look }));
          keys.sort((a,b) => a.f-b.f);
        }
        if (deskContext && dur > 5 && order < 4) {
          const px = order % 2 === 0 ? -1.1 - .85*Math.floor(order/2) : 1.1 + .85*Math.floor(order/2);
          const pz = order < 2 ? -1.0 : .25; // in front of desk, not through it
          keys = keys.map(k => ({ ...k, px, pz }));
          if (a === first) {
            const arrival = Math.min(.30, 1.8/dur), head = keys[0];
            const end = Math.min(.98, arrival + (head.pose === 'offer' ? cap : 0));
            keys = [{ ...head, f:0, pose:'walk', pz:pz+1.0 }, { ...head, f:arrival }, ...keys.filter(k => k.f>end)];
            if (head.pose === 'offer') keys.push(neutral({ ...head, f:end }));
            keys.sort((a,b)=>a.f-b.f);
          }
        }
      }
      return { ...a, keys };
    });
    if (!shotPlan?.length && !cam.fix) shotPlan = [{ p: 0, type: 'pair', focus: first.id }, ...(dur > 5 ? [{ p: 62, type: 'medium', focus: actors.find(a => a.id !== first.id).id }] : [])];
    return { ...s, actors: staged, cam, shotPlan, place, war, quietStage:isQuiet };
  }) };
}
export function withSceneContext(i, f, fn) {
  try { return fn(); } catch (e) {
    throw new Error('Live3D cảnh ' + (i+1) + (f == null ? '' : ', khung ' + f) + ': ' + (e?.message || e), { cause: e });
  }
}

// Swept visual prop against rectangular scenery. No dynamics, only prevent interpenetration.
export function stopAtScenery(x, z, dx, dz, yaw, width, length, boxes) {
  let limit = 1;
  for (const b of boxes || []) {
    const c = Math.cos(b.yaw || 0), s = Math.sin(b.yaw || 0);
    const a = yaw - (b.yaw || 0), ca = Math.abs(Math.cos(a)), sa = Math.abs(Math.sin(a));
    const px = (x - b.x)*c - (z - b.z)*s, pz = (x - b.x)*s + (z - b.z)*c;
    const vx = dx*c - dz*s, vz = dx*s + dz*c;
    const hx = b.hx + ca*width + sa*length, hz = b.hz + sa*width + ca*length;
    if (Math.abs(px) < hx && Math.abs(pz) < hz) {
      // Allow a pre-existing overlap to back out along the nearest edge.
      if (hx-Math.abs(px) < hz-Math.abs(pz) ? px*vx > 0 : pz*vz > 0) continue;
      return 0;
    }
    let enter = 0, exit = limit, hit = true;
    for (const [p,v,h] of [[px,vx,hx],[pz,vz,hz]]) {
      if (Math.abs(v)<1e-8) { if(Math.abs(p)>h) hit=false; continue; }
      const t0=(-h-p)/v,t1=(h-p)/v;
      enter=Math.max(enter,Math.min(t0,t1)); exit=Math.min(exit,Math.max(t0,t1));
    }
    if (hit && enter<=exit && exit>0 && enter<=limit) limit=Math.max(0,enter-0.015/Math.max(.015,Math.hypot(dx,dz)));
  }
  return limit;
}

// A purely photographic occlusion guard for tall scenery between the lens and its subject.
// Approximate a canopy with a horizontal disc; use the near end of the overlap
// because that is where the line has gained the least height.
export function foliageLift(subject, camera, canopyBounds) {
  const dx = camera.x-subject.x, dz = camera.z-subject.z, d2 = dx*dx+dz*dz;
  if (d2 < 1) return 0;
  let lift = 0;
  for (const b of canopyBounds) {
    const ox=b.x-subject.x, oz=b.z-subject.z, center=(ox*dx+oz*dz)/d2;
    const r=b.r+.6, perp=ox*ox+oz*oz-center*center*d2;
    if (perp>=r*r) continue;
    const w=Math.sqrt(Math.max(0,r*r-perp)/d2);
    const start=Math.max(.35,center-w), end=Math.min(1,center+w);
    if (start>end) continue;
    const desiredCameraY=subject.y+(b.top+.8-subject.y)/start;
    lift=Math.max(lift,desiredCameraY-camera.y);
  }
  return Math.min(12,lift);
}
