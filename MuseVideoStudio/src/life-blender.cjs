const fs = require('node:fs/promises');
const fsSync = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const {spawn,execFile} = require('node:child_process');
const {createInterface} = require('node:readline');
const {StringDecoder} = require('node:string_decoder');
const {promisify} = require('node:util');
const check = promisify(execFile);

// Chỉ nhận lỗi kiểm dữ liệu cảnh có dòng báo rõ, không suy từ mã thoát hay timeout.
function invalidSceneLine(line) {
  const match = /(?:Uncaught (?:Type)?Error:\s*|Live3D lỗi:\s*)(Cảnh\s+\d+\s*:\s*[^\r\n]+)/iu.exec(line);
  if (!match || !/(?:cần\s|thiếu\s|(?:không|chưa) hợp lệ|chưa hỗ trợ|sai kiểu)/iu.test(match[1])) return null;
  return Object.assign(Error('Live3D không thể nạp cảnh: ' + match[1].trim().slice(0, 400)), {code:'LIVE3D_INVALID_SCENE'});
}

async function findBlender(configured) {
  const error = 'Không tìm thấy Blender 4.2+. Cài Blender, hoặc chọn blender.exe trong tab Truyện đời thường.';
  if (configured && !path.isAbsolute(configured)) throw Error(error);
  const candidates = configured ? [configured] : [process.env.MUSE_BLENDER, 'blender'];
  if (!configured && process.platform === 'win32') for(const root of [process.env.ProgramFiles,process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA,'Programs')].filter(Boolean)){
    const base=path.join(root,'Blender Foundation');
    const dirs=await fs.readdir(base).catch(()=>[]);
    candidates.push(...dirs.filter(x=>/^Blender \d/.test(x)).sort((a,b)=>b.localeCompare(a,undefined,{numeric:true})).map(x=>path.join(base,x,'blender.exe')));
  }
  if (!configured && process.platform === 'darwin') candidates.push('/Applications/Blender.app/Contents/MacOS/Blender');
  for(const candidate of candidates.filter(Boolean)) {
    try {
      const {stdout}=await check(candidate,['--version'],{timeout:6500,windowsHide:true});
      const m=/\bBlender (\d+)\.(\d+)/.exec(stdout);
      if(m && (+m[1]>4 || +m[1]===4 && +m[2]>=2)) return candidate;
    } catch {}
  }
  throw Error(error);
}

// Khung hình cua tung canh (cung cong thuc voi life-blender.py): canh i dung cac khung start..end (danh so tu 1, lien tiep giua cac canh).
function frameRanges(timeline,fps){
  const last=timeline.scenes.length-1;
  return timeline.scenes.map((sc,i)=>{
    const start=Math.ceil(sc.t0*fps-1e-7)+1;
    const end=Math.ceil((i===last?timeline.total:sc.t1)*fps-1e-7);
    return end<start?null:{i,start,end};
  }).filter(Boolean);
}

// So tien trinh Blender chay cung luc. requested > 0: nguoi dung chon (toi da 6). 0 = tu chon theo so nhan CPU va RAM trong (moi tien trinh ~2,5 GB).
// Thư mục tài nguyên ngoài asar: bản cài nằm ở resources/life-assets (extraResources), bản chạy từ mã nguồn nằm ở ../assets.
function assetsDir(){
  const packed=process.resourcesPath&&path.join(process.resourcesPath,'life-assets');
  try{if(packed&&fsSync.existsSync(path.join(packed,'humans')))return packed;}catch{}
  return path.join(__dirname,'..','assets');
}

function pickWorkers(requested,ranges,{cpus=os.cpus().length,freeGb=os.freemem()/2**30,heavy=false}={}){
  const frames=ranges.reduce((n,r)=>n+r.end-r.start+1,0);
  if(frames<120 || ranges.length<2) return 1;                       // anh xem truoc / video rat ngan: khoi dong them Blender khong loi
  const auto=Math.min(heavy?2:4,Math.floor(cpus/2),Math.floor(freeGb/2.5));   // cảnh 3D chân thực (chiến tranh) tốn nhiều bộ nhớ card đồ họa: tự động tối đa 2 cửa sổ, vì nhiều tiến trình cùng một card dễ tràn VRAM và chậm hẳn
  const n=requested>0?Math.min(6,Math.round(requested)):auto;
  return Math.max(1,Math.min(n,ranges.length));
}

const SCENES_PER_RUN=3;                                             // moi lan khoi dong Blender dung vai canh lien tiep (khoi dong ~3 s, khong khoi dong lai cho tung canh)
const AHEAD=2;                                                      // tien trinh chi duoc chay truoc phan da ghep toi da workers*AHEAD lan: dia khong day len khi 1 tien trinh cham

