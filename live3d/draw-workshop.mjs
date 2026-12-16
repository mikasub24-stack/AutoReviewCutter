import * as T from 'three';
import {buildNativeScene,checkNativeScene} from './native-stage.js';
const {compileNativeLayout}=globalThis.Live3DLayout;
const $=x=>document.getElementById(x);
const clone=x=>structuredClone(x), namespace='http://www.w3.org/2000/svg';
const names={box:'Khối phụ',profile:'Biên dạng đùn',sweep:'Thanh uốn',revolve:'Dáng xoay',loft:'Tiết diện nối'};
const standard={
 box:{size:[1,.22,1]},
 profile:{points:[[-.64,.02],[.66,.02],[.55,.53],[.05,.77],[-.55,.55]],depth:.14},
 sweep:{path:[[-.60,.32,0],[-.53,.78,0],[.05,1.0,0],[.56,.68,0],[.64,.31,0]],radius:.054,closed:false},
 revolve:{profile:[[.31,0],[.50,.10],[.58,.43],[.43,.69],[.39,.85]],wall:.06},
 loft:{sections:[{y:0,rim:[[-.38,-.24],[.38,-.24],[.38,.24],[-.38,.24]]},{y:.56,rim:[[-.78,-.42],[.65,-.42],[.74,.37],[-.70,.37]]}],wall:.052}
};
const colors=['#c57352','#a98757','#7c9d83','#687eb1','#c5a665'];
const opFields={
 box:['kind','size'],
 profile:['kind','points','depth'],
 sweep:['kind','path','radius','closed'],
 revolve:['kind','profile','wall'],
 loft:['kind','sections','wall','rounded']
};
let doc=blank(),active=null,ptIndex=0,secIndex=0,adding=false,freeDraw=false,stroke=null,drag=null,undo=[],redo=[];
const status=(msg,error=false)=>{$('status').textContent=msg;$('status').dataset.error=String(error);};
const state=()=>({doc:clone(doc),active,ptIndex,secIndex});
const get=()=>doc.objects.find(o=>o.id===active);
function blank(){return {version:1,format:'live3d-drawing',title:'Bản vẽ mới',objects:[]};}
// The editor's exchange document uses the same data-only part description as
// the automatic story path; no Markdown, scripting or scene HTML is imported.
function normalize(raw){
 if(!raw||raw.version!==1||raw.format!=='live3d-drawing'||!Array.isArray(raw.objects)||raw.objects.length>18)throw Error('Tệp phải là bản vẽ Live3D v1, tối đa 18 đối tượng.');
 const tags=new Set();
 const objects=raw.objects.map(x=>{
  if(!x||typeof x.id!=='string'||!/^o[a-z0-9_]{1,18}$/.test(x.id)||tags.has(x.id))throw Error('Mã đối tượng không hợp lệ hoặc bị trùng.');
  tags.add(x.id);
  if(!Array.isArray(x.at)||x.at.length!==3||x.at.some(n=>typeof n!=='number'||!Number.isFinite(n)||Math.abs(n)>35))throw Error(x.id+': tọa độ cần nằm trong ±35 m.');
  if(!Number.isFinite(x.yaw)||Math.abs(x.yaw)>6.283)throw Error(x.id+': góc xoay ngoài phạm vi.');
  const kind=x.part?.kind;
  if(!Object.hasOwn(opFields,kind))throw Error(x.id+': công cụ hình chưa được hỗ trợ trong Xưởng vẽ.');
  if(typeof x.color!=='string'||!/^#[a-f\d]{6}$/i.test(x.color))throw Error(x.id+': màu không hợp lệ.');
  const finish=x.finish??'matte';
  if(!['matte','wood','metal','stone','fabric'].includes(finish))throw Error(x.id+': vật liệu không hợp lệ.');
  const part=Object.fromEntries(opFields[kind].filter(k=>Object.hasOwn(x.part,k)).map(k=>[k,clone(x.part[k])]));
  // Narrow the payload of nested sections to recognized numeric vertex fields.
  if(kind==='loft'&&Array.isArray(part.sections))part.sections=part.sections.map(q=>({y:q?.y,rim:q?.rim}));
  if(x.parent!==undefined&&(typeof x.parent!=='string'||x.parent===x.id))throw Error(x.id+': liên kết bộ phận sai.');
  return {id:x.id,label:String(x.label||names[kind]).trim().slice(0,55)||names[kind],at:[...x.at],yaw:x.yaw,color:x.color,finish,part,...(x.parent?{parent:x.parent}:{})};
 });
 const d={version:1,format:'live3d-drawing',title:String(raw.title||'Bản vẽ mới').slice(0,75),objects};
 compile(d);return d;
}
function nativeStage(d){
 const materials={floor:{finish:'ground',color:'#27343d'}};
 for(const o of d.objects)materials['m_'+o.id]={finish:o.finish,color:o.color};
 return {version:1,seed:12181,terrain:{size:[76,76],height:-.042,relief:0,mat:'floor'},materials,
   light:{sky:'#384e61',fill:'#bccccc',key:'#ffedda',sun:[-3,7,5],strength:2.15,bounce:.33},
   objects:[{id:'editor_base',kind:'box',at:[0,-2.0,0],size:[3,.10,3],mat:'floor'}],
   layout:{nodes:d.objects.map(o=>({id:o.id,kind:'part',...(o.parent?{near:{on:o.parent,socket:'origin',offset:o.at}}:{at:o.at}),yaw:o.yaw,part:{...o.part,mat:'m_'+o.id}})),
     shots:[{p:0,focus:d.objects[0]?.id||'editor_base',angle:'quarter',distance:5,fov:43}],cast:{}}};
}
function compile(d){
 const st=nativeStage(d);
 if(!st.layout.nodes.length){
  // An empty drawing still opens a live viewport and can receive its first shape.
  delete st.layout;
  st.cameras=[{p:0,eye:[3,2,4],target:[0,.85,0]}];st.blocking={};
  return checkNativeScene(st,[]);
 }
 return checkNativeScene(compileNativeLayout(st),[]);
}
function download(name,data){const u=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),2000);}
function fileName(){return (doc.title==='Bản vẽ mới'?'ban-ve-live3d':doc.title).replace(/[^\p{L}\d -]/gu,'').trim().replace(/ +/g,'-').slice(0,45)||'ban-ve-live3d';}
function copySnapshot(s){doc=s.doc;active=s.active;ptIndex=s.ptIndex;secIndex=s.secIndex;adding=freeDraw=false;renderAll();}
function transact(prev,msg){
 try{doc=normalize(doc);undo.push(prev);if(undo.length>50)undo.shift();redo=[];renderAll();status(msg);return true;}
 catch(e){copySnapshot(prev);status(e.message,true);return false;}
}
function mutate(f,msg){const before=state();try{f();return transact(before,msg);}catch(e){copySnapshot(before);status(e.message,true);return false;}}
function reserve(){let i=1;while(doc.objects.some(o=>o.id==='o'+i))i++;return 'o'+i;}
function create(kind){
 if(kind==='freehand'){if(create('sweep')===false)return;freeDraw=true;sketch(get());sketchTools(get());status('Rê chuột trong bản vẽ để đi nét tay; thả chuột để tạo thanh 3D.');return true;}
 if(!Object.hasOwn(standard,kind))return false;
 return mutate(()=>{active=reserve();ptIndex=secIndex=0;adding=freeDraw=false;const o={id:active,label:names[kind],at:[doc.objects.length*.85,0,0],yaw:0,color:colors[doc.objects.length%colors.length],finish:'matte',part:{kind,...clone(standard[kind])}};doc.objects.push(o);},'Đã tạo hình. Sửa các điểm bên phải để tạo dáng riêng.');
}
const view=new T.Scene();
const camera=new T.PerspectiveCamera(39,1,.045,180);
const renderer=new T.WebGLRenderer({antialias:true,alpha:false,preserveDrawingBuffer:true});
renderer.setPixelRatio(Math.min(1.5,devicePixelRatio));renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;renderer.toneMapping=T.ACESFilmicToneMapping;
$('preview').append(renderer.domElement);
let angle=-.36, elev=.39, distance=4.6, pivot=new T.Vector3(0,.70,0), orbitActive=null, meshDoc=null;
const grid=new T.GridHelper(24,48,0x788b9a,0x436078);grid.position.y=-.016;grid.material.opacity=.35;grid.material.transparent=true;view.add(grid);
const updateView=()=>{
 const p=$('preview'),w=Math.max(1,p.clientWidth),h=Math.max(1,p.clientHeight);renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();
 camera.position.copy(pivot).add(new T.Vector3(Math.cos(elev)*Math.sin(angle),Math.sin(elev),Math.cos(elev)*Math.cos(angle)).multiplyScalar(distance));
 camera.lookAt(pivot);renderer.render(view,camera);
};
const orbit=$('preview');orbit.onpointerdown=e=>{if(e.button!==0)return;orbitActive={x:e.clientX,y:e.clientY,shift:e.shiftKey};orbit.setPointerCapture(e.pointerId);};
orbit.onpointermove=e=>{if(!orbitActive)return;const dx=e.clientX-orbitActive.x,dy=e.clientY-orbitActive.y;orbitActive.x=e.clientX;orbitActive.y=e.clientY;
 if(orbitActive.shift){pivot.add(new T.Vector3(Math.cos(angle),0,-Math.sin(angle)).multiplyScalar(-dx*distance*.0025));pivot.y+=dy*distance*.0025;}
 else{angle-=dx*.009;elev=T.MathUtils.clamp(elev+dy*.009,.055,1.49);}updateView();};
