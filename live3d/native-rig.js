import * as THREE from 'three';
const pt=b=>b.getWorldPosition(new THREE.Vector3());
export function nativeLegRig(root) {
  const b={};
  root.traverse(o=>{
    if(o.isBone){
      const k=o.name.match(/((?:Left|Right)(?:UpLeg|Leg|Foot|ToeBase))$/)?.[1];
      if(k)b[k]=o;
    }
  });
  return ['Left','Right'].map(s=>({upper:b[s+'UpLeg'],lower:b[s+'Leg'],ankle:b[s+'Foot'],toe:b[s+'ToeBase'],w:0,age:0})).filter(r=>r.upper&&r.lower&&r.ankle&&r.toe);
}
function rotateToward(bone,child,point) {
  const at=pt(bone),dir=pt(child).sub(at),target=point.clone().sub(at);
  if(dir.lengthSq()<1e-7||target.lengthSq()<1e-7)return;
  const q=new THREE.Quaternion().setFromUnitVectors(dir.normalize(),target.normalize());
  const local=bone.parent.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(q.multiply(bone.getWorldQuaternion(new THREE.Quaternion())));
  bone.quaternion.copy(local);bone.updateWorldMatrix(false,true);
}
function solve(r,goal,weight,forward){
  const A=pt(r.upper),B=pt(r.lower),C=pt(r.ankle);
  const l1=A.distanceTo(B),l2=B.distanceTo(C);
  if(l1<.08||l2<.08)return false;
  const ankleQ=r.ankle.getWorldQuaternion(new THREE.Quaternion());
  const dst=goal.clone().sub(C).clampLength(0,forward?.46:.13).multiplyScalar(weight).add(C);
  const D=dst.clone().sub(A),d=THREE.MathUtils.clamp(D.length(),Math.abs(l1-l2)+.012,l1+l2-.008);
  if(D.lengthSq()<1e-6)return false;
  D.normalize();
  const x=(l1*l1-l2*l2+d*d)/(2*d), old=B.clone().sub(A);
  const pole=old.addScaledVector(D,-old.dot(D));
  if(forward){const natural=forward.clone().addScaledVector(D,-forward.dot(D));if(natural.lengthSq()>1e-5)pole.lerp(natural.normalize().multiplyScalar(Math.max(.09,pole.length())),.64);}
  if(pole.lengthSq()<1e-6)return false;
  const K=A.clone().addScaledVector(D,x).addScaledVector(pole.normalize(),Math.sqrt(Math.max(0,l1*l1-x*x)));
  const F=A.clone().addScaledVector(D,d);
  rotateToward(r.upper,r.lower,K);
  rotateToward(r.lower,r.ankle,F);
  // Keep the animation's original ankle orientation rather than inheriting
  // the full knee correction and twisting the boot into the ground.
  r.ankle.quaternion.copy(r.ankle.parent.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(ankleQ));
  r.ankle.updateWorldMatrix(false,true);
  return true;
}

export function stabilizePlantedFoot(actor,dt,ground,walking) {
  const rigs=actor.nativeLegs;
  if(!rigs?.length||dt<=0)return;
  actor.root.updateMatrixWorld(true);
  const frame=rigs.map(r=>({r,toe:pt(r.toe),ankle:pt(r.ankle)}));
  const low=Math.min(...frame.map(x=>x.toe.y)), angle=actor.yaw||0;
  const fwd=new THREE.Vector3(Math.sin(angle),0,Math.cos(angle));
  for(const {r,toe,ankle} of frame){
    const down=toe.y<ground+.145 && toe.y-low<.075;
    const toeDelta=r.prevToe?toe.clone().sub(r.prevToe):null;
    // A foot moving forward relative to the hips is swinging, not planted.
    const movingForward=toeDelta && toeDelta.dot(fwd)>dt*((actor.vel||0)+.22);
    if(walking&&down&&(!movingForward||r.hold)&&(!r.hold||r.hold.distanceTo(toe)<.24)){
      if(!r.hold){r.hold=toe.clone();r.hold.y=Math.max(ground+.032,Math.min(toe.y,ground+.073));r.age=0;}
      r.age+=dt;
      if(r.age>.56||toe.y>ground+.18)r.hold=null;
    }else r.hold=null;
    if(r.hold)r.target=r.hold.clone();
    const desired=r.hold?1:0;
    r.w=THREE.MathUtils.lerp(r.w,desired,1-Math.exp(-dt*(r.hold?24:20)));
    r.prevToe=toe;
    if(r.target&&r.w>.04&&r.target.distanceTo(toe)<.27){
      const ankleGoal=r.target.clone().add(ankle.clone().sub(toe));
      solve(r,ankleGoal,r.w);
    }
  }
}


