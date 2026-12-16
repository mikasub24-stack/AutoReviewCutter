import * as T from 'three';
import {buildNativeScene,checkNativeScene} from './native-stage.js';
import {unitAt,slot} from './native-battle-plan.js';
import {normalizeShape,copiesOf,MATERIALS} from './shape-spec.js';
const MK=globalThis.Live3DMeshKit;
const {compileNativeLayout}=globalThis.Live3DLayout;
const $=x=>document.getElementById(x);
const clone=x=>structuredClone(x), namespace='http://www.w3.org/2000/svg';
const names={model:'Vật dựng tự do',box:'Khối phụ',profile:'Biên dạng đùn',sweep:'Thanh uốn',revolve:'Dáng xoay',loft:'Tiết diện nối'};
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
 loft:['kind','sections','wall','rounded'],
 model:['kind','steps']
};
let doc=blank(),active=null,ptIndex=0,secIndex=0,adding=false,freeDraw=false,stroke=null,drag=null,undo=[],redo=[];
const status=(msg,error=false)=>{$('status').textContent=msg;$('status').dataset.error=String(error);};
const state=()=>({doc:clone(doc),active,ptIndex,secIndex});
const get=()=>doc.objects.find(o=>o.id===active);
function blank(){return {version:1,format:'live3d-drawing',title:'Bản vẽ mới',objects:[],palette:{}};}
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
  if(!['matte','wood','metal','stone','fabric','paint'].includes(finish))throw Error(x.id+': vật liệu không hợp lệ.');
  const part=Object.fromEntries(opFields[kind].filter(k=>Object.hasOwn(x.part,k)).map(k=>[k,clone(x.part[k])]));
  // Narrow the payload of nested sections to recognized numeric vertex fields.
  if(kind==='loft'&&Array.isArray(part.sections))part.sections=part.sections.map(q=>({y:q?.y,rim:q?.rim}));
  if(kind==='model'&&(!Array.isArray(part.steps)||part.steps.length>200))throw Error(x.id+': vật dựng tự do cần 1–200 bước.');
  if(x.parent!==undefined&&(typeof x.parent!=='string'||x.parent===x.id))throw Error(x.id+': liên kết bộ phận sai.');
  return {id:x.id,label:String(x.label||names[kind]).trim().slice(0,55)||names[kind],at:[...x.at],yaw:x.yaw,color:x.color,finish,part,...(x.parent?{parent:x.parent}:{})};
 });
 const palette={};for(const [k,v] of Object.entries(raw.palette||{})){if(!/^[a-z][a-z0-9_]{0,15}$/.test(k)||!['matte','wood','metal','stone','fabric','paint'].includes(v?.finish)||!/^#[a-f\d]{6}$/i.test(v?.color||''))throw Error('Bảng vật liệu có màu không hợp lệ: '+k);palette[k]={finish:v.finish,color:v.color};}
 const d={version:1,format:'live3d-drawing',title:String(raw.title||'Bản vẽ mới').slice(0,75),objects,palette};
 compile(d);return d;
}
function nativeStage(d){
 const materials={floor:{finish:'ground',color:'#27343d'}};
 for(const o of d.objects)materials['m_'+o.id]={finish:o.finish,color:o.color};
 for(const [k,v] of Object.entries(d.palette||{}))materials['p_'+k]={...v};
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
 if(kind==='model')return mutate(()=>{active=reserve();sel=null;const o={id:active,label:names.model,at:[doc.objects.length*.85,0,0],yaw:0,color:['#7d6043','#8a6d4b','#6e5639'][doc.objects.length%3],finish:'wood',part:{kind:'model',steps:[{op:'base',id:'than',shape:'box',size:[.6,.6,.6],mat:'m_'+active}]}};doc.objects.push(o);selMode='face';},'Đã tạo khối gốc. Bấm chọn mặt/cạnh/đỉnh trên hình 3D rồi đùn, vát, cắt, kéo… mỗi thao tác thành một bước dựng.');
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
const orbit=$('preview');orbit.onpointerdown=e=>{if(e.button!==0)return;if(pickDown(e))return;orbitActive={x:e.clientX,y:e.clientY,shift:e.shiftKey};orbit.setPointerCapture(e.pointerId);};
orbit.onpointermove=e=>{if(pickMove(e))return;if(!orbitActive)return;const dx=e.clientX-orbitActive.x,dy=e.clientY-orbitActive.y;orbitActive.x=e.clientX;orbitActive.y=e.clientY;
 if(orbitActive.shift){pivot.add(new T.Vector3(Math.cos(angle),0,-Math.sin(angle)).multiplyScalar(-dx*distance*.0025));pivot.y+=dy*distance*.0025;}
 else{angle-=dx*.009;elev=T.MathUtils.clamp(elev+dy*.009,.055,1.49);}updateView();};
orbit.onpointerup=orbit.onpointercancel=e=>{pickUp(e);orbitActive=null;};
orbit.addEventListener('wheel',e=>{e.preventDefault();distance=T.MathUtils.clamp(distance*Math.exp(e.deltaY*.0012),.55,45);updateView();},{passive:false});
new ResizeObserver(updateView).observe(orbit);
function redraw3D(){
 if(sceneMode)return;const s=compile(doc), prior=[...view.children].filter(o=>o!==grid&&o!==overlay);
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
 for(const [v,t] of Object.entries({matte:'Mờ',wood:'Gỗ',metal:'Kim loại',stone:'Đá',fabric:'Vải',paint:'Sơn trên gỗ'})){const op=elem('option',t);op.value=v;sel.append(op);}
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
 else if(o.part.kind==='model')local.append(elem('p','Dáng vật do chuỗi bước bên dưới quyết định: chọn đỉnh/cạnh/mặt trên hình rồi bấm thao tác.','subtle'));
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
 const om=get();$('modelSection').hidden=om?.part.kind!=='model';
 const ul=$('objects');ul.replaceChildren();
 for(const x of doc.objects){const li=elem('li'), e=button(x.label,null,()=>{active=x.id;sel=null;ptIndex=secIndex=0;adding=freeDraw=false;renderAll();});e.dataset.id=x.id;e.setAttribute('role','option');e.setAttribute('aria-selected',String(x.id===active));li.append(e);ul.append(li);}
 for(const k of ['duplicate','remove','json'])$(k).disabled=!get();
 $('undo').disabled=!undo.length;$('redo').disabled=!redo.length;$('exportStage').disabled=!doc.objects.length;
 redraw3D();const o=get();controls(o);sketchTools(o);sketch(o);if(o?.part.kind==='model')modelPanel(o);else clearOverlay();
}
$('tools').onclick=e=>{const k=e.target.dataset.kind;if(k)create(k);};
$('duplicate').onclick=()=>mutate(()=>{const src=get(),id=reserve();const old=src.part.kind==='model'?JSON.parse(JSON.stringify(src).split('"m_'+src.id+'"').join('"m_'+id+'"')):clone(src);old.id=id;old.at[0]+=.75;old.label+=' (bản sao)';doc.objects.push(old);active=id;},'Đã nhân bản đối tượng.');
$('remove').onclick=()=>mutate(()=>{for(const x of doc.objects.filter(x=>x.parent===active))parentOf(x,'');doc.objects=doc.objects.filter(x=>x.id!==active);active=doc.objects[0]?.id??null;ptIndex=secIndex=0;},'Đã xóa đối tượng.');
$('undo').onclick=()=>{if(!undo.length)return;redo.push(state());copySnapshot(undo.pop());status('Đã hoàn tác.');};
$('redo').onclick=()=>{if(!redo.length)return;undo.push(state());copySnapshot(redo.pop());status('Đã làm lại.');};
$('newDoc').onclick=()=>{if(doc.objects.length&&!confirm('Bắt đầu bản vẽ trống? Có thể hoàn tác.'))return;mutate(()=>{doc=blank();active=null;ptIndex=secIndex=0;},'Đã tạo bản vẽ trống.');center(null);};
$('frame').onclick=()=>center(get());
$('saveDoc').onclick=()=>{download(fileName()+'.l3d-drawing.json',doc);status('Đã tải bản vẽ chỉnh sửa được.');};
// ===== Tạo hình cũ (Studio) gộp vào đây: bản vẽ bộ phận cũ đổi thành chuỗi bước của Dựng tự do, sửa tiếp được bằng mọi công cụ =====
const isOldShape=raw=>raw&&raw.format!=='live3d-drawing'&&Array.isArray(raw.parts)&&raw.parts.length&&raw.parts.every(p=>p&&typeof p.kind==='string');
const FIN={wood:'wood',bamboo:'wood',thatch:'fabric',leaf:'matte',metal:'metal',bronze:'metal',brass:'metal',ceramic:'stone',glaze:'stone',stone:'stone',cloth:'fabric',fabric:'fabric',paper:'matte',clay:'stone',paint:'paint',painted:'paint'};
function oldToSteps(spec){
 const steps=[],palette={},roots=[],MK=globalThis.Live3DMeshKit,byId=new Map(spec.parts.map(p=>[p.id,p]));
 const offset=p=>{let o=[0,0,0],q=p,guard=0;while(q&&guard++<20){o=o.map((v,j)=>v+(q.pos?.[j]??0));q=q.attach&&byId.get(q.attach);}return o;};
 const centred=new Set(['box','cylinder','cone','sphere','torus','plane']);
 spec.parts.forEach((p,k)=>{
  const t=p.mat?.type||'wood',key=t.toLowerCase().replace(/[^a-z0-9_]/g,'').slice(0,16)||'vatlieu';palette[key]={finish:FIN[t]||'matte',color:p.mat?.color||MATERIALS[t]?.color||'#8a7458'};const mat='p_'+key;
  const base=p.kind==='box'?{op:'base',shape:'box',size:[p.w,p.h,p.d]}:p.kind==='cylinder'?{op:'base',shape:'cylinder',r:p.r,h:p.h}:p.kind==='cone'?{op:'base',shape:'cone',r:p.r,h:p.h}:p.kind==='sphere'?{op:'base',shape:'sphere',r:p.r}:
   p.kind==='torus'?{op:'base',shape:'torus',R:p.R,r:p.r}:p.kind==='plane'?{op:'base',shape:'plane',size:[p.w,p.d]}:p.kind==='lathe'?{op:'revolve',profile:p.profile}:p.kind==='tube'?{op:'sweep',path:p.path,radius:p.r}:p.kind==='extrude'?{op:'base',shape:'profile',outline:p.outline,depth:p.depth}:null;
  if(!base)return;
  copiesOf(p).forEach((c,ci)=>{
   const id=('b'+k+'_'+ci).slice(0,20);steps.push({...base,id,mat});
   // khối của three dựng quanh tâm, khối của bộ dựng từng bước đặt đáy ở y=0: dời về tâm cho khớp bản cũ
   if(centred.has(p.kind)){const b=MK.bounds(MK.run({steps:[{...base,id:'x',mat:'m'}]},{materials:new Set(['m'])}));const cc=b.lo.map((v,j)=>-(v+b.hi[j])/2);if(cc.some(v=>Math.abs(v)>1e-6))steps.push({op:'move',part:id,by:cc});}
   if(p.kind==='torus')steps.push({op:'rotate',part:id,axis:'x',deg:90,pivot:[0,0,0]}); // vòng của three nằm trong mặt XY
   if(p.scl&&p.scl.some(v=>v!==1))steps.push({op:'scale',part:id,by:p.scl,pivot:[0,0,0]});
   for(const [a,j] of [['z',2],['y',1],['x',0]])if(p.rot?.[j])steps.push({op:'rotate',part:id,axis:a,deg:p.rot[j],pivot:[0,0,0]});
   for(const [a,j] of [['z',2],['y',1],['x',0]])if(c.rot?.[j])steps.push({op:'rotate',part:id,axis:a,deg:c.rot[j],pivot:[0,0,0]});
   const at=offset(p).map((v,j)=>v+(c.pos?.[j]??0));if(at.some(v=>v))steps.push({op:'move',part:id,by:at});
   roots.push(id);
  });
 });
 if(!roots.length)throw Error('Bản vẽ cũ không có bộ phận đổi được.');
 if(roots.length>1)steps.push({op:'merge',id:'ca_hinh',parts:roots});
 if(steps.length>200)throw Error('Bản vẽ cũ cần '+steps.length+' bước, quá 200; bớt số lần lặp rồi mở lại.');
 return {steps,palette};
}
function importOldShape(raw){
 const {spec,problems}=normalizeShape(raw);if(!spec)throw Error(problems[0]||'Bản vẽ cũ không đọc được.');
 const {steps,palette}=oldToSteps(spec);
 mutate(()=>{if(doc.objects.length>=18)throw Error('Bản vẽ đã đủ 18 đối tượng.');const id=reserve();doc.palette={...(doc.palette||{}),...palette};
  doc.objects.push({id,label:spec.name.slice(0,55),at:[doc.objects.length*.85,0,0],yaw:0,color:'#8a7458',finish:'wood',part:{kind:'model',steps}});active=id;sel=null;},
  'Đã mở hình «'+spec.name+'» từ Tạo hình cũ thành '+steps.length+' bước dựng; sửa tiếp bằng chọn mặt/cạnh/đỉnh.'+(problems.length?' Lưu ý: '+problems[0]:''));
 center(get());
}
// Studio gửi một hình cũ sang để sửa (nút «Sửa trong Xưởng vẽ»)
try{const k='live3d.openShapeInWorkshop',v=localStorage.getItem(k);if(v){localStorage.removeItem(k);queueMicrotask(()=>{try{importOldShape(JSON.parse(v));}catch(e){status(e.message,true);}});}}catch{}
window.addEventListener('storage',e=>{if(e.key==='live3d.openShapeInWorkshop'&&e.newValue){try{localStorage.removeItem(e.key);importOldShape(JSON.parse(e.newValue));}catch(err){status(err.message,true);}}});
$('openDoc').onclick=()=>$('file').click();
$('file').onchange=async()=>{const file=$('file').files[0];$('file').value='';if(!file)return;
 try{if(file.size>1500000)throw Error('Bản vẽ vượt giới hạn tệp.');const raw=JSON.parse(await file.text());if(isOldShape(raw)){importOldShape(raw);return;}const d=normalize(raw);mutate(()=>{doc=d;active=d.objects[0]?.id??null;ptIndex=secIndex=0;},'Đã mở bản vẽ, giữ nguyên các điểm chỉnh sửa.');center(get());}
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

// ===== Dựng tự do: chọn đỉnh/cạnh/mặt trên hình 3D, mỗi thao tác thêm một bước vào chuỗi bước (cùng lệnh Muse dùng) =====
let selMode='face',sel=null,pickDrag=null,sceneMode=null;
const overlay=new T.Group();overlay.name='edit overlay';view.add(overlay);
function clearOverlay(){for(const c of [...overlay.children]){overlay.remove(c);c.geometry?.dispose();c.material?.dispose();}}
function placement(o){const r=compile(doc).objects.find(v=>v.id===o.id);return r?{at:r.at,yaw:r.yaw??0}:{at:o.at,yaw:o.yaw};}
function solve(o){return MK.run({steps:o.part.steps},{materials:new Set(Object.keys(nativeStage(doc).materials))});}
let solved=null;
function drawOverlay(o){
 clearOverlay();if(!o||o.part.kind!=='model')return;
 try{solved=solve(o);}catch(e){solved=null;status(e.message,true);return;}
 if(sel){const M=solved.parts.get(sel.part);if(!M)sel=null;else if(sel.faces.size){if([...sel.faces].every(k=>k<M.f.length))sel.verts=new Set([...sel.faces].flatMap(k=>M.f[k].i));else sel=null;}else if([...sel.verts].some(k=>k>=M.v.length))sel=null;}
 const {at,yaw}=placement(o);overlay.position.set(...at);overlay.rotation.y=yaw;
 const pickPos=[],pickFace=[],pickPart=[],lines=[],pts=[],hi=[];
 for(const [name,M] of solved.parts){
  M.f.forEach((f,fi)=>{for(const t of MK.triangulate(M,f)){for(const i of t)pickPos.push(...M.v[i]);pickFace.push(fi);pickPart.push(name);}
   f.i.forEach((a,k)=>{const b=f.i[(k+1)%f.i.length];if(a<b||true)lines.push(...M.v[a],...M.v[b]);});
   if(sel&&sel.part===name&&sel.faces.has(fi))for(const t of MK.triangulate(M,f))for(const i of t){const n=MK.faceNormal(M,f);hi.push(...M.v[i].map((x,j)=>x+n[j]*.002));}});
  if(selMode==='vert'||selMode==='edge')M.v.forEach((v,i)=>{if(sel?.part===name&&sel.verts.has(i))return;pts.push(...v);});
 }
 const pg=new T.BufferGeometry();pg.setAttribute('position',new T.Float32BufferAttribute(pickPos,3));
 const pick=new T.Mesh(pg,new T.MeshBasicMaterial({transparent:true,opacity:0,depthWrite:false,side:T.DoubleSide}));pick.userData={pickFace,pickPart};pick.name='pick';overlay.add(pick);
 if(selMode){const lg=new T.BufferGeometry();lg.setAttribute('position',new T.Float32BufferAttribute(lines,3));overlay.add(new T.LineSegments(lg,new T.LineBasicMaterial({color:0x0b1418,transparent:true,opacity:.75})));}
 if(hi.length){const hg=new T.BufferGeometry();hg.setAttribute('position',new T.Float32BufferAttribute(hi,3));overlay.add(new T.Mesh(hg,new T.MeshBasicMaterial({color:0x3fa9ff,transparent:true,opacity:.5,depthWrite:false,side:T.DoubleSide})));}
 if(pts.length){const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pts,3));overlay.add(new T.Points(g,new T.PointsMaterial({color:0xe8f6ff,size:5,sizeAttenuation:false})));}
 if(sel){const M=solved.parts.get(sel.part);if(M){const sp=[...sel.verts].filter(i=>i<M.v.length).flatMap(i=>M.v[i]);const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(sp,3));overlay.add(new T.Points(g,new T.PointsMaterial({color:0xffd34d,size:9,sizeAttenuation:false,depthTest:false})));}}
 updateView();
}
const ray=new T.Raycaster();
function hitAt(e){const r=renderer.domElement.getBoundingClientRect(),m=new T.Vector2((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);ray.setFromCamera(m,camera);const pick=overlay.getObjectByName('pick');if(!pick)return null;const h=ray.intersectObject(pick)[0];if(!h)return null;
 const fi=pick.userData.pickFace[h.faceIndex],part=pick.userData.pickPart[h.faceIndex],M=solved.parts.get(part),local=overlay.worldToLocal(h.point.clone());return {fi,part,M,p:[local.x,local.y,local.z],world:h.point};}
function pickDown(e){
 const o=get();if(sceneMode||o?.part.kind!=='model'||!selMode||e.altKey)return false;
 const h=hitAt(e);if(!h)return false;
 const f=h.M.f[h.fi],add=e.shiftKey||e.ctrlKey||e.metaKey;
 let verts=[],face=null;
 if(selMode==='face'){face=h.fi;verts=f.i;}
 else if(selMode==='vert'){let best=f.i[0],d=Infinity;for(const i of f.i){const q=Math.hypot(...h.M.v[i].map((x,j)=>x-h.p[j]));if(q<d){d=q;best=i;}}verts=[best];}
 else{let best=null,d=Infinity;f.i.forEach((a,k)=>{const b=f.i[(k+1)%f.i.length],A=h.M.v[a],B=h.M.v[b],AB=B.map((x,j)=>x-A[j]),t=Math.max(0,Math.min(1,AB.reduce((s,x,j)=>s+x*(h.p[j]-A[j]),0)/(AB.reduce((s,x)=>s+x*x,0)||1))),q=Math.hypot(...A.map((x,j)=>x+AB[j]*t-h.p[j]));if(q<d){d=q;best=[a,b];}});verts=best;}
 const already=sel&&sel.part===h.part&&verts.every(v=>sel.verts.has(v))&&(face===null||sel.faces.has(face));
 if(already&&!add){pickDrag={start:h.world.clone(),plane:new T.Plane().setFromNormalAndCoplanarPoint(camera.getWorldDirection(new T.Vector3()).negate(),h.world),by:[0,0,0],id:e.pointerId,base:clone(get().part.steps)};orbit.setPointerCapture(e.pointerId);return true;}
 if(!add||!sel||sel.part!==h.part)sel={part:h.part,faces:new Set(),verts:new Set()};
 if(face!==null){if(add&&sel.faces.has(face)){sel.faces.delete(face);}else sel.faces.add(face);}
 for(const v of verts)sel.verts.add(v);
 if(selMode==='face'){sel.verts=new Set([...sel.faces].flatMap(fi=>h.M.f[fi].i));}
 selInfo();drawOverlay(get());return true;
}
function pickMove(e){
 if(!pickDrag||(e.pointerId!==undefined&&e.pointerId!==pickDrag.id))return false;if(e.clientX!==undefined)pickDrag.last={clientX:e.clientX,clientY:e.clientY,pointerId:pickDrag.id};
 const r=renderer.domElement.getBoundingClientRect(),m=new T.Vector2((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1);ray.setFromCamera(m,camera);
 const q=new T.Vector3();if(!ray.ray.intersectPlane(pickDrag.plane,q))return true;
 const d=q.sub(pickDrag.start),inv=new T.Matrix4().copy(overlay.matrixWorld).invert().setPosition(0,0,0);d.applyMatrix4(inv);
 let v=[d.x,d.y,d.z];
 const axis=$('dragAxis')?.value;
 if(axis){
  // Khóa theo trục: lấy điểm trên trục (đi qua chỗ bắt đầu kéo) gần tia chuột nhất, nên kéo chính xác cả khi trục gần hướng nhìn.
  const a=new T.Vector3(axis==='x'?1:0,axis==='y'?1:0,axis==='z'?1:0),aw=a.clone().transformDirection(overlay.matrixWorld),o0=pickDrag.start,r0=ray.ray.origin,rd=ray.ray.direction;
  const w=o0.clone().sub(r0),b=aw.dot(rd),den=1-b*b;let t=0;
  if(den>1e-5)t=(b*w.dot(rd)-w.dot(aw))/den;else t=v.reduce((s,x,j)=>s+x*a.getComponent(j),0);
  t=Math.max(-50,Math.min(50,t));v=[a.x*t,a.y*t,a.z*t];
 }
 // Kéo một mặt: trượt theo pháp tuyến của mặt (kéo ra / đẩy vào), như kéo mặt trong Blender. Đỉnh, cạnh: kéo tự do song song màn hình.
 if(!axis&&selMode==='face'&&sel?.faces.size===1&&solved){const M=solved.parts.get(sel.part),n=MK.faceNormal(M,M.f[[...sel.faces][0]]),k=v.reduce((a,x,j)=>a+x*n[j],0);v=n.map(x=>x*k);}
 pickDrag.by=v.map(x=>Math.round(x*1000)/1000);
 const o=get();const sid='s_'+stepNo(pickDrag.base);o.part.steps=[...clone(pickDrag.base),...selSteps(sid),{op:'move',sel:sid,by:pickDrag.by}];
 try{redraw3D();drawOverlay(o);status('Đang kéo: '+pickDrag.by.map(x=>x.toFixed(3)).join(', ')+' m');}catch(err){status(err.message,true);}return true;
}
function pickUp(e){
 if(!pickDrag)return;const {base,by}=pickDrag;pickDrag=null;const o=get();o.part.steps=clone(base);
 if(Math.hypot(...by)<1e-4){renderAll();return;}
 addSteps([...selSteps(),{op:'move',sel:'s_'+stepNo(base),by}],'Đã kéo vùng chọn (bước «move»).');
}
const stepNo=steps=>steps.length+1;
function selSteps(id){const o=get();if(!sel)return [];id=id||'s_'+stepNo(o.part.steps);
 return [selMode==='face'&&sel.faces.size?{op:'select',id,part:sel.part,faces:[...sel.faces].sort((a,b)=>a-b)}:{op:'select',id,part:sel.part,verts:[...sel.verts].sort((a,b)=>a-b)}];}
function addSteps(list,msg,keepSel=false){const o=get();const before=state();o.part.steps.push(...list);
 if(!keepSel)sel=null;if(transact(before,msg)===false)return false;return true;}
function selInfo(){const o=get();if(!o||o.part.kind!=='model')return;
 $('selInfo').textContent=sel?`Đang chọn ${sel.faces.size} mặt, ${sel.verts.size} đỉnh của «${sel.part}». Kéo vùng chọn để dời; Shift + bấm để chọn thêm.`:'Bấm lên hình để chọn '+({vert:'đỉnh',edge:'cạnh',face:'mặt'}[selMode]||'')+'. Alt + kéo để xoay khung nhìn.';
 for(const b of $('selModes').querySelectorAll('[data-mode]'))b.setAttribute('aria-pressed',String(b.dataset.mode===selMode));}
function partOf(o){return sel?.part??o.part.steps.find(s=>['base','revolve','sweep'].includes(s.op))?.id;}
function needFaces(){if(!sel||!sel.faces.size){status('Hãy chọn ít nhất một mặt trước (chế độ Mặt).',true);return false;}return true;}
function modelPanel(o){
 selInfo();drawOverlay(o);
 const ol=$('steps');ol.replaceChildren();for(const s of o.part.steps){const li=elem('li',[s.op,s.id||s.part||s.sel||'',s.shape||'',s.distance??s.amount??s.width??s.deg??s.count??s.levels??s.thickness??'',s.by?'['+[].concat(s.by).join(', ')+']':'',s.mat?'· '+s.mat:''].filter(x=>x!=='').join(' '));ol.append(li);}
 ol.scrollTop=ol.scrollHeight;
 const pal=$('palette');pal.replaceChildren();
 const swatch=(name,color,label)=>{const b=button('',null,()=>{if(!needFaces())return;addSteps([...selSteps(),{op:'material',sel:'s_'+stepNo(o.part.steps),mat:name}],'Đã sơn vùng chọn bằng '+label+'.',true);});b.style.cssText=`width:26px;height:22px;padding:0;background:${color}`;b.title='Sơn vùng chọn: '+label;pal.append(b);};
 swatch('m_'+o.id,o.color,'màu chính');for(const [k,v] of Object.entries(doc.palette||{}))swatch('p_'+k,v.color,k);
 const other=$('otherObj');other.replaceChildren();for(const x of doc.objects.filter(x=>x.id!==o.id)){const q=elem('option',x.label);q.value=x.id;other.append(q);}
 $('combine').disabled=!other.childElementCount;
}
function partSteps(x,prefix,mat){
 // đổi hình khác trong bản vẽ thành bước dựng để ghép vào vật đang chọn (mat: vật liệu còn tồn tại sau khi hình kia được gộp)
 const id=prefix,q=x.part;let st;
 if(q.kind==='model'){const ren=new Map();st=clone(q.steps).map(s=>{const c={...s};for(const k of ['id','part','a','b','to','sel','as','sides']){if(typeof c[k]==='string'){if(!ren.has(c[k]))ren.set(c[k],prefix+'_'+c[k]);c[k]=ren.get(c[k]);}}if(Array.isArray(c.parts))c.parts=c.parts.map(n=>ren.get(n)||n);if(c.mat==='m_'+x.id)c.mat=mat;return c;});
  const roots=[...new Set(st.filter(s=>['base','revolve','sweep','merge'].includes(s.op)||(s.op==='boolean'&&s.id)).map(s=>s.id))];return {steps:st,parts:roots};}
 if(q.kind==='box')st=[{op:'base',id,shape:'box',size:q.size,mat}];
 else if(q.kind==='revolve')st=[{op:'revolve',id,profile:q.profile,mat}];
 else if(q.kind==='sweep')st=[{op:'sweep',id,path:q.path,radius:q.radius,closed:!!q.closed,mat}];
 else if(q.kind==='profile')st=[{op:'base',id,shape:'profile',outline:q.points,depth:q.depth,mat},{op:'move',part:id,by:[0,0,0]}];
 else throw Error('Hình «'+x.label+'» (nối tiết diện) chưa đổi được thành bước dựng; dùng Dựng tự do để làm lại.');
 return {steps:st,parts:[id]};
}
$('selModes').onclick=e=>{const m=e.target.dataset.mode;if(m===undefined)return;selMode=m||null;if(!selMode)sel=null;selInfo();drawOverlay(get());};
$('selAll').onclick=()=>{const o=get();if(!solved)return;const name=partOf(o),M=solved.parts.get(name);if(!M)return;sel={part:name,faces:new Set(M.f.keys()),verts:new Set(M.v.keys())};selInfo();drawOverlay(o);};
$('selNone').onclick=()=>{sel=null;selInfo();drawOverlay(get());};
$('ops').onclick=e=>{
 const op=e.target.dataset.op,o=get();if(!op||!o)return;const v=+$('opVal').value,axis=$('opAxis').value,sid='s_'+stepNo(o.part.steps),part=partOf(o);
 const S=()=>selSteps();
 try{switch(op){
  case 'extrude':if(!needFaces())return;addSteps([...S(),{op:'extrude',sel:sid,distance:v||.1}],'Đã đùn mặt '+(v||.1)+' m (bước «extrude»).',true);break;
  case 'inset':if(!needFaces())return;addSteps([...S(),{op:'inset',sel:sid,amount:Math.abs(v)||.05}],'Đã thu mặt vào (bước «inset»).',true);break;
  case 'remove':if(!needFaces())return;addSteps([...S(),{op:'remove',sel:sid}],'Đã khoét bỏ mặt đã chọn (bước «remove»).');break;
  case 'bevel':addSteps([{op:'bevel',part,width:Math.abs(v)||.01}],'Đã vát mọi cạnh của «'+part+'» (bước «bevel»).');break;
  case 'cut':addSteps([{op:'cut',part,axis,count:Math.max(1,Math.round(Math.abs(v))||1)}],'Đã cắt '+(Math.round(Math.abs(v))||1)+' đường theo trục '+axis+' (bước «cut»).');break;
  case 'subdivide':addSteps([{op:'subdivide',part,levels:Math.min(2,Math.max(1,Math.round(Math.abs(v))||1))}],'Đã chia mịn (bước «subdivide»).');break;
  case 'solidify':addSteps([{op:'solidify',part,thickness:Math.abs(v)||.02}],'Đã làm dày thành (bước «solidify»).');break;
  case 'move':{const by=[0,0,0];by['xyz'.indexOf(axis)]=v;addSteps(sel?[...S(),{op:'move',sel:sid,by}]:[{op:'move',part,by}],'Đã dời theo trục '+axis+' (bước «move»).',true);break;}
  case 'scale':{const by=[1,1,1];by['xyz'.indexOf(axis)]=Math.abs(v)||1;addSteps(sel?[...S(),{op:'scale',sel:sid,by}]:[{op:'scale',part,by}],'Đã co giãn theo trục '+axis+' (bước «scale»).',true);break;}
  case 'rotate':addSteps(sel?[...S(),{op:'rotate',sel:sid,axis,deg:v}]:[{op:'rotate',part,axis,deg:v}],'Đã xoay '+v+'° quanh trục '+axis+' (bước «rotate»).',true);break;
  case 'mirror':addSteps([{op:'mirror',part,axis}],'Đã thêm nửa đối xứng theo trục '+axis+' (bước «mirror»).');break;
  case 'array':addSteps([{op:'array',part,count:Math.max(2,Math.round(Math.abs(v))||4),deg:360/(Math.max(2,Math.round(Math.abs(v))||4)),axis}],'Đã lặp quanh trục '+axis+' (bước «array»).');break;
 }}catch(err){status(err.message,true);}
};
$('addPart').onclick=()=>{const o=get();if(!o)return;const sh=$('addShape').value,n=o.part.steps.filter(s=>['base','revolve','sweep'].includes(s.op)).length,id='bp'+n,main=o.part.steps.find(s=>['base','revolve','sweep'].includes(s.op))?.id,mat='m_'+o.id;
 const size={box:{size:[.3,.3,.3]},cylinder:{r:.12,h:.3},cone:{r:.15,h:.3},sphere:{r:.15},torus:{R:.18,r:.04}}[sh];
 addSteps([{op:'base',id,shape:sh,...size,mat},{op:'join',part:id,to:sel?.part??main,from:'bottom',at:'top'}],'Đã thêm bộ phận «'+id+'» và nối lên mặt trên (bước «base» + «join»). Dời/xoay nó bằng các nút bên trên.');};
$('combine').onclick=()=>{const o=get(),x=doc.objects.find(q=>q.id===$('otherObj').value);if(!o||!x)return;const mode=$('boolMode').value,before=state();
 try{const prefix='g'+stepNo(o.part.steps),main=partOf(o);
  // Cộng/nối: giữ màu của hình kia (thêm vào bảng vật liệu nếu khác màu); khoét/giao: thành lỗ mang vật liệu của chính vật này.
  let mat='m_'+o.id;if((mode==='union'||mode==='merge')&&(x.color!==o.color||x.finish!==o.finish)){doc.palette=doc.palette||{};let k=Object.entries(doc.palette).find(([,v])=>v.color===x.color&&v.finish===x.finish)?.[0];if(!k){let n=1;while(doc.palette['mau'+n])n++;k='mau'+n;doc.palette[k]={finish:x.finish,color:x.color};}mat='p_'+k;}
  const {steps,parts:ps}=partSteps(x,prefix,mat);
  const me=placement(o),it=placement(x),dx=it.at[0]-me.at[0],dz=it.at[2]-me.at[2],c=Math.cos(-me.yaw),sn=Math.sin(-me.yaw),rel=[dx*c+dz*sn,it.at[1]-me.at[1],-dx*sn+dz*c],rot=(it.yaw-me.yaw)*180/Math.PI;
  let root=ps.at(-1);if(ps.length>1){steps.push({op:'merge',id:prefix+'_all',parts:ps});root=prefix+'_all';}
  if(Math.abs(rot)>.01)steps.push({op:'rotate',part:root,axis:'y',deg:rot,pivot:[0,0,0]});steps.push({op:'move',part:root,by:rel});
  steps.push(mode==='merge'?{op:'merge',id:prefix+'_m',parts:[main,root]}:{op:'boolean',a:main,b:root,mode});
  o.part.steps.push(...steps);doc.objects=doc.objects.filter(q=>q.id!==x.id);sel=null;transact(before,{union:'Đã cộng khối',subtract:'Đã khoét bằng',intersect:'Đã lấy phần giao với',merge:'Đã nối liền với'}[mode]+' «'+x.label+'» (bước «'+(mode==='merge'?'merge':'boolean')+'»).');}
 catch(err){copySnapshot(before);status(err.message,true);}};
$('addMat').onclick=()=>mutate(()=>{doc.palette=doc.palette||{};let k=1;while(doc.palette['mau'+k])k++;doc.palette['mau'+k]={finish:$('newFinish').value,color:$('newColor').value};},'Đã thêm màu vào bảng vật liệu; chọn mặt rồi bấm ô màu để sơn.');
$('popStep').onclick=()=>{const o=get();if(!o||o.part.steps.length<2){status('Vật cần ít nhất một bước tạo hình.',true);return;}mutate(()=>{o.part.steps.pop();sel=null;},'Đã bỏ bước cuối.');};
// Mẫu của tôi: lưu vật tự dựng để dùng lại (chỉ lưu trên máy này, không có mẫu dựng sẵn nào khác)
const TPL='live3d.myTemplates';
const tplList=()=>{try{return JSON.parse(localStorage.getItem(TPL)||'[]');}catch{return [];}};
function tplMenu(){const s=$('templates');s.replaceChildren(elem('option','— chọn mẫu đã lưu —'));s.firstChild.value='';for(const [i,t] of tplList().entries()){const q=elem('option',t.name);q.value=String(i);s.append(q);}}
$('saveTpl').onclick=()=>{const o=get();if(!o)return;const name=o.label; /* tên mẫu = tên đối tượng (sửa ở ô Tên đối tượng) */const list=tplList().filter(t=>t.name!==name);list.push({name:name.slice(0,55),color:o.color,finish:o.finish,part:JSON.parse(JSON.stringify(o.part).split('"m_'+o.id+'"').join('"m__self"')),palette:doc.palette||{}});localStorage.setItem(TPL,JSON.stringify(list.slice(-60)));tplMenu();download(name.replace(/[^\p{L}\d -]/gu,'').trim().replace(/ +/g,'-')+'.l3d-template.json',list.at(-1));status('Đã lưu mẫu «'+name+'» (trong máy và tệp tải về).');};
$('templates').onchange=()=>{const t=tplList()[+$('templates').value];$('templates').value='';if(!t)return;mutate(()=>{const id=reserve();doc.palette={...(t.palette||{}),...(doc.palette||{})};doc.objects.push({id,label:t.name,at:[doc.objects.length*.85,0,0],yaw:0,color:t.color,finish:t.finish,part:JSON.parse(JSON.stringify(t.part).split('"m__self"').join('"m_'+id+'"'))});active=id;sel=null;},'Đã đặt mẫu «'+t.name+'» vào bản vẽ.');};
tplMenu();
window.addEventListener('keydown',e=>{if(['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName)||get()?.part.kind!=='model')return;const k=e.key.toLowerCase();
 if(k==='1')$('selModes').querySelector('[data-mode="vert"]').click();if(k==='2')$('selModes').querySelector('[data-mode="edge"]').click();if(k==='3')$('selModes').querySelector('[data-mode="face"]').click();
 if(['x','y','z'].includes(k)&&!e.ctrlKey&&!e.metaKey){const s=$('dragAxis');s.value=s.value===k?'':k;status(s.value?'Kéo theo trục '+k.toUpperCase()+'.':'Kéo tự do.');if(pickDrag?.last)pickMove(pickDrag.last);}
 if(k==='e')$('ops').querySelector('[data-op="extrude"]').click();if(k==='i')$('ops').querySelector('[data-op="inset"]').click();if(k==='escape')$('selNone').click();});

// ===== Xem cảnh Live3D, kể cả trận đánh có diễn biến: cùng sơ đồ trận (unitAt, slot) mà bộ render dùng =====
let scenes=[],sceneIdx=0,battleG=null,playing=false,lastT=0;
$('openScene').onclick=()=>$('sceneFile').click();
$('sceneFile').onchange=async()=>{const f=$('sceneFile').files[0];$('sceneFile').value='';if(!f)return;
 try{if(f.size>25e6)throw Error('Tệp quá lớn.');const j=JSON.parse(await f.text());scenes=(j.scenes||[j]).filter(s=>s?.nativeStage);if(!scenes.length)throw Error('Tệp không có cảnh dựng kiểu mới (nativeStage).');
  const sl=$('sceneSel');sl.replaceChildren();scenes.forEach((s,i)=>{const q=elem('option',(i+1)+'. '+(s.title||'Cảnh'));q.value=i;sl.append(q);});openScene(0);}
 catch(e){status('Không mở cảnh: '+e.message,true);}};
$('sceneSel').onchange=()=>openScene(+$('sceneSel').value);
$('closeScene').onclick=()=>{sceneMode=null;playing=false;$('sceneBar').hidden=true;for(const o of [...view.children].filter(o=>o!==grid&&o!==overlay))view.remove(o);grid.visible=true;renderAll();center(null);};
$('play').onclick=()=>{playing=!playing;$('play').textContent=playing?'❚❚ Dừng':'▶ Chạy';lastT=performance.now();if(playing)requestAnimationFrame(tick);};
$('timeP').oninput=()=>showTime(+$('timeP').value);
let sceneApi=null;
function openScene(i){
 sceneIdx=i;const sc=scenes[i],st=sc.nativeStage;sceneMode=sc;clearOverlay();
 for(const o of [...view.children].filter(o=>o!==grid&&o!==overlay)){view.remove(o);o.traverse(q=>{q.geometry?.dispose();});}
 grid.visible=false;
 try{checkNativeScene(st.layout?compileNativeLayout(st):st,(sc.actors||[]).map(a=>a.id));}catch(e){status('Cảnh '+(i+1)+' chưa dựng được: '+e.message,true);}
 try{sceneApi=buildNativeScene(view,renderer,st.layout?compileNativeLayout(st):st,(sc.actors||[]).map(a=>a.id));}catch(e){status(e.message,true);return;}
 battleG=new T.Group();battleG.name='battle preview';view.add(battleG);
 const cam=st.cameras?.[0];if(cam){pivot.set(...cam.target);const d=new T.Vector3(...cam.eye).sub(pivot);distance=d.length();angle=Math.atan2(d.x,d.z);elev=Math.asin(d.y/distance);}
 $('sceneBar').hidden=false;$('modelSection').hidden=true;$('timeP').value=0;showTime(0);
 status(st.battle?'Cảnh có trận đánh: kéo thanh thời gian hoặc bấm Chạy để xem từng đơn vị đi, bắn, ngã đúng mốc lời kể.':'Cảnh không có trận đánh; xoay khung để xem từ mọi góc.');
}
function tick(now){if(!playing||!sceneMode)return;const secs=sceneMode.nativeStage.battle?.seconds??((sceneMode.t1??14)-(sceneMode.t0??0)),p=Math.min(100,+$('timeP').value+(now-lastT)/1000/secs*100);lastT=now;$('timeP').value=p;showTime(p);if(p>=100){playing=false;$('play').textContent='▶ Chạy';return;}requestAnimationFrame(tick);}
function showTime(p){
 const st=sceneMode?.nativeStage,b=st?.battle;if(!battleG)return;for(const c of [...battleG.children]){battleG.remove(c);c.geometry?.dispose();}
 sceneApi?.update?.(0,p/100*(b?.seconds??14),camera,p/100);
 if(!b){$('sceneInfo').textContent='';updateView();return;}
 const H=(x,z)=>sceneApi?.hgt?sceneApi.hgt(x,z):0,col={a:0xd04a3a,b:0x3a7bd0},lines=[];const said=[];
 const pos=new Map();for(const u of b.units)pos.set(u.id,unitAt(u,p));
 for(const u of b.units){
  const s=pos.get(u.id),tgt=s.key.target&&pos.get(s.key.target),yaw=tgt?Math.atan2(tgt.x-s.x,tgt.z-s.z):(s.to?Math.atan2(s.to.at[0]-s.x,s.to.at[1]-s.z):0);
  const lost=u.keys.filter(k=>k.p<=p&&k.losses).reduce((a,k)=>a+k.losses,0),n=u.count??1,air=u.kind==='helicopter';
  for(let j=0;j<n;j++){const [ox,oz]=slot(u,j,n,yaw),x=s.x+ox,z=s.z+oz,y=H(x,z)+(air?(u.altitude??25):0),dead=j>=n-lost;
   const g=u.kind==='infantry'?new T.CylinderGeometry(.25,.3,dead?.5:(s.key.do==='prone'?.45:1.7),8):new T.BoxGeometry(air?3:2.6,air?1.6:1.6,air?8:5.5);
   const m=new T.Mesh(g,new T.MeshStandardMaterial({color:dead?0x3b3b3b:col[u.side]??0xaaaaaa,roughness:.6}));m.position.set(x,y+(u.kind==='infantry'?(dead?.25:(s.key.do==='prone'?.22:.85)):.8),z);if(dead)m.rotation.z=Math.PI/2;m.rotation.y=yaw;battleG.add(m);
   if(s.key.do==='fire'&&tgt&&!dead&&j%2===0)lines.push(x,y+1.4,z,tgt.x+(Math.random()-.5)*4,H(tgt.x,tgt.z)+1,tgt.z+(Math.random()-.5)*4);}
  if(s.key.line)said.push(`${u.label||u.id}: ${s.key.do}`);
 }
 if(lines.length){const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(lines,3));battleG.add(new T.LineSegments(g,new T.LineBasicMaterial({color:0xffe08a})));}
 for(const e of b.events||[])if(p>=e.p&&p<e.p+6){const k=(p-e.p)/6,m=new T.Mesh(new T.SphereGeometry((e.radius??6)*(.3+k),16,10),new T.MeshBasicMaterial({color:e.kind==='napalm'?0xff7a1a:e.kind==='smoke'?0xbbbbbb:0xffb347,transparent:true,opacity:.55*(1-k)}));m.position.set(e.at[0],H(e.at[0],e.at[1])+1,e.at[1]);battleG.add(m);said.push(e.kind);}
 const secs=b.seconds??14;$('sceneInfo').textContent=`Mốc ${p.toFixed(1)} / 100 (giây ${(p/100*secs).toFixed(1)} / ${secs}) · `+b.units.map(u=>`${u.label||u.id}: ${pos.get(u.id).key.do}`).join(' · ');
 updateView();
}

renderAll();status('Bản vẽ trống. Chọn một công cụ ở bên trái; không dùng mẫu cảnh có sẵn.');
// Móc kiểm thử tự động (chỉ đọc): đổi điểm trên hình đang sửa sang toạ độ màn hình để bộ kiểm bấm chuột như người dùng.
globalThis.__workshop={view(a,e,d,t){angle=a;elev=e;distance=d;if(t)pivot.set(...t);updateView();},mode(m){selMode=m;if(!m)sel=null;selInfo();drawOverlay(get());},get doc(){return clone(doc);},get selection(){return sel&&{part:sel.part,faces:[...sel.faces],verts:[...sel.verts]};},get solved(){return solved;},
 screen(p){overlay.updateMatrixWorld(true);const v=overlay.localToWorld(new T.Vector3(...p)).project(camera),r=renderer.domElement.getBoundingClientRect();return [r.left+(v.x+1)/2*r.width,r.top+(1-v.y)/2*r.height];}};
