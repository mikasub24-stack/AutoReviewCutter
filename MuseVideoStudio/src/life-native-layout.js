// Data-only geometry compiler. This creates scene geometry and staging
// references, not a dictionary of whole-scene templates.
const idPattern=/^[a-z][a-z0-9_]{0,23}$/;
const fail=(id,msg)=>{throw new Error('Bố cục Live3D · '+id+': '+msg);};
const finite=(value,lo,hi,id)=>Number.isFinite(value)&&value>=lo&&value<=hi?value:fail(id,'giá trị ngoài giới hạn '+lo+'–'+hi);
const nvec=(v,len,max,id)=>Array.isArray(v)&&v.length===len?v.map(x=>finite(x,-max,max,id)):fail(id,'cần '+len+' tọa độ');
const size=(v,len,min,max,id)=>Array.isArray(v)&&v.length===len?v.map(x=>finite(x,min,max,id)):fail(id,'kích thước chưa hợp lệ');
const own=(o,k)=>Object.hasOwn(o,k);
const modAngle=r=>Math.atan2(Math.sin(r),Math.cos(r));
const directions={origin:[0,0,0],front:[0,0,1],back:[0,0,-1],right:[1,0,0],left:[-1,0,0],top:[0,1,0]};
const rotate=([x,y,z],yaw)=>[Math.cos(yaw)*x+Math.sin(yaw)*z,y,-Math.sin(yaw)*x+Math.cos(yaw)*z];
const add=(a,b)=>a.map((x,i)=>x+b[i]);
const SAFE_PART=new Set(['box','sphere','cylinder','profile','beam','ribbon','groundcover','grove','shelter','watercraft','bridge','planks','planter','seedling','vessel','sweep','loft','paving','revolve','terraces','model']);
const objectData=o=>o&&typeof o==='object'&&!Array.isArray(o);

