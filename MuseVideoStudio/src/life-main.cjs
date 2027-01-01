// Tab «Truyện đời thường» ở tiến trình chính: danh sách truyện (settings.lifeRuns), soạn truyện bằng Muse, dựng video, các lệnh IPC.
// Gom riêng khỏi main.cjs: main.cjs chỉ tạo bộ này, thêm `handlers` và `status()` vào ảnh chụp trạng thái.
const Plan = require('./life-plan.js');
const Memory = require('./life-memory.cjs');
const Subtitle = require('./life-subtitle.js');
const { assetsDir } = require('./life-blender.cjs');
const { parseChatterbox, normExaggeration } = require('./story-voice.cjs');

const FOLDER = 'TruyenDoiThuong';
const WarThumb = require('./life-war-thumb.cjs');
const ToonThumb = require('./toon-thumb.cjs');
const ToonRhythm = require('./toon-rhythm.cjs');
const Cutout = require('./life-cutout.cjs');
const NamedLeads = require('./life-lead-portrait.cjs');
const ScenicPersepolis = require('./scenic-persepolis.cjs');
const NativePreflight = require('./life-native-preflight.cjs');
const ModelGap = require('./life-model-gap.cjs');
const lifeFolder = (output, id) => require('node:path').join(output, FOLDER, String(id || 'Truyen').replace(/[^\w-]/g, '') || 'Truyen');
const MUSIC_EXT = /\.(mp3|wav|m4a|aac|ogg|flac)$/i;
const THUMBS = 3;   // số ảnh bìa mỗi truyện

// Chặn máy ngủ khi đang vẽ (vẽ qua đêm mà máy tự ngủ là đứng giữa chừng). Trả về hàm nhả; ngoài Electron (khi chạy test) thì không làm gì.
function defaultKeepAwake() {
  try {
    const { powerSaveBlocker } = require('electron');
    if (!powerSaveBlocker) return () => {};
    const id = powerSaveBlocker.start('prevent-app-suspension');
    return () => { try { powerSaveBlocker.stop(id); } catch { /* bỏ qua */ } };
  } catch { return () => {}; }
}