// Người đứng (đứng, chỉ, đưa đồ, vẫy): duỗi thẳng gối từ hông xuống, giữ độ rộng hai bàn chân và hướng cổ chân.
// Tư thế nghỉ của bộ khung có thể đã khuỵu gối, nên không thể chỉ trả xương về tư thế nghỉ.
export function straightenStandingLegs(actor,weight){
  const rigs=actor.nativeLegs;
  if(!rigs?.length||!(weight>0))return;
  actor.root.updateMatrixWorld(true);
  const fwd=new THREE.Vector3(Math.sin(actor.yaw||0),0,Math.cos(actor.yaw||0));
  for(const r of rigs){
    const A=pt(r.upper),B=pt(r.lower),C=pt(r.ankle),l1=A.distanceTo(B),l2=B.distanceTo(C);
    if(l1<.08||l2<.08)continue;
    const ankleQ=r.ankle.getWorldQuaternion(new THREE.Quaternion());
    const horiz=C.clone().sub(A);horiz.y=0;horiz.multiplyScalar(.55);
    const len=(l1+l2)*.988, drop=Math.sqrt(Math.max(0,len*len-horiz.lengthSq()));
    const goal=C.clone().lerp(A.clone().add(horiz).add(new THREE.Vector3(0,-drop,0)),weight);
    const D=goal.clone().sub(A),d=THREE.MathUtils.clamp(D.length(),Math.abs(l1-l2)+.012,l1+l2-.004);
    if(D.lengthSq()<1e-6)continue;D.normalize();
    const x=(l1*l1-l2*l2+d*d)/(2*d), pole=fwd.clone().addScaledVector(D,-fwd.dot(D));
    if(pole.lengthSq()<1e-6)continue;
    const K=A.clone().addScaledVector(D,x).addScaledVector(pole.normalize(),Math.sqrt(Math.max(0,l1*l1-x*x)));
    rotateToward(r.upper,r.lower,K);
    rotateToward(r.lower,r.ankle,A.clone().addScaledVector(D,d));
    r.ankle.quaternion.copy(r.ankle.parent.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(ankleQ));
    r.ankle.updateWorldMatrix(false,true);
  }
}

