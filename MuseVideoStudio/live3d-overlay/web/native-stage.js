import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import * as Nature from './nature.js';
import {nativeWeather} from './native-clouds.js';
import { fracturedPlank, scenicBridge } from './native-bridge-detail.js';
import { scenicShelter } from './native-shelters.js';
import { scenicWatercraft } from './native-watercraft.js';

// A closed data format, never executable code from a story prompt.
import './mesh-kit.js';
import './native-validate.js';
const {checkNativeScene,checkPeriodBrief}=globalThis.Live3DSceneValidator;
export {checkNativeScene,checkPeriodBrief};
const die = (p) => { throw new Error('Dựng cảnh 3D: ' + p); };
const rng = seed => { let n=seed>>>0;return ()=>((n=(Math.imul(n,1664525)+1013904223)>>>0)/4294967296); };
const V = a => new THREE.Vector3(...a);
function segment(keys,p) {
  let i=0;while(i+1<keys.length&&keys[i+1].p<=p)i++;
  const a=keys[i], b=keys[i+1], f=!b||b.cut?0:THREE.MathUtils.smoothstep(p,a.p,b.p);
  return [a,b||a,f];
}
// Sơn quân dụng trên gỗ: màu sơn nằm trong ảnh (vật liệu để trắng) vì chỗ tróc sơn phải lộ gỗ nâu,
// nhân màu không làm được. Sơn bạc loang theo mảng, thấy vân gỗ mờ bên dưới, tróc nhiều ở mép, bẩn ở chân.
function paintTexture(m,seed){
  const n=128,c=document.createElement('canvas');c.width=c.height=n;const ctx=c.getContext('2d'),data=ctx.createImageData(n,n),r=rng(seed);
  const base=new THREE.Color(m.color),wood=new THREE.Color('#5e4430'),grey=new THREE.Color('#8d8b7c');
  const chips=[];for(let i=0;i<46;i++){const e=r();const u=e<.7?(r()<.5?r()*.09:1-r()*.09):r(),v=r();chips.push(r()<.5?[u,v,.006+r()*.018]:[v,u,.006+r()*.018]);}
  for(let y=0;y<n;y++)for(let x=0;x<n;x++){
    const p=(x+y*n)*4,u=x/n,v=y/n,a=2*Math.PI*u,b=2*Math.PI*v;
    const fade=.5+.25*Math.sin(a*2+1.3*Math.sin(b*3))+.25*Math.sin(b*5+a)*Math.cos(a*3);
    const grain=.05*Math.sin(b*13+1.1*Math.sin(a*2))+.025*Math.sin(b*41+.5*Math.sin(a*6));
    let chip=0;for(const [cu,cv,rad] of chips){const d=Math.hypot((u-cu)*1.6,v-cv)+.004*Math.sin(x*1.7+y*2.3);if(d<rad)chip=1;else if(d<rad*1.35)chip=Math.max(chip,.35);}
    const col=base.clone().lerp(grey,.06+.16*fade).multiplyScalar(1+grain+(r()-.5)*.07).multiplyScalar(1-.18*Math.max(0,v-.82)/.18);
    const out=(chip>=1?wood.clone().multiplyScalar(.9+.2*r()):chip>0?col.clone().multiplyScalar(.82):col).convertLinearToSRGB();
    data.data[p]=Math.min(255,out.r*255);data.data[p+1]=Math.min(255,out.g*255);data.data[p+2]=Math.min(255,out.b*255);data.data[p+3]=255;
  }
  ctx.putImageData(data,0,0);const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.wrapS=t.wrapT=THREE.RepeatWrapping;return t;
}
function texture(m,seed) {
  if(m.finish==='paint')return paintTexture(m,seed);
  if(!['wood','stone','ground','fabric','metal','leaf'].includes(m.finish))return null;
  const n=96, c=document.createElement('canvas');c.width=c.height=n;const ctx=c.getContext('2d'), data=ctx.createImageData(n,n), r=rng(seed);
  for(let y=0;y<n;y++)for(let x=0;x<n;x++){
    const p=(x+y*n)*4, a=2*Math.PI*x/n, b=2*Math.PI*y/n;
    // Gỗ: vân sớm/muộn chạy dọc, sợi mảnh, thêm vết mắt gỗ và loang nhẹ để không ra màu phẳng.
    const knot=Math.exp(-((Math.sin(a*1)*.5+.5-.3)**2+(Math.sin(b*2)*.5+.5-.6)**2)*60);
    const pattern=m.finish==='wood'?16*Math.sin(b*11+1.1*Math.sin(a*2)+knot*6)+8*Math.sin(b*37+.6*Math.sin(a*5))+5*Math.sin(a*61+b*3)-30*knot-6*Math.cos(a*2+b):m.finish==='fabric'?6*Math.cos(a*17)*Math.cos(b*17):12*Math.sin(a*3)*Math.cos(b*4)+9*Math.cos(a*7+b*3);
    const v=Math.max(0,Math.min(255,219+pattern+(r()-.5)*(m.finish==="wood"?56:37)));
    data.data[p]=data.data[p+1]=data.data[p+2]=v;data.data[p+3]=255;
  }
  ctx.putImageData(data,0,0);const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.wrapS=t.wrapT=THREE.RepeatWrapping;return t;
}
// Deterministic, tiling micro-detail. The normal and roughness maps remain
// separate from color so marks shade differently as the camera/light moves.
function craftSurface(kind,seed){
  const n=128, length=n*n, rnd=rng(seed), h=new Float32Array(length), tones=new Float32Array(length);
  const normal=new Uint8Array(length*4), color=new Uint8Array(length*4), rough=new Uint8Array(length*4);
  const terra=kind==='terracotta', glaze=kind==='glazed_clay', brass=kind==='aged_brass';
  const sat=v=>Math.round(Math.max(0,Math.min(255,v)));
  for(let y=0;y<n;y++)for(let x=0;x<n;x++){
    const i=x+y*n,a=x/n*Math.PI*2,b=y/n*Math.PI*2, grain=rnd()-.5;
    const clay=Math.sin(a*4+b*3)*.31+Math.cos(a*9-b*7)*.18+Math.cos(a*16+b*11)*.12;
    const rings=Math.sin(b*14+.46*Math.sin(a*3))*.30+Math.cos(b*28+.22*Math.cos(a*5))*.11;
    const stains=Math.sin(a*3-b*4)*Math.cos(a*6+b*5)*.45+Math.cos(a*2+b*2)*.12;
    h[i]=brass?.07*grain+.12*stains:glaze?.07*clay+.09*rings+.018*grain:.22*clay+.19*rings+.19*grain;
    tones[i]=(brass?stains:clay*.62+rings*.21)+grain*(terra?.24:.075);
  }
  for(let y=0;y<n;y++)for(let x=0;x<n;x++){
    const i=x+y*n,k=i*4,t=tones[i], val=brass?218:terra?231:239;
    const dx=h[(x+1)%n+y*n]-h[(x+n-1)%n+y*n], dy=h[x+((y+1)%n)*n]-h[x+((y+n-1)%n)*n], w=Math.hypot(dx,dy,1);
    normal.set([sat(127.5*(1-dx/w)),sat(127.5*(1-dy/w)),sat(127.5*(1+1/w)),255],k);
    color.set([sat(val+t*58),sat(val+t*(brass?76:47)),sat(val+t*(brass?87:34)),255],k);
    const r=sat((brass?154:glaze?100:238)+t*(brass?76:45));
    rough.set([r,r,r,255],k);
  }
  function data(bytes,srgb=false){
    const t=new THREE.DataTexture(bytes,n,n); t.wrapS=t.wrapT=THREE.RepeatWrapping;
    t.magFilter=THREE.LinearFilter;t.minFilter=THREE.LinearMipmapLinearFilter;t.generateMipmaps=true;
    if(srgb)t.colorSpace=THREE.SRGBColorSpace;t.needsUpdate=true;return t;
  }
  return {map:data(color,true),normalMap:data(normal),roughnessMap:data(rough)};
}
// Corner-cut convex cross-sections while keeping the original dimensions.
// Retain authored supports/anchors and the lip opening instead of scaling the model.
function roundRim(rim){
  const dense=rim.flatMap((a,i)=>{const b=rim[(i+1)%rim.length];return [.24,.76].map(u=>[a[0]+(b[0]-a[0])*u,a[1]+(b[1]-a[1])*u]);});
  const bounds=(rows,j)=>[Math.min(...rows.map(p=>p[j])),Math.max(...rows.map(p=>p[j]))];
  const ext=[0,1].map(j=>[bounds(rim,j),bounds(dense,j)]);
  return dense.map(v=>v.map((x,j)=>{const [[lo,hi],[a,b]]=ext[j];return lo+(x-a)/(b-a)*(hi-lo);}));
}
// Project a face grid onto the hull of an inset box and a radius.  The center
// span stays flat and the outer dimensions stay exact; only edge normals turn.
function easedBox(w,h,d,r){
  const dims=[w,h,d], half=dims.map(x=>x*.5);
  const geom=new THREE.BoxGeometry(w,h,d,5,5,5);
  const pos=geom.getAttribute('position'), nor=geom.getAttribute('normal'), uv=geom.getAttribute('uv');
  const samples=e=>[-e,-e+r*.45,-e+r,e-r,e-r*.45,e];
  const grids=half.map(samples);
  const p=[0,0,0], clipped=[0,0,0], normal=[0,0,0], q=[0,0,0];
  for(let i=0;i<pos.count;i++){
    p[0]=pos.getX(i);p[1]=pos.getY(i);p[2]=pos.getZ(i);
    const face= Math.abs(nor.getX(i))>.5?0:Math.abs(nor.getY(i))>.5?1:2;
    for(let a=0;a<3;a++){
      const v=grids[a][Math.max(0,Math.min(5,Math.round((p[a]/dims[a]+.5)*5)))];
      const k=half[a]-r;
      clipped[a]=Math.max(-k,Math.min(k,v));normal[a]=v-clipped[a];
    }
    const l=Math.hypot(...normal);
    for(let a=0;a<3;a++){normal[a]/=l;q[a]=clipped[a]+normal[a]*r;}
    // Follow BoxGeometry face orientation, but avoid stretching grain at the bevel.
    const uAxis=face===0?2:0, vAxis=face===1?2:1;
    const sign=face===0?-nor.getX(i):face===2?nor.getZ(i):1;
    const vSign=face===1?-nor.getY(i):1;
    uv.setXY(i,.5+sign*q[uAxis]/dims[uAxis],.5+vSign*q[vAxis]/dims[vAxis]);
    pos.setXYZ(i,...q);nor.setXYZ(i,...normal);
  }
  geom.computeBoundingBox();geom.computeBoundingSphere();
  return geom;
}
function support(mesh, shadows=true){mesh.castShadow=shadows;mesh.receiveShadow=true;return mesh;}
// Độ sáng tuyến tính trung bình của từng kênh ảnh đá: chia ra để màu Muse gửi là màu trung bình thật của đá, ảnh chỉ thêm vân.
const ROCK_MEAN=[187,149,113].map(v=>Math.pow(v/255,2.2));
// Một hòn đá: hộp chia ô, bo tròn góc rồi méo ngẫu nhiên, vân đá chiếu theo mặt nên mỗi hòn mang vân riêng.
function rockLump(r,sx,sy,sz,round=.38,bump=.16){
  let g=new THREE.BoxGeometry(1,1,1,3,2,3);g.deleteAttribute('normal');g.deleteAttribute('uv');g=mergeGeometriesSafe(g);
  const p=g.attributes.position,ph=[r()*6.3,r()*6.3,r()*6.3];
  for(let k=0;k<p.count;k++){
    const v=new THREE.Vector3(p.getX(k),p.getY(k),p.getZ(k)),n=v.clone().normalize().multiplyScalar(.62);
    v.lerp(n,round);const w=1+bump*(Math.sin(v.x*7.1+ph[0])*Math.cos(v.z*6.3+ph[1])+.6*Math.sin(v.y*8.7+ph[2]));
    p.setXYZ(k,v.x*sx*w,v.y*sy*(1+(w-1)*.5),v.z*sz*w);
  }
  g=g.toNonIndexed();g.computeVertexNormals();
  const q=g.attributes.position,uv=new Float32Array(q.count*2),a=new THREE.Vector3(),b=new THREE.Vector3(),c=new THREE.Vector3(),ou=r()*4,ov=r()*4;
  for(let t=0;t<q.count;t+=3){a.fromBufferAttribute(q,t);b.fromBufferAttribute(q,t+1);c.fromBufferAttribute(q,t+2);
    const nn=b.clone().sub(a).cross(c.clone().sub(a));const ax=Math.abs(nn.x),ay=Math.abs(nn.y),az=Math.abs(nn.z);
    for(let j=0;j<3;j++){const v=[a,b,c][j];let u,w;if(ay>=ax&&ay>=az){u=v.x;w=v.z;}else if(ax>=az){u=v.z;w=v.y;}else{u=v.x;w=v.y;}uv[(t+j)*2]=u*.55+ou;uv[(t+j)*2+1]=w*.55+ov;}}
  g.setAttribute('uv',new THREE.BufferAttribute(uv,2));return g;
}
function mergeGeometriesSafe(g){ // gộp đỉnh trùng của hộp để méo không làm nứt mặt
  const p=g.attributes.position,map=new Map(),pos=[],remap=new Uint32Array(p.count);
  for(let k=0;k<p.count;k++){const key=[p.getX(k),p.getY(k),p.getZ(k)].map(v=>Math.round(v*1e4)).join(',');
    if(!map.has(key)){map.set(key,pos.length/3);pos.push(p.getX(k),p.getY(k),p.getZ(k));}remap[k]=map.get(key);}
  const idx=g.index?Array.from(g.index.array,i=>remap[i]):Array.from(remap);
  const out=new THREE.BufferGeometry();out.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));out.setIndex(idx);return out;
}
function rockMaterial(base,tex){
  const m=new THREE.MeshStandardMaterial({color:'#ffffff',vertexColors:true,roughness:.93,metalness:0});
  if(tex?.diff){m.map=tex.diff;m.normalMap=tex.nor||null;m.roughnessMap=tex.rough||null;if(m.normalMap)m.normalScale.setScalar(.9);
    for(const t of [m.map,m.normalMap,m.roughnessMap])if(t){t.wrapS=t.wrapT=THREE.RepeatWrapping;t.needsUpdate=true;}}
  m.userData.nativeOwnedPbr=!!tex?.diff;m.userData.rockBase=base;return m;
}
function rockColor(out,base,f,tex){ // màu đỉnh: màu đá Muse gửi ÷ độ sáng trung bình của ảnh vân
  out.copy(base).multiplyScalar(f);if(tex?.diff){out.r/=ROCK_MEAN[0]*1.05;out.g/=ROCK_MEAN[1]*1.05;out.b/=ROCK_MEAN[2]*1.05;}return out;
}
// Tường đá khan (Ariobarzanes chặn đèo): đá hộc to nhỏ khác nhau xếp so le từng lớp, chân tường to, đỉnh lởm chởm,
// chân tường cắm sâu xuống đất để chỗ đất lồi lõm không hở chân.
function stoneWall(a,b,height,depth,mat,seed,tex){
  const r=rng(seed),d=b.clone().sub(a).setY(0),len=d.length(),sink=1.1,geos=[],col=new THREE.Color();
  const base=(mat.color?mat.color.clone():new THREE.Color('#857d6e')),grey=new THREE.Color('#77746c'),ochre=new THREE.Color('#8f7a58'),dirt=new THREE.Color('#5c5444');
  let y=-sink,c=0;
  while(y<height-.08){
    const top=y>height-.5,ch=Math.min(height-y,top?.22+r()*.18:.26+r()*.2),rows=Math.max(1,Math.round(depth*(1-.18*Math.max(0,y)/height)/.55)),
      dw=depth*(1-.18*Math.max(0,y)/height);
    for(let w=0;w<rows;w++){
      let u=-(c%2)*.35-r()*.3;
      while(u<len){
        const sl=.42+r()*.62,h=ch*(.85+r()*.3)*(top?.7+r()*.6:1),sd=dw/rows*(1.02+r()*.12);
        if(top&&r()<.12){u+=sl;continue;}   /* đỉnh tường sứt vài chỗ */
        const g=rockLump(r,sl*1.04,h,sd,.3+r()*.15,.1+r()*.08);
        g.rotateY((r()-.5)*.14);g.rotateZ((r()-.5)*.08);
        const cx=Math.min(len,u+sl/2);g.translate(cx-len/2,y+h/2,(w-(rows-1)/2)*dw/rows+(r()-.5)*.05);
        col.copy(base).lerp(r()<.5?grey:ochre,r()*.35).multiplyScalar(.74+.34*r()).lerp(dirt,Math.max(0,.35-.35*(y+sink)/(sink+.8)));
        rockColor(col,col.clone(),1,tex);
        const cs=new Float32Array(g.attributes.position.count*3),pp=g.attributes.position;
        for(let k=0;k<cs.length;k+=3){const yy=(pp.getY(k/3)-y)/h,f=.8+.2*Math.min(1,yy*1.6);cs[k]=col.r*f;cs[k+1]=col.g*f;cs[k+2]=col.b*f;}
        g.setAttribute('color',new THREE.BufferAttribute(cs,3));geos.push(g);u+=sl;
      }
    }
    y+=ch;c++;
  }
  const mesh=support(new THREE.Mesh(mergeGeometries(geos),rockMaterial(base,tex)));
  mesh.position.set((a.x+b.x)/2,Math.min(a.y,b.y)-height/2,(a.z+b.z)/2);mesh.rotation.y=Math.atan2(-d.z,d.x);
  mesh.userData.nativeStones={courses:c};return mesh;
}
// Full-depth masonry for the two Persepolis sets. No planar face overlays,
// texture, or smooth coping. Appearance only; layout and timing are unchanged.
function coarsePersepolisStone(r,sx,sy,sz,round,bump){
  const box=new THREE.BoxGeometry(1,1,1,7,5,6);
  const g=mergeGeometriesSafe(box),p=g.getAttribute('position'),phase=[r()*6.3,r()*6.3,r()*6.3];box.dispose();
  for(let i=0;i<p.count;i++){
    const x=p.getX(i),y=p.getY(i),z=p.getZ(i);
    const n=new THREE.Vector3(x,y,z).normalize();
    const roll=Math.sin(x*7+phase[0])*Math.cos(y*6+z*4+phase[1]);
    const chips=Math.sin(x*14+z*8+phase[1])*Math.cos(y*13+phase[2])*.26;
    const grain=Math.sin(x*38+y*21+phase[2])*Math.cos(z*31-y*13+phase[0])*.095;
    const k=bump*(roll*.68+chips+grain);
    const chip=Math.max(0,Math.abs(x+.17*z)+Math.abs(y-.1*z)-.72)*(.35+.14*Math.sin(z*5+phase[1]));
    const v=new THREE.Vector3(x,y,z).lerp(n.clone().multiplyScalar(.59),round);
    v.addScaledVector(n,k-chip);
    p.setXYZ(i,v.x*sx,v.y*sy,v.z*sz);
  }
  g.computeVertexNormals();const out=g.toNonIndexed();g.dispose();
  const pp=out.getAttribute('position'), normals=out.getAttribute('normal'),uv=new Float32Array(pp.count*2);
  const a=new THREE.Vector3(),b=new THREE.Vector3(),c=new THREE.Vector3(),q=new THREE.Vector3();
  for(let i=0;i<pp.count;i+=3){
    a.fromBufferAttribute(pp,i);b.fromBufferAttribute(pp,i+1).sub(a); c.fromBufferAttribute(pp,i+2).sub(a);
    b.cross(c).normalize();
    for(let j=i;j<i+3;j++){q.fromBufferAttribute(normals,j).lerp(b,.48).normalize();normals.setXYZ(j,q.x,q.y,q.z);}
  }
  for(let i=0;i<pp.count;i++){const nz=Math.abs(out.attributes.normal.getZ(i))>.5;
    uv[2*i]=(nz?pp.getX(i):pp.getZ(i))*.81+phase[0];uv[2*i+1]=pp.getY(i)*.81+phase[1];}
  out.setAttribute('uv',new THREE.BufferAttribute(uv,2));return out;
}

