// Guard only the picture that goes to the camera. Do not modify any story
// key, animation state, scene data, event, or actor's simulation position.
import * as THREE from 'three';

const byEnv = new WeakMap();
const finite = x => Number.isFinite(x);
const sane = p => p && finite(p.x) && finite(p.y) && finite(p.z);
const vector = (x,y,z) => new THREE.Vector3(x,y,z);
const wallName = /(?:^|_)(?:[a-z_]*wall|partition|rampart|pier(?:\d+|_end))(?:_|$)/i;
const stonework = new Set(['stones','sandbags']);

function point(v){ return Array.isArray(v) && v.length===3 && v.every(finite); }
export function castWallFootprints(objects = []){
  const out=[];
  for(const o of objects){
    if(!o || /^(pp_set_|.*_sill|.*_lintel|.*_rim|.*_crown)/.test(o.id||''))continue;
    const at=point(o.at)?o.at:[0,0,0], angle=finite(o.yaw)?o.yaw:0;
    const c=Math.cos(angle),s=Math.sin(angle);
    const world=([x,y,z])=>[at[0]+c*x+s*z,at[1]+y,at[2]-s*x+c*z];
    let x,y,z,rx,rz,lo,hi,yaw=angle;
    if(o.kind==='beam' && stonework.has(o.style) && point(o.from) && point(o.to) &&
      finite(o.width) && finite(o.thick) && o.width>.8 && o.thick>.09){
      const p=world(o.from),q=world(o.to);
      [x,y,z]=p.map((v,i)=>(v+q[i])/2);
      rx=Math.hypot(q[0]-p[0],q[2]-p[2])/2;rz=o.thick/2;
      yaw=Math.atan2(p[2]-q[2],q[0]-p[0]);
      lo=Math.min(p[1],q[1])-o.width/2-.08;hi=Math.max(p[1],q[1])+o.width/2;
    }else if(o.kind==='box'&&wallName.test(o.id||'')&&point(o.size)&&o.size[1]>.8){
      [x,y,z]=at;rx=o.size[0]/2;rz=o.size[2]/2;lo=y-o.size[1]/2;hi=y+o.size[1]/2;
    }else continue;
    if(rx>.1&&rz>.045)out.push({id:o.id,x,z,rx,rz,lo,hi,c:Math.cos(yaw),s:Math.sin(yaw)});
  }
  return out;
}
function local(p,w){const dx=p.x-w.x,dz=p.z-w.z;return [dx*w.c-dz*w.s,dx*w.s+dz*w.c];}
function toWorld(a,b,y,w){return vector(w.x+w.c*a+w.s*b,y,w.z-w.s*a+w.c*b);}
// Segment versus the wall in its own axes, expanded by the rendered body's
// radius. The compiler emits separate piers, so a real gate stays open.
function wallHit(p,q,w,r){
  const a=local(p,w),b=local(q,w);
  const x=[a[0],p.y,a[1]],y=[b[0],q.y,b[1]];
  const mn=[-w.rx-r,w.lo-1.48,-w.rz-r],mx=[w.rx+r,w.hi-.04,w.rz+r];
  let t0=0,t1=1;
  for(let i=0;i<3;i++){
    const d=y[i]-x[i];
    if(Math.abs(d)<1e-8){if(x[i]<mn[i]||x[i]>mx[i])return null;continue;}
    let a=(mn[i]-x[i])/d,b=(mx[i]-x[i])/d;
    if(a>b)[a,b]=[b,a];
    t0=Math.max(t0,a);t1=Math.min(t1,b);
    if(t0>t1)return null;
  }
  return t0;
}
export function picturePosition(prev,desired,walls,r=.32){
  let p=(sane(prev)?prev:desired).clone();
  let id=null;
  // Initial authored placements can already be inside the geometry. Only
  // move the composited mesh to a nearby safe surface, never its story state.
  for(let i=0;i<5;i++){
    const w=walls.find(w=>wallHit(p,p,w,r)===0);
    if(!w)break;
    id=w.id;
    const [x,z]=local(p,w),bx=w.rx+r+.06,bz=w.rz+r+.06;
    const options=[[-bx,z],[bx,z],[x,-bz],[x,bz]].sort((a,b)=>Math.hypot(a[0]-x,a[1]-z)-Math.hypot(b[0]-x,b[1]-z));
    p=toWorld(options[0][0],options[0][1],p.y,w);
  }
  if(walls.some(w=>wallHit(p,p,w,r)===0))return {p,wall:id,visible:false};
  let t=1;
  for(const w of walls){const f=wallHit(p,desired,w,r);if(f!=null&&f<t){t=f;id=w.id;}}
  if(t<1){
    t=Math.max(0,t-.055/Math.max(.055,p.distanceTo(desired)));
    return {p:p.lerp(desired,t),wall:id,visible:true};
  }
  return {p:desired.clone(),wall:id,visible:true};
}
function planeClamp(x,r){return finite(r)?Math.max(-r,Math.min(r,x)):x;}
export function cameraLineOpen(eye,aim,env,ray=new THREE.Raycaster()){
  if(!sane(eye)||!sane(aim))return false;
  const H=env.hgt;
  const len=eye.distanceTo(aim);
  if(len<1.4 || eye.y < H(eye.x,eye.z)+.32)return false;
  const n=Math.max(12,Math.min(96,Math.ceil(len/.55)));
  for(let i=1;i<n;i++){
    const f=i/n, x=eye.x+(aim.x-eye.x)*f, y=eye.y+(aim.y-eye.y)*f, z=eye.z+(aim.z-eye.z)*f;
    if(y<H(x,z)+.14 && (1-f)*len>.65)return false;
  }
  if(!env.solids?.length)return true;
  ray.set(eye,aim.clone().sub(eye).normalize());ray.near=.05;ray.far=len-.3;
  for(const solid of env.solids){
    if(!solid.meshes?.length||solid.box.distanceToPoint(aim)<.45||!ray.ray.intersectsBox(solid.box))continue;
    if(ray.intersectObjects(solid.meshes,false).length)return false;
  }
  return true;
}
export function recoverPictureCamera(eye,aim,env,size,last,ray){
  const H=env.hgt;
  const hx=(size?.[0]??Infinity)/2-2,hz=(size?.[1]??Infinity)/2-2;
  const inside=p=>Math.abs(p.x)<=hx && Math.abs(p.z)<=hz;
  if(inside(eye)&&cameraLineOpen(eye,aim,env,ray))return {eye,aim};
  const base=eye.clone(), dist=eye.clone().sub(aim).setY(0);
  if(dist.lengthSq()<2)dist.set(4,0,2);
  const candidate=(p,a)=>{
    p.x=planeClamp(p.x,hx);p.z=planeClamp(p.z,hz);
    p.y=Math.max(p.y,H(p.x,p.z)+1.05);
    return cameraLineOpen(p,a,env,ray)?{eye:p,aim:a}:null;
  };
  for(const rot of [0,.32,-.32,.63,-.63,.95,-.95])for(const dy of [1.5,3,5.5,8]){
    const dx=dist.x*Math.cos(rot)+dist.z*Math.sin(rot),dz=dist.z*Math.cos(rot)-dist.x*Math.sin(rot);
    const p=vector(aim.x+dx,base.y+dy,aim.z+dz);
    const q=candidate(p,aim);if(q)return q;
  }
  for(const f of [.16,.30,.45,.59]){
    const p=eye.clone().lerp(aim,f);
    for(const lift of [1.5,4,7]){const q=candidate(p.clone().add(vector(0,lift,0)),aim);if(q)return q;}
  }
  if(last&&inside(last.eye)&&cameraLineOpen(last.eye,last.aim,env,ray))return last;
  // A high scenic fallback keeps the authored focus without inventing
  // another action. Clamp to the real width of the stage.
  const a=aim.clone();a.y=Math.max(a.y,H(a.x,a.z)+.7);
  const p=base.clone();
  p.y=Math.max(p.y+5,a.y+9,H(p.x,p.z)+3);
  return candidate(p,a)??{eye,aim};
}
function noteOnce(story,st,key,what,more={}){
  if(st.reported.has(key))return;
  st.reported.add(key);
  story.note?.({what,made:'guarded',...more});
}
export function prepareFinalPicture(story,camera,manual=false){
  const env=story.env,stage=story.sc?.nativeStage;
  if(!stage||typeof env?.hgt!=='function')return ()=>{};
  let st=byEnv.get(env);
  if(!st){st={walls:castWallFootprints(stage.objects),prev:new WeakMap(),ray:new THREE.Raycaster(),reported:new Set(),last:null};byEnv.set(env,st);}
  const restore=[];
  if(st.walls.length){
    const cast=[...(story.actors||[]),...(story.battle?.units||[]).flatMap(u=>u.men||[])];
    for(const a of cast){
      const root=a?.root,p=root?.position;
      if(!sane(p)||a.horse||root.visible===false)continue;
      const radius=Math.min(.52,Math.max(.27,.32*(a.hs||1)));
      const {p:q,wall,visible}=picturePosition(st.prev.get(root),p,st.walls,radius);
      if(wall){
        noteOnce(story,st,'wall:'+wall,'picture-wall',{wall});
        restore.push([root,p.clone(),root.visible]);
        if(!visible)root.visible=false;
        else{
          const oldHeight=env.hgt(p.x,p.z),newHeight=env.hgt(q.x,q.z);
          q.y+=finite(oldHeight)&&finite(newHeight)?newHeight-oldHeight:0;
          root.position.copy(q);root.updateMatrixWorld(true);
        }
      }
      if(visible)st.prev.set(root,q.clone());
    }
  }
  if(!manual && sane(story.camState?.la)){
    const eye=camera.position.clone(),aim=story.camState.la.clone();
    const result=recoverPictureCamera(eye,aim,env,stage.terrain?.size,st.last,st.ray);
    if(result.eye!==eye || result.aim!==aim){
      camera.position.copy(result.eye);camera.lookAt(result.aim);camera.updateMatrixWorld(true);
      noteOnce(story,st,'camera','picture-camera');
    }
    if(cameraLineOpen(result.eye,result.aim,env,st.ray))st.last={eye:result.eye.clone(),aim:result.aim.clone()};
  }
  return ()=>{for(const [root,p,visible] of restore){root.position.copy(p);root.visible=visible;root.updateMatrixWorld(true);}};
}