export function nativeHandRig(root) {
  const list=[];
  for(const side of ['Left','Right']){
    let wrist;const fingers=[];
    root.traverse(o=>{
      if(!o.isBone)return;
      if(o.name.endsWith(side+'Hand'))wrist=o;
      if(new RegExp(side+'Hand(?:Index|Middle|Ring|Pinky)[123]$').test(o.name))fingers.push([o,o.quaternion.clone()]);
    });
    if(wrist)list.push({side,wrist,rest:wrist.quaternion.clone(),fingers});
  }
  return list;
}
export function nativeWristPose(actor,pose,walking,time,dt) {
  if(!actor.nativeHands?.length || !/^(walk|stand|point|offer|wave)$/.test(pose))return;
  const active=pose==='wave'; const envelope=active?Math.min(1,(actor.waveWeight||0)+Math.max(dt,0)*4.2):Math.max(0,(actor.waveWeight||0)-Math.max(dt,0)*5);
  actor.waveWeight=envelope;
  for(const h of actor.nativeHands){
    const right=h.side==='Right', s=right?1:-1, step=Math.sin(time*6.4+s*1.55);
    const x=walking?.065*step:.025*Math.sin(time*2+s), z=walking?s*(.085+.065*step):s*.065;
    const loose=h.rest.clone().multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(x,s*.16,z,'YXZ')));
    if(active&&right){
      // Keep the shoulder and elbow animation; the wave is also articulated
      // at the wrist and fingers rather than baked into a fixed open palm.
      h.wrist.quaternion.multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(.11*Math.sin(time*8)*envelope,.075*Math.cos(time*8),.115*Math.sin(time*8+1.1),'YXZ')));
    }else h.wrist.quaternion.slerp(loose,pose==='point'||pose==='offer'?.43:.83);
    h.fingers.forEach(([b,rest],i)=>{
      const curl=(active&&right?.024:.095)+(walking?.032*step:.019*Math.sin(time*3+i*.38));
      const q=rest.clone().multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1,0,0),curl*(i%3===0?1:.66)));
      b.quaternion.slerp(q,active&&right?.34:.71);
    });
  }
}
// Upright civilian walk with a relaxed arm swing. This pass changes rotations
// and the existing pelvis height only, never the lengths of limbs or the path.
export function makeNativeHumanPolish(root){
  const b={};
  root.traverse(o=>{if(o.isBone){const n=o.name.replace(/^mixamorig[:_]?/i,'').split(':').at(-1);b[n]=o;}});
  if(!b.Hips||!b.Spine||!b.Neck||!b.LeftArm||!b.RightArm)return null;
  return { b, snap:null, pelvisY:b.Hips.position.y, hands:['Left','Right'].map(side=>({
    upper:b[side+'Arm'],lower:b[side+'ForeArm'],wrist:b[side+'Hand']
  })).filter(a=>a.upper&&a.lower&&a.wrist) };
}
// If an animation track omits a joint, restore its last uncorrected state
// before the next mixer evaluation instead of accumulating our adjustment.
export function resetNativeHuman(actor){
  const p=actor.humanPolish;
  if(!p?.snap)return;
  p.b.Hips.position.y=p.snap.pelvis;
  for(const [b,q] of p.snap.q)b.quaternion.copy(q);
  p.snap=null;
}
export function nativeHumanPosture(actor,pose,walking){
  const p=actor.humanPolish;
  if(!p || !['walk','stand','point','offer','wave'].includes(pose))return;
  const {b}=p,q=[b.Spine,b.Spine1,b.Spine2,...p.hands.flatMap(h=>[h.upper,h.lower,h.wrist])].filter(Boolean);
  p.snap={pelvis:b.Hips.position.y,q:q.map(x=>[x,x.quaternion.clone()])};
  if(walking||pose==='stand')b.Hips.position.y=THREE.MathUtils.lerp(b.Hips.position.y,p.pelvisY,walking?.77:.60);
  // Align the upper body around its own spine root, keeping the foot position,
  // gaze task and authored bearing separate.
  for(const bone of [b.Spine,b.Spine2].filter(Boolean)){
    actor.root.updateMatrixWorld(true);
    const base=pt(bone), neck=pt(b.Neck), old=neck.clone().sub(base);
    const h=old.length();if(h<.065)continue;
    const heading=new THREE.Vector3(Math.sin(actor.yaw),0,Math.cos(actor.yaw));
    const angle=Math.acos(THREE.MathUtils.clamp(old.y/h,-1,1));
    const allow=walking?.083:.058;
    if(angle<=allow)continue;
    const relaxed=new THREE.Vector3(0,h,0).addScaledVector(heading,h*Math.tan(allow));
    const desired=old.clone().lerp(relaxed,bone===b.Spine?.78:.56).add(base);
    rotateToward(bone,b.Neck,desired);
  }
}
export function nativeRelaxedArms(actor,pose,walking,time){
  const p=actor.humanPolish;
  // Leave deliberate gestures, carried props and lower postures to their pose.
  if(!p?.snap||!p.hands.length||!['stand','walk'].includes(pose))return;
  const {b}=p;
  actor.root.updateMatrixWorld(true);
  const L=pt(b.LeftArm),R=pt(b.RightArm),mid=L.clone().add(R).multiplyScalar(.5);
  const scale=actor.hs||1,half=L.distanceTo(R)*.5;
  const front=new THREE.Vector3(Math.sin(actor.yaw),0,Math.cos(actor.yaw));
  const down=new THREE.Vector3(0,-1,0);
  const side=L.clone().sub(R).setY(0).normalize();
  for(const [i,r] of p.hands.entries()){
    const A=pt(r.upper),B=pt(r.lower),C=pt(r.wrist);
    const sg=A.clone().sub(mid).dot(side)>=0?1:-1, outward=side.clone().multiplyScalar(sg);
    const l1=A.distanceTo(B),l2=B.distanceTo(C);
    if(l1<.08||l2<.08)continue;
    const wave=walking?Math.sin(time*6.0+sg*Math.PI*.5):Math.sin(time*2+sg)*.12;
    const target=A.clone().addScaledVector(down,(l1+l2)*(.92-.072*Math.max(0,wave)))
      .addScaledVector(front,scale*(.018+wave*.115)).addScaledVector(outward,scale*(.075+.016*Math.abs(wave)));
    // Small distance at the waist means the hand would enter the shirt.
    // Keep the wrist to its own side through the whole cycle, not just at rest.
    const safe=half+scale*.056, reach=target.clone().sub(mid).dot(outward);
    if(reach<safe)target.addScaledVector(outward,safe-reach);
    const D=target.clone().sub(A),d=THREE.MathUtils.clamp(D.length(),Math.abs(l1-l2)+.01,l1+l2-.015);
    D.normalize();
    const bend=front.clone().negate().addScaledVector(outward,.24);
    bend.addScaledVector(D,-bend.dot(D));if(bend.lengthSq()<1e-5)continue;bend.normalize();
    const along=(l1*l1-l2*l2+d*d)/(2*d);
    const elbow=A.clone().addScaledVector(D,along).addScaledVector(bend,Math.sqrt(Math.max(0,l1*l1-along*along)));
    const wrist=A.clone().addScaledVector(D,d);
    rotateToward(r.upper,r.lower,elbow);rotateToward(r.lower,r.wrist,wrist);
  }
}
export function nativeDisplacementGait(actor,dt,ground,walking,floor=()=>ground) {
  const rigs=actor.nativeLegs;
  if(!rigs||rigs.length!==2)return false;
  // Capturing a frame calls step(0). Do not reset the stride on capture.
  if(dt<=0)return Boolean(actor.gait);
  if(!walking||actor.vel<.16){
    if(actor.gait){for(const r of rigs){r.gaitMode=null;r.strideAnchor=null;r.strideStart=null;r.strideGoal=null;r.gaitTarget=null;r.gaitFoot=null;}}
    actor.gait=null;return false;
  }
  const origin=actor.root.position.clone();
  const height=(actor.hs||1), stride=1.10*height, fwd=new THREE.Vector3(Math.sin(actor.yaw),0,Math.cos(actor.yaw)),side=new THREE.Vector3(fwd.z,0,-fwd.x);
  const step=actor.gait||{p:.08,last:origin.clone()};
  const d=origin.clone().sub(step.last);d.y=0;
  step.p+=Math.min(actor.vel*dt,.11)/stride;step.last.copy(origin);actor.gait=step;
  actor.root.updateMatrixWorld(true);
  for(let i=0;i<2;i++){
    const r=rigs[i],lane=THREE.MathUtils.clamp(r.bootLane??(i===0?.12:-.12),-.23,.23);
    const phase=(step.p+i*.5)%1, support=phase<.60;
    const rest=origin.clone().addScaledVector(side,lane);
    const bootHeight=r.bootHeight??.089*height;
    rest.y=floor(rest.x,rest.z)+bootHeight;
    const forwardPlace=rest.clone().addScaledVector(fwd,stride*.29);
    if(r.gaitMode!==support||(support?!r.strideAnchor:!r.strideGoal)){
      const current=pt(r.ankle);
      const previous=r.strideGoal?.clone()||current;
      if(support){
        r.strideAnchor=previous.distanceTo(forwardPlace)<stride*.55?previous:forwardPlace;
        r.strideAnchor.y=floor(r.strideAnchor.x,r.strideAnchor.z)+bootHeight;
      }else{
        r.strideStart=r.strideAnchor?.clone()||current;
        r.strideGoal=rest.clone().addScaledVector(fwd,stride*.63);r.strideGoal.y=floor(r.strideGoal.x,r.strideGoal.z)+bootHeight;
      }
      r.gaitMode=support;
    }
    let g;
    if(support)g=r.strideAnchor;
    else{
      const u=THREE.MathUtils.smoothstep((phase-.60)/.40,0,1);
      g=(r.strideStart||pt(r.ankle)).clone().lerp(r.strideGoal||forwardPlace,u);
      g.y=Math.max(g.y,floor(g.x,g.z)+bootHeight)+Math.sin(Math.PI*u)*.104*height;
    }
    if(g)solve(r,g,.92,fwd);
    r.w=support?1:0; r.prevToe=pt(r.toe);r.hold=null;r.target=null;
    r.gaitFoot=pt(r.ankle).toArray();r.gaitTarget=g?.toArray()||null;
  }
  return true;
}


