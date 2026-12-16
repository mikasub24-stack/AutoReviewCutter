// Bộ dựng hình tự do của Live3D: dựng một vật bằng chuỗi BƯỚC (hình gốc, chọn mặt, đùn, vát, cắt, chia mịn, xoay, quét, cộng trừ khối,
// nối bộ phận, gán vật liệu). Xưởng vẽ (người dùng làm tay) và Muse (tự viết lệnh) dùng đúng chuỗi bước này; mỗi thao tác tay là một bước.
// Tệp không cần three.js để Muse (node) và Live3D (trình duyệt) cùng chạy, cùng soát: bước nào thiếu hay sai thì báo đúng bước đó.
(function(){
'use strict';
const MAX_STEPS=200,MAX_FACES=90000;
class StepError extends Error{constructor(i,op,msg){super(`Bước ${i+1}${op?' ('+op+')':''}: ${msg}`);this.step=i;this.op=op;this.hint=msg;}}
const num=(v,lo,hi)=>typeof v==='number'&&Number.isFinite(v)&&v>=lo&&v<=hi;
const isId=v=>typeof v==='string'&&/^[a-z][a-z0-9_]{0,31}$/.test(v);
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],add=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]],mul=(a,s)=>[a[0]*s,a[1]*s,a[2]*s];
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const len=a=>Math.hypot(a[0],a[1],a[2]),unit=a=>{const l=len(a)||1;return [a[0]/l,a[1]/l,a[2]/l];},lerp=(a,b,t)=>[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t];
const AX={x:0,y:1,z:2},DIR={top:[0,1,0],bottom:[0,-1,0],front:[0,0,1],back:[0,0,-1],right:[1,0,0],left:[-1,0,0],'+y':[0,1,0],'-y':[0,-1,0],'+z':[0,0,1],'-z':[0,0,-1],'+x':[1,0,0],'-x':[-1,0,0]};

// ---- lưới đa giác: v = [[x,y,z]], f = [{i:[...], m}] (mặt ngoài theo chiều ngược kim đồng hồ khi nhìn từ ngoài)
function faceNormal(M,f){let n=[0,0,0];const p=f.i.map(i=>M.v[i]);for(let k=0;k<p.length;k++){const a=p[k],b=p[(k+1)%p.length];n[0]+=(a[1]-b[1])*(a[2]+b[2]);n[1]+=(a[2]-b[2])*(a[0]+b[0]);n[2]+=(a[0]-b[0])*(a[1]+b[1]);}return unit(n);}
function faceCenter(M,f){const c=[0,0,0];for(const i of f.i){c[0]+=M.v[i][0];c[1]+=M.v[i][1];c[2]+=M.v[i][2];}return mul(c,1/f.i.length);}
function bbox(M,vs){const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];for(const i of vs??M.v.keys()){const p=M.v[i];for(let k=0;k<3;k++){lo[k]=Math.min(lo[k],p[k]);hi[k]=Math.max(hi[k],p[k]);}}return {lo,hi};}
const edgeKey=(a,b)=>a<b?a+','+b:b+','+a;
function edgeMap(M){const E=new Map();M.f.forEach((f,fi)=>f.i.forEach((a,k)=>{const b=f.i[(k+1)%f.i.length],key=edgeKey(a,b);if(!E.has(key))E.set(key,[]);E.get(key).push(fi);}));return E;}
function compact(M){const used=new Map(),v=[];for(const f of M.f)for(const i of f.i)if(!used.has(i)){used.set(i,v.length);v.push(M.v[i]);}M.v=v;for(const f of M.f)f.i=f.i.map(i=>used.get(i));return M;}
function weld(M,eps=1e-6){const map=new Map(),v=[],re=[];M.v.forEach((p,i)=>{const k=p.map(x=>Math.round(x/eps)).join(',');if(!map.has(k)){map.set(k,v.length);v.push(p);}re[i]=map.get(k);});M.v=v;M.f=M.f.map(f=>({...f,i:f.i.map(i=>re[i]).filter((x,k,a)=>x!==a[(k+1)%a.length])})).filter(f=>f.i.length>=3);return M;}

