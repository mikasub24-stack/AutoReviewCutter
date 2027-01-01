const { app, BrowserWindow, ipcMain, dialog, shell, session, safeStorage, Menu, nativeImage, clipboard } = require('electron');
const fs = require('node:fs/promises');
const path = require('node:path');
const MUSE_WINDOW_ICON = path.join(__dirname, 'assets', require('node:os').platform() === 'win32' ? 'muse-studio.ico' : 'muse-studio.png');
const { Queue,stoppedError,abortable } = require('./queue.cjs');
const {saveOrderedOutput}=require('./ordered-output.cjs');
const {lockInput}=require('./locked-input.cjs');
const {REPEAT_MESSAGE,isRepeatError,FRAME_MESSAGE,variantPrompt}=require('./repeat-prompt.cjs');
const {createGate}=require('./notify-gate.cjs');
const {browserStop}=require('./browser-stop.cjs');
const {prepareBrowserProbe,clearBrowserProbeDraft}=require('./browser-probe.cjs');
const {chatDiagnostics}=require('./chat-diagnostics.cjs');
const {submitPrompt}=require('./submit-prompt.cjs');
const {ensureAttachmentInput,composerAttachmentSnapshot}=require('./attachment-input.cjs');
const {imageSources,attachmentState}=require('./attachment-ready.cjs');
const {beginTracking,pollTracking,downloadAction,answerChoice,endTracking,readTrackedImage,readTrackedClip}=require('./muse-tracker.cjs');
const { decodeDataUrl,saveImageBuffer,sniffImage } = require('./image-save.cjs');
const {captureElectronDownload,validateVideo}=require('./download-capture.cjs');
const {triggerDownload}=require('./download-trigger.cjs');
const {loadStartupState}=require('./startup-state.cjs');
const {createLicense,deviceCode,LIFE_MESSAGE}=require('./license.cjs');
const {payment}=require('./payment.cjs');
const {createVoiceService}=require('./story-voice.cjs');
const macSupport=require('./mac-support.cjs');
const hostPlatform=require('node:os').platform();   // không dùng `process` trực tiếp: test vòng đời chạy main.cjs trong sandbox không có nó
if(hostPlatform==='darwin')process.env.PATH=macSupport.augmentPath(process.env.PATH,hostPlatform);
const {createStoryService,storyFolder,freeStoryId}=require('./story-service.cjs');
const {restoreFolder,extractLastFrame,frameSimilarity,assembleRestore,planAssembly,MUSIC_EXT}=require('./restore-render.cjs');
const restorePlan=require('./restore-plan.js');
const wildPlan=require('./wild-plan.js');
const {createWildWriter}=require('./wild-write.cjs');
// Tab «Động vật hoang dã»: mỗi phim một thư mục DongVat/<mã phim>; hai tab chuỗi cảnh (Dọn nhà, Động vật) dùng chung luật nối khung cuối.
const toonRender=require('./toon-render.cjs');
const toonSfx=require('./toon-sfx.cjs');
// Phim hoạt hình hài vui (mã bắt đầu bằng «HH-») nằm trong thư mục HoatHinh riêng.
const isToonId=id=>/^HH-/.test(String(id||''));
const wildFolder=(output,id)=>path.join(output,isToonId(id)?'HoatHinh':'DongVat',String(id||'Phim').replace(/[^\w-]/g,'')||'Phim');
const pairPlan=require('./pair-plan.js');
const pairMusic=require('./pair-music.cjs');
const {createPairWriter}=require('./pair-write.cjs');
const {assemblePair,makePairThumbnail}=require('./pair-render.cjs');
const {createWindowHud}=require('./pair-hud-window.cjs');
// Tab «So sánh song song»: mỗi video một thư mục SoSanh/<mã>.
const pairFolder=(output,id)=>path.join(output,'SoSanh',String(id||'Phim').replace(/[^\w-]/g,'')||'Phim');
// Tên file gợi ý khi «Lưu thumbnail…»: đúng tên video (tiêu đề đăng nếu có, nếu không thì tên video) + « - thumbnail.jpg», giống nút «Lưu video…».
const thumbSaveName=meta=>(String((meta&&(meta.publish?.title||meta.name))||'video').replace(/[\\/:*?"<>|\x00-\x1f]+/g,' ').replace(/\s+/g,' ').trim().slice(0,100)||'video')+' - thumbnail.jpg';
const isChained=job=>job.kind==='restore'||job.kind==='wild'||job.kind==='pair';
// Chế độ «Khí tài đối đầu» của tab So sánh song song: cần key đã mua (30 ngày trở lên); các chế độ/tab dài hạn khác vẫn cần gói Năm hoặc Vĩnh viễn.
const chainGate=(license,job)=>job&&job.kind==='pair'&&job.mode==='gear'?license.requirePaid():job&&job.kind==='wild'&&isToonId(job.storyId)?license.requireLifetime():license.requireLongTerm();
const pairGate=(license,mode)=>mode==='gear'?license.requirePaid():license.requireLongTerm();
const chainFolder=job=>job.kind==='wild'?wildFolder(settings.output,job.storyId):job.kind==='pair'?pairFolder(settings.output,job.storyId):restoreFolder(settings.output,job.storyId);
const {createStoryAnalyzer}=require('./story-analyze.cjs');
const mapPlan=require('./maphist-plan.js');
const {createMapWriter}=require('./maphist-write.cjs');
const {takenAccounts,pickAccount,preferredAccounts,orderAccounts}=require('./account-pick.cjs');
const {createMapService,artFingerprint,matchingArtFile}=require('./maphist-service.cjs');
const {createZoomService,FOLDER:ZOOM_FOLDER}=require('./zoom-service.cjs');
const {createTipsWriter}=require('./tips/write.cjs');
const {createTipsService,FOLDER:TIPS_FOLDER}=require('./tips/service.cjs');
// Tab «Video mẹo kiểu hôm qua»: bộ vẽ Python + C++ của video 10 mẹo hôm 26/12 (nhánh muse-ve-paint).
const {createTipsService:createVmeoService,FOLDER:VMEO_FOLDER}=require('./tips-service.cjs');
const {createTipsWriter:createVmeoWriter}=require('./tips-write.cjs');
const zoomPlan=require('./zoom-plan.js');
const {createWindowFrames}=require('./maphist-frames.cjs');
const {createLifeWriter}=require('./life-write.cjs');
const {createModelLibrary}=require('./life-model-library.cjs');
const {createLifeService}=require('./life-service.cjs');
const {createBlenderFrames}=require('./life-blender.cjs');
const {createUnrealFrames}=require('./life-unreal.cjs');
const {createUnrealSetup}=require('./life-unreal-setup.cjs');
const {createBlenderRuntime}=require('./life-blender-install.cjs');
const {createLifeFeature}=require('./life-main.cjs');
// Tab «Bản đồ lịch sử»: mỗi video một thư mục BanDo/<mã>.
const mapFolder=(output,id)=>path.join(output,'BanDo',String(id||'BanDo').replace(/[^\w-]/g,'')||'BanDo');
let licenseManager,paymentDetails,voiceService,storyService,storyAnalyzer,wildBuilder,wildWriter,mapWriter,mapService,zoomService,tipsService,vmeoService,vmeoWriter,vmeoThumbState=null,pairWriter,pairHud,lifeWriter,lifeService,lifeFeature,unrealSetup;
let handlers;   // các lệnh IPC; khai báo ngoài hàm khởi tạo để các hàm chạy nền (tự chạy lại sau hết hạn mức, tab Động vật) gọi được handlers.start
const { mergeVideos, checkTools } = require('./merge.cjs');
let crewProgramInFlight=false,crewProgramStopRequested=false;
const crewFolder=(id)=>path.join(settings.output,'KipLai',String(id).replace(/[^a-zA-Z0-9-]/g,''));
const { exportEditPackage } = require('./edit-package.cjs');
const { createSessionStore } = require('./session-store.cjs');
const { resolveBrowser } = require('./browser-discovery.cjs');
const { launchExternalBrowser } = require('./external-browser.cjs');
const proxyKit = require('./proxy.cjs');
const { startFlowBrowser, FLOW_URL } = require('./flow-browser.cjs');
const { createFlowRunner } = require('./flow-runner.cjs');
const flowDriver = require('./flow-driver.cjs');
const { createHash,randomUUID } = require('node:crypto');
// Tab «Zoom khoa học» vẽ bằng WebGL: máy không có card đồ họa vẫn dựng được (chậm hơn) nhờ vẽ phần mềm; có card thì vẫn dùng card.
try{app.commandLine?.appendSwitch?.('enable-unsafe-swiftshader');}catch{/* bản Electron không có công tắc này */}
const ownsInstance = app.requestSingleInstanceLock({appId:'local.musevideostudio.app'});
if (!ownsInstance) app.quit();
let pendingFocus=false,closePrompt=null;
function focusMain(){if(flushingQuit)return;if(!main||main.isDestroyed()){pendingFocus=true;return;}if(main.isMinimized())main.restore();main.show();main.focus();pendingFocus=false;}
app.on('second-instance',focusMain);
let packaging = false, packageProgress = '', editPackageDir = '', packageError = '';
let merging = false, mergeProgress = '', mergedOutput = '', mergeError = '';
let main, queue, settings, stateFile;
const browsers = new Map(), profiles = new Map(), opening = new Map(), externalLaunches = new Map(), browserWarnings = new Map();
let quitAllowed = false, flushingQuit = false, starting = false, runEpoch=0, nextAccount=0,stopping=false;
let testing=false,probeController,probeSettled,startError='';
const probeMutations=new Set();
async function probeMutation(promise){probeMutations.add(promise);try{return await promise;}finally{probeMutations.delete(promise);}}
const browserTests=new Map();
const nextDispatchAt=new Map();
const MAX_ACCOUNTS = 10;
// Tên ngắn của tài khoản đặt ở ĐẦU tiêu đề cửa sổ trình duyệt tích hợp: TK1 … TK10.
const accountTag = index => `TK${Number(index) + 1}`;
const accountTitle = (index, pageTitle) => { const t = String(pageTitle || '').replace(/^TK\d+\s*[·\-—]\s*/, '').trim(); return `${accountTag(index)} · ${t || 'Muse'}`; };
const resettingAccounts = new Set(), accountResets = new Map();
const AUTO_SWITCH_MINUTES = 10;   // cảnh chờ Muse quá chừng này mà chưa có kết quả thì tự chuyển sang tài khoản khác (cần chạy song song từ 2 tài khoản)
const defaults = { language:'en', accountSessionIds:{}, createAccount:0, dispatchMode:'parallel', cooldownSeconds:3, messageSelector:'', stopSelector:'', attachmentReadySelector:'', browserChoice: 'builtin', browserPath: '', output: '', autoMerge: false, autoPackage: false, ffmpeg: 'ffmpeg', restoreStories: {}, accountCount: 2, composer: 'textarea, [contenteditable="true"][role="textbox"], [contenteditable="true"][data-placeholder]', fileInput: 'input[type="file"]', submit: '', video: 'video', image: 'img', timeoutMinutes: 15, flowProjectUrl: '', flowParallel: 3, flowModel: 'lite', proxyMode: 'off', proxyCustom: '' };
function ui(vi,en){return settings?.language==='vi'?vi:en;}
async function atomic(file, data) { await fs.writeFile(file + '.tmp', typeof data === 'string' ? data : JSON.stringify(data, null, 2)); await fs.rename(file + '.tmp', file); }
// Mẹo Mộc: thư mục Muse đã viết có script.json mà chưa có video dài .mp4 thì còn dở, bấm «Làm tiếp» là dựng tiếp không viết lại.
function vmeoHasVideo(dir){try{return Boolean(dir)&&require('fs').readdirSync(dir).some(f=>/\.mp4$/i.test(f)&&!/\.part\.mp4$/i.test(f));}catch{return false;}}
function vmeoUnfinished(dir){try{return Boolean(dir)&&require('fs').existsSync(path.join(dir,'script.json'))&&!vmeoHasVideo(dir);}catch{return false;}}
function snapshot() {
  return {version:app.getVersion?.()||require('../package.json').version,jobs:queue.jobs,noVideo:queue.active?[...queue.noVideo]:[],resting:queue.exhaustedAccounts().sort((a,b)=>a-b),restingUntil:queue.exhausted.size?queue.nextExhaustedAt():0,settings,license:licenseManager?.status(),payment:paymentDetails,starting,stopping,testing,startError,browserTests:Array.from({length:settings.accountCount},(_,index)=>{const t=browserTests.get(index),live=Boolean(t?.browser&&t.browser===browsers.get(index)&&!t.browser.isDestroyed()),status=t?.status==='ready'&&!live?'stale':t?.status||'not-tested';return {index,status,message:status==='stale'?'Trình duyệt đã đóng hoặc đổi · Test lại':t?.message||'Câu bắt đầu: tùy chọn',echoSeen:live&&Boolean(t?.echoSeen),replySeen:live&&Boolean(t?.replySeen)};}),resettingAccounts:[...resettingAccounts],active:queue.active,paused:queue.paused,merging,mergeProgress,mergedOutput,mergeError,packaging,packageProgress,editPackageDir,packageError,restore:{...restoreState,stories:settings.restoreStories||{}},wild:{...wildState,stories:settings.wildStories||{},write:wildWriter?.status()||{},build:wildBuilder?.status()||{}},pair:{...pairState,stories:settings.pairStories||{},write:pairWriter?.status()||{}},maphist:{...mapState,runs:settings.mapRuns||{},write:mapWriter?.status()||{},build:mapService?.status()||{}},zoom:{...(zoomService?.status()||{}),last:settings.zoomLast||null},tips:{...(tipsService?.status()||{}),last:settings.tipsLast||null},vmeo:{...(vmeoService?.status()||{}),last:vmeoService?.status()?.last||settings.vmeoLast||null,thumbs:vmeoThumbState,writer:vmeoWriter?.status()||{},museDir:settings.tipsMuseDir||'',unfinished:vmeoUnfinished(settings.tipsMuseDir),hasVideo:vmeoHasVideo(settings.tipsMuseDir),chatterbox:Boolean(voiceService?.status()?.ready?.chatterbox),voiceSetup:voiceService?.status()?.setupBusy?String(voiceService.status().setupMessage||'Đang cài Chatterbox…'):''},life:{...(lifeFeature?.status()||{runs:{}}),unreal:unrealSetup?.status()||{}},story:{...(storyService?.status()||{}),analyze:storyAnalyzer?.status()||{},voice:voiceService?.status()||{}},
    crewProgram:crewProgramStatus(),proxy:proxyStatus(),flow:{open:Boolean(flowBrowser&&!flowBrowser.isClosed()),opening:Boolean(flowLaunch)},
    accounts:Array.from({length:Math.max(settings.accountCount,MAX_ACCOUNTS)},(_,index)=>{
      const browser=browsers.get(index),external=settings.browserChoice !== 'builtin';
      return {index,opened:Boolean(browser && !browser.isDestroyed()),rememberSession:external ? Boolean(browser?.external && browser.isSessionEnabled()) : profiles.get(index)?.store.isEnabled() || false,warning:external ? browserWarnings.get(index) || '' : profiles.get(index)?.warning || ''};
    })};
}

// 250 ms; MUSE_NOTIFY_MS=0 (tests) gives every update. `require('node:process')` because the test sandboxes have no `process` global.
let notifyMinMs = 250;
try { const v = require('node:process').env.MUSE_NOTIFY_MS; if (v !== undefined && v !== '') notifyMinMs = Number(v); } catch { /* mặc định */ }
const notifyGate = createGate(() => { if (main && !main.isDestroyed()) main.webContents.send('studio:update', snapshot()); }, { minMs: notifyMinMs });
function notify() { notifyGate(); }
let stateWrites = Promise.resolve();
async function save() { const data = JSON.stringify({ jobs: queue.jobs, settings, mergedOutput, mergeError, editPackageDir, packageError, configVersion: 2, dispatchRevision: 1 }); const write = stateWrites.then(() => atomic(stateFile, data)); stateWrites = write.catch(() => {}); await write; }
function crewPrompt(id,number,attempt=0){
  const base=require('./contest-broadcast.js').numberedShot(Number(number))?.prompt;
  if(!base||!/^KL-[a-f0-9-]{36}$/i.test(id))return '';
  const variation=Number.parseInt(createHash('sha256').update(id).digest('hex').slice(0,7),16)+Math.max(0,Number(attempt)||0)+1;
  return variantPrompt(base,variation);
}
function crewProgramStatus(){
  const p=settings?.crewProgram;
  if(!p)return {phase:'idle'};
  const own=queue?.jobs.filter(j=>j.kind==='crew'&&j.storyId===p.id)||[];
  const totalClips=p.total||own.length||8,completedClips=own.filter(j=>j.status==='completed'&&j.output).length;
  let {phase,message,progress,outputFile,error}=p;
  if(phase==='clips'&&crewProgramInFlight){
    message='Muse đã tạo '+completedClips+'/'+own.length+' cảnh đã gửi · mục tiêu '+(p.targetSeconds/60)+' phút';
    const completedSeconds=(p.seconds||0)+Math.max(0,completedClips-(p.measuredClips||0))*(p.average||8);
    progress=.06+.68*Math.min(1,completedSeconds/p.targetSeconds);
  }
  if(!crewProgramInFlight&&['queue','clips','montage'].includes(phase)){
    phase='error';error='Lượt trước bị gián đoạn. Bấm Tạo chương trình với thông tin cũ để tiếp tục.';
  }
  return {phase,message,progress,outputFile,error,completedClips,totalClips};
}
async function crewAdd(p,numbers){
  const pack=require('./contest-broadcast.js');
  const compiled=numbers.map(n=>{
    const scene=pack.numberedShot(n);
    if(!scene)throw Error('Không lập được cảnh '+n+'.');
    return {kind:'crew',storyId:p.id,title:scene.label,number:n,prompt:crewPrompt(p.id,n),aspect:'16:9'};
  });
  await queue.add(compiled);
  const list=queue.jobs.filter(j=>j.kind==='crew'&&j.storyId===p.id).sort((a,b)=>a.number-b.number).map(({number,title,prompt})=>({number,title,prompt}));
  await atomic(path.join(crewFolder(p.id),'kich-ban.json'),{form:p.form,targetMinutes:p.targetSeconds/60,scenes:list});
}
async function crewFinish(id){
  const p=settings.crewProgram;
  if(p?.id!==id||!crewProgramInFlight||flushingQuit)return;
  let continuing=false;
  try{
    const jobs=queue.jobs.filter(j=>j.kind==='crew'&&j.storyId===id).sort((a,b)=>a.number-b.number);
    if(jobs.length<4||jobs.some(j=>j.status!=='completed'||!j.output)){
      const fail=jobs.find(j=>j.error);
      throw Error(fail?.error||'Chưa đủ cảnh Muse. Bấm lại để tiếp tục, tool giữ các clip đã xong.');
    }
    const {command}=require('./merge.cjs');
    const {assembleCrew,renderScorecard}=require('./crew-program.cjs');
    const {overlay}=require('./contest-broadcast.js'),t=await checkTools(settings.ffmpeg);
    p.durations=p.durations||{};
    for(const j of jobs){
      const cached=p.durations[j.id];
      if(!cached||cached.file!==j.output){
        const info=JSON.parse(await command(t.ffprobe,['-v','error','-show_entries','format=duration','-of','json',j.output]));
        const value=Number(info.format?.duration);
        if(!Number.isFinite(value)||value<.3||value>120)throw Error('Cảnh '+j.title+' có độ dài không hợp lệ.');
        p.durations[j.id]={file:j.output,value};
      }
      j.actualSeconds=p.durations[j.id].value;
    }
    if(crewProgramStopRequested||flushingQuit)throw Error('Đã dừng. Bấm Tạo chương trình để tiếp tục các cảnh còn thiếu.');
    p.seconds=jobs.reduce((n,j)=>n+j.actualSeconds,0);p.measuredClips=jobs.length;p.average=p.seconds/jobs.length;
    await save();notify();
    if(p.seconds<p.targetSeconds+.10){
      if(queue.paused||stopping||flushingQuit||crewProgramStopRequested)throw Error('Đã dừng. Bấm Tạo chương trình để tiếp tục các cảnh còn thiếu.');
      const left=p.cap-jobs.length;
      if(left<=0)throw Error('Đã đạt giới hạn '+p.cap+' clip nhưng nguồn vẫn thiếu thời lượng. Không dựng lặp cảnh hoặc gửi thêm tự động.');
      const count=Math.min(left,Math.min(90,Math.max(1,Math.ceil((p.targetSeconds + .12-p.seconds)/p.average))));
      const last=Math.max(...jobs.filter(j=>j.number!==999).map(j=>j.number));
      await crewAdd(p,Array.from({length:count},(_,i)=>last+i+1));p.total=jobs.length+count;
      await save();notify();
      if(queue.active||starting||crewProgramStopRequested)throw Error('Đã dừng hoặc Muse đang thực hiện việc khác. Bấm Tạo chương trình để tiếp tục.');
      continuing=true;
      try{await handlers.start({kind:'crew',storyId:id,auto:true});}catch(e){continuing=false;throw e;}
      return;
    }
    p.phase='montage';p.progress=.77;p.message='Đang dựng chương trình';merging=true;await save();notify();
    try{
      p.outputFile=await assembleCrew({jobs,ffmpeg:settings.ffmpeg,dir:crewFolder(id),title:p.form.title,targetSeconds:p.targetSeconds,scoreSvg:overlay(p.form),renderCard:(svg,png)=>renderScorecard(BrowserWindow,svg,png),
        onProgress:(message,progress)=>{Object.assign(p,{message,progress});notify();}});
    }finally{merging=false;}
    Object.assign(p,{phase:'done',progress:1,message:'Đã xuất chương trình MP4 1920 × 1080',error:''});
  }catch(e){Object.assign(p,{phase:'error',error:e.message,message:'Chưa xuất xong.'});}
  finally{if(!continuing)crewProgramInFlight=false;await save();notify();}
}
async function crewProgramStart(raw){
  if(crewProgramInFlight||accountOperationBusy()||museLeases.size||resettingAccounts.size)throw Error('Chờ tác vụ Muse đang chạy xong.');
  if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
  const pack=require('./contest-broadcast.js'),r=raw&&typeof raw==='object'?raw:{};
  const base=pack.model(r);
  const minutes=pack.durationOf(r.durationMinutes);
  const input={title:String(r.title||'').trim().slice(0,66),teamA:String(r.teamA||'').trim().slice(0,26),teamB:String(r.teamB||'').trim().slice(0,26),
    scoreA:base.podium[0],scoreB:base.podium[1],note:base.note,durationMinutes:minutes};
  if(r.acceptClipBudget!==true)throw Error('Cần xác nhận số clip Muse dự kiến của chương trình.');
  crewProgramInFlight=true;crewProgramStopRequested=false;
  let p=null;
  try{
    await licenseManager.ensureAllowed();
    await checkTools(settings.ffmpeg);
    if(accountOperationBusy()||museLeases.size||resettingAccounts.size)throw Error('Muse đang xử lý việc khác. Chờ xong rồi thử lại.');
    const previous=settings.crewProgram;
    const oldJobs=previous?queue.jobs.filter(j=>j.kind==='crew'&&j.storyId===previous.id):[];
    if(previous&&previous.phase!=='done'&&JSON.stringify(previous.input)===JSON.stringify(input)&&oldJobs.length>=8){
      p=previous;Object.assign(p,{phase:'queue',progress:.04,error:'',message:'Đang tiếp tục chương trình'});
    }else{
      const id='KL-'+randomUUID(),seed=Number.parseInt(id.slice(3,10),16),targetSeconds=minutes*60;
      const made=pack.model(pack.autopick(input,seed));
      const form={title:made.title,teamA:made.teams[0],teamB:made.teams[1],scoreA:made.podium[0],scoreB:made.podium[1],note:made.note};
      p=settings.crewProgram={id,input,form,targetSeconds,total:8,cap:Math.ceil(targetSeconds/4),phase:'queue',progress:.04,error:'',message:'Đã lập kịch bản mở màn và các phần của chương trình'};
      await fs.mkdir(crewFolder(id),{recursive:true});
      await crewAdd(p,[1,2,3,4,5,6,7,999]);
    }
    p.phase='clips';await save();notify();
    return await handlers.start({kind:'crew',storyId:p.id});
  }catch(e){
    crewProgramInFlight=false;
    if(p){Object.assign(p,{phase:'error',error:e.message});await save().catch(()=>{});notify();}
    throw e;
  }
}
function assertMuse(muse) {
  if (!muse || muse.isDestroyed()) throw Error('Mở Muse và đăng nhập trước khi chạy.');
  const u = new URL(muse.external ? muse.url() : muse.webContents.getURL());
  if (u.protocol !== 'https:' || !(u.hostname === 'muse.ai' || u.hostname.endsWith('.muse.ai'))) throw Error('Hãy mở trang chat trên muse.ai.');
}
async function dom(muse, fn, arg, timeoutMs=20000) {
  assertMuse(muse);let timer;
  const pending=muse.external?muse.evaluate(fn,arg):muse.webContents.executeJavaScript(`(${fn.toString()})(${JSON.stringify(arg)})`,true);
  try{return await Promise.race([pending,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Object.assign(Error('Trang Muse không phản hồi tạm thời; đang chờ kết nối lại.'),{code:'MUSE_DOM_TIMEOUT'})),timeoutMs);timer.unref?.();})]);}
  finally{clearTimeout(timer);}
}
async function prepareNativeProfile(index) {
  let profile=profiles.get(index);
  if(!profile) {
    const accountSession=session.fromPartition(`persist:muse-account-${index+1}`);
    profile={session:accountSession,store:null,warning:''};
    profile.store=createSessionStore({session:accountSession,safeStorage,file:path.join(app.getPath('userData'),'account-sessions',`account-${index+1}.enc`),onError:message=>{profile.warning=message;notify();}});
    profiles.set(index,profile);
    profile.ready=(async()=>{
      await applyProxyTo(accountSession);
      const status=await profile.store.restore();
      profile.warning=status.error || (!status.available ? 'Máy chưa hỗ trợ lưu mã hóa cookie phiên; cookie có thời hạn vẫn được lưu trong hồ sơ.' : '');
      profile.store.start();
    })();
  }
  await profile.ready;return profile;
}
// ── Proxy cho các tab trình duyệt Muse (xem proxy.cjs) ─────────────────────────────
// Tắt = đi thẳng như cũ. Bật = mọi tab Muse (tích hợp và Chrome / Edge ngoài) đi qua proxy;
// chưa có proxy chạy được hoặc proxy chết thì tab bị chặn và app báo, không bao giờ âm thầm đi thẳng.
const PROXY_ERRORS=new Set([-111,-115,-118,-120,-121,-130]);   // TUNNEL / PROXY_AUTH / TIMED_OUT / SOCKS / PROXY_CONNECTION_FAILED
let proxyState={status:'off',current:null,backups:[],message:'',progress:null,checkedAt:0};
let proxyFinding=null,proxyGen=0,proxyAbort=null,proxySoonTimer=null;
const deadProxies=new Set();
function proxyMode(){const m=settings?.proxyMode;return m==='custom'||proxyKit.COUNTRIES[m]?m:'off';}
function proxyActive(){return proxyMode()!=='off'&&proxyState.status==='ready'?proxyState.current:null;}
function wantedProxyServer(){return proxyKit.playwrightProxy(proxyActive())?.server||'';}
function staleExternal(){const want=wantedProxyServer();return [...browsers.entries()].filter(([,b])=>b?.external&&!b.isDestroyed()&&(b.proxyServer||'')!==want).map(([i])=>i);}
function flowStale(){return Boolean(flowBrowser&&!flowBrowser.isClosed()&&(flowBrowser.proxyServer||'')!==wantedProxyServer());}
function externalProxyStale(){return staleExternal().length>0||flowStale();}
// Đổi proxy: cửa sổ Chrome / Edge (Muse và Flow) chỉ nhận proxy lúc mở, nên app tự đóng rồi mở lại chúng khi không có việc đang chạy.
// Tab tích hợp đổi ngay; tab nào vừa lỗi vì proxy thì tải lại khi proxy chạy được.
const proxyReopening=new Set();let proxyReopenRun=null;
function proxyIdle(){return !accountOperationBusy()&&!museLeases.size&&!flowLaunch&&!proxyFinding;}
function reopenStaleBrowsers(){
  if(proxyReopenRun||flushingQuit||!proxyIdle())return proxyReopenRun;
  if(proxyMode()!=='off'&&proxyState.status!=='ready')return null;   // đang tìm / lỗi: cửa sổ cũ cứ giữ, không mở lại sang mạng thật
  const stale=staleExternal(),flow=flowStale(),reload=[...browsers.values()].filter(b=>b&&!b.external&&!b.isDestroyed()&&b.proxyFailed&&proxyActive());
  if(!stale.length&&!flow&&!reload.length)return null;
  proxyReopenRun=(async()=>{
    for(const w of reload){w.proxyFailed=false;try{w.webContents.reload();}catch{}}
    for(const index of stale){
      const b=browsers.get(index);proxyReopening.add(index);
      try{await b.close();browsers.delete(index);if(!flushingQuit)await openMuse(index);}catch{}finally{proxyReopening.delete(index);}
    }
    if(flow&&!flushingQuit){const f=flowBrowser;try{await f.close();}catch{}if(flowBrowser===f)flowBrowser=null;try{await ensureFlowBrowser();}catch{}}
    notify();
  })().finally(()=>{proxyReopenRun=null;});
  return proxyReopenRun;
}
function proxyStatus(){
  const mode=proxyMode(),c=proxyState.current;
  return {mode,custom:settings?.proxyCustom||'',countries:proxyKit.COUNTRIES,status:mode==='off'?'off':proxyState.status,message:mode==='off'?'':proxyState.message,progress:mode==='off'?null:proxyState.progress,
    current:mode!=='off'&&c&&proxyState.status==='ready'?{label:proxyKit.proxyLabel(c),country:c.country||'',countryName:proxyKit.COUNTRIES[c.country]||c.country||'',ip:c.ip||'',ms:c.ms||0}:null,externalStale:externalProxyStale()};
}
async function applyProxyTo(ses){
  if(!ses?.setProxy)return;
  try{
    if(proxyMode()==='off')await ses.setProxy({mode:'direct'});
    else{const p=proxyActive();await ses.setProxy({mode:'fixed_servers',proxyRules:p?proxyKit.electronRules(p):proxyKit.BLACKHOLE,proxyBypassRules:'<-loopback>'});}
    await ses.closeAllConnections?.();
  }catch{}
}
async function applyProxyAll(){for(const prof of profiles.values())await applyProxyTo(prof.session);notify();setTimeout(()=>{try{reopenStaleBrowsers();}catch{}},0);}
async function proxyFail(message){proxyState={...proxyState,status:'error',current:null,message,progress:null};await applyProxyAll();}
function findProxyNow(){
  if(proxyFinding&&proxyFinding.gen===proxyGen)return proxyFinding;
  const gen=proxyGen,mode=proxyMode(),ac=proxyAbort=new AbortController(),live=()=>gen===proxyGen;
  const run=(async()=>{
    if(mode==='off')return;
    try{
      if(mode==='custom'){
        let p;try{p=proxyKit.parseProxy(settings.proxyCustom);}catch(e){await proxyFail(e.message);return;}
        proxyState={...proxyState,status:'finding',current:null,message:'Đang thử proxy riêng…',progress:null};await applyProxyAll();
        const r=await proxyKit.probeProxy(p,{timeoutMs:15000});
        if(!live())return;
        if(!r.ok){await proxyFail(`Proxy riêng không chạy được: ${r.error}. Tab Muse đang bị chặn, không đi thẳng.`);return;}
        proxyState={status:'ready',current:{...p,country:r.country,ip:r.ip,ms:r.ms},backups:[],message:'',progress:null,checkedAt:Date.now()};
      } else {
        const name=proxyKit.COUNTRIES[mode];
        let backups=(proxyState.backups||[]).filter(b=>b.country===mode&&!deadProxies.has(proxyKit.proxyKey(b)));
        proxyState={...proxyState,status:'finding',current:null,message:`Đang tìm proxy miễn phí ở ${name}…`,progress:{tried:0,total:0,found:0}};await applyProxyAll();
        while(backups.length&&live()){
          const b=backups.shift(),r=await proxyKit.probeProxy(b);
          if(!live())return;
          if(r.ok&&r.country===mode){proxyState={status:'ready',current:{...b,ip:r.ip,ms:r.ms},backups,message:'',progress:null,checkedAt:Date.now()};await applyProxyAll();return;}
          deadProxies.add(proxyKit.proxyKey(b));
        }
        const good=await proxyKit.findProxies(mode,{exclude:deadProxies,signal:ac.signal,onProgress:pr=>{if(live()){proxyState.progress=pr;notify();}}});
        if(!live())return;
        if(!good.length){await proxyFail(`Chưa tìm được proxy miễn phí ở ${name} chạy được với Muse. Bấm «Tìm proxy khác» để thử lại, hoặc chọn nước khác. Tab Muse đang bị chặn, không đi thẳng.`);return;}
        proxyState={status:'ready',current:good[0],backups:good.slice(1),message:'',progress:null,checkedAt:Date.now()};
      }
      await applyProxyAll();
    }catch(e){if(live())await proxyFail(`${e.message} Tab Muse đang bị chặn, không đi thẳng.`);}
  })();
  proxyFinding=Object.assign(run.finally(()=>{if(proxyFinding?.gen===gen)proxyFinding=null;}),{gen});
  return proxyFinding;
}
function proxyRestart(){proxyGen++;proxyAbort?.abort();proxyFinding=null;}
async function ensureProxyReady(){
  if(proxyMode()==='off')return;
  if(proxyState.status!=='ready')await findProxyNow();
  if(proxyState.status!=='ready')throw Error(proxyState.message||'Proxy đang bật nhưng chưa có proxy chạy được.');
}
async function proxyHealth(){
  if(proxyMode()==='off'||proxyState.status!=='ready'||proxyFinding)return;
  if(![...browsers.values()].some(b=>b&&!b.isDestroyed()))return;
  const cur=proxyState.current,r=await proxyKit.probeProxy(cur,{timeoutMs:12000});
  if(proxyState.current!==cur)return;
  if(r.ok){proxyState.checkedAt=Date.now();return;}
  if(proxyMode()==='custom'){await proxyFail(`Proxy riêng vừa ngừng chạy (${r.error}). Tab Muse đang bị chặn, không đi thẳng.`);return;}
  deadProxies.add(proxyKit.proxyKey(cur));
  proxyState={...proxyState,status:'finding',current:null,message:'Proxy vừa ngừng chạy, đang tìm cái khác…'};await applyProxyAll();
  await findProxyNow();
}
function proxyCheckSoon(){clearTimeout(proxySoonTimer);proxySoonTimer=setTimeout(()=>proxyHealth().catch(()=>{}),3000);proxySoonTimer.unref?.();}
async function setProxyMode(data){
  const mode=String(data?.mode||'off');
  if(mode!=='off'&&mode!=='custom'&&!proxyKit.COUNTRIES[mode])throw Error('Chọn quốc gia proxy hợp lệ.');
  const custom=typeof data?.custom==='string'?data.custom.trim().slice(0,400):settings.proxyCustom||'';
  if(mode==='custom')proxyKit.parseProxy(custom);
  const changed=mode!==proxyMode()||(mode==='custom'&&custom!==settings.proxyCustom);
  settings={...settings,proxyMode:mode,proxyCustom:custom};await save();
  if(changed){proxyRestart();proxyState={status:mode==='off'?'off':'finding',current:null,backups:[],message:'',progress:null,checkedAt:0};await applyProxyAll();if(mode!=='off')findProxyNow();}
  return snapshot();
}
async function findOtherProxy(){
  if(proxyMode()==='off')return snapshot();
  if(proxyMode()!=='custom'&&proxyState.current)deadProxies.add(proxyKit.proxyKey(proxyState.current));
  proxyRestart();proxyState={...proxyState,status:'finding',current:null};await applyProxyAll();findProxyNow();
  return snapshot();
}
// Chạy hàng đợi chỉ dùng các tài khoản trong "Chạy song song" (accountCount);
// đăng nhập / mở / đăng xuất thì được dùng cả 10 tài khoản để đăng nhập sẵn.
function validAccount(index) {
  if(!Number.isInteger(index) || index<0 || index>=settings.accountCount) throw Error('Tài khoản không hợp lệ.');
}
function validLoginAccount(index) {
  if(!Number.isInteger(index) || index<0 || index>=MAX_ACCOUNTS) throw Error('Tài khoản không hợp lệ.');
}
function accountProfileKey(index) {
  const type=settings.browserChoice==='custom'?'custom-'+createHash('sha256').update(resolveBrowser({choice:'custom',customPath:settings.browserPath})).digest('hex').slice(0,16):settings.browserChoice;
  return `${type}/account-${index+1}`;
}
function sessionId(key) {
  if(!settings.accountSessionIds||Array.isArray(settings.accountSessionIds)||typeof settings.accountSessionIds!=='object')settings.accountSessionIds={};
  return settings.accountSessionIds[key] || (settings.accountSessionIds[key]=randomUUID());
}
async function ensureExternalBrowser(index) {
  const existing=browsers.get(index);
  if(existing?.external && !existing.isDestroyed()) return existing;
  if(externalLaunches.has(index)) return externalLaunches.get(index);
  const executablePath=resolveBrowser({choice:settings.browserChoice,customPath:settings.browserPath});
  const key=settings.browserChoice==='custom' ? 'custom-'+createHash('sha256').update(executablePath).digest('hex').slice(0,16) : settings.browserChoice;
  const launch=(async()=>{
    const browser=await launchExternalBrowser({executablePath,profileDir:path.join(app.getPath('userData'),'external-browser-profiles',key,`account-${index+1}`),sessionFile:path.join(app.getPath('userData'),'external-account-sessions',key,`account-${index+1}.enc`),safeStorage,deferMuseNavigation:true,proxy:proxyKit.playwrightProxy(proxyActive()),onWarning:message=>{browserWarnings.set(index,message);notify();},onClosed:()=>{if(!flushingQuit && !resettingAccounts.has(index) && !proxyReopening.has(index))museWindowClosed(index);notify();}});
    if(flushingQuit) {await browser.close();return null;}
    browsers.set(index,browser);return browser;
  })();
  externalLaunches.set(index,launch);
  try{return await launch;}finally{externalLaunches.delete(index);}
}
async function openMuse(index = 0) {
  validLoginAccount(index);
  closedMuseAccounts.delete(index);
  badMuseAccounts.delete(index);   // người dùng mở lại / đăng nhập lại tài khoản này thì dùng được trở lại
  if(resettingAccounts.size) throw Error('Chờ đăng xuất tài khoản hoàn tất trước khi mở Muse.');
  if(opening.has(index)) return opening.get(index);
  const task=(async()=>{
    try {
      await ensureProxyReady();
      const existing=browsers.get(index);
      if(existing && !existing.isDestroyed() && existing.museStarted) {
        if(!flushingQuit) await existing.show();return;
      }
      if(settings.browserChoice!=='builtin') {
        const browser=await ensureExternalBrowser(index);
        if(!browser || flushingQuit) return;
        if(flushingQuit) return;
        await browser.openMuse();browser.museStarted=true;notify();return;
      }
      const profile=await prepareNativeProfile(index);
      if(flushingQuit) return;
      if(flushingQuit) return;
      const muse=new BrowserWindow({icon:MUSE_WINDOW_ICON,width:1250,height:850,title:`${accountTag(index)} · Muse`,webPreferences:{session:profile.session,backgroundThrottling:false,nodeIntegration:false,contextIsolation:true,sandbox:true}});
      muse.setMenu(null);muse.setMenuBarVisibility(false);
      // Trang muse.ai tự đổi tiêu đề thành «Chat — Muse» nên mọi cửa sổ giống nhau: luôn đặt «TK1 · …» … «TK10 · …» ở đầu để nhìn thanh tiêu đề / thanh tác vụ là biết tài khoản nào.
      const tag=accountTag(index);
      muse.setTitle(`${tag} · Muse`);
      muse.on('page-title-updated',(e,title)=>{e.preventDefault();if(!muse.isDestroyed())muse.setTitle(accountTitle(index,title));});
      browsers.set(index,muse);muse.museStarted=true;
      muse.webContents.setWindowOpenHandler(()=>({action:'deny'}));
      muse.on('closed',()=>{if(flushingQuit || resettingAccounts.has(index))return;museWindowClosed(index);profile.store.flush().catch(()=>{profile.warning='Chưa lưu được phiên đăng nhập.';notify();});});
      muse.webContents.on('did-fail-load',(_e,code,_d,_u,mainFrame)=>{if(PROXY_ERRORS.has(code)){if(mainFrame!==false)muse.proxyFailed=true;proxyCheckSoon();}});
      await muse.loadURL('https://muse.ai/');notify();
    } catch(e) {if(!flushingQuit) throw e;}
  })();
  opening.set(index,task);
  try{await task;}finally{opening.delete(index);}
}