/* Núi, đồi, vách, tuyết viết thành hình con: dựng bằng địa hình (terrain.features, terrain.snow) thay vì chặn cả video */
const LANDISH=/terrain|landform|height|mountain|peak|ridge|hill|cliff|crag|slope|range|summit|massif|mound|knoll|bluff|escarp|n[uú]i|đồi|vách|đỉnh/i;
const SNOWISH=/snow|tuyết|winter|\bice\b|icy|frost|glacier|bang/i;
function compileNativeLayout(stage, opts={}) {
  const strict=opts&&opts.strict===true, quiet=opts&&opts.quiet===true, land=[], notes=[], landed=[]; let snow=0, relief=0;
  if(!objectData(stage)||!own(stage,'layout'))return stage;
  const spec=stage.layout;
  if(!objectData(spec)||!Array.isArray(spec.nodes)||!spec.nodes.length||spec.nodes.length>25)fail('layout','cần từ 1 đến 25 thành phần');
  for(const key of Object.keys(spec))if(!['nodes','shots','cast','required'].includes(key))fail('layout','không hỗ trợ «'+key+'»');
  const pending=new Map(), out=[...(Array.isArray(stage.objects)?stage.objects:[])], built=new Map(), visiting=new Set();
  for(const node of spec.nodes){
    if(!objectData(node)||typeof node.id!=='string'||!idPattern.test(node.id)||pending.has(node.id))fail('layout','tên thành phần không hợp lệ hoặc bị trùng');
    if(!['part','wall','stairs','roof','row','grid','cabinet'].includes(node.kind)&&(strict||typeof node.id!=='string'))fail(node.id,'chưa có cách dựng «'+node.kind+'»');
    if(own(node,'at')===own(node,'near'))fail(node.id,'chọn đúng một cách đặt: at hoặc near');
    pending.set(node.id,node);
  }
  const emitted=new Set(out.map(x=>x?.id));
  function put(n,tail,origin,heading,base,offset=[0,0,0],rotation=0){
    const id=tail?n.id+'_'+tail:n.id;
    if(emitted.has(id))fail(n.id,'trùng tên hình '+id);
    emitted.add(id);
    out.push({...base,id,at:add(origin,rotate(offset,heading)),yaw:modAngle(heading+rotation)});
    if(out.length>110)fail(n.id,'vượt 110 đối tượng trong một cảnh; hãy tách cảnh');
  }
  const frame=(n,origin,yaw)=>({
    origin,yaw,focus:origin,span:[1,1,1],sockets:{},
    at(v){return add(origin,rotate(v,yaw));},
    mark(name,v){this.sockets[name]=this.at(v);},
  });
  function socket(name,space) {
    if(!objectData(space)||typeof space.on!=='string')fail(name,'điểm tham chiếu thiếu on');
    const n=visit(space.on), k=space.socket??'origin';
    if(!own(n.sockets,k)&&!own(directions,k))fail(name,'không tìm thấy điểm «'+k+'» trên '+space.on);
    const p=own(n.sockets,k)?n.sockets[k]:n.at(directions[k].map((v,i)=>v*n.span[i]*.5));
    return {p:add(p,rotate(nvec(space.offset??[0,0,0],3,90,name),n.yaw)),yaw:n.yaw};
  }
  function originFor(n){
    if(own(n,'at'))return {p:nvec(n.at,3,100,n.id),yaw:finite(n.yaw??0,-6.283,6.283,n.id)};
    const q=socket(n.id,n.near);return {p:q.p,yaw:modAngle(q.yaw+finite(n.yaw??0,-6.283,6.283,n.id))};
  }
  const box=(n,r,key,at,dims,mat,options={})=>put(n,key,r.origin,r.yaw,{kind:'box',size:dims,mat,...options},at);
  function wall(n,r){
    const [w,h,d]=size(n.size,3,.06,52,n.id);
    if(!Array.isArray(n.openings)||n.openings.length>7)fail(n.id,'tối đa 7 lỗ mở; dùng [] nếu tường kín');
    const skin=n.siding;
    if(skin!=null&&(!objectData(skin)||!['vertical','horizontal'].includes(skin.direction)))fail(n.id,'siding cần direction vertical hoặc horizontal');
    if(skin&&(typeof skin.mat!=='string'||!skin.mat))fail(n.id,'siding cần vật liệu');
    const pitch=skin?finite(skin.pitch??.21,.085,.55,n.id):0;
    if(skin&&Math.ceil((skin.direction==='vertical'?w:h)/pitch)>150)fail(n.id,'tối đa 150 hàng ván trên một tường');
    const mf0=stage.materials&&objectData(stage.materials[n.mat])?stage.materials[n.mat].finish:null;
    const ashlar=!skin&&mf0==='stone'&&n.style!=='block'&&d>=.2&&d<=5&&h<=14;
    const panel=(key,at,dims)=>{
      /* tường đá có cửa: trụ, bậu, lanh tô xây bằng đá khối đẽo xếp hàng, không phải tấm hộp in vân */
      if(ashlar&&dims[0]>=.2&&dims[1]>=.15){put(n,key,r.origin,r.yaw,{kind:'beam',style:'ashlar',from:[at[0]-dims[0]/2,at[1],at[2]],to:[at[0]+dims[0]/2,at[1],at[2]],width:dims[1],thick:dims[2],mat:n.mat});return;}
      const axis=skin?.direction==='vertical'?0:1;
      const skinData=skin?{wallSiding:{direction:skin.direction,pitch,mat:skin.mat,phase:at[axis],face:skin.face??'front'}}:{};
      box(n,r,key,at,dims,n.mat,skinData);
    };
    /* tường đá kín (không cửa, không ốp ván) dựng thành tường đá khan xếp từng tảng, không phải một khối hộp trơn */
    const mf=stage.materials&&objectData(stage.materials[n.mat])?stage.materials[n.mat].finish:null;
    if(!n.openings.length&&!skin&&mf==='stone'&&h>=.4&&h<=4.5&&d>=.4&&d<=3&&n.style!=='block'){
      put(n,'stones',r.origin,r.yaw,{kind:'beam',style:'stones',from:[-w/2,h/2,0],to:[w/2,h/2,0],width:h,thick:d,mat:n.mat});
      r.span=[w,h,d];r.focus=r.at([0,h*.48,0]);r.mark('front',[0,h*.42,d/2]);r.mark('top',[0,h,0]);return;
    }
    let edge=-w/2;
    const openings=n.openings.map(o=>{
      if(!objectData(o)||typeof o.id!=='string'||!idPattern.test(o.id)||!['rect','arch'].includes(o.kind))fail(n.id,'cửa chưa có hình hợp lệ');
      const x=finite(o.x,-w/2,w/2,'vị trí cửa'), wid=finite(o.width,.24,w,'bề rộng cửa'), y=finite(o.bottom??0,0,h-.12,'cốt cửa'), hi=finite(o.height,.3,h,'chiều cao cửa');
      if(x-wid/2<=-w/2+.025||x+wid/2>=w/2-.025||y+hi>=h-.045)fail(n.id,'cửa chạm hoặc vượt mép tường: '+o.id);
      if(o.kind==='arch'&&hi<wid/2+.10)fail(n.id,'vòm thấp hơn cung vòm: '+o.id);
      return {...o,x,wid,y,hi};
    }).sort((a,b)=>a.x-b.x);
    const ids=new Set();
    for(let j=0;j<openings.length;j++){
      const o=openings[j],l=o.x-o.wid/2,t=o.x+o.wid/2,top=o.y+o.hi;
      if(ids.has(o.id)||l-edge<.018)fail(n.id,'cửa đè nhau hoặc trùng tên: '+o.id);
      ids.add(o.id);
      panel('pier'+j,[(edge+l)/2,h/2,0],[l-edge,h,d]);
      if(o.y>.018)panel('sill'+j,[o.x,o.y/2,0],[o.wid,o.y,d]);
      if(o.kind==='rect')panel('lintel'+j,[o.x,(top+h)/2,0],[o.wid,h-top,d]);
      else{
        const rad=o.wid/2, spring=top-rad;
        const curve=(radius,N)=>Array.from({length:N+1},(_,i)=>{
          const f=Math.PI-i*Math.PI/N;
          return [o.x+radius*Math.cos(f),spring+radius*Math.sin(f)];
        });
        const pts=[...curve(rad,14),[t,h],[l,h]];
        put(n,'crown'+j,r.origin,r.yaw,{kind:'profile',points:pts,depth:d,mat:n.mat},[0,0,-d/2]);
        if(n.trim){
          const a=finite(n.trimWidth??.12,.025,.45,n.id),inner=curve(rad,14),outer=curve(rad+a,14).reverse();
          const casing=[...inner,...outer];
          put(n,'rim'+j,r.origin,r.yaw,{kind:'profile',points:casing,depth:.11,mat:n.trim},[0,0,d/2-.006]);
        }
      }
      if(o.frame!=null){
        const f=o.frame;
        if(!objectData(f)||o.kind!=='rect'||typeof f.mat!=='string'||!f.mat)fail(n.id,'khung chỉ dùng cho cửa chữ nhật và cần vật liệu');
        const b=finite(f.width??.08,.025,Math.min(.19,o.wid*.22,o.hi*.22),n.id);
        const z=b*.3, dz=d+.036, prefix='j'+j+'_';
        box(n,r,prefix+'left',[l+b*.5,o.y+o.hi*.5,z],[b,o.hi,dz],f.mat);
        box(n,r,prefix+'right',[t-b*.5,o.y+o.hi*.5,z],[b,o.hi,dz],f.mat);
        box(n,r,prefix+'head',[o.x,top-b*.5,z],[o.wid-2*b,b,dz],f.mat);
        if(f.sill??(o.y>.02))box(n,r,prefix+'sill',[o.x,o.y+b*.5,z],[o.wid-2*b,b,dz],f.mat);
        const bars=finite(f.bars??0,0,4,n.id);
        if(!Number.isInteger(bars)||(bars&&o.y<.16))fail(n.id,'nan khung chỉ dùng cho cửa sổ, tối đa 4');
        for(let i=0;i<bars;i++)box(n,r,prefix+'bar'+i,[l+b+(o.wid-2*b)*(i+1)/(bars+1),o.y+o.hi*.5,z],[b*.57,o.hi-2*b,dz*.69],f.mat);
      }
      r.mark('opening_'+o.id,[o.x,o.y,0]);r.mark('center_'+o.id,[o.x,o.y+o.hi*.48,d/2]);
      edge=t;
    }
    const end=w/2-edge;
    panel('pier_end',[(edge+w/2)/2,h/2,0],[end,h,d]);
    /* tường thành, tường cổng (đá, cao, có cổng vòm hoặc tên là thành/pháo đài): răng cưa bậc kiểu Ba Tư trên đỉnh */
    if(ashlar&&h>=3.2&&w>=4&&(openings.some(o=>o.kind==='arch')||/city|fort|rampart|battlement|citadel|gate|thành|lũy|thanh_/i.test(n.id))&&n.crenel!==false){
      const k=Math.max(2,Math.min(10,Math.floor((w-.4)/1.4))),pitch=(w-.4)/k,mw=Math.min(1.1,pitch*.58),x0=-(k-1)*pitch/2,md=Math.min(d*.5,.7),mz=d/2-md/2;   /* tối đa 10 răng: tường dài thì răng thưa ra, không vượt số hình của cảnh */
      for(let i=0;i<k;i++){const x=x0+i*pitch;
        put(n,'merlon'+i,r.origin,r.yaw,{kind:'beam',style:'ashlar',from:[x-mw/2,h+.25,mz],to:[x+mw/2,h+.25,mz],width:.5,thick:md,mat:n.mat});
        put(n,'merlon'+i+'_cap',r.origin,r.yaw,{kind:'beam',style:'ashlar',from:[x-mw*.3,h+.68,mz],to:[x+mw*.3,h+.68,mz],width:.36,thick:md*.85,mat:n.mat});}
      put(n,'walkway',r.origin,r.yaw,{kind:'beam',style:'ashlar',from:[-w/2,h+.1,-md/2],to:[w/2,h+.1,-md/2],width:.2,thick:Math.max(.2,d-md),mat:n.mat});
    }
    r.span=[w,h,d];r.focus=r.at([0,h*.48,0]);
    r.mark('front',[0,h*.42,d/2]);r.mark('top',[0,h,0]);
  }
  function stairs(n,r){
    const [w,rise,run]=size(n.size,3,.16,30,n.id);
    const k=finite(n.treads,2,16,n.id);if(!Number.isInteger(k))fail(n.id,'số bậc phải nguyên');
    if(rise/k>.6||run/k<.11)fail(n.id,'hình bậc quá hẹp hoặc quá cao');
    const riseStep=rise/k,tread=run/k;
    for(let i=0;i<k;i++){
      const height=(i+1)*riseStep;
      box(n,r,'step'+i,[0,height/2,(i+.5)*tread],[w,height,tread],n.mat,{walkSurface:true});
      if(n.trim)box(n,r,'lip'+i,[0,height-.03,i*tread+.037],[w+.012,.055,.079],n.trim);
    }
    r.span=[w,rise,run];r.focus=r.at([0,rise*.45,run*.5]);r.mark('base',[0,0,0]);r.mark('landing',[0,rise,run]);
  }
  function roof(n,r){
    const [w,rise,l]=size(n.size,3,.12,45,n.id),h=w/2,t=finite(n.skin??.065,.02,.32,n.id),s=Math.hypot(h,rise),a=Math.atan2(rise,h);
    // Parallel sloping panes: true 3D surfaces and a visible ridge, not
    // a prebuilt house scene. Can reuse the same roof over unrelated layouts.
    if(n.surface!=null&&!['tile','thatch'].includes(n.surface))fail(n.id,'mái chỉ hỗ trợ ngói hoặc tranh');
    const skin=n.surface?{roofSkin:n.surface}:{};
    box(n,r,'east',[h/2,rise/2,0],[s,t,l],n.mat,{roll:-a,...skin});
    box(n,r,'west',[-h/2,rise/2,0],[s,t,l],n.mat,{roll:a,...skin});
    if(n.trim){
      box(n,r,'ridge',[0,rise+.045,0],[.12,.10,l+.10],n.trim);
      const nR=finite(n.ribs??5,2,12,n.id);if(!Number.isInteger(nR))fail(n.id,'số xà phải nguyên');
      for(let i=0;i<nR;i++)for(const sign of [-1,1]){
        const z=-l/2+i*l/(nR-1);
        box(n,r,'rib'+i+(sign<0?'l':'r'),[sign*h/2,rise/2+.035,z],[s+.06,.10,.105],n.trim,{roll:-sign*a});
      }
    }
    if(n.endMat){
      const pts=[[-h,0],[h,0],[0,rise]];
      for(const [name,z] of [['gable_a',-l/2+.09],['gable_b',l/2-.15]])
        put(n,name,r.origin,r.yaw,{kind:'profile',points:pts,depth:.083,mat:n.endMat},[0,0,z]);
    }
    r.span=[w,rise,l];r.focus=r.at([0,rise*.45,0]);r.mark('ridge',[0,rise,0]);
  }
  function row(n,r){
    if(!objectData(n.part)||!['box','cylinder','sphere','planter','seedling'].includes(n.part.kind))fail(n.id,'dãy cần có một hình con');
    const k=finite(n.count,2,16,n.id);if(!Number.isInteger(k))fail(n.id,'số hình trong dãy phải nguyên');
    const to=nvec(n.to,3,65,n.id),dims=size(n.part.size,3,.025,28,n.id);
    if(Math.hypot(...to)<.12)fail(n.id,'dãy không có chiều dài');
    for(let i=0;i<k;i++)put(n,'piece'+i,r.origin,r.yaw,{...n.part,size:dims},to.map(v=>v*i/(k-1)));
    r.span=to.map((v,i)=>Math.abs(v)+dims[i]);r.focus=r.at(to.map(v=>v*.5));r.mark('end',to);
  }
  // Two-axis repetition for pier footings, porch beams, paving or plant beds.
  // An omitted cell remains physically empty; it is not an invisible collider.
  function grid(n,r){
    if(!objectData(n.part)||!['box','cylinder','planter','seedling'].includes(n.part.kind))fail(n.id,'lưới cần một hình con');
    const dimensions=size(n.part.size,3,.025,28,n.id);
    const count=nvec(n.count,2,8,n.id);
    if(count.some(k=>k<2||!Number.isInteger(k))||count[0]*count[1]>32)fail(n.id,'lưới cần 2–8 ô mỗi trục, tối đa 32 ô');
    const u=nvec(n.u,3,25,n.id),v=nvec(n.v,3,25,n.id);
    const area=Math.hypot(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]);
    if(area<.025)fail(n.id,'hai trục lưới không được song song');
    if(n.skip!=null&&!Array.isArray(n.skip))fail(n.id,'skip phải là danh sách ô trống');
    const skip=new Set((n.skip??[]).map(x=>{
      const [i,j]=nvec(x,2,8,n.id);
      if(!Number.isInteger(i)||!Number.isInteger(j)||i<0||j<0||i>=count[0]||j>=count[1])fail(n.id,'ô trống nằm ngoài lưới');
      return i+','+j;
    }));
    if(skip.size>=count[0]*count[1])fail(n.id,'lưới không còn ô nào');
    const local=(i,j)=>u.map((a,k)=>i*a+j*v[k]);
    for(let i=0;i<count[0];i++)for(let j=0;j<count[1];j++){
      if(skip.has(i+','+j))continue;
      const suffix='c'+i+'_'+j, offset=local(i,j);
      put(n,suffix,r.origin,r.yaw,{...n.part,size:dimensions},offset);
      r.mark('cell_'+i+'_'+j,offset);
    }
    r.focus=r.at(local((count[0]-1)/2,(count[1]-1)/2));
    r.mark('end',local(count[0]-1,count[1]-1));
    r.span=dimensions.map((a,k)=>a+Math.abs(u[k])*(count[0]-1)+Math.abs(v[k])*(count[1]-1));
  }
  function part(n,r){
    if(!objectData(n.part)||!SAFE_PART.has(n.part.kind)){
      const said=[n.id,n.kind,n.part?.kind,n.part?.mat,n.part?.label].filter(x=>typeof x==='string').join(' ');
      if(strict)fail(n.id,'hình con «'+(n.part?.kind??n.kind)+'» chưa hỗ trợ; núi, đồi, vách đèo dựng bằng terrain.features (ridge/hill) và tuyết phủ dùng terrain.snow 0–1, không làm hình con. Hình con chỉ dùng: '+[...SAFE_PART].join(', '));
      return landFallback(n,r,said);
    }
    if(own(n.part,'at')||own(n.part,'yaw')||own(n.part,'id'))fail(n.id,'đặt vị trí ở node, không đặt trong part');
    put(n,'',r.origin,r.yaw,n.part);
    if(Array.isArray(n.part.size)&&n.part.size.length===3)r.span=size(n.part.size,3,.015,80,n.id);
    r.focus=r.origin;
    // The drawing tools use their authored local vertices as placement bounds,
    // so a camera or another new piece can attach without a guessed unit cube.
    const q=n.part;
    if(q.kind==='paving'){r.mark('top',[0,0,0]);r.mark('bottom',[0,-q.size[1],0]);}
    if(q.kind==='revolve'&&Array.isArray(q.profile)&&q.profile.length>1&&q.profile.length<=24&&q.profile.every(a=>Array.isArray(a)&&a.length===2&&a.every(Number.isFinite))){
      const top=q.profile.at(-1)[1],bottom=q.profile[0][1],radius=Math.max(...q.profile.map(a=>a[0]));
      r.span=[radius*2,top-bottom,radius*2];r.focus=r.at([0,(top+bottom)/2,0]);
      r.mark('top',[0,top,0]);r.mark('bottom',[0,bottom,0]);
      r.mark('left',[-radius,(top+bottom)/2,0]);r.mark('right',[radius,(top+bottom)/2,0]);
    }
    if(q.kind==='sweep'||q.kind==='loft'){
      const pts=q.kind==='sweep'&&Array.isArray(q.path)&&q.path.length<=20?q.path:
        q.kind==='loft'&&Array.isArray(q.sections)&&q.sections.length<=9?q.sections.flatMap(s=>Array.isArray(s?.rim)&&s.rim.length<=18?s.rim.map(p=>Array.isArray(p)?[p[0],s.y,p[1]]:[]):[]):[];
      if(pts.length&&pts.every(p=>Array.isArray(p)&&p.length===3&&p.every(x=>Number.isFinite(x)&&Math.abs(x)<=12))){
        const pad=q.kind==='sweep'&&Number.isFinite(q.radius)?Math.min(.35,Math.max(0,q.radius)):0;
        const lo=[0,1,2].map(a=>Math.min(...pts.map(p=>p[a]))-pad),hi=[0,1,2].map(a=>Math.max(...pts.map(p=>p[a]))+pad);
        const c=lo.map((x,i)=>(x+hi[i])*.5);
        r.span=lo.map((x,i)=>hi[i]-x);r.focus=r.at(c);
        for(const [k,axis,edge] of [['top',1,hi],['bottom',1,lo],['left',0,lo],['right',0,hi],['front',2,hi],['back',2,lo]]){
          const p=[...c];p[axis]=edge[axis];r.mark(k,p);
        }
        if(q.kind==='sweep'){r.mark('start',pts[0]);r.mark('end',pts.at(-1));}
      }
    }
  }
  function cabinet(n,r){
    const [w,h,d]=size(n.size,3,.35,9,n.id);
    const t=finite(n.thickness??.035,.018,Math.min(.09,w*.1,h*.1,d*.14),n.id);
    if(!Array.isArray(n.bays)||!n.bays.length||n.bays.length>4)fail(n.id,'tủ cần 1–4 khoang theo chiều ngang');
    if(typeof n.mat!=='string'||!n.mat)fail(n.id,'tủ thiếu vật liệu');
    const cover=n.topMat??n.mat, front=n.frontMat??n.mat, pull=n.pullMat;
    if(n.edgeProfile!==undefined&&n.edgeProfile!=='eased')fail(n.id,'edgeProfile chỉ nhận eased');
    const finish=(dims,radius)=>n.edgeProfile==='eased'?{edgeRadius:Math.min(radius,...dims.map(x=>x*.40))}:undefined;
    const shaped=(key,at,dims,mat,radius)=>box(n,r,key,at,dims,mat,finish(dims,radius));
    const cell=(w-(n.bays.length+1)*t)/n.bays.length, high=h-2*t;
    if(cell<.20||high<.26)fail(n.id,'khoang tủ quá nhỏ');
    shaped('cap',[0,h-t*.5,0],[w+.038,t,d+.040],cover,.015);
    box(n,r,'base',[0,t*.5,0],[w,t,d],n.mat);
    box(n,r,'back',[0,h*.5,-d*.5+t*.5],[w,h-2*t,t],n.mat);
    for(let k=0;k<=n.bays.length;k++)box(n,r,'side'+k,[-w*.5+t*.5+k*(cell+t),h*.5,0],[t,high,d],n.mat);
    for(let c=0;c<n.bays.length;c++){
      const bay=n.bays[c];
      if(!Array.isArray(bay)||!bay.length||bay.length>4)fail(n.id,'mỗi khoang cần 1–4 tầng');
      const tall=(high-t*(bay.length-1))/bay.length,x=-w*.5+t+cell*.5+c*(cell+t);
      if(tall<.15)fail(n.id,'tầng tủ thấp hơn 15 cm');
      for(let j=0;j<bay.length;j++){
        const o=bay[j], tag=c+'_'+j, y=t+j*(tall+t), z0=d*.5, cy=y+tall*.5;
        if(!objectData(o)||!['open','door','drawer'].includes(o.kind))fail(n.id,'tầng tủ cần open, door hoặc drawer');
        if(j)box(n,r,'shelf'+tag,[x,y-t*.5,0],[cell,t,d-t*.5],n.mat);
        r.mark('shelf_'+tag,[x,y,.01]);
        if(o.kind==='open'){
          if(o.extend!=null)fail(n.id,'extend chỉ dùng cho ngăn kéo');
          continue;
        }
        if(o.kind==='door'&&o.extend!=null)fail(n.id,'extend chỉ dùng cho ngăn kéo');
        const extension=finite(o.extend??0,0,d*.67,n.id+' .extend');
        if(o.kind==='drawer'&&extension>0){
          const dd=d-t*2.25, ww=cell-.022, dy=Math.min(tall*.52,.23), z=z0-dd*.5+extension;
          if(dd<.17||dy<t*1.5)fail(n.id,'khay kéo quá nhỏ');
          const btm=y+.018;
          box(n,r,'tray'+tag,[x,btm+t*.5,z],[ww,t,dd],n.mat);
          for(const k of [-1,1])box(n,r,'edge'+tag+(k<0?'l':'r'),[x+k*(ww-t)*.5,btm+dy*.5,z],[t,dy,dd],n.mat);
          box(n,r,'tail'+tag,[x,btm+dy*.5,z-dd*.5+t*.5],[ww-2*t,dy,t],n.mat);
          r.mark('tray_'+tag,[x,btm+t,z+dd*.15]);
        }
        shaped('front'+tag,[x,cy,z0+extension+.009],[cell-.014,tall-.014,t],front,.012);
        // Recessed decorative face is separated from the edge and the pull.
        if(o.kind==='door')shaped('inset'+tag,[x,cy,z0+.016+t*.5],[cell*.80,tall*.80,.018],n.mat,.006);
        if(pull){
          const pw=Math.min(.34,cell*.55), hh=Math.min(.033,tall*.17), py=o.kind==='door'?y+tall*.67:cy, pz=z0+extension+.052+t*.5;
          shaped('pull'+tag,[x,py,pz],[pw,hh,.033],pull,.011);
          for(const k of [-1,1])box(n,r,'stem'+tag+(k<0?'l':'r'),[x+k*pw*.43,py,pz-.023],[.035,hh,.055],pull);
        }
      }
    }
    r.span=[w,h,d];r.focus=r.at([0,h*.53,0]);r.mark('worktop',[0,h,0]);
  }
  function landFallback(n,r,said){
    const sz=Array.isArray(n.part?.size)&&n.part.size.length===3&&n.part.size.every(Number.isFinite)?n.part.size:Array.isArray(n.size)&&n.size.length===3&&n.size.every(Number.isFinite)?n.size:null;
    const isSnow=SNOWISH.test(said), isLand=LANDISH.test(said);
    if(isSnow)snow=Math.max(snow,isLand?.8:.6);
    const sub=n.part&&Array.isArray(n.part.features)?n.part.features.filter(f=>objectData(f)&&['hill','basin','ridge'].includes(f.kind)&&Array.isArray(f.center)&&f.center.length===2&&f.center.every(Number.isFinite)&&Array.isArray(f.radius)&&f.radius.length===2&&f.radius.every(Number.isFinite)&&Number.isFinite(f.height)):[];
    if(sub.length){   /* lớp địa hình viết lồng trong hình con (kind "terrain"): ghép đúng từng dãy núi vào địa hình chung, dời theo chỗ đặt */
      for(const f of sub){const c=add(r.origin,rotate([f.center[0],0,f.center[1]],r.yaw));
        land.push({kind:f.kind,center:[Math.max(-90,Math.min(90,c[0])),Math.max(-90,Math.min(90,c[2]))],radius:f.radius.map(v=>Math.max(1.5,Math.min(70,Math.abs(v)))),height:Math.max(.1,Math.min(35,Math.abs(f.height))),yaw:modAngle(r.yaw+(Number.isFinite(f.yaw)?f.yaw:0))});}
      if(Number.isFinite(n.part.relief))relief=Math.max(relief,Math.min(18,n.part.relief));
      const top=Math.max(...sub.map(f=>Math.abs(f.height)));r.span=[40,top,40];r.focus=r.at([0,top*.6,0]);r.mark('top',[0,top,0]);
    }else if(isLand){
      const w=sz?Math.abs(sz[0]):40,h=sz?Math.abs(sz[1]):22,d=sz?Math.abs(sz[2]):60,c=r.origin;
      land.push({kind:/hill|mound|knoll|đồi/i.test(said)&&!/ridge|range|cliff|vách|dãy/i.test(said)?'hill':'ridge',center:[Math.max(-90,Math.min(90,c[0])),Math.max(-90,Math.min(90,c[2]))],
        radius:[Math.max(1.5,Math.min(70,w/2)),Math.max(1.5,Math.min(70,d/2))],height:Math.max(.5,Math.min(35,h)),yaw:modAngle(r.yaw)});
      r.span=[w,h,d];r.focus=r.at([0,h*.6,0]);r.mark('top',[0,h,0]);
    }
    if(!isSnow&&!isLand&&!sub.length)notes.push(n.id);else landed.push(n.id);
    if(!quiet&&typeof console!=='undefined')console.warn('Bố cục Live3D · '+n.id+': hình con «'+(n.part?.kind??n.kind)+'» chưa hỗ trợ, '+(isLand||isSnow||sub.length?'dựng bằng địa hình':'bỏ qua')+'.');
  }
  function visit(id){
    if(built.has(id))return built.get(id);
    if(visiting.has(id))fail(id,'vòng lặp tham chiếu bố cục');
    const n=pending.get(id);if(!n)fail(id,'không có thành phần này');
    visiting.add(id);const q=originFor(n),r=frame(n,q.p,q.yaw);
    ({wall,stairs,roof,row,grid,part,cabinet}[n.kind]||part)(n,r);
    visiting.delete(id);built.set(id,r);return r;
  }
  for(const id of pending.keys())visit(id);
  if(spec.required!==undefined){
    if(!Array.isArray(spec.required)||spec.required.length>18)fail('layout.required','cần danh sách tên thành phần');
    for(const id of spec.required)if(!pending.has(id)&&!emitted.has(id))fail(id,'chi tiết bắt buộc chưa có hình');
  }


  let cameras=stage.cameras;
  if(spec.shots!==undefined){
    if(cameras!==undefined||!Array.isArray(spec.shots)||!spec.shots.length||spec.shots.length>10)fail('máy quay','dùng shots hoặc cameras, không trộn cả hai');
    cameras=spec.shots.map((q,i)=>{
      if(!objectData(q)||typeof q.focus!=='string')fail('máy quay '+i,'chưa có điểm lấy hình');
      const f=visit(q.focus), kind=q.angle??'quarter';
      const angles={front:[0,.38,1],quarter:[.69,.43,1],reverse:[-.78,.50,1],overhead:[.49,1.25,.60]};
      if(!own(angles,kind))fail('máy quay '+i,'góc chưa hỗ trợ');
      const scale=finite(q.distance??Math.max(3.8,Math.max(f.span[0],f.span[2])*1.02),1.1,69,'khoảng máy');
      const [x,y,z]=angles[kind],focus=q.socket?socket(q.focus,{on:q.focus,socket:q.socket}).p:f.focus;
      const aim=add(focus,rotate(nvec(q.targetOffset??[0,0,0],3,40,'nhìn'),f.yaw));
      const eye=q.eyeFrom?socket('chỗ đặt máy',q.eyeFrom).p:add(aim,rotate([x*scale,y*scale,z*scale],f.yaw));
      return {p:q.p??(i?i*25:0),eye,target:aim,fov:q.fov??42,cut:q.cut===true,...(q.clearSight===true?{clearSight:true,focusId:q.focus}: {}),
        ...(q.trackActor!==undefined?{trackActor:q.trackActor}:{}),...(q.frame!==undefined?{frame:q.frame}: {})};
    });
  }

  let blocking=stage.blocking;
  if(spec.cast!==undefined){
    if(blocking!==undefined||!objectData(spec.cast))fail('nhân vật','dùng cast hoặc blocking, không trộn cả hai');
    blocking=Object.fromEntries(Object.entries(spec.cast).map(([id,ks])=>{
      if(!idPattern.test(id)||!Array.isArray(ks)||!ks.length||ks.length>14)fail(id,'mốc nhân vật chưa hợp lệ');
      return [id,ks.map(k=>{
        if(!objectData(k)||!k.near)fail(id,'chưa có điểm đứng');
        const p=socket(id,k.near);
        // Explicit vertical authoring: x/z follow the geometric reference;
        // py is the authored foot-level override for the existing rig.
        return {p:k.p??0,at:[p.p[0],finite(k.baseY??0,-20,20,id),p.p[2]],yaw:modAngle((k.faceForward===true?p.yaw:0)+finite(k.yaw??0,-6.28,6.28,id)),pose:k.pose??'stand',face:k.face??'neutral',...(own(k,'gazeAt')?{gaze:socket(id+' .gazeAt',k.gazeAt).p}:{})};
      })];
    }));
  }
  const {layout,...rest}=stage;
  if(land.length||snow||relief){
    const t={...(rest.terrain||{})};
    if(land.length)t.features=[...(Array.isArray(t.features)?t.features:[]),...land].slice(0,16);
    if(snow)t.snow=Math.max(Number(t.snow)||0,snow);
    if(relief)t.relief=Math.max(Number(t.relief)||0,relief);
    if(land.length&&!(Number(t.rock)>=.3))t.rock=.55;
    rest.terrain=t;
  }
  if(opts&&objectData(opts.report)){opts.report.landed=landed.slice();opts.report.skipped=notes.slice();}
  return {...rest,objects:out,cameras,blocking};
}