// ---- hình gốc
function grid(rows,cols,at,closeU=false){const f=[];for(let r=0;r<rows-1;r++)for(let c=0;c<(closeU?cols:cols-1);c++){const c2=(c+1)%cols;f.push({i:[at(r,c),at(r,c2),at(r+1,c2),at(r+1,c)]});}return f;}
function lathe(prof,seg,angle=360){
  const full=angle>=359.99,cols=full?seg:seg+1,v=[],idx=(r,c)=>r*cols+c;
  for(const [r,y] of prof)for(let c=0;c<cols;c++){const a=c/seg*angle*Math.PI/180;v.push([r*Math.sin(a),y,r*Math.cos(a)]);}
  const f=[];for(let r=0;r<prof.length-1;r++)for(let c=0;c<(full?cols:cols-1);c++){const c2=(c+1)%cols;f.push({i:[idx(r,c),idx(r,c2),idx(r+1,c2),idx(r+1,c)]});}
  const M=weld({v,f});
  if(prof[0][0]>1e-6&&full)M.f.push({i:Array.from({length:seg},(_,c)=>idx(0,c)).reverse()});   // đáy kín
  if(prof.at(-1)[0]>1e-6&&full)M.f.push({i:Array.from({length:seg},(_,c)=>idx(prof.length-1,c))});
  return weld(M);
}
function prism(outline,depth){
  const n=outline.length,v=[...outline.map(([x,y])=>[x,y,depth/2]),...outline.map(([x,y])=>[x,y,-depth/2])];
  let area=0;for(let k=0;k<n;k++){const a=outline[k],b=outline[(k+1)%n];area+=a[0]*b[1]-b[0]*a[1];}
  const ccw=area>0,front=[...Array(n).keys()],back=front.map(i=>i+n).reverse(),f=[{i:ccw?front:[...front].reverse()},{i:ccw?back:[...back].reverse()}];
  for(let k=0;k<n;k++){const k2=(k+1)%n;f.push({i:ccw?[k,k+n,k2+n,k2]:[k,k2,k2+n,k+n]});}
  return {v,f};
}
function base(s,P){
  const seg=s.segments??(s.shape==='sphere'?24:24);
  switch(s.shape){
    case 'box':{const [w,h,d]=s.size;const x=w/2,z=d/2;return {v:[[-x,0,z],[x,0,z],[x,h,z],[-x,h,z],[-x,0,-z],[x,0,-z],[x,h,-z],[-x,h,-z]],f:[[0,1,2,3],[5,4,7,6],[3,2,6,7],[4,5,1,0],[1,5,6,2],[4,0,3,7]].map(i=>({i}))};}
    case 'plane':{const [w,d]=s.size;return {v:[[-w/2,0,d/2],[w/2,0,d/2],[w/2,0,-d/2],[-w/2,0,-d/2]],f:[{i:[0,1,2,3]}]};}
    case 'cylinder':return lathe([[s.r,0],[s.r,s.h]],seg);
    case 'cone':return lathe([[s.r,0],[s.r2??0,s.h]],seg);
    case 'sphere':{const rings=Math.max(6,Math.round(seg/2)),pr=[];for(let k=0;k<=rings;k++){const a=Math.PI*k/rings;pr.push([s.r*Math.sin(a),s.r-s.r*Math.cos(a)]);}return lathe(pr,seg);}
    case 'torus':{const tube=s.tubeSegments??12,v=[],cols=seg;for(let r=0;r<tube;r++){const b=r/tube*Math.PI*2;for(let c=0;c<cols;c++){const a=c/cols*Math.PI*2,R=s.R+s.r*Math.cos(b);v.push([R*Math.sin(a),s.r+s.r*Math.sin(b),R*Math.cos(a)]);}}
      const f=[];for(let r=0;r<tube;r++)for(let c=0;c<cols;c++){const r2=(r+1)%tube,c2=(c+1)%cols;f.push({i:[r*cols+c,r*cols+c2,r2*cols+c2,r2*cols+c]});}return {v,f};}
    case 'profile':return prism(s.outline,s.depth);
  }
  throw P('hình gốc chưa hỗ trợ: '+s.shape);
}
function sweepMesh(path,section,closed,segPer=6,taper=1){
  // đường cong Catmull-Rom qua các điểm, khung trượt song song để ống không bị xoắn
  const pts=[],n=path.length,get=k=>closed?path[(k+n)%n]:path[Math.max(0,Math.min(n-1,k))];
  const last=closed?n:n-1;
  for(let k=0;k<last;k++)for(let s=0;s<segPer;s++){const t=s/segPer,p0=get(k-1),p1=get(k),p2=get(k+1),p3=get(k+2),t2=t*t,t3=t2*t;
    pts.push([0,1,2].map(j=>.5*(2*p1[j]+(-p0[j]+p2[j])*t+(2*p0[j]-5*p1[j]+4*p2[j]-p3[j])*t2+(-p0[j]+3*p1[j]-3*p2[j]+p3[j])*t3)));}
  if(!closed)pts.push(path[n-1]);
  const T=pts.map((p,k)=>unit(sub(pts[Math.min(pts.length-1,k+1)],pts[Math.max(0,k-1)])));if(closed){T[0]=unit(sub(pts[1],pts.at(-1)));T[T.length-1]=unit(sub(pts[0],pts.at(-2)));}
  let N=Math.abs(T[0][1])<.9?unit(cross(T[0],[0,1,0])):unit(cross(T[0],[1,0,0]));const Ns=[N];
  for(let k=1;k<pts.length;k++){const b=cross(T[k-1],T[k]);if(len(b)>1e-9){const ax=unit(b),ang=Math.acos(Math.max(-1,Math.min(1,dot(T[k-1],T[k]))));N=rotAxis(N,ax,ang);}Ns.push(N);}
  const v=[],cols=section.length;
  pts.forEach((p,k)=>{const B=cross(T[k],Ns[k]),sc=1+(taper-1)*(k/(pts.length-1));for(const [x,y] of section)v.push(add(p,add(mul(Ns[k],x*sc),mul(B,y*sc))));});
  const rows=pts.length,f=[];for(let r=0;r<(closed?rows:rows-1);r++){const r2=(r+1)%rows;for(let c=0;c<cols;c++){const c2=(c+1)%cols;f.push({i:[r*cols+c,r*cols+c2,r2*cols+c2,r2*cols+c]});}}
  if(!closed){f.push({i:[...Array(cols).keys()].reverse()});f.push({i:[...Array(cols).keys()].map(c=>(rows-1)*cols+c)});}
  return {v,f};
}
function rotAxis(v,ax,a){const c=Math.cos(a),s=Math.sin(a),d=dot(ax,v),cr=cross(ax,v);return [v[0]*c+cr[0]*s+ax[0]*d*(1-c),v[1]*c+cr[1]*s+ax[1]*d*(1-c),v[2]*c+cr[2]*s+ax[2]*d*(1-c)];}