function accountOperationBusy() {
  return testing || queue.active || starting || stopping || merging || packaging || opening.size || externalLaunches.size || Boolean(storyAnalyzer?.busy) || Boolean(wildWriter?.busy) || Boolean(pairWriter?.busy) || Boolean(mapWriter?.busy) || Boolean(lifeWriter?.busy);
}
// Tài khoản Muse đang mở mà rảnh để viết kịch bản bản đồ: tài khoản 1 bận (hàng đợi, phân tích truyện…) thì dùng tài khoản khác (xem account-pick.cjs).
const museLeases = new Map();
// Tài khoản Muse vừa lỗi (không thấy ô chat, chưa đăng nhập, bị chặn): bỏ qua tạm 3 phút để lần viết sau và lần thử lại dùng tài khoản khác.
const badMuseAccounts = new Map(), BAD_ACCOUNT_MS = 10 * 60 * 1000;
// Tài khoản Muse đã vào được chat (viết xong một lượt): lần sau thử nó trước, khỏi nhảy vào cửa sổ chưa đăng nhập. Mới nhất ở cuối.
const goodMuseAccounts = new Set();
// Người dùng bấm X cửa sổ Muse nào thì app không tự mở lại nó để viết nữa (tới khi người dùng mở lại); tài khoản người dùng vừa tự mở thì dùng trước.
const closedMuseAccounts = new Set();
let userMuseAccount = null;
function museWindowClosed(index) { closedMuseAccounts.add(index); if (userMuseAccount === index) userMuseAccount = null; }
// Thứ tự thử tài khoản Muse khi thuê (xem preferredAccounts ở account-pick.cjs): tài khoản đã vào được chat, đã lưu (settings.museGoodAccounts), hoặc đã hoàn tất việc trong hàng đợi.
function preferredMuseAccounts() {
  return preferredAccounts({ good: [...goodMuseAccounts], saved: settings.museGoodAccounts, jobs: queue.jobs, max: MAX_ACCOUNTS });
}
function rememberMuseAccount(index, good) {
  const before = JSON.stringify(settings.museGoodAccounts || null);
  const rest = (Array.isArray(settings.museGoodAccounts) ? settings.museGoodAccounts : []).filter(i => i !== index);
  settings.museGoodAccounts = good ? [index, ...rest].slice(0, MAX_ACCOUNTS) : rest;
  if (JSON.stringify(settings.museGoodAccounts) !== before) save().catch(() => {});
}
function unusableMuseAccounts() {
  const now = Date.now(), out = new Set([...queue.exhaustedAccounts(), ...closedMuseAccounts]);
  for (const [i, t] of badMuseAccounts) { if (t <= now) badMuseAccounts.delete(i); else out.add(i); }
  return out;
}
// Tài khoản chưa mở nhưng đã đăng nhập sẵn (đã lưu cookie phiên): app tự mở thêm cửa sổ Muse cho tài khoản đó khi các tài khoản đang mở đều bận.
function hasSavedLogin(index) {
  if (settings.browserChoice !== 'builtin') return false;
  try { return require('node:fs').existsSync(path.join(app.getPath('userData'), 'account-sessions', `account-${index + 1}.enc`)); } catch { return false; }
}
// Ô «Tạo bằng»: 0 = tự chọn; n = mọi việc (viết, phân tích, tạo cảnh) chỉ dùng TK n.
function onlyAccount() {
  const n = Math.trunc(Number(settings.createAccount) || 0);
  return n >= 1 && n <= MAX_ACCOUNTS ? n : 0;
}
function museLease(pick, owner) {
  museLeases.set(pick, owner); notify();
  let released = false;
  const release = () => { if (released) return; released = true; if (museLeases.get(pick) === owner) museLeases.delete(pick); notify(); };
  // fail(): tài khoản này không dùng được (thiếu ô chat / chưa đăng nhập) → nhả tài khoản và bỏ qua nó một lúc.
  return { index: pick, release, good() { goodMuseAccounts.delete(pick); goodMuseAccounts.add(pick); badMuseAccounts.delete(pick); rememberMuseAccount(pick, true); }, fail() { goodMuseAccounts.delete(pick); badMuseAccounts.set(pick, Date.now() + BAD_ACCOUNT_MS); rememberMuseAccount(pick, false); release(); } };
}
function leaseMuseAccount(owner) {
  if (testing || starting || stopping || externalLaunches.size || resettingAccounts.size || opening.size) return null;
  const only = onlyAccount();   // đã chọn đích danh thì không nhảy sang tài khoản khác
  if (only) return museLeases.has(only - 1) || (queue.active && queue.only === only) ? null : museLease(only - 1, owner);
  // Các việc viết / phân tích đều thuê tài khoản qua museLeases nên tài khoản 1 không còn bị coi là bận chỉ vì có việc đang chạy ở tài khoản khác.
  const taken = takenAccounts({ leases: [...museLeases.keys()], queueActive: queue.active, jobs: queue.jobs, accountCount: settings.accountCount });
  const isOpen = i => { const browser = browsers.get(i); return Boolean(browser && !browser.isDestroyed() && browser.museStarted); };
  const pick = pickAccount({ taken, max: MAX_ACCOUNTS, prefer: orderAccounts({ user: userMuseAccount, preferred: preferredMuseAccounts(), isOpen, max: MAX_ACCOUNTS }), isOpen, canOpen: hasSavedLogin, unusable: unusableMuseAccounts() });
  if (pick < 0) return null;
  return museLease(pick, owner);
}
// Ảnh bìa: dùng cửa sổ Muse đang mở và đã vào được (anh tự mở hay tool đã mở), không mở thêm tài khoản khác.
function leaseOpenMuseAccount(owner) {
  if (testing || starting || stopping || externalLaunches.size || resettingAccounts.size || opening.size) return null;
  const taken = new Set(takenAccounts({ leases: [...museLeases.keys()], queueActive: queue.active, jobs: queue.jobs, accountCount: settings.accountCount }));
  const isOpen = i => { const b = browsers.get(i); return Boolean(b && !b.isDestroyed() && b.museStarted); };
  const only = onlyAccount();
  const order = only ? [only - 1] : [...(userMuseAccount != null ? [userMuseAccount] : []), ...goodMuseAccounts, ...Array.from({ length: MAX_ACCOUNTS }, (_, i) => i)];
  const pick = order.find(i => isOpen(i) && !taken.has(i) && !(badMuseAccounts.get(i) > Date.now()));
  if (pick == null) return null;
  museLeases.set(pick, owner); notify();
  let released = false;
  const release = () => { if (released) return; released = true; if (museLeases.get(pick) === owner) museLeases.delete(pick); notify(); };
  return { index: pick, release, good() { goodMuseAccounts.delete(pick); goodMuseAccounts.add(pick); badMuseAccounts.delete(pick); rememberMuseAccount(pick, true); }, fail() { goodMuseAccounts.delete(pick); badMuseAccounts.set(pick, Date.now() + BAD_ACCOUNT_MS); rememberMuseAccount(pick, false); release(); } };
}
function logoutAccount(index) {
  validLoginAccount(index);
  if(flushingQuit || accountOperationBusy() || resettingAccounts.size) throw Error('Chờ hàng đợi và các thao tác trình duyệt hoàn tất trước khi đăng xuất.');
  goodMuseAccounts.delete(index);rememberMuseAccount(index,false);   // đăng xuất rồi thì không còn là tài khoản «đã dùng được»
  resettingAccounts.add(index);notify();
  const task=(async()=>{
    const browserName=({builtin:'Trình duyệt tích hợp',chrome:'Google Chrome',edge:'Microsoft Edge',custom:'Trình duyệt tùy chọn'})[settings.browserChoice];
    const choice=await dialog.showMessageBox(main,{type:'warning',buttons:settings.language==='vi'?['Hủy','Đăng xuất tài khoản này']:['Cancel','Sign out of this account'],defaultId:0,cancelId:0,message:ui(`Đăng xuất ${browserName} — Tài khoản ${index+1}?`,`Sign out of ${browserName} — Account ${index+1}?`),detail:ui('Chỉ xóa dữ liệu đăng nhập trong hồ sơ riêng của tài khoản này do Muse Studio quản lý. Các tài khoản khác, trình duyệt cá nhân và video đã tải vẫn được giữ nguyên.','Only this app-managed account profile is cleared. Other accounts, personal browsers and saved videos are preserved.')});
    if(choice.response!==1) return snapshot();
    if(flushingQuit || accountOperationBusy()) throw Error('Ứng dụng đang bận. Hãy thử đăng xuất lại sau khi thao tác hiện tại hoàn tất.');
    if(settings.browserChoice!=='builtin') {
      const browser=await ensureExternalBrowser(index);
      if(!browser) throw Error('Không mở được hồ sơ tài khoản để đăng xuất.');
      await browser.clearLogin();
      browsers.delete(index);browserWarnings.delete(index);
    } else {
      const browser=browsers.get(index),profile=profiles.get(index);
      if(browser && !browser.external && !browser.isDestroyed()) browser.destroy();
      const selectedSession=profile?.session || session.fromPartition(`persist:muse-account-${index+1}`);
      if(profile) {
        await profile.ready;
        // dispose detaches cookie observers before its final serialized flush.
        // Even if that flush fails, continue clearing and deleting this backup.
        try {await profile.store.dispose();} catch {}
      }
      const clearResults=await Promise.allSettled([selectedSession.clearStorageData(),selectedSession.clearCache()]);
      try {await selectedSession.cookies.flushStore();} catch {clearResults.push({status:'rejected'});}
      try {selectedSession.flushStorageData();} catch {clearResults.push({status:'rejected'});}
      const backup=path.join(app.getPath('userData'),'account-sessions',`account-${index+1}.enc`);
      const deleteResults=await Promise.allSettled([fs.rm(backup,{force:true}),fs.rm(backup+'.tmp',{force:true})]);
      browsers.delete(index);profiles.delete(index);
      if([...clearResults,...deleteResults].some(result=>result.status==='rejected')) throw Error('Chưa xóa được đầy đủ dữ liệu đăng nhập của tài khoản đã chọn. Vui lòng thử lại.');
    }
    const key=accountProfileKey(index);sessionId(key);settings.accountSessionIds[key]=randomUUID();await save();
    return snapshot();
  })();
  accountResets.set(index,task);
  return task.finally(()=>{accountResets.delete(index);resettingAccounts.delete(index);notify();});
}

async function upload(muse, files, signal) {
  const check=()=>{if(signal?.aborted)throw stoppedError();};
  await Promise.all(files.map(file => fs.access(file)));check();assertMuse(muse);
  if(muse.external) return muse.upload(settings.fileInput,files,{composerSelector:settings.composer,signal});
  const debug=muse.webContents.debugger;
  if(debug.isAttached())throw Error('Đóng DevTools của cửa sổ Muse trước khi tải ảnh.');
  debug.attach('1.3');
  let chooser;const onMessage=(_event,method,params)=>{if(method==='Page.fileChooserOpened')chooser=params;};
  debug.on('message',onMessage);
  try{
    await debug.sendCommand('Page.enable');check();
    await debug.sendCommand('Page.setInterceptFileChooserDialog',{enabled:true});check();
    const deadline=Date.now()+8000;let reset=true;
    while(Date.now()<deadline){
      check();const state=await dom(muse,ensureAttachmentInput,{composerSelector:settings.composer,fileInputSelector:settings.fileInput,reset});reset=false;check();
      if(chooser?.backendNodeId){await debug.sendCommand('DOM.setFileInputFiles',{files,backendNodeId:chooser.backendNodeId});check();return;}
      if(state.ready){
        const {root}=await debug.sendCommand('DOM.getDocument');check();
        const {nodeIds}=await debug.sendCommand('DOM.querySelectorAll',{nodeId:root.nodeId,selector:settings.fileInput});check();
        if(nodeIds.length!==1)throw Error('Không xác định được ô tải ảnh duy nhất trong Muse.');
        await debug.sendCommand('DOM.setFileInputFiles',{files,nodeId:nodeIds[0]});check();return;
      }
      await delay(250);
    }
    throw Error('Chưa mở được ô tải ảnh. Kiểm tra nút + / đính kèm trong Muse; prompt chưa được gửi.');
  }finally{
    try{await debug.sendCommand('Page.setInterceptFileChooserDialog',{enabled:false});}catch{}
    debug.removeListener('message',onMessage);
    if(debug.isAttached())debug.detach();
  }
}

