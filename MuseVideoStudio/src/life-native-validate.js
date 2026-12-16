const die = (p) => { throw new Error('Dựng cảnh 3D: ' + p); };
const number = (x,min,max,p) => Number.isFinite(x)&&x>=min&&x<=max?x:die(p);
const vec = (a,n,lo,hi,p) => Array.isArray(a)&&a.length===n?a.map(v=>number(v,lo,hi,p)):die(p);
const color = (v,p) => typeof v==='string'&&/^#[a-f\d]{6}$/i.test(v)?v:die(p);
const kinds=new Set(['box','cylinder','sphere','profile','planks','beam','grove','ribbon','groundcover','bridge','shelter','watercraft','planter','seedling','vessel','sweep','loft','paving','revolve']);
const finishes=new Set(['wood','stone','ground','fabric','metal','water','leaf','glass','matte','brick']);

function checkNativeScene(s, actorIds=[]) {
  if (!s || s.version!==1) die('version phải là 1');
  const allowed = new Set(['version','seed','terrain','materials','objects','cameras','light','blocking','period','actorFinish','actorMotion']);
  for(const k of Object.keys(s)) if(!allowed.has(k)) die('không hỗ trợ thuộc tính '+k);
  number(s.seed??23,0,2147483647,'seed');
  if (s.period !== undefined) checkPeriodBrief(s.period, actorIds);
  const mats=s.materials;
  if(!mats||typeof mats!=='object'||Array.isArray(mats)||Object.keys(mats).length>24) die('materials');
  let craftCount=0;
  for(const [id,m] of Object.entries(mats)){
    if(!/^[a-z][a-z0-9_]{0,35}$/.test(id)||!finishes.has(m?.finish))die('vật liệu '+id);
    color(m.color,'màu '+id);
    if(Object.hasOwn(m,'craft')){
      const match=(['terracotta','glazed_clay'].includes(m.craft)&&['matte','stone'].includes(m.finish))||(m.craft==='aged_brass'&&m.finish==='metal');
      if(!match||Object.hasOwn(m,'surface')||++craftCount>8)die('vật liệu '+id+'.craft: loại không hợp lệ hoặc vượt tối đa 8');
    }
    if(Object.hasOwn(m,'surface')){
      const q=m.surface;
      if(!q||typeof q!=='object'||Array.isArray(q)||!['brick','stone','matte'].includes(m.finish)
        ||!['stone_wall_03','castle_brick_broken_06','broken_brick_wall'].includes(q.asset))die('vật liệu '+id+'.surface');
      number(q.meters,.45,5,'vật liệu '+id+'.surface.meters');
      number(q.relief??.65,0,1.25,'vật liệu '+id+'.surface.relief');
    }
  }
  const needMat=id=>{if(!Object.hasOwn(mats,id))die('vật liệu chưa tạo: '+id);};
  if(!s.terrain)die('thiếu terrain');
  vec(s.terrain.size,2,4,180,'terrain.size'); number(s.terrain.relief??0,0,18,'terrain.relief');
  number(s.terrain.height??0,-12,12,'terrain.height');needMat(s.terrain.mat);if(mats[s.terrain.mat].surface)die('địa hình dùng terrain.texture, không dùng surface');
  if(s.terrain.landform!=null&&!['plain','ridge','dunes','coast'].includes(s.terrain.landform))die('địa hình chưa hỗ trợ');
  if(s.terrain.features!=null){
    if(!Array.isArray(s.terrain.features)||s.terrain.features.length>16)die('terrain.features');
    for(const z of s.terrain.features){
      if(!['hill','basin','ridge'].includes(z?.kind))die('dạng đồi/thung lũng chưa hỗ trợ');
      vec(z.center,2,-90,90,'tọa độ đồi');vec(z.radius,2,1.5,70,'bề rộng đồi');
      number(z.height,.1,35,'độ cao đồi');number(z.yaw??0,-6.284,6.284,'góc dãy đồi');
    }
  }

  if(!Array.isArray(s.objects)||!s.objects.length||s.objects.length>110)die('objects: cần 1–110 đối tượng');
  if(s.terrain.grassMosaic!==undefined){
    const q=s.terrain.grassMosaic;
    if(!q||typeof q!=='object'||Array.isArray(q)||!Array.isArray(q.covers)||!q.covers.length||q.covers.length>12||
      new Set(q.covers).size!==q.covers.length||q.covers.some(id=>typeof id!=='string'||!s.objects.some(o=>o?.id===id&&o.kind==='groundcover'&&Array.isArray(o.patches)&&o.patches.length)))die('terrain.grassMosaic.covers cần 1–12 vùng groundcover có patches');
    number(q.strength??.86,.15,1,'terrain.grassMosaic.strength');
  }
  if(s.terrain.texture!=null&&!['forest_ground_04','leafy_grass','brown_mud_02','coast_sand_01','dry_ground_01'].includes(s.terrain.texture))die('terrain.texture chưa hỗ trợ');
  const shore=s.terrain.shoreline;
  if(shore!=null){
    if(typeof shore!=='object'||Array.isArray(shore)||typeof shore.water!=='string')die('shoreline.water phải là ID mặt nước');
    const ribbon=s.objects.find(o=>o?.id===shore.water);
    if(ribbon?.kind!=='ribbon'||mats[ribbon.mat]?.finish!=='water'||ribbon.roll)die('shoreline phải trỏ đúng dải nước không nghiêng');
    number(shore.slope,.65,5,'độ rộng bờ sông');number(shore.rise,.15,2.8,'độ cao bờ sông');
    number(shore.variation??.15,0,.48,'độ lượn bờ sông');
  }
  const ids=new Set();
  for(const [i,o] of s.objects.entries()){
    const p='đối tượng '+(i+1);
    if(!o||typeof o.id!=='string'||! /^[a-z][a-z0-9_]{0,35}$/.test(o.id)||ids.has(o.id)||!kinds.has(o.kind))die(p+' không hợp lệ hoặc dạng hình chưa hỗ trợ');
    ids.add(o.id);needMat(o.mat);
    if(mats[o.mat].surface&&!['box','profile'].includes(o.kind))die(p+'.surface chỉ dùng hộp và biên dạng đùn');
    vec(o.at??[0,0,0],3,-120,120,p+'.at');
    number(o.yaw??0,-6.284,6.284,p+'.yaw');
    if(o.roll!=null)number(o.roll,-1.57,1.57,p+'.roll');
    if(o.walkSurface!=null&&(o.kind!=='box'||typeof o.walkSurface!=='boolean'))die(p+'.walkSurface');
    if(o.wallSiding!=null){
      const d=o.wallSiding;
      if(o.kind!=='box'||typeof d!=='object'||Array.isArray(d)||!['vertical','horizontal'].includes(d.direction)||!['front','back','both'].includes(d.face))die(p+'.wallSiding');
      needMat(d.mat);number(d.pitch,.085,.55,p+'.wallSiding.pitch');number(d.phase,-54,54,p+'.wallSiding.phase');
      const axis=d.direction==='vertical'?0:1;
      if(!Array.isArray(o.size)||Math.ceil(o.size[axis]/d.pitch)>150)die(p+'.wallSiding: quá 150 hàng');
    }
    if(o.groundSupport!=null&&(typeof o.groundSupport!=='boolean'||o.kind!=='cylinder'||o.roll))die(p+'.groundSupport chỉ dùng cho trụ thẳng');
    if(o.roofSkin!=null&&(o.kind!=='box'||!['tile','thatch'].includes(o.roofSkin)))die(p+'.roofSkin');
    if(o.kind==='box'||o.kind==='sphere'||o.kind==='cylinder')vec(o.size,3,.015,80,p+'.size');
    if(o.edgeRadius!==undefined){
      if(o.kind!=='box'||o.walkSurface||o.roofSkin||o.footing)die(p+'.edgeRadius: chỉ dùng hộp trang trí');
      number(o.edgeRadius,.001,Math.min(.04,...o.size.map(d=>d*.40)),p+'.edgeRadius');
    }
    if(o.kind==='seedling'||o.kind==='planter')vec(o.size,3,.055,4,p+'.size');
    if(o.kind==='sweep'){
      if(!Array.isArray(o.path)||o.path.length<2||o.path.length>20)die(p+'.path: cần 2–20 điểm');
      if(o.closed!==undefined&&typeof o.closed!=='boolean')die(p+'.closed');
      if(o.closed&&o.path.length<4)die(p+'.path: đường khép kín cần ít nhất 4 điểm');
      number(o.radius,.003,.35,p+'.radius');
      for(let i=0;i<o.path.length;i++){
        const here=vec(o.path[i],3,-12,12,p+'.path');
        if(i&&Math.hypot(...here.map((x,k)=>x-o.path[i-1][k]))<.004)die(p+'.path: hai điểm liên tiếp trùng nhau');
      }
      if(o.closed&&Math.hypot(...o.path[0].map((x,k)=>x-o.path.at(-1)[k]))<.004)die(p+'.path: không lặp điểm đầu khi closed');
    }
    if(o.kind==='revolve'){
      if(!Array.isArray(o.profile)||o.profile.length<2||o.profile.length>24)die(p+'.profile: cần 2–24 mốc [bán kính, cao độ]');
      for(const [j,a] of o.profile.entries()){
        if(!Array.isArray(a)||a.length!==2)die(p+'.profile: mỗi mốc [bán kính, cao độ]');
        number(a[0],.035,8,p+'.profile.radius');number(a[1],-8,8,p+'.profile.y');
        if(j&&a[1]-o.profile[j-1][1]<.009)die(p+'.profile: cao độ phải tăng');
      }
      if(o.wall!==undefined){
        number(o.wall,.006,Math.min(.22,...o.profile.map(a=>a[0]*.54)),p+'.wall');
        if(o.profile[1][1]-o.profile[0][1]<o.wall*.63)die(p+'.wall: lớp đáy quá dày với mốc thứ hai');
      }
    }
    if(o.kind==='loft'){
      if(o.rounded!==undefined&&typeof o.rounded!=='boolean')die(p+'.rounded cần true hoặc false');
      if(!Array.isArray(o.sections)||o.sections.length<2||o.sections.length>9)die(p+'.sections: cần 2–9 tiết diện');
      if(o.wall!==undefined)number(o.wall,.005,.10,p+'.wall');
      const count=o.sections[0]?.rim?.length;
      if(!Number.isInteger(count)||count<3||count>18)die(p+'.rim: cần 3–18 đỉnh mỗi tiết diện');
      const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
      for(const [i,r] of o.sections.entries()){
        if(!r||!Array.isArray(r.rim)||r.rim.length!==count)die(p+'.rim: các tiết diện phải cùng số đỉnh');
        const y=number(r.y,-12,12,p+'.sections.y');
        if(i&&y-o.sections[i-1].y<.004)die(p+'.sections.y phải tăng');
        const pts=r.rim.map(x=>vec(x,2,-12,12,p+'.rim'));
        if(o.wall!==undefined){
          const c=[0,1].map(k=>pts.reduce((sum,x)=>sum+x[k],0)/count);
          for(let j=0;j<count;j++){
            const a=pts[j],b=pts[(j+1)%count],d=cross(a,b,c)/Math.hypot(b[0]-a[0],b[1]-a[1]);
            if(!Number.isFinite(d)||o.wall>=d*.65)die(p+'.wall quá dày so với lòng vật');
          }
          if(i===1&&r.y-o.sections[0].y<o.wall*.5)die(p+'.wall cần đủ chỗ cho đáy');
        }
        for(let j=0;j<count;j++){
          const a=pts[j],b=pts[(j+1)%count];
          // Every other vertex must lie strictly on the same side of this edge.
          // This enforces convex, simple CCW rims and rejects crossed contours.
          for(let m=0;m<count;m++)if(m!==j&&m!==(j+1)%count&&cross(a,b,pts[m])<1e-7)die(p+'.rim phải lồi, theo thứ tự ngược kim đồng hồ trên mặt phẳng x/z');
        }
      }
    }
    if(o.kind==='vessel'){
      vec(o.size,3,.075,2,p+'.size');
      if(!['bowl','kettle'].includes(o.style))die(p+'.style: bowl hoặc kettle');
      if(o.trimMat!=null)needMat(o.trimMat);
    }
    if(o.kind==='shelter'||o.kind==='watercraft'){
      vec(o.size,3,.25,28,p+'.size');
      if(o.kind==='shelter'&&!['house','stiltHouse','tent','hammock'].includes(o.style))die(p+'.style');
      if(o.kind==='shelter'&&o.roof!=null&&!['tile','thatch','slate'].includes(o.roof))die(p+'.roof');
      if(o.kind==='shelter'&&o.architecture!==undefined){
        const q=o.architecture;
        if(!q||typeof q!=='object'||Array.isArray(q)||!['house','stiltHouse'].includes(o.style)||
          Object.keys(q).some(k=>!['country','region','period','wall','entry','porch','pitch'].includes(k)))die(p+'.architecture');
        for(const k of ['country','region','period'])if(typeof q[k]!=='string'||!q[k].trim()||q[k].length>65)die(p+'.architecture.'+k);
        if(!['plaster','timberBoards','stoneCourses','woven'].includes(q.wall)||!['lattice','postDoor','tallWindows'].includes(q.entry)||typeof q.porch!=='boolean')die(p+'.architecture.wall/entry/porch');
        number(q.pitch,.20,.63,p+'.architecture.pitch');
        if(o.style==='stiltHouse'&&q.pitch>=.54)die(p+'.architecture.pitch: không đủ chiều cao vách cho sàn cao');
      }
      if(o.kind==='watercraft'&&!['woodenBoat','raft','cargo'].includes(o.style))die(p+'.style');
    }
    if(o.kind==='profile'){
      if(!Array.isArray(o.points)||o.points.length<3||o.points.length>32)die(p+'.points');
      for(const v of o.points)vec(v,2,-50,50,p+'.points');
      number(o.depth,.015,40,p+'.depth');
    }
    if(o.kind==='planks'||o.kind==='beam'||o.kind==='bridge'){
      vec(o.from,3,-80,80,p+'.from');vec(o.to,3,-80,80,p+'.to');
      if(Math.hypot(...o.from.map((v,i)=>v-o.to[i]))<.2)die(p+': đầu cuối trùng nhau');
      number(o.width,.06,30,p+'.width');number(o.thick,.015,5,p+'.thick');
      if(o.kind==='bridge'&&!['bamboo','iron','log'].includes(o.style))die(p+': cầu tre, cầu sắt hoặc cầu độc mộc');
      if(o.kind==='planks'){
        if(!Number.isInteger(o.count)||o.count<2||o.count>100)die(p+'.count');
        if(o.missing!=null&&(!Array.isArray(o.missing)||o.missing.some(v=>!Number.isInteger(v)||v<0||v>=o.count)))die(p+'.missing');
      }
    }
    if(o.kind==='ribbon'){
      if(!Array.isArray(o.path)||o.path.length<2||o.path.length>18)die(p+'.path');
      for(const v of o.path)vec(v,3,-90,90,p+'.path');
      number(o.width,.3,28,p+'.width');
      if(o.edge!==undefined&&(o.edge!=='dirt'||mats[o.mat].finish!=='ground'||o.roll||o.yaw||o.motion))die(p+'.edge: dirt chỉ dùng cho lối đất cố định theo nền');
    }
    if(o.kind==='grove'){
      if(o.growth!=null&&!['broadleaf','pine','palm','shrub','bamboo','nua'].includes(o.growth))die(p+'.growth');
      vec(o.area,2,.6,130,p+'.area');vec(o.height,2,.12,20,p+'.height');needMat(o.trunk);
      if(!Number.isInteger(o.count)||o.count<1||o.count>370||o.height[0]>o.height[1])die(p+'.count/height');
      if(['bamboo','nua'].includes(o.growth)&&o.count>55)die(p+'.count: tối đa 55 bụi tre/nứa trong một vùng');
      if(o.avoid!=null){
        if(!Array.isArray(o.avoid)||o.avoid.length>20)die(p+'.avoid');
        for(const v of o.avoid){vec(v,4,-130,130,p+'.avoid');if(v[0]>=v[2]||v[1]>=v[3])die(p+'.avoid');}
      }
    }
    if(o.kind==='paving'){
      vec(o.size,3,.035,24,p+'.size');
      number(o.size[1],.035,.18,p+'.depth');
      vec(o.tile,2,.11,1.2,p+'.tile');
      const cols=Math.ceil(o.size[0]/o.tile[0]),rows=Math.ceil(o.size[2]/o.tile[1]);
      if(cols<2||rows<2||(cols+1)*rows>2200)die(p+'.tile: lưới gạch cần ít nhất 2×2, tối đa 2.200 viên');
      number(o.joint,.003,Math.min(.032,o.tile[0]*.12,o.tile[1]*.12),p+'.joint');
      if(!['grid','staggered'].includes(o.pattern))die(p+'.pattern');
      if(o.wear!==undefined)number(o.wear,0,.85,p+'.wear');
      needMat(o.jointMat);
      if(mats[o.jointMat].surface||o.motion||o.roll)die(p+': sân lát cố định, ron không dùng surface');
    }
    if(o.kind==='groundcover'){
      if(o.growth!==undefined&&o.growth!=='wild')die(p+'.growth: cỏ chỉ nhận wild');
      vec(o.area,2,.4,100,p+'.area');vec(o.height,2,.035,1.25,p+'.height');
      if(!Number.isInteger(o.count)||o.count<8||o.count>3000||o.height[0]>o.height[1])die(p+'.count/height');
      if(o.avoid!=null){if(!Array.isArray(o.avoid)||o.avoid.length>20)die(p+'.avoid');for(const v of o.avoid)vec(v,4,-130,130,p+'.avoid');}
      if(o.patches!==undefined){
        if(!Array.isArray(o.patches)||!o.patches.length||o.patches.length>14)die(p+'.patches: 1–14 mảng');
        for(const q of o.patches){
          if(!q||typeof q!=='object')die(p+'.patches');
          vec(q.center,2,-50,50,p+'.patches.center');vec(q.radius,2,.2,35,p+'.patches.radius');
          if(q.center.some((x,i)=>Math.abs(x)>o.area[i]/2))die(p+'.patches.center phải nằm trong vùng cỏ');
          number(q.density??1,.12,1,p+'.patches.density');
        }
        for(const v of o.avoid||[]) if(v[0]>=v[2]||v[1]>=v[3])die(p+'.avoid');
      }
      if((o.yaw??0)!==0)die(p+': bố trí cỏ bằng vùng trục x,z');
    }
    if(o.motion!=null) checkKeys(o.motion, p+'.motion', k=>{vec(k.at,3,-100,100,p+'.motion.at');number(k.yaw??o.yaw??0,-6.284,6.284,p+'.motion.yaw');});
  }
  for(const o of s.objects)if(o.kind==='watercraft' && o.waterAnchor!=null){
    if(!s.objects.some(x=>x.id===o.waterAnchor&&x.kind==='ribbon'&&mats[x.mat]?.finish==='water'))die('thuyền phải trỏ tới mặt nước đã tạo: '+o.id);
  }
  if(Object.hasOwn(s,'actorMotion')&&!['natural','legacy'].includes(s.actorMotion))die('actorMotion chỉ nhận natural hoặc legacy');
  if(Object.hasOwn(s,'actorFinish')&&s.actorFinish!=='textured')die('actorFinish chỉ nhận textured');
  if(!s.light)die('thiếu light');
  color(s.light.sky,'màu trời');color(s.light.key,'màu đèn');color(s.light.fill,'màu sáng phụ');
  vec(s.light.sun,3,-120,120,'light.sun');number(s.light.strength??2.2,.2,4,'light.strength');
  if(s.light.atmosphere!==undefined){
    const l=s.light.atmosphere;
    if(!l||typeof l!=='object'||Array.isArray(l)||Object.keys(l).some(k=>!['mode','coverage','seed'].includes(k))||
        !['broken','overcast','dawn'].includes(l.mode))die('light.atmosphere: broken, overcast hoặc dawn');
    if(l.coverage!==undefined)number(l.coverage,0.1,.93,'light.atmosphere.coverage');
    if(l.seed!==undefined&&(!Number.isInteger(l.seed)||l.seed<0||l.seed>2147483647))die('light.atmosphere.seed');
  }
  if(s.light.breeze!==undefined)number(s.light.breeze,0,1,'light.breeze');
  if(s.light.fog!=null)number(s.light.fog,10,140,'light.fog');
  if(s.light.bounce!=null)number(s.light.bounce,.02,2.5,'light.bounce');
  if(Object.hasOwn(s.light,'fillSpot')){
    const f=s.light.fillSpot;
    if(!f||typeof f!=='object'||Array.isArray(f))die('light.fillSpot chưa hợp lệ');
    const at=vec(f.at,3,-110,110,'light.fillSpot.at'), aim=vec(f.aim,3,-110,110,'light.fillSpot.aim');
    const range=number(f.range??6,1,15,'light.fillSpot.range'), dist=Math.hypot(...aim.map((x,i)=>x-at[i]));
    if(dist<.35||dist>range*.85)die('light.fillSpot cần điểm hướng tới trong vùng sáng');
    number(f.intensity,1,90,'light.fillSpot.intensity');number(f.angle??32,14,60,'light.fillSpot.angle');
    number(f.softness??.78,.45,1,'light.fillSpot.softness');color(f.color,'light.fillSpot.color');
  }
  if(s.light.practicals!=null){
    if(!Array.isArray(s.light.practicals)||s.light.practicals.length>8)die('tối đa 8 nguồn sáng trong cảnh');
    if(s.light.practicals.filter(l=>l?.shadow===true).length>1)die('light.practicals: chỉ một đèn hắt bóng');
    for(const l of s.light.practicals){
      if(l?.shadow!==undefined&&typeof l.shadow!=='boolean')die('light.practicals.shadow cần true hoặc false');
      vec(l.at,3,-110,110,'đặt đèn');color(l.color,'màu đèn');
      number(l.intensity,.08,115,'công suất đèn hình ảnh');number(l.range,.6,20,'phạm vi ánh sáng');
    }
  }

  checkKeys(s.cameras,'cameras',k=>{
    const eye=vec(k.eye,3,-120,120,'camera.eye'), target=vec(k.target,3,-120,120,'camera.target');
    if(Math.hypot(...eye.map((v,i)=>v-target[i]))<.4)die('camera trùng điểm nhìn');
    if(Math.hypot(eye[0]-target[0],eye[2]-target[2])<.08)die('camera nhìn thẳng đứng');
    number(k.fov??42,23,64,'camera.fov');
    if(k.frame!==undefined&&!['wide','medium','detail'].includes(k.frame))die('camera.frame');
    if(k.trackActor!==undefined&&(!actorIds.includes(k.trackActor)||!s.blocking?.[k.trackActor]?.length))die('camera.trackActor chưa có nhân vật hợp lệ');
    if(k.cut!=null&&typeof k.cut!=='boolean')die('camera.cut');
    if(k.clearSight!=null&&typeof k.clearSight!=='boolean')die('camera.clearSight');
    if(k.focusId!=null&&(typeof k.focusId!=='string'||! /^\w{1,35}$/.test(k.focusId)))die('camera.focusId');
  });
  if(actorIds.length&&!s.blocking)die('thiếu blocking cho nhân vật');
  for(const [id,keys] of Object.entries(s.blocking||{})){
    if(!actorIds.includes(id))die('blocking chưa có nhân vật '+id);
    checkKeys(keys,'blocking.'+id,k=>{vec(k.at,3,-80,80,'blocking.at');number(k.yaw??0,-6.284,6.284,'blocking.yaw');if(Object.hasOwn(k,'gaze'))vec(k.gaze,3,-120,120,'blocking.gaze');if(!['stand','walk','run','crouch','crouch_run','creep','crawl','crawl_high','roll','point','offer','stand_phone','hold_letter','wave','sit','kneel'].includes(k.pose))die('chưa hỗ trợ dáng '+k.pose);});
    for(let i=1;i<keys.length;i++){
      const a=keys[i-1],b=keys[i];
      if(Math.hypot(b.at[0]-a.at[0],b.at[2]-a.at[2])>.015&&!/^(walk|run|crouch_run|creep|crawl|crawl_high|roll)$/.test(a.pose))
        die(id+': chỉ đổi vị trí ở nhịp có động tác di chuyển');
    }
  }
  for(const id of actorIds)if(!Object.hasOwn(s.blocking||{},id))die('thiếu vị trí cho '+id);
  // In a declared clear detail shot, prevent cutting straight through the
  // walking actor at the current cue. This is a conservative central-ray test
  // in the stage plane, not a claim about all bodies/framing in the final shot.
  function bodyXZAt(keys,t){
    let i=0;while(i+1<keys.length&&keys[i+1].p<=t)i++;
    const a=keys[i],b=keys[i+1],f=b?Math.min(1,(t-a.p)/Math.max(1e-7,b.p-a.p)):0;
    return [a.at[0]+((b?.at[0]??a.at[0])-a.at[0])*f,a.at[2]+((b?.at[2]??a.at[2])-a.at[2])*f];
  }
  for(const k of s.cameras){
    if(k.frame!=='detail'||k.clearSight!==true||k.trackActor)continue;
    const dx=k.target[0]-k.eye[0],dz=k.target[2]-k.eye[2],len=dx*dx+dz*dz;
    for(const keys of Object.values(s.blocking||{})){
      const [x,z]=bodyXZAt(keys,k.p), ax=x-k.eye[0],az=z-k.eye[2], t=(ax*dx+az*dz)/len;
      if(t>.12&&t<.88&&Math.hypot(ax-t*dx,az-t*dz)<.34)
        die('góc cận p='+k.p+' bị nhân vật che điểm nhìn; chọn vị trí máy khác, giữ nguyên động tác');
    }
  }

  return s;
}
// A script's declared date can disqualify an obvious mismatch; it cannot
// certify that a historical-looking mesh really belongs to a place and date.
function checkPeriodBrief(p,actorIds) {
  if(!p||!Number.isInteger(p.year)||p.year<1000||p.year>2100)die('cần năm cụ thể để kiểm thời kỳ');
  if(!Array.isArray(p.regions)||!p.regions.length||p.regions.length>12||p.regions.some(r=>typeof r!=='string'||!r.trim()||r.length>80))die('cần quốc gia hoặc vùng của cảnh');
  if(!Array.isArray(p.items)||p.items.length>70)die('cần danh sách phục trang, phương tiện và đạo cụ theo thời kỳ');
  const refs=new Set();
  for(const a of p.items){
    if(!a||typeof a.id!=='string'||!a.id.trim()||refs.has(a.id)||!['wardrobe','vehicle','equipment','building'].includes(a.kind))die('mục kiểm thời kỳ chưa hợp lệ');
    refs.add(a.id);
    if(!p.regions.includes(a.region))die('sai quốc gia/vùng ở '+a.id);
    if(!Number.isInteger(a.from)||!Number.isInteger(a.to)||a.from>a.to)die('chưa có khoảng năm cho '+a.id);
    if(p.year<a.from||p.year>a.to)die(a.id+' không khớp năm '+p.year);
    if(a.kind==='wardrobe'&&!actorIds.includes(a.actor))die('không tìm thấy nhân vật của '+a.id);
  }
  for(const id of actorIds)if(!p.items.some(a=>a.kind==='wardrobe'&&a.actor===id))die('chưa khai báo phục trang cho '+id);
}
function checkKeys(ks,p,fn) {
  if(!Array.isArray(ks)||!ks.length||ks.length>14||ks[0]?.p!==0)die(p+': cần bắt đầu p=0');
  let prev=-1;
  for(const k of ks){const t=number(k?.p,0,100,p+'.p');if(t<=prev)die(p+': mốc phải tăng');prev=t;fn(k);}
}

if(typeof module==='object'&&module.exports)module.exports={checkNativeScene,checkPeriodBrief};
else globalThis.Live3DSceneValidator=Object.freeze({checkNativeScene,checkPeriodBrief});
