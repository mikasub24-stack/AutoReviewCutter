import * as T from 'three';
const V=a=>new T.Vector3(...a);
function rod(g,a,b,r,m,n=9){
 const d=b.clone().sub(a),k=new T.Mesh(new T.CylinderGeometry(r,r,d.length(),n),m);
 k.position.copy(a).lerp(b,.5);k.quaternion.setFromUnitVectors(V([0,1,0]),d.normalize());k.castShadow=k.receiveShadow=true;g.add(k);return k;
}
function box(g,a,b,w,h,m){
 const d=b.clone().sub(a),k=new T.Mesh(new T.BoxGeometry(w,h,d.length()),m);
 k.position.copy(a).lerp(b,.5);k.quaternion.setFromUnitVectors(V([0,0,1]),d.normalize());k.castShadow=k.receiveShadow=true;g.add(k);
}
export function fracturedPlank(w,h,d,front,back,material,seed=3){
 const g=new T.Group();const x=w/2,z=d/2,poly=[];
 let rng=()=>((seed=Math.imul(seed,1664525)+1013904223|0)>>>0)/4294967296;
 const teeth=(side,cut)=>Array.from({length:13},(_,i)=>[-x+w*i/12,side*(z+(cut?(i%2?-.33:.18)*d*rng():0))]);
 const A=teeth(-1,back),B=teeth(1,front);poly.push(...A,...B.slice().reverse());
 const mesh=new T.Mesh(new T.ExtrudeGeometry(new T.Shape(poly.map(([a,b])=>new T.Vector2(a,-b))),{depth:h,bevelEnabled:false}),material);
 mesh.rotateX(-Math.PI/2);mesh.position.y=-h/2;mesh.castShadow=mesh.receiveShadow=true;g.add(mesh);
 const raw=new T.MeshStandardMaterial({color:0xc29a6e,roughness:.93,side:T.DoubleSide});
 for(const points of [back&&A,front&&B].filter(Boolean)){
  const p=[];
  for(let i=1;i<points.length;i++){const [a,b]=points[i-1],[c,e]=points[i];p.push(a,-h/2,b,c,-h/2,e,a,h/2,b,a,h/2,b,c,-h/2,e,c,h/2,e);}
  const geom=new T.BufferGeometry();geom.setAttribute('position',new T.Float32BufferAttribute(p,3));geom.computeVertexNormals();
  const strip=new T.Mesh(geom,raw);strip.scale.y=1.008;g.add(strip);
 }
 return g;
}
export function scenicBridge(o,mat){
 const g=new T.Group(),a=V(o.from),b=V(o.to),line=b.clone().sub(a),L=line.length(),side=V([line.z,0,-line.x]).normalize();
 const at=(f,x,y)=>a.clone().addScaledVector(line,f).addScaledVector(side,x).add(V([0,y,0]));
 if(o.style==='log'){
  rod(g,at(0,0,-o.thick/2),at(1,0,-o.thick/2),o.width*.49,mat,17);
  box(g,at(.02,0,0),at(.98,0,0),o.width*.62,o.thick*.45,mat);return g;
 }
 const bamboo=o.style==='bamboo',n=Math.max(3,Math.min(12,Math.ceil(L/1.6))),r=bamboo?.05:.043;
 const rope=new T.MeshStandardMaterial({color:bamboo?0x583d26:0x713b29,roughness:.9});
 for(let i=0;i<n;i++){
  const f=i/n,q=(i+1)/n;
  for(const s of [-1,1]){
   const x=s*o.width*.46,y=bamboo?.72:1.05;
   rod(g,at(f,x,-.1),at(f,x,y),r,mat,bamboo?12:4);
   rod(g,at(f,x,y),at(q,x,y),r,mat,bamboo?12:4);
   if(bamboo){
    for(let z=0;z<3;z++)rod(g,at(f,x,y-.037+z*.019),at(f,x,y-.018+z*.019),r*1.28,rope);
   }else{
    rod(g,at(f,x,-.1),at(q,x,y),r*.85,rope,4);
    rod(g,at(f,x,-.17),at(q,x,-.17),r*1.15,mat,4);
   }
  }
  if(bamboo){for(let k=0;k<5;k++)rod(g,at(f+(q-f)*k/5,-o.width*.48,0),at(f+(q-f)*k/5,o.width*.48,0),r,mat,10);}
 }
 if(!bamboo)box(g,at(0,0,0),at(1,0,0),o.width,o.thick,mat);
 return g;
}
