const fs = require('node:fs/promises');
const path = require('node:path');
const {spawn,execFile} = require('node:child_process');
const {createInterface} = require('node:readline');
const {promisify} = require('node:util');
const check = promisify(execFile);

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

function createBlenderFrames(getSettings, {width, height, engine='BLENDER_EEVEE_NEXT', resolveBlender = () => findBlender(getSettings().lifeBlender)}={}) {
  return async ({timeline,fps,signal,onFrame,onInfo,dir})=>{
    const exe=await resolveBlender();
    if(signal?.aborted) throw signal.reason;
    const m=await fs.mkdtemp(path.join(dir,'blender-'));
    const fatal = () => Object.assign(Error('Đã dừng.'), {name:'AbortError'});
    let child, timer;
    try {
      const spec=path.join(m,'scene.json');
      const script=path.join(m,'life-blender.py');
      await fs.writeFile(script,await fs.readFile(path.join(__dirname,'life-blender.py'))); // External Blender cannot read Electron ASAR.
      await fs.writeFile(spec, JSON.stringify({...timeline,W:width||timeline.W,H:height||timeline.H,fps,engine}));
      child=spawn(exe,['--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',script,'--',spec,m],{
        stdio:['ignore','pipe','pipe'],windowsHide:true,signal,killSignal:'SIGKILL',
      });
      let tail='', spawnError=null;
      child.once('error',e=>{spawnError=e;});
      const closed = new Promise(resolve=>child.once('close',resolve));
      const note = chunk=>{tail=(tail+chunk.toString()+'\n').slice(-5000);};
      child.stderr.on('data',note);
      let count=0, complete=false;
      const lines=createInterface({input:child.stdout});
      const arm=()=>{clearTimeout(timer);timer=setTimeout(()=>child.kill('SIGKILL'),5*60*1000);timer.unref();};
      arm();
      onInfo?.({workers:1,engine:'Blender'});
      for await(const line of lines){
        if(line==='MUSE_DONE'){complete=true;continue;}
        const hit=/^MUSE_FRAME (\d+)$/.exec(line);
        if(!hit) { note(line);continue; }
        arm();
        if (signal?.aborted) throw fatal();
        const n=Number(hit[1]);
        if(n!==++count) throw Error('Blender trả khung hình không đúng thứ tự.');
        const file=path.join(m,String(n).padStart(7,'0')+'.jpg');
        const bytes=await fs.readFile(file);
        await fs.unlink(file);
        if(bytes[0]!==255 || bytes[1]!==216) throw Error('Blender trả ảnh không hợp lệ.');
        if((await onFrame(bytes))?.stop) throw fatal();
      }
      const code=await closed;
      if(signal?.aborted) throw fatal();
      if(spawnError || code!==0 || !complete || count!==Math.ceil(timeline.total*fps)){
        throw Error('Blender chưa dựng xong: '+ (spawnError?.message || tail.trim().split('\n').slice(-7).join('\n') || `${count} khung.`));
      }
    } finally {
      clearTimeout(timer);
      if(child && child.exitCode===null && child.signalCode===null) await new Promise(resolve=>{child.once('close',resolve);child.kill('SIGKILL');});
      await fs.rm(m,{recursive:true,force:true});
    }
  };
}
module.exports={findBlender,createBlenderFrames};
