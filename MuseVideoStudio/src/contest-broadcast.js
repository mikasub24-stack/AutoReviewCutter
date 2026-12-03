/* Photoreal, non-firing broadcast B-roll for the existing Muse queue.
 * Titles and judge scores are only local graphics, not instructions to Muse. */
(function(root,factory){if(typeof module==='object'&&module.exports)module.exports=factory();else root.contestBroadcast=factory();})(typeof window==='object'?window:globalThis,function(){
'use strict';
const shared='Create a single photoreal 16:9 sports broadcasting B-roll video, 8 seconds, a crisp 1080p broadcast look, 30 fps look, realistic daylight, sharp documentary detail. All scenes are non-contact, with stationary, generic civilian tracked display vehicles, empty flat tops with no turrets or barrels, shown as props of a judged public event. No weapons, firing, ammunition, military exercise, moving vehicles, obstacle courses, historical scenes, narration, generated text, or score graphics. Use the same clean public demonstration venue, graphite retractable stands, white tent roofs, blue and amber team accents, and late afternoon daylight. Natural ambient venue sound only.';
const SCENES=[
  {id:'venue',label:'01 · Toàn cảnh địa điểm',shot:'Elevated wide establishing view of the public event venue. The crowd is at a distance behind spectator barriers. Two generic stationary civilian tracked display vehicles are parked in their marked bays, turquoise-blue accents at left, amber-orange accents at right. One slow wide camera move, with high visual clarity.'},
  {id:'crew-a',label:'02 · Kíp lái đội Xanh',shot:'Eye-level medium documentary portrait, then a gentle sideline camera slide, of a crew of two adult sports participants in plain graphite team jackets with a turquoise-blue shoulder accent, beside the stationary turquoise-blue tracked support vehicle. They smile and wave to the audience, standing on the ground. Keep faces sharp; show the matching public venue behind them.'},
  {id:'crew-b',label:'03 · Kíp lái đội Cam',shot:'Eye-level medium documentary portrait, then a gentle sideline camera slide from the opposite side, of a crew of two adult sports participants in plain graphite team jackets with an amber-orange shoulder accent, beside the stationary amber-orange tracked support vehicle. They smile and wave to the audience, standing on the ground. Keep faces sharp; show the matching public venue behind them.'},
  {id:'results',label:'04 · Sân khấu công bố kết quả',shot:'Wide then medium documentary view of a modern sports podium beside the same venue, blue and amber pennants and a neutral presenter holding a closed envelope. Show the two adult crews in the matching team accents applauding together, without presenting a winner, a ranked placement, numbers or text. Wide shot ending with reserved clear space for an editor to overlay the actual score.'}
];
const shots=()=>SCENES.map(({id,label,shot})=>({id,label,prompt:shared+' '+shot}));
const jobs=()=>shots().map(s=>({kind:'video',prompt:s.prompt,image:'',references:[]}));
const bodyThemes=[
 ['Giới thiệu địa điểm','The venue concourse and public exhibits, spectators arriving and staff arranging printed brochures'],
 ['Đội Xanh','Blue-accented crew greeting visitors beside the parked display vehicle'],
 ['Đội Cam','Amber-accented crew greeting visitors beside the parked display vehicle'],
 ['Chi tiết bên ngoài','Exterior design display focused on tracks, paintwork, body panels and silhouette of a vehicle with no turret or barrel'],
 ['Khu vực khán giả','Spectators of varied ages in the public gallery reacting to an offscreen announcer with applause'],
 ['Sau cánh gà','Broadcast volunteers reviewing a plain clipboard beside an event tent and fitting a microphone to a presenter'],
 ['Gặp gỡ hai đội','Blue and amber crew members meet beside a display booth and shake hands, neutral friendly atmosphere'],
 ['Chuẩn bị sân khấu','Staff prepare an unranked award stage and place an unmarked trophy on a table, no awards yet']
];
const camera=['Locked wide view with clean depth and readable composition','Medium documentary shot from a new angle with a gentle controlled slide','Low stationary wide view emphasizing foreground and background separation','Eye-level overview with a short push-in','Elevated medium wide shot with a brief lateral move','Tight detail, keep the subject in sharp focus','Side profile from a tripod, let participants enter the frame naturally','Alternating two clean wides in the same location'];
const detail=['include one distinctive view of seating or canopy','use a different corner of the venue with graphite barriers','keep spectators behind the public exhibit area','include one sunny wide shot followed by a static close view','show the display area from a less crowded angle','let natural daylight and expressions establish the moment','avoid repeated compositions and keep the focal subject centered'];
function numberedShot(n){
 if(n===999)return shots()[3];
 if(n>=1&&n<=3)return shots()[n-1];
 if(!Number.isInteger(n)||n<4||n>600)return null;
 const i=n-4, chapter=Math.floor(i/16), theme=bodyThemes[chapter%bodyThemes.length];
 return {id:'beat-'+n,label:String(n).padStart(3,'0')+' · '+theme[0],
   prompt:shared+' '+theme[1]+'. '+camera[(i+Math.floor(i/8))%camera.length]+'. '+detail[(i+Math.floor(i/64))%detail.length]+'. Documentary insert '+n+' in a fictional exhibition broadcast; no real event or identifiable insignia.'};
}
function durationOf(raw){return [20,25,30].includes(Number(raw))?Number(raw):20;}
function autopick(raw={},seed=0){
 const pairs=[['Nhật Bản','Hàn Quốc'],['Thụy Điển','Phần Lan'],['Ý','Pháp'],['Canada','Úc'],['Đức','Hà Lan'],['Ba Lan','Séc']];
 const pair=pairs[Math.abs(Number(seed)||0)%pairs.length];
 const teamA=String(raw.teamA??'').trim()||pair[0],teamB=String(raw.teamB??'').trim()||pair[1];
 return { ...raw,title:String(raw.title??'').trim()||'Đối chiếu giả định: '+teamA+' và '+teamB,teamA,teamB,
   note:String(raw.note??'').trim()||'Chương trình minh họa bằng AI',durationMinutes:durationOf(raw.durationMinutes)};
}

function clean(x,def,n){return String(x??'').trim().replace(/[\u0000-\u001f\u007f]/g,'').slice(0,n)||def;}
function model(raw={}){
 const teams=[clean((raw.teamA??raw.a),'Đội Xanh',26),clean((raw.teamB??raw.b),'Đội Cam',26)];
 const podium=[raw.scoreA??raw.sa,raw.scoreB??raw.sb].map((s,k)=>{
  const text=String(s??'').trim();
  if(!text)return null;
  if(!/^\d{1,2}(?:[.,]\d{1,2})?$/.test(text))throw Error('Điểm đội '+(k===0?'A':'B')+' phải là số từ 0 đến 10, hoặc để trống.');
  const value=Number(text.replace(',','.'));
  if(value<0||value>10)throw Error('Điểm đội '+(k===0?'A':'B')+' phải từ 0 đến 10.');
  return value;
 });
 const complete=podium.every(Number.isFinite),winner=!complete||podium[0]===podium[1]?-1:podium[0]>podium[1]?0:1;
 const title=clean(raw.title,'Kíp lái & bảng điểm',66),note=clean(raw.note,'',70);
 const display=podium.map(n=>n===null?'—':n.toLocaleString('vi-VN',{maximumFractionDigits:2}));
 const label=!complete?'Chưa công bố kết quả':winner<0?'Hai đội đồng điểm':teams[winner]+' dẫn điểm';
 return {title,teams,podium,display,complete,winner,label,note};
}
const escape=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'})[c]);
const short=(s,n)=>s.length>n?s.slice(0,n-1)+'…':s;
function overlay(data){
 const q=model(data), T=escape, facts=q.note?T(short(q.note,66)):'ĐIỂM DO NGƯỜI DỰNG NHẬP';
 const corner=(i,x,bg,ink)=>`<rect x="${x}" y="778" width="860" height="130" rx="18" fill="${bg}" stroke="${ink}" stroke-opacity=".72" stroke-width="2"/><rect x="${x+26}" y="807" width="64" height="64" rx="12" fill="${ink}"/><text x="${x+58}" y="854" text-anchor="middle" fill="#102238" font-size="38" font-weight="800">${i===0?'A':'B'}</text><text x="${x+114}" y="852" fill="#ffffff" font-size="42" font-weight="700">${T(short(q.teams[i],26))}</text><text x="${x+812}" y="859" text-anchor="end" fill="${ink}" font-size="62" font-weight="800">${T(q.display[i])}</text>`;
 return `<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080" role="img" aria-labelledby="title"><title id="title">${T(q.title)}</title><g font-family="Segoe UI, Arial, sans-serif"><rect x="70" y="675" width="1780" height="345" rx="25" fill="#0b182a" fill-opacity=".96"/><text x="109" y="747" fill="#f8fbff" font-size="48" font-weight="800">${T(short(q.title,50))}</text>${corner(0,87,'#15344c','#91e8ff')}${corner(1,973,'#493029','#ffd39b')}<text x="109" y="978" fill="#eaf4ff" font-size="33" font-weight="700">${T(short(q.label,38))}</text><text x="1805" y="978" fill="#b4c6d5" text-anchor="end" font-size="23" font-weight="600">${facts}</text></g></svg>`;
}
return {SCENES,shots,jobs,model,overlay,numberedShot,durationOf,autopick};
});