// Lệnh vẽ cũ hay viết núi, đồi, tuyết thành một hình con (kind "terrain", "mountain"...). Viết lại cho đúng:
// chuyển chúng vào terrain.features / terrain.snow / terrain.relief và bỏ nút đó khỏi layout,
// để lệnh gửi sang Live3D toàn là thứ dựng được thật. Nút nào còn được nút khác dựa vào thì giữ nguyên.
function liftLandNodes(stage){
  if(!objectData(stage)||!objectData(stage.layout)||!Array.isArray(stage.layout.nodes))return {stage,moved:[],skipped:[]};
  const report={};let built;
  try{built=compileNativeLayout(stage,{quiet:true,report});}catch(e){return {stage,moved:[],skipped:[]};}
  const moved=report.landed||[];if(!moved.length)return {stage,moved:[],skipped:report.skipped||[]};
  const keep=stage.layout.nodes.filter(n=>!moved.includes(n&&n.id));
  const rest=JSON.stringify({nodes:keep,shots:stage.layout.shots,cameras:stage.cameras,blocking:stage.blocking});
  if(moved.some(id=>rest.includes('"'+id+'"')))return {stage,moved:[],skipped:report.skipped||[]};
  const layout={...stage.layout,nodes:keep};
  if(Array.isArray(layout.required))layout.required=layout.required.filter(id=>!moved.includes(id));   /* núi đã thành địa hình, vẫn có trong cảnh */
  if(!keep.length){   /* layout chỉ có núi: bỏ hẳn layout, giữ máy quay đã dựng */
    if(!built.cameras?.length)return {stage,moved:[],skipped:report.skipped||[]};
    const {layout:_,...bare}=stage;return {stage:{...bare,terrain:built.terrain,cameras:built.cameras},moved,skipped:report.skipped||[]};
  }
  return {stage:{...stage,terrain:built.terrain,layout},moved,skipped:report.skipped||[]};
}


if(typeof module==='object'&&module.exports)module.exports={compileNativeLayout,liftLandNodes};
else globalThis.Live3DLayout=Object.freeze({compileNativeLayout,liftLandNodes});