function persepolisMasonry(crown,left,right,plain,mat,seed,tex){
  const r=rng(seed), group=new THREE.Group(), geo=[];
  const gray=new THREE.Color('#77746b'), earth=new THREE.Color('#a19783');
  const depth=plain?plain.size[2]:crown.depth;
  const H=plain?plain.size[1]:Math.max(...crown.points.map(p=>p[1]));
  const W=plain?plain.size[0]:left.size[0]+right.size[0]+Math.max(...crown.points.map(p=>p[0]))-Math.min(...crown.points.map(p=>p[0]));
  const opening=crown?.points.slice(0,-2), x=opening?(opening[0][0]+opening.at(-1)[0])/2:0;
  const rad=opening?Math.abs(opening[0][0]-x):0, spring=opening?opening[0][1]:0, border=.32;
  const add=(g)=>{
    const p=g.getAttribute('position'), vals=new Float32Array(p.count*3);
    const tone=mat.color.clone().lerp(r()<.55?gray:earth,.2+r()*.42).multiplyScalar(.72+r()*.39);
    for(let i=0;i<p.count;i++){
      const x=p.getX(i),y=p.getY(i),z=p.getZ(i);
      const m=.08*Math.sin(x*19+y*14+z*7)*Math.cos(z*27-y*22)+.033*Math.sin(x*65-y*41+z*23);
      const f=.91+.09*Math.min(1,Math.max(0,y/H*2))+m;
      vals.set([tone.r*f,tone.g*f,tone.b*f],i*3);
    }
    g.setAttribute('color',new THREE.BufferAttribute(vals,3));geo.push(g);
  };
  let y=-.14;
  while(y<H-.12){
    const cap=H-y<.54, ch=Math.min(H-y,.33+r()*.26), cy=y+ch/2;
    let ranges=[[-W/2,W/2]];
    if(opening && y<spring+rad+border){
      const t=Math.max(0,y-spring);
      const hole=Math.sqrt(Math.max(0,(rad+border)**2-t*t));
      if(hole>.02)ranges=[[-W/2,x-hole],[x+hole,W/2]];
    }
    for(const [lo,hi] of ranges)for(let a=lo; a<hi-.085;){
      const remaining=hi-a, len=Math.min(remaining,.44+r()*1.19);
      // Some squared faces, some very uneven. Offset the stone itself along
      // the depth axis rather than painting highlights on a flat surface.
      const z=(r()-.5)*.18;
      const stone=coarsePersepolisStone(r,len*(1.025+r()*.05),ch*(.97+r()*.22)*(cap?.65+r()*.45:1),depth*(1.03+r()*.13),.16+r()*.21,.08+r()*.105);
      stone.rotateZ((r()-.5)*.13).rotateY((r()-.5)*.13);
      add(stone.translate(a+len/2,cy,z));a+=len;
    }
    y+=ch;
  }
  if(opening){
    // Stone jambs go all the way through the opening.
    for(const side of [-1,1]){
      for(let y=0;y<spring-.03;){
        const h=Math.min(spring-y,.32+r()*.23);
        const g=coarsePersepolisStone(r,border*1.09,h*1.02,depth*(1.04+r()*.12),.21+r()*.22,.10+r()*.08);
        g.rotateZ((r()-.5)*.052);add(g.translate(x+side*(rad+border*.55),y+h/2,(r()-.5)*.12));y+=h;
      }
    }
    // Wedge stones, not a flat rim: chip the corners and bevel every
    // exposed face. Different joint angles, depths and projection per stone.
    const N=12;
    for(let i=0;i<N;i++){
      const a=Math.PI*i/N+.012,b=Math.PI*(i+1)/N-.012,m=(a+b)/2;
      const f=(R,t)=>[x+R*Math.cos(t),spring+R*Math.sin(t)];
      const inside=rad+.044,out=rad+border*1.27+r()*.10;
      const p=[f(inside+.015,a),f(inside,m),f(inside+.018,b),f(out-.07,b),f(out,m),f(out-.05,a)];
      const shape=new THREE.Shape(p.map(v=>new THREE.Vector2(...v)));
      const d=depth*(.96+r()*.14);
      let g=new THREE.ExtrudeGeometry(shape,{depth:d,bevelEnabled:true,bevelThickness:.042,bevelSize:.027,bevelSegments:3,steps:3,curveSegments:1});
      g.deleteAttribute('normal');g.deleteAttribute('uv');g=mergeGeometriesSafe(g).toNonIndexed();g.computeVertexNormals();
      const pp=g.getAttribute('position'), coords=new Float32Array(pp.count*2);
      for(let k=0;k<pp.count;k++){coords[k*2]=pp.getX(k)*.81+pp.getZ(k)*.43;coords[k*2+1]=pp.getY(k)*.81;}
      g.setAttribute('uv',new THREE.BufferAttribute(coords,2));
      add(g.translate(0,0,-d/2+(r()-.5)*.10));
    }
  }
  const roughStone=rockMaterial(mat.color,null);
  if(tex?.nor){
    roughStone.normalMap=tex.nor;roughStone.normalScale.setScalar(.76);
    roughStone.roughnessMap=tex.rough||null;
    for(const t of [roughStone.normalMap,roughStone.roughnessMap])if(t){t.wrapS=t.wrapT=THREE.RepeatWrapping;t.needsUpdate=true;}
  }
  if(geo.length)group.add(support(new THREE.Mesh(mergeGeometries(geo),roughStone)));
  for(const g of geo)g.dispose();
  group.userData.persepolisStones=geo.length;
  return group;
}

