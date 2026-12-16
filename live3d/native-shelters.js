import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
const v=(x,y,z)=>new T.Vector3(x,y,z);
const mat=(color,r=.88)=>new T.MeshStandardMaterial({color,roughness:r,side:T.DoubleSide});
function add(g,geo,m,p){const a=new T.Mesh(geo,m);if(p)a.position.copy(p);a.castShadow=a.receiveShadow=true;g.add(a);return a;}
function cub(g,m,x,y,z,w,h,d){return add(g,new T.BoxGeometry(w,h,d),m,v(x,y,z));}
function rod(g,m,a,b,r){const q=b.clone().sub(a),c=add(g,new T.CylinderGeometry(r,r,q.length(),8),m,a.clone().lerp(b,.5));c.quaternion.setFromUnitVectors(v(0,1,0),q.normalize());}
function cloth(g,m,fn,nu=28,nv=20){
 const p=[],uv=[],i=[];
 for(let a=0;a<=nu;a++)for(let b=0;b<=nv;b++){
  const [x,y,z]=fn(a/nu,b/nv);
  p.push(x,y,z);uv.push(a/nu,b/nv);
  if(a<nu&&b<nv){const j=a*(nv+1)+b;i.push(j,j+nv+1,j+1,j+1,j+nv+1,j+nv+2);}
 }
 const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(p,3));geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));geo.setIndex(i);geo.computeVertexNormals();return add(g,geo,m);
}
const tentTex=new Map();
function canvasTent(base){
 const col=base?.color?base.color.clone():new T.Color(0x7b8166),key=col.getHexString();
 if(!tentTex.has(key)){
  const n=256,cv=document.createElement('canvas');cv.width=cv.height=n;const x=cv.getContext('2d');
  const c0=new T.Color().setRGB(.37,.38,.27,T.SRGBColorSpace).lerp(col.clone(),.05);   /* bạt quân dụng màu ô liu bạc (không theo màu vải sáng của cảnh); getHexString đã ra sRGB */
  x.fillStyle='#'+c0.getHexString();x.fillRect(0,0,n,n);
  let sd=7;const r=()=>((sd=(sd*16807)%2147483647)/2147483647);
  for(let i=0;i<5200;i++){const l=r()<.5?255:0;x.fillStyle=`rgba(${l},${l},${l},${.015+r()*.03})`;x.fillRect(r()*n,r()*n,1+r()*3,1);}
  for(let i=0;i<14;i++){const gx=r()*n,gy=r()*n,gr=x.createRadialGradient(gx,gy,2,gx,gy,10+r()*34);gr.addColorStop(0,`rgba(40,36,22,${.05+r()*.08})`);gr.addColorStop(1,'rgba(40,36,22,0)');x.fillStyle=gr;x.fillRect(0,0,n,n);}
  for(let k=1;k<5;k++){const sx=k*n/5;x.fillStyle='rgba(30,28,18,.22)';x.fillRect(sx-1,0,2,n);x.fillStyle='rgba(255,255,240,.07)';x.fillRect(sx+1,0,1,n);}
  const gb=x.createLinearGradient(0,0,0,n*.22);gb.addColorStop(0,'rgba(70,52,30,.45)');gb.addColorStop(1,'rgba(70,52,30,0)');   /* ảnh lật dọc: mép trên ảnh là chân vách (t=1) */x.fillStyle=gb;x.fillRect(0,0,n,n);
  const tx=new T.CanvasTexture(cv);tx.colorSpace=T.SRGBColorSpace;tx.anisotropy=4;tentTex.set(key,tx);
 }
 const m=new T.MeshStandardMaterial({color:0xffffff,map:tentTex.get(key),roughness:.93,side:T.DoubleSide});return m;
}
export function scenicShelter({style='house',size=[5,3,4],stilts=false,roof='tile',architecture=null}={},base){
 const [w,h,d]=size,g=new T.Group();g.name='Live3D '+style;
 const timber=mat(0x52392a),frame=mat(0x76513a),dark=mat(0x332d23),reed=mat(0x927344);
 if(style==='hammock'){
  const textile=base||mat(0x737d58),tr=.12*d;
  for(const x of [-w*.5,w*.5])rod(g,timber,v(x,0,0),v(x,h,0),Math.min(.11,w*.03));
  const bed=(u,t)=>[(u-.5)*w*.88,h*(.84-.47*Math.sin(u*Math.PI)+.081*(2*t-1)**2*Math.sin(Math.PI*u)),(t-.5)*d*Math.sin(Math.PI*u)**.75];
  cloth(g,textile,bed,44,18);
  for(const side of [0,1]){
   for(let j=0;j<3;j++){
    const u0=side?1:0,u1=side?.91:.09;
    rod(g,reed,v((u0-.5)*w,h*.91,0),v(...bed(u1,.2+j*.3)),tr*.075);
   }
  }
  return g;
 }
 if(style==='tent'){
  // Lều vải quân dụng (kiểu GP nhỏ): vách thấp, mái dốc võng giữa khung, cửa trước vén, cột, xà nóc, dây chằng và cọc.
  const textile=canvasTent(base),rope=mat(0x8c7d5c,.95),pole=mat(0x4a3a28),inside=new T.MeshBasicMaterial({color:0x14130f,side:T.DoubleSide});
  const a=w*.5,c=d*.5,wallH=h*.36,ov=.22,nSeg=Math.max(2,Math.round(w/1.4));
  const roofY=(u,t)=>h-(h-wallH)*t-.06*h*Math.sin(u*Math.PI)*Math.sin(t*Math.PI)-.045*Math.abs(Math.sin(u*Math.PI*nSeg))*t*t*t;
  for(const sign of [-1,1]){
   cloth(g,textile,(u,t)=>[(u-.5)*(w+.08),roofY(u,Math.min(1,t*1.12))-(t>.893?(t-.893)*1.6:0),sign*(c+ov)*t],30,18);
   // vách: hơi phồng giữa, chân vách loe ra (diềm đất)
   cloth(g,textile,(u,t)=>{const y=wallH*(1-t);return [(u-.5)*w,y,sign*(c+.025*Math.sin(u*Math.PI)*Math.sin(t*Math.PI)+(t>.86?(t-.86)*.9:0))];},24,6);
  }
  // vách hồi sau kín; hồi trước có cửa hai mảnh vén buộc sang hai bên
  const gable=(x,z0,z1,lift)=>cloth(g,textile,(u,t)=>{const z=z0+(z1-z0)*u,top=wallH+(h-wallH)*(1-Math.abs(z)/c);return [x+lift*Math.sin(Math.PI*u)*(1-t),top*(1-t),z];},14,10);
  gable(-a,-c,c,-.02);
  gable(a,-c,-.32,.02);gable(a,.32,c,.02);
  for(const sgn of [-1,1])cloth(g,textile,(u,t)=>{const z=sgn*(.32+.25*u*(1-t*.6)),top=wallH+(h-wallH)*(1-Math.abs(sgn*.32)/c);return [a+.04+.06*u,(top*.92)*(1-t)+.35*t*t,z];},6,8);
  const hole=new T.Mesh(new T.PlaneGeometry(.66,h*.9),inside);hole.position.set(a-.25,h*.45,0);hole.rotation.y=Math.PI/2;g.add(hole);
  // khung
  for(const x of [-a,a])rod(g,pole,v(x,0,0),v(x,h+.12,0),.045);
  rod(g,pole,v(-a,h-.02,0),v(a,h-.02,0),.04);
  // dây chằng và cọc dọc hai mái
  for(const sign of [-1,1])for(let i=0;i<=nSeg;i++){
   const x=-a+w*i/nSeg,e=v(x,wallH+.02,sign*(c+.02)),k=v(x+(i===0?-.35:i===nSeg?.35:0),0,sign*(c+1.25));
   rod(g,rope,e,k.clone().add(v(0,.08,0)),.009);
   add(g,new T.CylinderGeometry(.025,.018,.32,6),pole,k.clone().add(v(0,.12,0))).rotation.z=sign*.25;
  }
  for(const x of [-a,a]){const k=v(x+Math.sign(x)*1.4,0,0);rod(g,rope,v(x,h+.1,0),k.clone().add(v(0,.08,0)),.01);add(g,new T.CylinderGeometry(.025,.018,.32,6),pole,k.clone().add(v(0,.12,0)));}
  return g;
 }
 const stilt=style==='stiltHouse'||stilts, floor=stilt?h*.26:h*.035;
 const pitch=architecture?.pitch??.30,eave=architecture?h*(.95-pitch):h*.64;
 const porch=architecture?.porch??true,entry=architecture?.entry??'lattice';
 if(architecture)g.userData.nativeArchitecture={...architecture,stilt,roof};
 const wall=base||mat(0xb1a27c);
 const rw=w*(porch?.55:.53),rz=d*(porch?.57:.54),rise=h*pitch;
 const roofMat=roof==='thatch'?mat(0x7e643b):roof==='slate'?mat(0x857b62):mat(0x3e271d);
 cub(g,frame,0,floor,0,w,.065*h,d);
 if(stilt){
  for(const x of [-w*.45,0,w*.45])for(const z of [-d*.43,d*.43]){
   cub(g,timber,x,floor*.45,z,w*.035,Math.max(.05,floor*.9),d*.045);
  }
 }
 const wallH=eave-floor;
 const skin=architecture?.wall;
 function clad(name,m,x,y,z,width,height,depth,axis,sign){
  cub(g,m,x,y,z,width,height,depth);
  if(!skin||skin==='plaster')return;
  const W=axis==='front'?width:depth;
  const rowCount=skin==='stoneCourses'?Math.min(20,Math.max(5,Math.ceil(height/.175))):skin==='woven'?Math.min(36,Math.max(9,Math.ceil(height/.088))):1;
  const colCount=Math.min(29,Math.max(5,Math.ceil(W/(skin==='timberBoards'?.18:skin==='stoneCourses'?.34:.105))));
  const rh=height/rowCount,cw=W/colCount;
  const inst=new T.InstancedMesh(new T.BoxGeometry(1,1,1),m,rowCount*(colCount+1));
  let actual=0;const o=new T.Object3D();
  for(let row=0;row<rowCount;row++)for(let col=-1;col<colCount;col++){
   const stagger=skin==='stoneCourses'&&row%2===1?cw*.5:0;
   const a=Math.max(-W/2,-W/2+cw*col+stagger),b=Math.min(W/2,-W/2+cw*(col+1)+stagger);
   if(b-a<.018)continue;
   const s=(a+b)*.5, yy=y-height/2+rh*(row+.5);
   const relief=skin==='stoneCourses'?.022+.019*Math.abs(Math.sin(col*3.1+row*1.7)):skin==='woven'?.009:.018;
   if(axis==='front'){o.position.set(x+s,yy,z+sign*(depth*.5+relief*.12));o.scale.set((b-a)*.93,rh*.92,relief);}
   else{o.position.set(x+sign*(width*.5+relief*.12),yy,z+s);o.scale.set(relief,rh*.91,(b-a)*.93);}
   o.updateMatrix();inst.setMatrixAt(actual,o.matrix);
   const shade=.80+.31*Math.abs(Math.sin(col*7.31+row*2.63));inst.setColorAt(actual,new T.Color(shade,shade*.98,shade*.94));actual++;
  }
  inst.count=actual;inst.name=name+' '+skin;inst.castShadow=inst.receiveShadow=true;g.add(inst);
 }
 clad('Rear wall',wall,0,floor+wallH/2,-d*.47,w*.93,wallH,d*.055,'front',-1);
 // Đầu hồi: tam giác vách từ đỉnh vách lên tới nóc ở hai đầu nhà, nhìn ngang không còn hở trống dưới mái.
 { const zw=d*.47,top=t=>eave+rise*(1-Math.min(1,t)),sh=new T.Shape([new T.Vector2(-zw,eave-.02),new T.Vector2(zw,eave-.02),new T.Vector2(zw,top(zw/rz)),new T.Vector2(0,eave+rise-.03),new T.Vector2(-zw,top(zw/rz))]);
   for(const s of [-1,1]){const geo=new T.ExtrudeGeometry(sh,{depth:w*.04,bevelEnabled:false});geo.translate(0,0,-w*.02);geo.rotateY(Math.PI/2);const gab=add(g,geo,wall,v(s*w*.455,0,0));gab.name='Gable wall';} }
 for(const s of [-1,1]){
  clad('Side wall',wall,s*w*.455,floor+wallH/2,0,w*.04,wallH,d*.94,'side',s);
  const zFront=d*(porch?.28:.457), pane=entry==='tallWindows';
  if(!architecture||entry==='lattice'){
   clad('Front panel',wall,s*w*.29,floor+wallH/2,zFront,w*.32,wallH,d*.045,'front',1);
   for(let k=0;k<13;k++){const x=s*(w*.19+w*.016*k);cub(g,frame,x,floor+wallH*.56,zFront+d*.036,w*.005,wallH*.61,d*.011);}
   for(let k=0;k<3;k++)cub(g,timber,s*w*.29,floor+wallH*(.25+k*.30),zFront+d*.04,w*.22,h*.018,d*.012);
  }else if(pane){
   for(const xx of [.18,.405])clad('Window pier',wall,s*w*xx,floor+wallH*.5,zFront,w*.105,wallH,d*.046,'front',1);
   for(const [yy,hh] of [[.20,.40],[.86,.28]])clad('Window wall',wall,s*w*.29,floor+wallH*yy,zFront,w*.13,wallH*hh,d*.046,'front',1);
   cub(g,dark,s*w*.29,floor+wallH*.56,zFront-d*.021,w*.13,wallH*.36,.025);
   for(const k of [-1,0,1])cub(g,timber,s*w*.29+k*w*.065,floor+wallH*.56,zFront+.019,w*.009,wallH*.39,.055);
   for(const k of [-1,0,1])cub(g,timber,s*w*.29,floor+wallH*(.56+k*.18),zFront+.019,w*.135,h*.018,.055);
  }else{
   clad('Front timber',wall,s*w*.285,floor+wallH/2,zFront,w*.33,wallH,d*.046,'front',1);
   cub(g,dark,s*w*.27,floor+wallH*.60,zFront+.026,w*.112,wallH*.29,.04);
   for(const k of [-1,1])cub(g,frame,s*w*.27+k*w*.055,floor+wallH*.6,zFront+.045,w*.012,wallH*.34,.063);
  }
  if(porch)for(const x of [s*w*.425,s*w*.139])cub(g,timber,x,floor+wallH/2,d*.463,w*.027,wallH,d*.03);
 }
 if(architecture&&entry==='tallWindows'){
  const z=d*.458, doorW=w*.227, doorH=wallH*.80;
  cub(g,timber,0,floor+doorH*.5,z,doorW,doorH,.064);
  for(let i=0;i<7;i++)cub(g,frame,doorW*((i+.5)/7-.5),floor+doorH*.51,z+.041,doorW*.129,doorH,.020);
  for(const x of [-doorW*.51,doorW*.51])cub(g,wall,x,floor+doorH*.52,z+.067,.088,doorH*1.04,.114);
  cub(g,wall,0,floor+doorH*1.04,z+.065,doorW+.14,.095,.13);
 }
 cub(g,dark,0,eave*.99,d*(porch?.452:.476),w*.97,h*.036,d*.038);
 const tileGroups=new Map();
 for(const side of [-1,1]){
  const profile=(u,t)=>[(u-.5)*rw*2,eave+rise*(1-t)-h*.02*Math.sin(Math.PI*t)+h*.033*Math.abs(2*u-1)**4*t,side*rz*t];
  cloth(g,roofMat,profile,38,20);
  if(architecture&&roof==='thatch'){
   // Tapered strips, overlapping eaves and fine reed tips: avoid the old rod silhouette.
   const q=[], ind=[], col=[];
   for(let layer=0;layer<5;layer++)for(let k=0;k<174;k++){
    const hsh=(j)=>{const f=Math.sin(k*13.37+layer*73.65+j*92.6+side*13.82)*11687.34;return f-Math.floor(f);};
    const u=(k+.20+hsh(1)*.72)/174,t=.07+layer*.177+hsh(2)*.08,endT=t+.20+hsh(3)*.12;
    const raw=profile(u,t),mid=profile(u+.001*(hsh(4)-.5),(t+endT)*.5),tip=profile(u+.005*(hsh(5)-.5),endT);
    const lift=.020+layer*.007;raw[1]+=lift;mid[1]+=lift+.009;tip[1]+=lift;
    if(endT>1)tip[1]-=hsh(6)*.073;
    const a=q.length/3, ww=.006+hsh(7)*.012, tone=.19+hsh(8)*.13;
    q.push(raw[0]-ww,raw[1],raw[2],raw[0]+ww,raw[1],raw[2],...mid,...tip);
    ind.push(a,a+1,a+2,a,a+2,a+3);
    for(let l=0;l<4;l++)col.push(tone+.018*(l%2),tone*.795+.020*l/3,tone*.47+.023*l/3);
   }
   const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(q,3));geo.setAttribute('color',new T.Float32BufferAttribute(col,3));geo.setIndex(ind);geo.computeVertexNormals();
   const cover=add(g,geo,new T.MeshStandardMaterial({vertexColors:true,roughness:.96,side:T.DoubleSide,polygonOffset:true,polygonOffsetFactor:-.7,polygonOffsetUnits:-.5}));
   cover.name='Layered straw reeds';continue;
  }

  for(let k=0;k<=40;k++){
   const tone=roof==='thatch'?0x836a42+(k%4)*0x030302:roof==='slate'?0x766d5a+(k%5)*0x040403:0x6e402c+(k%5)*0x040303;
   if(!tileGroups.has(tone))tileGroups.set(tone,{m:mat(tone),pieces:[]});
   const {m,pieces}=tileGroups.get(tone),u=k/40;
   if(roof==='tile'){if(k===0)yinYangTiles(side);}else if(roof==='slate'){
    if(k%2===0&&k<40)for(let j=0;j<10;j++){
      const u1=(k+1)/40,t=(j+.5)/10,a=v(...profile(u1,t));a.y+=.032;
      const geom=new T.BoxGeometry(rw*2/20*.92,.035,Math.hypot(rz,rise)/10*.99);
      geom.rotateX(side*Math.atan2(rise,rz));geom.translate(a.x,a.y,a.z);pieces.push(geom);
    }
   }else{
    const a=v(...profile(u,.26)),b=v(...profile(u,1));a.y+=.018;b.y+=.023;rod(g,m,a,b,w*.008);
   }
  }
  // Ngói âm dương: hàng ngói âm (lòng máng ngửa lên, rộng) xen hàng ngói dương (úp lên khe giữa hai hàng âm, hẹp),
  // mỗi hàng chia thành từng lớp viên chồng mí từ nóc xuống diềm; màu nâu đỏ cũ, viên đậm nhạt khác nhau.
  function yinYangTiles(side){
   const P=(u,t)=>v(...profile(u,t)),span=rw*2,cols=Math.max(8,Math.round(span/.13)),slopeL=P(.5,0).distanceTo(P(.5,1)),courses=Math.max(4,Math.round(slopeL/.32));
   const groups=[[],[],[],[]],hash=(a,b)=>{const f=Math.sin(a*12.99+b*78.23+side*3.1)*43758.55;return f-Math.floor(f);};
   for(let c=0;c<cols;c++){const yang=c%2===1,u=(c+.5)/cols;
    for(let j=0;j<courses;j++){
     const t0=j/courses,t1=Math.min(1.03,(j+.94)/courses),a=P(u,t0),b0=P(u,t1),across=P(Math.min(1,u+.01),t0).sub(P(Math.max(0,u-.01),t0)).normalize(),n0=new T.Vector3().crossVectors(across,b0.clone().sub(a).normalize());if(n0.y<0)n0.negate();
     const b=b0.clone().addScaledVector(n0,.045),dir=b.clone().sub(a),len=dir.length();dir.normalize();const n=new T.Vector3().crossVectors(across,dir);if(n.y<0)n.negate();   /* mép dưới mỗi viên nhô lên đè viên dưới: thấy rõ từng lớp ngói */
     const r=yang?.05:.075,geo=new T.CylinderGeometry(r*1.1,r,len,9,1,true,yang?-Math.PI/2:Math.PI/2,Math.PI);
     const M=new T.Matrix4().makeBasis(across,dir,n);geo.applyMatrix4(M);
     const c0=a.clone().lerp(b,.5).addScaledVector(n,yang?.06:.075);geo.translate(c0.x,c0.y,c0.z);
     groups[(yang?2:0)+(hash(c,j)<.5?0:1)].push(geo);
    }}
   [[0x8c7464],[0x7e685a],[0x6f6156],[0x86705f]].forEach(([col],i)=>{if(groups[i].length){const part=add(g,mergeGeometries(groups[i],false),mat(col,.97));part.name=i<2?'Concave yin tiles':'Convex yang tiles';groups[i].forEach(x=>x.dispose());}});
  }
  function pTile(u,t,pieces){
   const a=v(...profile(u,t)),b=v(...profile(u,t+.137));a.y+=.017;b.y+=.018;const delta=b.clone().sub(a),geom=new T.CylinderGeometry(w*.007,w*.007,delta.length(),8);const q=new T.Quaternion().setFromUnitVectors(v(0,1,0),delta.normalize());geom.applyQuaternion(q);const c=a.lerp(b,.5);geom.translate(c.x,c.y,c.z);pieces.push(geom);
  }
 }
 for(const {m,pieces} of tileGroups.values())if(pieces.length){const roofPart=add(g,mergeGeometries(pieces,false),m);if(roof==='slate')roofPart.name='Stone slate roof plates';pieces.forEach(p=>p.dispose());}
 rod(g,roofMat,v(-rw,eave+rise,0),v(rw,eave+rise,0),w*.016);
 if(stilt){
  for(let j=0;j<6;j++)cub(g,frame,0,floor*(j+1)/6,d*.49+d*.34*(1-j/6),w*.21,h*.03,d*.085);
 }
 return g;
}