orbit.onpointerup=orbit.onpointercancel=()=>orbitActive=null;
orbit.addEventListener('wheel',e=>{e.preventDefault();distance=T.MathUtils.clamp(distance*Math.exp(e.deltaY*.0012),.55,45);updateView();},{passive:false});
new ResizeObserver(updateView).observe(orbit);
function redraw3D(){
 const s=compile(doc), prior=[...view.children].filter(o=>o!==grid);
 for(const o of prior){view.remove(o);o.traverse(q=>{q.geometry?.dispose();for(const m of [].concat(q.material||[])){m.map?.dispose();m.normalMap?.dispose();m.roughnessMap?.dispose();m.dispose();}});}
 buildNativeScene(view,renderer,s);meshDoc=view.getObjectByName('Live3D Native Stage');updateView();
}
function center(o){
 if(o){const obj=meshDoc?.getObjectByName(o.id);if(obj){const q=new T.Box3().setFromObject(obj);q.getCenter(pivot);distance=Math.max(2.1,q.getSize(new T.Vector3()).length()*2.3);}}
 else{pivot.set(0,.7,0);distance=4.6;}
 updateView();
}
const elem=(tag,text,cls)=>{const e=document.createElement(tag);if(text)e.textContent=text;if(cls)e.className=cls;return e;};
function label(name,inp){const e=elem('label',name,'label');e.append(inp);return e;}
function numberInput(name,value,step,change){const e=elem('input');Object.assign(e,{type:'number',value,step});e.dataset.field=name;e.addEventListener('change',()=>{if(e.value!==''&&Number.isFinite(+e.value))change(+e.value);else renderAll();});return e;}
function button(text,key,click){const e=elem('button',text);if(key)e.id=key;e.onclick=click;return e;}
function parentOf(o,parent){
 const resolved=compile(doc).objects, a=resolved.find(v=>v.id===o.id), p=resolved.find(v=>v.id===parent);
 if(!a||parent&&!p)throw Error('Không tìm thấy bộ phận để gắn.');
 if(p){
  const x=a.at[0]-p.at[0],z=a.at[2]-p.at[2],c=Math.cos(p.yaw),s=Math.sin(p.yaw);
  o.at=[x*c-z*s,a.at[1]-p.at[1],x*s+z*c];o.yaw=Math.atan2(Math.sin(a.yaw-p.yaw),Math.cos(a.yaw-p.yaw));o.parent=parent;
 }else{o.at=[...a.at];o.yaw=a.yaw;delete o.parent;}
}
function controls(o){
 $('props').replaceChildren();const container=$('props');
 if(!o){container.append(elem('p','Chọn một công cụ bên trái để bắt đầu từ biên dạng trống chỉnh được.','subtle'));return;}
 const name=elem('input');name.value=o.label;name.dataset.field='label';name.onchange=()=>mutate(()=>o.label=name.value,'Đã đổi tên.');
 const top=elem('div',null,'row');top.append(label('Tên đối tượng',name));
 const cb=elem('input');cb.type='color';cb.value=o.color;cb.dataset.field='color';cb.onchange=()=>mutate(()=>o.color=cb.value,'Đã đổi màu.');
 const sel=elem('select');sel.dataset.field='finish';
 for(const [v,t] of Object.entries({matte:'Mờ',wood:'Gỗ',metal:'Kim loại',stone:'Đá',fabric:'Vải'})){const op=elem('option',t);op.value=v;sel.append(op);}
 sel.value=o.finish;sel.onchange=()=>mutate(()=>o.finish=sel.value,'Đã đổi vật liệu.');
 const c=elem('div',null,'row');c.append(label('Màu',cb),label('Vật liệu',sel));container.append(top,c);
 const parent=elem('select');parent.dataset.field='parent';
 const none=elem('option','Rời · tọa độ toàn cảnh');none.value='';parent.append(none);
 for(const p of doc.objects.filter(x=>x.id!==o.id)){const q=elem('option',p.label);q.value=p.id;parent.append(q);}
 parent.value=o.parent??'';parent.onchange=()=>mutate(()=>parentOf(o,parent.value),parent.value?'Đã gắn. Bộ phận sẽ đi theo hình gốc.':'Đã tháo gắn, giữ nguyên vị trí.');
 container.append(label('Gắn bộ phận vào',parent));
 const xyz=elem('div',null,'position');for(const [index,x] of ['X','Y','Z'].entries())xyz.append(label(x+' (m)',numberInput('at'+x,o.at[index],.05,n=>mutate(()=>o.at[index]=n,'Đã dời hình.'))));
 const yaw=numberInput('yaw',Math.round(o.yaw*180/Math.PI),5,n=>mutate(()=>o.yaw=((n%360)*Math.PI/180),'Đã xoay hình.'));
 container.append(xyz,label('Xoay quanh trục đứng (°)',yaw));
 const local=elem('div',null,'row');
 function partNumber(k,t,step){local.append(label(t,numberInput(k,o.part[k],step,n=>mutate(()=>o.part[k]=n,'Đã chỉnh hình.'))));}
 if(o.part.kind==='box'){
  for(const [index,n] of ['Rộng','Cao','Sâu'].entries())local.append(label(n,numberInput('size'+index,o.part.size[index],.05,x=>mutate(()=>o.part.size[index]=x,'Đã chỉnh kích thước.'))));
 }else if(o.part.kind==='sweep'){
  partNumber('radius','Bán kính thanh (m)',.01);const toggle=elem('input');toggle.type='checkbox';toggle.checked=o.part.closed===true;toggle.onchange=()=>mutate(()=>o.part.closed=toggle.checked,'Đã đổi vòng kín.');local.append(label('Khép vòng',toggle));
 }else if(o.part.kind==='profile')partNumber('depth','Độ dày đùn (m)',.02);
 else{const toggle=elem('input');toggle.type='checkbox';toggle.checked=Object.hasOwn(o.part,'wall');toggle.onchange=()=>mutate(()=>{if(toggle.checked)o.part.wall=.052;else delete o.part.wall;},'Đã đổi thân rỗng.');local.append(label('Lòng rỗng',toggle));if(toggle.checked)partNumber('wall','Độ dày thành (m)',.005);}
 if(local.childElementCount)container.append(local);
}
const clamp=(v,l,h)=>Math.min(h,Math.max(l,v));
function pts(o){switch(o?.part.kind){case'profile':return o.part.points;case'sweep':return o.part.path;case'revolve':return o.part.profile;case'loft':return o.part.sections[secIndex]?.rim;default:return null;}}
const indexY=o=>o.part.kind==='loft'?1:1;
function sEl(tag,attrs){const e=document.createElementNS(namespace,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,v);return e;}
let map=null;
function buildMap(o,list){
 const lathe=o.part.kind==='revolve';
 const x=list.map(z=>z[0]),y=list.map(z=>z[indexY(o)]);
 const l=lathe?0:Math.min(-.9,...x)*1.15,r=Math.max(.95,...x)*1.28,b=Math.min(-.08,...y)*1.14,t=Math.max(1.25,...y)*1.22;
 return {l,r,b,t,px:x=>50+(x-l)/(r-l)*402,py:y=>270-(y-b)/(t-b)*232};
}
function pointerPixel(e){const svg=$('sketch');const p=svg.createSVGPoint();p.x=e.clientX;p.y=e.clientY;return p.matrixTransform(svg.getScreenCTM().inverse());}
function pointValue(e,m){const p=pointerPixel(e);return [Math.round((m.l+(p.x-50)/402*(m.r-m.l))*200)/200,Math.round((m.b+(270-p.y)/232*(m.t-m.b))*200)/200];}
function changedPoint(o,k,x,y){
 const l=pts(o);
 if(!l?.[k])return;
 if(o.part.kind==='revolve'){
  x=clamp(x,.035,8);y=clamp(y,k?l[k-1][1]+.01:-8,k<l.length-1?l[k+1][1]-.01:8);
 }
 l[k][0]=x;l[k][1]=y;
}
function sketch(o,freeze){
 const svg=$('sketch');svg.replaceChildren();const list=pts(o);if(!list)return;
 const m=freeze||buildMap(o,list);map=m;
 for(let j=0;j<9;j++){const x=50+j*50;svg.append(sEl('path',{d:`M ${x} 35 V 270`,stroke:'#2b4050'}));}
 for(let j=0;j<7;j++){const y=35+j*39;svg.append(sEl('path',{d:`M 50 ${y} H 454`,stroke:'#2b4050'}));}
 const coords=list.map(p=>[m.px(p[0]),m.py(p[1])]);
 if(o.part.kind==='revolve'){svg.append(sEl('path',{d:'M50 35V270',stroke:'#7d969f','stroke-dasharray':'4 5'}));}
 const close=o.part.kind==='profile'||o.part.kind==='loft'||o.part.closed===true;
 svg.append(sEl(close?'polygon':'polyline',{points:coords.map(p=>p.join(',')).join(' '),fill:close?'#2f877544':'none',stroke:'#62dfb5','stroke-width':2}));
 for(const [k,[x,y]] of coords.entries()){
   const h=sEl('circle',{cx:x,cy:y,r:k===ptIndex?7:5,fill:k===ptIndex?'#f6db87':'#94eed4','data-point':k});
   svg.append(h);
 }
 svg.dataset.tool=adding||freeDraw?'add':'move';
}
function sketchTools(o){
 const area=$('sketchTools'),pointInputs=$('pointInputs');area.replaceChildren();pointInputs.replaceChildren();
 const list=pts(o);$('sketchSection').hidden=!list;if(!list)return;
 ptIndex=clamp(ptIndex,0,list.length-1);
 if(o.part.kind==='loft'){
  const section=elem('select');section.dataset.field='section';
  for(const [i,s] of o.part.sections.entries()){const k=elem('option','Tiết diện '+(i+1));k.value=i;section.append(k);}
  section.value=secIndex;section.onchange=()=>{secIndex=+section.value;renderAll();};area.append(section);
  area.append(button('Thêm tiết diện','addSection',()=>mutate(()=>{const s=o.part.sections;const last=s.at(-1);s.push({y:last.y+.20,rim:clone(last.rim)});secIndex=s.length-1;},'Đã thêm tiết diện để sửa.')));
  area.append(label('Cao độ tiết diện',numberInput('sectionY',o.part.sections[secIndex].y,.02,v=>mutate(()=>o.part.sections[secIndex].y=v,'Đã sửa cao độ.'))));
  $('guide').textContent='Kéo các điểm quanh tiết diện (mặt X/Z). Mỗi tiết diện giữ cùng số điểm; cao độ tăng dần.';
 }else{
  if(['profile','sweep'].includes(o.part.kind))area.append(button(freeDraw?'Dừng vẽ nét':'Vẽ nét tay','freeDraw',()=>{freeDraw=!freeDraw;adding=false;sketch(o);sketchTools(o);if(freeDraw)status('Rê chuột trong khung để vẽ nét mới.');}));
  area.append(button(adding?'Bỏ chế độ thêm':'Thêm điểm','addPoint',()=>{adding=!adding;freeDraw=false;sketch(o);sketchTools(o);if(adding)status('Bấm trên bản vẽ để thêm một điểm.');}));
  area.append(button('Xóa điểm','deletePoint',()=>{if(list.length<=(o.part.kind==='profile'?3:2)){status('Hình cần đủ điểm để dựng.',true);return;}mutate(()=>{list.splice(ptIndex,1);ptIndex=Math.max(0,ptIndex-1);},'Đã xóa điểm.');}));
  $('guide').textContent=o.part.kind==='revolve'?'Kéo đường ngoài theo bán kính và cao độ. Đường sẽ xoay quanh trục đứng.':o.part.kind==='sweep'?'Kéo điểm để uốn thanh trong mặt X/Y. Trục Z sửa bằng ô số bên dưới.':'Kéo các đỉnh tạo đường viền kín, sau đó chỉnh độ dày đùn.';
 }
 const p=list[ptIndex];pointInputs.append(label(o.part.kind==='revolve'?'Bán kính điểm':'X điểm',numberInput('pointX',p[0],.01,v=>mutate(()=>changedPoint(o,ptIndex,v,p[1]),'Đã sửa điểm.'))));
 pointInputs.append(label(o.part.kind==='loft'?'Z điểm':'Y điểm',numberInput('pointY',p[1],.01,v=>mutate(()=>changedPoint(o,ptIndex,p[0],v),'Đã sửa điểm.'))));
 if(o.part.kind==='sweep')pointInputs.append(label('Z điểm',numberInput('pointZ',p[2],.01,v=>mutate(()=>p[2]=v,'Đã đổi chiều sâu điểm.'))));
}
const svg=$('sketch');
svg.onpointerdown=e=>{
 const o=get(),l=pts(o);if(!l||!map)return;
 if(freeDraw){
   const v=pointValue(e,map);stroke={before:state(),map:{...map},id:e.pointerId,points:[v]};
   svg.setPointerCapture(e.pointerId);drawStroke(stroke);return;
 }
 const index=e.target.dataset.point;
 if(index!==undefined){
  adding=false;ptIndex=+index;drag={before:state(),map:{...map},id:e.pointerId};svg.setPointerCapture(e.pointerId);sketch(o,drag.map);sketchTools(o);return;
 }
 if(!adding)return;
 const [x,y]=pointValue(e,map);adding=false;
 mutate(()=>{
  if(o.part.kind==='sweep'){l.splice(ptIndex+1,0,[x,y,l[ptIndex][2]]);ptIndex++;}
  else if(o.part.kind==='revolve'){const v=[Math.max(.035,x),y];l.push(v);l.sort((a,b)=>a[1]-b[1]);ptIndex=l.indexOf(v);}
  else{l.splice(ptIndex+1,0,[x,y]);ptIndex++;}
 },'Đã thêm điểm.');
};
function drawStroke(g){
 const mark=svg.querySelector('#freeLine');mark?.remove();
 svg.append(sEl('polyline',{id:'freeLine',points:g.points.map(p=>[g.map.px(p[0]),g.map.py(p[1])].join(',')).join(' '),fill:'none',stroke:'#ffcd75','stroke-width':3}));
}
function sampleStroke(v,count){
 const lens=[0];
 for(let i=1;i<v.length;i++)lens.push(lens[i-1]+Math.hypot(v[i][0]-v[i-1][0],v[i][1]-v[i-1][1]));
 const total=lens.at(-1);let p=1;
 return Array.from({length:count},(_,i)=>{const pos=i*total/(count-1);while(p<lens.length-1&&lens[p]<pos)p++;
  const t=(pos-lens[p-1])/Math.max(.0001,lens[p]-lens[p-1]);
  return v[p-1].map((x,k)=>+(x+(v[p][k]-x)*t).toFixed(4));});
}
svg.onpointermove=e=>{
 if(stroke&&e.pointerId===stroke.id){const v=pointValue(e,stroke.map),l=stroke.points.at(-1);
  if(stroke.points.length<500&&Math.hypot(v[0]-l[0],v[1]-l[1])>.018){stroke.points.push(v);drawStroke(stroke);}return;}
 if(!drag||e.pointerId!==drag.id)return;
 const o=get(),v=pointValue(e,drag.map);changedPoint(o,ptIndex,...v);sketch(o,drag.map);
 try{redraw3D();status('Đang kéo điểm…');}catch(e){status(e.message,true);}
};
svg.onpointerup=svg.onpointercancel=e=>{
 if(stroke){const {points,before}=stroke;stroke=null;freeDraw=false;
  if(e.type==='pointercancel'||points.length<4){renderAll();status('Nét cần dài hơn. Hình đang có được giữ nguyên.');return;}
  const o=get(), v=sampleStroke(points,Math.max(5,Math.min(17,Math.floor(points.length*.63))));
  if(o.part.kind==='profile'){
    if(Math.hypot(v[0][0]-v.at(-1)[0],v[0][1]-v.at(-1)[1])<.048)v.pop();
    o.part.points=v;
  }else{const z=o.part.path?.[0]?.[2]??0;o.part.path=v.map(x=>[...x,z]);o.part.closed=false;}
  ptIndex=0;transact(before,'Đã dựng nét tay thành hình 3D chỉnh sửa được.');return;
 }
 if(!drag)return;const {before}=drag;drag=null;transact(before,'Đã kéo điểm và cập nhật hình 3D.');};