// Tường đá khối đẽo (tường thành, cổng thành Ba Tư): từng khối đá vuông cạnh, xếp thành hàng đều, mạch so le,
// mỗi khối màu hơi khác, mép vát nhẹ; chân tường nhô ra làm bệ. Không phải một tấm hộp in vân.
function ashlarWall(a,b,height,depth,mat,seed,tex){
  const r=rng(seed),d=b.clone().sub(a).setY(0),len=d.length(),sink=.5,geos=[],col=new THREE.Color(),gap=.05;
  const base=(mat.color?mat.color.clone():new THREE.Color('#8a8378')),warm=new THREE.Color('#9a8668'),cool=new THREE.Color('#7b7a74'),dirt=new THREE.Color('#5c5444');
  const courses=Math.max(1,Math.round((height+sink)/.55)),ch=(height+sink)/courses;
  for(let c=0;c<courses;c++){
    const y=-sink+c*ch,plinth=c<2&&height>1.6,dep=depth*(plinth?1.07:1);
    let u=-(c%2)*.55-r()*.2;
    while(u<len){
      let sl=.85+r()*.75;if(u+sl>len)sl=Math.max(.2,len-u);
      const x0=Math.max(0,u),x1=Math.min(len,u+sl),bw=x1-x0;if(bw<.12){u+=sl;continue;}
      const g=rockLump(r,bw-gap,ch-gap,dep*(.98+r()*.04),.06,.025);
      g.translate((x0+x1)/2-len/2,y+ch/2,(r()-.5)*.03);
      col.copy(base).lerp(r()<.5?warm:cool,r()*.3).multiplyScalar(.8+.28*r()).lerp(dirt,Math.max(0,.3-.3*(y+sink)/(sink+.9)));
      rockColor(col,col.clone(),1,tex);
      const cs=new Float32Array(g.attributes.position.count*3);for(let k=0;k<cs.length;k+=3){cs[k]=col.r;cs[k+1]=col.g;cs[k+2]=col.b;}
      g.setAttribute('color',new THREE.BufferAttribute(cs,3));geos.push(g);u+=sl;
    }
  }
  const mesh=support(new THREE.Mesh(mergeGeometries(geos),rockMaterial(base,tex)));
  mesh.position.set((a.x+b.x)/2,Math.min(a.y,b.y)-height/2,(a.z+b.z)/2);mesh.rotation.y=Math.atan2(-d.z,d.x);
  mesh.userData.nativeAshlar={courses};return mesh;
}
// Tường bao cát: từng bao vải gai phồng, xếp so le từng lớp, lệch nhẹ, màu bao khác nhau (không phải một khối dài trơn).
function sandbagWall(a,b,height,depth,mat,seed){
  const r=rng(seed),bagL=.58,bagW=.34,bagH=.16,d=b.clone().sub(a).setY(0),len=d.length(),courses=Math.max(1,Math.round(height/bagH)),rows=Math.max(1,Math.round(depth/bagW));
  const proto=new THREE.SphereGeometry(1,14,8);const pp=proto.attributes.position;
  for(let k=0;k<pp.count;k++){let x=pp.getX(k),y=pp.getY(k),z=pp.getZ(k);
    const sx=Math.sign(x)*Math.pow(Math.abs(x),.45),sz=Math.sign(z)*Math.pow(Math.abs(z),.55);   /* gần hình hộp bo tròn, mép bao gấp */
    pp.setXYZ(k,sx*bagL/2,y*bagH/2*(1-.25*Math.abs(sx)**4),sz*bagW/2);}
  proto.computeVertexNormals();
  // màu bao theo đúng màu Muse gửi (vật liệu của tường), không dùng một màu be cứng; bao vải gai đầy cát thì sẫm và ngả xám-lục hơn vải mới
  const geos=[],col=new THREE.Color(),base=mat.color?mat.color.clone():new THREE.Color('#8a7c5c'),c0=base.clone().lerp(new THREE.Color('#6b6248'),.25),dirt=new THREE.Color('#57503a');
  const shade=new Float32Array(pp.count);for(let k=0;k<pp.count;k++){const y=pp.getY(k)/(bagH/2),x=Math.abs(pp.getX(k))/(bagL/2),z=Math.abs(pp.getZ(k))/(bagW/2);
    shade[k]=(.74+.26*Math.min(1,(y+1)*.75))*(1-.16*Math.max(0,x-.82)/.18)*(1-.1*Math.max(0,z-.8)/.2);}   /* đáy bao và mép gấp tối hơn: khe giữa các bao rõ, không phẳng một mảng sáng */
  for(let c=0;c<courses;c++)for(let w=0;w<rows;w++){
    const off=(c%2)*bagL*.5,n=Math.ceil((len-off)/bagL);
    for(let i=0;i<n;i++){
      const u=off+(i+.5)*bagL;if(u>len+.05)break;
      const g=proto.clone(),sag=c===courses-1?.92+.08*r():1;
      g.scale(1+(r()-.5)*.08,sag*(1+(r()-.5)*.15),1+(r()-.5)*.1);
      g.rotateY((r()-.5)*.12);g.rotateZ((r()-.5)*.05);
      g.translate(u-len/2+(r()-.5)*.04,bagH*(c+.5)*.93,(w-(rows-1)/2)*bagW+(r()-.5)*.05);
      col.copy(c0).multiplyScalar(.82+.22*r()).lerp(dirt,r()*.3+(courses>1?.18*(1-c/(courses-1)):0));   /* lớp dưới bám bùn đất */
      const cs=new Float32Array(g.attributes.position.count*3);for(let k=0;k<cs.length;k+=3){const f=shade[k/3]*(.93+.07*r());cs[k]=col.r*f;cs[k+1]=col.g*f;cs[k+2]=col.b*f;}
      g.setAttribute('color',new THREE.BufferAttribute(cs,3));geos.push(g.index?g.toNonIndexed():g);
    }
  }
  const geo=mergeGeometries(geos),m=mat.clone();m.vertexColors=true;m.color=new THREE.Color('#ffffff');
  const mesh=support(new THREE.Mesh(geo,m));
  mesh.position.set((a.x+b.x)/2,Math.min(a.y,b.y)-height/2,(a.z+b.z)/2);mesh.rotation.y=Math.atan2(-d.z,d.x);
  mesh.userData.nativeSandbags={courses,rows};return mesh;
}
function bracedBox(g,a,b,width,depth,mat) {
  const d=b.clone().sub(a),mesh=support(new THREE.Mesh(new THREE.BoxGeometry(width,d.length(),depth),mat));
  mesh.position.copy(a).addScaledVector(d,.5);mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),d.normalize());g.add(mesh);
}
function makeRibbon(o,mat,terrainHeight=null){
  const path=new THREE.CatmullRomCurve3(o.path.map(V)), verts=[],uv=[],idx=[];
  const n=56;
  for(let i=0;i<=n;i++){
    const p=path.getPoint(i/n),t=path.getTangent(i/n),d=new THREE.Vector3(-t.z,0,t.x).normalize().multiplyScalar(o.width/2);
    const bands=terrainHeight?8:1;
    for(let j=0;j<=bands;j++){
      const sign=2*j/bands-1;
      const width=terrainHeight?1+.086*Math.sin(i*.35)+.15*Math.sin(i*.83+sign*1.6):1;
      const x=p.x+sign*d.x*width,z=p.z+sign*d.z*width;
      const y=terrainHeight?terrainHeight(x,z)+.012:p.y;
      verts.push(x,y,z);uv.push(j/bands,i/n*6);
    }
    if(i<n)for(let j=0;j<bands;j++){const a=i*(bands+1)+j,b=a+bands+1;idx.push(a,a+1,b,a+1,b+1,b);}
  }
  const geo=new THREE.BufferGeometry();geo.setAttribute('position',new THREE.Float32BufferAttribute(verts,3));geo.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));geo.setIndex(idx);geo.computeVertexNormals();return new THREE.Mesh(geo,mat);
}
export function buildNativeScene(scene,renderer,s,actorIds=[],skyLight=null,library=null,fixLibraryMaterials=null,textureLibrary=null) {
  checkNativeScene(s,actorIds);
  const group=new THREE.Group();group.name='Live3D Native Stage';scene.add(group);
  const random=rng(s.seed??23), mats={};
  for(const [id,m] of Object.entries(s.materials)){
    const seed=Math.floor(random()*2147483647);
    // Gỗ trần ngoài trời bạc màu: giảm độ rực của màu khai báo để gỗ không ra đỏ/cam chói.
    const tone=new THREE.Color(m.color);if(m.finish==='wood'){const hsl={};tone.getHSL(hsl);tone.setHSL(hsl.h,Math.min(hsl.s,.42)*.82,hsl.l);}
    if(m.finish==='paint')tone.set('#ffffff');
    mats[id]=new THREE.MeshStandardMaterial({color:tone,map:m.craft?null:texture(m,seed),roughness:m.finish==='water'?.26:m.finish==='metal'?.47:m.finish==='glass'?.18:.86,metalness:m.finish==='metal'?.52:0,transparent:m.finish==='glass',opacity:m.finish==='glass'?.45:1,side:THREE.DoubleSide});
    if(m.craft){
      const q=mats[id];Object.assign(q,craftSurface(m.craft,seed));
      q.roughness=m.craft==='glazed_clay'?.73:1;
      q.metalness=m.craft==='aged_brass'?.68:0;
      q.normalScale.setScalar(m.craft==='terracotta'?.83:m.craft==='glazed_clay'?.53:.65);
      q.userData.nativeOwnedPbr=true;q.userData.nativeCraft=m.craft;
    }
  }
  for(const [id,definition] of Object.entries(s.materials)){
    if(definition.surface){
      const surface=definition.surface, m=mats[id], tex=textureLibrary?.(surface.asset);
      if(!tex?.diff||!tex.nor||!tex.rough)die('thiếu vật liệu bề mặt '+surface.asset);
      m.map?.dispose();m.map=tex.diff;m.normalMap=tex.nor;m.roughnessMap=tex.rough;
      m.normalScale.setScalar(surface.relief??.65);m.roughness=.98;
      m.userData.nativeOwnedPbr=true;m.userData.surfaceMeters=surface.meters;continue;
    }
    if(definition.finish!=='brick')continue;
    mats[id].onBeforeCompile=shader=>{
      shader.vertexShader=shader.vertexShader
        .replace('#include <common>','#include <common>\nvarying vec3 brickP; varying vec3 brickN;')
        .replace('#include <begin_vertex>','#include <begin_vertex>\nbrickP=(modelMatrix*vec4(position,1.0)).xyz;brickN=mat3(modelMatrix)*normal;');
      shader.fragmentShader=shader.fragmentShader
        .replace('#include <common>','#include <common>\nvarying vec3 brickP; varying vec3 brickN;')
        .replace('#include <color_fragment>',`#include <color_fragment>
          float along=abs(brickN.z)>abs(brickN.x)?brickP.x:brickP.z;
          vec2 brickUV=vec2(along/.252,brickP.y/.088);
          brickUV.x+=.5*mod(floor(brickUV.y),2.0);
          vec2 cell=fract(brickUV);vec2 soften=fwidth(brickUV)*.63;
          vec2 gap=smoothstep(vec2(.03,.080)-soften,vec2(.03,.080)+soften,min(cell,1.0-cell));
          float speck=fract(sin(dot(floor(brickUV),vec2(12.91,7.63)))*49239.19);
          vec3 warm=diffuseColor.rgb*(.79+speck*.31);
          vec3 grout=mix(diffuseColor.rgb,vec3(.32,.27,.22),.62);
          diffuseColor.rgb=mix(grout,warm,gap.x*gap.y);
        `);
    };
  }
  const [w,d]=s.terrain.size, relief=s.terrain.relief??0,h0=s.terrain.height??0;
  const ripple=(x,z)=>Math.sin(x*.12+(s.seed??23)*.1)*.38+Math.cos(z*.19)*.37+Math.sin(x*.075+z*.09)*.25;
  const form=s.terrain.landform||'plain';
  const baseHeight=(x,z)=>h0+relief*(form==='coast'?THREE.MathUtils.smoothstep(z+Math.sin(x*.09)*4,-12,13)-.55 + ripple(x,z)*.17:
    form==='ridge'?Math.pow(Math.abs(Math.sin(.061*x+.029*z)+Math.cos(z*.055)*.42),1.63)*.74-.4+ripple(x,z)*.28:
    form==='dunes'?.52*Math.sin(x*.125+z*.037+Math.cos(z*.09))+.32*Math.sin(z*.076-.039*x):ripple(x,z));
  const hills=(s.terrain.features||[]).map(f=>({...f,c:Math.cos(f.yaw||0),q:Math.sin(f.yaw||0)}));
  // Carve the generated ground under the visible water ribbon so vessels
  // cannot appear grounded simply because an unrelated hill mesh overlays it.
  const shore=s.terrain.shoreline;
  const waterways=s.objects.filter(o=>o.kind==='ribbon'&&s.materials[o.mat].finish==='water').map(o=>{
    const c=new THREE.CatmullRomCurve3(o.path.map(V)),axis=new THREE.Vector3(0,1,0),at=V(o.at||[0,0,0]);
    const n=o.id===shore?.water?56:32;
    const points=Array.from({length:n+1},(_,i)=>c.getPoint(i/n).applyAxisAngle(axis,o.yaw||0).add(at));
    const segments=points.slice(1).map((b,i)=>{
      const a=points[i],dx=b.x-a.x,dz=b.z-a.z;return {a,b,dx,dz,L:dx*dx+dz*dz};
    }).filter(seg=>seg.L>=.0001);
    return {id:o.id,r:o.width/2,segments};
  });
  function waterAt(x,z,only){
    let best;
    for(const w of waterways)if(!only||only===w.id){
      let min=Infinity;
      for(const {a,b,dx,dz,L} of w.segments){
        const ax=x-a.x,az=z-a.z;
        const q=THREE.MathUtils.clamp((ax*dx+az*dz)/L,0,1);
        const D=(ax-q*dx)**2+(az-q*dz)**2;
        if(D<min&&(!best||D<best.d*best.d)){
          min=D;best={id:w.id,d:Math.sqrt(D),y:a.y+q*(b.y-a.y),r:w.r};
        }
      }
    }return best;
  }
  const S=THREE.MathUtils.smoothstep;
  const L=THREE.MathUtils.lerp;
  const edge=(water,x,z)=>water.d-water.r+(shore?.variation??.15)*(.72*Math.sin(x*.81+z*.71)+.28*Math.sin(z*1.27-x*1.49));
  // Ruộng bậc thang: sườn dốc (drop) được bậc hoá theo đường đồng mức; mỗi bậc là mặt ruộng phẳng
  // và một bờ dốc cao rise. Bờ ruộng uốn theo địa hình (wander), không thẳng như bậc cầu thang.
  const terraces=(s.objects||[]).filter(o=>o.kind==='terraces').map(o=>{const a=o.at??[0,0,0],steps=o.drop/o.rise,dep=o.size[1]/steps;
    return {o,x:a[0],z:a[2],c:Math.cos(o.yaw??0),q:Math.sin(o.yaw??0),w:o.size[0],d:o.size[1],drop:o.drop,rise:o.rise,wander:o.wander??.5,
      g:THREE.MathUtils.clamp((.3+.35*o.rise)/dep,.1,.42),dk:THREE.MathUtils.clamp(.55/dep,.05,.26),base:h0+(a[1]||0)};});
  function preY(x,z){let y=baseHeight(x,z);for(const f of hills){const dx=x-f.center[0],dz=z-f.center[1],u=(dx*f.c+dz*f.q)/f.radius[0],v=(-dx*f.q+dz*f.c)/f.radius[1],r=Math.hypot(u,v);if(r>=1)continue;y+=(f.kind==='basin'?-1:1)*f.height*Math.pow(1-THREE.MathUtils.smoothstep(r,0,1),f.kind==='ridge'?.73:1.25);}return y;}
  function terraceAt(t,x,z,y){
    const dx=x-t.x,dz=z-t.z,lx=dx*t.c-dz*t.q,lz=dx*t.q+dz*t.c;
    const S=THREE.MathUtils.smoothstep,ax=Math.abs(lx);
    // Sườn đồi chứa ruộng: dốc tiếp lên phía sau và thoải dần hai bên, không thành một gò bậc giữa đồng bằng.
    const hill=(1-S(ax,t.w/2-1,t.w/2+9))*(lz>t.d/2?1-S(lz,t.d/2-1,t.d/2+2.5):1-S(-lz-t.d/2,8,26));
    if(hill<=0)return null;
    const m=(1-S(ax,t.w/2-2.2,t.w/2+1.4))*(1-S(Math.abs(lz),t.d/2-2.2,t.d/2+1.4));
    const wav=t.wander*t.rise*(.9*Math.sin(lx*.29+lz*.06+t.x)+.4*Math.sin(lx*.77-lz*.19)+.2*Math.sin(lx*1.9+lz*.4));
    const ys=y+t.drop*(.5-Math.max(lz,-t.d/2-12)/t.d)*hill+wav*m, r=(ys-t.base)/t.rise, k=Math.floor(r), f=r-k;
    const dike=Math.min(.17,t.rise*.32)*(1-S(f,t.dk*.35,t.dk));   /* bờ ruộng đắp cao ở mép ngoài mỗi thửa giữ nước */
    const yq=t.base+t.rise*(k+S(f,1-t.g,1))+dike, full=S(m,.5,.93);
    return {y:THREE.MathUtils.lerp(ys,yq,full),k,level:t.base+t.rise*k,plate:f<1-t.g&&m>.97,riser:f>=1-t.g,m:full,lx,lz};
  }
  const hgt=(x,z,knownWater)=>{
    let y=baseHeight(x,z);
    for(const f of hills){
      const dx=x-f.center[0],dz=z-f.center[1],u=(dx*f.c+dz*f.q)/f.radius[0],v=(-dx*f.q+dz*f.c)/f.radius[1],r=Math.hypot(u,v);
      if(r>=1)continue;
      const peak=1-THREE.MathUtils.smoothstep(r,0,1);
      y+=(f.kind==='basin'?-1:1)*f.height*Math.pow(peak,f.kind==='ridge'?.73:1.25);
    }
    for(const t of terraces){const q=terraceAt(t,x,z,y);if(q)y=q.y;}
    const water=knownWater??waterAt(x,z);
    if(shore&&water&&water.id===shore.water){
      const e=edge(water,x,z);
      // Let the river overlap the low bank by a strip. The ground itself hides
      // the ragged edges, so water does not look like a flat rectangle on dirt.
      const bed=water.y-.62+.11*Math.sin(x*.71-z*.58);
      const crown=water.y+shore.rise*(.84+.16*Math.sin(x*.47+z*.17));
      return L(L(bed,crown,S(e,-.86,shore.slope)),y,S(e,shore.slope,shore.slope+3));
    }
    if(water&&water.d<water.r+1.05){
      const shore=THREE.MathUtils.smoothstep(water.d,water.r-.55,water.r+1.05);
      y=THREE.MathUtils.lerp(Math.min(y,water.y-.22),y,shore);
    }
    return y;
  };
  // Match the authored grass patches in the near, middle and far terrain.
  // Coverage is in world coordinates, not painted on the camera or sky.
  const mosaic=s.terrain.grassMosaic;
  const covers=mosaic?mosaic.covers.map(id=>s.objects.find(o=>o.id===id)):[];
  const groundTint=(x,z)=>{
    let p=0;
    for(const q of covers){
      const a=q.at??[0,0,0],dx=x-a[0],dz=z-a[2];
      if(Math.abs(dx)>q.area[0]*.5||Math.abs(dz)>q.area[1]*.5)continue;
      if((q.avoid||[]).some(r=>x>=r[0]&&x<=r[2]&&z>=r[1]&&z<=r[3]))continue;
      for(const patch of q.patches){
        const [cx,cz]=patch.center,[rx,rz]=patch.radius;
        const nx=(dx-cx)/rx,nz=(dz-cz)/rz;
        if(Math.abs(nx)>1.23||Math.abs(nz)>1.23)continue;
        const jitter=.10*Math.sin(x*1.19+z*.47)+.08*Math.sin(x*.47-z*.93)+.05*Math.sin(x*2.76+z*3.15);
        const v=(patch.density??1)*(1-S(Math.hypot(nx,nz)+jitter,.24,1.05));
        p=Math.max(p,v);
      }
    }
    return p*(mosaic?.strength??.86);
  };
  const res=shore?Math.min(188,Math.max(112,Math.ceil(Math.max(w,d)*2.75))):hills.length?112:76;
  const resT=terraces.length?Math.max(res,Math.min(330,Math.ceil(Math.max(w,d)*4.6))):res;
  const terrain=new THREE.PlaneGeometry(w,d,resT,resT);terrain.rotateX(-Math.PI/2);
  const colors=[],coverage=[],rocky=[],pos=terrain.attributes.position,rockAmt=s.terrain.rock??0;
  const snowAmt=s.terrain.snow??0,snowy=[],snowLine=2.5+(1-snowAmt)*16;   /* tuyết phủ: dày trên cao và chỗ bằng, mỏng loang lổ dưới thấp, không bám vách dốc */
  for(let i=0;i<pos.count;i++){
    const x=pos.getX(i),z=pos.getZ(i), water=shore?waterAt(x,z):null;
    const y=hgt(x,z,water);pos.setY(i,y);
    let shade=.86+.075*Math.sin(x*.6+z*.3)+.055*Math.cos(z*.32-x*.23);
    if(rockAmt){   /* sườn dốc lộ đá: độ dốc tính từ chính mặt đất, có vân lớp đá nằm ngang */
      const e=.7,sl=Math.hypot(hgt(x+e,z,water)-hgt(x-e,z,water),hgt(x,z+e,water)-hgt(x,z-e,water))/(2*e);
      const rk=rockAmt*S(sl+.14*Math.sin(x*.37+z*.71)+.09*Math.sin(x*1.3-z*.9),.38,.8);rocky.push(rk);
      if(rk>.02){   /* vách đá lởm chởm: đẩy đỉnh ra/vào theo hướng dốc và bậc lớp đá, không phải mặt đồi trơn */
        const gx=hgt(x+e,z,water)-hgt(x-e,z,water),gz=hgt(x,z+e,water)-hgt(x,z-e,water),gl=Math.hypot(gx,gz)||1;
        const n=.5*Math.sin(x*.83+z*.41+y*.3)*Math.cos(z*.67-x*.29)+.32*Math.sin(x*2.1+y*1.7-z*.4)+.22*Math.sin(z*1.9-y*2.3+x*.7)+.12*Math.sin(x*4.3+z*3.9);
        const ledge=((y*.45+.3*Math.sin(x*.23+z*.19))%1+1)%1,step=(ledge<.22?ledge/.22:1)-.5;
        const out=rk*(n*1.05+step*.55);pos.setX(i,x-gx/gl*out);pos.setZ(i,z-gz/gl*out);pos.setY(i,y+rk*.35*n);
      }
      shade*=L(1,.84+.16*Math.sin(y*2.3+1.4*Math.sin(x*.21+z*.17))+.06*Math.sin(y*7.9+x*.5),rk);
    }
    if(snowAmt){
      const e=.7,sl=Math.hypot(hgt(x+e,z,water)-hgt(x-e,z,water),hgt(x,z+e,water)-hgt(x,z-e,water))/(2*e);
      const nz=.5+.25*Math.sin(x*.41+z*.23)+.15*Math.sin(x*1.7-z*1.3)+.1*Math.sin(z*3.1+x*2.3);
      const high=S(y+3*(nz-.5),snowLine,snowLine+5), low=S(snowAmt,.45,1)*S(nz,.42,.7)*.85, flat=1-S(sl,.55+.25*snowAmt+.55*high,1.25+.3*snowAmt+.9*high);
      snowy.push(Math.min(1,(high+low*(1-high))*flat*(water&&y<water.y+.15?0:1)));
    }
    const mud=water?.id===shore?.water&&shore ? (1-S(y-water.y,.11,.68))*(1-S(edge(water,x,z),.6,shore.slope+1.8)) : 0;
    const specs=shore?.water?.length ? .049*Math.cos(z*4.72+x*3.55)*Math.sin(x*2.19-z*1.81):0;
    if(mosaic)coverage.push(groundTint(x,z));
    let tr=1,tg=1,tb=1;
    for(const t of terraces){const q=terraceAt(t,x,z,preY(x,z));if(!q||q.m<.3)continue;
      if(q.riser){tr=L(1,.62,q.m);tg=L(1,.86,q.m);tb=L(1,.5,q.m);}else{const wet=(t.o.crop??'flooded')==='dry'?.12:.34;tr=L(1,1-wet,q.m);tg=L(1,1-wet*.8,q.m);tb=L(1,1-wet*.7,q.m);}}
    colors.push((shade*(1-mud*.17)+specs)*tr,(shade*(1-mud*.32)+specs)*tg,(shade*(1-mud*.49)+specs)*tb);
  }
  terrain.setAttribute('color',new THREE.Float32BufferAttribute(colors,3));
  terrain.computeVertexNormals();const gm=mats[s.terrain.mat].clone();gm.vertexColors=true;
  // Nền «ground» tự vẽ có vân sin lớn, dưới trời mưa trông như cát gợn sóng: cảnh thành phố / trận đánh không nói sa mạc, không có bờ biển
  // thì dùng ảnh đất khô vùng Địa Trung Hải. Cát ven biển (coast_sand_01) chỉ hợp bãi biển và sa mạc: phủ lên cả nền thành phố cũng thành sa mạc.
  const desertWords=/desert|sahara|gobi|sa m[aạ]c|libya|dune|beach|b[aã]i bi[eể]n|b[aã]i c[aá]t/i.test(JSON.stringify([s.period,s.battle&&s.battle.note]));
  const plainLand=!s.terrain.shoreline&&!['dunes','coast'].includes(s.terrain.landform)&&!desertWords;
  const groundTexture=s.terrain.texture==='coast_sand_01'&&plainLand?'dry_ground_01':s.terrain.texture||(s.battle&&mats[s.terrain.mat]?.finish==='ground'&&plainLand?'dry_ground_01':undefined);
  const groundPbr=groundTexture&&textureLibrary ? textureLibrary(groundTexture):null;
  if(groundPbr){
    gm.map=groundPbr.diff;gm.normalMap=groundPbr.nor;gm.roughnessMap=groundPbr.rough;
    gm.normalScale.set(.58,.58);gm.roughness=.94;gm.userData.nativeOwnedPbr=true;
    for(const map of [gm.map,gm.normalMap,gm.roughnessMap])if(map){map.repeat.set(w/3.2,d/3.2);map.needsUpdate=true;}
  }else if(gm.map){gm.map=gm.map.clone();gm.map.repeat.set(w/3,d/3);gm.map.needsUpdate=true;}
  if(mosaic){
    terrain.setAttribute('wildCoverage',new THREE.Float32BufferAttribute(coverage,1));
    gm.onBeforeCompile=shader=>{
      shader.vertexShader=shader.vertexShader
        .replace('#include <common>','#include <common>\nattribute float wildCoverage; varying float terrainGrass; varying vec2 terrainGrassXZ;')
        .replace('#include <begin_vertex>','#include <begin_vertex>\nterrainGrass=wildCoverage; terrainGrassXZ=(modelMatrix*vec4(position,1.0)).xz;');
      shader.fragmentShader=shader.fragmentShader
        .replace('#include <common>','#include <common>\nvarying float terrainGrass; varying vec2 terrainGrassXZ;')
        .replace('#include <color_fragment>',`#include <color_fragment>
          vec2 g=terrainGrassXZ;
          float low=.55+.45*sin(g.x*1.8+g.y*.92)*cos(g.y*1.45-g.x*.64);
          float tuft=.55+.45*sin(g.x*9.3+g.y*7.7)*cos(g.y*14.6-g.x*6.6);
          float fine=1.0-clamp(length(fwidth(g))*.53,0.0,1.0);
          float mul=.68+.33*low+.12*tuft*fine;
          vec3 dry=vec3(.105,.105,.035), lively=vec3(.12,.165,.050);
          vec3 sward=mix(dry,lively,low)*mul;
          float groundDetail=.68+.40*clamp(dot(diffuseColor.rgb,vec3(2.4)),0.0,1.0);
          diffuseColor.rgb=mix(diffuseColor.rgb, sward*groundDetail, terrainGrass*(.82+.17*low));
        `);
    };
    gm.customProgramCacheKey=()=> 'native-ground-grass-mosaic-v1';
  }
  const rockTex=rockAmt||s.terrain.boulders?textureLibrary?.('rock_boulder_cracked'):null;
  const rockBase=(s.terrain.rockMat&&mats[s.terrain.rockMat]?.color?.clone())||new THREE.Color('#8a8477');
  if(rockAmt&&rockTex?.diff){
    terrain.setAttribute('rockMix',new THREE.Float32BufferAttribute(rocky,1));
    rockTex.diff.wrapS=rockTex.diff.wrapT=THREE.RepeatWrapping;rockTex.diff.needsUpdate=true;
    const tint=new THREE.Vector3(rockBase.r,rockBase.g,rockBase.b).multiplyScalar(1/.9);
    const prev=gm.onBeforeCompile,prevKey=gm.customProgramCacheKey?.bind(gm);
    gm.onBeforeCompile=(shader,r)=>{
      if(prev&&prev!==THREE.Material.prototype.onBeforeCompile)prev(shader,r);
      shader.uniforms.rockMap={value:rockTex.diff};shader.uniforms.uRockTint={value:tint};
      shader.vertexShader=shader.vertexShader
        .replace('#include <common>','#include <common>\nattribute float rockMix; varying float vRockMix; varying vec3 vRockW; varying vec3 vRockN;')
        .replace('#include <begin_vertex>','#include <begin_vertex>\nvRockMix=rockMix; vRockW=(modelMatrix*vec4(transformed,1.0)).xyz; vRockN=normalize(mat3(modelMatrix)*objectNormal);');
      shader.fragmentShader=shader.fragmentShader
        .replace('#include <common>','#include <common>\nuniform sampler2D rockMap; uniform vec3 uRockTint; varying float vRockMix; varying vec3 vRockW; varying vec3 vRockN;')
        .replace('#include <map_fragment>',`#include <map_fragment>
          if(vRockMix>.004){
            vec3 bw=pow(abs(normalize(vRockN)),vec3(4.0));bw/=dot(bw,vec3(1.0));
            vec3 rk=texture2D(rockMap,vRockW.zy*.21).rgb*bw.x+texture2D(rockMap,vRockW.xz*.21).rgb*bw.y+texture2D(rockMap,vRockW.xy*.21).rgb*bw.z;
            vec3 rk2=texture2D(rockMap,vRockW.zy*.047+.31).rgb*bw.x+texture2D(rockMap,vRockW.xz*.047+.31).rgb*bw.y+texture2D(rockMap,vRockW.xy*.047+.31).rgb*bw.z;
            float rl=dot(rk,vec3(.3,.59,.11)),rd=pow(rl/max(.02,dot(rk2,vec3(.3,.59,.11))*.6+.14),1.45);   /* chỉ lấy độ sáng của vân (khe nứt, lớp đá), màu do Muse gửi */
            diffuseColor.rgb=mix(diffuseColor.rgb,uRockTint*rd*(.8+.2*rk/max(vec3(.02),vec3(rl))),vRockMix);
          }`);
    };
    gm.customProgramCacheKey=()=>(prevKey?prevKey():'')+'|native-rock-slopes-v1';
  }
  if(snowAmt&&snowy.length===pos.count){
    terrain.setAttribute('snowMix',new THREE.Float32BufferAttribute(snowy,1));
    const prev=gm.onBeforeCompile,prevKey=gm.customProgramCacheKey?.bind(gm);
    gm.onBeforeCompile=(shader,r)=>{
      if(prev&&prev!==THREE.Material.prototype.onBeforeCompile)prev(shader,r);
      shader.vertexShader=shader.vertexShader
        .replace('#include <common>','#include <common>\nattribute float snowMix; varying float vSnowMix; varying vec3 vSnowW;')
        .replace('#include <begin_vertex>','#include <begin_vertex>\nvSnowMix=snowMix; vSnowW=(modelMatrix*vec4(transformed,1.0)).xyz;');
      shader.fragmentShader=shader.fragmentShader
        .replace('#include <common>','#include <common>\nvarying float vSnowMix; varying vec3 vSnowW;')
        .replace('#include <alphatest_fragment>',`#include <alphatest_fragment>
          if(vSnowMix>.004){
            float g=.5+.5*sin(vSnowW.x*3.7+vSnowW.z*2.9)*sin(vSnowW.z*4.3-vSnowW.x*1.7);
            float m=smoothstep(.08,.55,vSnowMix+.18*(g-.5));
            vec3 sn=vec3(.86,.89,.94)*(.9+.1*g);
            diffuseColor.rgb=mix(diffuseColor.rgb,sn,m);
          }`)
        .replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\n roughnessFactor=mix(roughnessFactor,.62,smoothstep(.08,.55,vSnowMix));');
    };
    gm.customProgramCacheKey=()=>(prevKey?prevKey():'')+'|native-snow-v1';
  }
  const land=support(new THREE.Mesh(terrain,gm),false);land.name='native_terrain';land.userData.water=s.materials[s.terrain.mat]?.finish==='water';group.add(land);
  {   /* đất kéo dài ra ngoài mép bản đồ (thoải dần về độ cao nền, xa dần ngả màu sương trời): máy quay nhìn lệch mép không còn thấy khoảng xám trống */
    const E=Math.min(560,Math.max(w,d)*16),n=34,ax=(half)=>{const a=[],b=[],i0=half-1;for(let k=0;k<=n;k++){const t=Math.pow(k/n,2.2);a.push(-(E*t+(1-t)*i0));b.push(E*t+(1-t)*i0);}return [a.reverse(),b];},[xa,xb]=ax(w/2),[za,zb]=ax(d/2),xs=[...xa,...xb],zs=[...za,...zb];
    const nx=n,nz=n,pv=[],uvs=[],cl=[],idx=[],fade=Math.min(300,E*.6),haze=new THREE.Color(s.light.sky||'#b8c4cc'),gc=gm.color||new THREE.Color(1,1,1);let mr=0,mg=0,mb=0;for(let i=0;i<colors.length;i+=3){mr+=colors[i];mg+=colors[i+1];mb+=colors[i+2];}const nc=Math.max(1,colors.length/3);mr/=nc;mg/=nc;mb/=nc;
    for(let j=0;j<zs.length;j++)for(let i=0;i<xs.length;i++){const x=xs[i],z=zs[j],cx=THREE.MathUtils.clamp(x,-w/2,w/2),cz=THREE.MathUtils.clamp(z,-d/2,d/2),out=Math.hypot(x-cx,z-cz),hz=THREE.MathUtils.smoothstep(out,70,E)*.85;
      pv.push(x,h0+(hgt(cx,cz)-h0)*(1-THREE.MathUtils.smoothstep(out,0,fade))-(out>0?.03:.1),z);uvs.push(x/w+.5,.5-z/d);cl.push(THREE.MathUtils.lerp(mr,haze.r/Math.max(.18,gc.r)*1.6,hz),THREE.MathUtils.lerp(mg,haze.g/Math.max(.18,gc.g)*1.6,hz),THREE.MathUtils.lerp(mb,haze.b/Math.max(.18,gc.b)*1.6,hz));}
    for(let j=0;j<zs.length-1;j++)for(let i=0;i<xs.length-1;i++){if(i===nx&&j===nz)continue;const a0=j*xs.length+i,a1=a0+1,b0=a0+xs.length,b1=b0+1;idx.push(a0,b0,a1,a1,b0,b1);}
    const ag=new THREE.BufferGeometry();ag.setAttribute('position',new THREE.Float32BufferAttribute(pv,3));ag.setAttribute('uv',new THREE.Float32BufferAttribute(uvs,2));ag.setAttribute('color',new THREE.Float32BufferAttribute(cl,3));ag.setIndex(idx);ag.computeVertexNormals();
    const apron=support(new THREE.Mesh(ag,gm),false);apron.name='native_apron';group.add(apron);
  }
  if(s.terrain.boulders){   /* đá tảng lăn đầy sườn đèo và lòng khe, to nhỏ khác nhau, cắm một phần xuống đất */
    const R=rng((s.seed??23)+911),want=Math.min(900,Math.round(s.terrain.boulders*w*d/22)),kinds=[0,1,2,3].map(()=>rockLump(R,1,.72,.9,.42,.2));
    const lists=kinds.map(()=>[]),m4=new THREE.Matrix4(),q=new THREE.Quaternion(),e3=new THREE.Euler();
    for(let n=0,tries=0;n<want&&tries<want*14;tries++){
      const x=(R()-.5)*w*.96,z=(R()-.5)*d*.96,e=.8,sl=Math.hypot(hgt(x+e,z)-hgt(x-e,z),hgt(x,z+e)-hgt(x,z-e))/(2*e);
      if(R()>Math.max(S(sl,.28,.75),sl>.12?.05:0))continue;
      const sz=(.35+Math.pow(R(),2.2)*2.1)*(sl>.5?1:.6);
      e3.set((R()-.5)*.6,R()*6.28,(R()-.5)*.6);q.setFromEuler(e3);
      m4.compose(new THREE.Vector3(x,hgt(x,z)-sz*.22,z),q,new THREE.Vector3(sz*(.8+R()*.5),sz*(.6+R()*.4),sz*(.8+R()*.5)));
      lists[n%4].push([m4.clone(),.72+.38*R(),R()]);n++;
    }
    const mat=rockMaterial(rockBase,rockTex);mat.vertexColors=false;if(snowAmt)mat.color.lerp(new THREE.Color('#e4e8ee'),.28*snowAmt);
    const grey=new THREE.Color('#77746c'),moss=new THREE.Color('#6c6a4c'),col=new THREE.Color();
    kinds.forEach((g,k)=>{if(!lists[k].length)return;const im=new THREE.InstancedMesh(g,mat,lists[k].length);
      lists[k].forEach(([mm,f,h],i)=>{im.setMatrixAt(i,mm);col.copy(rockBase).lerp(h<.5?grey:moss,h*.4);rockColor(col,col.clone(),f,rockTex);im.setColorAt(i,col);});
      im.instanceMatrix.needsUpdate=true;if(im.instanceColor)im.instanceColor.needsUpdate=true;im.name='native_boulders';support(im);group.add(im);});
  }
  // Nền không đen: màu Muse chọn nhân với ảnh vân đất làm tối hai lần, nên khi có vân đất chỉ giữ sắc độ của màu;
  // không có vân thì giữ độ sáng tối thiểu của đất thật dưới trời.
  {const hsl={};gm.color.getHSL(hsl);if(groundPbr){const mean={coast_sand_01:114,brown_mud_02:68,dry_ground_01:121,mud_forest_diff:36,burned_ground_01:85,forest_ground_04:90,leafy_grass:131,red_laterite_soil_stones:68}[groundTexture]??100,lin=Math.pow(mean/255,2.2);gm.color.setHSL(hsl.h,Math.min(hsl.s*.8,.4),.75).multiplyScalar(THREE.MathUtils.clamp(.095/(lin*.52),.8,2.6));gm.userData.albedo=gm.color.clone().multiplyScalar(lin);}   /* vân đất tối (bùn) được nâng để mặt đất dưới trời có độ sáng thật, không thành đen */else if(hsl.l<.3)gm.color.setHSL(hsl.h,hsl.s,.3);}
  // Chân trời không lộ mép: một vạt đất rộng quanh khu cảnh, nối liền mép nền rồi lên đồi xa và tan vào sương,
  // nên nhìn xa không thấy cạnh của mặt phẳng.
  {
    const N=88,hw=w/2,hd=d/2,FAR=1400,map=(t,h)=>{const a=Math.abs(t);return Math.sign(t)*(a<=.3?h*a/.3:h+Math.pow((a-.3)/.7,2.2)*FAR);};
    const g=new THREE.PlaneGeometry(2,2,N,N);g.rotateX(-Math.PI/2);const ps=g.attributes.position,cols=[];
    const base=gm.userData.albedo||gm.color.clone(),leafy=(s.objects||[]).filter(o=>o.kind==='grove'&&mats[o.mat]),far=base.clone();
    if(leafy.length)far.lerp(mats[leafy[0].mat].color,.55);
    for(let i=0;i<ps.count;i++){
      const x=map(ps.getX(i),hw),z=map(ps.getZ(i),hd),cx=THREE.MathUtils.clamp(x,-hw,hw),cz=THREE.MathUtils.clamp(z,-hd,hd),dd=Math.hypot(x-cx,z-cz);
      let y;
      if(dd<.01)y=hgt(x,z)-(Math.abs(x)<hw*.985&&Math.abs(z)<hd*.985?9:.45);   /* trong khu cảnh vạt đất chìm sâu, không lòi lên chỗ chân vách lõm */
      else{const e=hgt(cx*.995,cz*.995),hill=6+9*Math.sin(x*.011+1.3)*Math.cos(z*.009-.4)+5*Math.sin(x*.027-z*.019);y=L(e-.04,Math.max(e,hill+(dd>300?(dd-300)*.035:0)),S(dd,8,260))-.04;}
      ps.setXYZ(i,x,y,z);const k=S(dd,0,90);cols.push(L(1,far.r/Math.max(.001,base.r),k),L(1,far.g/Math.max(.001,base.g),k),L(1,far.b/Math.max(.001,base.b),k));
    }
    g.setAttribute('color',new THREE.Float32BufferAttribute(cols.map(v=>Math.min(1.6,v)*.9),3));g.computeVertexNormals();
    const sm=new THREE.MeshStandardMaterial({color:base.clone(),vertexColors:true,roughness:.97,metalness:0});
    const skirt=new THREE.Mesh(g,sm);skirt.name='native_horizon';skirt.receiveShadow=true;group.add(skirt);
  }
  for(const t of terraces){
    const crop=t.o.crop??'flooded',R=random,step=.22,nx=Math.ceil(t.w/step),nz=Math.ceil(t.d/step),wx=[],idx=[],rice=[];
    const at=(i,j)=>{const lx=-t.w/2+i*step,lz=-t.d/2+j*step,x=t.x+lx*t.c+lz*t.q,z=t.z-lx*t.q+lz*t.c;return [x,z,terraceAt(t,x,z,preY(x,z))];};
    const grid=[];for(let j=0;j<=nz;j++){grid.push([]);for(let i=0;i<=nx;i++)grid[j].push(at(i,j));}
    const cell=(i,j)=>{if(i<0||j<0||i>=nx||j>=nz)return null;const c=[grid[j][i],grid[j][i+1],grid[j+1][i+1],grid[j+1][i]];
      const lo=c.reduce((a,v)=>v[2]&&v[2].m>.97&&(!a||v[2].k<a.k)?v[2]:a,null);
      return lo&&c.every(v=>v[2]&&v[2].m>.985&&v[2].y>=lo.level-.004&&v[2].y<=lo.level+t.rise*.55)?{c,lo}:null;};
    for(let j=0;j<nz;j++)for(let i=0;i<nx;i++){
      const q=cell(i,j);if(!q)continue;const {c,lo}=q;
      // chừa một ô quanh mép: nước nằm trong lòng thửa, bờ đất che mép, không thò ra ngoài bờ
      if(![[-1,0],[1,0],[0,-1],[0,1]].every(([a,b])=>{const n=cell(i+a,j+b);return n&&n.lo.k===lo.k;})&&c.some(v=>v[2].y<lo.level+.02))continue;
      const y=lo.level;
      if(crop!=='dry'){const b=wx.length/3;for(const v of c)wx.push(v[0],y+.045,v[1]);idx.push(b,b+2,b+1,b,b+3,b+2);}
      if((crop!=='flooded'||R()<.08)&&c.every(v=>v[2].plate&&v[2].k===lo.k))for(let n=0;n<3;n++){const u=R(),v=R(),x=L(L(c[0][0],c[1][0],u),L(c[3][0],c[2][0],u),v),z=L(L(c[0][1],c[1][1],u),L(c[3][1],c[2][1],u),v);rice.push([x,y,z]);}
    }
    if(idx.length){const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(wx,3));g.setIndex(idx);g.computeVertexNormals();
      const wm=new THREE.MeshStandardMaterial({color:0x7a735c,roughness:.2,metalness:0,transparent:true,opacity:.86,envMapIntensity:.9,polygonOffset:true,polygonOffsetFactor:-1});
      const paddy=new THREE.Mesh(g,wm);paddy.name='Paddy water '+t.o.id;paddy.receiveShadow=true;group.add(paddy);}
    if(rice.length){const xyz=[],col=[],green=crop==='dry'?[.48,.42,.25]:[.30,.47,.17];
      for(const [x,y,z] of rice){const h=(crop==='dry'?.12:.26)+R()*.14;for(let b=0;b<6;b++){const a=R()*Math.PI*2,lean=.04+R()*.08,ox=Math.cos(a)*.008,oz=Math.sin(a)*.008,tx=x+Math.cos(a)*lean,tz=z+Math.sin(a)*lean,k=.75+R()*.3;
        xyz.push(x-oz,y,z+ox, x+oz,y,z-ox, tx,y+h,tz, x+oz,y,z-ox, x-oz,y,z+ox, tx,y+h,tz);for(let v=0;v<6;v++)col.push(green[0]*k,green[1]*k,green[2]*k);}}
      const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(xyz,3));g.setAttribute('color',new THREE.Float32BufferAttribute(col,3));
      g.setAttribute('normal',new THREE.Float32BufferAttribute(xyz.map((_,i)=>i%3===1?1:0),3));
      const m=new THREE.Mesh(g,new THREE.MeshStandardMaterial({vertexColors:true,roughness:.85,side:THREE.DoubleSide}));m.name='Rice '+t.o.id;m.castShadow=true;group.add(m);}
  }
  const motion=[], deckSurfaces=[], waterTime={value:0}, breezeTime={value:0};
  const foliageMeshes=[];
  const placed=[];
  // Gió nhẹ mặc định: cỏ, lá, cây luôn lay trừ khi kịch bản ghi rõ breeze:0 (lặng gió).
  const breeze=s.light.breeze??.45;
  // Cây/bụi dạng nhân bản: thân đung đưa theo bình phương độ cao (gốc đứng yên), lá rung nhanh hơn.
  const sway=(mat,leafy)=>{
    if(!(breeze>0)||!mat||mat.userData.nativeSway)return mat;
    const prev=mat.onBeforeCompile;mat.userData.nativeSway=true;
    mat.onBeforeCompile=(sh,r)=>{
      prev?.call(mat,sh,r);
      sh.uniforms.breezeTime=breezeTime;sh.uniforms.breezeStrength={value:breeze};
      sh.vertexShader=sh.vertexShader.replace('#include <common>','#include <common>\nuniform float breezeTime,breezeStrength;')
        .replace('#include <project_vertex>',`vec4 mvPosition=vec4(transformed,1.0);
          #ifdef USE_INSTANCING
            mvPosition=instanceMatrix*mvPosition;
            float hb=max(0.0,mvPosition.y-instanceMatrix[3].y);
            vec2 base=(modelMatrix*vec4(instanceMatrix[3].xyz,1.0)).xz;
          #else
            float hb=max(0.0,mvPosition.y);
            vec2 base=(modelMatrix*vec4(0.0,0.0,0.0,1.0)).xz;
          #endif
          float ph=base.x*.137+base.y*.113;
          float gust=sin(breezeTime*.9+ph)+.45*sin(breezeTime*2.1+ph*1.7);
          float bend=breezeStrength*(.0011*hb*hb+.022*min(hb,3.0));
          float fl=${leafy?'1.0':'0.0'}*breezeStrength*.045*min(hb,2.5)*sin(breezeTime*5.3+dot(mvPosition.xyz,vec3(1.9,2.7,1.3)));
          mvPosition.x+=bend*gust*.8+fl;mvPosition.z+=bend*gust*.55-fl*.6;mvPosition.y+=fl*.3;
          mvPosition=modelViewMatrix*mvPosition;
          gl_Position=projectionMatrix*mvPosition;`);
    };
    const key=mat.customProgramCacheKey?.bind(mat);mat.customProgramCacheKey=()=>(key?key():'')+'|native-sway-'+(leafy?1:0);
    return mat;
  };
  const plankCache=new Map();
  function plankGeometry(w,h,d) {
    const key=[w,h,d].join(':');if(plankCache.has(key))return plankCache.get(key);
    const b=Math.min(.023,h*.22,d*.15),x=w*.5-b,y=h*.5-b;
    const sh=new THREE.Shape([[-x,-y],[x,-y],[x,y],[-x,y]].map(v=>new THREE.Vector2(...v)));
    const g=new THREE.ExtrudeGeometry(sh,{depth:d-2*b,bevelEnabled:true,bevelThickness:b,bevelSize:b,bevelSegments:2});
    g.translate(0,0,-(d-2*b)*.5);
    plankCache.set(key,g);return g;
  }
  const claddingMats=new Map();
  function claddingMaterial(id,vertical){
    const key=id+'/'+vertical;
    if(claddingMats.has(key))return claddingMats.get(key);
    const size=256,c=document.createElement('canvas');c.width=c.height=size;
    const ctx=c.getContext('2d'), img=ctx.createImageData(size,size);
    const R=rng((s.seed??23)^104729), knots=Array.from({length:4},()=>[.04+R()*.91,.07+R()*.86,.014+R()*.027]);
    for(let y=0;y<size;y++)for(let x=0;x<size;x++){
      const [u,v]=vertical?[x/size,y/size]:[y/size,x/size];
      let q=u+.015*Math.sin(v*13+Math.cos(v*5))+.007*Math.cos(v*31);
      let knot=0;
      for(const [kx,ky,k] of knots){
        const a=(u-kx)*1.14,b=(v-ky)*.46,t=Math.hypot(a,b);
        if(t<k*2.35){
          const f=1-t/(k*2.35);
          q+=(a<0?-1:1)*k*f*.42;
          knot-=f*(12+24*Math.cos(Math.sqrt(t/k)*22)**2);
        }
      }
      const wave=Math.sin(q*1640+Math.sin(v*47)*.48);
      const g=211+wave*7+Math.sin(q*361+v*2)*10+Math.sin(q*98)*13+knot+(R()-.5)*14;
      const k=(y*size+x)*4;
      img.data[k]=g;img.data[k+1]=g*.97;img.data[k+2]=g*.92;img.data[k+3]=255;
    }
    ctx.putImageData(img,0,0);
    const map=new THREE.CanvasTexture(c);map.colorSpace=THREE.SRGBColorSpace;map.anisotropy=4;
    const m=mats[id].clone();m.map=map;m.roughness=.91;claddingMats.set(key,m);
    return m;
  }
  function addWallSiding(local,o){
    const [w,h,d]=o.size,{direction,pitch,phase,face,mat}=o.wallSiding,vertical=direction==='vertical',span=vertical?w:h;
    const min=phase-span*.5,max=phase+span*.5,faces=face==='both'?[1,-1]:[face==='back'?-1:1], pieces=[];
    for(let i=Math.floor(min/pitch);i<=Math.floor(max/pitch);i++){
      const joint=Math.min(.012,pitch*.053),a=Math.max(min,i*pitch+joint*.5),b=Math.min(max,(i+1)*pitch-joint*.5);
      if(b-a<.012)continue;
      const R=rng((s.seed??23)^Math.imul(i+173,76579));
      for(const side of faces)pieces.push({a,b,side,shade:.72+R()*.33,depth:.027+R()*.017});
    }
    if(!pieces.length)return;
    const mesh=new THREE.InstancedMesh(new THREE.BoxGeometry(1,1,1),claddingMaterial(mat,vertical),pieces.length);
    const dummy=new THREE.Object3D();let i=0;
    for(const {a,b,side,shade,depth} of pieces){
      const along=(a+b)*.5-phase;
      dummy.position.set(vertical?along:0,vertical?0:along,side*(d*.5+depth*.45));
      dummy.scale.set(vertical?b-a:w,vertical?h:b-a,depth);
      dummy.updateMatrix();mesh.setMatrixAt(i,dummy.matrix);
      mesh.setColorAt(i++,new THREE.Color(shade,shade*.98,shade*.945));
    }
    mesh.name='native_wall_siding';local.add(support(mesh,false));
  }
  function roofFinish(o,m){
    const [w,h,d]=o.size,tile=o.roofSkin==='tile';
    const cols=Math.min(64,Math.max(3,Math.round(d/(tile?.27:.09))));
    const rows=Math.min(30,Math.max(3,Math.round(w/(tile?.34:.28))));
    const index=[],xyz=[],rgb=[],uv=[], R=rng((s.seed??23)^Array.from(o.id).reduce((a,c)=>Math.imul(a,31)^c.charCodeAt(0),213));
    for(let i=0;i<rows;i++)for(let j=0;j<cols;j++){
      const u=w/rows,v=d/cols,baseX=-w*.5+i*u,baseZ=-d*.5+j*v;
      const shade=.72+R()*.29,noise=(R()-.5)*.021;
      // Three crosswise ridges per segment, real relief instead of painted stripes.
      const k=xyz.length/3;
      for(const x of [0,1])for(let c=0;c<=4;c++){
        const a=c/4,y=(tile?.045*Math.sin(a*Math.PI):.017*Math.sin(a*Math.PI*2+j)+.019)*(x?1.09:.82);
        xyz.push(baseX+u*x,h*.5+.019+y+noise+(x?.014:0),baseZ+v*a);
        uv.push(x,a);rgb.push(shade*(tile?1.07:1),shade,shade*(tile?.83:.91));
        if(x&&c>0){ const p=k+c-1;index.push(p,p+1,p+5,p+1,p+6,p+5); }
      }
    }
    const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(xyz,3));
    g.setAttribute('color',new THREE.Float32BufferAttribute(rgb,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));g.setIndex(index);g.computeVertexNormals();
    const mat=m.clone();mat.vertexColors=true;const mesh=support(new THREE.Mesh(g,mat));mesh.name='roof_'+o.roofSkin;return mesh;
  }
  function waterPaint(material,detailed){
    const m=material.clone();m.onBeforeCompile=shader=>{
      shader.uniforms.live3dWaterClock=waterTime;
      shader.vertexShader=shader.vertexShader.replace('#include <common>','#include <common>\nvarying vec3 nativeWater;').replace('#include <begin_vertex>','#include <begin_vertex>\nnativeWater=(modelMatrix*vec4(position,1.0)).xyz;');
      shader.fragmentShader=shader.fragmentShader.replace('#include <common>','#include <common>\nvarying vec3 nativeWater;uniform float live3dWaterClock;').replace('#include <color_fragment>', '#include <color_fragment>\nfloat x=nativeWater.x, z=nativeWater.z, t=live3dWaterClock; float m=sin(z*5.4+x*1.17+sin(x*1.8+z*2.1)*.44-t*.95); float q=sin(z*9.8-x*2.48+cos(x*2.4-z*1.29)*.6+t*.64); float fade=smoothstep(.6,2.2,abs(sin(x*.73+z*.31)+cos(z*.94-x*.27))); diffuseColor.rgb *= .95+fade*(m*.024+q*.034); diffuseColor.rgb += smoothstep(.49,1.0,(m+q)*.5)*fade*vec3(.011,.018,.021);');
      if(detailed){
        shader.fragmentShader=shader.fragmentShader.replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
          vec2 p=nativeWater.xz;
          float c1=cos(dot(p,vec2(1.2,6.1))+sin(p.x*1.8+p.y*.49)*1.38-live3dWaterClock*1.7);
          float c2=cos(dot(p,vec2(-2.9,11.4))+cos(p.y*1.52-p.x*.61)*1.28+live3dWaterClock*1.14);
          float ripplePatch=.52+.48*sin(p.x*.78+p.y*.39+cos(p.y*.96)*1.17);
          float w0=clamp(1.0-length(fwidth(p))*1.6,0.0,1.0)*(.23+.31*ripplePatch);
          vec3 waves=(viewMatrix*vec4(vec3(c1*.040+c2*.049,0.0,c1*.084+c2*.046),0.0)).xyz;
          normal=normalize(normal+waves*w0);
        `);
      }
    };
    // Normal perturbation is compiled into a different program than legacy water.
    m.customProgramCacheKey=()=>detailed?'native-ripple-v2':'native-ripple-v1';
    return m;
  }
  const foliageParts={broadleaf:['W_tree_broad_0','W_tree_broad_1','W_tree_broad_2'],pine:['W_tree_pine_0','W_tree_pine_1'],palm:['W_palm'],shrub:['W_bush','W_fern']};
  function growDetailed(local,o) {
    const names=foliageParts[o.growth],w=library?.scene;
    if(!names||!w||!fixLibraryMaterials)return false;
    const input=names.map(n=>w.getObjectByName(n)).filter(Boolean);if(!input.length)return false;
    const R=rng((s.seed??23)^Array.from(o.id).reduce((h,c)=>Math.imul(h,33)^c.charCodeAt(0),5381)), loc=local.position;
    for(const [variant,src] of input.entries()){
      const copy=src.clone(true);fixLibraryMaterials(copy);copy.updateMatrixWorld(true);
      const bounds=new THREE.Box3().setFromObject(copy), span=bounds.getSize(new THREE.Vector3()),center=bounds.getCenter(new THREE.Vector3());
      if(span.y<.02)continue;
      const n=Math.max(1,Math.ceil((o.count-variant)/input.length)), d=new THREE.Object3D(), placements=[];
      for(let t=0;placements.length<n&&t<n*14;t++){
        const x=(R()-.5)*o.area[0],z=(R()-.5)*o.area[1], wx=x+loc.x,wz=z+loc.z;
        if((o.avoid||[]).some(b=>wx>=b[0]&&wx<=b[2]&&wz>=b[1]&&wz<=b[3]))continue;
        const h=o.height[0]+R()*(o.height[1]-o.height[0]),scale=h/span.y;
        d.position.set(x,hgt(wx,wz)-loc.y,z);d.rotation.set((R()-.5)*.055,R()*6.284,(R()-.5)*.08);
        d.scale.set(scale*(.79+R()*.37),scale,scale*(.81+R()*.36));d.updateMatrix();
        placements.push([d.matrix.clone(),.68+R()*.4]);
      }
      copy.traverse(child=>{
        if(!child.isMesh)return;
        const leaf=/leaf|leaves|foliage|bamboo|fern|needle/i.test(child.material?.name||child.name||'');
        const copyMat=source=>{
          const m=source.clone();
          // Scene teardown must not dispose the textures on a source GLB part.
          if(source.map){m.map=source.map.clone();m.map.needsUpdate=true;}
          return m;
        };
        const mat=Array.isArray(child.material)?child.material.map(copyMat):copyMat(child.material);
        const geo=child.geometry.clone();
        if(leaf&&o.growth==='shrub'&&geo.attributes.normal){
          // Lá bụi/dương xỉ là các tấm phẳng có pháp tuyến chĩa ngang/xuống nên bị đen khi nhìn ngang: bẻ pháp tuyến hướng lên trời như cỏ thật.
          const up=new THREE.Vector3(0,1,0).transformDirection(new THREE.Matrix4().copy(child.matrixWorld).invert()),nrm=geo.attributes.normal,v=new THREE.Vector3();
          for(let i=0;i<nrm.count;i++){v.fromBufferAttribute(nrm,i);if(v.dot(up)<0)v.negate();v.multiplyScalar(.35).addScaledVector(up,1).normalize();nrm.setXYZ(i,v.x,v.y,v.z);}
          nrm.needsUpdate=true;
        }
        if(Array.isArray(mat))mat.forEach(q=>sway(q,leaf));else sway(mat,leaf);
        const mm=new THREE.InstancedMesh(geo,mat,placements.length);
        const offset=new THREE.Matrix4().makeTranslation(-center.x,-bounds.min.y,-center.z).multiply(child.matrixWorld);
        for(const [i,[tr,shade]] of placements.entries()){
          mm.setMatrixAt(i,tr.clone().multiply(offset));
          // Ảnh lá bụi/dương xỉ trong thư viện tối hơn lá cây to khoảng 2,5 lần: nâng sáng để bụi không thành mảng đen.
          const c=leaf?mats[o.mat].color.clone().lerp(new THREE.Color(0xffffff),.72).multiplyScalar(shade*(o.growth==='shrub'?2.6:1)):mats[o.trunk].color.clone().lerp(new THREE.Color(0xffffff),.65).multiplyScalar(shade);
          mm.setColorAt(i,c);
        }
        local.add(support(mm,o.count<=150));
      });
    }
    return local.children.length>0;
  }
  function seedling(local,o,leaves){
    const [w,h,d]=o.size,stem=new THREE.MeshStandardMaterial({color:0x5b713a,roughness:.82});
    const lean=(random()-.5)*w*.26, n=5+Math.floor(random()*4), p=new THREE.Vector3();
    const base=new THREE.Vector3(0,0,0), tip=new THREE.Vector3(lean,h*.82,(random()-.5)*d*.25);
    const stemPath=new THREE.CatmullRomCurve3([base,base.clone().lerp(tip,.42),base.clone().lerp(tip,.76).add(new THREE.Vector3(0,.01,.01)),tip]);
    local.add(support(new THREE.Mesh(new THREE.TubeGeometry(stemPath,10,Math.max(.002,h*.022),6,false),stem)));
    for(let j=0;j<n;j++){
      const phi=j*2.399+random()*.13, y=h*(.23+j/n*.59), width=w*(.08+random()*.09), length=w*(.47+random()*.28);
      const U=new THREE.Vector3(Math.cos(phi),0,Math.sin(phi)), across=new THREE.Vector3(-U.z,0,U.x);
      const start=new THREE.Vector3(lean*y/Math.max(.01,h),y,0), rows=10,verts=[],uv=[],idx=[];
      for(let k=0;k<=rows;k++){
        const t=k/rows,open=Math.sin(Math.PI*t)**.82;
        for(const off of [-1,0,1]){
          p.copy(start).addScaledVector(U,length*t).addScaledVector(across,width*open*off);
          p.y+=h*(.24*Math.sin(t*Math.PI*.72)-.13*t*t)-Math.abs(off)*h*.027*open;
          verts.push(...p.toArray());uv.push((off+1)*.5,t);
        }
        if(k<rows){
          const a=k*3;for(const m of [a,a+1])idx.push(m,m+3,m+1,m+1,m+3,m+4);
        }
      }
      const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(verts,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));g.setIndex(idx);g.computeVertexNormals();
      const leaf=leaves.clone();leaf.color.multiplyScalar(.72+random()*.33);
      local.add(support(new THREE.Mesh(g,leaf)));
    }
  }
  function planter(local,o,m){
    const [w,h,d]=o.size,r=w*.5,v=(x,y)=>new THREE.Vector2(x,y);
    const shape=[v(.0,-h*.50),v(r*.62,-h*.50),v(r*.92,h*.35),v(r,h*.43),v(r,h*.49),v(r*.86,h*.48),v(r*.78,h*.32),v(r*.60,-h*.43),v(0,-h*.43)];
    const rim=support(new THREE.Mesh(new THREE.LatheGeometry(shape,30),m));rim.scale.z=d/w;local.add(rim);
    const soil=support(new THREE.Mesh(new THREE.CylinderGeometry(r*.795,r*.795,.015,28),new THREE.MeshStandardMaterial({color:0x45301e,roughness:1})));
    soil.position.y=h*.30;soil.scale.z=d/w;local.add(soil);
  }
  function drawCurve(local,o,m){
    const path=o.path.map(V);
    const c=new THREE.CatmullRomCurve3(path,o.closed??false,'centripetal');
    const tube=new THREE.TubeGeometry(c,Math.min(112,Math.max(12,path.length*7)),o.radius,m.userData.nativeCraft==='aged_brass'?14:9,o.closed??false);
    local.add(support(new THREE.Mesh(tube,m)));
    if(!o.closed)for(const where of [path[0],path.at(-1)]){
      const tip=support(new THREE.Mesh(new THREE.SphereGeometry(o.radius,9,6),m));tip.position.copy(where);local.add(tip);
    }
  }
  function drawLoft(local,o,m){
    const rims=o.rounded?o.sections.map(r=>({...r,rim:roundRim(r.rim)})):o.sections, n=rims[0].rim.length, verts=[], index=[], uv=[], seams=[];
    function surface(rows,inward=false){
      let prev=null;
      for(const [j,r] of rows.entries()){
        const start=verts.length/3;
        for(let i=0;i<=n;i++){const v=r.rim[i%n];verts.push(v[0],r.y,v[1]);uv.push(i/n,j/(rows.length-1));}
        seams.push([start,start+n]);
        if(prev!==null)for(let i=0;i<n;i++){
          const a=prev+i,b=start+i;
          if(inward)index.push(a,b+1,b,a,a+1,b+1);else index.push(a,b,b+1,a,b+1,a+1);
        }
        prev=start;
      }
    }
    function rim(r,u,v){
      const a=verts.length/3;
      for(const x of r.rim){verts.push(x[0],r.y,x[1]);uv.push(.5+x[0]/(2*u),.5+x[1]/(2*v));}
      return a;
    }
    const uvScale=r=>[0,1].map(k=>Math.max(.001,...r.rim.map(x=>Math.abs(x[k]))));
    function cap(r,up){
      const a=rim(r,...uvScale(r));
      for(let k=1;k<n-1;k++)if(up)index.push(a,a+k+1,a+k);else index.push(a,a+k,a+k+1);
    }
    surface(rims);cap(rims[0],false);
    if(o.wall){
      const inner=rims.map((r,j)=>{
        const c=[0,1].map(k=>r.rim.reduce((sum,x)=>sum+x[k],0)/n);
        const d=Math.min(...r.rim.map(([x,z],k)=>{const [a,b]=r.rim[(k+1)%n];return ((a-x)*(c[1]-z)-(b-z)*(c[0]-x))/Math.hypot(a-x,b-z);}));
        const factor=1-o.wall/d;
        return {y:r.y+(j===0?Math.min(o.wall,(rims[1].y-r.y)*.85):0),rim:r.rim.map(x=>x.map((v,k)=>c[k]+(v-c[k])*factor))};
      });
      surface(inner,true);cap(inner[0],true);
      const outer=rims.at(-1),dims=uvScale(outer);
      const a=rim(outer,...dims),b=rim(inner.at(-1),...dims);
      for(let i=0;i<n;i++){
        const j=(i+1)%n;index.push(a+i,b+i,a+j,a+j,b+i,b+j);
      }
    }else cap(rims.at(-1),true);
    const geom=new THREE.BufferGeometry();
    geom.setAttribute('position',new THREE.Float32BufferAttribute(verts,3));geom.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));
    geom.setIndex(index);geom.computeVertexNormals();
    const normal=geom.getAttribute('normal');
    for(const [a,b] of seams){
      const v=new THREE.Vector3().fromBufferAttribute(normal,a).add(new THREE.Vector3().fromBufferAttribute(normal,b)).normalize();
      normal.setXYZ(a,v.x,v.y,v.z);normal.setXYZ(b,v.x,v.y,v.z);
    }
    geom.computeBoundingSphere();local.add(support(new THREE.Mesh(geom,m)));
  }
  function vessel(local,o,m){
    const [w,h,d]=o.size, Y=(x,y)=>new THREE.Vector2(x,y);
    function shell(profile,mat){
      const mesh=support(new THREE.Mesh(new THREE.LatheGeometry(profile.map(([x,y])=>Y(x*w,y*h)),32),mat));
      mesh.scale.z=d/w;local.add(mesh);
    }
    if(o.style==='bowl'){
      shell([[0,-.5],[.19,-.5],[.28,-.43],[.40,-.22],[.47,.13],[.50,.43],[.49,.5],[.454,.49],[.44,.24],[.39,-.12],[.30,-.31],[.18,-.37],[0,-.37]],m);
      return;
    }
    const trim=mats[o.trimMat]||m;
    shell([[0,-.5],[.26,-.5],[.34,-.45],[.375,-.23],[.37,.05],[.32,.28],[.25,.35],[.245,.41],[.09,.45],[0,.45]],m);
    shell([[0,.40],[.13,.402],[.158,.44],[.17,.47],[.095,.49],[.061,.48],[.055,.55],[0,.56]],trim);
    const tube=(r,points,mat)=>{
      const curve=new THREE.CatmullRomCurve3(points.map(p=>V([p[0]*w,p[1]*h,p[2]*d])));
      local.add(support(new THREE.Mesh(new THREE.TubeGeometry(curve,18,r,9,false),mat)));
    };
    tube(w*.061,[[.305,-.17,0],[.48,-.08,0],[.57,.12,0],[.67,.32,0]],m);
    tube(w*.039,[[-.30,.14,0],[-.49,.19,0],[-.545,.025,0],[-.49,-.16,0],[-.34,-.192,0]],trim);
  }
  // Metric UVs with shared phase across adjacent wall spans and arch crowns.
  // Keep texture scale independent of the number and dimensions of blocks.
  function metricSurface(g,o,m){
    const meters=m.userData.surfaceMeters;if(!meters)return;
    const p=g.getAttribute('position'), n=g.getAttribute('normal'), uv=g.getAttribute('uv');
    const [x,y,z]=o.at??[0,0,0], c=Math.cos(o.yaw??0), s=Math.sin(o.yaw??0);
    const u0=c*x-s*z, w0=s*x+c*z;
    for(let i=0;i<p.count;i++){
      const nx=n.getX(i),ny=n.getY(i),nz=n.getZ(i), ax=Math.abs(nx),ay=Math.abs(ny),az=Math.abs(nz);
      const a=p.getX(i)+u0,b=p.getY(i)+y,w=p.getZ(i)+w0;
      if(ay>=ax&&ay>=az)uv.setXY(i,a/meters,-Math.sign(ny)*w/meters);
      else if(az>=ax)uv.setXY(i,Math.sign(nz)*a/meters,b/meters);
      else uv.setXY(i,-Math.sign(nx)*w/meters,b/meters);
    }
  }
  const pp=s.objects.some(o=>/^pp_set_/.test(o.id));
  const ppC=pp&&s.objects.find(o=>o.id==='city_wall_crown0'&&o.kind==='profile');
  const ppL=ppC&&s.objects.find(o=>o.id==='city_wall_pier0'&&o.kind==='box');
  const ppR=ppC&&s.objects.find(o=>o.id==='city_wall_pier_end'&&o.kind==='box');
  const ppGate=ppC&&ppL&&ppR&&ppC.points.length>=16;
  const ppRoom=pp&&!ppGate&&s.objects.some(o=>o.id==='command_table_cap')
    ? s.objects.find(o=>o.id==='room_wall_pier_end'&&o.kind==='box'):null;
  for(const o of s.objects){
    if(ppGate&&(o===ppL||o===ppR||/^pp_set_/.test(o.id)))continue;
    const m=mats[o.mat], local=new THREE.Group();local.name=o.id;local.position.copy(V(o.at??[0,0,0]));local.rotation.y=o.yaw??0;local.rotation.z=o.roll??0;
    if(ppGate&&o===ppC){
      const q=persepolisMasonry(ppC,ppL,ppR,null,m,18556,textureLibrary?.('rock_boulder_cracked'));
      q.position.z=ppC.depth/2;local.add(q);
    }else if(o===ppRoom){
      const q=persepolisMasonry(null,null,null,o,m,25421,textureLibrary?.('rock_boulder_cracked'));
      q.position.y=-o.size[1]/2;local.add(q);
    }else if(o.kind==='box'||o.kind==='sphere'||o.kind==='cylinder'){
      const [a,b,c]=o.size;
      let height=b, off=0;
      if(o.groundSupport){
        // The layout keeps the same top and socket. Each individual foot is cast
        // down to its own terrain elevation, not water height or another pier's.
        const {x,y,z}=local.position, top=y+b/2, r=Math.max(a,c)*.49;
        const low=Math.min(hgt(x,z),hgt(x+r,z),hgt(x-r,z),hgt(x,z+r),hgt(x,z-r))-.13;
        height=Math.max(.04,top-low);off=(b-height)/2;
      }
      let geom=o.kind==='box'?(o.edgeRadius?easedBox(a,b,c,o.edgeRadius):new THREE.BoxGeometry(a,b,c)):o.kind==='sphere'?new THREE.SphereGeometry(.5,18,12).scale(a,b,c):new THREE.CylinderGeometry(a/2,c/2,height,18);
      // Tấm đất/lát mỏng (≤ 0,35 m) đặt tại độ cao tuyệt đối sẽ nổi hoặc lún trên địa hình gồ ghề, lộ cạnh như cái pallet: phủ theo mặt địa hình, viền chìm xuống.
      if(o.kind==='box'&&b<=.35&&a>=2&&c>=2&&!o.roll&&!o.walkSurface&&!o.groundSupport&&!o.motion&&!o.float&&!o.attachedTo&&!o.edgeRadius){
        geom=new THREE.BoxGeometry(a,b,c,Math.max(1,Math.min(48,Math.ceil(a/1.2))),1,Math.max(1,Math.min(48,Math.ceil(c/1.2))));
        const P=geom.attributes.position,cs=Math.cos(o.yaw??0),sn=Math.sin(o.yaw??0),at=local.position;
        for(let i=0;i<P.count;i++){const lx=P.getX(i),lz=P.getZ(i),wx=at.x+lx*cs+lz*sn,wz=at.z-lx*sn+lz*cs;P.setY(i,hgt(wx,wz)-at.y+(P.getY(i)>0?.045:-.14));}
        geom.computeVertexNormals(); if(o.mat&&o.mat===s.terrain?.mat)geom.userData.sameAsGround=true;   // cùng chất liệu với nền: tấm chỉ lộ mép chữ nhật, bỏ không vẽ
      }
      metricSurface(geom,o,m);
      const mesh=support(new THREE.Mesh(geom,m));mesh.position.y=off;if(geom.userData.sameAsGround)mesh.visible=false;local.add(mesh);
      if(o.roofSkin)local.add(roofFinish(o,m));
      if(o.wallSiding)addWallSiding(local,o);
      if(o.kind==='box'&&o.walkSurface)deckSurfaces.push(mesh);
    }else if(o.kind==='seedling')seedling(local,o,m);
    else if(o.kind==='planter')planter(local,o,m);
    else if(o.kind==='vessel')vessel(local,o,m);
    else if(o.kind==='sweep')drawCurve(local,o,m);
    else if(o.kind==='loft')drawLoft(local,o,m);
    else if(o.kind==='revolve'){
      const sections=o.profile.map(([r,y])=>({y,rim:Array.from({length:56},(_,i)=>{
        const u=i*Math.PI/28;return [r*Math.cos(u),r*Math.sin(u)];
      })}));
      drawLoft(local,{sections,wall:o.wall},m);
    }

    else if(o.kind==='profile'){
      const sh=new THREE.Shape(o.points.map(x=>new THREE.Vector2(...x)));
      const g=new THREE.ExtrudeGeometry(sh,{depth:o.depth,bevelEnabled:false,steps:1});metricSurface(g,o,m);local.add(support(new THREE.Mesh(g,m)));
    }else if(o.kind==='beam'&&o.style==='stones')local.add(stoneWall(V(o.from),V(o.to),o.width,o.thick,m,(s.seed??23)+[...o.id].reduce((h,ch)=>h*31+ch.charCodeAt(0)>>>0,7),textureLibrary?.('rock_boulder_cracked')));
    else if(o.kind==='beam'&&o.style==='ashlar')local.add(ashlarWall(V(o.from),V(o.to),o.width,o.thick,m,(s.seed??23)+[...o.id].reduce((h,ch)=>h*31+ch.charCodeAt(0)>>>0,7),textureLibrary?.('rock_boulder_cracked')));
    else if(o.kind==='beam'&&o.style==='sandbags')local.add(sandbagWall(V(o.from),V(o.to),o.width,o.thick,m,(s.seed??23)+[...o.id].reduce((h,ch)=>h*31+ch.charCodeAt(0)>>>0,7)));
    else if(o.kind==='beam')bracedBox(local,V(o.from),V(o.to),o.width,o.thick,m);
    else if(o.kind==='model'){
      // Vật dựng theo từng bước (Xưởng vẽ hoặc Muse viết): mỗi bộ phận, mỗi vật liệu là một lưới riêng có tên để soát và bấm chọn.
      const MK=globalThis.Live3DMeshKit,r=MK.run({steps:o.steps},{materials:new Set(Object.keys(mats))});
      const holder=new THREE.Group();holder.name='Model '+o.id;if(o.scale)holder.scale.setScalar(o.scale);
      for(const b of MK.toBuffers(r)){const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(b.positions,3));g.setAttribute('normal',new THREE.BufferAttribute(b.normals,3));g.setAttribute('uv',new THREE.BufferAttribute(b.uvs,2));
        const mesh=new THREE.Mesh(g,mats[b.mat]??m);mesh.name=o.id+':'+b.part+':'+b.mat;mesh.castShadow=mesh.receiveShadow=true;holder.add(mesh);}
      local.add(holder);
    }
    else if(o.kind==='bridge')local.add(scenicBridge(o,m));
    else if(o.kind==='shelter')local.add(scenicShelter(o,m));
    else if(o.kind==='watercraft')local.add(scenicWatercraft(o,m));
    else if(o.kind==='planks'){
      const a=V(o.from), b=V(o.to), v=b.clone().sub(a), stride=v.length()/o.count, yaw=Math.atan2(v.x,v.z), omit=new Set(o.missing||[]);
      for(let j=0;j<o.count;j++)if(!omit.has(j)){
        const mat=m.clone();mat.color.multiplyScalar(.84+random()*.26);
        const front=omit.has(j+1),back=omit.has(j-1);
        const plank=front||back?fracturedPlank(o.width,o.thick,stride*.92,front,back,mat,j+17):support(new THREE.Mesh(plankGeometry(o.width,o.thick,stride*.92),mat));
        plank.position.copy(a).addScaledVector(v,(j+.5)/o.count);plank.rotation.set((random()-.5)*.06,yaw,(random()-.5)*.035);local.add(plank);
        // Only the planks that were actually created are walk surfaces.
        // The decorative split-end strip, rail and missing planks are not.
        deckSurfaces.push(plank.isMesh?plank:plank.children[0]);
      }
    }else if(o.kind==='paving'){
      const [w,h,d]=o.size, c=Math.ceil(w/o.tile[0]), rows=Math.ceil(d/o.tile[1]), u=w/c, v=d/rows;
      const j=o.joint, wear=o.wear??.25;
      const R=rng((s.seed??23)^Array.from(o.id).reduce((a,x)=>Math.imul(a,31)^x.charCodeAt(0),19));
      const bed=support(new THREE.Mesh(new THREE.BoxGeometry(w,h,d),mats[o.jointMat]));
      bed.position.y=-h*.5-.010;local.add(bed);
      // Walk on a continuous supporting base, never raycast thousands of tiles.
      deckSurfaces.push(bed);
      const depth=Math.min(h*.60,.048), halfRows=o.pattern==='staggered'?Math.floor(rows/2):0;
      const batches=[
        {width:u,cells:[]}, {width:u*.5,cells:[]}, {width:u,cells:[],chipped:true}
      ];
      for(let z=0;z<rows;z++){
        const half=o.pattern==='staggered'&&z%2===1;
        const accumulate=(left,width,k)=>{
          const t=(k===0&&wear>.18&&R()<.12*wear)?2:k;
          batches[t].cells.push([left+width/2,(z+.5)*v-d/2]);
        };
        if(half)accumulate(-w/2,u/2,1);
        for(let x=0;x<c-(half?1:0);x++)accumulate(-w/2+(x+(half?.5:0))*u,u,0);
        if(half)accumulate(w/2-u/2,u/2,1);
      }
      for(const [i,b] of batches.entries()){
        if(!b.cells.length)continue;
        const bw=b.width-j,dv=v-j,edge=Math.min(.006,j*.6);
        let g;
        if(b.chipped){
          const x=bw/2,z=dv/2, n=Math.min(.039,bw*.18,dv*.18), p=new THREE.Shape();
          p.moveTo(-x,-z);p.lineTo(x,-z);p.lineTo(x,z-n*.72);p.lineTo(x-n,z);p.lineTo(-x,z);p.closePath();
          g=new THREE.ExtrudeGeometry(p,{depth:depth-2*edge,bevelEnabled:true,bevelThickness:edge,bevelSize:-edge,bevelSegments:2,steps:1,curveSegments:1});
          g.rotateX(-Math.PI/2);g.translate(0,-(depth-2*edge)/2,0);
          // Extrude UVs are in meters; give the craft map the same per-tile scale.
          const uv=g.getAttribute('uv');
          for(let k=0;k<uv.count;k++)uv.setXY(k,uv.getX(k)/bw+.5,uv.getY(k)/dv+.5);
        }else g=easedBox(bw,depth,dv,edge);
        const mesh=new THREE.InstancedMesh(g,m,b.cells.length), bone=new THREE.Object3D();
        for(const [k,[x,z]] of b.cells.entries()){
          bone.position.set(x,-depth/2+(R()-.5)*.009*wear,z);
          const turned=b.chipped&&R()>.5?Math.PI:0;
          bone.rotation.set(0,(R()-.5)*.014*wear+turned,0);bone.updateMatrix();
          mesh.setMatrixAt(k,bone.matrix);
          const grit=(R()-.5)*wear;
          const stains=Math.max(0,Math.sin(x*1.7+z*.83)*Math.sin(z*1.54-x*.64));
          const shade=.91+grit*.61-stains*.20*wear-(b.chipped?.034:0);
          mesh.setColorAt(k,new THREE.Color(shade+grit*.06,shade,shade-grit*.075));
        }
        mesh.name=b.chipped?'Paving chipped tiles':i?'Paving half tiles':'Paving full tiles';
        local.add(support(mesh));
      }
    }else if(o.kind==='ribbon'){
      if(o.edge==='dirt'){
        // Feather with a world-stable irregular border and fit heights to the terrain.
        const track=m.clone();track.transparent=true;track.depthWrite=false;track.opacity=.90;
        track.onBeforeCompile=shader=>{
          shader.vertexShader=shader.vertexShader
            .replace('#include <common>','#include <common>\nvarying vec2 trackUV;')
            .replace('#include <begin_vertex>','#include <begin_vertex>\ntrackUV=uv;');
          shader.fragmentShader=shader.fragmentShader
            .replace('#include <common>','#include <common>\nvarying vec2 trackUV;')
            .replace('#include <color_fragment>',`#include <color_fragment>
              float outer=min(trackUV.x,1.0-trackUV.x);
              float spread=.22+.05*sin(trackUV.y*24.)+.032*cos(trackUV.y*63.+trackUV.x*16.);
              float feather=smoothstep(.02,spread,outer);
              float noise=.90+.075*sin(trackUV.y*11.83+trackUV.x*23.6)*cos(trackUV.y*17.5);
              diffuseColor.rgb*=noise;
              diffuseColor.a*=feather;
            `);
        };
        track.customProgramCacheKey=()=> 'native-dirt-edge-v1';
        local.add(makeRibbon(o,track,(x,z)=>hgt(x+local.position.x,z+local.position.z)-local.position.y));
      }else local.add(makeRibbon(o,s.materials[o.mat].finish==='water'?waterPaint(m,o.id===shore?.water):m));
    }
    else if(o.kind==='groundcover'){
      const xyz=[],rgb=[], uv=[], indices=[],loc=local.position,wild=o.growth==='wild';
      const patchiness=(x,z)=>.76+.29*Math.sin(x*1.2+z*.72)+.17*Math.cos(z*1.51-x*.24);
      for(let n=0,attempt=0;n<o.count&&attempt<o.count*7;attempt++){
        const x=(random()-.5)*o.area[0],z=(random()-.5)*o.area[1],wx=x+loc.x,wz=z+loc.z;
        const P=o.patches?.reduce((prob,q)=>{
          const d=Math.hypot((x-q.center[0])/q.radius[0],(z-q.center[1])/q.radius[1]);
          return Math.max(prob,(q.density??1)*(1-THREE.MathUtils.smoothstep(d,.42,1)));
        },0)??1;
        const fence=o.patches?.length?o.height[1]*1.16+.06:0;
        if(random()>P*.9*patchiness(wx,wz)||(o.avoid||[]).some(b=>wx>=b[0]-fence&&wx<=b[2]+fence&&wz>=b[1]-fence&&wz<=b[3]+fence))continue;
        n++;
        const blades=wild?16:10;   /* một khóm cỏ thật là nhiều lá mảnh (0.5–2 cm), vài lá cỏ dại bản rộng hơn, không phải vài lá to như rau */
        for(let j=0;j<blades;j++){
          const az=(j*2.4+random()*.9),vx=Math.cos(az),vz=Math.sin(az);
          const h=(o.height[0]+random()*(o.height[1]-o.height[0]))*(.55+.45*random()), reach=h*(.08+random()*.42), width=wild&&j>=14?h*(.035+random()*.03):Math.min(.02,h*(.012+random()*.022));
          const dry=wild&&random()<.22;
          const y=hgt(wx,wz)-loc.y-.013, shift=(random()-.5)*.12,k=xyz.length/3;
          for(let i=0;i<=3;i++){
            const t=i/3,f=1-t, bend=reach*t*t, dy=h*(t-.29*t*t*t);
            for(const sign of [-1,1]){
              const w=Math.max(.001,width*(wild&&j>=14?Math.sin(Math.PI*(.09+.91*t))*f:f*.7+.3*f*f))*sign;
              xyz.push(x+vx*bend-vz*w+shift,y+dy,z+vz*bend+vx*w);uv.push((sign+1)*.5,t);
              const c=.38+t*.49+random()*.17;rgb.push(c*(dry?1.57:1.07),c,c*(dry?1.20:.78));
            }
            if(i){const a=k+(i-1)*2;indices.push(a,a+1,a+2,a+1,a+3,a+2, a,a+2,a+1,a+1,a+2,a+3);}   /* cả hai mặt lá đều là mặt trước: lá ngược nắng không bị lật pháp tuyến thành đen */
          }
        }
      }
      const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(xyz,3));
      g.setAttribute('color',new THREE.Float32BufferAttribute(rgb,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));g.setIndex(indices);
      { const nrm=new Float32Array(xyz.length);for(let i=1;i<nrm.length;i+=3)nrm[i]=1;g.setAttribute('normal',new THREE.BufferAttribute(nrm,3)); }   /* cỏ nhận sáng như mặt đất dưới nó (pháp tuyến hướng lên), không thành mảng đen khi nhìn ngược nắng */
      const detail=m.clone();detail.vertexColors=true;
      { const hsl={};detail.color.getHSL(hsl);detail.color.setHSL(hsl.h,hsl.s*.8,Math.max(hsl.l,.36)); }   /* cỏ dưới trời phải sáng gần bằng đất, màu lá Muse chọn nhân với vân lá dễ thành đen */
      if(breeze>0){
        detail.onBeforeCompile=sh=>{
          sh.uniforms.breezeTime=breezeTime;sh.uniforms.breezeStrength={value:breeze};
          sh.vertexShader=sh.vertexShader
            .replace('#include <common>','#include <common>\nuniform float breezeTime,breezeStrength;')
            .replace('#include <begin_vertex>',`#include <begin_vertex>
              vec2 w=(modelMatrix*vec4(position,1.0)).xz;
              float t=uv.y*uv.y;
              float gust=sin(w.x*.78+w.y*.58-breezeTime*1.95);
              float flick=sin(w.x*2.08-w.y*1.66-breezeTime*3.85);
              transformed.x+=breezeStrength*t*(.135*gust+.032*flick);
              transformed.z+=breezeStrength*t*(.10*gust-.024*flick);
            `);
        };
        detail.customProgramCacheKey=()=> 'native-breeze-groundcover';
        detail.userData.nativeBreeze=breezeTime;
      }
      local.add(support(new THREE.Mesh(g,detail),false));
    }
    else if(o.kind==='grove' && growDetailed(local,o)){ /* Script places individual detailed plant models, not a backdrop. */ }
    else if(o.kind==='grove' && o.growth && o.growth!=='shrub' && o.count<=120){
      // Generate three genuinely different shapes per species, then place them
      // at script-provided scale, grouping and clearance instead of a forest template.
      const cane=['bamboo','nua'].includes(o.growth);
      const species=Nature[o.growth], loc=local.position, R=rng((s.seed??23)^o.id.length*433);
      for(let variant=0;variant<3;variant++){
        const gm=species(Math.floor(R()*100000));gm.computeBoundingBox();
        const mat=new THREE.MeshStandardMaterial({vertexColors:true,roughness:.93,color:cane?new THREE.Color(0xffffff).lerp(m.color,.12):m.color.clone().lerp(new THREE.Color(0xffffff),.53),side:THREE.DoubleSide});
        const n=Math.ceil((o.count-variant)/3);if(!n){gm.dispose();mat.dispose();continue;}
        sway(mat,true);const mm=new THREE.InstancedMesh(gm,mat,n), obj=new THREE.Object3D();
        if(cane)mm.name=o.growth==='bamboo'?'Jointed bamboo clumps':'Slender nua clumps';
        let i=0;
        for(let t=0;i<n&&t<n*12;t++){
          const x=(R()-.5)*o.area[0],z=(R()-.5)*o.area[1], wx=x+loc.x,wz=z+loc.z;
          if((o.avoid||[]).some(b=>wx>=b[0]&&wx<=b[2]&&wz>=b[1]&&wz<=b[3]))continue;
          const h=o.height[0]+R()*(o.height[1]-o.height[0]),scale=h/Math.max(1,gm.boundingBox.max.y);
          obj.position.set(x,hgt(wx,wz)-loc.y,z);obj.rotation.set(0,R()*6.284,0);obj.scale.set(scale*(.77+R()*.41),scale,scale*(.78+R()*.35));
          obj.updateMatrix();mm.setMatrixAt(i++,obj.matrix);
        }mm.count=i;local.add(support(mm));
      }
    } else if(o.kind==='grove'){
      const crown=new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1,2),m,o.count*3), branches=new THREE.InstancedMesh(new THREE.CylinderGeometry(.48,1,1,7),mats[o.trunk],o.count), z0=local.position.z,x0=local.position.x;
      const o3=new THREE.Object3D();let i=0;
      for(let trial=0;i<o.count&&trial<o.count*8;trial++){
        const x=(random()-.5)*o.area[0],z=(random()-.5)*o.area[1];
        if((o.avoid||[]).some(b=>x+x0>=b[0]&&x+x0<=b[2]&&z+z0>=b[1]&&z+z0<=b[3]))continue;
        const h=o.height[0]+random()*(o.height[1]-o.height[0]), y=hgt(x+x0,z+z0)-local.position.y, a=random()*6.284, spread=.21+random()*.15;
        o3.position.set(x,y+h*.37,z);o3.scale.set(h*.045,h*.74,h*.045);o3.rotation.set(0,a,0);o3.updateMatrix();branches.setMatrixAt(i,o3.matrix);
        for(let j=0;j<3;j++){
          const side=j*2.094+a;
          o3.position.set(x+Math.sin(side)*h*.115,y+h*(.68+random()*.25),z+Math.cos(side)*h*.115);
          o3.rotation.set(0,random()*6.28,.1);o3.scale.set(h*spread,h*(.24+random()*.14),h*spread*.83);o3.updateMatrix();crown.setMatrixAt(i*3+j,o3.matrix);
          crown.setColorAt(i*3+j,new THREE.Color().setScalar(.64+random()*.47));
        }i++;
      }crown.count=i*3;branches.count=i;local.add(support(crown),support(branches));
    }
    if(o.kind==='grove'&&o.vines){
      // Dây leo rủ từ tán xuống: phần lớn chạm đất, một số lơ lửng, có lá dọc sợi.
      const loc=local.position,R=rng((s.seed??23)^Array.from(o.id).reduce((h,c)=>Math.imul(h,31)^c.charCodeAt(0),97));
      const g=Nature.lianas(R,o,(x,z)=>hgt(x+loc.x,z+loc.z)-loc.y,(x,z)=>(o.avoid||[]).some(b=>x+loc.x>=b[0]&&x+loc.x<=b[2]&&z+loc.z>=b[1]&&z+loc.z<=b[3]));
      if(g)local.add(support(new THREE.Mesh(g,new THREE.MeshStandardMaterial({vertexColors:true,roughness:.9,side:THREE.DoubleSide})),o.vines<=40));
    }
    if(o.kind==='watercraft'&&o.waterAnchor){
      const w=waterAt(local.position.x,local.position.z,o.waterAnchor);
      if(!w||w.d>w.r*.92)die('vị trí thuyền nằm ngoài mặt nước: '+o.id);
      local.position.y=w.y+(o.style==='raft'?.035:o.size[1]*(o.style==='cargo'?.74:.51));
    }
    if(o.kind==='grove')local.traverse(q=>{if(q.isInstancedMesh)foliageMeshes.push(q);});
    placed.push([o,local]);
    group.add(local);if(o.motion)motion.push([local,o.motion,o.yaw??0]);
  }
  // Trọng lực: thùng, hộp, thùng phuy nhỏ đặt lơ lửng mà không dính, không tựa vào vật nào thì rơi xuống chỗ đỡ gần nhất (mặt đất hoặc mặt trên vật bên dưới).
  // Vật chạm / nằm trong vật khác (biển gắn cột, ván trên giá) giữ nguyên; vật lớn hơn 3,2 m, vật có motion, vật đánh dấu float:true giữ nguyên.
  {
    group.updateMatrixWorld(true);
    const solid=placed.filter(([o])=>!['grove','groundcover','ribbon','terraces'].includes(o.kind)).map(([o,l])=>[l,new THREE.Box3().setFromObject(l),o.kind==='shelter']);
    const tents=placed.filter(([o])=>o.kind==='shelter').map(([o,l])=>new THREE.Box3().setFromObject(l));   // mái lều dốc: không làm chỗ đặt thùng
    for(const [o,l] of placed){
      if(!['box','cylinder'].includes(o.kind)||o.motion||o.float||o.attachedTo)continue;
      const b=new THREE.Box3().setFromObject(l),sz=b.getSize(new THREE.Vector3());if(Math.max(sz.x,sz.y,sz.z)>3.2||!isFinite(sz.y))continue;
      // đang nằm trên (hoặc trong) khu đất của một lều: dời ngang tới chỗ trống gần nhất (không đè lều nào) rồi mới rơi xuống đất
      {
        const onTent=bb=>tents.some(c=>!(c.max.x<bb.min.x-.25||c.min.x>bb.max.x+.25||c.max.z<bb.min.z-.25||c.min.z>bb.max.z+.25));
        if(onTent(b)){
          let moved=false;
          for(const d of [1.4,2.4,3.4,4.6,6.2,8])for(let k=0;k<8&&!moved;k++){
            const a=k*Math.PI/4,dx=Math.cos(a)*d,dz=Math.sin(a)*d,t=b.clone().translate(new THREE.Vector3(dx,0,dz));
            if(!onTent(t)){l.position.x+=dx;l.position.z+=dz;b.copy(t);moved=true;}
          }
        }
      }
      const e=b.clone().expandByScalar(.12);let touch=false,top=-Infinity;
      for(const [x,z] of [[b.min.x,b.min.z],[b.max.x,b.min.z],[b.min.x,b.max.z],[b.max.x,b.max.z],[(b.min.x+b.max.x)/2,(b.min.z+b.max.z)/2]])top=Math.max(top,hgt(x,z));
      for(const [l2,c,isTent] of solid){
        if(l2===l)continue;
        if(c.max.x<b.min.x||c.min.x>b.max.x||c.max.z<b.min.z||c.min.z>b.max.z){if(e.intersectsBox(c))touch=true;continue;}
        if(c.max.y<=b.min.y+.3){if(!isTent)top=Math.max(top,c.max.y);}else if(e.intersectsBox(c))touch=true;
      }
      const gap=b.min.y-top;if(!touch&&gap>.35)l.position.y-=gap;
    }
    group.updateMatrixWorld(true);
  }
  renderer.toneMappingExposure=1.02;scene.environment=null;scene.background=new THREE.Color(s.light.sky);
  if(s.light.atmosphere)group.add(nativeWeather({seed:s.seed??23,...s.light.atmosphere},s.light));
  // Mưa phùn / mưa / sương: hạt mưa là vệt mảnh rơi theo gió quanh máy quay, sương là các lớp mờ sát mặt đất.
  let rain=null;
  const wx=s.light.weather;
  if(wx&&wx.kind!=='mist'){
    const drizzle=wx.kind==='drizzle',den=wx.density??.5,N=Math.round((drizzle?5200:3400)*den),B=[34,16,34];
    const len=drizzle?.16:.62,speed=drizzle?3.2:9.5,wind=(wx.wind??0)*(drizzle?1.6:3.2),R=rng((s.seed??23)+71);
    const seeds=new Float32Array(N*3);for(let i=0;i<N*3;i++)seeds[i]=R();
    const pos=new Float32Array(N*6),g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(pos,3));
    const lm=new THREE.LineBasicMaterial({color:drizzle?0xd6dde2:0xc9d2d8,transparent:true,opacity:drizzle?.34:.42,depthWrite:false,fog:true});
    const lines=new THREE.LineSegments(g,lm);lines.name='Native rain '+wx.kind;lines.frustumCulled=false;group.add(lines);
    rain={update(time,cam){const c=cam?cam.position:new THREE.Vector3();
      for(let i=0;i<N;i++){const a=seeds[i*3],b=seeds[i*3+1],e=seeds[i*3+2];
        const fall=((e*B[1]-time*speed*(.85+.3*a))%B[1]+B[1])%B[1];
        const x=c.x+((a*B[0]+time*wind-c.x)%B[0]+B[0])%B[0]-B[0]/2+c.x*0, z=c.z+((b*B[2]-c.z)%B[2]+B[2])%B[2]-B[2]/2, y=c.y-4+fall;
        const o=i*6;pos[o]=x;pos[o+1]=y;pos[o+2]=z;pos[o+3]=x-wind/speed*len;pos[o+4]=y+len;pos[o+5]=z;}
      g.attributes.position.needsUpdate=true;}};
    rain.update(0,null);
    // mặt đất ướt dưới mưa: bớt nhám để bắt ánh trời
    group.traverse(o=>{if(o.name==='native_terrain'&&o.material){o.material.roughness=Math.min(o.material.roughness,drizzle?.82:.7);}});
  }
  if(wx?.kind==='mist'){
    const c=document.createElement('canvas');c.width=c.height=256;const x=c.getContext('2d'),gr=x.createRadialGradient(128,128,8,128,128,128);
    gr.addColorStop(0,'rgba(255,255,255,.9)');gr.addColorStop(1,'rgba(255,255,255,0)');x.fillStyle=gr;x.fillRect(0,0,256,256);
    const tex=new THREE.CanvasTexture(c),R=rng((s.seed??23)+97),n=Math.round(10+18*(wx.density??.5));
    for(let i=0;i<n;i++){const m=new THREE.Mesh(new THREE.PlaneGeometry(1,1),new THREE.MeshBasicMaterial({map:tex,color:s.light.sky,transparent:true,opacity:.16+.2*(wx.density??.5),depthWrite:false}));
      m.rotation.x=-Math.PI/2;const sc=12+R()*22;m.scale.set(sc,sc*(.5+R()*.5),1);m.position.set((R()-.5)*w*1.2,h0+.6+R()*3.2,(R()-.5)*d*1.2);m.name='Native mist';group.add(m);}
  }
  if(skyLight?.tex){
    // Local HDR light is bundled with the renderer; retain the generated sky
    // and scenery, but give water and rough materials directional reflections.
    const pm=new THREE.PMREMGenerator(renderer);
    skyLight.tex.mapping=THREE.EquirectangularReflectionMapping;
    const env=pm.fromEquirectangular(skyLight.tex);pm.dispose();
    scene.environment=env.texture;scene.environmentIntensity=.47;
    group.userData.nativeEnvDispose=()=>env.dispose();
    group.addEventListener('removed',group.userData.nativeEnvDispose);
  }
  scene.fog=s.light.fog?new THREE.Fog(s.light.sky,s.light.fog*.35,s.light.fog):null;
  const hemi=new THREE.HemisphereLight(s.light.fill,0x8d7664,1.38),sun=new THREE.DirectionalLight(s.light.key,s.light.strength??2.18);
  sun.position.copy(V(s.light.sun));sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);
  Object.assign(sun.shadow.camera,{left:-25,right:25,top:25,bottom:-25,near:.5,far:105});sun.shadow.normalBias=.025;
  const bounce=new THREE.AmbientLight(0xf1ebe3,s.light.bounce??.95);group.add(hemi,bounce,sun,sun.target);
  for(const p of s.light.practicals||[]){
    const l=new THREE.PointLight(p.color,p.intensity,p.range,2);
    l.position.copy(V(p.at));group.add(l);
    if(p.shadow===true){
      l.name='Native practical shadow';
      l.castShadow=true;l.shadow.mapSize.set(512,512);
      l.shadow.camera.near=.10;l.shadow.camera.far=p.range;l.shadow.camera.updateProjectionMatrix();
      l.shadow.bias=-.00007;l.shadow.normalBias=.007;l.shadow.radius=1.3;
      group.addEventListener('removed',()=>l.shadow.dispose());
    }
  }
  // A bounded, non-shadowing fill lifts facial midtones without removing
  // the shadows already cast by the room's practical key light.
  const fill=s.light.fillSpot;
  if(fill){
    const l=new THREE.SpotLight(fill.color,fill.intensity,fill.range??6,
      THREE.MathUtils.degToRad(fill.angle??32),fill.softness??.78,2);
    l.name='Native portrait fill';l.position.copy(V(fill.at));l.target.position.copy(V(fill.aim));
    group.add(l,l.target);
  }
  function actorAt(k,u,actors){
    const keys=s.blocking?.[k.trackActor], live=actors?.find(a=>a.id===k.trackActor)?.root?.position;
    if(!keys?.length)return null;
    const r=keys.findIndex(q=>q.p>k.p), ia=r<0?keys.length-1:Math.max(0,r-1), a=keys[ia], b=keys[ia+1];
    const f=b?THREE.MathUtils.clamp((k.p-a.p)/Math.max(.0001,b.p-a.p),0,1):0;
    const origin=V(a.at).lerp(V(b?.at??a.at),f);
    origin.y+=hgt(origin.x,origin.z);
    return live ? live.clone().sub(origin) : null;
  }
  const cursor=(cam,u,actors)=>{
    const [a,b,f]=segment(s.cameras,u*100);
    const from=actorAt(a,u,actors), to=actorAt(b,u,actors);
    const p=V(a.eye),la=V(a.target),nextEye=V(b.eye),nextAim=V(b.target);
    if(from){p.add(from);la.add(from);}
    if(to){nextEye.add(to);nextAim.add(to);}
    p.lerp(nextEye,f);la.lerp(nextAim,f);
    p.y=Math.max(p.y,hgt(p.x,p.z)+.45);
    cam.fov=THREE.MathUtils.lerp(a.fov??42,b.fov??42,f);cam.updateProjectionMatrix();cam.position.copy(p);cam.lookAt(la);
    return {p,la,frame:a.frame,trackActor:a.trackActor};
  };
  group.updateMatrixWorld(true);
  for(const q of s.cameras){
    if(!q.clearSight)continue;
    const eye=V(q.eye), aim=V(q.target), rayDirection=aim.clone().sub(eye), reach=rayDirection.length();
    const findSight=new THREE.Raycaster(eye,rayDirection.normalize(),.10,Math.max(.11,reach-.32)), blockers=[];
    for(const part of s.objects){
      if(part.id===q.focusId||part.id.startsWith(q.focusId+'_')||!['box','profile','beam','shelter','sweep','loft'].includes(part.kind))continue;
      group.getObjectByName(part.id)?.traverse(m=>{
        if(m.isMesh&&!(Array.isArray(m.material)?m.material:[m.material]).some(a=>a.transparent))blockers.push(m);
      });
    }
    const first=findSight.intersectObjects(blockers,false)[0];
    if(first)die('góc máy p='+q.p+' bị '+(first.object.parent?.name||'vật cản')+' chắn điểm nhìn');
  }
  const deckBounds=deckSurfaces.map(m=>[m,new THREE.Box3().setFromObject(m)]);
  const deckTopMax=deckBounds.reduce((y,[,b])=>Math.max(y,b.max.y),-Infinity);
  const ray=new THREE.Raycaster(), down=new THREE.Vector3(0,-1,0), rayOrigin=new THREE.Vector3();
  const deckAt=(x,z,above)=>{
    let max=-Infinity;
    for(const [m,b] of deckBounds){
      if(x<b.min.x||x>b.max.x||z<b.min.z||z>b.max.z||b.min.y>above)continue;
      ray.set(rayOrigin.set(x,above,z),down);
      const hit=ray.intersectObject(m,false)[0];
      if(hit)max=Math.max(max,hit.point.y);
    }
    return Number.isFinite(max)?max:null;
  };
  const floorAt=(x,z,above)=>{
    const exact=deckAt(x,z,above);
    if(exact!==null)return exact;
    // A small board seam can support the width of the shoe; never extend
    // a floor across the visible break in the bridge.
    for(const [dx,dz] of [[.032,0],[-.032,0],[0,.032],[0,-.032]]){
      const near=deckAt(x+dx,z+dz,above);
      if(near!==null)return near;
    }
    return null;
  };
  for(const [id,keys] of Object.entries(s.blocking||{})){
    for(let i=1;i<keys.length;i++){
      const [x0,y0,z0]=keys[i-1].at,[x1,y1,z1]=keys[i].at;
      const dist=Math.hypot(x1-x0,z1-z0),ceiling=Math.max(hgt(x0,z0)+y0,hgt(x1,z1)+y1)+1.12;
      if(dist<.38||floorAt(x0,z0,ceiling)==null||floorAt(x1,z1,ceiling)==null)continue;
      const count=Math.ceil(dist/.11);let missing=0;
      for(let j=1;j<count;j++){
        const f=j/count;
        if(floorAt(x0+(x1-x0)*f,z0+(z1-z0)*f,ceiling)==null){
          if(++missing>=3)die(id+': lộ trình bước qua phần cầu không có mặt đỡ');
        }else missing=0;
      }
    }
  }
  // vật đặc của bố cục (tường, cổng, nhà, khối đá...): máy quay tránh đứng sau chúng mà quay vào tường
  const solids=[];
  group.updateMatrixWorld(true);
  for(const part of s.objects||[]){
    if(!['box','profile','beam','shelter','sweep','loft','cylinder'].includes(part.kind))continue;
    const o=group.getObjectByName(part.id);if(!o)continue;
    const meshes=[];o.traverse(m=>{if((m.isMesh||m.isInstancedMesh)&&!(Array.isArray(m.material)?m.material:[m.material]).some(a=>a.transparent))meshes.push(m);});
    if(!meshes.length)continue;
    const box=new THREE.Box3().setFromObject(o),sz=box.getSize(new THREE.Vector3());
    if(sz.y<1.1||Math.max(sz.x,sz.z)<.8)continue;   // nền, bậc thấp, đồ nhỏ không che máy
    solids.push({id:part.id,box,meshes});
  }
  // Máy quay phim «dọn cảnh»: tán lá, bụi, dương xỉ chắn giữa ống kính và chủ thể (hoặc áp sát ống kính, hoặc choán cả khung) thì ẩn đi
  // trong cú máy đó, như đoàn phim dời cây ra khỏi khung. Chỉ ẩn trong lúc máy quay, hết cú máy (cắt cảnh) thì hiện lại; thân cây mảnh không bị ẩn.
  let cutReg=null;
  const m4=new THREE.Matrix4(), zero=new THREE.Matrix4().makeScale(0,0,0), pv=new THREE.Matrix4(), v3=new THREE.Vector3(), corners=Array.from({length:8},()=>new THREE.Vector3());
  function cutBuild(){
    group.updateMatrixWorld(true);cutReg=[];
    for(const mesh of foliageMeshes){
      const g=mesh.geometry;if(!g.boundingBox)g.computeBoundingBox();const bb=g.boundingBox,n=mesh.count,box=new Float32Array(n*6),mat=new Float32Array(n*16),hid=new Uint8Array(n),use=new Uint8Array(n),t=new THREE.Box3();
      for(let i=0;i<n;i++){
        mesh.getMatrixAt(i,m4);m4.toArray(mat,i*16);t.copy(bb).applyMatrix4(m4.premultiply(mesh.matrixWorld));
        box[i*6]=t.min.x;box[i*6+1]=t.min.y;box[i*6+2]=t.min.z;box[i*6+3]=t.max.x;box[i*6+4]=t.max.y;box[i*6+5]=t.max.z;
        const w=Math.max(t.max.x-t.min.x,t.max.z-t.min.z),h=t.max.y-t.min.y;use[i]=(w<1&&h>3*w)?0:1;   // thân, cột mảnh: bỏ qua
      }
      cutReg.push({mesh,n,box,mat,hid,use});
    }
  }
  function cutFoliage(eye,aim,cam,reset){
    if(!foliageMeshes.length)return 0;
    if(!cutReg)cutBuild();
    let changed=0;
    if(reset)for(const r of cutReg){let any=false;for(let i=0;i<r.n;i++)if(r.hid[i]){r.hid[i]=0;m4.fromArray(r.mat,i*16);r.mesh.setMatrixAt(i,m4);any=true;}if(any){r.mesh.instanceMatrix.needsUpdate=true;changed++;}}
    cam.updateMatrixWorld(true);pv.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse);
    const dx=aim.x-eye.x,dy=aim.y-eye.y,dz=aim.z-eye.z,len=Math.hypot(dx,dy,dz)||1,ix=dx/len,iy=dy/len,iz=dz/len,far=Math.max(0,len-2.2);
    for(const r of cutReg){
      let any=false;
      for(let i=0;i<r.n;i++){
        if(r.hid[i]||!r.use[i])continue;
        const b=r.box,o=i*6,x0=b[o]-.15,y0=b[o+1]-.15,z0=b[o+2]-.15,x1=b[o+3]+.15,y1=b[o+4]+.15,z1=b[o+5]+.15;
        // 1. nằm trên đường nhìn tới chủ thể (trừ 2 m cuối: chính chủ thể và cây sát bên)
        let t0=0,t1=far;
        for(const [a,d,lo,hi] of [[eye.x,ix,x0,x1],[eye.y,iy,y0,y1],[eye.z,iz,z0,z1]]){
          if(Math.abs(d)<1e-6){if(a<lo||a>hi){t1=-1;break;}continue;}
          let u=(lo-a)/d,w=(hi-a)/d;if(u>w){const q=u;u=w;w=q;}if(u>t0)t0=u;if(w<t1)t1=w;if(t0>t1)break;
        }
        let hide=t0<=t1&&t1>0;
        if(!hide){
          // 2. nằm trong khung hình: sát ống kính, hoặc choán phần lớn khung
          const cx=Math.max(x0,Math.min(eye.x,x1))-eye.x,cy=Math.max(y0,Math.min(eye.y,y1))-eye.y,cz=Math.max(z0,Math.min(eye.z,z1))-eye.z,dist=Math.hypot(cx,cy,cz);
          if(dist<len-2.2){
            let mnx=9,mny=9,mxx=-9,mxy=-9,front=0,k=0;
            for(const X of [x0,x1])for(const Y of [y0,y1])for(const Z of [z0,z1]){v3.set(X,Y,Z).applyMatrix4(pv);corners[k++].set(v3.x,v3.y,v3.z);}
            // phép chiếu: z<1 là phía trước máy
            for(const c of corners){if(c.z<1&&c.z>-1){front++;if(c.x<mnx)mnx=c.x;if(c.x>mxx)mxx=c.x;if(c.y<mny)mny=c.y;if(c.y>mxy)mxy=c.y;}}
            if(front){
              const ox=Math.max(0,Math.min(mxx,1)-Math.max(mnx,-1)),oy=Math.max(0,Math.min(mxy,1)-Math.max(mny,-1));
              if(dist<5&&ox>0&&oy>0)hide=true;                              // áp sát ống kính
              else if(ox*oy/4>.07&&dist<len*.8)hide=true;                  // choán >7% khung, ở gần máy hơn chủ thể
            }
          }
        }
        if(hide){r.hid[i]=1;r.mesh.setMatrixAt(i,zero);any=true;}
      }
      if(any){r.mesh.instanceMatrix.needsUpdate=true;changed++;}
    }
    return changed;
  }
  return {hgt,deckAt,floorAt,deckTopMax,groundY:h0,hemi,sun,flatR:120,cursor,solids,cutFoliage,update(dt,time,cam,u){
    waterTime.value=time;breezeTime.value=time;
    if(rain)rain.update(time,cam);
    for(const [o,keys,yaw] of motion){
      const [a,b,f]=segment(keys,u*100);o.position.copy(V(a.at)).lerp(V(b.at),f);
      o.rotation.y=THREE.MathUtils.lerp(a.yaw??yaw,b.yaw??yaw,f);
    }
  }};
}
