(() => {
'use strict';
const B=window.contestBroadcast, id=k=>document.getElementById('broadcast'+k);
if(!B||!id('Panel'))return;
const start=id('Start'),stop=id('Stop'),open=id('Open'), status=id('Status'), output=id('Output'), meter=id('Progress');
const fields=()=>({title:id('Title').value,teamA:id('TeamA').value,teamB:id('TeamB').value,scoreA:id('ScoreA').value,scoreB:id('ScoreB').value,note:id('Note').value,durationMinutes:Number(id('Minutes').value),acceptClipBudget:true});
const controls=['Title','TeamA','TeamB','ScoreA','ScoreB','Note','Minutes'];
const activePhase=new Set(['queue','clips','montage']);
const titles={idle:'Sẵn sàng. Để trống tên nếu muốn tool tự chọn.',queue:'Đang chuẩn bị các cảnh Muse…',clips:'Muse đang tạo clip…',montage:'Đang ghép video và bảng điểm…',done:'Xong chương trình.',error:'Chưa dựng xong chương trình.'};
let awaiting=false,invalid=false,current={phase:'idle'},localError='';
function render(next){
 if(next&&next.crewProgram)current=next.crewProgram;
 const p=current,active=awaiting||activePhase.has(p.phase);
 start.disabled=active||invalid;stop.hidden=p.phase!=='clips';for(const k of controls)id(k).disabled=active;
 status.textContent=localError||(p.error||p.message||titles[p.phase]||titles.idle);
 meter.hidden=!active&&!['done','error'].includes(p.phase);
 const clips=Number(p.completedClips),total=Number(p.totalClips);
 meter.value=p.phase==='done'?1:Number.isFinite(p.progress)?Math.max(0,Math.min(1,p.progress)):total>0&&Number.isFinite(clips)?Math.max(0,Math.min(.88,.88*clips/total)):0;
 let file=typeof p.outputFile==='string'?p.outputFile:'';
 output.textContent=file;output.hidden=!file;open.hidden=!file||p.phase!=='done';
}
function update(){
 try{
  const p=B.model(fields());
  id('PreviewTitle').textContent=id('Title').value.trim()||'Tool sẽ tự đặt tên chương trình';
  const minutes=B.durationOf(id('Minutes').value);
  id('Budget').textContent='Ước tính '+Math.ceil(minutes*60/8)+' clip nếu Muse trả 8 giây/clip. Nếu clip ngắn hơn, tool tạo thêm tối đa '+(minutes*15)+' clip tổng cộng. Có thể dùng credit Muse; không lặp cảnh để kéo dài.';
  for(const [i,s] of ['A','B'].entries()){
   id('PreviewTeam'+s).textContent=id('Team'+s).value.trim()||'Đội '+s+' · tự chọn';id('PreviewScore'+s).textContent=p.display[i];
  }
  id('PreviewResult').textContent=p.label+(p.note?' · '+p.note:'');
  id('ScoreError').textContent='';invalid=false;
 }catch(e){id('ScoreError').textContent=e.message;invalid=true;}
 render();
}
for(const k of controls)id(k).addEventListener('input',update);
start.onclick=async()=>{
 if(start.disabled)return;
 try{B.model(fields());}catch{update();return;}
 awaiting=true;localError='';render();
 try{
  const snap=await call('crewProgramStart',fields());
  if(!snap){localError='Chưa bắt đầu được. Xem thông báo lỗi rồi thử lại.';return;}
  // Publish the normal app snapshot so all other tabs reflect the jobs too.
  window.contestBroadcastUi.render(snap);
  if(snap.settings&&Array.isArray(snap.jobs)&&typeof window.render==='function')window.render(snap);
 }finally{awaiting=false;render();}
};
stop.onclick=async()=>{const snap=await call('crewProgramStop');if(snap)render(snap);};
open.onclick=()=>call('crewProgramOpen');
window.contestBroadcastUi={render};
update();
})();