function renderAll(){
 const ul=$('objects');ul.replaceChildren();
 for(const x of doc.objects){const li=elem('li'), e=button(x.label,null,()=>{active=x.id;ptIndex=secIndex=0;adding=freeDraw=false;renderAll();});e.dataset.id=x.id;e.setAttribute('role','option');e.setAttribute('aria-selected',String(x.id===active));li.append(e);ul.append(li);}
 for(const k of ['duplicate','remove','json'])$(k).disabled=!get();
 $('undo').disabled=!undo.length;$('redo').disabled=!redo.length;$('exportStage').disabled=!doc.objects.length;
 redraw3D();const o=get();controls(o);sketchTools(o);sketch(o);
}
$('tools').onclick=e=>{const k=e.target.dataset.kind;if(k)create(k);};
$('duplicate').onclick=()=>mutate(()=>{const old=clone(get()),id=reserve();old.id=id;old.at[0]+=.75;old.label+=' (bản sao)';doc.objects.push(old);active=id;},'Đã nhân bản đối tượng.');
$('remove').onclick=()=>mutate(()=>{for(const x of doc.objects.filter(x=>x.parent===active))parentOf(x,'');doc.objects=doc.objects.filter(x=>x.id!==active);active=doc.objects[0]?.id??null;ptIndex=secIndex=0;},'Đã xóa đối tượng.');
$('undo').onclick=()=>{if(!undo.length)return;redo.push(state());copySnapshot(undo.pop());status('Đã hoàn tác.');};
$('redo').onclick=()=>{if(!redo.length)return;undo.push(state());copySnapshot(redo.pop());status('Đã làm lại.');};
$('newDoc').onclick=()=>{if(doc.objects.length&&!confirm('Bắt đầu bản vẽ trống? Có thể hoàn tác.'))return;mutate(()=>{doc=blank();active=null;ptIndex=secIndex=0;},'Đã tạo bản vẽ trống.');center(null);};
$('frame').onclick=()=>center(get());
$('saveDoc').onclick=()=>{download(fileName()+'.l3d-drawing.json',doc);status('Đã tải bản vẽ chỉnh sửa được.');};
$('openDoc').onclick=()=>$('file').click();
$('file').onchange=async()=>{const file=$('file').files[0];$('file').value='';if(!file)return;
 try{if(file.size>1500000)throw Error('Bản vẽ vượt giới hạn tệp.');const d=normalize(JSON.parse(await file.text()));mutate(()=>{doc=d;active=d.objects[0]?.id??null;ptIndex=secIndex=0;},'Đã mở bản vẽ, giữ nguyên các điểm chỉnh sửa.');center(get());}
 catch(e){status('Không mở tệp: '+e.message,true);}
};
$('exportStage').onclick=()=>{try{
 const stage=nativeStage(doc);compile(doc);
 const spec={W:1280,H:720,fps:24,total:5,eras:[{t0:0,dur:5,title:doc.title}],scenes:[{t0:0,t1:5,place:'park',tod:'morning',title:doc.title,actors:[],captions:[],nativeStage:stage}]};
 download(fileName()+'.live3d-scene.json',spec);status('Đã xuất cảnh dữ liệu dùng được cho bộ render Live3D.');
 }catch(e){status(e.message,true);}};
$('json').onclick=()=>{$('raw').value=JSON.stringify(get().part,null,2);$('editor').showModal();};
$('closeRaw').onclick=()=>$('editor').close();
$('applyRaw').onclick=()=>{try{const newPart=JSON.parse($('raw').value);if(mutate(()=>{get().part=newPart;ptIndex=secIndex=0;},'Đã áp dụng dữ liệu hình.'))$('editor').close();}catch(e){status(e.message,true);}};
window.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&!['INPUT','TEXTAREA'].includes(document.activeElement.tagName)){if(e.key.toLowerCase()==='z'){e.preventDefault();$(e.shiftKey?'redo':'undo').click();}if(e.key.toLowerCase()==='y'){e.preventDefault();$('redo').click();}}});
renderAll();status('Bản vẽ trống. Chọn một công cụ ở bên trái; không dùng mẫu cảnh có sẵn.');