// ---- thao tác lưới
function extrude(M,faces,dist,scale=1){
  const sel=new Set(faces),E=edgeMap(M),map=new Map(),nrm=[0,0,0];
  for(const fi of sel){const n=faceNormal(M,M.f[fi]);nrm[0]+=n[0];nrm[1]+=n[1];nrm[2]+=n[2];}
  const dir=unit(nrm),vs=new Set();for(const fi of sel)for(const i of M.f[fi].i)vs.add(i);
  const vn=new Map();for(const fi of sel){const n=faceNormal(M,M.f[fi]);for(const i of M.f[fi].i){const a=vn.get(i)||[0,0,0];vn.set(i,add(a,n));}}
  const c=bbox(M,vs),mid=mul(add(c.lo,c.hi),.5),region=sel.size>1&&len(nrm)/sel.size>.9;
  for(const i of vs){const d=region?dir:unit(vn.get(i));let p=add(M.v[i],mul(d,dist));if(scale!==1){const q=add(mid,mul(d,dist));p=add(q,mul(sub(p,q),scale));}map.set(i,M.v.length);M.v.push(p);}
  const sides=[];
  for(const fi of sel){const f=M.f[fi];f.i.forEach((a,k)=>{const b=f.i[(k+1)%f.i.length],adj=E.get(edgeKey(a,b));if(adj.filter(x=>sel.has(x)).length===1){sides.push(M.f.length);M.f.push({i:[a,b,map.get(b),map.get(a)],m:f.m});}});f.i=f.i.map(i=>map.get(i));}
  return {top:[...sel],sides};
}
function inset(M,faces,amount,depth=0){
  const inner=[],ring=[];
  for(const fi of faces){const f=M.f[fi],c=faceCenter(M,f),n=faceNormal(M,f),ids=f.i.map(i=>{const p=M.v[i],d=len(sub(c,p)),t=Math.min(.95,amount/(d||1));M.v.push(add(lerp(p,c,t),mul(n,depth)));return M.v.length-1;});
    f.i.forEach((a,k)=>{const k2=(k+1)%f.i.length;ring.push(M.f.length);M.f.push({i:[a,f.i[k2],ids[k2],ids[k]],m:f.m});});f.i=ids;inner.push(fi);}
  return {top:inner,sides:ring};
}
function chamfer(M,width){
  // vát mọi cạnh: mỗi mặt co vào trong mặt phẳng của nó, cạnh cũ thành dải vát, đỉnh cũ thành mặt góc
  const E=edgeMap(M);for(const [k,a] of E)if(a.length!==2)throw Error('vật chưa kín (cạnh '+k+' chỉ thuộc '+a.length+' mặt); vát cạnh cần vật kín, thêm bước đóng mặt hoặc dùng inset');
  const v=[],corner=new Map(),faces=[];
  M.f.forEach((f,fi)=>{const n=f.i.length,ids=f.i.map((i,k)=>{const p=M.v[i],a=M.v[f.i[(k+n-1)%n]],b=M.v[f.i[(k+1)%n]],da=unit(sub(a,p)),db=unit(sub(b,p)),s=Math.sin(Math.acos(Math.max(-1,Math.min(1,dot(da,db)))))||1;
    v.push(add(p,mul(add(da,db),width/s)));corner.set(fi+':'+i,v.length-1);return v.length-1;});faces.push({i:ids,m:f.m});});
  for(const [key,[f1,f2]] of E){const [a,b]=key.split(',').map(Number),F1=M.f[f1],k=F1.i.indexOf(a),fw=F1.i[(k+1)%F1.i.length]===b;
    const [p,q]=fw?[a,b]:[b,a];faces.push({i:[corner.get(f1+':'+q),corner.get(f1+':'+p),corner.get(f2+':'+p),corner.get(f2+':'+q)],m:F1.m});}
  const around=new Map();M.f.forEach((f,fi)=>f.i.forEach((i,k)=>{if(!around.has(i))around.set(i,[]);around.get(i).push({fi,prev:f.i[(k+f.i.length-1)%f.i.length],next:f.i[(k+1)%f.i.length]});}));
  for(const [i,list] of around){if(list.length<3)continue;const ord=[list[0]];while(ord.length<list.length){const cur=ord.at(-1),nx=list.find(x=>x.next===cur.prev&&!ord.includes(x));if(!nx)break;ord.push(nx);}
    if(ord.length===list.length)faces.push({i:ord.map(x=>corner.get(x.fi+':'+i)),m:M.f[list[0].fi].m});}
  return {v,f:faces};
}
function catmull(M,smooth){
  const E=edgeMap(M),fp=M.f.map(f=>faceCenter(M,f)),ep=new Map(),v=M.v.map(p=>[...p]);
  for(const [k,fs] of E){const [a,b]=k.split(',').map(Number),m=lerp(M.v[a],M.v[b],.5);ep.set(k,smooth&&fs.length===2?mul(add(add(M.v[a],M.v[b]),add(fp[fs[0]],fp[fs[1]])),.25):m);}
  if(smooth){const vf=M.v.map(()=>[]),ve=M.v.map(()=>[]);M.f.forEach((f,fi)=>f.i.forEach(i=>vf[i].push(fi)));for(const [k,fs] of E){const [a,b]=k.split(',').map(Number);ve[a].push([k,fs.length]);ve[b].push([k,fs.length]);}
    M.v.forEach((p,i)=>{const border=ve[i].filter(([,c])=>c===1);if(border.length){const s=border.reduce((acc,[k])=>{const [a,b]=k.split(',').map(Number);return add(acc,lerp(M.v[a],M.v[b],.5));},[0,0,0]);v[i]=border.length===2?add(mul(p,.5),mul(s,.25)):p;return;}
      const n=vf[i].length;if(n<3)return;const F=mul(vf[i].reduce((a,fi)=>add(a,fp[fi]),[0,0,0]),1/n),R=mul(ve[i].reduce((a,[k])=>{const [x,y]=k.split(',').map(Number);return add(a,lerp(M.v[x],M.v[y],.5));},[0,0,0]),1/ve[i].length);
      v[i]=mul(add(add(F,mul(R,2)),mul(p,n-3)),1/n);});}
  const eid=new Map(),fid=[];for(const [k,p] of ep){eid.set(k,v.length);v.push(p);}fp.forEach(p=>{fid.push(v.length);v.push(p);});
  const f=[];M.f.forEach((F,fi)=>F.i.forEach((a,k)=>{const b=F.i[(k+1)%F.i.length],z=F.i[(k+F.i.length-1)%F.i.length];f.push({i:[a,eid.get(edgeKey(a,b)),fid[fi],eid.get(edgeKey(z,a))],m:F.m});}));
  return {v,f};
}
function planeCut(M,axis,at){
  const ax=AX[axis];let made=0;const cache=new Map();
  const point=(a,b)=>{const k=edgeKey(a,b);if(cache.has(k))return cache.get(k);const t=(at-M.v[a][ax])/(M.v[b][ax]-M.v[a][ax]);M.v.push(lerp(M.v[a],M.v[b],t));cache.set(k,M.v.length-1);return M.v.length-1;};
  const out=[];
  for(const f of M.f){const s=f.i.map(i=>M.v[i][ax]-at),cross=[];f.i.forEach((a,k)=>{const k2=(k+1)%f.i.length;if((s[k]<-1e-7&&s[k2]>1e-7)||(s[k]>1e-7&&s[k2]<-1e-7))cross.push(k);});
    if(cross.length!==2){out.push(f);continue;}
    const A=[],B=[];let side=A;f.i.forEach((a,k)=>{side.push(a);if(cross.includes(k)){const p=point(a,f.i[(k+1)%f.i.length]);side.push(p);side=side===A?B:A;side.push(p);}});
    out.push({i:A,m:f.m},{i:B,m:f.m});made++;}
  M.f=out;return made;
}
function solidify(M,t){
  const vn=M.v.map(()=>[0,0,0]);for(const f of M.f){const n=faceNormal(M,f);for(const i of f.i)vn[i]=add(vn[i],n);}
  const n0=M.v.length;for(let i=0;i<n0;i++)M.v.push(sub(M.v[i],mul(unit(vn[i]),t)));
  const E=edgeMap(M),inner=M.f.map(f=>({i:f.i.map(i=>i+n0).reverse(),m:f.m}));
  for(const f of M.f)f.i.forEach((a,k)=>{const b=f.i[(k+1)%f.i.length];if(E.get(edgeKey(a,b)).length===1)inner.push({i:[b,a,a+n0,b+n0],m:f.m});});
  M.f.push(...inner);
}
// ---- cộng trừ khối (cây BSP trên tam giác)
const EPS=1e-5;
function plOf(a,b,c){const n=unit(cross(sub(b,a),sub(c,a)));return {n,w:dot(n,a)};}
function splitPoly(pl,poly,cf,cb,fr,bk){const C=0,F=1,B=2,S=3;let t=0;const ty=poly.v.map(v=>{const d=dot(pl.n,v)-pl.w,x=d<-EPS?B:d>EPS?F:C;t|=x;return x;});
  if(t===C)(dot(pl.n,poly.pl.n)>0?cf:cb).push(poly);else if(t===F)fr.push(poly);else if(t===B)bk.push(poly);
  else{const f=[],b=[];for(let i=0;i<poly.v.length;i++){const j=(i+1)%poly.v.length,ti=ty[i],tj=ty[j],vi=poly.v[i],vj=poly.v[j];if(ti!==B)f.push(vi);if(ti!==F)b.push(vi);
    if((ti|tj)===S){const k=(pl.w-dot(pl.n,vi))/dot(pl.n,sub(vj,vi)),v=lerp(vi,vj,k);f.push(v);b.push([...v]);}}
    if(f.length>=3)fr.push({v:f,pl:poly.pl,m:poly.m});if(b.length>=3)bk.push({v:b,pl:poly.pl,m:poly.m});}}
