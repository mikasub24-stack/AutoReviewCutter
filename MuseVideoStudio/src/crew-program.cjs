/* Offline assembly for the non-firing event broadcast mode. Muse supplies all
 * moving footage. The score card is typeset once by Chromium, never Canvas. */
const fs=require('node:fs/promises');
const path=require('node:path');
const {checkTools,command,mergeVideos}=require('./merge.cjs');
async function renderScorecard(BrowserWindow,svg,png){
 const w=new BrowserWindow({show:false,width:1920,height:1080,useContentSize:true,transparent:true,backgroundColor:'#00000000',webPreferences:{offscreen:true,paintWhenInitiallyHidden:true,sandbox:true,nodeIntegration:false,contextIsolation:true,backgroundThrottling:false}});
 try{
   const page=`<!doctype html><html lang="vi"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><style>html,body{width:1920px;height:1080px;margin:0;overflow:hidden;background:transparent;}svg{position:absolute;inset:0}</style><body>${svg}</body></html>`;
   await w.loadURL('data:text/html;charset=utf-8;base64,'+Buffer.from(page).toString('base64'));
   await w.webContents.executeJavaScript('document.fonts.ready.then(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true)))))');
   const img=await w.webContents.capturePage({x:0,y:0,width:1920,height:1080});
   if(img.isEmpty())throw Error('Không chụp được thẻ điểm.');
   await fs.writeFile(png,img.resize({width:1920,height:1080}).toPNG());
 }finally{if(!w.isDestroyed())w.destroy();}
}
const tidy=n=>String(n??'').trim().replace(/[^\p{L}\p{N} _-]/gu,' ').trim().replace(/\s+/g,' ').slice(0,75)||'Chuong-trinh-kip-lai';
async function assembleCrew({jobs,ffmpeg='ffmpeg',dir,title,scoreSvg,renderCard,targetSeconds=0,onProgress=()=>{}}){
 if(!Array.isArray(jobs)||jobs.length<4||jobs.some(j=>j.status!=='completed'||!j.output))throw Error('Chưa đủ cảnh Muse.');
 const t=await checkTools(ffmpeg);
 await fs.mkdir(dir,{recursive:true});
 const tmp=await fs.mkdtemp(path.join(dir,'.chap-'));
 try{
   onProgress('Đang xếp cảnh theo kịch bản…',.79);
   const ordered=targetSeconds?fitDuration(jobs,targetSeconds):jobs;
   const out=await mergeVideos(ordered,{ffmpeg:t.ffmpeg,output:tmp,onProgress:s=>onProgress(s,.84)});
   const png=path.join(tmp,'score.png');
   onProgress('Đang tạo thẻ điểm theo số đã nhập…',.89);
   await renderCard(scoreSvg,png);
   const final=path.join(tmp,'program.mp4');
   const last=JSON.parse(await command(t.ffprobe,['-v','error','-show_entries','format=duration','-of','json',out]));
   const d=Number(last.format.duration);
   const lastShot=JSON.parse(await command(t.ffprobe,['-v','error','-show_entries','format=duration','-of','json',jobs.at(-1).output]));
   const tail=Math.min(3.4,Math.max(.12,Number(lastShot.format.duration)||.12));
   if(targetSeconds && (d<targetSeconds-1.25 || d>targetSeconds+Math.max(1.25,ordered.length/20)))throw Error('Video ghép chưa đủ thời lượng yêu cầu.');
   if(!Number.isFinite(d)||d<=0)throw Error('Độ dài chương trình không hợp lệ.');
   const actual=targetSeconds?Math.min(d,targetSeconds):d;
   onProgress('Đang render thẻ điểm và xuất MP4…',.93);
   await command(t.ffmpeg,['-hide_banner','-loglevel','error','-nostdin','-i',out,'-loop','1','-framerate','30','-i',png,
      '-filter_complex','[0:v][1:v]overlay=0:0:enable=\'gte(t,'+Math.max(0,Math.min(d-tail,actual-Math.min(2,tail))).toFixed(3)+')\':shortest=1[v]',
      '-map','[v]','-map','0:a?','-t',actual.toFixed(3),'-c:v','libx264','-threads','2','-preset','fast','-crf','17','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',final]);
   const verify=JSON.parse(await command(t.ffprobe,['-v','error','-show_entries','stream=width,height:format=duration','-of','json',final]));
   if(!verify.streams.some(s=>s.width===1920&&s.height===1080)||Math.abs(Number(verify.format.duration)-actual)>.3)throw Error('Kiểm tra video xuất Full HD không đạt.');
   const dest=path.join(dir,tidy(title)+'.mp4');await fs.copyFile(final,dest);return dest;
 }finally{await fs.rm(tmp,{recursive:true,force:true}).catch(()=>{});}
}
function fitDuration(jobs,target){
 const result=[], closing=jobs.at(-1);
 const duration=j=>Number(j.actualSeconds)||0;
 let left=target-duration(closing);
 if(left<=0)throw Error('Thời lượng cảnh kết thúc không hợp lệ.');
 for(const j of jobs.slice(0,-1)){
   if(left<.06)break;
   const value=duration(j);
   if(value<=0)throw Error('Thiếu thời lượng cảnh Muse.');
   if(value>left)result.push({...j,trimSeconds:left});else result.push(j);
   left-=Math.min(value,left);
 }
 if(left>.2)throw Error('Chưa đủ footage để dựng đúng thời lượng.');
 return [...result,closing];
}
module.exports={assembleCrew,renderScorecard,fitDuration};
