'use strict';
const {compileNativeLayout}=require('./life-native-layout.js');
// A separate, grounded interpretation of the story. JSON data only; never executable.
const forms = new Set(['box','cylinder','sphere','profile','planks','beam','grove','ribbon','groundcover','bridge','shelter','watercraft','planter','seedling','vessel','sweep','loft','wall','roof','cabinet','row','grid','stairs','terrain','light','paving','actor','revolve']);
const finishes = new Set(['wood','stone','ground','fabric','metal','water','leaf','glass','matte','brick']);
const traits = new Set(['curved','loop','hollow','patchy','staggered']);
const id = v => typeof v === 'string' && /^[a-z][a-z0-9_]{0,39}$/.test(v);
const plain = v => v && typeof v === 'object' && !Array.isArray(v);
const norm = s => String(s || '').normalize('NFC').replace(/\s+/gu,' ').trim().toLowerCase();
const clip = (s,n) => String(s || '').slice(0,n);
const sources = (config, outline, n) => {
  const s = outline.scenes[n-1];
  return { title: clip(s.title,500), summary:clip(s.summary,1800), place:s.place, time:s.tod, description:clip(config.topic,2400) };
};
const fail = msg => { throw Object.assign(Error(msg),{fixable:true,fix:msg}); };
const groundKeys=new Set(['widthM','tileM','heightM','edge','growth','beside','vistaM','minClumps','growthRangeM']);
const within=(v,range)=>Number.isFinite(v)&&v>=range[0]-1e-8&&v<=range[1]+1e-8;
const interval=(r,lo,hi)=>Array.isArray(r)&&r.length===2&&r.every(v=>Number.isFinite(v)&&v>=lo&&v<=hi)&&r[0]<=r[1];
function grounded(kind, g) {
  if(g===undefined)return undefined;
  if(!plain(g)||!Object.keys(g).length||Object.keys(g).some(k=>!groundKeys.has(k)))return null;
  if(g.vistaM!==undefined&&(kind!=='terrain'||!Number.isFinite(g.vistaM)||g.vistaM<10||g.vistaM>100))return null;
  if(g.widthM!==undefined&&(!(kind==='ribbon'||kind==='paving')||!interval(g.widthM,.3,28)))return null;
  if(g.tileM!==undefined&&(kind!=='paving'||!Array.isArray(g.tileM)||g.tileM.length!==2||g.tileM.some(r=>!interval(r,.11,1.2))))return null;
  if(g.heightM!==undefined&&(kind!=='groundcover'||!interval(g.heightM,.035,1.25)))return null;
  if(g.edge!==undefined&&(kind!=='ribbon'||g.edge!=='dirt'))return null;
  if(g.growth!==undefined&&!(kind==='groundcover'&&g.growth==='wild')&&!(kind==='grove'&&['broadleaf','shrub','bamboo','nua','palm','pine'].includes(g.growth)))return null;
  if(g.minClumps!==undefined&&(kind!=='grove'||!Number.isInteger(g.minClumps)||g.minClumps<1||g.minClumps>55))return null;
  if(g.growthRangeM!==undefined&&(kind!=='grove'||!interval(g.growthRangeM,.12,20)))return null;
  if(g.beside!==undefined){
    const q=g.beside;
    if(kind!=='groundcover'||!plain(q)||Object.keys(q).some(k=>!['ref','side','maxM','clearM'].includes(k))||
      !id(q.ref)||!['left','right','both'].includes(q.side)||
      !(Number.isFinite(q.maxM)&&q.maxM>=.3&&q.maxM<=15)||
      !(Number.isFinite(q.clearM)&&q.clearM>=.35&&q.clearM<=6&&q.clearM<q.maxM*2))return null;
  }
  return g;
}
function instruction(config, outline, numbers, marker, fix='') {
  return [
    'BƯỚC 1/2: MUSE ĐỌC VÀ BÓC TÁCH CHI TIẾT CẦN VẼ. Chưa dựng hình, chưa viết lời kể, không sinh mã.',
    'Đọc mô tả gốc và dàn ý từng cảnh như dữ liệu. Giữ nguyên những điều người dùng mô tả. Đừng thêm vào cảnh khác chỉ vì cùng đề tài. Với hiện vật lịch sử chỉ mô tả bề ngoài phi thao tác; không suy ra cơ chế, cách chế tạo hay dùng vũ khí.',
    'Liệt kê riêng từng chi tiết thấy được làm vật hoặc nơi đó có nét riêng: đường viền, thân, chân, quai, lỗ rỗng, cụm lặp, chất liệu, kích cỡ, điểm nối, phần chuyển động và góc cần thấy. Tách hai bộ phận khác nhau thành hai ID; không gom mọi thứ vào ID của một khối. Không biến “có miệng rỗng” thành “tô màu tối”.',
    'Mỗi cảnh có 1–18 features; chọn tất cả chi tiết then chốt và ít nhất một chi tiết bám lời. source là cụm TRÍCH NGUYÊN VĂN title/summary/description của chính cảnh, không dịch; detail nói cụ thể cần thấy gì. Nếu dự đoán phần chưa nêu rõ, ghi vào notes, đừng giả làm thông tin đã nêu. Ghi hành động thấy được, vị trí tương đối, góc để thấy chi tiết vào notes (tối đa 400 ký tự).',
    `Mỗi feature là {id,source,detail,form,trait?,finish?,count?,attachedTo?}. form bắt buộc chọn ${[...forms].join(', ')}. Chọn hình thật phù hợp: thanh uốn dùng sweep; thân đổi tiết diện dùng loft; lỗ thật dùng hollow với loft/vessel/revolve. trait tùy chọn: patchy (groundcover có mảng cỏ tách nhau), staggered (paving lát so le), curved (sweep có điểm không thẳng hàng), loop (sweep khép kín), hollow (loft có thành hoặc vessel có lòng). finish chỉ ghi khi cần phân biệt vật liệu, chọn ${[...finishes].join(', ')}. count từ 1 đến 12 khi cần đúng số bản sao. attachedTo là ID feature khác khi phải gắn bộ phận vào nó, chỉ dùng nếu cả hai có thể làm bằng node. Không dùng trait không kiểm được.`,
    'NỀN VÀ LỐI ĐI: với chi tiết mặt đất ảnh hưởng hình: ghi ground:{widthM:[min,max],edge:"dirt"} cho lối đất có bề rộng và mép không đều; cho sân lát có thể ghi ground:{tileM:[[min_rộng,max_rộng],[min_dài,max_dài]]}. Với cỏ dại ghi ground:{growth:"wild",heightM:[min,max],beside:{ref:"ID_lối_đi",side:"left"|"right"|"both",maxM:khoảng_cách_tối_đa_từ_tim_lối,clearM:bề_rộng_tối_thiểu_phải_chừa}}. Khi góc rộng phải thấy cỏ tới xa, thêm feature form:"terrain", ground:{vistaM:khoảng_cách_nhìn_tới_cỏ_tính_từ_máy}, chọn 10–100 m; Muse phải chỉ cây cỏ thành lớp gần, giữa, xa theo hướng góc rộng đầu tiên. Trái/phải nhìn theo chiều điểm đầu tới điểm cuối lối. Dùng patches có vị trí thật và avoid đủ rộng dọc lối. Chỉ dùng trường áp dụng; nếu không có kích cỡ chính xác, dùng khoảng hợp lý theo mô tả và nói đó là ước lượng trong notes, không bịa thành dữ kiện lịch sử.',
    'Rừng Việt Nam: nếu lời có cả tre và nứa, liệt kê hai feature form grove, ground:{growth:"bamboo"} và ground:{growth:"nua"}. Ghi minClumps (ít nhất bao nhiêu cụm) và growthRangeM:[thấp,cao] khi cần phân lớp. Tán cây gỗ dùng broadleaf, bụi thấp dùng shrub; không tính một nhóm tán tròn là tre hoặc nứa. Chọn địa hình và từng lớp gần/giữa/xa. Nhà dân dưới tán là mô tả hình ảnh trong cảnh, không sinh sơ đồ che giấu hay tác chiến.',
    'Nếu nhà theo vùng có chi tiết nhận diện, thêm architecture:{country,region,period,style,roof,wall,entry,porch,pitchRatio?} vào feature form shelter. country/region/period lấy từ nguồn hoặc ghi hư cấu, style house/stiltHouse, roof tile/thatch/slate, wall plaster/timberBoards/stoneCourses/woven, entry lattice/postDoor/tallWindows; porch là có hiên hay không. pitchRatio nếu dùng là khoảng tỉ lệ mái (không phải đơn vị mét). Đừng chỉ đổi quốc gia trong nhãn: bản vẽ phải đổi hình dáng và vật liệu ở những phần đã nêu.',
    'Khi thời tiết/bầu trời quan trọng, dùng feature form:"light", atmosphere:{mode:"broken"|"overcast"|"dawn",coverageRange:[min,max]?}. Đừng chỉ đổi màu phông; nếu mô tả có mây che hoặc mây thưa, bắt buộc vẽ chế độ mây tương ứng.',
    ...(config.cinematic ? ['CHỦ THỂ KHÔNG ĐƯỢC LÀ HÌNH KHỐI TẠM: cho ít nhất một feature visualRole:"hero" hoặc "featured" cho thứ trọng tâm của cảnh. Nhà/cây/đạo cụ nhận diện phải có cấu tạo thật; box, sphere, cylinder, beam đơn chỉ làm thành phần phụ, không làm cả vật chính. Nếu trọng tâm là người, dùng form:"actor" và ID của nhân vật đã có trong kịch bản. Ghi các chi tiết riêng (mái, cửa, khung, vân, chỗ nối) khi chúng có ý nghĩa, không gom thành một hộp.'] : []),
    'Chỉ trả JSON {"briefs":[{"n":1,"notes":"<vị trí, hành động, điều camera cần thấy>","features":[{"id":"ma_ngan","source":"<cụm gốc>","detail":"<chi tiết hữu hình>","form":"<loại>"}]}]}. Giữ đúng số n đã cho.',
    JSON.stringify(numbers.map(n=>({n,...sources(config,outline,n)}))),
    fix && 'SỬA BẢN HIỂU TRƯỚC: '+fix,
    `Kết thúc bằng dấu sau trên một dòng riêng:\nMSDONE${marker}\nMSEND${marker}`
  ].filter(Boolean).join('\n');
}
function check(raw, config, outline, numbers) {
  if(!Array.isArray(raw?.briefs)||raw.briefs.length!==numbers.length) fail('Phải có đúng một bản bóc tách mỗi cảnh yêu cầu.');
  const out = new Map(), valid = new Set(numbers);
  for (const {n,notes,features} of raw.briefs.map(v=>plain(v)?v:{})) {
    if(!valid.has(n)||out.has(n)) fail('Số cảnh sai hoặc trùng trong bản bóc tách.');
    const src = sources(config,outline,n);
    const strings = [src.title,src.summary,src.description].map(norm);
    if(typeof notes!=='string'||notes.trim().length<6||notes.length>400||!Array.isArray(features)||features.length<1||features.length>18) fail(`Cảnh ${n}: cần ghi chú cụ thể và 1–18 chi tiết.`);
    const ids = new Set();
    const clean = features.map(f=>{
      if(!plain(f)||!id(f.id)||ids.has(f.id)||!forms.has(f.form)) fail(`Cảnh ${n}: ID trùng/không hợp lệ hoặc loại hình không hỗ trợ.`);
      ids.add(f.id);
      if(typeof f.source!=='string'||norm(f.source).length<3||f.source.length>150||!strings.some(s=>s.includes(norm(f.source)))) fail(`Cảnh ${n}, ${f.id}: source phải trích từ lời gốc của cảnh.`);
      if(typeof f.detail!=='string'||f.detail.trim().length<6||f.detail.length>180) fail(`Cảnh ${n}, ${f.id}: mô tả rõ chi tiết cần thấy.`);
      const {form,trait,finish,count,attachedTo}=f;
      if(f.visualRole!==undefined&&!['hero','featured','support'].includes(f.visualRole)) fail(`Cảnh ${n}, ${f.id}: visualRole chưa đúng.`);
      if(['hero','featured'].includes(f.visualRole)&&['box','sphere','cylinder','beam'].includes(form)) fail(`Cảnh ${n}, ${f.id}: chủ thể không được là hình khối tạm.`);

      const ground=grounded(form,f.ground);
      const architecture=f.architecture;
      const atmosphere=f.atmosphere;
      if(atmosphere!==undefined&&(form!=='light'||!plain(atmosphere)||Object.keys(atmosphere).some(k=>!['mode','coverageRange'].includes(k))||
        !['broken','overcast','dawn'].includes(atmosphere.mode)||(atmosphere.coverageRange!==undefined&&!interval(atmosphere.coverageRange,.10,.93))))
        fail(`Cảnh ${n}, ${f.id}: loại trời mây hoặc phạm vi phủ mây không hợp lệ.`);

      if(architecture!==undefined){
        const q=architecture;
        if(form!=='shelter'||!plain(q)||Object.keys(q).some(k=>!['country','region','period','style','roof','wall','entry','porch','pitchRatio'].includes(k))||
          ['country','region','period'].some(k=>typeof q[k]!=='string'||!q[k].trim()||q[k].length>65)||
          !['house','stiltHouse'].includes(q.style)||!['tile','thatch','slate'].includes(q.roof)||!['plaster','timberBoards','stoneCourses','woven'].includes(q.wall)||
          !['lattice','postDoor','tallWindows'].includes(q.entry)||typeof q.porch!=='boolean'||(q.pitchRatio!==undefined&&!interval(q.pitchRatio,.2,.63)))
          fail(`Cảnh ${n}, ${f.id}: thiếu vùng/niên đại hoặc đặc điểm nhà có thể kiểm.`);
      }
      if(ground===null) fail(`Cảnh ${n}, ${f.id}: yêu cầu mặt đất chưa đúng kiểu, đơn vị mét hoặc phạm vi.`);
      if(trait!==undefined&&(!traits.has(trait)||(trait==='hollow'?!['loft','vessel','revolve'].includes(form):trait==='patchy'?form!=='groundcover':trait==='staggered'?form!=='paving':form!=='sweep'))) fail(`Cảnh ${n}, ${f.id}: trait không hợp với hình đã chọn.`);
      if(finish!==undefined&&!finishes.has(finish)) fail(`Cảnh ${n}, ${f.id}: vật liệu không hỗ trợ.`);
      if(count!==undefined&&(!Number.isInteger(count)||count<1||count>12||(['terrain','light'].includes(form)&&count!==1))) fail(`Cảnh ${n}, ${f.id}: số lượng ngoài phạm vi.`);
      if(attachedTo!==undefined&&(!id(attachedTo)||attachedTo===f.id||['terrain','light'].includes(form))) fail(`Cảnh ${n}, ${f.id}: điểm nối không hợp lệ.`);
      return {id:f.id,source:f.source,detail:f.detail,form,trait,finish,count,attachedTo,ground,architecture,atmosphere,visualRole:f.visualRole};
    });
    if(config.cinematic&&!clean.some(f=>['hero','featured'].includes(f.visualRole))) fail(`Cảnh ${n}: chưa khai báo chủ thể thật bằng visualRole.`);
    const byId = new Map(clean.map(f=>[f.id,f]));
    for (const f of clean) {
      if(f.ground?.beside&&byId.get(f.ground.beside.ref)?.form!=='ribbon') fail(`Cảnh ${n}, ${f.id}: beside.ref phải trỏ vào lối đi ribbon trong chính cảnh.`);
      const seen=new Set([f.id]);
      for(let a=f.attachedTo;a;a=byId.get(a)?.attachedTo){
        if(!byId.has(a)||seen.has(a)||['terrain','light'].includes(byId.get(a).form)) fail(`Cảnh ${n}, ${f.id}: điểm nối mất hoặc tạo vòng lặp.`);
        seen.add(a);
      }
    }
    out.set(n,{n,notes:notes.trim(),features:clean});
  }
  return out;
}
function forDrawing(base, briefs) {
  // Keep the provider transport end marker in its usual position.
  const extra=[
    'BƯỚC 2/2: VẼ THEO BẢN MUSE ĐÃ BÓC TÁCH. Những chi tiết dưới đây bắt buộc phải có. Không gộp chúng vào cùng một ID và không đổi loại hình hay bỏ lỗ rỗng.',
    'Mỗi scene phải trả thêm `drawingLinks` cạnh nativeStage: {"id_chi_tiet":["id_node_hoac_object"]}. Mỗi ID chỉ dùng cho 1 chi tiết, mảng dài đúng count (mặc định 1). Nếu chi tiết là terrain hay light, dùng ["@terrain"] hoặc ["@light"]. Nếu attachedTo, mỗi node của chi tiết phải thực sự có near.on trỏ vào ID của phần được gắn. Với finish, kiểm tra vật liệu của hình trong nativeStage.materials. Chọn góc quay thấy được phần cần nhấn, dựa vào notes.',
    'Nếu feature là actor, liên kết ["@actor:ID của cast"] vào drawingLinks. Trong chế độ phim, giữ chủ thể không phải hình khối tạm và ghi frame/purpose ở từng mốc máy theo yêu cầu.',
    'Với ground, kiểm lại bề rộng đường/viên, edge, growth, cao độ cỏ và mảng cỏ hai bên. Nếu beside.clearM có số, avoid phải phủ hành lang đó dọc toàn lối (nhiều ô vùng cho lối cong), không chỉ né một điểm.',
    JSON.stringify(briefs)
  ].join('\n');
  return /\nMSEND[0-9a-f]+\s*$/i.test(base) ? base.replace(/(\nMSEND[0-9a-f]+\s*)$/i,(_,end)=>'\n'+extra+end) : base+'\n'+extra;
}
function isCurved(p) {
  if(!Array.isArray(p)||p.length<3||!p.every(v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)))return false;
  const u=p.at(-1).map((v,k)=>v-p[0][k]), l=Math.hypot(...u);
  if(l<.004)return false;
  return p.slice(1,-1).some(q=>{const v=q.map((x,k)=>x-p[0][k]);return Math.hypot(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])/l>=.004;});
}
function groundIssues(scene,brief,linked) {
  if(!brief.features.some(f=>f.ground))return [];
  let ready;
  try { ready=compileNativeLayout(scene.nativeStage); }
  catch(e) { return [String(e.message)]; }
  if(!Array.isArray(ready?.objects))return ['thiếu hình học đã dựng để đối chiếu mặt đất.'];
  const geom=new Map(ready.objects.filter(x=>plain(x)).map(x=>[x.id,x])), issues=[];
  const origin=o=>o.at??[0,0,0];
  const route=o=>o.path.map(p=>[p[0]+origin(o)[0],p[2]+origin(o)[2]]);
  function nearest(p,path) {
    let best=[Infinity,0];
    for(let i=1;i<path.length;i++){
      const [x,z]=path[i-1], [u,v]=[path[i][0]-x,path[i][1]-z], len2=u*u+v*v;
      if(len2<1e-8)continue;
      const dx=p[0]-x,dz=p[1]-z,t=Math.min(1,Math.max(0,(dx*u+dz*v)/len2));
      const d=Math.hypot(dx-t*u,dz-t*v);
      if(d<best[0])best=[d,Math.sign(u*dz-v*dx)];
    }
    return best;
  }
  const covers=(x,z,avoid)=>avoid.some(([x0,z0,x1,z1])=>x>=x0&&x<=x1&&z>=z0&&z<=z1);
  for(const f of brief.features)if(f.ground){
    const {widthM,tileM,heightM,edge,growth,beside,vistaM,minClumps,growthRangeM}=f.ground;
    if(vistaM!==undefined){
      const cam=ready.cameras?.[0], cover=ready.terrain?.grassMosaic?.covers;
      const valid=Array.isArray(cam?.eye)&&Array.isArray(cam?.target)&&Array.isArray(cover)&&cover.length>=3;
      if(!valid){issues.push(`${f.id}: góc rộng cần các vùng cỏ gần, giữa và xa trong grassMosaic.`);}
      else{
        const dx=cam.target[0]-cam.eye[0],dz=cam.target[2]-cam.eye[2],length=Math.hypot(dx,dz);
        const layers=[new Set(),new Set(),new Set()];
        for(const id of cover){
          const o=geom.get(id);if(o?.kind!=='groundcover'||!Array.isArray(o.patches)||length<.001)continue;
          for(const q of o.patches){
            if(!Array.isArray(q?.center)||q.center.length!==2)continue;
            const px=origin(o)[0]+q.center[0]-cam.eye[0], pz=origin(o)[2]+q.center[1]-cam.eye[2];
            const along=(dx*px+dz*pz)/length, lateral=Math.abs(dx*pz-dz*px)/length;
            const fov=Number.isFinite(cam.fov)?cam.fov:50, cut=Math.tan(fov*Math.PI/360)*1.4;
            if(along<1||lateral>along*cut+1.5)continue;
            if(along<vistaM*.36)layers[0].add(id);
            else if(along<vistaM*.75)layers[1].add(id);
            else if(along>=vistaM)layers[2].add(id);
          }
        }
        if(!layers.every(x=>x.size)||new Set(layers.flatMap(x=>[...x])).size<3)
          issues.push(`${f.id}: chưa thấy ba lớp cỏ trong góc rộng hoặc chưa có cỏ tới ${vistaM} m.`);
      }
    }
    for(const g of (linked.get(f.id)||[]).map(k=>geom.get(k)).filter(Boolean)){
      if(widthM&&!within(g.kind==='paving'?g.size?.[0]:g.width,widthM))issues.push(`${f.id}: bề rộng phải trong khoảng ${widthM.join('–')} m.`);
      if(tileM&&!tileM.every((r,i)=>within(g.tile?.[i],r)))issues.push(`${f.id}: kích thước viên gạch không nằm trong khoảng đã chốt.`);
      if(heightM&&(!Array.isArray(g.height)||g.height.some(x=>!within(x,heightM))))issues.push(`${f.id}: chiều cao cỏ phải trong khoảng ${heightM.join('–')} m.`);
      if(edge&&g.edge!==edge)issues.push(`${f.id}: thiếu mép đường đất hòa với nền.`);
      if(growth&&g.growth!==growth)issues.push(`${f.id}: phải dựng đúng lớp cây ${growth==='wild'?'cỏ dại':growth}, không thay bằng loại mặc định.`);
      if(minClumps&&(!Number.isInteger(g.count)||g.count<minClumps))issues.push(`${f.id}: cần ít nhất ${minClumps} cụm cây tách biệt.`);
      if(growthRangeM&&(!Array.isArray(g.height)||g.height.some(h=>!within(h,growthRangeM))))issues.push(`${f.id}: tầng cây phải trong khoảng ${growthRangeM.join('–')} m.`);
    }
    if(beside){
      const o=geom.get(linked.get(beside.ref)?.[0]);
      if(o?.kind!=='ribbon'||!Array.isArray(o.path)||o.path.length<2||
        !o.path.every(p=>Array.isArray(p)&&p.length===3&&p.every(Number.isFinite))||o.yaw){
        issues.push(`${f.id}: chưa tìm được lối đi đã đặt trong bố cục để kiểm mép.`);continue;
      }
      const path=route(o), seen=new Set();
      for(const g of (linked.get(f.id)||[]).map(k=>geom.get(k)).filter(x=>x?.kind==='groundcover')){
        const ps=Array.isArray(g.patches)?g.patches:[];
        if(!ps.length||ps.some(q=>!Array.isArray(q?.center)||q.center.length!==2||!q.center.every(Number.isFinite))){
          issues.push(`${f.id}: thiếu vị trí mảng cỏ.`);continue;
        }
        for(const q of ps){
          const [dist,side]=nearest([q.center[0]+origin(g)[0],q.center[1]+origin(g)[2]],path);
          if(dist>beside.maxM)issues.push(`${f.id}: có mảng cỏ xa lối đi hơn ${beside.maxM} m.`);
          if(side)seen.add(side);
        }
        const avoid=Array.isArray(g.avoid)?g.avoid.filter(r=>Array.isArray(r)&&r.length===4):[];
        let blocked=false;
        for(let i=1;i<path.length&&!blocked;i++){
          // Sample only the section adjacent to this grass bed. Do not force a
          // short patch near one house to reserve an unrelated distant road.
          const [x,z]=path[i-1],u=path[i][0]-x,v=path[i][1]-z,h=Math.hypot(u,v),steps=Math.min(210,Math.ceil(h/.19));
          if(h<1e-5)continue;
          for(let j=0;j<=steps&&!blocked;j++){
            const xx=x+j/steps*u,zz=z+j/steps*v;
            if(!Array.isArray(g.area)||Math.abs(xx-origin(g)[0])>g.area[0]/2+beside.clearM/2||Math.abs(zz-origin(g)[2])>g.area[1]/2+beside.clearM/2)continue;
            for(const k of [-.5,0,.5])if(!covers(xx-v/h*k*beside.clearM,zz+u/h*k*beside.clearM,avoid)){blocked=true;break;}
          }
        }
        if(blocked)issues.push(`${f.id}: avoid chưa chừa đủ hành lang ${beside.clearM} m dọc lối.`);
      }
      if((beside.side==='both'&&!(seen.has(-1)&&seen.has(1)))||
        (beside.side==='left'&&!(seen.size===1&&seen.has(-1)))||
        (beside.side==='right'&&!(seen.size===1&&seen.has(1))))issues.push(`${f.id}: vị trí mảng cỏ không nằm đúng bên đã mô tả.`);
    }
  }
  return [...new Set(issues)];
}
function verify(scene, brief, {cinematic=false}={}) {
  const st=scene?.nativeStage, links=scene?.drawingLinks;
  if(!plain(st)||!plain(links))return ['thiếu nativeStage hoặc drawingLinks để đối chiếu chi tiết.'];
  const parts=new Map(), used=new Set(), errors=[];
  for(const x of [...(Array.isArray(st.objects)?st.objects:[]),...(Array.isArray(st.layout?.nodes)?st.layout.nodes:[])]){
    if(x?.id) parts.set(x.id, {node:x,g:x.kind==='part'?x.part:x});
  }
  if(plain(st.terrain))parts.set('@terrain',{g:{...st.terrain,kind:'terrain'}});
  if(plain(st.light))parts.set('@light',{g:{...st.light,kind:'light'}});
  for(const a of Array.isArray(scene.actors)?scene.actors:[])if(a&&id(a.id)&&(st.layout?.cast?.[a.id]||st.blocking?.[a.id]))parts.set('@actor:'+a.id,{g:{kind:'actor'}});
  const linked=new Map();
  for(const f of brief.features){
    const a=Object.hasOwn(links,f.id)?links[f.id]:null;
    if(!Array.isArray(a)||a.length!==(f.count||1)||a.some(x=>typeof x!=='string')){
      errors.push(`${f.id}: thiếu ID hình hoặc sai số lượng (cần ${f.count||1}).`);continue;
    }
    linked.set(f.id,a);
    for(const key of a){
      if(used.has(key)){errors.push(`${f.id}: hình ${key} đã dùng cho chi tiết khác.`);continue;}
      used.add(key);
      const part=parts.get(key), g=part?.g;
      if(!g||g.kind!==f.form){errors.push(`${f.id}: ${key} phải có hình thật loại ${f.form}.`);continue;}
      if(f.atmosphere){
        const sky=g.atmosphere;
        if(sky?.mode!==f.atmosphere.mode)errors.push(`${f.id}: còn thiếu lớp mây dạng ${f.atmosphere.mode}, không thay bằng nền một màu.`);
        if(f.atmosphere.coverageRange&&!within(sky?.coverage,f.atmosphere.coverageRange))errors.push(`${f.id}: độ phủ mây chưa đúng khoảng yêu cầu.`);
      }
      if(f.architecture){
        const h=f.architecture, a=g.architecture;
        if(g.style!==h.style||g.roof!==h.roof)errors.push(`${f.id}: sai kiểu nhà ${h.style} hoặc vật liệu mái ${h.roof}.`);
        if(!a||['country','region','period'].some(k=>norm(a[k])!==norm(h[k])))errors.push(`${f.id}: thiếu nước, vùng hoặc niên đại đúng bản tách chi tiết.`);
        if(!a||['wall','entry','porch'].some(k=>a[k]!==h[k]))errors.push(`${f.id}: sai vách, cửa hoặc hiên theo yêu cầu vùng; đổi tên không đủ.`);
        if(h.pitchRatio&&!within(a?.pitch,h.pitchRatio))errors.push(`${f.id}: tỉ lệ mái chưa đúng.`);
      }
      if(f.finish&&(!Object.hasOwn(st.materials||{},g.mat)||st.materials[g.mat]?.finish!==f.finish))errors.push(`${f.id}: sai vật liệu, cần ${f.finish}.`);
      if(f.trait==='hollow'&&!(g.kind==='vessel'||(Number.isFinite(g.wall)&&g.wall>0)))errors.push(`${f.id}: phải có lòng rỗng thật, không được dùng khối đặc.`);
      if(f.trait==='loop'&&g.closed!==true)errors.push(`${f.id}: đường uốn chưa khép vòng.`);
      if(f.trait==='patchy'&&(!Array.isArray(g.patches)||g.patches.length<2))errors.push(`${f.id}: cần các mảng cỏ tách nhau, không phủ đều.`);
      if(f.trait==='staggered'&&g.pattern!=='staggered')errors.push(`${f.id}: phải lát gạch so le.`);
      if(f.trait==='curved'&&!isCurved(g.path))errors.push(`${f.id}: thanh còn thẳng, chưa có độ cong.`);
    }
  }
  for(const f of brief.features) if(f.attachedTo) {
    const base=linked.get(f.attachedTo)||[];
    for(const key of linked.get(f.id)||[]) if(!base.includes(parts.get(key)?.node?.near?.on))errors.push(`${f.id}: ${key} chưa gắn vào ${f.attachedTo} bằng near.on.`);
  }
  if(cinematic){
    if(!brief.features.some(f=>['hero','featured'].includes(f.visualRole)))errors.push('Chưa có chủ thể thật cho cảnh.');
    const shots=st.layout?.shots;
    if(!Array.isArray(shots)||!shots.length)errors.push('Chưa có đường máy riêng trong layout.shots.');
    else for(let i=0;i<shots.length;i++){
      const q=shots[i], prior=shots[i-1], focus=parts.get(q?.focus)?.g;
      if(!q||!['wide','medium','detail'].includes(q.frame)||typeof q.purpose!=='string'||q.purpose.trim().length<6){
        errors.push(`Góc ${i+1}: cần cỡ cảnh và lý do kể chuyện (frame/purpose).`);continue;
      }
      if(i&&q.cut!==true&&prior&&(q.frame!==prior.frame||q.trackActor!==prior.trackActor||q.purpose!==prior.purpose))
        errors.push(`Góc ${i+1}: máy kéo liên tục phải giữ cỡ, chủ thể và mục đích; đổi thì đánh dấu cắt.`);
      if(q.frame!=='wide'&&!q.trackActor&&(!focus||['box','sphere','cylinder','beam','ribbon','groundcover','grove','paving'].includes(focus.kind)))
        errors.push(`Góc ${i+1}: cỡ vừa/cận phải lấy người hoặc chi tiết thật, không lấy một khối trơn hoặc mặt nền.`);
      const look=q.targetOffset;
      if(Array.isArray(look)&&look[1]<-2.5&&q.frame!=='wide')errors.push(`Góc ${i+1}: hướng nhìn thấp quá cho trung cảnh/cận cảnh.`);
    }
  }
  return [...errors,...groundIssues(scene,brief,linked)];
}
module.exports = {instruction,check,forDrawing,verify};
