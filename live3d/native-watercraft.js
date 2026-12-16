import * as T from 'three';
function mount(g,geo,mat,x=0,y=0,z=0){const m=new T.Mesh(geo,mat);m.position.set(x,y,z);m.castShadow=m.receiveShadow=true;g.add(m);return m;}
export function scenicWatercraft(o,base) {
  const [w,h,l]=o.size,g=new T.Group(), wood=base.clone(), edge=new T.MeshStandardMaterial({color:0x563c2d,roughness:.86,side:T.DoubleSide}), ropes=new T.MeshStandardMaterial({color:0x9b8768,roughness:.93});
  wood.side=T.DoubleSide;
  if(o.style==='raft'){
    for(let i=0;i<10;i++){
      const log=mount(g,new T.CylinderGeometry(w/23,w/22,l*(.94+(i*13%11)/125),12),i%3?wood:edge,-w*.44+i*w*.098,h*.15,0);
      log.rotation.x=Math.PI/2;
    }
    for(const q of [-.37,-.18,.2,.37]){
      mount(g,new T.BoxGeometry(w*.98,h*.23,l*.035),edge,0,h*.35,l*q);
      for(let i=0;i<10;i++){
        const r=mount(g,new T.TorusGeometry(w*.053,w*.008,6,12),ropes,-w*.44+i*w*.098,h*.18,l*q);
        r.rotation.z=(i%2?.2:-.25);
      }
    }
    return g;
  }
  // Lofted silhouette for a rendered object, not a functional vessel design.
  const verts=[],idx=[], uv=[], rings=44,N=8,tier=o.style==='cargo'?.91:.64;
  const shell=(f,j)=>{
    const a=Math.PI*j/N,section=Math.max(.018,Math.sin(Math.PI*f))**(o.style==='cargo'?.49:.72);
    const end=Math.abs(f*2-1);
    return new T.Vector3(Math.cos(a)*w*.5*section,(-Math.sin(a)*tier*(.48+.52*section)+end**3*.3)*h,(f-.5)*l);
  };
  for(let j=0;j<=rings;j++)for(let k=0;k<=N;k++){
    verts.push(...shell(j/rings,k).toArray());uv.push(j/rings*4,k/N);
    if(j===rings||k===N)continue;
    const a=j*(N+1)+k,b=a+(N+1);idx.push(a,b,a+1,a+1,b,b+1);
  }
  const hull=new T.BufferGeometry();hull.setAttribute('position',new T.Float32BufferAttribute(verts,3));hull.setAttribute('uv',new T.Float32BufferAttribute(uv,2));hull.setIndex(idx);hull.computeVertexNormals();
  mount(g,hull,wood);
  for(const j of [0,N]) {
    const p=Array.from({length:18},(_,i)=>shell(i/17,j).add(new T.Vector3(0,h*.016,0)));
    mount(g,new T.TubeGeometry(new T.CatmullRomCurve3(p),40,w*.018,7,false),edge);
  }
  if(o.style==='cargo'){
    mount(g,new T.BoxGeometry(w*.64,h*.30,l*.58),edge,0,-h*.16,-l*.018);
    mount(g,new T.BoxGeometry(w*.52,h*.57,l*.19),wood,0,h*.096,-l*.21);
    mount(g,new T.BoxGeometry(w*.57,h*.07,l*.23),edge,0,h*.40,-l*.21);
    const panel=new T.MeshStandardMaterial({color:0x496364,roughness:.27});
    for(const x of [-.17,0,.17])mount(g,new T.BoxGeometry(w*.10,h*.15,.05),panel,w*x,h*.24,-l*.11);
  }else {
    const basePts=[];
    for(let i=0;i<=32;i++){
      const f=.025+i*.95/32;
      basePts.push(new T.Vector2(Math.max(0,Math.sin(Math.PI*f))**.72*w*.40,(.5-f)*l));
    }
    const sh=new T.Shape([...basePts,...basePts.slice().reverse().map(x=>new T.Vector2(-x.x,x.y))]);
    const floor=mount(g,new T.ShapeGeometry(sh),edge,0,-h*.38,0);floor.rotation.x=-Math.PI/2;
    for (const z of [-.23,0,.22])mount(g,new T.BoxGeometry(w*(z===0?.9:.68),h*.085,l*.075),wood,0,-h*.1,z*l);
  }
  return g;
}