const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
async function clickMuseAt(muse,x,y,button) {
  if(muse.external){await muse[button==='right'?'rightClick':'leftClick'](x,y);return;}
  const contents=muse.webContents;contents.focus?.();
  contents.sendInputEvent({type:'mouseMove',x,y});
  contents.sendInputEvent({type:'mouseDown',x,y,button,clickCount:1});
  contents.sendInputEvent({type:'mouseUp',x,y,button,clickCount:1});
}
function triggerTrackedDownload(muse,id,signal,extra={}) {
  return triggerDownload({id,signal,delay,stopped:stoppedError,abortable,call:arg=>dom(muse,downloadAction,arg),rightClick:(x,y)=>clickMuseAt(muse,x,y,'right'),leftClick:(x,y)=>clickMuseAt(muse,x,y,'left'),...extra});
}
// Thư mục lưu clip: kể chuyện → KeChuyen/<truyện>, dọn nhà → DonNha/<truyện>, còn lại → thư mục lưu chung.
const jobFolder=job=>job.kind==='crew'?crewFolder(job.storyId):job.kind==='story'?storyFolder(settings.output,job.storyId):isChained(job)?chainFolder(job):settings.output;
// Tab Kể chuyện: xóa cảnh / truyện khỏi danh sách thì file của nó trong KeChuyen/<truyện> cũng được chuyển vào THÙNG RÁC (khôi phục được), không để thư mục mồ côi.
// Chỉ đụng tới thư mục nằm TRONG <thư mục lưu>/KeChuyen và file nằm trong thư mục của chính truyện đó; không bao giờ xóa vĩnh viễn.
const inside=(parent,child)=>{const rel=path.relative(parent,child);return Boolean(rel)&&!rel.startsWith('..')&&!path.isAbsolute(rel);};
async function trashStoryFiles({ids=[],files=[]}){
  if(!settings.output||typeof shell.trashItem!=='function')return 0;
  const root=path.join(settings.output,'KeChuyen'),targets=[];
  for(const id of new Set(ids.filter(Boolean))){const folder=storyFolder(settings.output,id);if(inside(root,folder))targets.push(folder);}
  for(const file of files){
    if(typeof file!=='string'||!file)continue;
    const resolved=path.resolve(file);
    if(inside(root,resolved)&&!targets.some(t=>resolved===t||inside(t,resolved)))targets.push(resolved);
  }
  let moved=0;
  for(const target of targets){
    try{await fs.access(target);}catch{continue;}
    try{await shell.trashItem(target);moved++;}
    catch(error){dialog.showErrorBox(ui('Không chuyển được vào Thùng rác','Could not move to the Recycle Bin'),target+'\n'+error.message);}
  }
  return moved;
}
// Mọi tab khác (Video, Ảnh, Dọn nhà, Động vật): xóa tác vụ khỏi danh sách; TÙY CHỌN (người dùng tick) chuyển luôn file đã tự lưu về máy vào THÙNG RÁC.
// Chỉ đụng tới file nằm TRONG <thư mục lưu> (không bao giờ ra ngoài), thư mục chỉ là DonNha/<video>, DongVat/<phim> hoặc BanDo/<video>; không xóa vĩnh viễn;
// bản «Lưu video…» đã chép ra nơi khác, video người dùng tự thêm (manual) và thư mục KeChuyen (tab Kể chuyện có đường riêng) không bị đụng tới.
const savedFilesOf=job=>job.manual?[]:[...new Set([job.output,...(job.outputs||[]),...(job.previousOutputs||[]),job.lastFrame])].filter(f=>typeof f==='string'&&f);
async function trashSaved({files=[],folders=[]}){
  if(!settings.output||typeof shell.trashItem!=='function')return 0;
  const out=path.resolve(settings.output),roots=[path.join(out,'DonNha'),path.join(out,'DongVat'),path.join(out,'BanDo'),path.join(out,'SoSanh')],story=path.join(out,'KeChuyen'),targets=[];
  for(const f of folders){if(typeof f!=='string'||!f)continue;const r=path.resolve(f);if(roots.some(root=>inside(root,r))&&!targets.some(t=>t.path===r))targets.push({path:r,dir:true});}
  for(const f of files){
    if(typeof f!=='string'||!f)continue;
    const r=path.resolve(f);
    if(!inside(out,r)||inside(story,r)||targets.some(t=>t.path===r||(t.dir&&inside(t.path,r))))continue;
    targets.push({path:r,dir:false});
  }
  let moved=0;
  for(const t of targets){
    const info=await fs.stat(t.path).catch(()=>null);
    if(!info||(t.dir?!info.isDirectory():!info.isFile()))continue;
    try{await shell.trashItem(t.path);moved++;}
    catch(error){dialog.showErrorBox(ui('Không chuyển được vào Thùng rác','Could not move to the Recycle Bin'),t.path+'\n'+error.message);}
  }
  return moved;
}
const trashRestoreFolder=async storyId=>(await trashSaved({folders:[restoreFolder(settings.output,storyId)]}))>0;
// Tab «Dọn nhà · Sinh tồn»: ảnh đầu của cảnh kế tiếp là khung cuối THẬT của clip này.
async function saveLastFrame(job,clip){
  const out=path.join(chainFolder(job),'khung-cuoi',String(job.number).padStart(3,'0')+'-cuoi.png');
  return extractLastFrame({ffmpeg:settings.ffmpeg,clip,out});
}
// Giữ đồng nhất: khung ĐẦU của clip phải giống ảnh đã đưa cho Muse (khung cuối clip trước). Nếu Muse bỏ qua ảnh và dựng cảnh / nhà / người khác thì tự tạo lại
// (tối đa DRIFT_TRIES lần để khỏi tốn lượt vô hạn; hết lần thì giữ clip và ghi chú). Không so được (thiếu FFmpeg…) thì không chặn.
const DRIFT_MIN=0.4,DRIFT_TRIES=2;
async function restoreFrameGuard(job,clip){
  const ref=job.lockedInput?.references?.[0]?.path||job.references?.[0]||job.image;
  if(!ref)return;
  let sim;
  try{sim=await frameSimilarity({ffmpeg:settings.ffmpeg||'ffmpeg',clip,image:ref});}catch{return;}
  job.startMatch=Math.round(sim*100)/100;
  if(sim>=DRIFT_MIN){delete job.driftNote;return;}
  if((job.driftTries||0)>=DRIFT_TRIES){job.driftNote=`Khung đầu chỉ giống ảnh đưa vào ${Math.round(sim*100)}%: cảnh này có thể lệch so với cảnh trước.`;return;}
  job.driftTries=(job.driftTries||0)+1;
  await fs.rm(clip,{force:true}).catch(()=>{});
  throw Error(`Cảnh không bắt đầu từ ảnh đã đưa (giống ${Math.round(sim*100)}%): Muse đã dựng cảnh hoặc người khác. Tự tạo lại lần ${job.driftTries}/${DRIFT_TRIES}.`);
}
async function download(muse,job,signal,fingerprint) {
  const outputDir=jobFolder(job);
  const temporary=path.join(outputDir,`.muse-${job.id}-${randomUUID().slice(0,8)}.part`);
  await fs.mkdir(outputDir,{recursive:true});
  let lastNotify=0;
  const options={signal,timeoutMs:60000,trigger:hooks=>triggerTrackedDownload(muse,job.trackerId||job.id,signal,hooks),onProgress:progress=>{
    if(signal.aborted)return;job.downloadProgress=progress;
    if(Date.now()-lastNotify>300){lastNotify=Date.now();notify();}
  }};
  try{
    try{
      if(muse.external)await muse.captureDownload(temporary,options);
      else await captureElectronDownload(muse.webContents,temporary,options);
      await validateVideo(temporary);
    }catch(menuError){
      if(signal.aborted)throw stoppedError();
      if(!fingerprint)throw menuError;
      job.stageMessage='Nút tải chưa lưu được clip · đang đọc video của đúng cảnh';notify();
      const data=await dom(muse,readTrackedClip,{id:job.trackerId||job.id,fingerprint},35000);
      if(signal.aborted)throw stoppedError();
      if(typeof data!=='string'||!data.length||data.length>44739244)throw menuError;
      await fs.rm(temporary,{force:true});
      await fs.writeFile(temporary,Buffer.from(data,'base64'),{flag:'wx'});
    }
    if(signal.aborted)throw stoppedError();
    return await finishVideoFile(job,temporary,outputDir,signal);
  }catch(error){await fs.rm(temporary,{force:true}).catch(()=>{});throw error;}
}
// Đuôi chung của mọi cách tải clip (Muse hoặc Flow): kiểm tra tệp, lưu đúng số thứ tự, kiểm tra khung đầu và lấy khung cuối cho cảnh kế.
async function finishVideoFile(job,temporary,outputDir,signal){
  const format=await validateVideo(temporary);
  if(signal.aborted)throw stoppedError();
  const target=await saveOrderedOutput(temporary,outputDir,job,format.extension);
  job.downloadCompletedAt=new Date().toISOString();
  if(isChained(job)&&job.phase==='clip')await restoreFrameGuard(job,target);
  if(isChained(job)&&job.kind!=='pair')job.lastFrame=await saveLastFrame(job,target);
  return target;
}
const imageDirectory=()=>path.join(settings.output,'Anh');
// Việc «ảnh» của chế độ Mẹo vặt (nằm trong hàng đợi kể chuyện): ảnh lưu cạnh clip của truyện, thư mục «anh».
const isPhoto=job=>job.kind==='image'||job.phase==='image';
const photoDirectory=job=>job.kind==='story'?path.join(storyFolder(settings.output,job.storyId),'anh'):isChained(job)?path.join(chainFolder(job),'anh'):imageDirectory();
async function fetchImageInMain(muse,url,signal){
  // Built-in browser only: the main process reads the picture with the account's own
  // cookies, which also works when the page's CSP blocks fetch() to the image CDN.
  if(muse.external||!/^https:/i.test(url||'')||typeof muse.webContents?.session?.fetch!=='function')return null;
  const controller=new AbortController(),abort=()=>controller.abort();signal?.addEventListener('abort',abort,{once:true});
  const timer=setTimeout(abort,60000);timer.unref?.();
  try{const response=await muse.webContents.session.fetch(url,{signal:controller.signal});if(!response.ok)throw Error('HTTP '+response.status);return Buffer.from(await response.arrayBuffer());}
  finally{clearTimeout(timer);signal?.removeEventListener('abort',abort);}
}
// A picture is saved the way a person does it: right-click it in the chat, then "Tải xuống".
// That gives Muse's own full-size file. The file is checked by its first bytes before it is kept.
async function downloadImageByMenu(muse,job,signal,index,directory) {
  const temporary=path.join(directory,`.muse-${job.id}-${randomUUID().slice(0,8)}.part`);
  const options={signal,timeoutMs:60000,trigger:()=>triggerTrackedDownload(muse,job.trackerId||job.id,signal,{kind:'image',index})};
  try{
    if(muse.external)await muse.captureDownload(temporary,options);
    else await captureElectronDownload(muse.webContents,temporary,options);
    if(signal.aborted)throw stoppedError();
    const {size}=await fs.stat(temporary);
    if(size>62914560)throw Error('Ảnh tải về lớn hơn giới hạn.');
    return await fs.readFile(temporary);
  }finally{await fs.rm(temporary,{force:true}).catch(()=>{});}
}
// Fallback: read the picture as shown in the chat (its own link, else the displayed copy).
async function readShownImage(muse,job,signal,index) {
  const item=await abortable(dom(muse,readTrackedImage,{id:job.trackerId||job.id,index},90000),signal);
  if(item?.changed)throw Error('Ảnh trong phản hồi vừa thay đổi; kiểm tra lại trước khi lưu.');
  let buffer=null;
  if(item?.dataUrl)buffer=decodeDataUrl(item.dataUrl);
  else buffer=await abortable(fetchImageInMain(muse,item?.url,signal),signal).catch(()=>null);
  if(!buffer)throw Error('Không đọc được ảnh từ Muse'+(item?.errors?.length?' ('+item.errors.join('; ')+')':'')+'.');
  return buffer;
}
async function saveImages(muse,job,signal,count) {
  const directory=photoDirectory(job),saved=[];
  await fs.mkdir(directory,{recursive:true});
  for(let index=0;index<count;index++){
    if(signal.aborted)throw stoppedError();
    job.stage='downloading';job.stageMessage=`Đang bấm chuột phải → Tải xuống${count>1?` (ảnh ${index+1}/${count})`:''}`;notify();
    let buffer=null;const notes=[];
    try{
      buffer=await downloadImageByMenu(muse,job,signal,index,directory);
      if(!sniffImage(buffer)){notes.push('tệp tải xuống không phải ảnh');buffer=null;}
    }catch(e){if(signal.aborted||e?.name==='AbortError')throw e;notes.push('menu chuột phải: '+e.message);}
    if(!buffer){
      job.stageMessage='Menu Tải xuống chưa dùng được · đọc ảnh đang hiện trong chat';notify();
      try{buffer=await readShownImage(muse,job,signal,index);}
      catch(e){if(signal.aborted||e?.name==='AbortError')throw e;throw Error(`${e.message} Ảnh chưa được lưu. (${notes.join('; ')})`);}
    }
    saved.push(await saveImageBuffer(buffer,directory,job,{suffix:count>1?'_'+(index+1):''}));
  }
  job.outputs=saved;job.downloadCompletedAt=new Date().toISOString();
  return saved[0];
}
function transientDOM(error){return error?.code==='MUSE_DOM_TIMEOUT'||/Execution context was destroyed|context.*destroyed|Target closed|navigation|not respond|chưa phản hồi/i.test(error?.message||'');}
// ---- Google Flow (Veo 3.1): trình duyệt riêng (Chrome/Edge mở bình thường, tool nối vào bằng cổng gỡ lỗi), người dùng đăng nhập Google một lần.
let flowBrowser=null,flowLaunch=null;
function flowExecutable(){
  const choice=settings.browserChoice==='builtin'?'chrome':settings.browserChoice;
  try{return resolveBrowser({choice,customPath:settings.browserPath});}
  catch(e){
    if(settings.browserChoice==='builtin'){try{return resolveBrowser({choice:'edge'});}catch{}}
    throw Error('Flow cần Google Chrome hoặc Microsoft Edge (trình duyệt Chromium khác như Cốc Cốc thì chọn «Đường dẫn tùy chọn» trong Cài đặt). '+e.message);
  }
}
async function ensureFlowBrowser(){
  if(flowBrowser&&!flowBrowser.isClosed())return flowBrowser;
  if(flowLaunch)return flowLaunch;
  flowLaunch=(async()=>{
    await ensureProxyReady();
    const browser=await startFlowBrowser({executablePath:flowExecutable(),profileDir:path.join(app.getPath('userData'),'flow-profile'),url:settings.flowProjectUrl||FLOW_URL,proxy:proxyKit.playwrightProxy(proxyActive()),onClosed:()=>{flowBrowser=null;notify();}});
    if(flushingQuit){await browser.close();return null;}
    flowBrowser=browser;notify();return browser;
  })();
  try{return await flowLaunch;}finally{flowLaunch=null;notify();}
}
flowDriver.configure({debugDir:path.join(app.getPath('userData'),'flow-debug')});
const flowRunner=createFlowRunner({driver:flowDriver,getPage:async()=>{const browser=await ensureFlowBrowser();if(!browser)throw stoppedError();return browser.page();}});
// Lưu kết quả Flow: video đi qua đúng đuôi xử lý như Muse (kiểm tra, đánh số, khung cuối); ảnh lưu vào thư mục «anh» của truyện.
async function storeFlowOutput(job,capture,signal){
  const photo=isPhoto(job),directory=photo?photoDirectory(job):jobFolder(job);
  await fs.mkdir(directory,{recursive:true});
  const temporary=path.join(directory,`.flow-${job.id}-${randomUUID().slice(0,8)}.part`);
  try{
    await capture(temporary);
    if(signal.aborted)throw stoppedError();
    if(!photo)return await finishVideoFile(job,temporary,directory,signal);
    const buffer=await fs.readFile(temporary);
    if(buffer.length>62914560)throw Error('Ảnh tải về lớn hơn giới hạn.');
    if(!sniffImage(buffer))throw Error('Tệp Flow tải về không phải ảnh.');
    const saved=await saveImageBuffer(buffer,directory,job,{suffix:''});
    job.outputs=[saved];job.downloadCompletedAt=new Date().toISOString();
    return saved;
  }finally{await fs.rm(temporary,{force:true}).catch(()=>{});}
}
async function runFlowJob(job,worker,signal,{recover=false}={}){
  const check=()=>{if(signal.aborted)throw stoppedError();};
  check();
  if(!recover)await abortable(licenseManager.requireLongTerm(),signal);
  if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
  if(!/^https:\/\/flow\.google\.com\/(?:[a-z-]+\/)?project\/[\w-]+/i.test(settings.flowProjectUrl||''))throw Error('Dán đường dẫn dự án Flow (dạng flow.google.com/project/…) vào Cài đặt → Google Flow. Tạo sẵn một dự án trống trong Flow rồi copy đường dẫn trên thanh địa chỉ.');
  job.account=0;job.mayHaveSubmitted=false;
  const stage=(value,message)=>{check();job.stage=value;job.stageMessage=message;notify();};
  const output=await flowRunner.run(job,{signal,stage,save:()=>save(),model:settings.flowModel,aspect:job.aspect,projectUrl:settings.flowProjectUrl,timeoutMinutes:settings.timeoutMinutes,store:capture=>storeFlowOutput(job,capture,signal)});
  return output;
}
// Muse answers a prompt it already made with plain text and never makes a clip. Send the scene again in the same chat with one small
// variation line (twice at most); still refused → the scene fails and avoids this account, so the retry goes to another one.
async function runJob(job,worker,signal,options={}) {
  const {recover=false}=options;
  const vary=()=>{
    job.repeatVariants=(job.repeatVariants||0)+1;
    const text=job.kind==='crew'?crewPrompt(job.storyId,job.number,job.repeatVariants):variantPrompt(job.prompt,job.repeatVariants);
    job.prompt=text;
    if(job.lockedInput)job.lockedInput={...job.lockedInput,prompt:text,promptHash:createHash('sha256').update(text).digest('hex')};
  };
  for(let tries=0;;tries++){
    try{return await runJobOnce(job,worker,signal,options);}
    catch(e){
      if(signal.aborted||!isRepeatError(e?.message))throw e;
      vary();
      if(recover||tries>=2){
        const failedOn=Number(job.account)||0;
        if(failedOn&&settings.accountCount>1)job.avoidAccounts=[...new Set([...(job.avoidAccounts||[]),failedOn])];
        throw Error(REPEAT_MESSAGE+' Tool đã thêm dòng biến thể vào prompt; bấm «Thử lại» để gửi bản mới.');
      }
      job.stage='preparing';job.stageMessage=REPEAT_MESSAGE+' Tool gửi lại bản có thêm một dòng biến thể ('+job.repeatVariants+').';notify();
      try{await save();}catch{}
    }
  }
}
async function runJobOnce(job,worker,signal,{recover=false}={}) {
  if(job.kind==='crew'){
    const allowed=crewPrompt(job.storyId,job.number,job.repeatVariants);
    if(!allowed || job.prompt!==allowed || (job.lockedInput&&job.lockedInput.prompt!==allowed) || job.references?.length || job.provider==='flow')
      throw Error('Cảnh chương trình không còn khớp mẫu Muse an toàn. Hãy tạo chương trình mới.');
  }
  if(job.provider==='flow')return runFlowJob(job,worker,signal,{recover});
  const pinned=recover||Boolean(job.resumeMode);
  const rest=isChained(job)?queue.exhaustedAccounts():[];
  const eligible=a=>!queue.dispatching||!queue.videoBlocked(job,a);   // tài khoản đang nghỉ vì hết hạn mức thì bỏ qua (nếu còn tài khoản khác)
  const pickNext=()=>{
    let fallback;
    for(let tries=0;tries<settings.accountCount;tries++){
      const next=nextAccount++%settings.accountCount;
      if(!eligible(next+1)||rest.includes(next+1))continue;
      if(!(job.avoidAccounts||[]).includes(next+1))return next;
      fallback??=next;
    }
    if(fallback!==undefined)return fallback;
    throw Error('Không còn tài khoản tạo được video.');
  };
  const want=Math.trunc(Number(job.wantAccount)||0);delete job.wantAccount;   // «Thử TK khác» có chọn đích danh tài khoản
  // oneOff: việc lẻ (ảnh bìa) chạy trên tài khoản vừa thuê, kể cả tài khoản ngoài số luồng đang chọn.
  const only=recover||job.oneOff?0:queue.only;   // «Chỉ TK n»: cảnh mới hay gửi lại đều chạy ở TK n; lấy lại video đã gửi thì vẫn ở tài khoản cũ
  const slot=want>=1&&want<=(job.oneOff?MAX_ACCOUNTS:settings.accountCount)?want-1:only?only-1:pinned&&job.account?Number(job.account)-1:settings.dispatchMode==='parallel'?worker:pickNext();
  if(job.oneOff||only||recover)validLoginAccount(slot);else validAccount(slot);
  const muse=browsers.get(slot),check=()=>{if(signal.aborted)throw stoppedError();},step=p=>abortable(p,signal);
  check();job.account=slot+1;assertMuse(muse);muse.pinPage?.(job.id);
  const profileKey=accountProfileKey(slot),currentSession=sessionId(profileKey);
  if(recover&&((job.submissionProfileKey&&job.submissionProfileKey!==profileKey)||(job.submissionSessionId&&job.submissionSessionId!==currentSession)))throw Error('Mở lại đúng trình duyệt và phiên tài khoản đã gửi prompt.');
  if(!recover)await step(isChained(job)?chainGate(licenseManager,job):licenseManager.ensureAllowed());
  if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
  const stage=(value,message)=>{check();job.stage=value;job.stageMessage=message;notify();};
  if(!pinned&&job.kind==='pair'&&job.phase==='clip')job.prompt=pairPlan.refreshSceneAudio(job);
  const input=recover?(job.lockedInput||{prompt:job.prompt,references:[]}):await step(lockInput(job,path.join(app.getPath('userData'),'locked-references')));
  const prompt=input.prompt,references=input.references.map(r=>r.path);
  const receipt=job.submissionReceipt;
  if(!recover){
    if(job.trackerId){void dom(muse,endTracking,{id:job.trackerId}).catch(()=>{});}
    job.trackerId=randomUUID();job.outputs=[];job.echoKey='';job.echoMarker='';job.echoAliases=[];job.acknowledgedAt=null;job.confirmedResponseAt=null;job.submissionReceipt=null;job.submissionProtocol=null;job.resultReadyAt=null;job.downloadStartedAt=null;job.downloadCompletedAt=null;job.late=false;job.mayHaveSubmitted=false;job.submittedAt=null;job.remoteStop=null;
    await step(save());check();
    const wait=(nextDispatchAt.get(slot)||0)-Date.now();if(wait>0){stage('cooldown','Chờ lượt gửi tiếp theo');await step(delay(wait));}
    while(true){
      check();let widget;
      try{widget=await step(dom(muse,browserStop,{composerSelector:settings.composer,selector:settings.stopSelector||'',trackerId:job.trackerId}));}
      catch(e){if(!transientDOM(e))throw e;stage('preparing','Muse đang lag · chờ ô soạn thảo sẵn sàng');await step(delay(2000));continue;}
      if(widget?.state!=='generating')break;
      stage('preparing','Muse còn hoàn tất phản hồi trước · chưa gửi prompt mới');await step(delay(1000));
    }
    const before=references.length?await step(dom(muse,imageSources,null)):[];
    stage('entering','Đang nhập đúng prompt đã khóa vào ô chat');
    const composerDeadline=Date.now()+45000;let draft;
    while(true){
    draft=await step(dom(muse,({selector,prompt})=>{
      const list=[...document.querySelectorAll(selector)].filter(e=>e.getClientRects().length);
      if(!list.length)return{notReady:true};
      if(list.length!==1)throw Error('Không xác định được ô nhập prompt duy nhất.');
      const e=list[0],old=(e.value||e.innerText||'').trim();
      if(old){if(old===prompt.trim())return{reused:true};throw Error('Ô Muse còn bản nháp khác cảnh này. Tool giữ nguyên để tránh gửi nhầm prompt.');}
      e.focus();
      if(e instanceof HTMLTextAreaElement||e instanceof HTMLInputElement)Object.getOwnPropertyDescriptor(e instanceof HTMLTextAreaElement?HTMLTextAreaElement.prototype:HTMLInputElement.prototype,'value').set.call(e,prompt);
      else e.textContent=prompt;
      e.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertText',data:prompt}));return{reused:false};
    },{selector:settings.composer,prompt}));
    if(!draft?.notReady)break;
    if(Date.now()>composerDeadline)throw Error('Chưa thấy ô chat Muse. Đăng nhập trong trình duyệt rồi bấm Tiếp tục.');
    stage('preparing','Chờ ô chat Muse tải xong · đăng nhập nếu cần; chưa gửi cảnh');await step(delay(500));
    }
    if(references.length){
      stage('uploading','Đang kiểm tra ảnh đã khóa trong ô soạn thảo');
      const attached=await step(dom(muse,composerAttachmentSnapshot,{composerSelector:settings.composer}));
      const reuseImages=Boolean(attached?.count);
      if(reuseImages&&(attached.count!==references.length||JSON.stringify(attached.tokens)!==JSON.stringify(job.preparedTokens||[])))throw Error('Ô chat còn ảnh khác hoặc chưa xác minh được ảnh đã khóa. Gỡ ảnh đó trước khi tiếp tục.');
      if(!reuseImages){stage('uploading','Đang đính kèm '+references.length+' ảnh tham chiếu đã khóa');await step(upload(muse,references,signal));}
      const deadline=Date.now()+180000;let stable=0,ready=false;
      while(Date.now()<deadline){
        check();let state;
        try{state=await step(dom(muse,attachmentState,{before:reuseImages?[]:before,count:references.length,selector:settings.attachmentReadySelector,submitSelector:settings.submit,composerSelector:settings.composer}));}
        catch(e){if(!transientDOM(e))throw e;await step(delay(1000));continue;}
        if(state?.ready){
          if(reuseImages&&JSON.stringify(state.tokens)!==JSON.stringify(job.preparedTokens||[]))throw Error('Ảnh trong bản nháp chưa khớp bản đã khóa. Xóa bản nháp này trước khi tiếp tục.');
          if(!stable)stable=Date.now();if(Date.now()-stable>=1000){job.preparedTokens=state.tokens;ready=true;break;}
        }else stable=0;
        await step(delay(350));
      }
      if(!ready)throw Error('Ảnh tham chiếu chưa sẵn sàng; tool chưa gửi prompt.');
    }else job.preparedTokens=[];
    await step(save());
  }
  const trackerId=job.trackerId||job.id;
  let release=false;
  try{
    await step(dom(muse,beginTracking,{id:trackerId,prompt,mediaKind:isPhoto(job)?'image':'video',imageSelector:settings.image||'img',videoSelector:settings.video,messageSelector:settings.messageSelector,recover,echoKey:recover?job.echoKey||receipt?.echoKey:'',echoMarker:recover?job.echoMarker||receipt?.echoMarker:'',echoAliases:recover?[...new Set([...(job.echoAliases||[]),receipt?.echoKey].filter(Boolean))]:[],otherPrompts:recover?[...queue.jobs.filter(j=>j.id!==job.id).map(j=>j.lockedInput?.prompt||j.prompt),'Bắt đầu công việc mới nhé'].filter(Boolean):[]}));
    if(!recover){
      stage('submitting','Đang gửi đúng prompt và ảnh đã khóa');
      job.submissionProfileKey=profileKey;job.submissionSessionId=currentSession;job.submissionProtocol=1;job.mayHaveSubmitted=true;job.submittedAt=null;await step(save());check();
      try{const sent=await step(dom(muse,submitPrompt,{id:trackerId,selector:settings.submit,composerSelector:settings.composer,attachmentTokens:job.preparedTokens}));if(!sent?.clicked)throw Error('Chưa bấm được Gửi. Cảnh chưa gửi; bấm Tiếp tục để gửi lại.');job.submittedAt=new Date().toISOString();await step(save());}
      catch(e){if(signal.aborted)throw e;if(!transientDOM(e)){job.mayHaveSubmitted=false;await step(save());throw e;}stage('confirming','Muse đang lag · chờ xác nhận, không bấm Gửi lần nữa');}
    }
    const warnAt=Date.now()+settings.timeoutMinutes*60000,image=isPhoto(job);
    let warned=false,observedEcho=false,choiceClicks=0,repeatSeen=0,blockedReply='',downloadFailures=0;
    // A picture is saved only after Muse's own "generating" state has ended, so a
    // preview that is replaced by the final render is never stored.
    const stillGenerating=async(force=false)=>{
      if(!image&&!force)return false;
      try{return (await step(dom(muse,browserStop,{composerSelector:settings.composer,selector:settings.stopSelector||'',trackerId})))?.state==='generating';}
      catch(e){if(!transientDOM(e))throw e;return true;}
    };
    stage(recover?'recovering':'confirming',recover?'Kiểm tra bằng chứng cảnh đã gửi trước khi lấy kết quả':'Chưa xác nhận Muse nhận prompt');
    while(true){
      check();let result;
      try{result=await step(dom(muse,pollTracking,{id:trackerId}));}
      catch(e){if(!transientDOM(e))throw e;stage(observedEcho?'waiting':recover?'recovering':'confirming',observedEcho?'Trang Muse đang lag · giữ đúng cảnh đã gửi, chưa có video để tải':'Trang Muse đang lag · chưa xác nhận tin nhắn prompt, chưa có video để tải');await step(delay(2000));continue;}
      if(result.error)throw Error(result.error);
      observedEcho=Boolean(result.echoMatched);
      if(result.echoMatched&&!recover&&!job.submissionReceipt){job.submissionReceipt={version:1,attemptId:trackerId,promptHash:input.promptHash,referenceHashes:input.references.map(r=>r.sha256),echoKey:result.echoKey||'',echoMarker:result.echoMarker||trackerId,observedAt:new Date().toISOString()};await step(save());}

      if(result.echoMatched&&(!job.acknowledgedAt||(result.echoKey&&job.echoKey!==result.echoKey))){job.acknowledgedAt=job.acknowledgedAt||new Date().toISOString();job.echoAliases=result.echoAliases||[];job.echoKey=result.echoKey||'';job.echoMarker=result.echoMarker||trackerId;await step(save());}
      if(result.responseMatched&&!job.confirmedResponseAt){job.confirmedResponseAt=new Date().toISOString();await step(save());}
      job.progress=result.echoMatched&&result.responseMatched&&Number.isFinite(result.progress)?result.progress:null;
      if(!image&&result.echoMatched&&!result.ready&&result.refused==='unavailable'&&result.reply&&
         !job.resultReadyAt&&!(await stillGenerating(true))){
        repeatSeen=0;
        if(blockedReply===result.reply){
          release=true;
          throw Object.assign(Error('TK '+job.account+' chưa hỗ trợ tạo video cho tài khoản hoặc khu vực này.'),{code:'MUSE_VIDEO_UNAVAILABLE'});
        }
        blockedReply=result.reply;
        stage('confirming','Muse báo tài khoản chưa hỗ trợ video · đang kiểm tra lại');
        await step(delay(1500));continue;
      }
      blockedReply='';
      // Muse asks "send the clip again or create a new one?" when the prompt was already made. Nobody answers it by itself, so the clip
      // never comes: answer it (a scene being regenerated wants a new clip; otherwise the clip Muse already made is the result).
      if(!image&&result.choice&&!result.choice.answered&&choiceClicks<3){
        choiceClicks++;const pick=job.previousOutput||job.previousOutputs?.length?'fresh':'resend';
        try{
          const answer=await step(dom(muse,answerChoice,{id:trackerId,pick}));
          if(answer?.answered){stage('waiting','Muse hỏi gửi lại hay tạo clip mới · tool đã chọn «'+(pick==='fresh'?'Tạo clip mới':'Gửi lại clip vừa tạo')+'»');await step(delay(1500));continue;}
        }catch(e){check();}
      }
      // Muse said in plain text that no clip is coming: the prompt is one it already made ('repeat'), or it cannot make the clip from this frame ('blocked').
      // Seen twice in a row (not a half-written reply).
      if(['repeat','blocked'].includes(result.refused)&&!result.ready){if(++repeatSeen>=2)throw Error(result.refused==='repeat'?REPEAT_MESSAGE:FRAME_MESSAGE);}else repeatSeen=0;
      let holding=false;
      if(result.ready&&result.echoMatched&&result.responseMatched&&!(holding=await stillGenerating())){
        job.resultReadyAt=new Date().toISOString();job.downloadStartedAt=new Date().toISOString();
        stage('downloading',image?'Đúng phản hồi của cảnh này · đang lưu ảnh về máy':'Đúng phản hồi của cảnh này · đang lưu video về máy');await step(save());
        try{
          const output=image?await step(saveImages(muse,job,signal,result.count||1)):await step(download(muse,job,signal,result.fingerprint));nextDispatchAt.set(slot,Date.now()+settings.cooldownSeconds*1000);return output;
        }catch(e){
          check();
          if(!image&&['video','story'].includes(job.kind)&&++downloadFailures>=2){
            release=true;
            throw Object.assign(Error('Đã có clip nhưng chưa lưu được. Chọn «Tìm / tải video đã tạo» khi hàng đợi xong. '+e.message),{code:'MUSE_SAVE_ONLY'});
          }
          stage('downloading',(image?'Chưa lưu được ảnh · giữ đúng kết quả và thử lại: ':'Chưa lưu được video · giữ đúng kết quả và thử tải lại: ')+e.message);await step(delay(5000));continue;}
      }
      if(!warned&&Date.now()>warnAt){warned=true;job.late=true;}
      stage(!result.echoMatched?'confirming':'waiting',(job.late?'Muse chậm hơn thời gian dự kiến · vẫn giữ cảnh này; bấm «Dừng cảnh này» hoặc «Tạo lại ngay» nếu không muốn chờ nữa. ':'')+(!result.echoMatched?'Chưa thấy đúng prompt trong chat Muse':!result.responseMatched?'Đã thấy tin nhắn · chờ Muse phản hồi'+(result.hint?' ('+result.hint+')':'')+(result.reply?' · Muse vừa nói: «'+result.reply+'»':''):holding?'Ảnh đã hiện · chờ Muse tạo xong rồi mới lưu':result.stage||(image?'Chờ đúng ảnh của prompt':'Chờ đúng video của prompt'))+(result.choice&&!result.choice.answered?' · Muse đang hỏi gửi lại hay tạo clip mới: hãy bấm một lựa chọn trong cửa sổ Muse':''));
      await step(delay(1500));
    }
  }finally{
    if(!signal.aborted&&(job.downloadCompletedAt||release)){void dom(muse,endTracking,{id:trackerId}).catch(()=>{});muse.releasePage?.(job.id);}
  }
}
async function testBrowsers(){
  if(accountOperationBusy()||resettingAccounts.size)throw Error('Dừng thao tác hiện tại trước khi Test trình duyệt.');
  testing=true;let finishProbe;probeSettled=new Promise(resolve=>{finishProbe=resolve;});startError='';probeController=new AbortController();const signal=probeController.signal;notify();
  try{
    await Promise.all(Array.from({length:settings.accountCount},async(_,index)=>{
      const entry={index,status:'opening',message:'Đang mở Muse',id:randomUUID(),token:randomUUID(),mayHaveSubmitted:false};browserTests.set(index,entry);notify();
      const check=()=>{if(signal.aborted)throw stoppedError();};
      const step=p=>abortable(p,signal);
      try{
        await step(probeMutation(openMuse(index)));check();const muse=browsers.get(index);entry.browser=muse;
        entry.status='checking';entry.message='Đang kiểm tra ô chat';notify();
        const widget=await step(dom(muse,browserStop,{composerSelector:settings.composer,selector:settings.stopSelector||''}));
        if(widget?.state==='generating')throw Error('Muse còn xử lý. Bấm Dừng hoặc chờ phản hồi xong rồi Test lại.');
        const text='Bắt đầu công việc mới nhé';
        const composerDeadline=Date.now()+45000;
        entry.prepared=true;
        while(!await step(probeMutation(dom(muse,prepareBrowserProbe,{id:entry.id,composerSelector:settings.composer,text})))){check();if(Date.now()>composerDeadline)throw Error('Chưa thấy ô chat. Đăng nhập Muse rồi bấm Test tất cả trình duyệt lại.');entry.message='Chờ ô chat · đăng nhập Muse nếu cần';notify();await step(delay(600));}
        entry.status='sending';entry.message='Đang gửi câu bắt đầu';notify();
        entry.mayHaveSubmitted=true;
        const result=await step(probeMutation(dom(muse,submitPrompt,{id:entry.id,selector:settings.submit,composerSelector:settings.composer,attachmentTokens:[]})));
        if(!result?.clicked)throw Error('Chưa bấm được nút Gửi của Muse.');
        entry.status='sent';entry.message='Đã gửi câu bắt đầu';
      }catch(e){entry.status=signal.aborted?'canceled':'failed';entry.message=signal.aborted?'Đã dừng Test':e.message;}
      finally{if(entry.browser){if(signal.aborted&&entry.prepared){await Promise.allSettled([...probeMutations]);await dom(entry.browser,clearBrowserProbeDraft,{composerSelector:settings.composer,text:'Bắt đầu công việc mới nhé'}).catch(()=>{});}void dom(entry.browser,endTracking,{id:entry.id}).catch(()=>{});}notify();}
    }));
  }finally{testing=false;probeController=null;finishProbe();if(!starting&&!queue.active&&!flushingQuit){main?.show();main?.focus();}notify();}
  return snapshot();
}
// Bấm nút Dừng của chính Muse cho một cảnh đã gửi (tối đa ~6,5 giây); kết quả ghi vào job.remoteStop. Dùng cho «Dừng» cả hàng đợi và cho nút «Dừng / Tạo lại» riêng từng cảnh.
async function remoteStopJob(job){
  if(!job.mayHaveSubmitted){job.remoteStop={state:'not-sent'};return;}
  const muse=browsers.get(Number(job.account)-1),args={composerSelector:settings.composer,selector:settings.stopSelector||'',trackerId:job.trackerId||job.id,requestId:(job.stopRequestId=randomUUID())};
  try{
    const end=Date.now()+6500;
    let request=true,clicked=false;
    while(Date.now()<end){
      const observed=await dom(muse,browserStop,{...args,request},2000);job.remoteStop=observed;notify();
      if(['confirmed','ui-stopped','completed','ambiguous','chat-changed'].includes(observed.state))break;
      if(observed.clicked)clicked=true;
      if(observed.state==='unavailable'&&clicked)break;
      request=!clicked;
      await delay(400);
    }

  }catch{job.remoteStop={state:'unavailable',clicked:false};}
  job.stageMessage=['confirmed','ui-stopped'].includes(job.remoteStop.state)?'Đã bấm dừng trong Muse · Tiếp tục sẽ gửi lại cảnh đã khóa':job.remoteStop.state==='completed'?'Video đã có · Tiếp tục sẽ tải về':'Chưa xác nhận dừng trên Muse · Tiếp tục sẽ chờ/lấy kết quả, không gửi trùng';
}
async function stopAll(){
  if(stopping){while(stopping)await delay(50);return snapshot();}
  storyAnalyzer?.cancel();wildWriter?.cancel();wildBuilder?.cancel();toonController?.abort();pairWriter?.cancel();pairController?.abort();
  stopping=true;lastStopAt=Date.now();clearTimeout(quotaTimer);quotaTimer=null;clearTimeout(rebalanceTimer);rebalanceTimer=null;rebalanceEpoch++;runEpoch++;starting=false;probeController?.abort();queue.pause();
  const probes=[...browserTests.values()].filter(t=>testing&&t.mayHaveSubmitted&&t.status!=='ready').map(t=>({id:t.id,trackerId:t.id,account:t.index+1,mayHaveSubmitted:true}));
  const jobs=[...queue.jobs.filter(j=>!probes.some(t=>t.account===j.account)&&(j.status==='running'||(['failed','interrupted'].includes(j.status)&&!j.saveOnly&&j.mayHaveSubmitted&&!['confirmed','ui-stopped'].includes(j.remoteStop?.state)))),...probes];notify();
  const requests=jobs.map(remoteStopJob);
  try{await queue.stop();await Promise.allSettled(requests);for(const job of jobs){job.error='';job.stageMessage=job.provider==='flow'?(job.flowCard?'Đã dừng · cảnh đã gửi vào Flow được giữ, Tiếp tục sẽ nối lại và tải về, không gửi trùng':'Đã dừng · cảnh chưa gửi vào Flow'):['confirmed','ui-stopped'].includes(job.remoteStop?.state)?'Đã dừng trong Muse · Tiếp tục sẽ gửi lại cảnh đã khóa':job.remoteStop?.state==='completed'?'Clip đã có · Tiếp tục sẽ tải về':'Chưa xác nhận dừng trên Muse · Tiếp tục sẽ chờ đúng kết quả, không gửi trùng';}await save();}
  finally{stopping=false;notify();}
  return snapshot();
}

