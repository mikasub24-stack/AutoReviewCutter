'use strict';

// Set dressing for two identified shots. Does not touch narration, timing,
// blocking, event data, cameras, or the saved project.
const title = 'Ariobarzanes Walled the Pass and Stopped Alexander';
const material = (finish,color) => ({finish,color});
function editScene(stage, kind) {
  if (!stage?.layout?.nodes) return stage;
  const from = kind === 'gate'
    ? stage.layout.nodes.find(o=>o.id==='city_wall' && o.kind==='wall')
    : stage.layout.nodes.find(o=>o.id==='command_table' && o.kind==='cabinet');
  if (!from || !Array.isArray(from.at) || !Array.isArray(from.size)) return stage;
  const objects = [...(stage.objects || [])];
  if(objects.some(o=>o.id?.startsWith('pp_set_')))return stage;
  const materials = {...stage.materials};
  const [cx,cy,cz] = from.at,yaw=from.yaw||0;
  const C=Math.cos(yaw),S=Math.sin(yaw);
  const pos=([x,y,z])=>[cx+C*x+S*z,cy+y,cz-S*x+C*z];
  const stone = ['#a0988c','#837d73','#92897b','#aaa092'];
  for(let i=0;i<stone.length;i++)materials['pp_stone'+i]=material('stone',stone[i]);
  let k=0;
  const put=(at,mat,geometry,angle=0)=>objects.push({id:'pp_set_'+(++k),at:pos(at),yaw:yaw+angle,mat,...geometry});
  const box=(at,size,mat,angle=0,rounded=true)=>put(at,mat,{kind:'box',size,...(rounded?{edgeRadius:Math.min(.030, ...size.map(x=>x*.20))}:{})},angle);
  const ink=(i)=>'pp_stone'+(i%stone.length);
  if(kind==='gate'){
    const op=from.openings?.find(o=>o.id==='gate'&&o.kind==='arch');
    if(!op)return stage;
    const [w,h,d]=from.size,x=op.x,r=op.width/2,b=op.bottom??0,spring=b+op.height-r;
    const taper=.24, arr=[[-w/2,x-r-taper],[x+r+taper,w/2]];
    const rows=6,pitch=h/rows;
    // Add a staggered face to the existing sized wall. Keep the opening
    // unobstructed and the original sockets intact.
    for(let row=0;row<rows;row++)for(const [left,right] of arr){
      let v=left,seq=0;
      while(v<right-.04 && seq<12) {
        const width=Math.min(right-v,seq===0&&row%2? .78 : 1.64 + .18*Math.sin(seq*2.3+row));
        if(width>.13)box([v+width/2,(row+.5)*pitch,d/2+.035],[width-.036,pitch-.051,.14],ink(seq+row*3));
        v+=width;seq++;
      }
    }
    const ringMat=ink(3);
    for(const side of [-1,1])for(let y=0;y<3;y++){
      const ht=(spring-b)/3;
      box([x+side*(r+taper*.48),b+(y+.5)*ht,d/2+.078],[taper-.018,ht-.028,.19],ink(y+3));
    }
    for(let j=0;j<11;j++){
      const a=Math.PI*j/11+.012,bv=Math.PI*(j+1)/11-.012,outer=r+taper+.07;
      const P=(R,t)=>[R*Math.cos(t),(spring)+R*Math.sin(t)];
      put([x,0,d/2+.016],j===5?ringMat:ink(j+1),
        {kind:'profile',points:[P(r+.015,a),P(outer,a),P(outer,bv),P(r+.015,bv)],depth:.205});
    }
    box([0,h+.075,0],[w+.18,.15,d+.36],ink(2),0,false);
    // Keep the original trim from covering the carved voussoir joints.
    const nodes=stage.layout.nodes.map(o=>o===from?{...o,trim:undefined}:o);
    return objects.length<=100?{...stage,materials,objects,layout:{...stage.layout,nodes}}:stage;
  }
  Object.assign(materials,{
    pp_clay:{...material('matte','#a45c42'),craft:'terracotta'},
    pp_olive:{...material('matte','#6b6750'),craft:'glazed_clay'},
    pp_trim:{...material('metal','#a18145'),craft:'aged_brass'},
    pp_silver:material('metal','#c8cbd2'),
    pp_darkwood:material('wood','#483124')
  });
  const haveCraft=Object.values(materials).filter(x=>x.craft).length;
  if(haveCraft>8 || Object.keys(materials).length>24)return stage;
  for(const [x,z] of [[-5.9,-1.9],[5.9,-1.9],[-5.9,-5.15],[5.9,-5.15]]){
    box([x,.20,z],[.94,.22,.94],ink(1),0,false);
    put([x,2.26,z],ink(3),{kind:'cylinder',size:[.54,3.93,.69]});
    box([x,4.31,z],[.82,.23,.82],ink(2));
  }
  // An open-sided set: rear roof and left return give an interior silhouette,
  // while the existing front-right camera keeps a clear view into the room.
  box([-7.1,2.25,-5.2],[.48,4.50,5.4],ink(2),0,false);
  box([0,4.57,-1.9],[12.64,.33,.36],ink(2));
  box([0,4.57,-5.15],[12.64,.33,.41],ink(1));
  box([-5.9,4.57,-3.53],[.38,.28,3.55],'pp_darkwood');
  box([5.9,4.57,-3.53],[.38,.28,3.55],'pp_darkwood');
  box([0,4.78,-6.05],[12.4,.18,1.94],'pp_darkwood',0,false);
  const jar=(x,y,z,h,r,mat)=>put([x,y,z],mat,{kind:'revolve',wall:.023,profile:[[r*.53,0],[r*.61,h*.08],[r,h*.37],[r*.96,h*.56],[r*.62,h*.76],[r*.45,h*.91],[r*.54,h]]});
  const bowl=(x,y,z,r)=>put([x,y,z],'pp_trim',{kind:'revolve',wall:.014,profile:[[r*.29,0],[r*.43,.035],[r*.79,.10],[r,.17]]});
  jar(-4.55,.10,-2.7,.90,.34,'pp_clay');jar(-4.00,.10,-3.18,.65,.25,'pp_olive');
  jar(4.35,.10,-2.95,1.02,.38,'pp_clay');jar(3.63,.10,-3.44,.74,.29,'pp_olive');
  jar(.72,1.01,-.40,.42,.16,'pp_olive');bowl(-.80,1.01,.27,.32);bowl(1.47,1.01,.23,.26);
  // Three timber chests, lids, bands and central latch: real silhouettes,
  // no flat overlay. Place props around the back of the existing table.
  for(const [x,z,w,a] of [[-3.4,-2.10,1.30,.12],[-2.7,-4.25,1.50,-.11],[2.75,-4.45,1.18,.17]]){
    box([x,.38,z],[w,.57,.68],'pp_darkwood',a);
    box([x,.703,z],[w+.08,.112,.72],'wood',a);
    for(const t of [-1,1]){
      const dx=t*w*.32;
      box([x+dx*Math.cos(a),.769,z-dx*Math.sin(a)],[.082,.025,.71],'pp_trim',a);
    }
    box([x,.65,z+.354],[.12,.14,.034],'pp_trim',a);
  }
  // A small low pile of silver on the visible side of the table.
  for(let j=0;j<12;j++){
    const row=j%4, level=Math.floor(j/4), dx=(row-1.5)*(.22-level*.037);
    box([-.15+dx,1.055+level*.061,.20-level*.031],[.21,.065,.31],'pp_silver',(j%3-1)*.09);
  }
  return objects.length<=95?{...stage,materials,objects}:stage;
}
function applyPersepolisDressing(timeline, script) {
  if(script?.title!==title || !Array.isArray(timeline?.scenes) || timeline.scenes.length!==41)return timeline;
  for(const [i,t,kind] of [[33,'Persepolis Ahead','gate'],[34,'Treasury Taken Intact','treasury']]){
    const sc=timeline.scenes[i];
    if(script.scenes?.[i]?.title===t && sc?.nativeStage)sc.nativeStage=editScene(sc.nativeStage,kind);
  }
  return timeline;
}
function checkPersepolisScenery(timeline, script) {
  if(script?.title!==title || timeline.scenes?.length!==41)return;
  const {compileNativeLayout}=require('./life-native-layout.js');
  const {checkNativeScene}=require('./life-native-validate.js');
  for(const [i,sc] of timeline.scenes.entries()){
    const original=sc.nativeStage;
    if(!original)continue;
    const {battle,blocking,period,cameraMode, ...scenery}=structuredClone(original);
    // No actor data in this architecture validation. Its existing validator is
    // called separately by the app, unchanged.
    if(scenery.layout) delete scenery.layout.cast;
    if(scenery.cameras) scenery.cameras=scenery.cameras.map(({trackActor,...k})=>k);
    try{checkNativeScene(compileNativeLayout(scenery,{quiet:true}),[]);}
    catch(e){throw Object.assign(Error(`Live3D không thể nạp cảnh: Cảnh ${i+1}: ${e.message}`),{code:'LIVE3D_INVALID_SCENE'});}
  }
}
module.exports={applyPersepolisDressing,editScene,checkPersepolisScenery};