class Node{constructor(p){this.pl=null;this.f=null;this.b=null;this.p=[];if(p)this.build(p);}
  invert(){for(const p of this.p){p.v.reverse();p.pl={n:mul(p.pl.n,-1),w:-p.pl.w};}this.pl={n:mul(this.pl.n,-1),w:-this.pl.w};if(this.f)this.f.invert();if(this.b)this.b.invert();[this.f,this.b]=[this.b,this.f];}
  clip(ps){if(!this.pl)return ps.slice();let f=[],b=[];for(const p of ps)splitPoly(this.pl,p,f,b,f,b);if(this.f)f=this.f.clip(f);b=this.b?this.b.clip(b):[];return f.concat(b);}
  clipTo(n){this.p=n.clip(this.p);if(this.f)this.f.clipTo(n);if(this.b)this.b.clipTo(n);}
  all(){let a=this.p.slice();if(this.f)a=a.concat(this.f.all());if(this.b)a=a.concat(this.b.all());return a;}
  build(ps){if(!ps.length)return;if(!this.pl)this.pl=ps[0].pl;const f=[],b=[];for(const p of ps)splitPoly(this.pl,p,this.p,this.p,f,b);
    if(f.length){if(!this.f)this.f=new Node();this.f.build(f);}if(b.length){if(!this.b)this.b=new Node();this.b.build(b);}}}
function toPolys(M){const out=[];for(const f of M.f){const tris=triangulate(M,f);for(const t of tris){const v=t.map(i=>[...M.v[i]]);const pl=plOf(...v);if(len(pl.n)>.5)out.push({v,pl,m:f.m});}}return out;}
function csg(A,B,mode){const a=new Node(toPolys(A)),b=new Node(toPolys(B));
  if(mode==='union'){a.clipTo(b);b.clipTo(a);b.invert();b.clipTo(a);b.invert();a.build(b.all());}
  else if(mode==='subtract'){a.invert();a.clipTo(b);b.clipTo(a);b.invert();b.clipTo(a);b.invert();a.build(b.all());a.invert();}
  else{a.invert();b.clipTo(a);b.invert();a.clipTo(b);b.clipTo(a);a.build(b.all());a.invert();}
  const v=[],f=[];for(const p of a.all()){const i0=v.length;v.push(...p.v);f.push({i:p.v.map((_,k)=>i0+k),m:p.m});}return weld({v,f},1e-5);}