function createLifeFeature({ fs, path, getSettings, getVoice, notify, save, atomic, freeStoryId, trashSaved, dialog, shell, getMain, ui = (vi, en) => vi, guard, writer, service, renderStill, checkBlender = async () => {}, openStudio = () => { throw Error('Bản này chưa kèm Live3D.'); }, checkFfmpeg = async () => {}, museImage = null, toonStill = null, downloads = () => '' , keepAwake = defaultKeepAwake, retryDelayMs = 30000, maxTries = 4}) {
  let state = { busy: false, phase: '', progress: '', error: '', runId: '' };
  const set = next => { state = { ...next }; notify(); };
  const runs = () => { const s = getSettings(); return s.lifeRuns || (s.lifeRuns = {}); };
  const historyOf = id => Memory.pastStories(runs(), getSettings().lifeLedger, id);
  const memorize = (id, meta, script) => { getSettings().lifeLedger = Memory.remember(getSettings().lifeLedger, Memory.entryOf(id, meta, script)); };
  const dirOf = id => lifeFolder(getSettings().output, id);
  const draftFile = id => path.join(dirOf(id), 'ban-nhap.json');
  const scriptFile = id => path.join(dirOf(id), 'kich-ban.json');
  const readJson = async file => { try { return JSON.parse(await fs.readFile(file, 'utf8')); } catch { return null; } };
  const isFile = async file => Boolean(file) && await fs.stat(file).then(x => x.isFile(), () => false);
  let cancelled = false;   // người dùng bấm Dừng khi đang dựng: không tự thử lại nữa
  let draftChain = Promise.resolve();
  const saveDraft = (id, draft) => { const file = draftFile(id); draftChain = draftChain.then(async () => { await fs.mkdir(path.dirname(file), { recursive: true }); await atomic(file, draft); }).catch(() => {}); return draftChain; };
  const musicOf = value => { const f = String(value || ''); if (!f) return ''; if (!MUSIC_EXT.test(f)) throw Error(ui('Nhạc nền phải là mp3, wav, m4a, aac, ogg hoặc flac.', 'Background music must be mp3, wav, m4a, aac, ogg or flac.')); return f; };

  // Giọng đọc tiếng Anh: giữ giọng người dùng chọn nếu có trong danh sách, không thì giọng mặc định hợp người kể.
  function pickVoice(wanted, narrator = '') {
    const info = (getVoice() && getVoice().status()) || {};
    if (parseChatterbox(wanted)) {     // giọng Chatterbox (chạy trên máy): cần đã cài Chatterbox và giọng còn trong danh sách
      if (!(info.ready && info.ready.chatterbox)) throw Error(ui('Chưa cài Chatterbox. Bấm «Cài Chatterbox» ở mục Giọng đọc, đợi cài xong rồi làm video (hoặc chọn giọng Microsoft).', 'Chatterbox is not installed yet. Press “Install Chatterbox”, wait for it to finish, or pick a Microsoft voice.'));
      if (((info.chatterbox && info.chatterbox.voices) || []).some(v => v.id === wanted)) return String(wanted);
      throw Error(ui('Giọng Chatterbox này không còn (file mẫu đã bị xóa). Chọn giọng khác.', 'That Chatterbox voice is gone (its sample was removed). Pick another voice.'));
    }
    if (!(info.ready && info.ready.edge)) throw Error(ui('Chưa cài giọng Microsoft (miễn phí). Bấm «Cài giọng miễn phí» ở mục Giọng đọc, đợi cài xong rồi làm video.', 'The free Microsoft voice is not installed yet. Press “Install free voice”, wait for it to finish, then make the video.'));
    const list = (info.edgeVoices || []).filter(v => v.lang === 'en' || v.lang === '*');
    if (!list.length) throw Error(ui('Chưa có giọng tiếng Anh trong danh sách giọng. Bấm «Cài lại giọng miễn phí» rồi thử lại.', 'There is no English voice in the voice list. Press “Reinstall free voice” and try again.'));
    const id = String(wanted || '');
    const prefer = narrator === 'woman' ? ['en-US-JennyNeural', 'en-US-AriaNeural', 'en-GB-SoniaNeural'] : ['en-US-GuyNeural', 'en-US-ChristopherNeural', 'en-GB-RyanNeural'];
    return (list.find(v => v.id === id) || prefer.map(p => list.find(v => v.id === p)).find(Boolean) || list[0]).id;
  }

  async function checks({ ffmpeg = true } = {}) {
    if (state.busy || writer.busy || service.busy) throw Error(ui('Đang làm video truyện, chờ xong hoặc bấm Dừng.', 'A story video is in progress. Wait for it to finish or press Stop.'));
    await guard();
    if (!getSettings().output) throw Error(ui('Chọn thư mục lưu video trước.', 'Choose the folder where videos are saved first.'));
    if (ffmpeg) await checkFfmpeg();
  }

  async function runTitles(id) {
    const meta = runs()[id];
    if (!meta) return null;
    const raw = await readJson(scriptFile(id));
    if (!raw) throw Error(ui('Chưa có truyện.', 'There is no story yet.'));
    const { script } = Plan.normalizeScript(raw);
    let out;
    try { out = await writer.titles({ script }); }
    catch (error) {
      if (!Plan.warTitleMode(script) || error?.name === 'AbortError') throw error;
      out = Plan.warTitleFallback(script);
    }
    const cachedThumbs = Array.isArray(meta.titleList?.thumbs) ? meta.titleList.thumbs : [];
    meta.titleList = { titles: out.titles.map((t,i) => ({ t, ...(out.meanings?.[i] ? { vi:out.meanings[i] } : {}) })), best: out.best, safe: out.safe, reason: out.reason, thumbs: Array.isArray(out.thumbs) && (!out.offline || out.thumbs.length) ? out.thumbs : cachedThumbs, ...(out.offline ? { offline:true } : {}), at: Date.now() };
    await save(); notify();
    return out;
  }

  // Dựng video từ truyện đã lưu (kịch bản kich-ban.json).
  async function runBuild(id) {
    const meta = runs()[id];
    if (!meta) return;
    set({ busy: true, phase: 'build', progress: ui('Đang chuẩn bị dựng video…', 'Preparing the video…'), error: '', runId: id });
    meta.status = 'building'; meta.error = ''; await save(); notify();
    cancelled = false;
    delete meta.renderTrace;
    const collectTrace = () => { const b = service.status?.(); if (b?.runId === id && Array.isArray(b.renderTrace)) meta.renderTrace = [...(meta.renderTrace || []), ...b.renderTrace].slice(-40); };
    const release = keepAwake();
    try {
      const script = await readJson(scriptFile(id));
      if (!script) throw Error(ui('Chưa có truyện để dựng.', 'There is no story to build yet.'));
      if (meta.nativeStage && meta.look !== 'toon' && script.scenes.some(s=>!s.nativeStage)) throw Error('Còn cảnh chưa có bản dựng Live3D mới. Không tự lấy cảnh mẫu thay.');
      // Truyện có xe / pháo mà Live3D chưa có mẫu của nước đó (và chưa được vẽ bù): nhờ Muse viết lệnh vẽ chi tiết rồi mới dựng, không bắt viết lại truyện.
      if (meta.nativeStage && meta.look !== 'toon' && writer.heal && ModelGap.collect(script).size && !ModelGap.complete(script)) {
        set({ busy: true, phase: 'build', progress: ui('Live3D chưa có mẫu xe / pháo của nước này: Muse đang vẽ chi tiết…', 'Live3D has no model for this vehicle / gun yet: Muse is drawing it in detail…'), error: '', runId: id });
        const said = await writer.heal({ script });
        if (said.length) { await atomic(scriptFile(id), script); meta.drawNotes = said; }
      }
      let result;
      // Lỗi lặt vặt (Blender tắt, thiếu RAM tạm thời…): tự thử lại, các cảnh đã vẽ xong được giữ nên chỉ vẽ tiếp chỗ dở. Bấm Dừng thì không thử lại.
      for (let attempt = 1; ; attempt++) {
        try {
          result = await service.make({ runId: id, dir: dirOf(id), name: meta.name, config: { voice: meta.voice, emotion: meta.emotion, tempo: meta.tempo, voiceVolume: meta.voiceVolume, music: meta.music, musicVolume: meta.musicVolume, workers: meta.workers, quality: meta.quality, subtitle: meta.subtitle, style: meta.style, look: meta.look || '' }, script });
          collectTrace();
          break;
        } catch (err) {
          collectTrace();
          if (err.name === 'AbortError' || err.code === 'LIVE3D_INVALID_SCENE' || cancelled || attempt >= maxTries) throw err;
          set({ busy: true, phase: 'build', progress: ui(`Vẽ gặp lỗi (lần ${attempt}/${maxTries}): ${String(err.message).slice(0, 120)}. Tự thử lại sau ${Math.round(retryDelayMs / 1000)} giây, các cảnh đã vẽ xong được giữ.`, `Rendering hit an error (try ${attempt}/${maxTries}): ${String(err.message).slice(0, 120)}. Retrying in ${Math.round(retryDelayMs / 1000)} s; finished scenes are kept.`), error: '', runId: id });
          for (let w = 0; w < retryDelayMs && !cancelled; w += 250) await new Promise(r => setTimeout(r, Math.min(250, retryDelayMs - w)));
          if (cancelled) { const a = Error('aborted'); a.name = 'AbortError'; throw a; }
        }
      }
      Object.assign(meta, { status: 'done', output: result.output, seconds: Math.round(result.seconds), scenes: result.scenes, builtAt: Date.now(), error: '', publish: result.publish || null, publishFile: result.publishFile || '', nativeThumbFrames: result.nativeThumbFrames || [] });
      set({ busy: false, phase: 'done', progress: ui('Video truyện đã dựng xong', 'The story video is ready'), error: '', runId: id });
    } catch (e) {
      const stopped = e.name === 'AbortError' || cancelled;
      meta.status = (await isFile(meta.output)) ? 'done' : 'script';
      meta.error = stopped ? '' : e.message;
      set({ busy: false, phase: '', progress: '', error: stopped ? ui('Đã dừng dựng video. Truyện vẫn còn và các cảnh đã vẽ xong được giữ lại: bấm «Dựng video» để vẽ tiếp từ chỗ dừng (giữ nguyên chất lượng và lời đọc; đổi chất lượng thì phải vẽ lại).', 'Build stopped. The story and every scene already drawn are kept: press “Build video” to continue from where it stopped (keep the same quality and voice; changing the quality redraws everything).') : e.message, runId: id });
    } finally { release(); await save(); notify(); }
  }

  // Muse viết truyện; auto=true thì dựng luôn video khi viết xong.
  async function runWrite(id, { auto }) {
    const meta = runs()[id];
    if (!meta) return;
    set({ busy: true, phase: 'write', progress: ui('Muse đang viết truyện…', 'Muse is writing the story…'), error: '', runId: id });
    meta.status = 'writing'; meta.error = ''; await save(); notify();
    let written = false;
    try {
      const draft = await readJson(draftFile(id));
      const history = historyOf(id);
      const automatic = Boolean(meta.autoTopic || !meta.topic);
      if (automatic && meta.look !== 'toon' && !Plan.recipeOf(meta.storyRecipe) && !draft?.outline) {   // Chiến tranh 2D: không bốc «hướng tập» kiểu kịch của tab 3D
        meta.storyRecipe = Plan.selectRecipe({ category: meta.category, history, kind: meta.warSetup?.kind || meta.warKind, era: meta.warSetup?.era || meta.era }).id;
        meta.autoTopic = true;
        await save();
      }
      const avoid = history.map(r => r.title).filter(Boolean);
      const titles = avoid.slice(0, 12);
      const result = await writer.write({
        options: { topic: automatic ? '' : meta.topic, storyRecipe: meta.storyRecipe, history, category: meta.category, era: meta.era, warKind: meta.warKind, warSetup: meta.warSetup, mode: meta.mode, nativeStage: meta.nativeStage === true, cinematic: meta.nativeStage === true, minutes: meta.minutes, narrator: meta.narrator, avoid, titles, look: meta.look || '', toonKind: meta.toonKind || '' },
        resume: draft && draft.outline ? draft : null,
        onDraft: d => { void saveDraft(id, d); },
        onOutline: o => {
          if (!o?.title) return;
          if (automatic) { meta.topic = o.title; meta.name = o.title; meta.autoTopic = true; }
          meta.storySignature = { hook: o.hook || '', premise: o.premise || '', turn: o.turn || '', opening: o.scenes?.[0]?.place || '', ...(o.era ? { era: o.era, warKind: meta.warSetup?.kind || meta.warKind || '', vantage: meta.warSetup?.vantage || '', weather: o.weather || meta.warSetup?.weather || '', sides: o.sides || meta.warSetup?.sides || [], signature: o.signature || '', event: o.history?.event || '' } : {}) };
          void save(); notify();
        }
      });
      await draftChain;
      // lệnh vẽ: giữ ý của Muse, chỗ nào trùng video trước thì đổi (chỉ truyện đời thường; truyện chiến tranh có bộ cảnh riêng)
      if (!result.script.era) result.script.look = Memory.freshLook(result.script.look, history, `${id}|${result.script.title}`, (result.script.cast || []).map(c => c.id));
      memorize(id, meta, result.script);
      if (result.script.look) meta.storySignature = { ...(meta.storySignature || {}), look: result.script.look };
      await fs.mkdir(dirOf(id), { recursive: true });
      await atomic(scriptFile(id), result.script);
      meta.name = meta.name || result.script.title || meta.topic;
      meta.title = result.script.title || meta.topic;
      meta.scenes = result.script.scenes.length;
      meta.status = 'script';
      set({ busy: false, phase: 'script', progress: ui(`Muse đã viết xong truyện ${meta.scenes} cảnh`, `Muse finished the story (${meta.scenes} scenes)`), error: '', runId: id });
      written = true;
    } catch (e) {
      meta.status = 'draft';
      meta.error = e.name === 'AbortError' ? '' : e.message;
      set({ busy: false, phase: '', progress: '', error: e.name === 'AbortError' ? ui('Đã dừng viết truyện. Bấm «Viết tiếp» để làm tiếp từ chỗ dở.', 'Writing stopped. Press “Continue writing” to resume where it stopped.') : e.message, runId: id });
    } finally { await draftChain; await save(); notify(); }
    if (written) await runTitles(id).catch(() => {});   // 10 tiêu đề hút nhấp: lỗi thì bỏ qua, bấm nút viết lại sau cũng được
    if (written && auto) await runBuild(id);
  }

  let blenderSetup;
  async function prepareBlender() {
    if (blenderSetup) throw Error('Muse đang chuẩn bị Blender.');
    const controller = new AbortController();
    blenderSetup = controller;
    set({ busy: true, phase: 'blender', progress: 'Đang kiểm tra Blender…', error: '', runId: '' });
    try {
      await checkBlender({ signal: controller.signal, report: (stage, pct) => {
        const progress = stage === 'retry' ? 'Đang thử máy chủ Blender dự phòng…'
          : stage === 'extract' ? 'Đang giải nén Blender…'
          : stage === 'check' ? 'Đang kiểm tra Blender trước khi dựng…'
          : `Đang tải Blender lần đầu (khoảng 383 MB) · ${pct}%`;
        set({ progress });
      } });
      return !controller.signal.aborted;
    } catch (e) {
      if (controller.signal.aborted) return false;
      throw e;
    } finally {
      blenderSetup = null;
      set({ busy: false, phase: '', progress: '' });
    }
  }

  const handlers = {
    lifeOpenStudio: async () => openStudio(),
    lifeChooseBlender: async () => {
      const picked = await dialog.showOpenDialog(getMain(), {title:'Chọn Blender 4.2 trở lên',properties:['openFile'],...(process.platform==='win32'?{filters:[{name:'Blender',extensions:['exe']}]}:{})});
      if (!picked.canceled && picked.filePaths[0]) {
        const {findBlender}=require('./life-blender.cjs');
        getSettings().lifeBlender=await findBlender(picked.filePaths[0]);await save();notify();
      }
      return {path:getSettings().lifeBlender||''};
    },
    // Chiến tranh 2D: chọn một video mẫu để đo nhịp cắt (độ dài từng cú máy). Lưu bản tóm tắt trong cài đặt; lần dựng sau cắt theo nhịp đó.
    lifeChooseRhythm: async () => {
      const picked = await dialog.showOpenDialog(getMain(), {title:ui('Chọn video mẫu để dựng theo nhịp cắt','Choose a sample video to match its cutting pace'),properties:['openFile'],filters:[{name:ui('Video','Video'),extensions:['mp4','mov','mkv','webm','m4v','avi']}]});
      if (picked.canceled || !picked.filePaths[0]) return {rhythm:getSettings().lifeRhythm||null};
      const file=picked.filePaths[0];
      const t=await require('./merge.cjs').checkTools(getSettings().ffmpeg||'ffmpeg');
      const r=await ToonRhythm.measure(t.ffmpeg,file);
      getSettings().lifeRhythm={...r,name:path.basename(file),measuredAt:Date.now()};await save();notify();
      return {rhythm:getSettings().lifeRhythm};
    },
    lifeClearRhythm: async () => { delete getSettings().lifeRhythm; await save(); notify(); return {rhythm:null}; },
    lifeBlenderThumb: async data => {
      const id=String(data?.runId||''),meta=runs()[id];
      if(!meta || !renderStill || service.busy || state.busy || writer.busy) throw Error('Không thể dựng ảnh lúc này.');
      await guard();
      const preview=data?.preview===true;
      const raw=preview ? data.script : await readJson(scriptFile(id));
      if(!raw) throw Error('Chưa có truyện để dựng ảnh.');
      const {script}=Plan.normalizeScript(raw);
      const timeline=Plan.compile(script,{style:meta.style});
      const index=Math.max(0,Math.min(2,Math.floor(Number(data.index)||0)));
      const war=!preview && Boolean(timeline.era);
      if(war) {
        ScenicPersepolis.applyPersepolisDressing(timeline,script);
        NamedLeads.planLeadPortraits(timeline,script);
      }
      if(war && meta.nativeThumbFrames?.[index]){
        const image=await fs.readFile(WarThumb.thumbPath(dirOf(id),index)).catch(()=>null);
        if(image) return {image, source:'live3d', moment:meta.nativeThumbFrames[index]};
      }
      const pick=preview ? {scene:Math.max(0,Math.min(timeline.scenes.length-1,Math.floor(Number(data.scene)||0))),lt:Number(data.seconds)||0}
        : (war ? WarThumb.commanderMoments(timeline,THUMBS) : Plan.thumbMoments(timeline,THUMBS))[index];
      if(!pick || !timeline.scenes[pick.scene])throw Error(war ? 'Chưa có cảnh Live3D để làm ảnh bìa. Không dùng ảnh hoặc cảnh thay thế.' : 'Không tìm được cảnh để dựng ảnh.');
      const sc=timeline.scenes[pick.scene], duration=sc.t1-sc.t0;
      const fraction=Math.max(0,Math.min(.98,(Number(pick.lt)||0)/Math.max(.05,duration)));
      const staged={...sc,t0:0,t1:war ? duration : 1/timeline.fps,captions:[],...(war ? {
        noFadeIn:true,noFadeOut:true,opening:false,chapter:undefined,
        ...(sc.namedPortrait?{namedPortrait:{...sc.namedPortrait,t0:sc.namedPortrait.t0-sc.t0,t1:sc.namedPortrait.t1-sc.t0}}:{})
      } : {}),shotPlan:preview || war ? sc.shotPlan : [{p:0,type:pick.type||'close',focus:pick.focus}]};
      if(war) NativePreflight.assertNativeStages({...timeline,scenes:[staged]});
      if (!sc.nativeStage && !await prepareBlender()) return null;
      let jpg;
      await renderStill({dir:dirOf(id),requireLive3D:war,fps:timeline.fps,timeline:{...timeline,W:preview?960:timeline.W,H:preview?540:timeline.H,total:1/timeline.fps,thumbPhase:fraction,thumbDur:duration,...(war?{thumbLiveAt:fraction*duration,thumbLiveStrict:true}:{}),scenes:[staged]},onFrame:(bytes)=>{jpg=bytes;}});
      return {image:jpg,...(war ? {source:'live3d',moment:pick} : {})};
    },
    // Ảnh bìa tab «Chiến tranh 2D»: bộ vẽ 2D vẽ một khung cận mặt người chính (anh-bia/khung2d-N.jpg) làm tham chiếu kiểu vẽ, rồi Muse vẽ TRỌN ảnh bìa theo kiểu đó (anh-bia/bia2d-N).
    // Không bao giờ dùng cảnh 3D. Muse lỗi: trả khung 2D cận cảnh kèm lỗi để giao diện báo rõ. reuse=true: chỉ đọc ảnh đã có (không tốn lượt vẽ).
    lifeToonThumb: async data => {
      const id=String(data?.runId||''),meta=runs()[id];
      if(!meta) throw Error('Không thấy truyện này.');
      const index=Math.max(0,Math.min(THUMBS-1,Math.floor(Number(data?.index)||0)));
      const dir=path.join(dirOf(id),'anh-bia'), ref=path.join(dir,`khung2d-${index+1}.jpg`);
      const find=async name=>{ for(const f of WarThumb.artCandidates(dir,name)) if(await isFile(f)) return f; return ''; };
      if(data?.reuse===true){ const f=await find(`bia2d-${index+1}`)||(await isFile(ref)?ref:''); return f?{image:await fs.readFile(f),source:f===ref?'frame':'muse'}:null; }
      if(service.busy || state.busy || writer.busy) throw Error('Đang viết hoặc dựng truyện. Chờ xong rồi tạo ảnh bìa.');
      await guard();
      const raw=await readJson(scriptFile(id));
      if(!raw) throw Error('Chưa có truyện để làm ảnh bìa.');
      const {script}=Plan.normalizeScript(raw);
      const timeline=Plan.compile(script,{style:meta.style,look:'toon'});
      const pick=ToonThumb.pick(timeline,THUMBS)[index];
      if(!pick) throw Error('Truyện chưa có cảnh có người để làm ảnh bìa.');
      if(!toonStill) throw Error('Bản này chưa vẽ được khung 2D cho ảnh bìa.');
      await fs.mkdir(dir,{recursive:true});
      const frame=await toonStill(ToonThumb.stillTimeline(timeline,pick));
      if(!frame||frame[0]!==255) throw Error('Bộ vẽ 2D chưa trả khung cận cảnh cho ảnh bìa.');
      await fs.writeFile(ref,frame);
      for(const f of WarThumb.artCandidates(dir,`bia2d-${index+1}`)) await fs.rm(f,{force:true}).catch(()=>{});
      if(!museImage) return {image:frame,source:'frame',error:'Bản này chưa nối được Muse để vẽ ảnh bìa.'};
      const sc=timeline.scenes[pick.scene]||{};
      try{
        const out=await museImage({prompt:ToonThumb.coverPrompt({title:script.title,hook:script.hook,era:script.era,narration:(script.scenes||[])[pick.scene]?.narration||sc.narration,subjects:script.keywords,face:pick.face,side:pick.side}),references:[ref],dir,name:`bia2d-${index+1}`});
        return {image:await fs.readFile(out),source:'muse'};
      }catch(e){ return {image:frame,source:'frame',error:e.message||String(e)}; }
    },
    // Ảnh bìa kiểu phối ảnh (truyện chiến tranh): MỘT nền minh họa Muse vẽ cho mỗi ảnh (nen-N, không có người). Nhân vật là nhân vật 3D của Muse (lifeThumbCut).
    // Mọi ảnh lưu trong anh-bia/ để «Vẽ lại chữ» dùng lại, không tốn thêm lượt vẽ. reuse=true: chỉ lấy ảnh đã có (chưa có nền thì trả null).
    lifeThumbArt: async data => {
      const id=String(data?.runId||''),meta=runs()[id];
      if(!meta) throw Error('Không thấy truyện này.');
      const index=Math.max(0,Math.min(THUMBS-1,Math.floor(Number(data?.index)||0)));
      const dir=path.join(dirOf(id),'anh-bia');
      const find=async name=>{ for(const f of WarThumb.artCandidates(dir,name)) if(await isFile(f)) return f; return ''; };
      const pack=async()=>{ const f=await find(`nen-${index+1}`); return {back:f?await fs.readFile(f):null,source:'ai'}; };
      if(data?.reuse===true){ const r=await pack(); return r.back?r:null; }
      if(!museImage) throw Error('Bản này chưa nối được Muse để vẽ ảnh bìa.');
      if(service.busy || state.busy || writer.busy) throw Error('Đang viết hoặc dựng truyện. Chờ xong rồi tạo ảnh bìa.');
      await guard();
      const raw=await readJson(scriptFile(id));
      if(!raw) throw Error('Chưa có truyện để làm ảnh bìa.');
      const {script}=Plan.normalizeScript(raw);
      await fs.mkdir(dir,{recursive:true});
      const subjects=Array.isArray(script.keywords)?script.keywords:[];
      const scenes=script.scenes||[],moment=meta.nativeThumbFrames?.[index];
      const sc=scenes[Number.isInteger(moment?.scene)?moment.scene:Math.floor((index+.5)/THUMBS*scenes.length)]||scenes[0]||{};
      const old=[]; for(const f of WarThumb.artCandidates(dir,`nen-${index+1}`)) if(await isFile(f)) old.push(f);
      const out=await museImage({prompt:WarThumb.backdropPrompt({title:script.title,hook:script.hook,context:String(script.context||'').split(/(?<=[.!?])\s+/)[0],narration:sc.narration,subjects,era:script.era}),references:[],dir,name:`nen-${index+1}`});
      for(const f of old) if(path.resolve(f).toLowerCase()!==path.resolve(out).toLowerCase()) await fs.rm(f,{force:true}).catch(()=>{});
      return pack();
    },
    // Nhân vật 3D của Muse tách nền cho ảnh bìa: với mỗi vai (lính ta, xe, quân địch) dựng Live3D HAI lần cùng góc máy, có và không có nhân vật; giao diện lấy phần khác nhau làm lớp tách nền.
    // Hai ảnh của mỗi vai lưu ở anh-bia/cat-<vai>-a|b.jpg, dựng một lần dùng chung cả 3 ảnh bìa. reuse=true: chỉ đọc ảnh đã dựng (chưa có thì trả null). Vai nào lỗi thì bỏ vai đó.
    lifeThumbCut: async data => {
      const id=String(data?.runId||''),meta=runs()[id];
      if(!meta) throw Error('Không thấy truyện này.');
      const dir=path.join(dirOf(id),'anh-bia');
      const read=async f=>fs.readFile(path.join(dir,f)).catch(()=>null);
      const raw=await readJson(scriptFile(id));
      if(!raw) throw Error('Chưa có truyện để làm ảnh bìa.');
      const {script}=Plan.normalizeScript(raw);
      const timeline=Plan.compile(script,{style:meta.style});
      const casts=Cutout.pickCast(timeline), cuts=[];
      let lastError='';
      for(const pick of casts){
        const a=await read(Cutout.fileName(pick,'A')), b=await read(Cutout.fileName(pick,'B'));
        if(a && b && data?.force!==true){ cuts.push({role:pick.role,kind:pick.kind,a,b}); continue; }
        if(data?.reuse===true) continue;
        if(!renderStill) throw Error('Không thể dựng ảnh lúc này.');
        if(service.busy || state.busy || writer.busy) throw Error('Đang viết hoặc dựng truyện. Chờ xong rồi tạo ảnh bìa.');
        await guard();
        await fs.mkdir(dir,{recursive:true});
        try{
          const frames={};
          for(const variant of ['A','B']){
            const built=Cutout.cutoutTimeline(timeline,pick,variant);
            NativePreflight.assertNativeStages(built.timeline);
            let jpg=null;
            await renderStill({dir:dirOf(id),requireLive3D:true,fps:timeline.fps,timeline:{...built.timeline,W:1920,H:1080,total:1/timeline.fps,thumbPhase:built.liveAt/built.seconds,thumbDur:built.seconds,thumbLiveAt:built.liveAt,thumbLiveStrict:true},onFrame:bytes=>{jpg=bytes;}});
            if(!jpg) throw Error('Live3D không trả ảnh.');
            frames[variant]=jpg;
          }
          await fs.writeFile(path.join(dir,Cutout.fileName(pick,'A')),frames.A);
          await fs.writeFile(path.join(dir,Cutout.fileName(pick,'B')),frames.B);
          cuts.push({role:pick.role,kind:pick.kind,a:frames.A,b:frames.B});
        }catch(e){ lastError=String(e&&e.message||e); }
      }
      if(!cuts.length){ if(data?.reuse===true) return null; throw Error(lastError||'Truyện này chưa có đơn vị nào để dựng nhân vật 3D.'); }
      return {cuts};
    },
    // Gõ đề tài (hoặc để trống cho Muse tự chọn). auto=true: viết xong dựng luôn; false: chỉ viết truyện để xem và sửa.
    lifeMake: async data => {
      await checks();
      const all = runs(), resumeId = String(data?.resumeId || '');
      let runId;
      if (resumeId && all[resumeId] && ['draft', 'writing'].includes(all[resumeId].status)) {
        runId = resumeId;
        const voice = pickVoice(data?.voice || all[runId].voice, all[runId].narrator);
        if (!all[runId].nativeStage && all[runId].look !== 'toon' && data?.auto !== false && !await prepareBlender()) return null;
        Object.assign(all[runId], { voice, ...(data?.emotion !== undefined ? { emotion: normExaggeration(data.emotion) } : {}), ...(data?.voiceVolume !== undefined ? { voiceVolume: Plan.options({ voiceVolume: data.voiceVolume }).voiceVolume } : {}), ...(data?.tempo !== undefined ? { tempo: Plan.options({ tempo: data.tempo }).tempo } : {}), workers: Plan.options({ workers: data?.workers }).workers, quality: Plan.options({ quality: data?.quality ?? all[runId].quality }).quality, subtitle: Plan.options({ subtitle: data?.subtitle ?? all[runId].subtitle }).subtitle, style: Plan.options({ style: data?.style ?? all[runId].style }).style, music: musicOf(data?.music ?? all[runId].music) });
      } else {
        const config = Plan.options(data);
        const bad = Plan.problems(config);
        if (bad.length) throw Error(bad[0]);
        const voice = pickVoice(config.voice, config.narrator);
        if (!config.nativeStage && data?.look !== 'toon' && data?.auto !== false && !await prepareBlender()) return null;
        const base = (config.topic || 'Tu-chon').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/gi, 'd').replace(/[^A-Za-z0-9]+/g, '-').slice(0, 30);
        runId = await freeStoryId(base, { output: getSettings().output, jobs: [], folderOf: lifeFolder, fallback: 'Truyen' });
        const group = Plan.categoryOf(config.category), history = historyOf(runId), war = config.category === 'war';
        const warSetup = war ? Plan.selectWarSetup({ era: config.era, kind: config.warKind, history }) : null;
        const recipe = config.topic || data?.look === 'toon' ? null : Plan.selectRecipe({ category: config.category, history, kind: warSetup?.kind, era: warSetup?.era });
        all[runId] = { look: data?.look === 'toon' ? 'toon' : '', toonKind: data?.look === 'toon' ? config.toonKind || '' : '', name: config.topic || (group ? 'Muse tự chọn: ' + group.label : 'Muse tự chọn đề tài'), topic: config.topic, autoTopic: !config.topic, storyRecipe: recipe?.id || '', mode: config.mode, nativeStage: config.nativeStage, category: config.topic && !war ? '' : config.category, ...(war ? { era: warSetup.era, warKind: warSetup.kind, warSetup } : {}), minutes: config.minutes, narrator: config.narrator, language: 'en', voice, emotion: normExaggeration(data?.emotion), tempo: config.tempo, voiceVolume: config.voiceVolume, music: musicOf(config.music), musicVolume: config.musicVolume, workers: config.workers, quality: config.quality, subtitle: config.subtitle, style: config.style, status: 'writing', createdAt: Date.now(), error: '' };
        for (const k of Object.keys(all).slice(0, Math.max(0, Object.keys(all).length - 40))) delete all[k];
      }
      await fs.mkdir(dirOf(runId), { recursive: true });
      await save(); notify();
      void runWrite(runId, { auto: data?.auto !== false });
      return { runId };
    },
    // Tệp font cho khung xem trước phụ đề (CSP không cho nạp font từ tệp, nên gửi byte sang giao diện)
    lifeFont: async data => {
      const f = Subtitle.fontOf({ font: String(data?.id || '') });
      try { const bytes = await fs.readFile(path.join(assetsDir(), 'fonts', f.file)); return { id: Subtitle.byId(String(data?.id || '')).id, bytes: new Uint8Array(bytes) }; } catch { return null; }
    },
    lifeCancel: async () => { cancelled = true; if (blenderSetup) blenderSetup.abort(); else { writer.cancel(); service.cancel(); } return true; },
    // Dựng (lại) video từ truyện đã có; nhận giọng / tốc độ / nhạc / số cửa sổ vẽ mới.
    lifeRender: async data => {
      await checks();
      const id = String(data?.runId || ''), meta = runs()[id];
      if (!meta) throw Error(ui('Không thấy truyện này.', 'That story was not found.'));
      if (!(await isFile(scriptFile(id)))) throw Error(ui('Chưa có truyện. Bấm «Viết tiếp» hoặc viết truyện trước.', 'There is no story yet. Press “Continue writing” or write the story first.'));
      const voice = pickVoice(data?.voice !== undefined ? data.voice : meta.voice, meta.narrator);
      if (!meta.nativeStage && meta.look !== 'toon' && !await prepareBlender()) return null;
      meta.voice = voice;
      if (data?.tempo !== undefined) meta.tempo = Plan.options({ tempo: data.tempo }).tempo;
      if (data?.voiceVolume !== undefined) meta.voiceVolume = Plan.options({ voiceVolume: data.voiceVolume }).voiceVolume;
      if (data?.emotion !== undefined) meta.emotion = normExaggeration(data.emotion);
      if (data?.music !== undefined) meta.music = musicOf(data.music);
      if (data?.musicVolume !== undefined) meta.musicVolume = Plan.options({ musicVolume: data.musicVolume }).musicVolume;
      // «Chất lượng vẽ», «Số luồng vẽ» và phụ đề chọn lại lúc bấm «Dựng video» phải có hiệu lực (trước đây giữ giá trị lúc tạo truyện)
      if (data?.workers !== undefined) meta.workers = Plan.options({ workers: data.workers }).workers;
      if (data?.quality !== undefined) meta.quality = Plan.options({ quality: data.quality }).quality;
      if (data?.subtitle !== undefined) meta.subtitle = Plan.options({ subtitle: data.subtitle }).subtitle;
      if (data?.style !== undefined) meta.style = Plan.options({ style: data.style }).style;
      if (data?.name) meta.name = String(data.name).slice(0, 120);
      await save(); notify();
      void runBuild(id);
      return { runId: id };
    },
    lifeScript: async data => {
      const id = String(data?.runId || ''), meta = runs()[id];
      if (!meta) throw Error(ui('Không thấy truyện này.', 'That story was not found.'));
      const raw = await readJson(scriptFile(id));
      if (!raw) return { script: null, issues: [], meta };
      return { script: raw, issues: Plan.normalizeScript(raw).issues, meta };
    },
    lifeSaveScript: async data => {
      const id = String(data?.runId || ''), meta = runs()[id];
      if (!meta) throw Error(ui('Không thấy truyện này.', 'That story was not found.'));
      if (state.busy && state.runId === id) throw Error(ui('Truyện này đang được làm. Bấm Dừng trước khi sửa.', 'This story is in progress. Press Stop before editing.'));
      if (!data?.script || !Array.isArray(data.script.scenes)) throw Error(ui('Truyện không hợp lệ.', 'Invalid story.'));
      const { script, issues } = Plan.normalizeScript(data.script);
      if (!script.scenes.length) throw Error(ui('Truyện chưa có cảnh nào có lời đọc.', 'The story has no scene with narration.'));
      await fs.mkdir(dirOf(id), { recursive: true });
      await atomic(scriptFile(id), data.script);
      meta.title = script.title; meta.scenes = script.scenes.length; meta.name = script.title || meta.name;
      if (meta.status === 'draft') meta.status = 'script';
      await save(); notify();
      return { issues };
    },
    lifeTitles: async data => {
      const id = String(data?.runId || ''), meta = runs()[id];
      if (!meta) throw Error(ui('Không thấy truyện này.', 'That story was not found.'));
      await checks({ ffmpeg:!Plan.warTitleMode(meta) });
      return runTitles(id);
    },
    // Ảnh bìa YouTube: giao diện vẽ ảnh JPEG (cùng bộ vẽ với video) rồi gửi về đây để lưu cạnh video: <thư mục truyện>/anh-bia/anh-bia-N.jpg.
    lifeThumbSet: async data => {
      const id = String(data?.runId || ''), meta = runs()[id];
      if (!meta) throw Error(ui('Không thấy truyện này.', 'That story was not found.'));
      const index = Math.round(Number(data?.index));
      if (!(index >= 0 && index < THUMBS)) throw Error(ui('Số thứ tự ảnh bìa không hợp lệ.', 'Invalid thumbnail number.'));
      const image = data?.image, buf = Buffer.isBuffer(image) ? image : image instanceof ArrayBuffer ? Buffer.from(image) : ArrayBuffer.isView(image) ? Buffer.from(image.buffer, image.byteOffset, image.byteLength) : null;
      if (!buf || buf.length < 2000 || buf.length > 8 * 1024 * 1024 || buf[0] !== 0xff || buf[1] !== 0xd8) throw Error(ui('Ảnh bìa không hợp lệ (cần ảnh JPEG).', 'Invalid thumbnail (a JPEG image is required).'));
      const dir = path.join(dirOf(id), 'anh-bia'), file = path.join(dir, `anh-bia-${index + 1}.jpg`);
      await fs.mkdir(dir, { recursive: true });
      await fs.writeFile(file + '.tmp', buf); await fs.rename(file + '.tmp', file);
      const sp = data?.spec && typeof data.spec === 'object' ? data.spec : {}, id24 = v => String(v || '').replace(/[^\w-]/g, '').slice(0, 24);
      const spec = { scene: Math.max(0, Math.min(999, Math.round(Number(sp.scene)) || 0)), lt: Math.max(0, Math.min(600, Number(sp.lt) || 0)), focus: id24(sp.focus), other: id24(sp.other), type: ['close', 'two', 'medium'].includes(sp.type) ? sp.type : 'close', theme: Math.max(0, Math.min(2, Math.round(Number(sp.theme)) || 0)) };
      const list = Array.isArray(meta.thumbs) ? meta.thumbs.slice(0, THUMBS) : [];
      list[index] = { file, text: String(data?.text == null ? '' : data.text).replace(/\s+/g, ' ').trim().slice(0, 40), spec, at: Date.now() };
      meta.thumbs = Array.from({ length: Math.max(list.length, index + 1) }, (_, i) => list[i] || null);
      await save(); notify();
      return { file };
    },
    // «Lưu ảnh bìa…»: hộp «Lưu như…» để chép ảnh bìa ra nơi khác (tên mặc định theo tiêu đề đăng).
    lifeThumbSave: async data => {
      const id = String(data?.runId || ''), meta = runs()[id], t = meta && Array.isArray(meta.thumbs) ? meta.thumbs[Math.round(Number(data?.index))] : null;
      if (!t || !(await isFile(t.file))) throw Error(ui('Chưa có ảnh bìa để lưu. Bấm «Tạo ảnh bìa» trước.', 'There is no thumbnail to save yet. Press “Create thumbnails” first.'));
      const safeTitle = String((meta.publish && meta.publish.title) || meta.title || meta.name || 'thumbnail').replace(/[\\/:*?"<>|\x00-\x1f]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 100) || 'thumbnail';
      const picked = await dialog.showSaveDialog(getMain(), { title: ui('Lưu ảnh bìa về', 'Save thumbnail'), defaultPath: path.join(downloads(), `${safeTitle} - thumbnail ${Math.round(Number(data.index)) + 1}.jpg`), filters: [{ name: 'JPEG', extensions: ['jpg', 'jpeg'] }] });
      if (picked.canceled || !picked.filePath) return false;
      const dest = /\.jpe?g$/i.test(picked.filePath) ? picked.filePath : picked.filePath + '.jpg';
      if (path.resolve(dest).toLowerCase() !== path.resolve(t.file).toLowerCase()) await fs.copyFile(t.file, dest);
      shell.showItemInFolder(dest);
      return { file: dest };
    },
    lifeRemove: async data => {
      const id = String(data?.runId || ''), meta = runs()[id];
      if (!meta) throw Error(ui('Không thấy truyện này.', 'That story was not found.'));
      if (state.busy && state.runId === id) throw Error(ui('Truyện này đang được làm. Bấm Dừng trước khi xóa.', 'This story is in progress. Press Stop before deleting.'));
      // xóa video nhưng sổ nhớ vẫn giữ, để truyện sau không lặp lại đề tài và bộ cảnh đã dùng
      if (meta.storySignature || meta.title) memorize(id, meta, null);
      delete runs()[id];
      const trashed = data?.deleteFiles === true ? await trashSaved({ folders: [dirOf(id)] }) : 0;
      await save(); notify();
      return { removed: { runId: id, trashed } };
    },
    lifeReveal: async data => {
      const id = String(data?.runId || ''), meta = runs()[id];
      if (meta && await isFile(meta.output)) shell.showItemInFolder(meta.output);
      else if (getSettings().output && meta) { await fs.mkdir(dirOf(id), { recursive: true }); await shell.openPath(dirOf(id)); }
      return true;
    },
    lifeSave: async data => {
      const meta = runs()[String(data?.runId || '')], out = meta?.output;
      if (!(await isFile(out))) throw Error(ui('Chưa có video hoàn chỉnh để lưu.', 'There is no finished video to save yet.'));
      const safeTitle = meta?.publish?.title ? String(meta.publish.title).replace(/[\\/:*?"<>|\x00-\x1f]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 100) : '';
      const picked = await dialog.showSaveDialog(getMain(), { title: ui('Lưu video về', 'Save video'), defaultPath: path.join(downloads(), (safeTitle || path.basename(out, '.mp4')) + '.mp4'), filters: [{ name: 'MP4', extensions: ['mp4'] }] });
      if (picked.canceled || !picked.filePath) return false;
      const dest = /\.mp4$/i.test(picked.filePath) ? picked.filePath : picked.filePath + '.mp4';
      if (path.resolve(dest).toLowerCase() !== path.resolve(out).toLowerCase()) await fs.copyFile(out, dest);
      shell.showItemInFolder(dest);
      return { file: dest };
    }
  };

  // App tắt giữa chừng: truyện đang viết/dựng quay về trạng thái làm tiếp được.
  function recover() { for (const run of Object.values(getSettings().lifeRuns || {})) if (run.status === 'writing' || run.status === 'building') run.status = run.status === 'writing' ? 'draft' : 'script'; }
  const status = () => ({ ...state, runs: getSettings().lifeRuns || {}, rhythm: getSettings().lifeRhythm || null, write: writer.status(), build: service.status() });
  return { handlers, status, recover, get busy() { return state.busy || writer.busy || service.busy; }, pickVoice };
}

module.exports = { createLifeFeature, lifeFolder, FOLDER };