function createBlenderFrames(getSettings, {width, height, engine='BLENDER_EEVEE_NEXT', resolveBlender = () => findBlender(getSettings().lifeBlender), launch = spawn, cpus, freeGb}={}) {
  return async ({timeline,fps,signal,onFrame,onInfo,dir,workers=0,width:w2,height:h2,samples,engine:e2,cacheDir,skip=[]})=>{
    const exe=await resolveBlender();
    if(signal?.aborted) throw signal.reason;
    const m=await fs.mkdtemp(path.join(dir,'blender-'));
    const fatal = () => Object.assign(Error('Đã dừng.'), {name:'AbortError'});
    const ctl=new AbortController();
    const onAbort=()=>ctl.abort();
    signal?.addEventListener('abort',onAbort,{once:true});
    const children=new Set(), timers=new Set();
    try {
      const T={...timeline,W:w2||width||timeline.W,H:h2||height||timeline.H,fps,engine:e2||engine,...(samples?{samples}:{})};
      const script=path.join(m,'life-blender.py');
      await fs.writeFile(script,await fs.readFile(path.join(__dirname,'life-blender.py'))); // External Blender cannot read Electron ASAR.
      for(const extra of ['life-env.py','life-human.py','life-gear.py','life-world.py','life-vehicles.py','life-battle.py','life-vehicles-hd.py']) await fs.writeFile(path.join(m,extra),await fs.readFile(path.join(__dirname,extra))); // bộ nền và người thật chạy cùng tiến trình Blender
      T.assets=assetsDir();
      if(cacheDir) T.crowdCache=cacheDir;   // nơi lưu lính nền đã nướng: mọi cảnh, mọi cửa sổ vẽ và lần dựng sau của cùng truyện dùng chung
      const skipSet=new Set(skip||[]);                                   // cảnh đã vẽ xong ở lần dựng trước (tiếp tục sau khi dừng): không vẽ lại
      const ranges=frameRanges(timeline,fps).filter(r=>!skipSet.has(r.i));
      const expected=Math.ceil(timeline.total*fps);
      const wantedTotal=ranges.reduce((n,r)=>n+r.end-r.start+1,0);
      const n=T.engine==='CYCLES'?Math.min(2,pickWorkers(workers,ranges,{cpus,freeGb,heavy:!!timeline.era})):pickWorkers(workers,ranges,{cpus,freeGb,heavy:!!timeline.era});   // Cycles dùng card đồ họa: nhiều tiến trình chỉ tranh nhau một card
      const batches=[];
      if(n===1 && !skipSet.size) batches.push({only:null,first:1,last:expected,tail:''});            // 1 tien trinh: nhu truoc, khong loc canh
      else for(let k=0;k<ranges.length;){
        const part=[ranges[k]];                                                    // toi da SCENES_PER_RUN canh LIEN TIEP (khung lien nhau); gap do canh da ve xong thi tach lo moi
        while(part.length<SCENES_PER_RUN && k+part.length<ranges.length && ranges[k+part.length].start===part[part.length-1].end+1) part.push(ranges[k+part.length]);
        batches.push({only:part.map(r=>r.i),first:part[0].start,last:part[part.length-1].end,tail:''});
        k+=part.length;
      }
      batches.forEach((b,k)=>{b.dir=path.join(m,'b'+k);});
      onInfo?.({workers:n,engine:'Blender'});

      let failure=null, next=ranges.length?ranges[0].start:Infinity, ri=0, delivered=0, taken=0, consumed=0, pumping=Promise.resolve();
      const ready=new Map(), waiters=new Set();
      const wake=()=>{for(const w of [...waiters]){waiters.delete(w);w();}};
      const fail=e=>{if(!failure){failure=e;ctl.abort();}wake();};
      const batchOf=frame=>batches.find(b=>frame>=b.first&&frame<=b.last);
      const pump=()=>{
        pumping=pumping.then(async()=>{
          while(!failure && ready.has(next)){
            const b=ready.get(next);ready.delete(next);
            const file=path.join(b.dir,String(next).padStart(7,'0')+'.jpg');
            const bytes=await fs.readFile(file);
            await fs.unlink(file);
            if(bytes[0]!==255 || bytes[1]!==216) throw Error('Blender trả ảnh không hợp lệ.');
            if (signal?.aborted) throw fatal();
            if((await onFrame(bytes,next))?.stop) throw fatal();
            if(next===b.last){consumed++;wake();}
            delivered++;
            if(next===ranges[ri].end){ri++;next=ri<ranges.length?ranges[ri].start:Infinity;}   // het canh nay: nhay sang canh can ve ke tiep (bo qua canh da xong)
            else next++;
          }
        }).catch(fail);
      };

      const runBatch=async(b,k)=>{
        await fs.mkdir(b.dir,{recursive:true});
        const spec=path.join(m,'scene-'+k+'.json');
        await fs.writeFile(spec, JSON.stringify(b.only?{...T,only:b.only}:T));
        const child=launch(exe,['--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',script,'--',spec,b.dir],{
          stdio:['ignore','pipe','pipe'],windowsHide:true,signal:ctl.signal,killSignal:'SIGKILL',
        });
        children.add(child);
        onInfo?.({pids:[...children].map(c=>c.pid).filter(Boolean)});   // để app đo phần GPU do Blender chiếm
        let spawnError=null, complete=false, count=0, timer;
        const batchLabel=b.only?.length ? `cảnh ${b.only[0]+1}–${b.only.at(-1)+1}` : 'lô vẽ';
        onInfo?.({renderEvent:`Đang nạp ${batchLabel} (khung ${b.first}–${b.last}).`});
        child.once('error',e=>{spawnError=e;});
        const closed=new Promise(resolve=>child.once('close',resolve));
        const note=chunk=>{b.tail=(b.tail+chunk.toString()+'\n').slice(-5000);};
        const decoder=new StringDecoder('utf8');
        let fragment='';
        const diagnose=line=>{
          const fatalScene=invalidSceneLine(line);
          if(!fatalScene || failure || signal?.aborted) return;
          onInfo?.({renderEvent:fatalScene.message+' Không thử lại tự động.'});
          fail(fatalScene);
        };
        child.stderr.on('data',chunk=>{
          fragment+=decoder.write(chunk);
          const lines=fragment.split(/\r?\n/);
          fragment=lines.pop().slice(-5000);
          for(const line of lines){note(line);diagnose(line);}
        });
        const arm=()=>{clearTimeout(timer);timers.delete(timer);timer=setTimeout(()=>child.kill('SIGKILL'),5*60*1000);timer.unref();timers.add(timer);};
        arm();
        const lines=createInterface({input:child.stdout});
        for await(const line of lines){
          if(line==='MUSE_DONE'){complete=true;continue;}
          const hit=/^MUSE_FRAME (\d+)$/.exec(line);
          if(!hit){note(line);diagnose(line);continue;}
          arm();
          if(failure||ctl.signal.aborted) break;
          const f=Number(hit[1]);
          if(f!==b.first+count || f>b.last) throw Error('Blender trả khung hình không đúng thứ tự.');
          count++;
          if(count===1) onInfo?.({renderEvent:`Đã vẽ khung đầu của ${batchLabel}: khung ${f}.`});
          ready.set(f,b);pump();
        }
        clearTimeout(timer);timers.delete(timer);
        const code=await closed;
        fragment+=decoder.end();
        if(fragment){note(fragment);diagnose(fragment);}
        children.delete(child);
        onInfo?.({pids:[...children].map(c=>c.pid).filter(Boolean)});
        if(failure||signal?.aborted) return;
        const wanted=b.only?b.only.reduce((s,i)=>{const r=ranges.find(x=>x.i===i);return s+r.end-r.start+1;},0):expected;
        if(spawnError || code!==0 || !complete || count!==wanted){
          throw Error('Blender chưa dựng xong: '+ (spawnError?.message || b.tail.trim().split('\n').slice(-7).join('\n') || `${count} khung.`));
        }
      };

      const take=async()=>{
        for(;;){
          if(failure||taken>=batches.length) return -1;
          const cur=batches.findIndex(b=>next<=b.last);                 // lo trinh dang ghep o lo nao
          if(taken<(cur<0?batches.length:cur)+n*AHEAD) return taken++;
          await new Promise(resolve=>waiters.add(resolve));
        }
      };
      const lane=async()=>{
        for(;;){
          const k=await take();
          if(k<0) return;
          try{await runBatch(batches[k],k);}catch(e){fail(e);return;}
        }
      };
      await Promise.all(Array.from({length:n},lane));
      await pumping;
      if(failure) throw failure;
      if(signal?.aborted) throw fatal();
      if(delivered!==wantedTotal) throw Error('Blender chưa dựng xong: '+(batches.map(b=>b.tail.trim().split('\n').slice(-3).join('\n')).filter(Boolean).join('\n')||`${delivered}/${wantedTotal} khung.`));
    } finally {
      signal?.removeEventListener('abort',onAbort);
      for(const t of timers) clearTimeout(t);
      for(const child of children) if(child.exitCode===null && child.signalCode===null) await new Promise(resolve=>{child.once('close',resolve);child.kill('SIGKILL');});
      await fs.rm(m,{recursive:true,force:true});
    }
  };
}
module.exports={findBlender,createBlenderFrames,frameRanges,pickWorkers,assetsDir};
