// Cinematography only: an optional recognition shot for an actor whose
// existing rendered face is on set. No coordinates or story events change.
import * as THREE from 'three';
import { cameraLineOpen } from './stage-picture-guard.js';
const byEnv=new WeakMap();
const permitted=/^(?:move_walk(?:_[a-z]+)?|pose_(?:stand|point|offer|kneel|sit|wave|hold_letter)|stand|walk|point|kneel|sit|wave)$/;
const ok=p=>p&&Number.isFinite(p.x)&&Number.isFinite(p.y)&&Number.isFinite(p.z);
const V=(x,y,z)=>new THREE.Vector3(x,y,z);
export function portraitCandidate(root,head,yaw,env,size,ray,height=1.78){
  if(!ok(root)||!ok(head)||!Number.isFinite(yaw)||typeof env?.hgt!=='function')return null;
  const h=Math.max(1.35,Math.min(2.3,height));
  const aim=V(head.x,head.y-.30*h/1.78,head.z);
  const d=V(Math.sin(yaw),0,Math.cos(yaw)),r=V(d.z,0,-d.x);
  const hx=(size?.[0]??Infinity)/2-.65,hz=(size?.[1]??Infinity)/2-.65;
  for(const [far,side,up] of [[3.1,1.1,.10],[3.1,-1.1,.10],[3.8,1.45,.2],[3.8,-1.45,.2],[4.25,0,.55],[4.6,2,.75],[4.6,-2,.75]]){
    const eye=aim.clone().addScaledVector(d,far*h/1.78).addScaledVector(r,side*h/1.78);
    eye.y=head.y+up;
    if(Math.abs(eye.x)>hx||Math.abs(eye.z)>hz)continue;
    eye.y=Math.max(eye.y,env.hgt(eye.x,eye.z)+1.28);
    if(cameraLineOpen(eye,aim,env,ray)&&cameraLineOpen(eye,head,env,ray))return {eye,aim,fov:35};
  }
  return null;
}
export function applyNamedPortrait(story,cam,manual=false){
  const p=story.sc?.namedPortrait,stage=story.sc?.nativeStage,env=story.env;
  if(manual||!p||!stage||stage.cameraMode==='script'||!env||story.T<p.t0||story.T>=p.t1)return false;
  const a=(story.actors||[]).find(a=>a.id===p.id);
  if(!a?.root||a.dead||!a.root.visible||!ok(a.root.position)||(a.cur&&!permitted.test(a.cur)))return false;
  let st=byEnv.get(env);
  if(!st){st={ray:new THREE.Raycaster(),warned:false,head:V(0,0,0)};byEnv.set(env,st);}
  const headBone=a.m?.getObjectByName('mixamorigHead')||a.m?.getObjectByName('mixamorig:Head');
  const g=a.root.position, scale=Number.isFinite(a.hs)?a.hs:1;
  const raw=headBone?headBone.getWorldPosition(st.head):st.head.copy(g).add(V(0,1.6*scale,0));
  const head=V(raw.x,Math.max(g.y+1.25*scale,raw.y),raw.z);
  const q=portraitCandidate(g,head,a.yaw??a.root.rotation.y,env,stage.terrain?.size,st.ray,1.78*scale);
  if(!q)return false;
  cam.position.copy(q.eye);cam.fov=q.fov;cam.updateProjectionMatrix();cam.lookAt(q.aim);cam.updateMatrixWorld(true);
  if(!st.warned){st.warned=true;story.note?.({what:'named-portrait',made:'guarded',name:p.name});}
  return true;
}