// ---- chia tam giác (cắt tai) theo mặt phẳng của mặt
function triangulate(M,f){
  const n=f.i.length;if(n===3)return [f.i];
  const N=faceNormal(M,f),ax=Math.abs(N[0])>Math.abs(N[1])?(Math.abs(N[0])>Math.abs(N[2])?0:2):(Math.abs(N[1])>Math.abs(N[2])?1:2),u=(ax+1)%3,w=(ax+2)%3,sg=N[ax]>=0?1:-1;
  const P=f.i.map(i=>[M.v[i][u],M.v[i][w]]),idx=[...Array(n).keys()],tris=[],ar=(a,b,c)=>((b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]))*sg;
  let guard=0;while(idx.length>3&&guard++<n*n){let cut=false;for(let k=0;k<idx.length;k++){const a=idx[(k+idx.length-1)%idx.length],b=idx[k],c=idx[(k+1)%idx.length];if(ar(P[a],P[b],P[c])<=1e-12)continue;
    if(idx.some(j=>j!==a&&j!==b&&j!==c&&ar(P[a],P[b],P[j])>=0&&ar(P[b],P[c],P[j])>=0&&ar(P[c],P[a],P[j])>=0))continue;tris.push([f.i[a],f.i[b],f.i[c]]);idx.splice(k,1);cut=true;break;}if(!cut)break;}
  if(idx.length===3)tris.push(idx.map(k=>f.i[k]));else for(let k=1;k<idx.length-1;k++)tris.push([f.i[idx[0]],f.i[idx[k]],f.i[idx[k+1]]]);
  return tris;
}
// ---- chạy chuỗi bước
const OPS=['base','revolve','sweep','select','extrude','inset','move','scale','rotate','bevel','subdivide','cut','boolean','mirror','array','solidify','remove','material','join','merge','shade'];
const pickVec=(v,n,lo,hi)=>Array.isArray(v)&&v.length===n&&v.every(x=>num(x,lo,hi));
function run(model,{materials=null}={}){
  if(!model||typeof model!=='object'||!Array.isArray(model.steps))throw new StepError(-1,'',"cần {steps:[...]}: danh sách bước dựng");
  const steps=model.steps;if(!steps.length||steps.length>MAX_STEPS)throw new StepError(-1,'','cần 1–'+MAX_STEPS+' bước');
  const parts=new Map(),sels=new Map(),links=new Map(),shade=new Map(),log=[];
  const link=(a,b)=>{const r=x=>{while(links.get(x)!==x)x=links.get(x);return x;};links.set(r(a),r(b));};
  steps.forEach((s,i)=>{
    const P=msg=>new StepError(i,s?.op,msg);
    if(!s||typeof s!=='object'||!OPS.includes(s.op))throw P('thao tác chưa hỗ trợ; chọn một trong '+OPS.join(', '));
    const part=(k='part')=>{const id=s[k];if(!isId(id))throw P(k+' cần tên bộ phận');if(!parts.has(id))throw P(`chưa có bộ phận «${id}»: thiếu bước base/revolve/sweep tạo nó trước bước này`);return parts.get(id);};
    const fresh=(k='id')=>{const id=s[k];if(!isId(id))throw P(k+' cần tên mới (chữ thường, số, gạch dưới)');if(parts.has(id))throw P(`tên «${id}» đã dùng`);links.set(id,id);return id;};
    const sel=()=>{if(s.sel!==undefined){if(!sels.has(s.sel))throw P(`chưa có vùng chọn «${s.sel}»: thiếu bước select trước bước này`);const q=sels.get(s.sel);if(!parts.has(q.part))throw P('vùng chọn trỏ tới bộ phận đã mất');return {M:parts.get(q.part),name:q.part,faces:q.faces.filter(fi=>fi<parts.get(q.part).f.length),verts:q.verts};}
      const M=part();return {M,name:s.part,faces:M.f.map((_,k)=>k)};};
    const verts=(M,faces)=>{const vs=new Set();for(const fi of faces)for(const v of M.f[fi].i)vs.add(v);return vs;};
    const pivotOf=(M,vs)=>{if(Array.isArray(s.pivot)){if(!pickVec(s.pivot,3,-100,100))throw P('pivot cần [x,y,z]');return s.pivot;}const b=bbox(M,vs);return mul(add(b.lo,b.hi),.5);};
    const setMat=(M)=>{if(s.mat!==undefined){if(materials&&!materials.has(s.mat))throw P(`vật liệu «${s.mat}» chưa khai báo trong materials của cảnh`);for(const f of M.f)f.m=s.mat;}};
    switch(s.op){
      case 'base':{const id=fresh();const sh=s.shape;
        if(sh==='box'&&!pickVec(s.size,3,.002,80))throw P('box cần size [rộng, cao, sâu] (m)');
        if(sh==='plane'&&!pickVec(s.size,2,.002,80))throw P('plane cần size [rộng, sâu]');
        if(['cylinder','cone'].includes(sh)&&!(num(s.r,.001,40)&&num(s.h,.001,80)&&(s.r2===undefined||num(s.r2,0,40))))throw P(sh+' cần r (bán kính) và h (chiều cao), cone thêm r2 tùy chọn');
        if(sh==='sphere'&&!num(s.r,.001,40))throw P('sphere cần r');
        if(sh==='torus'&&!(num(s.R,.002,40)&&num(s.r,.001,20)&&s.r<s.R))throw P('torus cần R (vòng lớn) > r (ống)');
        if(sh==='profile'&&!(Array.isArray(s.outline)&&s.outline.length>=3&&s.outline.length<=64&&s.outline.every(p=>pickVec(p,2,-60,60))&&num(s.depth,.001,60)))throw P('profile cần outline 3–64 điểm [x,y] và depth');
        if(s.segments!==undefined&&!(Number.isInteger(s.segments)&&s.segments>=3&&s.segments<=96))throw P('segments 3–96');
        if(!['box','plane','cylinder','cone','sphere','torus','profile'].includes(sh))throw P('shape chọn box, plane, cylinder, cone, sphere, torus, profile');
        const M=base(s,P);parts.set(id,M);setMat(M);if(s.at!==undefined){if(!pickVec(s.at,3,-100,100))throw P('at cần [x,y,z]');M.v=M.v.map(p=>add(p,s.at));}break;}
      case 'revolve':{const id=fresh();if(!(Array.isArray(s.profile)&&s.profile.length>=2&&s.profile.length<=64&&s.profile.every(p=>pickVec(p,2,-60,60)&&p[0]>=0)))throw P('profile cần 2–64 điểm [bán kính ≥ 0, độ cao]');
        if(s.angle!==undefined&&!num(s.angle,10,360))throw P('angle 10–360 độ');const M=lathe(s.profile,s.segments??32,s.angle??360);parts.set(id,M);setMat(M);if(Array.isArray(s.at))M.v=M.v.map(p=>add(p,s.at));break;}
      case 'sweep':{const id=fresh();if(!(Array.isArray(s.path)&&s.path.length>=2&&s.path.length<=64&&s.path.every(p=>pickVec(p,3,-100,100))))throw P('path cần 2–64 điểm [x,y,z]');
        let sec=s.section;if(sec===undefined){if(!num(s.radius,.001,10))throw P('cần radius (ống tròn) hoặc section (tiết diện [x,y])');const k=s.sides??10;sec=Array.from({length:k},(_,j)=>[s.radius*Math.cos(j/k*Math.PI*2),s.radius*Math.sin(j/k*Math.PI*2)]);}
        else if(!(Array.isArray(sec)&&sec.length>=3&&sec.length<=48&&sec.every(p=>pickVec(p,2,-10,10))))throw P('section cần 3–48 điểm [x,y]');
        if(s.taper!==undefined&&!num(s.taper,0,4))throw P('taper 0–4');const M=sweepMesh(s.path,sec,!!s.closed,6,s.taper??1);parts.set(id,M);setMat(M);break;}
      case 'select':{if(!isId(s.id))throw P('cần id cho vùng chọn');const M=part();let faces=M.f.map((_,k)=>k);
        if(Array.isArray(s.faces)){if(!s.faces.every(k=>Number.isInteger(k)&&k>=0&&k<M.f.length))throw P('chỉ số mặt ngoài phạm vi (bộ phận có '+M.f.length+' mặt)');faces=[...s.faces];}
        else if(typeof s.faces==='string'&&s.faces!=='all'){const d=DIR[s.faces];if(!d)throw P('faces chọn all, top, bottom, front, back, left, right hoặc danh sách chỉ số');faces=faces.filter(k=>dot(faceNormal(M,M.f[k]),d)>(s.tol??.7));
          if(s.extreme!==false&&faces.length){const ax=d.findIndex(x=>x!==0),sg=d[ax],best=Math.max(...faces.map(k=>sg*faceCenter(M,M.f[k])[ax]));faces=faces.filter(k=>sg*faceCenter(M,M.f[k])[ax]>=best-(s.depth??.02));}}
        if(s.within){const w=s.within;if(!(pickVec(w.min,3,-100,100)&&pickVec(w.max,3,-100,100)))throw P('within cần {min:[x,y,z],max:[x,y,z]}');faces=faces.filter(k=>{const c=faceCenter(M,M.f[k]);return c.every((x,j)=>x>=w.min[j]&&x<=w.max[j]);});}
        if(Array.isArray(s.verts)){if(!s.verts.length||!s.verts.every(k=>Number.isInteger(k)&&k>=0&&k<M.v.length))throw P('chỉ số đỉnh ngoài phạm vi (bộ phận có '+M.v.length+' đỉnh)');
          const vs=new Set(s.verts);sels.set(s.id,{part:s.part,faces:M.f.map((_,k)=>k).filter(k=>M.f[k].i.every(i=>vs.has(i))),verts:[...vs]});break;}
        if(!faces.length)throw P(`vùng chọn «${s.id}» không trúng mặt nào của «${s.part}»; đổi faces/within cho khớp hình`);
        sels.set(s.id,{part:s.part,faces});break;}
      case 'extrude':case 'inset':{const {M,faces}=sel();if(!faces.length)throw P('vùng chọn chỉ có đỉnh/cạnh, chưa trọn mặt nào; chọn mặt để làm bước này');if(s.op==='extrude'){if(!num(s.distance,-40,40)||s.distance===0)throw P('distance (m) khác 0');if(s.scale!==undefined&&!num(s.scale,.01,20))throw P('scale .01–20');
          const r=extrude(M,faces,s.distance,s.scale??1);if(s.sel)sels.set(s.sel,{part:sels.get(s.sel).part,faces:r.top});if(s.as)sels.set(s.as,{part:sels.get(s.sel)?.part??s.part,faces:r.top});if(s.sides)sels.set(s.sides,{part:sels.get(s.sel)?.part??s.part,faces:r.sides});}
        else{if(!num(s.amount,.0005,20))throw P('amount (m) > 0');const r=inset(M,faces,s.amount,s.depth??0);if(s.as)sels.set(s.as,{part:sels.get(s.sel)?.part??s.part,faces:r.top});if(s.sides)sels.set(s.sides,{part:sels.get(s.sel)?.part??s.part,faces:r.sides});}break;}
      case 'move':case 'scale':case 'rotate':{const q=sel(),M=q.M,vs=q.verts?new Set(q.verts.filter(v=>v<M.v.length)):verts(M,q.faces);
        if(s.op==='move'){if(!pickVec(s.by,3,-100,100))throw P('by cần [dx,dy,dz]');for(const v of vs)M.v[v]=add(M.v[v],s.by);}
        else if(s.op==='scale'){const by=typeof s.by==='number'?[s.by,s.by,s.by]:s.by;if(!pickVec(by,3,0,50))throw P('by cần số hoặc [sx,sy,sz]');const c=pivotOf(M,vs);for(const v of vs)M.v[v]=M.v[v].map((x,j)=>c[j]+(x-c[j])*by[j]);}
        else{if(!['x','y','z'].includes(s.axis)||!num(s.deg,-3600,3600))throw P('rotate cần axis x|y|z và deg');const c=pivotOf(M,vs),ax=[0,0,0];ax[AX[s.axis]]=1;for(const v of vs)M.v[v]=add(c,rotAxis(sub(M.v[v],c),ax,s.deg*Math.PI/180));}
        break;}
      case 'bevel':{const M=part();if(!num(s.width,.0005,5))throw P('width (m) > 0');const b=bbox(M),min=Math.min(...b.hi.map((x,j)=>x-b.lo[j]).filter(x=>x>1e-6));if(s.width>=min/2)throw P(`width ${s.width} quá lớn so với vật (cạnh ngắn nhất ${min.toFixed(3)} m)`);
        try{parts.set(s.part,chamfer(M,s.width));}catch(e){throw P(e.message);}break;}
      case 'subdivide':{const M=part(),lv=s.levels??1;if(!Number.isInteger(lv)||lv<1||lv>3)throw P('levels 1–3');let R=M;for(let k=0;k<lv;k++)R=catmull(R,s.smooth!==false);parts.set(s.part,R);if(s.smooth!==false)shade.set(s.part,60);break;}
      case 'cut':{const M=part();if(!['x','y','z'].includes(s.axis))throw P('axis x|y|z');const at=Array.isArray(s.at)?s.at:null;if(!at&&!(Number.isInteger(s.count)&&s.count>=1&&s.count<=32))throw P('cần at:[toạ độ cắt] hoặc count (số đường cắt đều)');
        const b=bbox(M),ax=AX[s.axis],list=at??Array.from({length:s.count},(_,k)=>b.lo[ax]+(b.hi[ax]-b.lo[ax])*(k+1)/(s.count+1));let made=0;for(const x of list){if(!num(x,-100,100))throw P('at ngoài phạm vi');made+=planeCut(M,s.axis,x);}
        if(!made)throw P('mặt cắt không đi qua vật; at phải nằm trong khoảng '+b.lo[ax].toFixed(2)+'…'+b.hi[ax].toFixed(2));break;}
      case 'boolean':{const A=part('a'),B=part('b');if(!['union','subtract','intersect'].includes(s.mode))throw P('mode union, subtract hoặc intersect');const R=csg(A,B,s.mode);if(!R.f.length)throw P(s.mode+' cho kết quả rỗng: hai khối không giao nhau như dự định');
        const keep=s.id?fresh():s.a;parts.set(keep,R);if(!s.keepB)parts.delete(s.b);link(s.a,s.b);if(keep!==s.a)link(keep,s.a);break;}
      case 'mirror':{const M=part();if(!['x','y','z'].includes(s.axis))throw P('axis x|y|z');const ax=AX[s.axis],o=s.at??0,n0=M.v.length;for(let k=0;k<n0;k++){const p=[...M.v[k]];p[ax]=2*o-p[ax];M.v.push(p);}const nf=M.f.length;for(let k=0;k<nf;k++)M.f.push({i:M.f[k].i.map(i=>i+n0).reverse(),m:M.f[k].m});weld(M,1e-5);break;}
      case 'array':{const M=part();if(!(Number.isInteger(s.count)&&s.count>=2&&s.count<=64))throw P('count 2–64');if(s.offset!==undefined&&!pickVec(s.offset,3,-50,50))throw P('offset [dx,dy,dz]');
        const n0=M.v.length,f0=M.f.slice(),off=s.offset??[0,0,0],rot=s.deg??0,ax=[0,0,0];ax[AX[s.axis??'y']]=1;
        for(let c=1;c<s.count;c++){const b=M.v.length;for(let k=0;k<n0;k++){let p=M.v[k];if(rot)p=rotAxis(p,ax,rot*c*Math.PI/180);M.v.push(add(p,mul(off,c)));}for(const f of f0)M.f.push({i:f.i.map(i=>i+b),m:f.m});}break;}
      case 'solidify':{const M=part();if(!num(s.thickness,.0005,5))throw P('thickness (m) > 0');solidify(M,s.thickness);break;}
      case 'remove':{const {M,faces}=sel();if(!faces.length)throw P('vùng chọn chỉ có đỉnh/cạnh, chưa trọn mặt nào; chọn mặt để làm bước này');const kill=new Set(faces);M.f=M.f.filter((_,k)=>!kill.has(k));if(!M.f.length)throw P('xoá hết mặt của bộ phận');compact(M);for(const [k,q] of [...sels])if(q.part===sels.get(s.sel)?.part)sels.delete(k);break;}
      case 'material':{if(!(typeof s.mat==='string'&&s.mat))throw P('mat cần tên vật liệu');if(materials&&!materials.has(s.mat))throw P(`vật liệu «${s.mat}» chưa khai báo`);const {M,faces}=sel();if(!faces.length)throw P('vùng chọn chưa có mặt nào để sơn');for(const fi of faces)M.f[fi].m=s.mat;break;}
      case 'join':{const A=part(),B=part('to');const anchor=(M,k)=>{const b=bbox(M);const c=mul(add(b.lo,b.hi),.5);if(Array.isArray(k))return k;const d=DIR[k??'center'];if(k&&!d&&k!=='center')throw P('điểm nối chọn top, bottom, left, right, front, back, center hoặc [x,y,z]');if(d){const ax=d.findIndex(x=>x!==0);c[ax]=d[ax]>0?b.hi[ax]:b.lo[ax];}return c;};
        const from=anchor(A,s.from??'bottom'),to=anchor(B,s.at??'top'),off=s.offset??[0,0,0];if(!pickVec(off,3,-50,50))throw P('offset [dx,dy,dz]');const d=add(sub(to,from),off);A.v=A.v.map(p=>add(p,d));link(s.part,s.to);log.push(`${s.part} nối vào ${s.to}`);break;}
      case 'merge':{if(!(Array.isArray(s.parts)&&s.parts.length>=2))throw P('parts cần ít nhất 2 bộ phận');const id=fresh();const R={v:[],f:[]};for(const p of s.parts){if(!parts.has(p))throw P(`chưa có bộ phận «${p}»`);const M=parts.get(p),b=R.v.length;R.v.push(...M.v);R.f.push(...M.f.map(f=>({i:f.i.map(x=>x+b),m:f.m})));parts.delete(p);link(id,p);}parts.set(id,R);break;}
      case 'shade':{part();if(!num(s.angle??30,0,180))throw P('angle 0–180');shade.set(s.part,s.smooth===false?0:s.angle??30);break;}
    }
    let faces=0;for(const M of parts.values())faces+=M.f.length;if(faces>MAX_FACES)throw P('vượt '+MAX_FACES+' mặt; giảm segments hoặc số lần chia mịn');
  });
  // soát cuối: mọi mặt có vật liệu, mọi bộ phận nối vào vật chính
  const P=msg=>new StepError(steps.length-1,'kết thúc',msg);
  if(!parts.size)throw P('không còn bộ phận nào');
  for(const [id,M] of parts){const bare=M.f.filter(f=>!f.m).length;if(bare)throw P(`${bare} mặt của «${id}» chưa có vật liệu: thiếu bước material (hoặc mat trong bước tạo)`);
    const b=bbox(M),ext=b.hi.map((x,j)=>x-b.lo[j]);if(Math.max(...ext)<.004)throw P(`«${id}» bị dẹt thành điểm`);if(Math.max(...ext)>120)throw P(`«${id}» lớn quá 120 m`);}
  const root=x=>{while(links.get(x)!==x)x=links.get(x);return x;},groups=new Set([...parts.keys()].map(root));
  if(groups.size>1){const names=[...parts.keys()];const main=root(names[0]);const loose=names.filter(n=>root(n)!==main);throw P(`bộ phận ${loose.map(x=>'«'+x+'»').join(', ')} đứng rời: thiếu bước join (nối vào bộ phận khác) hoặc merge`);}
  return {parts,shade,log};
}
// xuất tam giác theo vật liệu, pháp tuyến mượt theo góc (auto smooth)
function toBuffers(result){
  const out=[];
  for(const [id,M] of result.parts){
    const ang=result.shade.get(id)??32,cos=Math.cos(ang*Math.PI/180),fn=M.f.map(f=>faceNormal(M,f)),vf=M.v.map(()=>[]);M.f.forEach((f,fi)=>f.i.forEach(i=>vf[i].push(fi)));
    const byMat=new Map();
    M.f.forEach((f,fi)=>{const tris=triangulate(M,f);if(!byMat.has(f.m))byMat.set(f.m,{pos:[],nrm:[],uv:[],face:[]});const B=byMat.get(f.m);
      // toạ độ vân (mét) chiếu phẳng theo trục chính của mặt: vân gỗ/đá chạy đúng cỡ, không bị một màu
      const q=fn[fi].map(Math.abs),ax=q[0]>=q[1]&&q[0]>=q[2]?0:q[1]>=q[2]?1:2,u=ax===0?2:0,w=ax===1?2:1;
      for(const t of tris){B.face.push(fi);}for(const t of tris)for(const i of t){let n=[0,0,0];for(const g of vf[i])if(dot(fn[g],fn[fi])>=cos)n=add(n,fn[g]);n=unit(len(n)?n:fn[fi]);B.pos.push(...M.v[i]);B.nrm.push(...n);B.uv.push(M.v[i][u],M.v[i][w]);}});
    for(const [mat,B] of byMat)out.push({part:id,mat,positions:new Float32Array(B.pos),normals:new Float32Array(B.nrm),uvs:new Float32Array(B.uv),faceOf:B.face});
  }
  return out;
}
function bounds(result){const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];for(const M of result.parts.values()){const b=bbox(M);for(let k=0;k<3;k++){lo[k]=Math.min(lo[k],b.lo[k]);hi[k]=Math.max(hi[k],b.hi[k]);}}return {lo,hi};}
// Tạo hình cũ (bản vẽ bộ phận) đổi sang chuỗi bước để hai bộ công cụ thành một
function fromShapeParts(list,matOf=m=>m){
  const steps=[];list.forEach((p,k)=>{const id='p'+k,mat=matOf(p.mat??p.material);const at=p.at??[0,0,0];
    if(p.kind==='box')steps.push({op:'base',id,shape:'box',size:[p.w,p.h,p.d],mat});
    else if(p.kind==='cylinder')steps.push({op:'base',id,shape:'cylinder',r:p.r,h:p.h,mat});
    else if(p.kind==='cone')steps.push({op:'base',id,shape:'cone',r:p.r,h:p.h,mat});
    else if(p.kind==='sphere')steps.push({op:'base',id,shape:'sphere',r:p.r,mat});
    else if(p.kind==='torus')steps.push({op:'base',id,shape:'torus',R:p.R,r:p.r,mat});
    else if(p.kind==='lathe')steps.push({op:'revolve',id,profile:p.profile,mat});
    else if(p.kind==='tube')steps.push({op:'sweep',id,path:p.path,radius:p.r,mat});
    else if(p.kind==='extrude')steps.push({op:'base',id,shape:'profile',outline:p.outline,depth:p.depth,mat});
    else if(p.kind==='plane')steps.push({op:'base',id,shape:'plane',size:[p.w,p.d],mat});
    else return;
    if(p.rot)['x','y','z'].forEach((a,j)=>{if(p.rot[j])steps.push({op:'rotate',part:id,axis:a,deg:p.rot[j],pivot:[0,0,0]});});
    steps.push({op:'move',part:id,by:at});if(k)steps.push({op:'merge',id:'m'+k,parts:[k===1?'p0':'m'+(k-1),id]});});
  return {steps};
}
const API={run,toBuffers,bounds,fromShapeParts,OPS,StepError,faceNormal,faceCenter,triangulate};
if(typeof module==='object'&&module.exports)module.exports=API;else globalThis.Live3DMeshKit=Object.freeze(API);
})();