// Live3D's packaged human GLB has one skinned shoe mesh with both shoes.
// Cache low toe/heel outsole vertices per foot in the bind posture. Sampling
// actual deformed outsole vertices avoids guessing contact from a joint.
export function calibrateBoots(root,legs) {
  const meshes=[];
  root.updateMatrixWorld(true);
  root.traverse(m=>{if(m.isSkinnedMesh&&/shoes|boot/i.test(m.name))meshes.push(m);});
  const invRoot=root.getWorldQuaternion(new THREE.Quaternion()).invert();
  for(const leg of legs){
    const side=leg.ankle.name.includes('Left')?'Left':'Right';
    const outsole=[];
    for(const m of meshes){
      const pos=m.geometry.attributes.position,idx=m.geometry.attributes.skinIndex,w=m.geometry.attributes.skinWeight;
      if(!pos||!idx||!w)continue;
      for(let i=0;i<pos.count;i++){
        const ids=[idx.getX(i),idx.getY(i),idx.getZ(i),idx.getW(i)],ws=[w.getX(i),w.getY(i),w.getZ(i),w.getW(i)];let strength=0;
        for(let j=0;j<4;j++)if(m.skeleton.bones[ids[j]]?.name.includes(side))strength+=ws[j];
        if(strength<.64)continue;
        const v=m.localToWorld(m.getVertexPosition(i,new THREE.Vector3()));
        const z=root.worldToLocal(v.clone()).z;outsole.push({m,i,y:v.y,z});
      }
    }
    if(outsole.length<4)continue;
    leg.bootMeshVertices=outsole.map(({m,i})=>({m,i}));
    const low=outsole.slice().sort((a,b)=>a.y-b.y)[0].y;
    const near=outsole.filter(p=>p.y<=low+.033).sort((a,b)=>a.z-b.z);
    if(!near.length)continue;
    // Cover both ends of the sole, not just the anatomically named toe joint.
    leg.bootSample=Array.from({length:12},(_,j)=>near[Math.round(j*(near.length-1)/11)]);
    leg.bootHeight=THREE.MathUtils.clamp(pt(leg.ankle).y-low,.055,.18);
    leg.bootLane=root.worldToLocal(pt(leg.ankle)).x;
    leg.bootRest=invRoot.clone().multiply(leg.ankle.getWorldQuaternion(new THREE.Quaternion()));
  }
}
function lowestSole(leg,floor) {
  let best=Infinity;
  for(const {m,i} of leg.bootSample){
    const v=m.localToWorld(m.getVertexPosition(i,new THREE.Vector3()));
    best=Math.min(best,v.y-floor(v.x,v.z));
  }
  return best;
}
function flatAnkle(r,root){
  const world=root.getWorldQuaternion(new THREE.Quaternion()).multiply(r.bootRest);
  r.ankle.quaternion.copy(r.ankle.parent.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(world));
  r.ankle.updateWorldMatrix(false,true);
}
export function levelNativeBoots(actor,floor,walking,stepping,dt){
  if(dt<=0||!actor.nativeLegs?.length)return;
  const rigs=actor.nativeLegs.filter(r=>r.bootSample?.length);
  if(!rigs.length)return;
  actor.root.updateMatrixWorld(true);
  const feet=rigs.filter(r=>walking?r.w>=.63:!stepping||lowestSole(r,floor)<.045);
  const fwd=walking?new THREE.Vector3(Math.sin(actor.yaw),0,Math.cos(actor.yaw)):null;
  for(const r of feet){
    flatAnkle(r,actor.root);
    const clearance=lowestSole(r,floor);
    const correction=THREE.MathUtils.clamp(.004-clearance,-.17,.19);
    const goal=pt(r.ankle);goal.y+=correction;
    if(Math.abs(correction)>.001)solve(r,goal,.98,fwd);
    flatAnkle(r,actor.root);
  }
  const lowest=feet.reduce((v,r)=>Math.min(v,lowestSole(r,floor)),Infinity);
  if(lowest<-.002){actor.root.position.y+=Math.min(.125,.003-lowest);actor.root.updateMatrixWorld(true);}
  actor.contactReport=rigs.map(r=>({grounded:feet.includes(r),clearance:lowestSole(r,floor),vertices:r.bootSample.length,ankle:pt(r.ankle).toArray()}));
}