async function mergeProject() {
  if (queue.active || starting || merging || packaging) throw Error('Chờ xử lý hiện tại hoàn tất trước khi nối.');
  if (!settings.output) throw Error('Chọn thư mục lưu video trước.');
  merging = true; mergeProgress = 'Chuẩn bị nối video…'; mergeError = ''; notify();
  try {
    mergedOutput = await mergeVideos(JSON.parse(JSON.stringify(queue.jobs.filter(j=>j.kind==='video'))), { output: settings.output, ffmpeg: settings.ffmpeg, onProgress: text => { mergeProgress=text;notify(); } });
    mergeProgress = 'Video tổng đã hoàn tất';
  } catch(e) { mergeError=e.message;mergeProgress='Nối video chưa hoàn tất'; }
  finally { merging=false;await save();notify(); }
}
const FONT_EXT=new Set(['.ttf','.otf','.woff','.woff2']),FONT_MAX=25*1024*1024;
const fontDirectory=()=>path.join(app.getPath('userData'),'subtitle-fonts');
const fontSignature=buffer=>{const tag=buffer.subarray(0,4).toString('latin1');return tag==='OTTO'||tag==='true'||tag==='wOFF'||tag==='wOF2'||tag==='ttcf'||(buffer[0]===0&&buffer[1]===1&&buffer[2]===0&&buffer[3]===0);};
const fontFamily=file=>path.parse(file).name.replace(/[\u0000-\u001f"\\]/g,'').trim().slice(0,60)||'Phong-cua-ban';
async function listUserFonts(){
  let names=[];try{names=await fs.readdir(fontDirectory());}catch{return [];}
  const out=[];
  for(const name of names.filter(n=>FONT_EXT.has(path.extname(n).toLowerCase())).sort()){
    try{const file=path.join(fontDirectory(),name),stat=await fs.stat(file);if(!stat.isFile()||stat.size>FONT_MAX)continue;const bytes=await fs.readFile(file);if(fontSignature(bytes))out.push({family:fontFamily(name),bytes});}catch{}
  }
  return out;
}
async function addUserFont(source){
  const extension=path.extname(source).toLowerCase();
  if(!FONT_EXT.has(extension))throw Error('Chỉ nhận file phông .ttf, .otf, .woff hoặc .woff2.');
  const stat=await fs.stat(source);
  if(!stat.isFile()||stat.size<1000||stat.size>FONT_MAX)throw Error('File phông phải nhỏ hơn 25 MB.');
  const bytes=await fs.readFile(source);
  if(!fontSignature(bytes))throw Error('File này không phải phông chữ hợp lệ.');
  await fs.mkdir(fontDirectory(),{recursive:true});
  const family=fontFamily(source);
  await fs.writeFile(path.join(fontDirectory(),family+extension),bytes);
  return {family,bytes};
}
// ---- Tab «Dọn nhà · Sinh tồn»: dựng các clip đã xong thành một video, tự động khi hàng đợi xong (không cần bấm gì).
let restoreState={busy:false,progress:'',error:'',storyId:''};
const restoreClips=storyId=>queue.jobs.filter(j=>j.kind==='restore'&&j.phase==='clip'&&j.storyId===storyId).sort((a,b)=>(a.number||0)-(b.number||0));
const restoreDone=clips=>clips.length>0&&clips.every(j=>j.status==='completed'&&j.output);
// Các cảnh thật sự vào video (đã bỏ cảnh người dùng loại) và chữ ký của chúng, để biết video đã dựng có còn đúng không.
const restorePlanOf=(storyId,meta)=>planAssembly({clips:restoreClips(storyId),excluded:meta?.excluded,seams:meta?.seams});
const restoreSigOf=(storyId,meta)=>{try{return restorePlanOf(storyId,meta).used.map(j=>j.output).join('|');}catch{return '';}};
function pruneRestoreStories(){
  const ids=new Set(queue.jobs.filter(j=>j.kind==='restore').map(j=>j.storyId));
  const all=settings.restoreStories||(settings.restoreStories={});
  for(const id of Object.keys(all))if(!ids.has(id))delete all[id];
}
async function freeRestoreId(base){
  const root=String(base||'').replace(/[^\w-]/g,'').slice(0,40).replace(/^-+|-+$/g,'')||'DonNha';
  const used=new Set(queue.jobs.map(j=>j.storyId).filter(Boolean));
  for(let n=1;n<=999;n++){
    const id=n===1?root:`${root}-${n}`;
    if(used.has(id))continue;
    try{await fs.access(restoreFolder(settings.output,id));continue;}catch{}
    return id;
  }
  return `${root}-${Date.now().toString(36)}`;
}
// Tab Kể chuyện: nhớ MỖI truyện đã xuất MP4 (file video, phụ đề) để danh sách «Truyện đã tạo» vẫn hiện truyện đã xong dù hàng đợi đã dọn; xóa truyện thì bỏ bản ghi.
async function rememberStoryRun(name){
  const st=storyService.status();
  if(!st.output||!st.storyId)return;
  (settings.storyRuns||(settings.storyRuns={}))[st.storyId]={output:st.output,srt:st.srt||'',name:name||'',builtAt:Date.now()};
  await save();notify();
}
// Bản ghi mà truyện không còn trong hàng đợi và file video đã mất (người dùng tự xóa) thì bỏ để danh sách không treo bóng ma.
async function pruneStoryRuns(){
  const all=settings.storyRuns;if(!all)return;
  const ids=new Set(queue.jobs.filter(j=>j.kind==='story').map(j=>j.storyId));let changed=false;
  for(const [id,meta] of Object.entries(all)){
    if(ids.has(id))continue;
    const ok=meta?.output&&await fs.stat(meta.output).then(x=>x.isFile(),()=>false);
    if(!ok){delete all[id];changed=true;}
  }
  if(changed){await save();notify();}
}
// Dựng video chỉ cần FFmpeg: đóng hết cửa sổ / tab trình duyệt (Muse, Chrome/Edge do tool mở, Flow) để nhường RAM. Chạy tiếp thì tool tự mở lại.
async function closeAllBrowsers(){
  await Promise.allSettled([...opening.values(),...externalLaunches.values(),flowLaunch].filter(Boolean));
  const closing=[];
  for(const [index,browser] of [...browsers.entries()]){
    if(!browser)continue;
    try{if(!browser.isDestroyed()){const r=browser.close();if(r&&typeof r.then==='function')closing.push(r.catch(()=>{}));}}catch{}
    browsers.delete(index);
  }
  if(flowBrowser&&!flowBrowser.isClosed()){closing.push(flowBrowser.close().catch(()=>{}));}
  await Promise.allSettled(closing);
  flowBrowser=null;notify();
}
async function buildRestoreStory(storyId){
  const meta=settings.restoreStories?.[storyId];
  if(!meta)throw Error('Không thấy thông tin video này.');
  const clips=restoreClips(storyId);
  if(!restoreDone(clips))throw Error('Chỉ dựng video khi mọi cảnh đã xong.');
  restoreState={busy:true,progress:'Đang đóng trình duyệt để nhường RAM…',error:'',storyId};notify();
  try{
    await licenseManager.requireLongTerm();
    await closeAllBrowsers().catch(()=>{});
    restoreState.progress='Chuẩn bị dựng video…';notify();
    const plan=restorePlanOf(storyId,meta);
    const file=await assembleRestore({clips:plan.used.map(j=>j.output),dir:restoreFolder(settings.output,storyId),name:meta.name||storyId,ffmpeg:settings.ffmpeg,aspect:meta.aspect,music:meta.music,seams:plan.seams,onProgress:t=>{restoreState.progress=t;notify();}});
    Object.assign(meta,{output:file,builtAt:Date.now(),clipSig:plan.used.map(j=>j.output).join('|'),builtCount:plan.used.length});
    restoreState={busy:false,progress:'Video đã dựng xong',error:'',storyId};
  }catch(e){restoreState={busy:false,progress:'',error:e.message,storyId};}
  finally{await save();notify();}
}
// Truyện tạo lúc ít tài khoản (hoặc 1 chuỗi) chỉ có vài cảnh chạy được cùng lúc. Trước khi chạy / tiếp tục: chia lại phần CHƯA LÀM thành đủ số đoạn bằng số ô đang bật.
async function resegmentRestore(want){
  if(!(want>1))return 0;
  const stories=new Map();
  for(const job of queue.jobs)if(job.kind==='restore'&&job.storyId){if(!stories.has(job.storyId))stories.set(job.storyId,[]);stories.get(job.storyId).push(job);}
  let added=0;
  for(const [storyId,list] of stories){
    if(Number(settings.restoreStories?.[storyId]?.parallel)>0)continue;   // người dùng đã tự chọn số đoạn: giữ nguyên
    let plan=null;
    try{plan=restorePlan.resegment(list,want);}catch{plan=null;}
    if(!plan)continue;
    const targets=plan.changes.map(ch=>({ch,job:queue.jobs.find(j=>j.id===ch.id)}));
    if(targets.some(({job})=>!job||job.status!=='pending'||job.resumeMode))continue;
    for(const {ch,job} of targets){job.needs=ch.needs;job.refList=ch.refList;job.prompt=ch.prompt;}
    const meta=settings.restoreStories?.[storyId];
    if(meta)meta.seams=plan.seams.map(Number).filter(n=>Number.isInteger(n)&&n>0&&n<1000).slice(0,20);
    await queue.add(plan.images);
    added+=plan.images.length;
  }
  if(added)await save();
  return added;
}
// Sau khi hàng đợi chạy xong: truyện nào đủ cảnh và chưa dựng đúng bản clip này thì dựng.
async function buildRestoreStories({auto=false}={}){
  if(restoreState.busy||merging||packaging)return;
  for(const [storyId,meta] of Object.entries(settings.restoreStories||{})){
    const clips=restoreClips(storyId);
    if(!restoreDone(clips))continue;
    if(auto&&(!meta.auto||meta.clipSig===restoreSigOf(storyId,meta)))continue;
    await buildRestoreStory(storyId);
  }
}
// Video dài chạy nhiều giờ: một cảnh lỗi (mạng, Muse báo bận…) không được làm đứng cả chuỗi. Cảnh lỗi tự thử lại tối đa 3 lần, mỗi lần chờ 90 giây.
// Không thử lại lỗi giấy phép / thiếu FFmpeg (thử lại cũng vô ích), và không đụng việc người dùng đã bấm Dừng (cảnh «bị gián đoạn», không phải «lỗi»).
const RESTORE_RETRIES=3,RESTORE_RETRY_WAIT=90000;
let restoreRetrying=false,lastStopAt=0;
// Mọi tài khoản đều hết hạn mức: hàng đợi tạm dừng; hẹn giờ tự chạy lại khi tài khoản đầu tiên hết nghỉ (không cần ai bấm). Bấm Dừng thì hủy hẹn.
let quotaTimer=null,rebalanceTimer=null,rebalancing=false,rebalanceEpoch=0;
function restoreQuotaResume(kind='restore'){
  if(quotaTimer||flushingQuit||!queue.paused||!queue.allExhausted())return;
  if(!queue.jobs.some(j=>j.kind===kind&&j.status==='pending'))return;
  const wait=Math.max(5000,queue.nextExhaustedAt()-Date.now()+5000),t0=Date.now();
  quotaTimer=setTimeout(async()=>{
    quotaTimer=null;
    if(flushingQuit||lastStopAt>=t0||queue.active||starting)return;
    try{await handlers.start({kind,auto:true});}catch{/* lần dừng kế tiếp sẽ hẹn lại */}
  },wait);
  notify();
}
async function restoreAutoRetry({retry,start,kind='restore'}){
  const planFor=kind==='wild'?wildPlan:kind==='pair'?pairPlan:restorePlan;
  if(restoreRetrying||stopping||flushingQuit||queue.active||starting||merging||packaging)return;
  const job=queue.jobs.find(j=>j.kind===kind&&j.status==='failed'&&(j.autoRetries||0)<RESTORE_RETRIES&&!/gói Năm|Vĩnh viễn|FFmpeg|ffprobe|key/i.test(j.error||''));
  if(!job||lastStopAt>=(Date.parse(job.finishedAt||'')||0))return;       // người dùng đã bấm Dừng sau khi cảnh lỗi: để yên
  restoreRetrying=true;
  try{
    job.autoRetries=(job.autoRetries||0)+1;
    const why=job.error,t0=Date.now();
    // Muse chặn vì nội dung (người nổi tiếng, nhân vật, chính sách…): gửi lại y nguyên vẫn bị chặn, nên đổi sang prompt an toàn hơn (người nhỏ / sau lưng, rồi bỏ hẳn người).
    const blocked=planFor.isPolicyError(why);
    if(blocked&&kind==='restore'&&/^PERSONAL PORTRAIT:/m.test(job.prompt)){job.autoRetries=RESTORE_RETRIES;job.stageMessage='Muse không nhận ảnh mặt cho cảnh này. Tool không tự thay khuôn mặt hoặc gửi lại.';await save();notify();return;}
    if(blocked)await queue.editPrompt(job.id,planFor.safeRetryPrompt(job.prompt,job.autoRetries,{image:job.phase==='image'})).catch(()=>{});
    job.stageMessage=blocked
      ?`Muse chặn cảnh này vì nội dung: tự đổi prompt an toàn hơn và thử lại lần ${job.autoRetries}/${RESTORE_RETRIES} sau ${RESTORE_RETRY_WAIT/1000} giây · ${why}`
      :`Cảnh lỗi: tự thử lại lần ${job.autoRetries}/${RESTORE_RETRIES} sau ${RESTORE_RETRY_WAIT/1000} giây · ${why}`;notify();
    await delay(RESTORE_RETRY_WAIT);
    if(stopping||flushingQuit||queue.active||starting||job.status!=='failed'||lastStopAt>=t0)return;
    const failedOn=Number(job.account)||0;   // thử lại ở tài khoản khác nếu có
    if(failedOn&&settings.accountCount>1)job.avoidAccounts=[...new Set([...(job.avoidAccounts||[]),failedOn])];
    await retry(job.id);
    await start();
  }catch(e){job.stageMessage='Tự thử lại không được: '+e.message;}
  finally{restoreRetrying=false;notify();}
}
// ---- Tab «Bản đồ lịch sử»: gõ chủ đề → Muse soạn kịch bản tiếng Anh (xem và sửa được) → cửa sổ ẩn vẽ bản đồ động → giọng đọc + nhạc → MP4.
// Chạy ở tiến trình chính; kịch bản lưu nháp sau mỗi lượt để «Viết tiếp» khi Muse lỗi giữa chừng.
let mapState={busy:false,phase:'',progress:'',error:'',runId:''};
let mapBuildAbort=null;   // dừng giữa lúc nhờ Muse vẽ nhân vật chibi (trước khi dựng khung hình)
let mapGeoObject=null,mapDraftChain=Promise.resolve();
const mapRuns=()=>settings.mapRuns||(settings.mapRuns={});
const mapDraftFile=id=>path.join(mapFolder(settings.output,id),'ban-nhap.json');
const mapScriptFile=id=>path.join(mapFolder(settings.output,id),'kich-ban.json');
async function readJsonFile(file){try{return JSON.parse(await fs.readFile(file,'utf8'));}catch{return null;}}
function saveMapDraft(id,draft){
  const file=mapDraftFile(id);
  mapDraftChain=mapDraftChain.then(async()=>{await fs.mkdir(path.dirname(file),{recursive:true});await atomic(file,draft);}).catch(()=>{});
  return mapDraftChain;
}
// Giọng đọc theo ngôn ngữ video (en/de/fr/ru): giữ giọng người dùng chọn nếu đúng ngôn ngữ, không thì lấy giọng mặc định của ngôn ngữ đó.
function pickMapVoice(wanted,language){
  const L=mapPlan.langOf(language);
  const info=voiceService?.status()||{};
  if(!info.ready?.edge)throw Error('Chưa cài giọng Microsoft (miễn phí). Bấm «Cài giọng miễn phí» ở mục Giọng thuyết minh, đợi cài xong rồi làm video.');
  const list=(info.edgeVoices||[]).filter(v=>v.lang===L.id||v.lang==='*');
  if(!list.length)throw Error(`Chưa có giọng ${L.vi} trong danh sách giọng. Bấm «Cài lại giọng miễn phí» rồi thử lại.`);
  const id=String(wanted||'');
  return (list.find(v=>v.id===id)||list.find(v=>v.id===L.voice)||list.find(v=>v.id.startsWith(L.voice.slice(0,5)))||list[0]).id;
}
const mapMusicOf=value=>{const f=String(value||'');if(!f)return '';if(!/\.(mp3|wav|m4a|aac|ogg|flac)$/i.test(f))throw Error('Nhạc nền phải là mp3, wav, m4a, aac, ogg hoặc flac.');return f;};
async function ensureMapGeo(){return mapGeoObject||(mapGeoObject=await mapService.geo());}
async function mapChecks(){
  if(merging||packaging)throw Error('Chờ xử lý đầu ra xong trước khi làm video bản đồ.');
  if(mapState.busy||mapWriter?.busy||mapService?.busy||lifeFeature?.busy)throw Error('Đang làm video bản đồ hoặc video truyện, chờ xong hoặc bấm Dừng.');
  await licenseManager.requireLongTerm();
  if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
  await checkTools(settings.ffmpeg).catch(()=>{throw Error('Tab «Bản đồ lịch sử» cần FFmpeg để dựng video. Chọn file ffmpeg (cùng thư mục với ffprobe) ở «Kết nối & cài đặt».');});
}
// Muse viết 10 tiêu đề YouTube (kèm nghĩa tiếng Việt, tiêu đề hút nhấp nhất và chính xác nhất) từ kịch bản đã lưu. Lưu ở meta.titleList (không nằm trong meta.publish vì «Dựng lại» làm mới publish).
async function runMapTitles(runId){
  const meta=mapRuns()[runId];
  if(!meta)throw Error('Không thấy video này.');
  const raw=await readJsonFile(mapScriptFile(runId));
  if(!raw)throw Error('Chưa có kịch bản của video này.');
  const {script}=mapPlan.normalizeScript(raw,await ensureMapGeo());
  const out=await mapWriter.titles({script});
  meta.titleList={titles:out.titles,best:out.best,safe:out.safe,reason:out.reason,at:Date.now()};
  await save();notify();
  return meta.titleList;
}
// Dựng video từ kịch bản đã lưu (kich-ban.json): giọng đọc → vẽ khung → ghép tiếng + nhạc.
// Nhân vật chibi cho video bản đồ: mỗi thế lực chính (tối đa 3) một ảnh Muse vẽ trên nền đen, lưu ở chibi-N.png trong thư mục video và dùng lại cho các lần dựng sau.
// Trả { urls: {tên thế lực → data URL}, notes: [lý do ảnh nào chưa có] }. Hàng đợi Muse đang bận hoặc Muse không vẽ được thì bỏ qua ảnh đó (video vẫn dựng, chỉ thiếu nhân vật).
async function mapChibis(id,raw,signal,progress=()=>{}){
  const dir=mapFolder(settings.output,id),meta=mapRuns()[id]||{},have=meta.chibis||(meta.chibis={}),urls={},notes=[];
  const dataUrl=async f=>{const b=await fs.readFile(f);return 'data:'+(/\.jpe?g$/i.test(f)?'image/jpeg':'image/png')+';base64,'+b.toString('base64');};
  const good=f=>f?fs.stat(f).then(x=>x.isFile()&&x.size>2000,()=>false):Promise.resolve(false);
  const figure=mapPlan.figureOf({figure:raw.figure,title:raw.title,subtitle:raw.subtitle,country:raw.country,topic:meta.topic||meta.name,eras:raw.eras});
  const cast=mapPlan.chibiCast({...raw,figure},3);
  for(let i=0;i<cast.length;i++){
    if(signal?.aborted)throw Object.assign(Error('Đã dừng.'),{name:'AbortError'});
    const c=cast[i];
    const prompt=mapPlan.chibiPrompt(c),fingerprint=artFingerprint(prompt),cached=matchingArtFile(have[c.realm],fingerprint);
    if(await good(cached)){urls[c.realm]=await dataUrl(cached);continue;}
    if(queue.active||starting){notes.push('Hàng đợi Muse đang chạy nên chưa vẽ nhân vật chibi «'+c.realm+'».');continue;}
    progress(`Muse đang vẽ nhân vật chibi ${i+1}/${cast.length}: ${c.realm} (khoảng 1–3 phút mỗi nhân vật)…`);
    let job=null;
    try{
      await queue.add([{kind:'image',prompt,references:[],image:''}]);
      job=[...queue.jobs].reverse().find(j=>j.kind==='image'&&j.prompt===prompt);
      if(!job)throw Error('Không thêm được việc vẽ nhân vật vào hàng đợi.');
      try{await handlers.start({kind:'image'});}catch(e){await queue.remove(job.id).catch(()=>{});job=null;throw e;}
      const t0=Date.now();let cur=job;
      while(Date.now()-t0<8*60*1000&&!signal?.aborted){
        await new Promise(r=>setTimeout(r,2000));
        cur=queue.jobs.find(j=>j.id===job.id);
        if(!cur||['failed','interrupted'].includes(cur.status))break;
        if(cur.status==='completed'&&cur.output)break;
      }
      if(signal?.aborted){if(cur&&cur.status!=='running')await queue.remove(job.id).catch(()=>{});throw Object.assign(Error('Đã dừng.'),{name:'AbortError'});}
      const out=cur&&cur.status==='completed'?cur.output:'';
      if(!await good(out)){
        if(cur&&cur.status!=='running')await queue.remove(job.id).catch(()=>{});
        throw Error('Muse chưa vẽ được nhân vật «'+c.realm+'»'+(cur&&cur.error?': '+String(cur.error).slice(0,100):'')+'.');
      }
      await fs.mkdir(dir,{recursive:true});
      const dest=path.join(dir,`chibi-${fingerprint}`+(path.extname(out).toLowerCase()||'.png'));
      await fs.copyFile(out,dest);
      await queue.remove(job.id).catch(()=>{});
      have[c.realm]={file:dest,fingerprint};await save();
      urls[c.realm]=await dataUrl(dest);
    }catch(e){
      if(e.name==='AbortError')throw e;
      notes.push(String(e.message||e).slice(0,160));
    }
  }
  return {urls,notes};
}
// Ảnh thật chèn vào khung «cắt cảnh» (kiểu Hoạt hình sáng): Muse vẽ tối đa 4 ảnh chân thực cho các giai đoạn quan trọng; lưu ở anh-that-N.png trong thư mục video, dùng lại khi dựng lại.
// Trả { urls: {số thứ tự giai đoạn → data URL}, notes: [lý do ảnh nào chưa có] }. Hàng đợi bận / Muse không vẽ được thì bỏ qua ảnh đó: video vẫn dựng, giai đoạn đó dùng cảnh vẽ tay.
async function mapPhotos(id,raw,signal,progress=()=>{}){
  const dir=mapFolder(settings.output,id),meta=mapRuns()[id]||{},have=meta.photoFiles||(meta.photoFiles={}),urls={},notes=[];
  const dataUrl=async f=>{const b=await fs.readFile(f);return 'data:'+(/\.jpe?g$/i.test(f)?'image/jpeg':/\.webp$/i.test(f)?'image/webp':'image/png')+';base64,'+b.toString('base64');};
  const good=f=>f?fs.stat(f).then(x=>x.isFile()&&x.size>2000,()=>false):Promise.resolve(false);
  let script=raw;
  try{script=mapPlan.normalizeScript(raw,await ensureMapGeo()).script;}catch{/* dùng kịch bản thô */}
  if(script.theme&&script.theme!=='cartoon'){notes.push('Ảnh thật chỉ dùng được với kiểu «Hoạt hình sáng» nên bỏ qua.');return {urls,notes};}
  const cast=mapPlan.photoCast(script,4),aspect=meta.aspect==='9:16'?'9:16':'16:9';
  for(let i=0;i<cast.length;i++){
    if(signal?.aborted)throw Object.assign(Error('Đã dừng.'),{name:'AbortError'});
    const c=cast[i],key=String(c.era),prompt=mapPlan.photoPrompt(c,{aspect}),fingerprint=artFingerprint(prompt),cached=matchingArtFile(have[key],fingerprint);
    if(await good(cached)){urls[key]=await dataUrl(cached);continue;}
    if(queue.active||starting){notes.push('Hàng đợi Muse đang chạy nên chưa vẽ ảnh thật cho giai đoạn «'+c.title+'».');continue;}
    progress(`Muse đang vẽ ảnh thật ${i+1}/${cast.length}: ${c.title} (khoảng 1–3 phút mỗi ảnh)…`);
    let job=null;
    try{
      await queue.add([{kind:'image',prompt,references:[],image:''}]);
      job=[...queue.jobs].reverse().find(j=>j.kind==='image'&&j.prompt===prompt);
      if(!job)throw Error('Không thêm được việc vẽ ảnh vào hàng đợi.');
      try{await handlers.start({kind:'image'});}catch(e){await queue.remove(job.id).catch(()=>{});job=null;throw e;}
      const t0=Date.now();let cur=job;
      while(Date.now()-t0<8*60*1000&&!signal?.aborted){
        await new Promise(r=>setTimeout(r,2000));
        cur=queue.jobs.find(j=>j.id===job.id);
        if(!cur||['failed','interrupted'].includes(cur.status))break;
        if(cur.status==='completed'&&cur.output)break;
      }
      if(signal?.aborted){if(cur&&cur.status!=='running')await queue.remove(job.id).catch(()=>{});throw Object.assign(Error('Đã dừng.'),{name:'AbortError'});}
      const out=cur&&cur.status==='completed'?cur.output:'';
      if(!await good(out)){
        if(cur&&cur.status!=='running')await queue.remove(job.id).catch(()=>{});
        throw Error('Muse chưa vẽ được ảnh cho giai đoạn «'+c.title+'»'+(cur&&cur.error?': '+String(cur.error).slice(0,100):'')+'.');
      }
      await fs.mkdir(dir,{recursive:true});
      const dest=path.join(dir,`anh-that-${fingerprint}`+(path.extname(out).toLowerCase()||'.png'));
      await fs.copyFile(out,dest);
      await queue.remove(job.id).catch(()=>{});
      have[key]={file:dest,fingerprint};await save();
      urls[key]=await dataUrl(dest);
    }catch(e){
      if(e.name==='AbortError')throw e;
      notes.push(String(e.message||e).slice(0,160));
    }
  }
  return {urls,notes};
}
async function runMapBuild(runId){
  const meta=mapRuns()[runId];
  if(!meta)return;
  mapState={busy:true,phase:'build',progress:'Đang chuẩn bị dựng video…',error:'',runId};meta.status='building';meta.error='';await save();notify();
  try{
    const script=await readJsonFile(mapScriptFile(runId));
    if(!script)throw Error('Chưa có kịch bản để dựng.');
    // Nhân vật chibi (tùy chọn): Muse vẽ mỗi thế lực chính một ảnh trước khi dựng; ảnh nào lỗi / hàng đợi bận thì bỏ qua và vẫn dựng bình thường.
    let chibis=null;
    mapBuildAbort=new AbortController();
    if(meta.chibi){
      const made=await mapChibis(runId,script,mapBuildAbort.signal,text=>{mapState={...mapState,progress:text};notify();});
      chibis=Object.keys(made.urls).length?made.urls:null;
      meta.chibiNote=made.notes.join(' ');await save();
    }else meta.chibiNote='';
    // Ảnh thật (tùy chọn): cùng cách với chibi, lỗi thì bỏ qua và dựng bằng cảnh vẽ tay.
    let photos=null;
    if(meta.photos){
      const made=await mapPhotos(runId,script,mapBuildAbort.signal,text=>{mapState={...mapState,progress:text};notify();});
      photos=Object.keys(made.urls).length?made.urls:null;
      meta.photoNote=made.notes.join(' ');await save();
    }else meta.photoNote='';
    const result=await mapService.make({runId,chibis,photos,dir:mapFolder(settings.output,runId),name:meta.name,config:{voice:meta.voice,tempo:meta.tempo,music:meta.music,musicVolume:meta.musicVolume,workers:meta.workers,aspect:meta.aspect},script});
    Object.assign(meta,{status:'done',output:result.output,seconds:Math.round(result.seconds),eras:result.eras,builtAt:Date.now(),error:'',publish:result.publish||null,publishFile:result.publishFile||''});
    mapState={busy:false,phase:'done',progress:'Video bản đồ đã dựng xong',error:'',runId};
  }catch(e){
    const stopped=e.name==='AbortError';
    meta.status=meta.output&&await fs.stat(meta.output).then(x=>x.isFile(),()=>false)?'done':'script';
    meta.error=stopped?'':e.message;
    mapState={busy:false,phase:'',progress:'',error:stopped?'Đã dừng dựng video. Kịch bản vẫn còn, bấm «Dựng video» để làm lại.':e.message,runId};
  }finally{mapBuildAbort=null;await save();notify();}
}
// Muse soạn kịch bản; auto=true thì dựng luôn video khi soạn xong.
async function runMapWrite(runId,{auto}){
  const meta=mapRuns()[runId];
  if(!meta)return;
  mapState={busy:true,phase:'write',progress:'Muse đang soạn kịch bản…',error:'',runId};meta.status='writing';meta.error='';await save();notify();
  let written=false;
  try{
    mapGeoObject=await ensureMapGeo();
    const draft=await readJsonFile(mapDraftFile(runId));
    const avoid=Object.entries(mapRuns()).filter(([id,r])=>id!==runId&&r&&(r.topic||r.title)).map(([,r])=>r.topic||r.title);
    const titles=Object.entries(mapRuns()).filter(([id,r])=>id!==runId&&r&&(r.publish?.title||r.title)).map(([,r])=>r.publish?.title||r.title);   // tiêu đề các video trước: tiêu đề mới không lặp khung câu
    const result=await mapWriter.write({options:{topic:meta.topic,category:meta.category,minutes:meta.minutes,country:meta.country,language:meta.language,theme:meta.theme,storyMode:meta.storyMode,avoid,titles},resume:draft&&draft.outline?draft:null,onDraft:d=>{void saveMapDraft(runId,d);},onOutline:o=>{
      // Chủ đề do Muse tự chọn: đặt tên video theo tiêu đề dàn ý ngay để danh sách hiện đúng tên.
      if(!meta.topic&&o&&o.title){meta.topic=o.title;meta.name=o.title;meta.auto=true;void save();notify();}
    }});
    await mapDraftChain;
    await fs.mkdir(mapFolder(settings.output,runId),{recursive:true});
    result.script.theme=['classic','docu'].includes(meta.theme)?meta.theme:'cartoon';   // kiểu hình người dùng chọn lúc tạo video (sửa lại được trong cửa sổ kịch bản)
    await atomic(mapScriptFile(runId),result.script);
    meta.name=meta.name||result.script.title||meta.topic;
    meta.title=result.script.title||meta.topic;
    meta.eras=result.script.eras.length;
    meta.status='script';
    mapState={busy:false,phase:'script',progress:`Muse đã soạn xong kịch bản ${meta.eras} giai đoạn`,error:'',runId};
    written=true;
  }catch(e){
    meta.status='draft';
    meta.error=e.name==='AbortError'?'':e.message;
    mapState={busy:false,phase:'',progress:'',error:e.name==='AbortError'?'Đã dừng soạn kịch bản. Bấm «Viết tiếp» để làm tiếp từ chỗ dở.':e.message,runId};
  }finally{await mapDraftChain;await save();notify();}
  // Kịch bản xong thì nhờ Muse viết luôn 10 tiêu đề hút nhấp (không bắt buộc: lỗi thì bỏ qua, bấm nút «Muse viết 10 tiêu đề» sau cũng được).
  if(written)await runMapTitles(runId).catch(()=>{});
  if(written&&auto)await runMapBuild(runId);
}
// ---- Tab «Động vật hoang dã»: gõ tên con vật → Muse viết kịch bản (hồ sơ phim + từng chương) → ảnh mốc và clip liền mạch → lồng tiếng thuyết minh → MP4.
// Toàn bộ chạy ở tiến trình chính nên người dùng đóng giao diện hoặc đi ngủ vẫn chạy tiếp; kịch bản lưu nháp sau mỗi lượt để «Viết tiếp» khi Muse lỗi giữa chừng.
let wildState={busy:false,phase:'',progress:'',error:'',storyId:''};
let wildDraftChain=Promise.resolve(),toonController=null;
const wildClips=storyId=>queue.jobs.filter(j=>j.kind==='wild'&&j.phase==='clip'&&j.storyId===storyId).sort((a,b)=>(a.number||0)-(b.number||0));
const wildDone=clips=>clips.length>0&&clips.every(j=>j.status==='completed'&&j.output);
const wildDraftFile=storyId=>path.join(wildFolder(settings.output,storyId),'kich-ban.json');
async function readWildDraft(storyId){try{return JSON.parse(await fs.readFile(wildDraftFile(storyId),'utf8'));}catch{return null;}}
function saveWildDraft(storyId,draft){
  const file=wildDraftFile(storyId);
  wildDraftChain=wildDraftChain.then(async()=>{await fs.mkdir(path.dirname(file),{recursive:true});await atomic(file,draft);}).catch(()=>{});
  return wildDraftChain;
}
function pruneWildStories(){
  const ids=new Set(queue.jobs.filter(j=>j.kind==='wild').map(j=>j.storyId));
  const all=settings.wildStories||(settings.wildStories={});
  for(const [id,meta] of Object.entries(all))if(!ids.has(id)&&!['writing','script'].includes(meta.status))delete all[id];
}
async function writeWildNotes(storyId,meta){
  const draft=await readWildDraft(storyId);
  if(!draft?.bible||!Array.isArray(draft.scenes))return;
  const config=wildPlan.options({genre:meta.genre,topic:meta.topic,signature:meta.signature,story:meta.story,pace:meta.pace,minutes:meta.minutes,lang:meta.lang,aspect:meta.aspect,international:meta.international===true,internationalProfile:meta.internationalProfile});
  const text=wildPlan.notesText(config,draft.bible,wildPlan.assemble(draft.bible,draft.scenes),{builtAt:new Date().toLocaleString('vi-VN')});
  await fs.writeFile(path.join(wildFolder(settings.output,storyId),'ghi-chu-dang-video.txt'),text,'utf8').catch(()=>{});
}
// Lựa chọn nhạc nền hợp lệ: 'auto' (nhạc tự tổng hợp), 'off', hoặc đường dẫn file nhạc của người dùng.
const toonMusicChoice=v=>{const x=String(v??'auto').trim();return !x||x==='auto'?'auto':x==='off'?'off':/\.(mp3|wav|m4a|aac|ogg|flac)$/i.test(x)?x:'auto';};
const toonVolume=v=>{const n=Number(v);return Number.isFinite(n)?Math.min(1,Math.max(0.05,n)):toonRender.MUSIC_DEFAULT;};
// Hoạt hình hài vui: tự dựng từ clip + tiếng gốc + hiệu ứng/tiếng cười đúng giây theo kịch bản + nhạc nền vui nhộn tự tổng hợp (không giọng đọc, không phụ đề).
async function buildToonStory(storyId,meta,clips){
  const draft=await readWildDraft(storyId);
  const fxOf=new Map((draft?.scenes||[]).map(s=>[Number(s.number),Array.isArray(s.fx)?s.fx:[]]));
  const captionOf=new Map((draft?.scenes||[]).map(s=>[Number(s.number),s.caption]));
  if(meta.international&&(!draft?.final||draft.scenes.length!==clips.length||clips.some((j,i)=>Number(j.number)!==i+1||!captionOf.has(i+1))))throw Error('Bản quốc tế chưa đủ cảnh hoặc chưa có phụ đề đúng cảnh. Chưa ghép MP4.');
  const folder=wildFolder(settings.output,storyId),packDir=path.join(folder,'AmThanh');
  await fs.mkdir(packDir,{recursive:true});
  const readme=path.join(packDir,'DOC-TOI.txt');
  await fs.access(readme).catch(()=>fs.writeFile(readme,toonSfx.PACK_README,'utf8'));
  toonController=new AbortController();
  try{
    const done=await toonRender.assembleToon({
      scenes:clips.map(j=>({clip:j.output,number:j.number,fx:fxOf.get(Number(j.number))||[],caption:captionOf.get(Number(j.number))})),englishCaptions:meta.international===true,
      dir:folder,name:meta.name||storyId,ffmpeg:settings.ffmpeg,aspect:meta.aspect,clipSound:meta.clipSound||'mid',laugh:meta.laugh||'high',synth:meta.synth===true,
      music:toonMusicChoice(meta.music),musicVolume:toonVolume(meta.musicVolume),packDir,plannedSeconds:wildPlan.options({genre:'toon',pace:meta.pace,minutes:meta.minutes,international:meta.international===true,internationalProfile:meta.internationalProfile}).seconds,signal:toonController.signal,
      onProgress:text=>{wildState.progress=text;notify();}
    });
    Object.assign(meta,{output:done.output,builtAt:Date.now(),clipSig:clips.map(j=>j.output).join('|'),effects:done.effects,packFiles:done.packUsed,srt:done.srt||''});
    await writeWildNotes(storyId,meta);
    meta.status='built';
    wildState={busy:false,phase:'done',progress:'Phim đã dựng xong',error:'',storyId};
  }finally{toonController=null;}
}
// Làm giọng thuyết minh + nền tiếng thiên nhiên của clip + ghép MP4 (cùng bộ ghép tab Kể chuyện, không phụ đề).
async function buildWildStory(storyId){
  const meta=settings.wildStories?.[storyId];
  if(!meta)throw Error('Không thấy thông tin phim này.');
  const clips=wildClips(storyId);
  if(!wildDone(clips))throw Error('Chỉ dựng phim khi mọi cảnh đã xong.');
  wildState={busy:true,phase:'build',progress:'Đang đóng trình duyệt để nhường RAM…',error:'',storyId};notify();
  try{
    await licenseManager.requireLongTerm();
    if(meta.genre==='toon')await licenseManager.requireLifetime();
    await closeAllBrowsers().catch(()=>{});
    if(meta.genre==='toon'){await buildToonStory(storyId,meta,clips);return;}
    const v=meta.voice||{};
    wildState.progress='Đang làm giọng thuyết minh…';notify();
    const prep=await wildBuilder.prepare({storyId,engine:v.engine||'none',voice:v.voice||'',tempo:v.tempo||1,volume:v.volume||1});
    wildState.progress='Đang ghép phim…';notify();
    const done=await wildBuilder.build({runId:prep.runId,name:meta.name||storyId,aspect:meta.aspect,subtitles:false,srt:false,sfx:meta.sfx==='low'?'low':'mid',keepClip:Boolean(meta.editorial),scenes:[]});
    Object.assign(meta,{output:done.output,builtAt:Date.now(),clipSig:clips.map(j=>j.output).join('|')});
    await writeWildNotes(storyId,meta);
    meta.status='built';   // sau khi ghi chú đã nằm trong thư mục (giao diện thấy «đã dựng» thì file ghi chú đã có)
    wildState={busy:false,phase:'done',progress:'Phim đã dựng xong',error:'',storyId};
  }catch(e){wildState={busy:false,phase:'',progress:'',error:e.message,storyId};}
  finally{await save();notify();}
}
// Sau khi hàng đợi chạy xong: phim nào đủ cảnh và chưa dựng đúng bản clip này thì dựng.
async function buildWildStories({auto=false}={}){
  if(wildState.busy||merging||packaging)return;
  for(const [storyId,meta] of Object.entries(settings.wildStories||{})){
    const clips=wildClips(storyId);
    if(!wildDone(clips))continue;
    if(auto&&(!meta.auto||meta.clipSig===clips.map(j=>j.output).join('|')))continue;
    await buildWildStory(storyId);
  }
}
// Viết kịch bản bằng Muse, thêm việc vào hàng đợi rồi tự chạy. Lỗi hoặc bấm Dừng giữa chừng: giữ bản nháp, «Viết tiếp» làm tiếp từ chỗ dở.
async function runWild(storyId){
  const meta=settings.wildStories?.[storyId];
  if(!meta)return;
  const input={genre:meta.genre,topic:meta.topic,signature:meta.signature,story:meta.story,pace:meta.pace,minutes:meta.minutes,lang:meta.lang,aspect:meta.aspect,international:meta.international===true,internationalProfile:meta.internationalProfile};
  wildState={busy:true,phase:'write',progress:'Muse đang lập kịch bản…',error:'',storyId};notify();
  try{
    const draft=await readWildDraft(storyId);
    const result=draft?.final && draft.bible && draft.scenes?.length===draft.bible.total
      ? {bible:draft.bible,scenes:draft.scenes,config:wildPlan.options(input)}
      : await wildWriter.write({options:input,resume:draft&&!draft.final?draft:null,onDraft:d=>{void saveWildDraft(storyId,d);}});
    await saveWildDraft(storyId,{bible:result.bible,scenes:result.scenes,final:true});
    if(meta.genre==='toon'&&meta.review){
      const saved=await readWildDraft(storyId);
      if(!saved?.final||saved.scenes?.length!==result.scenes.length)throw Error('Không lưu được kịch bản vào thư mục phim.');
      Object.assign(meta,{name:result.bible.title,status:'script',sceneCount:result.scenes.length});
      wildState={busy:false,phase:'',progress:'',error:'',storyId};return;
    }
    const jobs=wildPlan.buildJobs(result.config,result.bible,result.scenes,{storyId});
    if(!queue.jobs.some(j=>j.kind==='wild'&&j.storyId===storyId))await queue.add(jobs);
    Object.assign(meta,{name:result.bible.title,status:'queued',sceneCount:result.scenes.length,editorial:result.bible.editorial||0});
    await save();
    wildState={busy:false,phase:'queued',progress:`Đã viết ${result.scenes.length} cảnh, bắt đầu tạo ảnh và clip…`,error:'',storyId};notify();
    if(!queue.active&&!starting){try{await handlers.start({kind:'wild'});}catch(e){wildState={...wildState,error:e.message};}}
  }catch(e){
    wildState={busy:false,phase:'',progress:'',error:e.name==='AbortError'?'Đã dừng viết kịch bản. Bấm «Viết tiếp» để làm tiếp từ chỗ dở.':e.message,storyId};
  }finally{await wildDraftChain;await save();notify();}
}
// ---- Tab «So sánh song song»: chủ đề (có thể để trống: Muse tự chọn) → Muse viết kịch bản (hồ sơ + từng phần 8 mốc) → mỗi mốc một ảnh nền chung → hai clip trái / phải xuất phát từ ảnh đó → giọng đọc + chữ canvas + âm thanh → MP4.
// Toàn bộ chạy ở tiến trình chính; kịch bản lưu nháp sau mỗi lượt để «Viết tiếp» khi Muse lỗi giữa chừng.
let pairState={busy:false,phase:'',progress:'',error:'',storyId:''};
let pairDraftChain=Promise.resolve(),pairController=null;
// Clip số 2n-1 là bên TRÁI của mốc n, clip số 2n là bên PHẢI (hàng đợi không giữ trường beat/side nên suy ra từ số thứ tự).
const pairClips=storyId=>queue.jobs.filter(j=>j.kind==='pair'&&j.phase==='clip'&&j.storyId===storyId).sort((a,b)=>(a.number||0)-(b.number||0));
const pairDone=clips=>clips.length>0&&clips.every(j=>j.status==='completed'&&j.output);
const pairBeatClips=clips=>{const by=new Map();for(const j of clips){const n=Math.ceil((j.number||0)/2);const e=by.get(n)||{number:n};e[(j.number||0)%2?'left':'right']=j.output;by.set(n,e);}return [...by.values()].sort((a,b)=>a.number-b.number);};
const pairDraftFile=storyId=>path.join(pairFolder(settings.output,storyId),'kich-ban.json');
async function readPairDraft(storyId){try{return JSON.parse(await fs.readFile(pairDraftFile(storyId),'utf8'));}catch{return null;}}
function savePairDraft(storyId,draft){
  const file=pairDraftFile(storyId);
  pairDraftChain=pairDraftChain.then(async()=>{await fs.mkdir(path.dirname(file),{recursive:true});await atomic(file,draft);}).catch(()=>{});
  return pairDraftChain;
}
function prunePairStories(){
  const ids=new Set(queue.jobs.filter(j=>j.kind==='pair').map(j=>j.storyId));
  const all=settings.pairStories||(settings.pairStories={});
  for(const [id,meta] of Object.entries(all))if(!ids.has(id)&&meta.status!=='writing')delete all[id];
}
// Sổ chủ đề đã làm: giữ lâu dài, KHÔNG mất khi xóa tác vụ / dọn hàng đợi (prunePairStories xóa cả meta), để chế độ «Để Muse tự chọn» không lặp lại video cũ.
const PAIR_HISTORY_MAX=80,PAIR_AVOID_MAX=30;
const pairSig=t=>String(t||'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
function rememberPair(...names){
  const hist=Array.isArray(settings.pairHistory)?settings.pairHistory:(settings.pairHistory=[]);
  for(const n of names){
    const t=String(n||'').replace(/\s+/g,' ').trim().slice(0,120);
    if(!t)continue;
    const at=hist.findIndex(x=>pairSig(x)===pairSig(t));
    if(at>=0)hist.splice(at,1);
    hist.push(t);
  }
  if(hist.length>PAIR_HISTORY_MAX)hist.splice(0,hist.length-PAIR_HISTORY_MAX);
}
// Mọi tiêu đề/chủ đề đã dùng (sổ + video còn trong danh sách), cũ → mới, không trùng, trừ chính video đang viết.
function pairTaken(except){
  const out=[],seen=new Set();
  const add=n=>{const t=String(n||'').trim(),k=pairSig(t);if(!k||seen.has(k))return;seen.add(k);out.push(t);};
  for(const n of settings.pairHistory||[])add(n);
  for(const m of Object.values(settings.pairStories||{}))if(m!==except){add(m.topic);add(m.name||m.title);}
  return out;
}
const pairInput=meta=>({mode:meta.mode==='gear'?'gear':'life',topic:meta.topic,left:meta.left,right:meta.right,minutes:meta.minutes,lang:meta.lang,layout:meta.layout,
  avoid:pairTaken(meta).filter(n=>pairSig(n)!==pairSig(meta.topic)).slice(-PAIR_AVOID_MAX)});
async function writePairNotes(storyId,meta,draft){
  if(!draft?.script)return;
  const text=pairPlan.notesText(pairInput(meta),draft.script,{builtAt:new Date().toLocaleString('vi-VN')});
  await fs.writeFile(path.join(pairFolder(settings.output,storyId),'ghi-chu-dang-video.txt'),text,'utf8').catch(()=>{});
}
// Gói đăng YouTube (tiêu đề, mô tả có chương, hashtag, thẻ tag) lập từ kịch bản đã lưu; ghi thêm file tieu-de-youtube.txt cạnh video. Không cần Muse, không cần mạng.
async function makePairPublish(storyId,meta,script,{force=false}={}){
  if(meta.publish?.title&&!force)return meta.publish;
  meta.publish=pairPlan.publishPack(script,{mode:meta.mode,lang:meta.lang,layout:meta.layout,timeline:meta.timeline,outroStart:meta.outroStart,seconds:meta.seconds});
  meta.publishFile=path.join(pairFolder(settings.output,storyId),'tieu-de-youtube.txt');
  await fs.mkdir(path.dirname(meta.publishFile),{recursive:true}).then(()=>fs.writeFile(meta.publishFile,meta.publish.text,'utf8')).catch(()=>{meta.publishFile='';});
  return meta.publish;
}
// Mỗi video có một thẻ trong tab: thiếu thông tin (dữ liệu cũ hỏng / bị xóa) thì lập lại từ kịch bản đã lưu và video đã dựng nằm trong thư mục, để thẻ video không bao giờ biến mất khi còn việc trong hàng đợi.
async function recoverPairStories(){
  if(!settings.output)return false;
  const all=settings.pairStories||(settings.pairStories={});
  let changed=false;
  for(const storyId of new Set(queue.jobs.filter(j=>j.kind==='pair'&&j.storyId).map(j=>j.storyId))){
    if(all[storyId])continue;
    const draft=await readPairDraft(storyId),script=draft?.script;
    if(!script||!Array.isArray(script.beats))continue;
    const folder=pairFolder(settings.output,storyId);
    let output='',cover='';
    try{
      const found=[];
      for(const n of await fs.readdir(folder))if(/\.mp4$/i.test(n)&&!/^\d+\.mp4$/.test(n))found.push({file:path.join(folder,n),t:(await fs.stat(path.join(folder,n))).mtimeMs});
      found.sort((a,b)=>b.t-a.t);
      if(found[0]){output=found[0].file;const jpg=output.replace(/\.mp4$/i,'.jpg');if(await fs.stat(jpg).then(x=>x.isFile(),()=>false))cover=jpg;}
    }catch{}
    const cfg=draft.config||{};
    all[storyId]={mode:script.mode==='gear'||cfg.mode==='gear'?'gear':'life',topic:'',left:script.left,right:script.right,minutes:Number(cfg.minutes)||Math.max(1,Math.round(script.beats.length*8/60)),lang:cfg.lang||'en',layout:cfg.layout==='stack'?'stack':'side',voice:{engine:'none',voice:'',tempo:1,volume:1},music:'',musicVolume:.14,ambience:.45,auto:false,status:output?'built':'queued',
      name:script.title,title:script.title,meter:script.meter,beatCount:script.beats.length,createdAt:Date.now(),...(output?{output,cover,builtAt:Date.now()}:{})};
    changed=true;
  }
  if(changed)await save();
  return changed;
}
// Giọng đọc + chữ canvas + âm thanh + ghép MP4 (pair-render.cjs). Cửa sổ vẽ chữ chỉ mở trong lúc dựng.
// Nhạc nền của video «So sánh song song»: file người dùng chọn, hoặc (mặc định) bản nhạc miễn bản quyền tự tổng hợp, chọn theo mã video.
async function pairMusicFile(meta,storyId){
  if(meta.musicVolume===0)return '';
  const own=String(meta.music||'');
  if(own)return own;
  return pairMusic.ensureTrack(pairFolder(settings.output,storyId),pairMusic.pickKind(storyId));
}
async function buildPairStory(storyId){
  const meta=settings.pairStories?.[storyId];
  if(!meta)throw Error('Không thấy thông tin video này.');
  const clips=pairClips(storyId);
  if(!pairDone(clips))throw Error('Chỉ dựng video khi mọi clip đã xong.');
  const draft=await readPairDraft(storyId);
  if(!draft?.script)throw Error('Không thấy kịch bản đã lưu của video này.');
  pairState={busy:true,phase:'build',progress:'Đang đóng trình duyệt để nhường RAM…',error:'',storyId};meta.status='building';notify();
  pairController=new AbortController();
  try{
    await pairGate(licenseManager,meta.mode);
    await closeAllBrowsers().catch(()=>{});
    const v=meta.voice||{};
    // Video luôn có giọng đọc: không chọn thì dùng giọng mặc định của ngôn ngữ video; chưa cài giọng thì báo rõ, không dựng video câm.
    const voiceName=(v.engine==='edge'&&v.voice)||pairPlan.langOf(meta.lang).voice;
    if(!(voiceService?.status()?.ready||{}).edge)throw Error('Chưa cài giọng Microsoft (miễn phí) nên video sẽ không có tiếng đọc. Bấm «Cài giọng miễn phí» ở mục Giọng đọc, đợi cài xong rồi dựng lại.');
    const result=await assemblePair({
      script:draft.script,config:{voice:voiceName,voiceVolume:v.volume,tempo:v.tempo||1,music:await pairMusicFile(meta,storyId),musicVolume:meta.musicVolume,ambience:(meta.ambience==null||meta.ambience===.45) ? .65 : meta.ambience,layout:meta.layout,lang:meta.lang},
      clips:pairBeatClips(clips),hud:pairHud,voice:voiceService,dir:pairFolder(settings.output,storyId),name:meta.name||storyId,ffmpeg:settings.ffmpeg||'ffmpeg',signal:pairController.signal,
      onProgress:text=>{pairState.progress=text;notify();}
    });
    Object.assign(meta,{output:result.output,cover:result.cover,seconds:result.seconds,sceneAudio:result.sceneAudio,builtAt:Date.now(),clipSig:clips.map(j=>j.output).join('|'),timeline:result.timeline,outroStart:result.outroStart,videoTitle:draft.script.title});
    await writePairNotes(storyId,meta,draft);
    await makePairPublish(storyId,meta,draft.script,{force:true});
    meta.status='built';
    pairState={busy:false,phase:'done',progress:'Video đã dựng xong',error:'',storyId};
  }catch(e){
    meta.status='queued';
    pairState={busy:false,phase:'',progress:'',error:e.name==='AbortError'||/Đã dừng/.test(e.message)?'Đã dừng dựng video. Bấm «Dựng video» để làm lại.':e.message,storyId};
  }
  finally{pairController=null;pairHud?.close();await save();notify();}
}
// Sau khi hàng đợi chạy xong: video nào đủ clip và chưa dựng đúng bản clip này thì dựng.
async function buildPairStories({auto=false}={}){
  if(pairState.busy||merging||packaging)return;
  for(const [storyId,meta] of Object.entries(settings.pairStories||{})){
    const clips=pairClips(storyId);
    if(!pairDone(clips))continue;
    if(auto&&(!meta.auto||meta.clipSig===clips.map(j=>j.output).join('|')))continue;
    try{await buildPairStory(storyId);}catch(e){pairState={busy:false,phase:'',progress:'',error:e.message,storyId};notify();}   // thiếu bản nháp...: báo lỗi trên tab, không làm hỏng việc đang chạy
  }
}
// Viết kịch bản bằng Muse, thêm việc vào hàng đợi rồi tự chạy. Lỗi hoặc bấm Dừng giữa chừng: giữ bản nháp, «Viết tiếp» làm tiếp từ chỗ dở.
async function runPair(storyId){
  const meta=settings.pairStories?.[storyId];
  if(!meta)return;
  pairState={busy:true,phase:'write',progress:meta.topic?'Muse đang lập kịch bản…':'Muse đang chọn chủ đề và lập kịch bản…',error:'',storyId};notify();
  try{
    const draft=await readPairDraft(storyId);
    const result=await pairWriter.write({options:pairInput(meta),resume:draft&&!draft.final?draft:null,onDraft:d=>{void savePairDraft(storyId,d);}});
    // Tiêu đề phải đúng từng video: trùng video đã làm thì thêm ý riêng của chính kịch bản này.
    result.script.title=pairPlan.uniqueTitle(result.script,pairTaken(meta))||result.script.title;
    rememberPair(meta.topic,result.script.title);
    const jobs=pairPlan.buildJobs(result.config,result.script,{storyId});
    await savePairDraft(storyId,{bible:result.bible,beats:result.script.beats,script:result.script,final:true,config:{lang:result.config.lang,layout:result.config.layout,minutes:result.config.minutes,mode:result.config.mode}});
    if(!queue.jobs.some(j=>j.kind==='pair'&&j.storyId===storyId))await queue.add(jobs);
    Object.assign(meta,{name:result.script.title,title:result.script.title,left:result.script.left,right:result.script.right,meter:result.script.meter,status:'queued',beatCount:result.script.beats.length});
    await save();
    pairState={busy:false,phase:'queued',progress:`Đã viết ${result.script.beats.length} mốc, bắt đầu tạo ảnh nền và clip…`,error:'',storyId};notify();
    if(!queue.active&&!starting){try{await handlers.start({kind:'pair'});}catch(e){pairState={...pairState,error:e.message};}}
  }catch(e){
    pairState={busy:false,phase:'',progress:'',error:e.name==='AbortError'?'Đã dừng viết kịch bản. Bấm «Viết tiếp» để làm tiếp từ chỗ dở.':e.message,storyId};
  }finally{await pairDraftChain;await save();notify();}
}
function invalidateOutputs() {
  mergedOutput='';mergeProgress='';mergeError='';editPackageDir='';packageProgress='';packageError='';
}
async function packageProject() {
  if (queue.active || starting || merging || packaging) throw Error('Chờ xử lý hiện tại hoàn tất trước khi xuất clip.');
  if (!settings.output) throw Error('Chọn thư mục lưu video trước.');
  packaging=true;packageError='';packageProgress='Chuẩn bị gói clip rời…';notify();
  try {
    editPackageDir = await exportEditPackage(JSON.parse(JSON.stringify(queue.jobs.filter(j=>j.kind==='video'))), {output:settings.output,onProgress:text=>{packageProgress=text;notify();}});
    packageProgress='Đã xuất clip theo thứ tự để nhập vào CapCut';
  } catch(e) { packageError=e.message;packageProgress='Xuất clip chưa hoàn tất'; }
  finally {packaging=false;await save();notify();}
}
app.whenReady().then(async () => {
  if (!ownsInstance) return;
  app.setAppUserModelId?.('local.musevideostudio.app');
  Menu.setApplicationMenu(hostPlatform==='darwin'?Menu.buildFromTemplate(macSupport.menuTemplate(app.name||'Muse Video Studio')):null);
  stateFile = path.join(app.getPath('userData'), 'studio.json');
  const recovered=await loadStartupState(stateFile);
  const stored=recovered.data;
  settings = { ...defaults, ...stored.settings };
  if(hostPlatform==='darwin'&&(!settings.ffmpeg||settings.ffmpeg==='ffmpeg')){const found=macSupport.defaultFfmpeg({platform:hostPlatform,resourcesPath:process.resourcesPath});if(found)settings.ffmpeg=found;}
  // Upgrade the old sequential default once; later explicit choices persist.
  if(stored.dispatchRevision!==1)settings.dispatchMode='parallel';
  // Discard obsolete IP/VPN preferences from v0.5 so they cannot gate login.
  for(const key of ['requireUSA','vpnProvider','vpnClientPath'])delete settings[key];
  // Proxy tab Muse: bật sẵn thì tìm proxy ngay khi mở app; kiểm tra lại mỗi 90 giây khi có tab Muse đang mở.
  if(proxyMode()!=='off'){proxyState={...proxyState,status:'finding'};findProxyNow();}
  {const t=require('node:timers').setInterval(()=>proxyHealth().catch(()=>{}),90000);t.unref?.();}
  {const t=require('node:timers').setInterval(()=>{try{reopenStaleBrowsers();}catch{}},15000);t.unref?.();}
  app.on('login',(event,_contents,_details,authInfo,callback)=>{const p=proxyActive();if(authInfo?.isProxy&&p?.username&&authInfo.host===p.host&&Number(authInfo.port)===p.port){event.preventDefault();callback(p.username,p.password);}});
  await fs.mkdir(app.getPath('userData'),{recursive:true});
  const device=deviceCode();licenseManager=await createLicense({file:path.join(app.getPath('userData'),'license.enc'),safeStorage,device,publicKey:await fs.readFile(path.join(__dirname,'license-public.pem'),'utf8')});paymentDetails=await payment(device);
  // v0.2 changes the default to separate clips, including upgrades from v0.1.
  if (stored.configVersion !== 2) { settings.autoMerge = false; settings.autoPackage = false; }
  mergedOutput = stored.mergedOutput || ''; mergeError = stored.mergeError || '';
  editPackageDir = stored.editPackageDir || ''; packageError = stored.packageError || '';
  queue = new Queue({ jobs: stored.jobs || [], save, run: runJob, notify, accounts: () => settings.accountCount,
    onCancelled: job => browsers.get(Number(job.account)-1)?.releasePage?.(job.id),
    autoSwitch: {
    ms: AUTO_SWITCH_MINUTES * 60000, max: 5,
    hold: job => { if (job.kind === 'video') invalidateOutputs(); return remoteStopJob(job); },   // như nút «Thử TK khác»: bấm Dừng trong Muse để tài khoản đó rảnh
    done: (job, from) => { if (from) browsers.get(from - 1)?.releasePage?.(job.id); }
  } });
  voiceService=createVoiceService({dataDir:app.getPath('userData'),getFfmpeg:()=>settings.ffmpeg,notify});await voiceService.load();voiceService.refreshCatalog().catch(()=>{});
  storyService=createStoryService({getSettings:()=>settings,getJobs:()=>queue.jobs,voice:voiceService,ensureAllowed:()=>licenseManager.ensureAllowed(),notify,userDataDir:app.getPath('userData')});
  void pruneStoryRuns().catch(()=>{});
  storyAnalyzer=createStoryAnalyzer({dom,openMuse,getMuse:index=>browsers.get(index),getSettings:()=>settings,delay,notify,isBusy:()=>accountOperationBusy()||resettingAccounts.size>0,leaseAccount:owner=>leaseMuseAccount(owner),ensureAllowed:()=>licenseManager.ensureAllowed()});
  wildBuilder=createStoryService({getSettings:()=>settings,getJobs:()=>queue.jobs,voice:voiceService,ensureAllowed:()=>licenseManager.requireLongTerm(),notify,userDataDir:app.getPath('userData'),kind:'wild',folderOf:wildFolder,runName:'wild-run'});
  wildWriter=createWildWriter({dom,openMuse,getMuse:index=>browsers.get(index),getSettings:()=>settings,delay,notify,isBusy:()=>accountOperationBusy()||resettingAccounts.size>0,leaseAccount:owner=>leaseMuseAccount(owner),ensureAllowed:()=>licenseManager.requireLongTerm()});
  pairHud=createWindowHud({BrowserWindow});
  pairWriter=createPairWriter({dom,openMuse,getMuse:index=>browsers.get(index),getSettings:()=>settings,delay,notify,isBusy:()=>accountOperationBusy()||resettingAccounts.size>0,leaseAccount:owner=>leaseMuseAccount(owner),ensureAllowed:()=>licenseManager.requireLongTerm()});
  // Chân dung nhân vật cho ảnh bìa bản đồ: dùng lại ảnh đã vẽ nếu đúng tên nhân vật (trừ khi fresh = true: «Tạo lại thumbnail» bắt vẽ bức MỚI); chưa có thì gửi MỘT việc tạo ảnh (kind image) cho Muse, đợi xong (tối đa 8 phút) rồi chép về thư mục video.
  // Trả về data URL PNG/JPEG, hoặc '' nếu Muse không vẽ được; ném lỗi (có chữ giải thích) nếu hàng đợi đang bận.
  async function mapPortrait(id,figure,fresh=false,cachedOnly=false){
    const dir=mapFolder(settings.output,id),meta=mapRuns()[id]||{};
    const readUrl=async f=>{const b=await fs.readFile(f);return 'data:'+(/\.jpe?g$/i.test(f)?'image/jpeg':'image/png')+';base64,'+b.toString('base64');};
    if(!fresh&&meta.portrait&&meta.portraitFor===figure&&await fs.stat(meta.portrait).then(s=>s.isFile()&&s.size>2000,()=>false))return readUrl(meta.portrait);
    if(cachedOnly)return '';
    if(queue.active||starting)throw Error('Hàng đợi Muse đang chạy nên chưa vẽ được chân dung nhân vật. Chờ hàng đợi xong rồi bấm «Tạo thumbnail 16:9» lại.');
    const prompt=`A dramatic museum-quality sculpted marble bust portrait of ${figure}, a real historical figure: accurate period-appropriate face, headgear and clothing, head and shoulders, turned slightly three-quarters to the left, stern powerful expression, strong warm rim light from the right, highly detailed realistic stone texture. Even in the shadows the marble stays visibly pale grey and never turns black, so the whole silhouette (hat, hair, face, shoulders) is clearly separated from the black background. Square 1:1 composition. The subject is isolated on a PURE SOLID BLACK background with nothing else in the picture. No text, no letters, no numbers, no frame, no border, no watermark.`+(fresh?[' Different artistic take: heroic low-angle view, dramatic side lighting.',' Different artistic take: solemn, slightly raised gaze, cool moonlight rim light.',' Different artistic take: battle-worn, determined gaze, warm firelight.',' Different artistic take: calm regal dignity, soft museum spotlight.'][(Number(meta.portraitN)||0)%4]:'');
    await queue.add([{kind:'image',prompt,references:[],image:''}]);
    const job=[...queue.jobs].reverse().find(j=>j.kind==='image'&&j.prompt===prompt);
    if(!job)throw Error('Không thêm được việc vẽ chân dung vào hàng đợi.');
    try{await handlers.start({kind:'image'});}catch(e){await queue.remove(job.id).catch(()=>{});throw e;}
    const t0=Date.now();let cur=job;
    while(Date.now()-t0<8*60*1000){
      await new Promise(r=>setTimeout(r,2000));
      cur=queue.jobs.find(j=>j.id===job.id);
      if(!cur||['failed','interrupted'].includes(cur.status))break;
      if(cur.status==='completed'&&cur.output)break;
    }
    const out=cur&&cur.status==='completed'?cur.output:'';
    if(!out||!await fs.stat(out).then(s=>s.isFile()&&s.size>2000,()=>false)){
      if(cur&&cur.status!=='running')await queue.remove(job.id).catch(()=>{});
      throw Error('Muse chưa vẽ được chân dung '+figure+(cur&&cur.error?': '+String(cur.error).slice(0,120):'')+'. Ảnh bìa vẫn tạo, không có chân dung; bấm «Tạo lại thumbnail» để thử lại.');
    }
    await fs.mkdir(dir,{recursive:true});
    const dest=path.join(dir,'portrait'+(path.extname(out).toLowerCase()||'.png'));
    await fs.copyFile(out,dest);
    await queue.remove(job.id).catch(()=>{});
    meta.portrait=dest;meta.portraitFor=figure;meta.portraitAt=Date.now();if(fresh)meta.portraitN=(Number(meta.portraitN)||0)+1;
    return readUrl(dest);
  }
  // Một ảnh do Muse vẽ cho tính năng khác (ảnh bìa): gửi MỘT việc kind image (kèm ảnh tham chiếu nếu có) trên một tài khoản đang đăng nhập được,
  // tài khoản đó hỏng (không thấy ô chat, hết lượt…) thì đổi tài khoản khác (tối đa 3). Chép về dir/<name>.<đuôi> rồi bỏ việc khỏi hàng đợi.
  // Trả đường dẫn file; ném lỗi (có chữ giải thích) nếu hàng đợi bận hoặc Muse không vẽ được.
  async function museImageFile({prompt,references=[],dir,name,aspect='16:9',signal}){
    const busy=()=>queue.active||starting;
    if(busy())throw Error('Hàng đợi Muse đang chạy nên chưa vẽ được ảnh bìa AI. Chờ hàng đợi xong rồi bấm lại.');
    if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
    const refs=[...references].filter(Boolean);
    await queue.add([{kind:'image',prompt,references:refs,image:refs[0]||'',aspect}]);
    const job=[...queue.jobs].reverse().find(j=>j.kind==='image'&&j.prompt===prompt.trim());
    if(!job)throw Error('Không thêm được việc vẽ ảnh bìa vào hàng đợi.');
    const stopped=()=>{if(signal?.aborted)throw Object.assign(Error('Đã dừng.'),{name:'AbortError'});};
    const halt=()=>queue.controllers.get(job.id)?.abort();
    signal?.addEventListener('abort',halt);
    let problem='';
    try{
      // Ưu tiên cửa sổ Muse đang mở và vào được; chỉ khi không có mới mở một tài khoản. Tối đa 2 tài khoản, không mở lần lượt cả 10.
      for(let attempt=0;attempt<2;attempt++){
        stopped();
        if(busy())throw Error('Hàng đợi Muse đang chạy nên chưa vẽ được ảnh bìa AI. Chờ hàng đợi xong rồi bấm lại.');
        const lease=leaseOpenMuseAccount('cover-image')||leaseMuseAccount('cover-image');
        if(!lease){problem=problem||'không có tài khoản Muse nào đang rảnh và đăng nhập được';break;}
        const limit=setTimeout(halt,8*60*1000);
        try{
          const browser=browsers.get(lease.index);
          if(!browser||browser.isDestroyed()||!browser.museStarted)await openMuse(lease.index);
          stopped();
          job.oneOff=true;job.wantAccount=lease.index+1;
          await queue.runOne(job.id);
          const out=job.status==='completed'?job.output:'';
          if(out&&await fs.stat(out).then(x=>x.isFile()&&x.size>2000,()=>false)){
            lease.good();
            await fs.mkdir(dir,{recursive:true});
            const dest=path.join(dir,name+(path.extname(out).toLowerCase()||'.png'));
            await fs.copyFile(out,dest);
            return dest;
          }
          problem='tài khoản '+(lease.index+1)+': '+String(job.error||'chưa nhận được ảnh');
          lease.fail();
        }catch(e){if(e.name==='AbortError')throw e;problem='tài khoản '+(lease.index+1)+': '+String(e.message);lease.fail();}
        finally{clearTimeout(limit);lease.release();}
      }
      stopped();
      throw Error('Muse chưa vẽ được ảnh bìa: '+problem.slice(0,160));
    }finally{
      signal?.removeEventListener('abort',halt);
      if(job.status!=='running')await queue.remove(job.id).catch(()=>{});
    }
  }
  mapService=createMapService({getSettings:()=>settings,voice:voiceService,ensureAllowed:()=>licenseManager.requireLongTerm(),notify,...(()=>{const f=createWindowFrames({BrowserWindow,ipcMain});return{renderFrames:f.renderFrames,renderStill:f.renderStill};})(),userDataDir:app.getPath('userData')});
  // Tab «Video mẹo»: dựng bộ mẹo có sẵn (tips/<bộ>) bằng bộ vẽ Python + C++ đi kèm app; ffmpeg lấy theo cài đặt của app.
  vmeoWriter=createVmeoWriter({dom,openMuse,getMuse:index=>browsers.get(index),getSettings:()=>settings,delay,notify,isBusy:()=>accountOperationBusy()||resettingAccounts.size>0,leaseAccount:owner=>leaseMuseAccount(owner),ensureAllowed:()=>licenseManager.requireLongTerm()});
  // Muse tự nghĩ mẹo: Muse viết, Chatterbox giọng gốc (bản đầy đủ) đọc lời tiếng Anh, app dựng 3D.
  vmeoService=createVmeoService({getSettings:()=>settings,notify,writeTips:o=>vmeoWriter.write(o),cancelWrite:()=>vmeoWriter.cancel(),
    synth:({items,dir,signal,onProgress})=>voiceService.synth({engine:'chatterbox',voice:settings.tipsVoice||'original:builtin',items,dir,signal,onProgress}),
    lastMuse:()=>settings.tipsMuseDir||'',rememberMuse:dir=>{settings.tipsMuseDir=dir;save().catch(()=>{});},ffmpegDir:async()=>{try{const t=await checkTools(settings.ffmpeg);return /[\\/]/.test(t.ffmpeg)?path.dirname(t.ffmpeg):'';}catch{throw Error('Tab «Video mẹo» cần FFmpeg để dựng video. Chọn file ffmpeg (cùng thư mục với ffprobe) ở «Kết nối & cài đặt».');}}});
  zoomService=createZoomService({getSettings:()=>settings,ensureAllowed:()=>licenseManager.requireLongTerm(),notify,renderFrames:createWindowFrames({BrowserWindow,ipcMain,page:'zoom-render.html',preload:'zoom-render-preload.cjs',channel:'zoom:frame',api:'ZoomRender',ready:'__zoomRenderReady',initOf:({timeline})=>JSON.stringify({timeline})}).renderFrames});
  // Tab «Mẹo mộc 3D»: Muse tự viết → giọng Chatterbox → cửa sổ ẩn vẽ 3D → video dài + Shorts.
  tipsService=createTipsService({writer:createTipsWriter({dom,openMuse,getMuse:index=>browsers.get(index),getSettings:()=>settings,delay,notify,isBusy:()=>accountOperationBusy()||resettingAccounts.size>0,leaseAccount:owner=>leaseMuseAccount(owner),ensureAllowed:()=>licenseManager.requireLongTerm()}),voice:voiceService,getSettings:()=>settings,ensureAllowed:()=>licenseManager.requireLongTerm(),notify,thumbnail:request=>museImageFile(request),
    renderFrames:createWindowFrames({BrowserWindow,ipcMain,page:'tips/render.html',preload:'tips/render-preload.cjs',channel:'tips:frame',api:'TipsRender',ready:'__tipsRenderReady',initOf:({raw,timeline})=>JSON.stringify({script:raw.script,timeline,assets:raw.assets})}).renderFrames});
  mapWriter=createMapWriter({geo:()=>mapGeoObject,dom,openMuse,getMuse:index=>browsers.get(index),getSettings:()=>settings,delay,notify,isBusy:()=>accountOperationBusy()||resettingAccounts.size>0,leaseAccount:owner=>leaseMuseAccount(owner),ensureAllowed:()=>licenseManager.requireLongTerm()});
  // Blender replaces the video renderer only in this tab. Map and other modes are unchanged.
  const lifeRuntime = createBlenderRuntime({ root:path.join(app.getPath('userData'),'blender-runtime'), configured:()=>settings.lifeBlender });
  const live3dExe=require('./life-blender.cjs').bundledLive3D(), useLive3D=()=>Boolean(live3dExe)&&settings.lifeRenderer!=='blender';   // bản cài có Live3D: vẽ bằng Live3D thay Blender (Unreal vẫn cần Blender ở bước xuất cảnh)
  const blenderFrames=createBlenderFrames(()=>settings,{resolveBlender:async()=>useLive3D()?live3dExe:lifeRuntime.executable()});
  const unrealFrames=createUnrealFrames(()=>settings,{resolveBlender:lifeRuntime.executable});
  unrealSetup=createUnrealSetup({getSettings:()=>settings,save,notify,shell,dialog,clipboard,getMain:()=>main});   // bản thử: tìm, hướng dẫn cài, chuẩn bị Unreal trong app   // bản thử: chất lượng «Unreal (thử)» vẽ bằng Unreal Engine
  // Tab «Hoạt hình»: cùng kịch bản / giọng / phụ đề với Truyện đời thường nhưng vẽ bằng toon3d (cửa sổ ẩn WebGL của Muse), không dùng Live3D / Blender.
  const toonWin=createWindowFrames({BrowserWindow,ipcMain,page:'toon-render.html',preload:'toon-render-preload.cjs',channel:'toon:frame',api:'ToonRender',ready:'__toonRenderReady',initOf:({timeline})=>JSON.stringify({timeline})});
  let toonEv=null;ipcMain.handle('toon:events',(_e,list)=>{if(toonEv&&Array.isArray(list))for(const x of list)if(x&&Number.isInteger(x.scene)&&Array.isArray(x.events))toonEv.set(x.scene,x.events.slice(0,400));return true;});
  const toonFrames=async opts=>{const {frameRanges}=require('./life-blender.cjs'),skip=new Set(opts.skip||[]),list=[];for(const r of frameRanges(opts.timeline,opts.fps))if(!skip.has(r.i))for(let f=r.start;f<=r.end;f++)list.push(f-1);
    const timeline={...opts.timeline,W:opts.width||opts.timeline.W,H:opts.height||opts.timeline.H,fps:opts.fps,frames:list,total:(list.length-.5)/opts.fps};
    toonEv=new Map();const r=await toonWin.renderFrames({timeline,fps:opts.fps,signal:opts.signal,workers:opts.workers,onInfo:info=>opts.onInfo?.({...info,renderEvent:info.restarts?`Chiến tranh 2D: mở lại ${info.workers} cửa sổ vẽ`:''}),onFrame:buffer=>opts.onFrame(buffer)});
    const ev=toonEv;toonEv=null;if(ev&&ev.size)await opts.onInfo?.({scenes:[...ev.keys()],events:[...ev.values()].flat()});return r;};
  lifeService=createLifeService({getSettings:()=>settings,voice:voiceService,ensureAllowed:async()=>{await licenseManager.requireLifetime(LIFE_MESSAGE);if(!useLive3D())await lifeRuntime.executable();},notify,isNativeRenderer:useLive3D,renderFrames:opts=>opts.timeline?.look==='toon'?toonFrames(opts):opts.engine==='UNREAL'?unrealFrames(opts):blenderFrames(opts)});
  lifeWriter=createLifeWriter({dom,openMuse,getMuse:index=>browsers.get(index),getSettings:()=>settings,delay,notify,isBusy:()=>accountOperationBusy()||resettingAccounts.size>0,leaseAccount:owner=>leaseMuseAccount(owner),ensureAllowed:()=>licenseManager.requireLifetime(LIFE_MESSAGE),modelLibrary:createModelLibrary(path.join(app.getPath('userData'),'life-model-library.json'))});
  lifeFeature=createLifeFeature({museImage:museImageFile,toonStill:async timeline=>{let jpg=null;await toonWin.renderFrames({timeline,fps:timeline.fps,workers:1,onFrame:b=>{jpg=b;}});return jpg;},fs,path,getSettings:()=>settings,getVoice:()=>voiceService,notify,save,atomic,freeStoryId,trashSaved,dialog,shell,getMain:()=>main,ui,downloads:()=>app.getPath('downloads'),writer:lifeWriter,service:lifeService,checkBlender:async o=>useLive3D()?live3dExe:lifeRuntime.prepare(o),openStudio:()=>{if(!live3dExe)throw Error('Bản này chưa kèm Live3D.');const sx=require('./war-sfx-samples.cjs'),env={...process.env,LIVE3D_FFMPEG:settings.ffmpeg||'ffmpeg',LIVE3D_SFX_MODULE:require.resolve('./war-sfx-samples.cjs'),LIVE3D_SFX_DIR:sx.DEFAULT_DIR};   /* Studio xuất video bằng FFmpeg của Muse và bộ tiếng thật của Muse */
    require('node:child_process').spawn(live3dExe,[],{detached:true,stdio:'ignore',windowsHide:false,env}).unref();return true;},renderStill:blenderFrames,
    guard:async()=>{if(merging||packaging)throw Error(ui('Chờ xử lý đầu ra xong trước khi làm video truyện.','Wait for the output step to finish before making a story video.'));if(mapState.busy||mapWriter?.busy||mapService?.busy)throw Error(ui('Đang làm video bản đồ, chờ xong hoặc bấm Dừng.','A map video is in progress. Wait for it to finish or press Stop.'));await licenseManager.requireLifetime(LIFE_MESSAGE);if(queue.active||starting)throw Error(ui('Hàng đợi đang chạy. Dừng hàng đợi trước khi làm video truyện.','The queue is running. Stop the queue before making a story video.'));},
    checkFfmpeg:()=>checkTools(settings.ffmpeg).catch(()=>{throw Error(ui('Tab «Truyện đời thường» cần FFmpeg để dựng video. Chọn file ffmpeg (cùng thư mục với ffprobe) ở «Kết nối & cài đặt».','The story tab needs FFmpeg to build videos. Choose the ffmpeg file (same folder as ffprobe) in “Connection & settings”.'));})});
  lifeFeature.recover();
  await recoverPairStories().catch(()=>{});
  for(const m of Object.values(settings.pairStories||{}))if(m.status==='building')m.status='queued';   // app tắt giữa lúc dựng: dựng lại được
  for(const run of Object.values(settings.mapRuns||{}))if(run.status==='writing'||run.status==='building')run.status=run.status==='writing'?'draft':'script';   // app tắt giữa chừng: cho làm tiếp
  await save();
  main = new BrowserWindow({ icon:MUSE_WINDOW_ICON, width: 1450, height: 950, minWidth: 1000, minHeight: 700, backgroundColor: '#101114', webPreferences: { preload: path.join(__dirname, 'preload.cjs'), nodeIntegration: false, contextIsolation: true, sandbox: true } });
  main.setMenu(null);main.setMenuBarVisibility(false);
  main.on('close',event=>{
    if(quitAllowed)return;
    event.preventDefault();if(flushingQuit||closePrompt)return;
    closePrompt=dialog.showMessageBox(main,{type:'question',title:settings.language==='vi'?'Thoát Muse Video Studio?':'Exit Muse Video Studio?',message:settings.language==='vi'?'Bạn muốn thoát hẳn ứng dụng?':'Exit the application completely?',detail:settings.language==='vi'?'Thoát hẳn sẽ dừng hàng đợi, lưu tiến trình và đóng các trình duyệt do ứng dụng mở.':'This stops the queue, saves progress and closes app-managed browsers.',buttons:settings.language==='vi'?['Thoát hẳn','Ở lại']:['Exit completely','Stay'],defaultId:1,cancelId:1,noLink:true})
      .then(result=>{if(result.response===0&&!flushingQuit)app.quit();})
      .catch(()=>{if(!main.isDestroyed())main.focus();})
      .finally(()=>{closePrompt=null;});
  });
  main.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  main.webContents.on('will-navigate', e => e.preventDefault());
  handlers = {
    ...lifeFeature.handlers,
    ...unrealSetup.handlers,
    state: () => snapshot(),
    // Tab «Kể chuyện»: giọng miễn phí + ghép MP4.
    storySetupVoice:async()=>{voiceService.setup().then(()=>voiceService.refreshCatalog()).catch(()=>{}).finally(notify);notify();return snapshot();},
    storySetupChatterbox:async()=>{voiceService.setupChatterbox().catch(()=>{}).finally(notify);notify();return snapshot();},
    storyRefreshVoices:async()=>{await voiceService.refreshCatalog({force:true});return snapshot();},
    storyCancelSetup:async()=>{voiceService.cancelSetup();return snapshot();},
    storyWindowsVoices:async()=>{await voiceService.listWindowsVoices();return snapshot();},
    storyAddVoice:async data=>{
      const picked=await dialog.showOpenDialog(main,{title:ui('Chọn file ghi âm giọng mẫu','Choose a voice sample'),properties:['openFile'],filters:[{name:ui('Ghi âm / video','Audio / video'),extensions:['wav','mp3','m4a','aac','ogg','flac','mp4','mov','webm']}]});
      if(picked.canceled||!picked.filePaths[0])return snapshot();
      await voiceService.addClone({name:data?.name,source:picked.filePaths[0],consent:data?.consent===true});return snapshot();
    },
    storyRemoveVoice:async key=>{await voiceService.removeClone(String(key||''));return snapshot();},
    storyListen:async data=>voiceService.preview({engine:String(data?.engine||''),voice:String(data?.voice||''),text:String(data?.text||''),tempo:Number(data?.tempo)||1,volume:data?.volume===undefined?1:Number(data.volume),exaggeration:data?.exaggeration===undefined?undefined:Number(data.exaggeration)}),
    storyPrepare:async data=>storyService.prepare({storyId:String(data?.storyId||''),engine:String(data?.engine||'none'),voice:String(data?.voice||''),tempo:Number(data?.tempo)||1,volume:data?.volume===undefined?1:Number(data.volume)}),
    storyBuild:async data=>{await storyService.build({runId:String(data?.runId||''),name:String(data?.name||''),aspect:String(data?.aspect||'16:9'),subtitles:data?.subtitles!==false,srt:data?.srt===true,sfx:String(data?.sfx||'off'),scenes:Array.isArray(data?.scenes)?data.scenes:[]});await rememberStoryRun(String(data?.name||''));return snapshot();},
    storyCancel:async()=>{storyService.cancel();return snapshot();},
    storyAnalyze:async data=>{
      try{return await storyAnalyzer.run({script:String(data?.script||''),options:{seconds:Number(data?.seconds),reference:Boolean(data?.reference),aspect:String(data?.aspect||'16:9'),style:String(data?.style||''),character:String(data?.character||''),form:String(data?.form||''),ad:data?.ad,tip:data?.tip===true,tipKind:['plant','history'].includes(data?.tipKind)?data.tipKind:'tip',tipMotion:data?.tipMotion==='full'?'full':'gentle',tipPrompt:data?.tipPrompt==='vi'?'vi':'en',histLook:data?.histLook==='film'?'film':'cartoon'},resume:data?.resume&&{from:Number(data.resume.from),cast:String(data.resume.cast||''),understanding:data.resume.understanding&&typeof data.resume.understanding==='object'?{summary:String(data.resume.understanding.summary||''),approach:String(data.resume.understanding.approach||''),setting:String(data.resume.understanding.setting||'')}:null}});}
      finally{if(!starting&&!queue.active&&!flushingQuit&&main&&!main.isDestroyed()){main.show();main.focus();}}
    },
    storyAdWrite:async data=>{
      try{return await storyAnalyzer.writeScript({options:{seconds:Number(data?.seconds)||10,reference:Boolean(data?.reference),aspect:String(data?.aspect||'16:9'),style:String(data?.style||''),character:String(data?.character||''),ad:data?.ad,tip:Boolean(data?.tip),tipTitle:String(data?.tipTitle||''),tipMinutes:Number(data?.tipMinutes)||2,tipLanguage:String(data?.tipLanguage||'vi'),tipKind:['plant','history'].includes(data?.tipKind)?data.tipKind:'tip',tipMotion:data?.tipMotion==='full'?'full':'gentle',tipPrompt:data?.tipPrompt==='vi'?'vi':'en',histLook:data?.histLook==='film'?'film':'cartoon'}});}
      finally{if(!starting&&!queue.active&&!flushingQuit&&main&&!main.isDestroyed()){main.show();main.focus();}}
    },
    storyAnalyzeCancel:async()=>{storyAnalyzer.cancel();return snapshot();},
    // Phông phụ đề do bạn tự thêm: sao chép vào thư mục dữ liệu của app, lần sau mở app tự nạp lại.
    storyFonts:async()=>listUserFonts(),
    storyAddFont:async()=>{
      const picked=await dialog.showOpenDialog(main,{title:ui('Chọn file phông chữ (.ttf, .otf, .woff, .woff2)','Choose a font file (.ttf, .otf, .woff, .woff2)'),properties:['openFile'],filters:[{name:ui('Phông chữ','Fonts'),extensions:['ttf','otf','woff','woff2']}]});
      if(picked.canceled||!picked.filePaths?.[0])return null;
      return addUserFont(picked.filePaths[0]);
    },
    // Thêm truyện mới thì dọn truyện cũ đã xong và đã xuất MP4 khỏi hàng đợi (clip đã tải vẫn nằm trong thư mục).
    storyClearDone:async data=>{
      const ids=(Array.isArray(data?.ids)?data.ids:[]).map(String).filter(Boolean).slice(0,200);
      if(ids.length)await queue.removeFinishedStories(ids);
      await save();notify();return snapshot();
    },
    storyFreeId:async data=>freeStoryId(String(data?.base||''),{output:settings.output,jobs:queue.jobs}),
    // Kiểu hình của ảnh tham chiếu đầu tiên ('flat2d' hoặc ''): app viết thẳng kiểu đó vào đầu mọi prompt kể chuyện (xem ref-look.cjs).
    storyRefLook:async data=>{const file=String(data?.file||'');if(!file)return '';try{await fs.access(file);}catch{return '';}return require('./ref-look.cjs').lookOfFile(nativeImage,file);},
    // Mở video của truyện (đúng truyện khi có storyId, không thì video vừa xuất); chưa có video thì mở thư mục KeChuyen/<truyện>.
    storyReveal:async data=>{
      const id=String(data?.storyId||''),st=storyService.status();
      const out=id?(settings.storyRuns?.[id]?.output||(st.storyId===id?st.output:'')):st.output;
      if(out&&await fs.stat(out).then(x=>x.isFile(),()=>false)){shell.showItemInFolder(out);return true;}
      if(id&&settings.output){const folder=storyFolder(settings.output,id);if(inside(path.join(settings.output,'KeChuyen'),folder)&&await fs.stat(folder).then(x=>x.isDirectory(),()=>false)){await shell.openPath(folder);return true;}}
      return false;
    },
    // «Xóa» một truyện đã tạo: bỏ mọi cảnh của truyện khỏi hàng đợi + bản ghi video; deleteFiles=true thì chuyển luôn thư mục KeChuyen/<truyện> (clip, ảnh, video ghép) vào Thùng rác.
    storyRemove:async data=>{
      const storyId=String(data?.storyId||'');
      if(!storyId)throw Error(ui('Không thấy truyện này.','This story was not found.'));
      if(stopping||merging||packaging||storyService.status().busy)throw Error(ui('Chờ xử lý hiện tại hoàn tất.','Wait for the current work to finish.'));
      const own=queue.jobs.filter(j=>j.kind==='story'&&j.storyId===storyId);
      if(!own.length&&!settings.storyRuns?.[storyId])throw Error(ui('Không thấy truyện này.','This story was not found.'));
      if(own.some(j=>j.status==='running'))throw Error(ui('Dừng hàng đợi trước khi xóa truyện đang được tạo.','Stop the queue before removing a story that is being made.'));
      for(const job of own){browsers.get(Number(job.account)-1)?.releasePage?.(job.id);if(job.trackerId)void dom(browsers.get(Number(job.account)-1),endTracking,{id:job.trackerId}).catch(()=>{});}
      await queue.removeStory('story',storyId);
      if(settings.storyRuns)delete settings.storyRuns[storyId];
      if(storyService.state.storyId===storyId)Object.assign(storyService.state,{output:'',srt:'',notes:[],storyId:'',error:'',progress:''});
      const trashed=data?.deleteFiles===true?await trashStoryFiles({ids:[storyId]}):0;
      await save();notify();
      return {...snapshot(),removed:{storyId,trashed}};
    },
    // «Tải video»: hộp «Lưu như…» để chọn nơi lưu một bản sao MP4 (kèm .srt cùng tên nếu có và chưa có file trùng).
    storySave:async()=>{
      const st=storyService.status(),out=st.output;if(!out)return false;
      const picked=await dialog.showSaveDialog(main,{title:ui('Tải video về','Save video'),defaultPath:path.join(app.getPath('downloads'),path.basename(out)),filters:[{name:'MP4',extensions:['mp4']}]});
      if(picked.canceled||!picked.filePath)return false;
      const dest=/\.mp4$/i.test(picked.filePath)?picked.filePath:picked.filePath+'.mp4';
      if(path.resolve(dest).toLowerCase()!==path.resolve(out).toLowerCase())await fs.copyFile(out,dest);
      let srt='';
      if(st.srt){const to=dest.replace(/\.mp4$/i,'.srt');try{await fs.copyFile(st.srt,to,fs.constants.COPYFILE_EXCL);srt=to;}catch{/* đã có file .srt trùng tên hoặc không đọc được: bỏ qua, không ghi đè */}}
      shell.showItemInFolder(dest);return{file:dest,srt};
    },
    language:async value=>{if(!['vi','en'].includes(value))throw Error('Unsupported language');settings.language=value;await save();notify();return snapshot();},
    testBrowsers,
    openOutput:async data=>{if(!settings.output)throw Error('Chọn thư mục lưu video trước.');const folder=data?.kind==='image'?imageDirectory():data?.kind==='story'?path.join(settings.output,'KeChuyen'):data?.kind==='restore'?path.join(settings.output,'DonNha'):data?.kind==='wild'?path.join(settings.output,'DongVat'):data?.kind==='pair'?path.join(settings.output,'SoSanh'):data?.kind==='maphist'?path.join(settings.output,'BanDo'):settings.output;await fs.mkdir(folder,{recursive:true});const error=await shell.openPath(folder);if(error)throw Error(error);},
    activateKey:async token=>{await licenseManager.activate(token);notify();return snapshot();},
    add: async data => { if (merging || packaging) throw Error('Chờ xử lý đầu ra xong trước khi thêm prompt.'); if(Array.isArray(data)&&data.some(j=>j?.kind==='restore'))await licenseManager.requireLongTerm(); if(!(Array.isArray(data)&&data.length&&data.every(j=>j?.kind==='image'||j?.kind==='story'||j?.kind==='restore')))invalidateOutputs(); await queue.add(data); return snapshot(); },
    retryDownload: async id=>{
      if(stopping||queue.active||merging||packaging||starting||resettingAccounts.size)throw Error('Chờ xử lý hiện tại hoàn tất.');
      invalidateOutputs();queue.recover(id,(job,signal)=>runJob(job,0,signal,{recover:true})).catch(e=>dialog.showErrorBox(ui('Lấy video đã tạo','Recover existing video'),e.message)).finally(notify);return snapshot();
    },
    // data: id (như cũ) hoặc {id, account}: account 1…n = tạo lại ở đúng tài khoản đó thay vì tài khoản cũ của cảnh.
    regenerate: async data=>{
      const id=String(data&&typeof data==='object'?data.id:data||''),want=data&&typeof data==='object'?Math.trunc(Number(data.account)||0):0;
      const job=queue.jobs.find(j=>j.id===id);
      const broken=Boolean(job)&&['failed','interrupted'].includes(job.status);
      if(!job||!(broken||(job.status==='completed'&&job.output)))throw Error('Chỉ tạo lại cảnh đã xong, bị lỗi hoặc bị gián đoạn.');
      if(resettingAccounts.size||stopping||merging||packaging||starting||testing||(!queue.active&&accountOperationBusy()))throw Error('Chờ hoặc dừng tác vụ hiện tại trước khi tạo lại.');
      if(want&&(want<1||want>settings.accountCount))throw Error('Chọn tài khoản từ 1 đến '+settings.accountCount+'. Muốn dùng tài khoản cao hơn, tăng «Chạy song song» trước.');
      if(!queue.active&&queue.gate(job)!=='ready')throw Error('Chưa có ảnh hoặc khung cuối cho cảnh này. Tạo xong cảnh tham chiếu trước rồi bấm Tạo lại.');
      const oldIndex=Math.max(0,Number(job.account||1)-1);
      if(want&&want!==Number(job.account||0)){job.account=want;delete job.avoidAccounts;delete job.wantAccount;}   // gắn cảnh sang tài khoản được chọn; «tránh» cũ không còn đúng nữa
      const only=want||queue.active?0:onlyAccount();
      if(only)job.account=only;
      const index=Math.max(0,Number(job.account||1)-1);if(only||(queue.active&&queue.only===index+1))validLoginAccount(index);else validAccount(index);
      // Cảnh dọn nhà đã loại khỏi video mà được tạo lại: bản mới là bản người dùng muốn dùng, đưa lại vào video.
      const reinclude=async()=>{const em=job.kind==='restore'?settings.restoreStories?.[job.storyId]:null;if(em?.excluded?.length){em.excluded=em.excluded.filter(n=>Number(n)!==Number(job.number));await save();}};
      // Cả lô đang chạy: không bắt người dùng dừng lô. Xếp lại đúng cảnh này, worker rảnh (đúng tab tài khoản cũ) nhặt ngay.
      if(queue.active){
        if(queue.kind&&job.kind!==queue.kind)throw Error('Hàng đợi đang chạy loại việc khác. Chờ xong hoặc dừng rồi tạo lại cảnh này.');
        if(!queue.only&&Number(job.account||0)>settings.accountCount)throw Error('Cảnh này gắn với tài khoản '+job.account+'. Chọn đủ tài khoản trước khi tạo lại.');
        await reinclude();
        if(job.kind==='video')invalidateOutputs();
        await queue.requeue(id);
        if(broken)browsers.get(oldIndex)?.releasePage?.(id);
        return snapshot();
      }
      const epoch=runEpoch;starting=true;notify();
      try{
        await licenseManager.ensureAllowed();await openMuse(index);
        if(epoch!==runEpoch||flushingQuit||stopping)return snapshot();
        await reinclude();
        queue.only=only;
        if(job.kind==='video')invalidateOutputs();queue.regenerate(id).catch(e=>dialog.showErrorBox(ui('Tạo lại','Regenerate'),e.message)).finally(notify);
      }finally{starting=false;notify();}
      return snapshot();
    },
    // Nút riêng trên thẻ cảnh đang chạy: 'skip' = dừng cảnh này (các cảnh khác chạy tiếp), 'again' = dừng rồi gửi lại ngay.
    cancelJob: async data => {
      const id=String(data?.id||''),mode=data?.mode==='again'||data?.mode==='other'?data.mode:'skip';
      if(stopping||merging||packaging)throw Error('Chờ xử lý hiện tại hoàn tất.');
      const job=queue.jobs.find(j=>j.id===id);
      if(!job||job.status!=='running')throw Error('Cảnh này không còn đang chạy.');
      if(mode==='other'&&queue.only)throw Error('Đang chọn «Chỉ TK '+queue.only+'». Đổi ô «Tạo bằng» sang Tự động để chuyển cảnh sang tài khoản khác.');
      if(mode==='other'&&settings.accountCount<2)throw Error('Cần chạy song song từ 2 tài khoản trở lên để chuyển cảnh sang tài khoản khác.');
      const want=mode==='other'?Math.trunc(Number(data?.account)||0):0;   // 0 = để hàng đợi tự chọn tài khoản khác
      if(want&&(want<1||want>settings.accountCount))throw Error('Chọn tài khoản từ 1 đến '+settings.accountCount+'.');
      if(want&&want===Number(job.account))throw Error('Cảnh này đang chạy ở TK '+want+'. Chọn tài khoản khác.');
      if(job.kind==='video')invalidateOutputs();
      const hold=remoteStopJob(job);
      await queue.cancelJob(id,mode,hold,null,want);
      browsers.get(Number(job.account)-1)?.releasePage?.(id);
      notify();return snapshot();
    },
    // Nút «Dừng cảnh này» trên thẻ cảnh đang CHỜ: giữ lại để sửa prompt / tạo lại sau, hàng đợi bỏ qua cảnh này.
    holdJob: async id => {
      if(stopping||merging||packaging)throw Error('Chờ xử lý hiện tại hoàn tất.');
      await queue.holdJob(String(id||''));
      notify();return snapshot();
    },
    // Thêm video làm tay cho một cảnh chưa xong (vd tạo ở tài khoản khác rồi tải lên): sao chép vào thư mục lưu, đặt tên theo số cảnh.
    attachVideo: async data => {
      const id=String(data?.id||'');
      if(stopping||merging||packaging)throw Error('Chờ xử lý hiện tại hoàn tất.');
      const find=()=>{const j=queue.jobs.find(x=>x.id===id);if(!j||j.kind==='image'||isPhoto(j))throw Error('Chỉ thêm video cho cảnh video.');if(j.status==='completed')throw Error('Cảnh này đã có video. Bấm «Tạo lại» nếu muốn làm lại.');return j;};
      find();
      if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
      const picked=await dialog.showOpenDialog(main,{title:ui('Chọn video của cảnh này (MP4 hoặc WebM)','Choose the video for this scene (MP4 or WebM)'),properties:['openFile'],filters:[{name:ui('Video MP4 / WebM','MP4 / WebM video'),extensions:['mp4','webm']}]});
      if(picked.canceled||!picked.filePaths?.[0])return snapshot();
      let job=find();
      if(isChained(job))await chainGate(licenseManager,job);
      const outputDir=jobFolder(job);
      await fs.mkdir(outputDir,{recursive:true});
      const temporary=path.join(outputDir,`.muse-${job.id}-${randomUUID().slice(0,8)}.part`);
      let target='';
      try{
        // Sao chép (không di chuyển) để file gốc của người dùng còn nguyên.
        await fs.copyFile(picked.filePaths[0],temporary,fs.constants.COPYFILE_EXCL);
        let format;
        try{format=await validateVideo(temporary);}catch{throw Error('File này không phải video MP4 / WebM hợp lệ hoặc bị hỏng. Chọn file khác.');}
        target=await saveOrderedOutput(temporary,outputDir,job,format.extension);
        job=find();
        if(job.status==='running'){
          // Cảnh còn đang chờ Muse: dừng ở Muse rồi mới thay bằng video đã chọn.
          const hold=remoteStopJob(job);
          await queue.cancelJob(id,'skip',hold);
          browsers.get(Number(job.account)-1)?.releasePage?.(id);
        }
        if(job.status==='failed'||job.status==='interrupted'){
          const browser=browsers.get(Number(job.account)-1);
          browser?.releasePage?.(id);
          if(browser&&job.trackerId)void dom(browser,endTracking,{id:job.trackerId}).catch(()=>{});
        }
        invalidateOutputs();
        const lastFrame=isChained(job)&&job.kind!=='pair'?await saveLastFrame(job,target):'';
        await queue.attachManual(id,target,{lastFrame});
      }catch(error){
        await fs.rm(temporary,{force:true}).catch(()=>{});
        if(target)await fs.rm(target,{force:true}).catch(()=>{});
        throw error;
      }
      notify();return snapshot();
    },
    editPrompt: async data => {
      const id=String(data?.id||''),prompt=String(data?.prompt??''),resend=data?.resend===true;
      if(stopping||merging||packaging)throw Error('Chờ xử lý hiện tại hoàn tất.');
      const job=queue.jobs.find(j=>j.id===id);
      if(!job)throw Error('Không tìm thấy cảnh này.');
      if(job.status==='running'){
        if(!resend)throw Error('Cảnh đang chạy. Chọn «Lưu và gửi lại ngay» để dừng rồi gửi prompt mới.');
        if(job.kind==='video')invalidateOutputs();
        await queue.cancelJob(id,'again',remoteStopJob(job),prompt);
      }else{
        const browser=browsers.get(Number(job.account)-1);
        await queue.editPrompt(id,prompt);
        if(resend&&['failed','interrupted'].includes(job.status)){if(job.kind==='video')invalidateOutputs();await queue.retry(id);browser?.releasePage?.(id);}
      }
      return snapshot();
    },
    // Kể chuyện thường: gắn lại câu «KHÓA HÌNH DẠNG NHÂN VẬT» vào prompt các cảnh CHƯA xong của một truyện (đang chờ / lỗi / bị gián đoạn) mà prompt thiếu câu đó.
    // Câu khóa chỉ được thêm lúc chia cảnh; ảnh nhân vật gắn sau đó thì ảnh vẫn gửi kèm nhưng prompt không nhắc, nên clip lúc 2D lúc người thật.
    // Mỗi cảnh tự biết có ảnh tham chiếu hay không (job.references); cảnh quảng cáo, mẹo, lịch sử không đụng tới.
    // includeDone: cảnh đã xong cũng được đổi prompt (video đã có giữ nguyên) để lần «Tạo lại» sau gửi đúng prompt mới (có câu kiểu hình).
    storyRelock: async data => {
      if(stopping||merging||packaging)throw Error('Chờ xử lý hiện tại hoàn tất.');
      const id=String(data?.storyId||'').replace(/[^\w-]/g,''),form=String(data?.form||''),refLook=String(data?.refLook||''),character=String(data?.character||''),includeDone=Boolean(data?.includeDone);
      if(!id)throw Error('Chọn truyện cần gắn khóa.');
      const storyPlan=require('./story-plan.js');
      const scope=queue.jobs.filter(j=>j.kind==='story'&&j.storyId===id&&!j.phase&&j.storyMode!=='ad');
      let changed=0,skipped=0;
      for(const job of scope){
        const done=job.status==='completed';
        if(!(['pending','failed','interrupted'].includes(job.status)||(done&&includeDone))){skipped++;continue;}
        const reference=Boolean(job.image)||(job.references||[]).length>0;
        let next;
        try{next=storyPlan.refreshPrompt(job.prompt,{reference,form,refLook,character,aspect:job.aspect||''});}catch{continue;}
        if(!next||next===job.prompt)continue;
        if(done)await queue.restylePrompt(job.id,next);else await queue.editPrompt(job.id,next);changed++;
      }
      return {...snapshot(),relocked:{changed,skipped,total:scope.length}};
    },
    retry: async id => { if (merging || packaging) throw Error('Đang xử lý đầu ra video.'); const target=queue.jobs.find(j=>j.id===id),browser=browsers.get(Number(target?.account)-1);if(target?.kind==='video')invalidateOutputs(); await queue.retry(id);browser?.releasePage?.(id); return snapshot(); },
    remove: async data => {   // data = id (cũ) hoặc {id, deleteFiles}. Kể chuyện: mặc định chuyển file vào Thùng rác (deleteFiles:false để giữ); tab khác: chỉ khi deleteFiles:true.
      if (merging || packaging) throw Error('Đang xử lý đầu ra video.');
      const id=typeof data==='string'?data:data?.id,deleteFiles=typeof data==='object'&&data?data.deleteFiles:undefined;
      const removed=queue.jobs.find(j=>j.id===id);if(removed?.kind==='video')invalidateOutputs(); await queue.remove(id);
      let trashed=0;
      if(removed?.kind==='story'){
        const more=queue.jobs.some(j=>j.kind==='story'&&j.storyId===removed.storyId);
        if(deleteFiles!==false){trashed=await trashStoryFiles(more?{files:[removed.output]}:{ids:[removed.storyId]});if(!more&&settings.storyRuns)delete settings.storyRuns[removed.storyId];}
      }
      else if(removed&&deleteFiles===true)trashed=await trashSaved({files:savedFilesOf(removed)});
      browsers.get(Number(removed?.account)-1)?.releasePage?.(id);if(removed?.trackerId)void dom(browsers.get(Number(removed.account)-1),endTracking,{id:removed.trackerId}).catch(()=>{});
      return {...snapshot(),removed:{trashed}};
    },
    browser: async index => { await openMuse(Number(index ?? 0)); userMuseAccount = Number(index ?? 0); return true; },
    diagnostics: async index=>{
      index=Number(index??0);validLoginAccount(index);const muse=browsers.get(index);assertMuse(muse);
      const jobs=queue.jobs.filter(j=>j.account===index+1).slice(-8);
      const structure=await dom(muse,chatDiagnostics,{jobs:jobs.map(j=>({id:j.id,prompt:j.lockedInput?.prompt||j.prompt,number:j.number,trackerId:j.trackerId||j.id})),composerSelector:settings.composer});
      const result=await dialog.showSaveDialog(main,{defaultPath:`Muse-chat-diagnostics-TK${index+1}.json`,filters:[{name:'Thông tin lỗi',extensions:['json']}]});
      if(result.canceled)return false;
      await atomic(result.filePath,{version:app.getVersion?.()||'0.7.1',account:index+1,jobs:jobs.map(j=>({id:j.id,title:j.title,number:j.number,status:j.status,stage:j.stage,error:j.error,submittedAt:j.submittedAt,remoteStop:j.remoteStop,trackerId:j.trackerId,echoKey:j.echoKey,echoMarker:j.echoMarker,acknowledgedAt:j.acknowledgedAt,promptHash:j.lockedInput?.promptHash,referenceHashes:j.lockedInput?.references.map(r=>r.sha256)})),structure});
      shell.showItemInFolder?.(result.filePath);return true;
    },
    logoutAccount: async index => {await logoutAccount(Number(index??0));return snapshot();},
    createAccount: async value => {
      const n=Math.trunc(Number(value)||0);
      if(n<0||n>MAX_ACCOUNTS)throw Error('Tài khoản không hợp lệ.');
      if(queue.active||starting||stopping)throw Error('Dừng hàng đợi rồi mới đổi tài khoản tạo.');
      settings.createAccount=n;queue.only=0;
      if(n){userMuseAccount=n-1;badMuseAccounts.delete(n-1);closedMuseAccounts.delete(n-1);queue.exhausted.delete(n);}
      await save();notify();return snapshot();
    },
    crewProgramStart,
    crewProgramOpen: async()=>{const out=settings.crewProgram?.outputFile;if(!out)throw Error('Chưa có video MP4.');await fs.access(out);shell.showItemInFolder(out);return true;},
    crewProgramStop: async()=>{if(crewProgramInFlight&&settings.crewProgram?.phase==='clips'){crewProgramStopRequested=true;if(queue.kind==='crew'&&queue.active)await stopAll();}return snapshot();},
    start: async data => {
      const kind=data?.kind==='image'?'image':data?.kind==='story'?'story':data?.kind==='restore'?'restore':data?.kind==='wild'?'wild':data?.kind==='pair'?'pair':data?.kind==='crew'?'crew':'video';
      const scope=kind==='crew'?String(data?.storyId||''):'';
      if(kind==='crew'&&(!crewProgramInFlight||!scope||scope!==settings.crewProgram?.id))throw Error('Mở mục Kíp lái & bảng điểm để tạo chương trình.');
      if(crewProgramInFlight&&kind!=='crew')throw Error('Đang làm chương trình kíp lái.');
      if(merging || packaging) throw Error('Đang xử lý đầu ra video.');
      if(storyAnalyzer?.busy) throw Error('Muse đang phân tích câu chuyện. Chờ xong hoặc bấm Dừng phân tích.');
      if(wildWriter?.busy||pairWriter?.busy) throw Error('Muse đang viết kịch bản phim. Chờ xong hoặc bấm Dừng.');
      if(resettingAccounts.size) throw Error('Chờ đăng xuất tài khoản hoàn tất trước khi chạy.');
            if(queue.active || starting || stopping) return snapshot();
      const epoch=runEpoch;starting=true;startError='';notify();
      try {
        if(testing){probeController?.abort();await Promise.allSettled([...probeMutations]);await probeSettled;}
        if(epoch!==runEpoch || flushingQuit)return snapshot();
        if(kind==='restore'||kind==='wild'||kind==='pair'){{const open=queue.jobs.filter(j=>j.kind===kind&&!['done','completed'].includes(j.status));if(kind==='wild'&&open.some(j=>isToonId(j.storyId)))await licenseManager.requireLifetime();else await pairGate(licenseManager,kind==='pair'&&open.length&&open.every(j=>j.mode==='gear')?'gear':'life');}await checkTools(settings.ffmpeg).catch(()=>{throw Error((kind==='wild'?'Tab «Động vật hoang dã»':kind==='pair'?'Tab «So sánh song song»':'Tab «Dọn nhà · Sinh tồn»')+' cần FFmpeg để nối cảnh và dựng video. Chọn file ffmpeg (cùng thư mục với ffprobe) ở «Kết nối & cài đặt».');});}
        else await licenseManager.ensureAllowed();
        if(epoch!==runEpoch || flushingQuit)return snapshot();
        const pendingRestore=kind==='restore'?queue.jobs.filter(j=>j.kind==='restore'&&j.status!=='completed'):[];
        const flowMode=pendingRestore.some(j=>j.provider==='flow');
        const thumbOnly=pendingRestore.length>0&&pendingRestore.every(j=>j.phase==='image'&&j.number>=restorePlan.THUMB_NUMBER);   // chỉ còn việc tạo thumbnail: mở 1 trình duyệt là đủ
        if(flowMode&&pendingRestore.some(j=>j.provider!=='flow'))throw Error('Hàng đợi đang có cảnh chạy bằng Flow lẫn cảnh chạy bằng Muse. Chạy xong hoặc xóa một loại trước.');
        const only=flowMode?0:onlyAccount();
        if(flowMode){await ensureFlowBrowser();if(epoch!==runEpoch||flushingQuit)return snapshot();}
        else await Promise.all((only?[only-1]:Array.from({length:thumbOnly?1:settings.accountCount},(_,i)=>i)).map(async index=>{
          if(epoch!==runEpoch||flushingQuit)return;
          if(opening.has(index))await opening.get(index);
          const browser=browsers.get(index);if(!browser||browser.isDestroyed()||!browser.museStarted)await openMuse(index);
          if(epoch!==runEpoch||flushingQuit)return;assertMuse(browsers.get(index));
        }));
        if(epoch!==runEpoch||flushingQuit)return snapshot();
        if(settings.autoMerge&&kind==='video') await checkTools(settings.ffmpeg);
        if(epoch!==runEpoch || flushingQuit || queue.active || merging || packaging || resettingAccounts.size) return snapshot();
        const unavailable=!only&&queue.jobs.find(j=>j.kind===kind&&(!scope||j.storyId===scope)&&j.account>settings.accountCount&&(['failed','interrupted'].includes(j.status)||j.resumeMode));
        if(unavailable)throw Error('Cảnh đang dở gắn với tài khoản '+unavailable.account+'. Chọn đủ tài khoản trước khi Tiếp tục.');
        queue.prepareResume(kind,{storyId:scope});
        if(!data?.auto){queue.exhausted.clear();badMuseAccounts.clear();}   // người dùng bấm chạy tay: thử lại mọi tài khoản, kể cả tài khoản đang nghỉ
        queue.only=only;
        queue.concurrency=flowMode?settings.flowParallel:only||thumbOnly?1:settings.dispatchMode==='parallel'?settings.accountCount:1;
        if(kind==='restore'&&queue.concurrency>1){try{const n=await resegmentRestore(queue.concurrency);if(n)notify();}catch{}}
        // Đang chạy mà có ô rảnh (đoạn của ô đó đã xong, đoạn khác còn dài): chia nốt phần còn lại của đoạn dài cho ô rảnh, để các ô «xoay vòng» sang chỗ còn việc.
        clearTimeout(rebalanceTimer);rebalanceTimer=null;const rebalanceNow=++rebalanceEpoch;
        if(kind==='restore'&&queue.concurrency>1){
          const lane=queue.concurrency;
          const tick=async()=>{
            rebalanceTimer=null;
            if(rebalanceNow!==rebalanceEpoch||!queue.active||queue.paused||flushingQuit)return;
            if(!rebalancing&&queue.jobs.filter(j=>j.kind==='restore'&&j.status==='running').length<lane){
              rebalancing=true;
              try{const n=await resegmentRestore(lane);if(n)notify();}catch{}finally{rebalancing=false;}
            }
            if(rebalanceNow===rebalanceEpoch&&queue.active&&!queue.paused&&!flushingQuit&&!stopping)rebalanceTimer=setTimeout(tick,15000);
          };
          rebalanceTimer=setTimeout(tick,15000);
        }
        queue.start(kind,{storyId:scope}).then(async()=>{
          clearTimeout(rebalanceTimer);rebalanceTimer=null;if(rebalanceNow===rebalanceEpoch)rebalanceEpoch++;
          const videos=queue.jobs.filter(j=>j.kind==='video');
          if(kind==='video' && !queue.paused && videos.length && videos.every(j=>j.status==='completed')) {
            if(settings.autoMerge) await mergeProject();else if(settings.autoPackage) await packageProject();
          }
          if(kind==='crew') await crewFinish(scope);
          if(kind==='restore' && !queue.paused && !flushingQuit) await buildRestoreStories({auto:true});
          if(kind==='restore' && queue.paused && !flushingQuit){ void restoreAutoRetry({retry:id=>handlers.retry(id),start:()=>handlers.start({kind:'restore',auto:true})}); restoreQuotaResume(); }
          if(kind==='wild' && !queue.paused && !flushingQuit) await buildWildStories({auto:true});
          if(kind==='wild' && queue.paused && !flushingQuit){ void restoreAutoRetry({kind:'wild',retry:id=>handlers.retry(id),start:()=>handlers.start({kind:'wild',auto:true})}); restoreQuotaResume('wild'); }
          if(kind==='pair' && !queue.paused && !flushingQuit) await buildPairStories({auto:true});
          if(kind==='pair' && queue.paused && !flushingQuit){ void restoreAutoRetry({kind:'pair',retry:id=>handlers.retry(id),start:()=>handlers.start({kind:'pair',auto:true})}); restoreQuotaResume('pair'); }
        }).catch(async e=>{
          if(kind==='crew'){
            crewProgramInFlight=false;
            if(settings.crewProgram?.id===scope){Object.assign(settings.crewProgram,{phase:'error',error:e.message});await save().catch(()=>{});}
          }
          dialog.showErrorBox(ui('Lỗi xử lý hàng đợi','Queue processing error'),e.message);
        }).finally(notify);
        return snapshot();
      } catch(e){startError=e.message;throw e;} finally {if(epoch===runEpoch)starting=false;notify();}
    },
    // Tab «Dọn nhà · Sinh tồn»: thêm các cảnh (đã lập sẵn ở giao diện), nhớ cách dựng video, rồi tự chạy nếu được chọn.
    restoreCreate: async data => {
      if(merging||packaging)throw Error('Chờ xử lý đầu ra xong trước khi thêm cảnh.');
      await licenseManager.requireLongTerm();
      if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
      const jobs=Array.isArray(data?.jobs)?JSON.parse(JSON.stringify(data.jobs)):[];
      if(!jobs.length||jobs.length>1000||jobs.some(j=>!j||j.kind!=='restore'||typeof j.prompt!=='string'))throw Error('Không có cảnh hợp lệ để thêm.');
      const meta=data?.meta||{};
      const storyId=await freeRestoreId(String(data?.idBase||'DonNha'));
      const folder=restoreFolder(settings.output,storyId);
      // Ảnh gốc của người dùng: sao chép vào thư mục video để xóa / đổi tên ảnh sau này không làm hỏng các cảnh sau.
      const photos=new Map();
      for(const j of jobs)for(const r of j.refList||[])if(r?.file&&!photos.has(r.file)){
        if(typeof r.file!=='string'||!/\.(png|jpe?g|webp)$/i.test(r.file))throw Error('Ảnh gốc phải là PNG, JPG hoặc WEBP.');
        const stat=await fs.stat(r.file).catch(()=>null);
        const limit=j.provider==='flow'?60:32;
        if(!stat?.isFile()||stat.size>limit*1024*1024)throw Error('Không đọc được ảnh tham chiếu (hoặc ảnh lớn hơn '+limit+' MB).');
        await fs.mkdir(path.join(folder,'anh'),{recursive:true});
        // The first source keeps its legacy filename; every additional source gets its own file.
        const copy=path.join(folder,'anh',(photos.size?'000-tham-chieu-'+(photos.size+1):'000-goc')+path.extname(r.file).toLowerCase());
        await fs.copyFile(r.file,copy);photos.set(r.file,copy);
      }
      for(const j of jobs){j.storyId=storyId;for(const r of j.refList||[])if(r?.file)r.file=photos.get(r.file);}
      for(const j of jobs){const refs=(j.refList||[]).filter(r=>r.file).map(r=>r.file);if(refs.length&&!j.needs?.length)j.references=refs;}
      let music='';
      if(typeof meta.music==='string'&&meta.music){
        if(!MUSIC_EXT.has(path.extname(meta.music).toLowerCase())||!(await fs.stat(meta.music).catch(()=>null))?.isFile())throw Error('Không đọc được tệp nhạc nền.');
        await fs.mkdir(folder,{recursive:true});
        music=path.join(folder,'nhac-nen'+path.extname(meta.music).toLowerCase());await fs.copyFile(meta.music,music);
      }
      const all=settings.restoreStories||(settings.restoreStories={});
      all[storyId]={name:String(meta.name||storyId).slice(0,120),aspect:['16:9','9:16'].includes(meta.aspect)?meta.aspect:'16:9',music,seams:Array.isArray(meta.seams)?meta.seams.map(Number).filter(n=>Number.isInteger(n)&&n>0&&n<1000).slice(0,20):[],auto:meta.auto!==false,theme:String(meta.theme||'').slice(0,40),parallel:Number(meta.parallel)>0?Math.min(10,Math.round(Number(meta.parallel))):0,createdAt:Date.now()};
      for(const id of Object.keys(all).slice(0,Math.max(0,Object.keys(all).length-40)))delete all[id];
      await queue.add(jobs);
      await save();notify();
      let startError2='';
      if(all[storyId].auto&&!queue.active&&!starting){try{await handlers.start({kind:'restore'});}catch(e){startError2=e.message;}}
      return {storyId,startError:startError2};
    },
    // Dựng (lại) video từ các cảnh đã xong, ví dụ sau khi «Tạo lại» một cảnh.
    restoreBuild: async data => {
      if(queue.active||starting||merging||packaging||restoreState.busy)throw Error('Chờ xử lý hiện tại hoàn tất.');
      const meta=settings.restoreStories?.[String(data?.storyId||'')];
      if(!meta)throw Error('Không thấy video này.');
      if(typeof data?.music==='string'&&(data.music===''||MUSIC_EXT.has(path.extname(data.music).toLowerCase()))){
        if(data.music){if(!(await fs.stat(data.music).catch(()=>null))?.isFile())throw Error('Không đọc được tệp nhạc nền.');
          const copy=path.join(restoreFolder(settings.output,data.storyId),'nhac-nen'+path.extname(data.music).toLowerCase());await fs.mkdir(path.dirname(copy),{recursive:true});await fs.copyFile(data.music,copy);meta.music=copy;}
        else meta.music='';
      }
      await buildRestoreStory(String(data.storyId));
      return snapshot();
    },
    // «Bỏ khỏi video» / «Đưa lại vào video»: cảnh sai đồ vật hoặc hành động thì loại khỏi bản dựng; bấm «Dựng lại video» để áp dụng.
    restoreExclude: async data => {
      const storyId=String(data?.storyId||''),number=Number(data?.number),meta=settings.restoreStories?.[storyId];
      if(!meta)throw Error(ui('Không thấy video này.','This video was not found.'));
      if(queue.active||starting||merging||packaging||restoreState.busy)throw Error(ui('Chờ xử lý hiện tại hoàn tất.','Wait for the current work to finish.'));
      const clips=restoreClips(storyId);
      if(!clips.some(j=>Number(j.number)===number))throw Error(ui('Không thấy cảnh này.','This scene was not found.'));
      const set=new Set((meta.excluded||[]).map(Number));
      if(data?.exclude===false)set.delete(number);
      else{
        set.add(number);
        if(clips.every(j=>set.has(Number(j.number))))throw Error(ui('Phải giữ lại ít nhất một cảnh trong video.','Keep at least one scene in the video.'));
      }
      meta.excluded=[...set].sort((a,b)=>a-b);
      await save();notify();return snapshot();
    },
    // «Xóa»: bỏ video (mọi cảnh, ảnh khung, thumbnail) khỏi danh sách. deleteFiles=true thì chuyển luôn file đã tự lưu về máy vào Thùng rác.
    restoreRemove: async data => {
      const storyId=String(data?.storyId||'');
      if(!storyId)throw Error(ui('Không thấy video này.','This video was not found.'));
      if(stopping||merging||packaging||restoreState.busy)throw Error(ui('Chờ xử lý hiện tại hoàn tất.','Wait for the current work to finish.'));
      const own=queue.jobs.filter(j=>j.kind==='restore'&&j.storyId===storyId);
      if(!own.length&&!settings.restoreStories?.[storyId])throw Error(ui('Không thấy video này.','This video was not found.'));
      if(own.some(j=>j.status==='running'))throw Error(ui('Dừng hàng đợi trước khi xóa video đang được tạo.','Stop the queue before removing a video that is being made.'));
      for(const job of own){browsers.get(Number(job.account)-1)?.releasePage?.(job.id);if(job.trackerId)void dom(browsers.get(Number(job.account)-1),endTracking,{id:job.trackerId}).catch(()=>{});}
      await queue.removeStory('restore',storyId);
      if(settings.restoreStories)delete settings.restoreStories[storyId];
      const trashed=data?.deleteFiles===true?await trashRestoreFolder(storyId):false;
      await save();notify();
      return {...snapshot(),removed:{storyId,trashed}};
    },
    // «Lưu video…»: hộp «Lưu như…» để chọn nơi lưu và đặt tên cho bản sao MP4 hoàn chỉnh.
    restoreSave: async data => {
      const out=settings.restoreStories?.[String(data?.storyId||'')]?.output;
      if(!out||!await fs.stat(out).then(s=>s.isFile(),()=>false))throw Error(ui('Chưa có video hoàn chỉnh để lưu.','There is no finished video to save yet.'));
      const picked=await dialog.showSaveDialog(main,{title:ui('Lưu video về','Save video'),defaultPath:path.join(app.getPath('downloads'),path.basename(out)),filters:[{name:'MP4',extensions:['mp4']}]});
      if(picked.canceled||!picked.filePath)return false;
      const dest=/\.mp4$/i.test(picked.filePath)?picked.filePath:picked.filePath+'.mp4';
      if(path.resolve(dest).toLowerCase()!==path.resolve(out).toLowerCase())await fs.copyFile(out,dest);
      shell.showItemInFolder(dest);return{file:dest};
    },
    // «Tạo thumbnail 16:9»: gửi prompt cho Muse vẽ ảnh thumbnail «trước / sau» từ ảnh gốc và khung cuối của video (việc ảnh số THUMB_NUMBER trong hàng đợi).
    restoreThumb: async data => {
      const storyId=String(data?.storyId||''),meta=settings.restoreStories?.[storyId];
      if(!meta)throw Error(ui('Không thấy video này.','This video was not found.'));
      if(queue.active||starting||merging||packaging||restoreState.busy)throw Error(ui('Chờ xử lý hiện tại hoàn tất.','Wait for the current work to finish.'));
      const clips=restoreClips(storyId);
      if(!restoreDone(clips))throw Error(ui('Chỉ tạo thumbnail khi mọi cảnh đã xong.','Create the thumbnail once every scene is done.'));
      const exists=async f=>Boolean(f)&&await fs.stat(f).then(x=>x.isFile()&&x.size>0,()=>false);
      let before=clips[0].references?.[0]||clips[0].refList?.find(r=>r.file)?.file||'';
      if(!await exists(before)){const base=queue.jobs.find(j=>j.kind==='restore'&&j.storyId===storyId&&j.phase==='image'&&j.number===1);before=base?.output||'';}
      if(!await exists(before))throw Error(ui('Không thấy ảnh gốc của video này để làm ảnh «trước».','The original photo of this video is missing, so there is no “before” picture.'));
      const last=restorePlanOf(storyId,meta).used.at(-1)||clips[clips.length-1];let after=last.lastFrame||'';   // khung cuối của cảnh cuối cùng THỰC SỰ có trong video
      if(!await exists(after))after=await extractLastFrame({ffmpeg:settings.ffmpeg,clip:last.output,out:path.join(restoreFolder(settings.output,storyId),'thumb-sau.png')});
      const old=queue.jobs.find(j=>j.kind==='restore'&&j.storyId===storyId&&j.phase==='image'&&j.number===restorePlan.THUMB_NUMBER);
      if(old)await queue.remove(old.id);
      await queue.add([{kind:'restore',storyId,phase:'image',number:restorePlan.THUMB_NUMBER,title:'Thumbnail 16:9',prompt:restorePlan.thumbnailPrompt({title:meta.name,lang:settings.language==='en'?'en':'vi',meal:Boolean(restorePlan.themeOf(meta.theme).meal)}),references:[before,after],refList:[{file:before},{file:after}],needs:[]}]);
      await save();notify();
      await handlers.start({kind:'restore'});
      return snapshot();
    },
    // «Lưu thumbnail…»: hộp «Lưu như…» để chọn nơi lưu bản sao ảnh thumbnail.
    restoreThumbSave: async data => {
      const job=queue.jobs.find(j=>j.kind==='restore'&&j.storyId===String(data?.storyId||'')&&j.phase==='image'&&j.number===restorePlan.THUMB_NUMBER);
      const out=job?.status==='completed'?job.output:'';
      if(!out||!await fs.stat(out).then(s=>s.isFile(),()=>false))throw Error(ui('Chưa có ảnh thumbnail để lưu.','There is no thumbnail to save yet.'));
      const ext=path.extname(out).toLowerCase()||'.png',name=(settings.restoreStories?.[job.storyId]?.name||job.storyId).replace(/[\\/:*?"<>|]+/g,' ').trim().slice(0,60)||'thumbnail';
      const picked=await dialog.showSaveDialog(main,{title:ui('Lưu thumbnail về','Save thumbnail'),defaultPath:path.join(app.getPath('downloads'),name+' - thumbnail'+ext),filters:[{name:ui('Ảnh','Image'),extensions:[ext.slice(1)]}]});
      if(picked.canceled||!picked.filePath)return false;
      const dest=path.extname(picked.filePath).toLowerCase()===ext?picked.filePath:picked.filePath+ext;
      if(path.resolve(dest).toLowerCase()!==path.resolve(out).toLowerCase())await fs.copyFile(out,dest);
      shell.showItemInFolder(dest);return{file:dest};
    },
    // Tab «Bản đồ lịch sử»: gõ chủ đề (auto=true: làm tất cả, false: chỉ soạn kịch bản để xem và sửa). Trả về ngay, theo dõi qua state.maphist.
    mapMake: async data => {
      await mapChecks();
      if(queue.active||starting)throw Error('Hàng đợi đang chạy. Dừng hàng đợi trước khi làm video bản đồ.');
      const all=mapRuns(),resumeId=String(data?.resumeId||'');
      let runId;
      if(resumeId&&all[resumeId]&&['draft','writing'].includes(all[resumeId].status)){runId=resumeId;Object.assign(all[runId],{voice:pickMapVoice(data?.voice||all[runId].voice,all[runId].language),workers:mapPlan.options({workers:data?.workers}).workers,tempo:all[runId].tempo,music:mapMusicOf(data?.music??all[runId].music)});}
      else{
        const config=mapPlan.options(data);
        const bad=mapPlan.problems(config);
        if(bad.length)throw Error(bad[0]);
        const voice=pickMapVoice(config.voice,config.language);
        const base=(config.topic||'Tu-chon').normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/đ/gi,'d').replace(/[^A-Za-z0-9]+/g,'-').slice(0,30);
        runId=await freeStoryId(base,{output:settings.output,jobs:[],folderOf:mapFolder,fallback:'BanDo'});
        const group=mapPlan.categoryOf(config.category);
        all[runId]={name:config.topic||(group?'Muse tự chọn: '+group.label:'Muse tự chọn chủ đề'),topic:config.topic,category:config.topic?'':config.category,minutes:config.minutes,country:config.country,language:config.language,theme:config.theme,storyMode:config.storyMode,voice,tempo:config.tempo,music:mapMusicOf(config.music),musicVolume:config.musicVolume,workers:config.workers,aspect:config.aspect,chibi:config.chibi,photos:config.photos,status:'writing',createdAt:Date.now(),error:''};
        for(const id of Object.keys(all).slice(0,Math.max(0,Object.keys(all).length-40)))delete all[id];
      }
      await fs.mkdir(mapFolder(settings.output,runId),{recursive:true});
      await save();notify();
      void runMapWrite(runId,{auto:data?.auto!==false});
      return {runId};
    },
    mapCancel: async()=>{mapWriter?.cancel();mapService?.cancel();mapBuildAbort?.abort();return snapshot();},
    // Tab «Zoom khoa học»: video phóng to qua các thang đo, vẽ bằng WebGL trong cửa sổ ẩn (không dùng AI, không tổng hợp âm thanh).
    zoomMake: async data => {
      if(merging||packaging)throw Error('Chờ xử lý đầu ra xong trước khi làm video zoom.');
      if(zoomService.busy||tipsService?.busy||vmeoService?.busy||mapState.busy||mapWriter?.busy||mapService?.busy||lifeFeature?.busy)throw Error('Đang làm một video khác, chờ xong hoặc bấm Dừng.');
      if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
      await licenseManager.requireLongTerm();
      await checkTools(settings.ffmpeg).catch(()=>{throw Error('Tab «Zoom khoa học» cần FFmpeg để dựng video. Chọn file ffmpeg (cùng thư mục với ffprobe) ở «Kết nối & cài đặt».');});
      const config=zoomPlan.options({...data?.config,music:data?.config?.music?mapMusicOf(data.config.music):''});
      const dir=path.join(settings.output,ZOOM_FOLDER);
      void zoomService.make({dir,name:String(data?.name||'').slice(0,120),config}).then(async r=>{settings.zoomLast={output:r.output,seconds:r.seconds,aspect:r.aspect,silent:r.silent,at:Date.now()};await save();notify();},()=>{});
      return snapshot();
    },
    zoomCancel: async()=>{zoomService?.cancel();return snapshot();},
    // Tab «Video mẹo kiểu hôm qua»
    vmeoPacks: async()=>(await vmeoService.packs()).map(p=>({id:p.id,title:p.title,titleVi:p.titleVi,tips:p.tips})),
    vmeoMake: async data=>{
      if(vmeoService.busy||tipsService?.busy)throw Error('Đang dựng một video mẹo, chờ xong hoặc bấm Dừng.');
      if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
      await licenseManager.requireLongTerm();
      void vmeoService.make({pack:String(data?.pack||''),long:data?.long!==false,shorts:Array.isArray(data?.shorts)?data.shorts.map(String).slice(0,50):[],workers:Number(data?.workers)||0}).then(async r=>{settings.vmeoLast=r;await save();notify();},()=>{});
      return snapshot();
    },
    vmeoMuse: async data=>{
      if(vmeoService.busy||tipsService?.busy)throw Error('Đang dựng một video mẹo, chờ xong hoặc bấm Dừng.');
      if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
      await licenseManager.requireLongTerm();
      if(!voiceService.status()?.ready?.chatterbox)throw Error('Cần cài Chatterbox để đọc lời tiếng Anh. Bấm «Cài Chatterbox» ngay trong tab này trước.');
      const o=data?.options||{};
      void vmeoService.makeMuse({options:{genre:String(o.genre||'woodworking'),count:Number(o.count)||10,units:o.units==='in'?'in':'cm',topic:String(o.topic||'').slice(0,200),avoid:Array.isArray(settings.tipsMuseDone)?settings.tipsMuseDone:[]},
        long:data?.long!==false,shorts:data?.shorts!==false,workers:Number(data?.workers)||0,again:Boolean(data?.again)})
        .then(async r=>{settings.vmeoLast=r;try{const ol=JSON.parse(await fs.readFile(path.join(r.dir,'outline.json'),'utf8'));settings.tipsMuseDone=[...(settings.tipsMuseDone||[]),...ol.tips.map(t=>t.title)].slice(-80);}catch{}await save();notify();},()=>{});
      return snapshot();
    },
    vmeoSetupVoice: async()=>{voiceService.setupChatterbox().catch(()=>{}).finally(notify);notify();return snapshot();},
    vmeoCancel: async()=>{vmeoService?.cancel();vmeoWriter?.cancel();return snapshot();},
    vmeoReveal: async data=>{
      if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
      const folder=data?.pack==='muse'&&settings.tipsMuseDir?settings.tipsMuseDir:path.join(settings.output,VMEO_FOLDER,String(data?.pack||settings.vmeoLast?.dir&&path.basename(settings.vmeoLast.dir)||'').replace(/[^\w-]/g,''));await fs.mkdir(folder,{recursive:true});
      const error=await shell.openPath(folder);if(error)throw Error(error);return true;
    },
    // Muse vẽ ảnh bìa trong trình tích hợp theo lệnh vẽ (PROMPT 01…) và ảnh mẫu 01.jpg… của bộ mẹo; mỗi ảnh một lượt vẽ. Chạy nền, báo tiến độ trong state.tips.thumbs.
    vmeoThumbs: async data=>{
      if(vmeoThumbState?.busy)throw Error('Muse đang vẽ ảnh bìa, chờ xong rồi bấm lại.');
      if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
      const kind=data?.kind==='9x16'?'9x16':'16x9',muse=data?.pack==='muse';
      if(muse&&!settings.tipsMuseDir)throw Error('Chưa có video Muse tự nghĩ. Bấm «Muse tự viết mẹo và dựng video» trước.');
      if(muse&&!vmeoHasVideo(settings.tipsMuseDir))throw Error('Dựng xong video rồi mới vẽ ảnh bìa. Bấm «Làm tiếp video dang dở» để dựng video trước.');
      const packs=muse?[]:await vmeoService.packs(),pack=muse?{id:'',dir:settings.tipsMuseDir}:packs.find(p=>p.id===String(data?.pack||''))||packs[0];
      if(!pack)throw Error('Bản này chưa kèm bộ mẹo nào.');
      const src=muse?path.join(pack.dir,'anh-bia-lenh-ve',kind):path.join(pack.dir,'thumbs',kind);
      const text=await fs.readFile(path.join(src,'prompts.txt'),'utf8').catch(()=>'');
      const items=[...text.matchAll(/PROMPT\s+(\d+)\s*\n([\s\S]*?)(?=\n\s*PROMPT\s+\d+|$)/g)].map(m=>({n:m[1],prompt:m[2].trim()})).filter(x=>x.prompt);
      if(!items.length)throw Error('Bộ mẹo này chưa có lệnh vẽ ảnh bìa.');
      const dir=muse?path.join(pack.dir,'anh-bia',kind):path.join(settings.output,VMEO_FOLDER,pack.id,'anh-bia',kind);
      vmeoThumbState={busy:true,message:`Muse đang vẽ ảnh bìa 1/${items.length}…`};notify();
      void (async()=>{let ok=0,fail='';for(const [i,it] of items.entries()){vmeoThumbState={busy:true,message:`Muse đang vẽ ảnh bìa ${i+1}/${items.length} (mỗi ảnh khoảng 1–3 phút)…`};notify();
        const ref=path.join(src,`${it.n}.jpg`);
        try{await museImageFile({prompt:it.prompt,references:await fs.stat(ref).then(()=>[ref],()=>[]),dir,name:`anh-bia-${it.n}`});ok++;}catch(e){fail=e.message;if(/Hàng đợi Muse đang chạy|chưa vẽ được ảnh bìa/.test(fail))break;}}
        vmeoThumbState={busy:false,message:ok===items.length?`Muse đã vẽ xong ${ok} ảnh bìa, lưu trong thư mục «anh-bia/${kind}» cạnh video.`:`Muse vẽ được ${ok}/${items.length} ảnh bìa. Lỗi: ${fail}`};notify();})();
      return {message:vmeoThumbState.message};
    },
    zoomReveal: async()=>{
      const out=settings.zoomLast?.output;
      if(out&&await fs.stat(out).then(x=>x.isFile(),()=>false)){shell.showItemInFolder(out);return true;}
      if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
      const folder=path.join(settings.output,ZOOM_FOLDER);await fs.mkdir(folder,{recursive:true});
      const error=await shell.openPath(folder);if(error)throw Error(error);
      return true;
    },
    // Tab «Mẹo mộc 3D»: một nút → Muse tự nghĩ bài → video dài 16:9 + Shorts 9:16.
    tipsMake: async data => {
      if(merging||packaging)throw Error('Chờ xử lý đầu ra xong trước khi làm video mẹo.');
      if(tipsService.busy||vmeoService?.busy||zoomService.busy||mapState.busy||mapWriter?.busy||mapService?.busy||lifeFeature?.busy)throw Error('Đang làm một video khác, chờ xong hoặc bấm Dừng.');
      if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
      await licenseManager.requireLongTerm();
      const resumeDir=data?.resume?String(settings.tipsLast?.dir||''):'';
      if(data?.resume&&!resumeDir)throw Error('Không có video dang dở để làm tiếp.');
      const keep=async(dir,extra)=>{if(!dir)return;settings.tipsLast={dir,done:false,outputs:[],at:Date.now(),...extra};await save();notify();};
      void tipsService.make({root:path.join(settings.output,TIPS_FOLDER),options:data?.options||{},resumeDir,avoid:settings.tipsTitles||[],onProject:dir=>keep(dir)})
        .then(async r=>{settings.tipsTitles=[...new Set([...(settings.tipsTitles||[]),...r.titles])].slice(-300);await keep(r.dir,{done:true,outputs:r.outputs});},
          async()=>{const s=tipsService.status();await keep(s.dir,{outputs:s.outputs});})
        .catch(()=>{});
      return snapshot();
    },
    // «Muse vẽ ảnh bìa»: vẽ (lại) ảnh bìa cho video mẹo vừa làm, không dựng lại video.
    tipsThumb: async()=>{
      if(tipsService.busy||vmeoService?.busy||zoomService.busy||mapState.busy||mapWriter?.busy||mapService?.busy||lifeFeature?.busy)throw Error('Đang làm một video khác, chờ xong hoặc bấm Dừng.');
      const dir=String(settings.tipsLast?.dir||'');
      if(!dir)throw Error('Chưa có video mẹo để vẽ ảnh bìa.');
      await licenseManager.requireLongTerm();
      void tipsService.thumbs({dir}).catch(()=>{});
      return snapshot();
    },
    tipsCancel: async()=>{tipsService?.cancel();return snapshot();},
    tipsReveal: async()=>{
      const dir=settings.tipsLast?.dir||(settings.output&&path.join(settings.output,TIPS_FOLDER));
      if(!dir)throw Error('Chọn thư mục lưu video trước.');
      if(!await fs.stat(dir).then(x=>x.isDirectory(),()=>false))await fs.mkdir(dir,{recursive:true});
      const error=await shell.openPath(dir);if(error)throw Error(error);
      return true;
    },
    // Đọc kịch bản đã lưu để sửa: trả về bản chuẩn hóa + danh sách chỗ cần sửa (vùng không khớp bản đồ, thiếu lời đọc…).
    mapScript: async data => {
      const id=String(data?.runId||''),meta=mapRuns()[id];
      if(!meta)throw Error('Không thấy video này.');
      const raw=await readJsonFile(mapScriptFile(id));
      if(!raw)return {script:null,issues:[],meta};
      const {script,issues}=mapPlan.normalizeScript(raw,await ensureMapGeo());
      return {script,issues:issues.map(x=>String(x.text||x)),meta};
    },
    // Video dựng bằng bản cũ chưa có «gói đăng YouTube»: lập từ kịch bản đã lưu để tiêu đề đúng với bài (chương cần dựng lại mới có giờ thật).
    mapPublish: async data => {
      const id=String(data?.runId||''),meta=mapRuns()[id];
      if(!meta)throw Error('Không thấy video này.');
      const raw=await readJsonFile(mapScriptFile(id));
      if(!raw)throw Error('Chưa có kịch bản của video này.');
      if(meta.publish?.title&&meta.publish.titles)return {publish:meta.publish};
      const {script}=mapPlan.normalizeScript(raw,await ensureMapGeo());
      const pack=mapPlan.publishPack(script,null,{seconds:meta.seconds});
      if(meta.publish?.title){
        // Gói đăng của bản cũ (chỉ 3 hashtag, chưa có tiêu đề gợi ý): giữ tiêu đề và chương, đổi dòng hashtag cuối mô tả + thẻ + thêm tiêu đề gợi ý.
        const lines=String(meta.publish.description||'').split('\n');
        while(lines.length&&!lines[lines.length-1].trim())lines.pop();
        const tagLine=pack.hashtags.join(' ');
        if(/^#\S/.test(lines[lines.length-1]||''))lines[lines.length-1]=tagLine;else lines.push('',tagLine);
        meta.publish={...meta.publish,description:lines.join('\n'),tags:pack.tags,hashtags:pack.hashtags,titles:pack.titles};
      }else meta.publish={title:pack.title,description:pack.description,tags:pack.tags,hashtags:pack.hashtags,titles:pack.titles,chapters:[],partial:true};
      await save();notify();
      return {publish:meta.publish};
    },
    // Muse viết 10 tiêu đề YouTube hút nhấp (nút trong khung «Thông tin đăng YouTube»; dùng cho cả video cũ như Mongolia).
    mapTitles: async data => {
      const id=String(data?.runId||''),meta=mapRuns()[id];
      if(!meta)throw Error('Không thấy video này.');
      if(mapState.busy||mapWriter?.busy||mapService?.busy)throw Error('Đang làm video bản đồ, chờ xong hoặc bấm Dừng.');
      await licenseManager.requireLongTerm();
      await runMapTitles(id);
      return snapshot();
    },
    // Lưu kịch bản người dùng đã sửa (kiểm lại bằng bộ chuẩn hóa, trả về chỗ còn lỗi).
    mapSaveScript: async data => {
      if(mapState.busy||mapService?.busy)throw Error('Đang làm video bản đồ, chờ xong hoặc bấm Dừng.');
      await licenseManager.requireLongTerm();
      const id=String(data?.runId||''),meta=mapRuns()[id];
      if(!meta)throw Error('Không thấy video này.');
      if(!data?.script||typeof data.script!=='object'||!Array.isArray(data.script.eras)||JSON.stringify(data.script).length>2e6)throw Error('Kịch bản không hợp lệ.');
      const {script,issues}=mapPlan.normalizeScript(data.script,await ensureMapGeo());
      if(!script.eras.length)throw Error('Kịch bản cần ít nhất một giai đoạn.');
      await fs.mkdir(mapFolder(settings.output,id),{recursive:true});
      await atomic(mapScriptFile(id),data.script);
      meta.eras=script.eras.length;meta.title=script.title||meta.title;meta.storyMode=script.storyMode;if(meta.status==='draft')meta.status='script';
      await save();notify();
      return {issues:issues.map(x=>String(x.text||x))};
    },
    // Dựng (lại) video từ kịch bản đã lưu; có thể đổi giọng, nhạc, tốc độ.
    mapRender: async data => {
      await mapChecks();
      const id=String(data?.runId||''),meta=mapRuns()[id];
      if(!meta)throw Error('Không thấy video này.');
      if(!await fs.stat(mapScriptFile(id)).then(x=>x.isFile(),()=>false))throw Error('Chưa có kịch bản. Bấm «Viết tiếp» hoặc soạn kịch bản trước.');
      const lang=mapPlan.langOf((await readJsonFile(mapScriptFile(id)))?.lang||meta.language).id;meta.language=lang;
      meta.voice=pickMapVoice(data?.voice!==undefined?data.voice:meta.voice,lang);
      if(data?.tempo!==undefined)meta.tempo=mapPlan.options({tempo:data.tempo}).tempo;
      if(data?.music!==undefined)meta.music=mapMusicOf(data.music);
      if(data?.musicVolume!==undefined)meta.musicVolume=mapPlan.options({musicVolume:data.musicVolume}).musicVolume;
      if(data?.workers!==undefined)meta.workers=mapPlan.options({workers:data.workers}).workers;
      if(data?.chibi!==undefined)meta.chibi=mapPlan.options({chibi:data.chibi}).chibi;
      if(data?.photos!==undefined)meta.photos=mapPlan.options({photos:data.photos}).photos;
      if(data?.name)meta.name=String(data.name).slice(0,120);
      await save();notify();
      void runMapBuild(id);
      return {runId:id};
    },
    // Dữ liệu bản đồ (Natural Earth) cho khung xem thử trong giao diện.
    mapGeo: async()=>mapService.raw(),
    mapRemove: async data => {
      const id=String(data?.runId||''),meta=mapRuns()[id];
      if(!meta)throw Error('Không thấy video này.');
      if(mapState.busy&&mapState.runId===id)throw Error('Video này đang được làm. Bấm Dừng trước khi xóa.');
      delete mapRuns()[id];
      const trashed=data?.deleteFiles===true?await trashSaved({folders:[mapFolder(settings.output,id)]}):0;
      await save();notify();
      return {...snapshot(),removed:{runId:id,trashed}};
    },
    mapReveal: async data => {
      const id=String(data?.runId||''),meta=mapRuns()[id];
      if(data?.thumb&&meta?.thumb&&await fs.stat(meta.thumb).then(x=>x.isFile(),()=>false)){shell.showItemInFolder(meta.thumb);return true;}
      if(meta?.output&&await fs.stat(meta.output).then(x=>x.isFile(),()=>false))shell.showItemInFolder(meta.output);
      else if(settings.output&&meta){await fs.mkdir(mapFolder(settings.output,id),{recursive:true});await shell.openPath(mapFolder(settings.output,id));}
      return true;
    },
    // Ảnh bìa (thumbnail) 16:9 của video đã dựng xong; mỗi lần bấm đổi sang một giai đoạn đẹp khác (tối đa 5 ảnh, ảnh thứ 4 kiểu «Trước / Sau», ảnh thứ 5 kiểu «Hoảng loạn»).
    mapThumb: async data => {
      const id=String(data?.runId||''),meta=mapRuns()[id];
      if(!meta)throw Error('Không thấy video này.');
      if(meta.status!=='done')throw Error('Dựng xong video rồi mới tạo thumbnail.');
      if(mapState.busy||mapService?.busy)throw Error('Đang làm video bản đồ, chờ xong hoặc bấm Dừng.');
      await licenseManager.requireLongTerm();
      const raw=await readJsonFile(mapScriptFile(id));
      if(!raw)throw Error('Không tìm thấy kịch bản của video này.');
      // Ảnh bìa «Chiến dịch» (chiến tranh / đế chế / triều đại / lịch sử quốc gia): nhờ Muse vẽ chân dung ĐÚNG nhân vật của chủ đề rồi ghép lên bản đồ.
      // Tên nhân vật: kịch bản mới do Muse ghi ở «figure»; kịch bản CŨ chưa có thì đoán từ chủ đề (bảng trong maphist-plan, không có trong bảng thì không vẽ chân dung).
      // Lỗi hay hàng đợi đang bận thì vẫn ra ảnh bìa (không chân dung) và báo rõ, không bắt làm lại từ đầu.
      // «Tạo lại thumbnail» (đã có ảnh): đếm lần bấm để mỗi lần ra kiểu / giai đoạn / bên đặt chân dung / tông màu khác, và bắt Muse vẽ chân dung MỚI (hỏng hay hàng đợi bận thì dùng lại chân dung cũ và nói rõ).
      const again=Boolean(meta.thumb),variant=again?(Number(meta.thumbN)||0)+1:0,portraitBefore=meta.portraitAt||0;
      const thumbStyle=['atlas','zoom'].includes(data?.style)?data.style:'';
      let portrait='',note='',figure='';
      const kind=mapPlan.kindOf({kind:raw.kind,title:raw.title,subtitle:raw.subtitle,topic:meta.topic||meta.name}),kindOk=mapPlan.CAMPAIGN_KINDS.includes(kind);
      if(kindOk||thumbStyle){
        figure=mapPlan.figureOf({figure:raw.figure,title:raw.title,subtitle:raw.subtitle,country:raw.country,topic:meta.topic||meta.name,eras:raw.eras});
        if(figure){
          try{portrait=thumbStyle==='zoom'?await mapPortrait(id,figure,false,true):await mapPortrait(id,figure,again);}
          catch(e){
            note=e.message;
            if(again){const old=await mapPortrait(id,figure,false).catch(()=>'');if(old){portrait=old;note='Chưa vẽ được chân dung mới ('+String(e.message).replace(/\. .*$/,'').slice(0,110)+'), dùng lại chân dung cũ.';}}
          }
          if(!portrait&&!note)note='Chưa có chân dung.';
        }else note='Chưa biết nhân vật chính của chủ đề này nên chưa vẽ chân dung.';
      }
      const r=await mapService.thumbnail({dir:mapFolder(settings.output,id),name:meta.name,script:raw,portrait,variant,thumbStyle});
      meta.thumb=r.file;meta.thumbAt=Date.now();meta.thumbN=variant;
      await save();notify();
      return {file:r.file,portrait:Boolean(portrait),newPortrait:Boolean(portrait)&&(meta.portraitAt||0)!==portraitBefore,again,variant,note,style:r.style||'',figure:portrait?figure:''};
    },
    mapSave: async data => {
      const meta=mapRuns()[String(data?.runId||'')],thumb=Boolean(data?.thumb),out=thumb?meta?.thumb:meta?.output;
      if(!out||!await fs.stat(out).then(s=>s.isFile(),()=>false))throw Error(thumb?ui('Chưa có thumbnail để lưu. Bấm «Tạo thumbnail 16:9» trước.','There is no thumbnail to save yet. Press “Create 16:9 thumbnail” first.'):ui('Chưa có video hoàn chỉnh để lưu.','There is no finished video to save yet.'));
      const ext=thumb?'jpg':'mp4',base=thumb?thumbSaveName(meta):path.basename(out);
      const picked=await dialog.showSaveDialog(main,{title:thumb?ui('Lưu thumbnail về','Save thumbnail'):ui('Lưu video về','Save video'),defaultPath:path.join(app.getPath('downloads'),!thumb&&meta?.publish?.title?String(meta.publish.title).replace(/[\\/:*?"<>|\x00-\x1f]+/g,' ').replace(/\s+/g,' ').trim().slice(0,100)+'.mp4':base),filters:[{name:thumb?'JPEG':'MP4',extensions:thumb?['jpg','jpeg']:['mp4']}]});
      if(picked.canceled||!picked.filePath)return false;
      const dest=(thumb?/\.jpe?g$/i:/\.mp4$/i).test(picked.filePath)?picked.filePath:picked.filePath+'.'+ext;
      if(path.resolve(dest).toLowerCase()!==path.resolve(out).toLowerCase())await fs.copyFile(out,dest);
      shell.showItemInFolder(dest);return{file:dest};
    },
    // Tab «Động vật hoang dã»: chỉ cần tên con vật; mọi bước sau tự chạy ở nền (trả về ngay, theo dõi tiến độ qua state.wild).
    wildMake: async data => {
      if(merging||packaging)throw Error('Chờ xử lý đầu ra xong trước khi làm phim mới.');
      if(wildState.busy||wildWriter?.busy)throw Error('Đang làm phim, chờ xong hoặc bấm Dừng.');
      if(queue.active||starting)throw Error('Hàng đợi đang chạy. Dừng hàng đợi trước khi làm phim mới.');
      await licenseManager.requireLongTerm();
      if(data?.genre==='toon'||settings.wildStories?.[String(data?.resumeId||'')]?.genre==='toon')await licenseManager.requireLifetime();   // hoạt hình hài vui: chỉ gói Vĩnh viễn
      if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
      const review=(data?.genre==='toon'&&data?.review===true&&data?.international!==true)||settings.wildStories?.[String(data?.resumeId||'')]?.review===true;
      if(!review)await checkTools(settings.ffmpeg).catch(()=>{throw Error('Làm phim cần FFmpeg để ghép. Chọn file ffmpeg (cùng thư mục với ffprobe) ở «Kết nối & cài đặt».');});
      const all=settings.wildStories||(settings.wildStories={});
      const resumeId=String(data?.resumeId||'');
      if((data?.genre==='toon'&&data?.international===true)||all[resumeId]?.international)await toonRender.verifyCaptionTools(settings.ffmpeg);
      let storyId,meta;
      if(resumeId&&all[resumeId]?.status==='writing'){storyId=resumeId;meta=all[resumeId];}
      else{
        const config=wildPlan.options(data);
        const bad=wildPlan.problems(config);
        if(bad.length)throw Error(bad[0]);
        if(config.genre==='toon'){
          storyId=await freeStoryId(wildPlan.storyIdBase(config),{output:settings.output,jobs:queue.jobs,folderOf:wildFolder,fallback:'HH-phim'});
          const music=toonMusicChoice(data?.music);
          if(!review&&music!=='auto'&&music!=='off'&&!await fs.stat(music).then(st=>st.isFile(),()=>false))throw Error('Không thấy file nhạc nền đã chọn.');
          meta=all[storyId]={genre:'toon',topic:config.topic,signature:config.signature,story:config.story,pace:config.pace,minutes:config.minutes,lang:config.lang,aspect:config.aspect,international:config.international===true,internationalProfile:config.internationalProfile,voice:{engine:'none',voice:'',tempo:1,volume:1},
            clipSound:['off','low','mid','high'].includes(data?.clipSound)?data.clipSound:'mid',laugh:['off','low','high'].includes(data?.laugh)?data.laugh:'high',synth:data?.synth===true,music,musicVolume:toonVolume(data?.musicVolume),
            auto:true,review,status:'writing',name:config.topic||'Muse tự nghĩ ý tưởng',createdAt:Date.now()};
          for(const id of Object.keys(all).slice(0,Math.max(0,Object.keys(all).length-40)))delete all[id];
        }else{
        const engine=['none','edge','windows','preset','clone'].includes(data?.voice?.engine)?data.voice.engine:'edge';
        const voice={engine,voice:String(data?.voice?.voice||''),tempo:Math.min(1.5,Math.max(0.7,Number(data?.voice?.tempo)||1)),volume:Math.min(2,Math.max(0.2,Number(data?.voice?.volume)||1))};
        if(engine!=='none'&&!voice.voice)throw Error('Chọn giọng thuyết minh trước khi làm phim.');
        const ready=voiceService?.status()?.ready||{};
        if(engine==='edge'&&!ready.edge)throw Error('Chưa cài giọng Microsoft (miễn phí). Bấm «Cài giọng miễn phí» ở mục Giọng thuyết minh, đợi cài xong rồi làm phim.');
        storyId=await freeStoryId(wildPlan.storyIdBase(config),{output:settings.output,jobs:queue.jobs,folderOf:wildFolder,fallback:'DV-phim'});
        meta=all[storyId]={topic:config.topic,signature:config.signature,minutes:config.minutes,lang:config.lang,aspect:config.aspect,voice,sfx:data?.sfx==='low'?'low':'mid',auto:true,status:'writing',name:config.topic,createdAt:Date.now()};
        for(const id of Object.keys(all).slice(0,Math.max(0,Object.keys(all).length-40)))delete all[id];
        }
      }
      await fs.mkdir(wildFolder(settings.output,storyId),{recursive:true});
      await save();notify();
      void runWild(storyId);
      return {storyId};
    },
    wildStoryScript: async data => {
      const id=String(data?.storyId||''),meta=settings.wildStories?.[id];
      if(!meta||meta.genre!=='toon')throw Error('Không thấy phim hoạt hình này.');
      const draft=await readWildDraft(id);
      if(!draft?.bible||!Array.isArray(draft.scenes))throw Error('Chưa có kịch bản để xem.');
      return {title:draft.bible.title,plot:draft.bible.plot||draft.bible.premise,chapters:draft.bible.chapters,
        scenes:draft.scenes.map(s=>({number:s.number,kind:s.kind,action:s.action,point:s.point}))};
    },
    wildQueueScript: async data => {
      if(queue.active||starting||merging||packaging||wildState.busy||wildWriter?.busy)throw Error('Chờ xử lý hiện tại hoàn tất.');
      const id=String(data?.storyId||''),meta=settings.wildStories?.[id];
      if(!meta||meta.genre!=='toon'||meta.status!=='script')throw Error('Kịch bản này không ở trạng thái chờ duyệt.');
      wildState={busy:true,phase:'queue',progress:'Đang thêm cảnh…',error:'',storyId:id};notify();
      try{
        await licenseManager.requireLifetime();
        const draft=await readWildDraft(id);
        if(!draft?.final||!draft.bible||draft.scenes?.length!==draft.bible.total)throw Error('Kịch bản chưa có đủ cảnh.');
        if(!queue.jobs.some(j=>j.kind==='wild'&&j.storyId===id)){
          await queue.add(wildPlan.buildJobs(meta,draft.bible,draft.scenes,{storyId:id}));
        }
        meta.status='queued';await save();
      }finally{wildState={busy:false,phase:'',progress:'',error:'',storyId:id};notify();}
      return snapshot();
    },
    wildCancel: async()=>{wildWriter?.cancel();toonController?.abort();return snapshot();},
    // Dựng (lại) phim từ các cảnh đã xong, ví dụ sau khi «Tạo lại» một cảnh hoặc đổi giọng.
    wildBuild: async data => {
      if(queue.active||starting||merging||packaging||wildState.busy)throw Error('Chờ xử lý hiện tại hoàn tất.');
      const meta=settings.wildStories?.[String(data?.storyId||'')];
      if(!meta)throw Error('Không thấy phim này.');
      if(meta.genre==='toon')await licenseManager.requireLifetime();
      if(data?.voice&&typeof data.voice==='object'&&data.voice.engine){
        meta.voice={engine:String(data.voice.engine),voice:String(data.voice.voice||''),tempo:Math.min(1.5,Math.max(0.7,Number(data.voice.tempo)||1)),volume:Math.min(2,Math.max(0.2,Number(data.voice.volume)||1))};
      }
      if(data?.sfx)meta.sfx=data.sfx==='low'?'low':'mid';
      if(meta.genre==='toon'){
        if(['off','low','mid','high'].includes(data?.clipSound))meta.clipSound=data.clipSound;
        if(['off','low','high'].includes(data?.laugh))meta.laugh=data.laugh;
        if(data?.synth!==undefined)meta.synth=data.synth===true;
        if(data?.music!==undefined){
          const music=toonMusicChoice(data.music);
          if(music!=='auto'&&music!=='off'&&!await fs.stat(music).then(st=>st.isFile(),()=>false))throw Error('Không thấy file nhạc nền đã chọn.');
          meta.music=music;
        }
        if(data?.musicVolume!==undefined)meta.musicVolume=toonVolume(data.musicVolume);
      }
      void buildWildStory(String(data.storyId));
      return snapshot();
    },
    // «Lưu video…»: hộp «Lưu như…» để chọn nơi lưu và đặt tên cho bản sao MP4 phim hoàn chỉnh.
    wildSave: async data => {
      const out=settings.wildStories?.[String(data?.storyId||'')]?.output;
      if(!out||!await fs.stat(out).then(s=>s.isFile(),()=>false))throw Error(ui('Chưa có video hoàn chỉnh để lưu.','There is no finished video to save yet.'));
      const picked=await dialog.showSaveDialog(main,{title:ui('Lưu video về','Save video'),defaultPath:path.join(app.getPath('downloads'),path.basename(out)),filters:[{name:'MP4',extensions:['mp4']}]});
      if(picked.canceled||!picked.filePath)return false;
      const dest=/\.mp4$/i.test(picked.filePath)?picked.filePath:picked.filePath+'.mp4';
      if(path.resolve(dest).toLowerCase()!==path.resolve(out).toLowerCase())await fs.copyFile(out,dest);
      shell.showItemInFolder(dest);return{file:dest};
    },
    wildReveal: async data => {
      const id=String(data?.storyId||''),meta=settings.wildStories?.[id];
      if(meta?.output)shell.showItemInFolder(meta.output);
      else if(settings.output&&meta){await fs.mkdir(wildFolder(settings.output,id),{recursive:true});await shell.openPath(wildFolder(settings.output,id));}
      return true;
    },
    // Tab «So sánh song song»: chủ đề có thể để trống (Muse tự chọn); mọi bước sau tự chạy ở nền (trả về ngay, theo dõi tiến độ qua state.pair).
    pairMake: async data => {
      if(merging||packaging)throw Error('Chờ xử lý đầu ra xong trước khi làm video mới.');
      if(pairState.busy||pairWriter?.busy)throw Error('Đang làm video, chờ xong hoặc bấm Dừng.');
      if(queue.active||starting)throw Error('Hàng đợi đang chạy. Dừng hàng đợi trước khi làm video mới.');
      await pairGate(licenseManager,(data?.resumeId&&settings.pairStories?.[String(data.resumeId)]?.mode)||data?.mode);
      if(!settings.output)throw Error('Chọn thư mục lưu video trước.');
      await checkTools(settings.ffmpeg).catch(()=>{throw Error('Tab «So sánh song song» cần FFmpeg để ghép video. Chọn file ffmpeg (cùng thư mục với ffprobe) ở «Kết nối & cài đặt».');});
      const all=settings.pairStories||(settings.pairStories={});
      const resumeId=String(data?.resumeId||'');
      let storyId,meta;
      if(resumeId&&all[resumeId]?.status==='writing'){storyId=resumeId;meta=all[resumeId];}
      else{
        const config=pairPlan.options(data);
        const bad=pairPlan.problems(config);
        if(bad.length)throw Error(bad[0]);
        const music=String(data?.music||'');
        if(music){
          if(!MUSIC_EXT.has(path.extname(music).toLowerCase()))throw Error('Nhạc nền phải là '+[...MUSIC_EXT].join(', ')+'.');
          if(!await fs.stat(music).then(x=>x.isFile(),()=>false))throw Error('Không mở được file nhạc nền. Chọn lại file nhạc.');
        }
        // Luôn có giọng đọc: không chọn thì lấy giọng mặc định của ngôn ngữ video.
        const pick=String(data?.voice?.voice||'')||pairPlan.langOf(config.lang).voice;
        const voice={engine:'edge',voice:pick,tempo:Math.min(1.5,Math.max(0.7,Number(data?.voice?.tempo)||1)),volume:Math.min(1.6,Math.max(0.3,Number(data?.voice?.volume)||1))};
        const ready=voiceService?.status()?.ready||{};
        if(!ready.edge)throw Error('Chưa cài giọng Microsoft (miễn phí). Bấm «Cài giọng miễn phí» ở mục Giọng đọc, đợi cài xong rồi làm video.');
        storyId=await freeStoryId(pairPlan.storyIdBase(config),{output:settings.output,jobs:queue.jobs,folderOf:pairFolder,fallback:'SS-phim'});
        meta=all[storyId]={mode:config.mode,topic:config.topic,left:config.left,right:config.right,minutes:config.minutes,lang:config.lang,layout:config.layout,voice,music,musicVolume:data?.musicVolume!=null&&Number.isFinite(Number(data.musicVolume))?Math.min(.6,Math.max(0,Number(data.musicVolume))):.14,ambience:.45,auto:true,status:'writing',name:config.topic||'',createdAt:Date.now()};
        for(const id of Object.keys(all).slice(0,Math.max(0,Object.keys(all).length-40)))delete all[id];
      }
      await fs.mkdir(pairFolder(settings.output,storyId),{recursive:true});
      await save();notify();
      void runPair(storyId);
      return {storyId};
    },
    pairCancel: async()=>{pairWriter?.cancel();pairController?.abort();return snapshot();},
    // Dựng (lại) video từ các clip đã xong, ví dụ sau khi «Tạo lại» một clip hoặc đổi giọng / nhạc.
    pairBuild: async data => {
      if(queue.active||starting||merging||packaging||pairState.busy)throw Error('Chờ xử lý hiện tại hoàn tất.');
      await recoverPairStories().catch(()=>{});
      const meta=settings.pairStories?.[String(data?.storyId||'')];
      if(!meta)throw Error('Không thấy video này.');
      const storyId=String(data.storyId);
      if(!pairDone(pairClips(storyId)))throw Error('Chỉ dựng video khi mọi clip đã xong.');
      if(!(await readPairDraft(storyId))?.script)throw Error('Không thấy kịch bản đã lưu của video này.');
      if(data?.voice&&typeof data.voice==='object'&&'voice' in data.voice){
        const pick=String(data.voice.voice||'')||pairPlan.langOf(meta.lang).voice;
        meta.voice={engine:'edge',voice:pick,tempo:Math.min(1.5,Math.max(0.7,Number(data.voice.tempo)||1)),volume:Math.min(1.6,Math.max(0.3,Number(data.voice.volume)||1))};
      }
      if(data?.musicVolume!=null&&Number.isFinite(Number(data.musicVolume)))meta.musicVolume=Math.min(.6,Math.max(0,Number(data.musicVolume)));
      if(typeof data?.music==='string'){
        if(data.music&&!MUSIC_EXT.has(path.extname(data.music).toLowerCase()))throw Error('Nhạc nền phải là '+[...MUSIC_EXT].join(', ')+'.');
        meta.music=data.music;
      }
      void buildPairStory(storyId).catch(e=>{pairState={busy:false,phase:'',progress:'',error:e.message,storyId};notify();});
      return snapshot();
    },
    // «Tạo thumbnail 16:9»: ghép khung hình clip trái / phải + chữ canvas (1920×1080 JPEG ≤ 2 MB). Làm được ngay khi mọi clip xong, không cần chờ dựng video; mỗi lần bấm đổi sang kiểu khác, hoặc chọn thẳng mẫu nổi bật.
    pairThumb: async data => {
      if(pairState.busy||pairWriter?.busy)throw Error(ui('Đang làm video, chờ xong hoặc bấm Dừng.','A video is being made. Wait for it or press Stop.'));
      await recoverPairStories().catch(()=>{});
      const storyId=String(data?.storyId||''),meta=settings.pairStories?.[storyId];
      if(!meta)throw Error(ui('Không thấy video này.','This video was not found.'));
      if(!settings.output)throw Error(ui('Chọn thư mục lưu video trước.','Choose the video folder first.'));
      const clips=pairClips(storyId);
      if(!pairDone(clips))throw Error(ui('Chỉ tạo thumbnail khi mọi clip đã xong.','Create the thumbnail once every clip is done.'));
      const draft=await readPairDraft(storyId);
      if(!draft?.script)throw Error(ui('Không thấy kịch bản đã lưu của video này.','The saved script of this video was not found.'));
      await pairGate(licenseManager,meta.mode);
      pairState={busy:true,phase:'thumb',progress:ui('Đang tạo thumbnail…','Creating the thumbnail…'),error:'',storyId};notify();
      try{
        const focused=draft.script.mode!=='gear'&&data?.featured===true;
        const variant=draft.script.mode==='gear'?(Number(meta.thumbVariant)||0):focused||meta.thumbVariant==null?4:Number(meta.thumbVariant)||0;
        const r=await makePairThumbnail({script:draft.script,config:{lang:meta.lang},clips:pairBeatClips(clips),hud:pairHud,dir:pairFolder(settings.output,storyId),variant,ffmpeg:settings.ffmpeg||'ffmpeg'});
        meta.thumb=r.file;meta.thumbAt=Date.now();meta.thumbVariant=(r.variant+1)%r.count;
        await save();
        return {file:r.file,variant:r.variant+1,count:r.count,featured:r.variant===4};
      }finally{pairState={busy:false,phase:'',progress:'',error:'',storyId};pairHud?.close();notify();}
    },
    // Gói đăng YouTube của video: tiêu đề, mô tả (có chương nếu video dựng bằng bản mới), hashtag, thẻ tag. Video dựng bằng bản cũ: lập từ kịch bản, chưa có chương (dựng lại để có chương đúng giờ).
    pairPublish: async data => {
      const storyId=String(data?.storyId||'');
      await recoverPairStories().catch(()=>{});
      const meta=settings.pairStories?.[storyId];
      if(!meta)throw Error(ui('Không thấy video này.','This video was not found.'));
      if(meta.publish?.title&&meta.publish.titles&&!data?.force)return {publish:meta.publish};   // gói đăng bản cũ chưa có tiêu đề gợi ý / hashtag mới: lập lại từ kịch bản
      const draft=await readPairDraft(storyId);
      if(!draft?.script)throw Error(ui('Không thấy kịch bản đã lưu của video này.','The saved script of this video was not found.'));
      const publish=await makePairPublish(storyId,meta,draft.script,{force:true});
      await save();notify();
      return {publish};
    },
    // Đổi tiêu đề video đã làm: cập nhật kịch bản đã lưu, tên video, gói đăng YouTube. Thẻ mở đầu trong video chỉ đổi khi «Dựng lại video» (meta.videoTitle nhớ tên đang in trong video).
    pairRetitle: async data => {
      const storyId=String(data?.storyId||'');
      await recoverPairStories().catch(()=>{});
      const meta=settings.pairStories?.[storyId];
      if(!meta)throw Error(ui('Không thấy video này.','This video was not found.'));
      if(pairState.busy&&pairState.storyId===storyId)throw Error(ui('Chờ video này viết hoặc dựng xong rồi hãy đổi tiêu đề.','Wait until this video finishes writing or building, then change the title.'));
      const title=String(data?.title??'').replace(/\s+/g,' ').trim();
      if(!title)throw Error(ui('Tiêu đề không được để trống.','The title cannot be empty.'));
      if(Array.from(title).length>100)throw Error(ui('Tiêu đề tối đa 100 ký tự (giới hạn của YouTube).','The title can be at most 100 characters (YouTube limit).'));
      const draft=await readPairDraft(storyId);
      if(!draft?.script)throw Error(ui('Không thấy kịch bản đã lưu của video này.','The saved script of this video was not found.'));
      const old=draft.script.title;
      if(meta.output&&!meta.videoTitle)meta.videoTitle=old;
      draft.script.title=title;
      await savePairDraft(storyId,draft);
      Object.assign(meta,{name:title,title});
      await makePairPublish(storyId,meta,draft.script,{force:true});
      await writePairNotes(storyId,meta,draft);
      await save();notify();
      return {title,publish:meta.publish};
    },
    pairSave: async data => {
      const meta=settings.pairStories?.[String(data?.storyId||'')],thumb=Boolean(data?.thumb),out=thumb?meta?.thumb:meta?.output;
      if(!out||!await fs.stat(out).then(s=>s.isFile(),()=>false))throw Error(thumb?ui('Chưa có thumbnail để lưu. Bấm «Tạo thumbnail 16:9» trước.','There is no thumbnail to save yet. Press “Create 16:9 thumbnail” first.'):ui('Chưa có video hoàn chỉnh để lưu.','There is no finished video to save yet.'));
      const base=thumb?thumbSaveName(meta):path.basename(out);
      const picked=await dialog.showSaveDialog(main,{title:thumb?ui('Lưu thumbnail về','Save thumbnail'):ui('Lưu video về','Save video'),defaultPath:path.join(app.getPath('downloads'),base),filters:[{name:thumb?'JPEG':'MP4',extensions:thumb?['jpg','jpeg']:['mp4']}]});
      if(picked.canceled||!picked.filePath)return false;
      const dest=(thumb?/\.jpe?g$/i:/\.mp4$/i).test(picked.filePath)?picked.filePath:picked.filePath+(thumb?'.jpg':'.mp4');
      if(path.resolve(dest).toLowerCase()!==path.resolve(out).toLowerCase())await fs.copyFile(out,dest);
      shell.showItemInFolder(dest);return{file:dest};
    },
    pairReveal: async data => {
      const id=String(data?.storyId||''),meta=settings.pairStories?.[id];
      if(data?.thumb&&meta?.thumb&&await fs.stat(meta.thumb).then(x=>x.isFile(),()=>false)){shell.showItemInFolder(meta.thumb);return true;}
      if(meta?.output)shell.showItemInFolder(meta.output);
      else if(settings.output&&meta){await fs.mkdir(pairFolder(settings.output,id),{recursive:true});await shell.openPath(pairFolder(settings.output,id));}
      return true;
    },
    pairRemove: async data => {
      const storyId=String(data?.storyId||'');
      if(!storyId)throw Error(ui('Không thấy video này.','This video was not found.'));
      if(stopping||merging||packaging||(pairState.busy&&pairState.storyId===storyId))throw Error(ui('Chờ xử lý hiện tại hoàn tất.','Wait for the current work to finish.'));
      const own=queue.jobs.filter(j=>j.kind==='pair'&&j.storyId===storyId);
      if(!own.length&&!settings.pairStories?.[storyId])throw Error(ui('Không thấy video này.','This video was not found.'));
      if(own.some(j=>j.status==='running'))throw Error(ui('Dừng hàng đợi trước khi xóa video đang được tạo.','Stop the queue before removing a video that is being made.'));
      for(const job of own){browsers.get(Number(job.account)-1)?.releasePage?.(job.id);if(job.trackerId)void dom(browsers.get(Number(job.account)-1),endTracking,{id:job.trackerId}).catch(()=>{});}
      await queue.removeStory('pair',storyId);
      if(settings.pairStories)delete settings.pairStories[storyId];
      const trashed=data?.deleteFiles===true?(await trashSaved({folders:[pairFolder(settings.output,storyId)]}))>0:false;
      await save();notify();
      return {...snapshot(),removed:{storyId,trashed}};
    },
    wildRemove: async data => {
      const storyId=String(data?.storyId||'');
      if(!storyId)throw Error(ui('Không thấy video này.','This video was not found.'));
      if(stopping||merging||packaging||(wildState.busy&&wildState.storyId===storyId))throw Error(ui('Chờ xử lý hiện tại hoàn tất.','Wait for the current work to finish.'));
      const own=queue.jobs.filter(j=>j.kind==='wild'&&j.storyId===storyId);
      if(data?.draftOnly===true){
        const canRemove=()=>{const m=settings.wildStories?.[storyId];return !wildState.busy&&!wildWriter.busy&&!queue.active&&!starting&&
          m&&!m.output&&['writing','script'].includes(m.status)&&!queue.jobs.some(j=>j.kind==='wild'&&j.storyId===storyId);};
        if(!canRemove())throw Error(ui('Chỉ xóa được bản nháp đã dừng và chưa tạo cảnh.','Only paused drafts with no generated scenes can be removed.'));
        const answer=await dialog.showMessageBox(main,{type:'warning',buttons:[ui('Giữ lại','Keep'),ui('Xóa bản nháp','Remove draft')],
          defaultId:0,cancelId:0,message:ui('Xóa bản nháp kịch bản này?','Remove this script draft?'),
          detail:ui('Chỉ xóa kịch bản đang dở; không đụng ảnh, clip hoặc phim đã xuất.','Only this draft script is removed; other images, clips and exported videos are left alone.')});
        if(answer.response!==1)return snapshot();
        await wildDraftChain;
        if(!canRemove())throw Error(ui('Bản nháp đang được sử dụng.','The draft is now in use.'));
        const file=wildDraftFile(storyId);
        if(await fs.stat(file).then(x=>x.isFile(),e=>{if(e.code==='ENOENT')return false;throw e;}))await shell.trashItem(file);
        delete settings.wildStories[storyId];
        if(wildState.storyId===storyId)wildState={busy:false,phase:'',progress:'',error:'',storyId:''};
        await save();notify();
        return {...snapshot(),removed:{storyId,draftOnly:true}};
      }
      if(!own.length&&!settings.wildStories?.[storyId])throw Error(ui('Không thấy video này.','This video was not found.'));
      if(own.some(j=>j.status==='running'))throw Error(ui('Dừng hàng đợi trước khi xóa video đang được tạo.','Stop the queue before removing a video that is being made.'));
      for(const job of own){browsers.get(Number(job.account)-1)?.releasePage?.(job.id);if(job.trackerId)void dom(browsers.get(Number(job.account)-1),endTracking,{id:job.trackerId}).catch(()=>{});}
      await queue.removeStory('wild',storyId);
      if(settings.wildStories)delete settings.wildStories[storyId];
      const trashed=data?.deleteFiles===true?(await trashSaved({folders:[wildFolder(settings.output,storyId)]}))>0:false;
      await save();notify();
      return {...snapshot(),removed:{storyId,trashed}};
    },
    restoreReveal: async data => { const out=settings.restoreStories?.[String(data?.storyId||'')]?.output;if(out)shell.showItemInFolder(out);return true; },
    chooseMusic: async () => { const r=await dialog.showOpenDialog(main,{properties:['openFile'],filters:[{name:ui('Nhạc nền','Background music'),extensions:['mp3','wav','m4a','aac','ogg','flac']}]});return r.canceled?'':r.filePaths[0]; },
    merge: async () => { await mergeProject(); return snapshot(); },
    packageClips: async () => { await packageProject(); return snapshot(); },
    openPackage: () => { if(editPackageDir) return shell.openPath(editPackageDir); },
    revealMerged: () => { if(mergedOutput) shell.showItemInFolder(mergedOutput); },
    proxySet: data => setProxyMode(data),
    proxyFind: () => findOtherProxy(),
    chooseBrowser: async () => {
      const result=await dialog.showOpenDialog(main,{properties:['openFile'],title:ui('Chọn Chrome, Edge hoặc trình duyệt Chromium','Choose Chrome, Edge or another Chromium executable')});
      return result.canceled ? '' : result.filePaths[0];
    },
    chooseFfmpeg: async () => {
      if(queue.active || merging || packaging) throw Error('Chờ xử lý hoàn tất trước khi đổi FFmpeg.');
      const r=await dialog.showOpenDialog(main,{properties:['openFile'],title:ui('Chọn file ffmpeg (ffprobe phải ở cùng thư mục)','Choose the ffmpeg executable (ffprobe must be alongside it)')});
      if(!r.canceled){await checkTools(r.filePaths[0]);settings.ffmpeg=r.filePaths[0];await save();notify();}return snapshot();
    },
    pause: stopAll,
    stop: stopAll,
    clearPending: async data=>{if(merging||packaging)throw Error('Chờ xử lý đầu ra hoàn tất.');const kind=data?.kind==='image'?'image':data?.kind==='story'?'story':data?.kind==='restore'?'restore':data?.kind==='wild'?'wild':data?.kind==='pair'?'pair':data?.kind==='video'?'video':'';if(kind==='video'||kind==='')invalidateOutputs();await queue.clearPending(kind);return snapshot();},
    clearList: async data=>{   // deleteFiles: Kể chuyện mặc định chuyển thư mục KeChuyen vào Thùng rác (false để giữ); tab khác chỉ khi deleteFiles:true (file đã tự lưu vào Thùng rác).
      if(stopping||merging||packaging)throw Error('Chờ xử lý đầu ra hoàn tất.');
      const kind=data?.kind==='image'?'image':data?.kind==='story'?'story':data?.kind==='restore'?'restore':data?.kind==='wild'?'wild':data?.kind==='pair'?'pair':data?.kind==='video'?'video':'';
      await stopAll();
      const mine=queue.jobs.filter(j=>!kind||j.kind===kind);
      for(const job of mine){browsers.get(Number(job.account)-1)?.releasePage?.(job.id);if(job.trackerId)void dom(browsers.get(Number(job.account)-1),endTracking,{id:job.trackerId}).catch(()=>{});}
      const storyIds=mine.filter(j=>j.kind==='story').map(j=>j.storyId);
      const saved=data?.deleteFiles===true?{files:mine.filter(j=>j.kind==='video'||j.kind==='image').flatMap(savedFilesOf),folders:[...new Set(mine.filter(j=>isChained(j)).map(chainFolder))]}:null;
      await queue.clearAll(kind);
      if((kind==='story'||kind==='')&&settings.storyRuns)settings.storyRuns={};   // danh sách «Truyện đã tạo» cũng được xóa sạch
      let trashed=0;
      if(storyIds.length&&data?.deleteFiles!==false)trashed+=await trashStoryFiles({ids:storyIds});
      if(saved)trashed+=await trashSaved(saved);
      if(kind==='video'||kind==='')invalidateOutputs();if(kind==='restore'||kind==='')pruneRestoreStories();if(kind==='wild'||kind==='')pruneWildStories();if(kind==='pair'||kind==='')prunePairStories();
      await save();notify();return {...snapshot(),removed:{trashed}};
    },
    applyReferences: async data=>{
      if(data?.assignments){for(const row of data.assignments){const j=queue.jobs.find(x=>x.id===row.id&&x.status==='pending'&&!x.lockedInput);if(j){if(!Array.isArray(row.references)||row.references.some(x=>typeof x!=='string'))throw Error('Ảnh không hợp lệ.');j.references=[...row.references];j.image=j.references[0]||'';}}await queue.publish();}
      else await queue.applyReferences(data?.files||[]);return snapshot();
    },
    images: async options=>{const r=await dialog.showOpenDialog(main,{properties:options?.multiple===false?['openFile']:['openFile','multiSelections'],filters:[{name:'Ảnh',extensions:['png','jpg','jpeg','webp']}]});return r.canceled?[]:r.filePaths;},
    imageFolder: async()=>{const r=await dialog.showOpenDialog(main,{properties:['openDirectory']});if(r.canceled)return[];const entries=await fs.readdir(r.filePaths[0],{withFileTypes:true});return entries.filter(e=>e.isFile()&&/\.(png|jpe?g|webp)$/i.test(e.name)).map(e=>path.join(r.filePaths[0],e.name));},
    pasteReference: async data=>{
      const bytes=Buffer.from(data?.bytes||[]);if(!bytes.length||bytes.length>32*1024*1024)throw Error('Ảnh dán cần nhỏ hơn 32 MB.');
      const ext=bytes.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10]))?'.png':bytes[0]===255&&bytes[1]===216?'.jpg':bytes.toString('ascii',0,4)==='RIFF'&&bytes.toString('ascii',8,12)==='WEBP'?'.webp':'';
      if(!ext)throw Error('Chỉ nhận ảnh PNG, JPEG hoặc WebP.');
      const folder=path.join(app.getPath('userData'),'reference-imports');await fs.mkdir(folder,{recursive:true});const name=typeof data.name==='string'?data.name.split(/[\\/]/).pop().replace(/\.[^.]+$/,'').replace(/[^\p{L}\p{N}_-]/gu,'_').slice(0,60):'image';const file=path.join(folder,name+'_'+randomUUID()+ext);await fs.writeFile(file,bytes,{flag:'wx'});return file;
    },
    folder: async () => { if (queue.active || merging || packaging) throw Error('Chờ hàng đợi dừng trước khi đổi thư mục.'); const r = await dialog.showOpenDialog(main, { properties: ['openDirectory','createDirectory'] }); if (!r.canceled) { settings.output = r.filePaths[0]; await save(); notify(); } return snapshot(); },
    settings: async data => {
      if (testing || stopping || resettingAccounts.size || queue.active || starting || opening.size || externalLaunches.size || merging || packaging) throw Error('Chờ tác vụ hiện tại kết thúc trước khi đổi cài đặt.');
      for (const k of ['composer','fileInput','submit','video']) { if (typeof data[k] !== 'string' || data[k].length > 2000) throw Error('Selector không hợp lệ.'); }
      if (!data.composer.trim() || !data.fileInput.trim() || !data.video.trim()) throw Error('Không được để trống selector bắt buộc.');
      const image=typeof data.image==='string'&&data.image.trim()?data.image.trim():settings.image||'img';
      if(image.length>2000)throw Error('Selector ảnh kết quả quá dài.');
      const stopSelector=typeof data.stopSelector==='string'?data.stopSelector.trim():settings.stopSelector;
      if(stopSelector.length>2000)throw Error('Selector nút dừng quá dài.');
      const dispatchMode=data.dispatchMode ?? settings.dispatchMode,cooldownSeconds=Number(data.cooldownSeconds ?? settings.cooldownSeconds),messageSelector=typeof data.messageSelector==='string'?data.messageSelector.trim():settings.messageSelector;
      if(!['sequential','parallel'].includes(dispatchMode))throw Error('Chọn chế độ chạy hợp lệ.');
      if(!Number.isFinite(cooldownSeconds)||cooldownSeconds<0||cooldownSeconds>120)throw Error('Khoảng nghỉ từ 0–120 giây.');
      if(messageSelector.length>2000)throw Error('Selector phản hồi quá dài.');
      const attachmentReadySelector=typeof data.attachmentReadySelector==='string'?data.attachmentReadySelector.trim():settings.attachmentReadySelector;
      if(attachmentReadySelector.length>2000)throw Error('Selector ảnh quá dài.');
      const minutes = Number(data.timeoutMinutes); if (!Number.isFinite(minutes) || minutes < 1 || minutes > 120) throw Error('Ngưỡng báo Muse chậm phải từ 1–120 phút.');
      const accountCount = Number(data.accountCount); if (!Number.isInteger(accountCount) || accountCount < 1 || accountCount > 10) throw Error('Chọn từ 1–10 tài khoản.');
      const flowProjectUrl=typeof data.flowProjectUrl==='string'?data.flowProjectUrl.trim():settings.flowProjectUrl;
      if(flowProjectUrl&&!/^https:\/\/flow\.google\.com\/(?:[a-z-]+\/)?project\/[\w-]+/i.test(flowProjectUrl))throw Error('Đường dẫn dự án Flow phải dạng https://flow.google.com/project/… (copy từ thanh địa chỉ khi đang mở dự án).');
      const flowParallel=data.flowParallel==null?settings.flowParallel:Number(data.flowParallel);
      if(!Number.isInteger(flowParallel)||flowParallel<1||flowParallel>6)throw Error('Số clip Flow chạy cùng lúc từ 1–6.');
      const flowModel=data.flowModel??settings.flowModel;
      if(!['lite','fast','quality'].includes(flowModel))throw Error('Chọn mô hình Veo hợp lệ (Lite, Fast hoặc Quality).');
      if(typeof data.ffmpeg !== 'string' || !data.ffmpeg.trim()) throw Error('Nhập đường dẫn FFmpeg hoặc ffmpeg nếu đã thêm vào PATH.');
      if (!['keep','package','merge'].includes(data.finishAction)) throw Error('Chọn cách xử lý sau khi tạo video.');
      const browserChoice=data.browserChoice ?? settings.browserChoice,browserPath=typeof data.browserPath === 'string' ? data.browserPath.trim() : settings.browserPath;
      if(!['builtin','chrome','edge','custom'].includes(browserChoice)) throw Error('Trình duyệt không hợp lệ.');
      if(browserChoice !== settings.browserChoice || browserPath !== settings.browserPath) {
        if(opening.size || [...browsers.values()].some(browser=>!browser.isDestroyed())) throw Error('Đóng các cửa sổ tài khoản trước khi đổi trình duyệt.');
        resolveBrowser({choice:browserChoice,customPath:browserPath});
        browserWarnings.clear();
      }
      settings = { ...settings, image, stopSelector, dispatchMode,cooldownSeconds,messageSelector, attachmentReadySelector, browserChoice, browserPath, autoMerge: data.finishAction === 'merge', autoPackage: data.finishAction === 'package', ffmpeg: data.ffmpeg.trim(), accountCount, flowProjectUrl, flowParallel, flowModel, composer: data.composer, fileInput: data.fileInput, submit: data.submit, video: data.video, timeoutMinutes: minutes }; await save(); notify(); return snapshot();
    },
    // Chỉ cập nhật phần cài đặt Google Flow (không đụng cài đặt Muse).
    flowSettings: async data => {
      const url=typeof data?.flowProjectUrl==='string'?data.flowProjectUrl.trim():settings.flowProjectUrl;
      if(url&&!/^https:\/\/flow\.google\.com\/(?:[a-z-]+\/)?project\/[\w-]+/i.test(url))throw Error('Đường dẫn dự án Flow phải dạng https://flow.google.com/project/… (copy từ thanh địa chỉ khi đang mở dự án).');
      const parallel=data?.flowParallel==null?settings.flowParallel:Number(data.flowParallel);
      if(!Number.isInteger(parallel)||parallel<1||parallel>6)throw Error('Số clip Flow chạy cùng lúc từ 1–6.');
      const model=data?.flowModel??settings.flowModel;
      if(!['lite','fast','quality'].includes(model))throw Error('Chọn mô hình Veo hợp lệ.');
      if(queue.active&&(url!==settings.flowProjectUrl||model!==settings.flowModel))throw Error('Dừng hàng đợi trước khi đổi dự án hoặc mô hình Flow.');
      settings={...settings,flowProjectUrl:url,flowParallel:parallel,flowModel:model};await save();notify();return snapshot();
    },
    // Mở (hoặc đưa lên trước) cửa sổ Chrome/Edge của Flow để đăng nhập Google một lần.
    flowOpen: async () => { await licenseManager.requireLongTerm();const browser=await ensureFlowBrowser();if(browser){const page=await browser.page();await page.bringToFront().catch(()=>{});}return snapshot(); },
    reveal: id => { const j = queue.jobs.find(j => j.id === id); if (j?.output||j?.previousOutput) shell.showItemInFolder(j.output||j.previousOutput); },
    export: async () => { const r = await dialog.showSaveDialog(main, { defaultPath: 'muse-project.json', filters: [{ name: 'JSON', extensions: ['json'] }] }); if (!r.canceled) await atomic(r.filePath, { jobs: queue.jobs }); }
  };
  for (const [name, handler] of Object.entries(handlers)) ipcMain.handle('studio:' + name, (event, data) => { if (event.sender !== main.webContents) throw Error('Unauthorized window'); return handler(data); });
  await main.loadFile(path.join(__dirname, 'index.html'));
  if(pendingFocus)focusMain();
  if(recovered.backup) {
    const message=recovered.restored
      ?ui('Đã mở ứng dụng từ bản lưu phiên còn đọc được.','The app opened using the intact pending workspace.')
      :ui('Không đọc được phiên làm việc cũ. Muse mở với phiên trống.','The old workspace could not be read. Muse opened an empty workspace.');
    void dialog.showMessageBox(main,{type:'warning',title:'Muse Video Studio',message,
      detail:ui('Dữ liệu lỗi đã được giữ lại tại:','The unreadable data was preserved at:')+'\n'+recovered.backup}).catch(()=>{});
  }
}).catch(e => { dialog.showErrorBox(ui('Không thể mở ứng dụng','Unable to open application'), e.message); app.quit(); });
app.on('window-all-closed', () => app.quit());
app.on('before-quit', event => {
  if (!ownsInstance || quitAllowed) return;
  event.preventDefault();
  if (flushingQuit) return;
  flushingQuit=true;runEpoch++;starting=false;main?.hide?.();
  mapWriter?.cancel();mapService?.cancel();zoomService?.cancel();tipsService?.cancel();vmeoService?.cancel();vmeoWriter?.cancel();lifeWriter?.cancel();lifeService?.cancel();
  (async () => {
    if(queue)await stopAll();
    const closingExternal=Promise.allSettled([...browsers.values()].filter(browser=>browser.external&&!browser.isDestroyed()).map(browser=>browser.close()));
    for(const browser of browsers.values())if(!browser.external&&!browser.isDestroyed())browser.destroy();
    await Promise.allSettled([...accountResets.values()]);
    await Promise.allSettled([flowLaunch,flowBrowser?.close()].filter(Boolean));
    await Promise.allSettled([...externalLaunches.values()]);
    const externalResults=await closingExternal;
    const results = await Promise.allSettled([...profiles.values()].map(async profile=>{
      await profile.ready;
      const results = await Promise.allSettled([profile.store.dispose(), Promise.resolve().then(()=>profile.session.flushStorageData())]);
      if(results.some(r=>r.status==='rejected')) throw Error('Chưa lưu đủ dữ liệu phiên.');
    }));
    results.push(...externalResults);
    if (queue && stateFile) { try { await save(); } catch { results.push({status:'rejected'}); } }
    if (results.some(r=>r.status==='rejected')) dialog.showMessageBoxSync({type:'warning',message:ui('Một số dữ liệu hoặc phiên đăng nhập chưa lưu được. Có thể cần đăng nhập lại khi mở app.','Some session data could not be saved. You may need to sign in again after restarting.'),buttons:[ui('Đóng ứng dụng','Close application')]});
    quitAllowed=true;app.quit();
  })().catch(()=>{quitAllowed=true;app.quit();});
});