// Preserve the keyframed walk; only correct geometry that would pass into
// an actual plank. This checks the complete visible shoe, also on swing.
export function keepToeAboveDeck(actor, env, ground) {
  if(!actor.nativeLegs?.length||!env?.deckAt)return;
  const v=new THREE.Vector3(), rigs=actor.nativeLegs.filter(r=>r.bootMeshVertices?.length);
  if(!rigs.length)return;
  const above=ground+1.10;
  const measure=(r)=>{
    let min=Infinity;
    for(const {m,i} of r.bootMeshVertices){
      m.getVertexPosition(i,v).applyMatrix4(m.matrixWorld);
      if(v.y>Math.min(above,(env.deckTopMax??above)+.006))continue;
      const y=env.deckAt(v.x,v.z,above);
      if(y!=null)min=Math.min(min,v.y-y);
    }
    return min;
  };
  actor.root.updateMatrixWorld(true);
  const measured=rigs.map(r=>measure(r));let changed=false;
  for(let i=0;i<rigs.length;i++){
    const r=rigs[i],min=measured[i];
    if(!Number.isFinite(min)||min>=.002)continue;
    // Swing legs must not be pulled down or flattened. Lift the offending
    // leg through knee/ankle only, keeping the original upper-body clip.
    const goal=pt(r.ankle);goal.y+=Math.min(.18,.004-min);
    solve(r,goal,1,null);measured[i]=measure(r);changed=true;
  }
  const low=Math.min(...measured),lift=low<.002?Math.min(.17,.0035-low):0;
  if(lift){
    actor.root.position.y+=lift;
    actor.root.updateMatrixWorld(true);
  }
  actor.toeCheck=rigs.map((r,i)=>({min:measured[i]+lift,vertices:r.bootMeshVertices.length,changed}));

}
// Aim only the existing head bone. The body key, feet and authored face stay
// on the original animation. Workspace axes are shared by stage anchors.
export function restoreGaze(a){
  if(a.nativeGaze?.base) a.nativeGaze.bone.quaternion.copy(a.nativeGaze.base);
}
export function nativeStageGaze(a,target,dt){
  const g=a.nativeGaze;
  if(!g)return;
  const b=g.bone, root=a.root;
  const rootQ=root.getWorldQuaternion(g.rootQ);
  let yaw=0, pitch=0;
  if(target){
    b.getWorldPosition(g.direction);
    g.direction.set(target[0]-g.direction.x,target[1]-g.direction.y,target[2]-g.direction.z)
      .applyQuaternion(g.inverse.copy(rootQ).invert());
    if(g.direction.lengthSq()>.015){
      yaw=THREE.MathUtils.clamp(Math.atan2(g.direction.x,g.direction.z),-.60,.60);
      pitch=THREE.MathUtils.clamp(-Math.atan2(g.direction.y,Math.hypot(g.direction.x,g.direction.z)),-.33,.45);
    }
  }
  const t=g.started?1-Math.exp(-Math.max(dt,0)*8):1;
  g.started=true;
  g.yaw+=(yaw-g.yaw)*t;g.pitch+=(pitch-g.pitch)*t;
  g.base.copy(b.quaternion);
  b.parent.getWorldQuaternion(g.parentQ);
  g.intoParent.copy(g.parentQ).invert().multiply(rootQ);
  g.delta.setFromEuler(g.euler.set(g.pitch,g.yaw,0,'YXZ'));
  b.quaternion.premultiply(g.local.copy(g.intoParent).multiply(g.delta).multiply(g.intoParent.invert()));
}
export function makeNativeGaze(root){
  let bone;
  root.traverse(b=>{if(b.isBone&&/Head$/i.test(b.name)&&b.parent)bone=b;});
  if(!bone)return null;
  return {bone,base:bone.quaternion.clone(),direction:new THREE.Vector3(),euler:new THREE.Euler(),
    rootQ:new THREE.Quaternion(),parentQ:new THREE.Quaternion(),inverse:new THREE.Quaternion(),
    intoParent:new THREE.Quaternion(),delta:new THREE.Quaternion(),local:new THREE.Quaternion(),yaw:0,pitch:0,started:false};
}
