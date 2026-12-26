// Tab «Truyện đời thường»: dựng video từ kịch bản truyện.
//   kịch bản → đọc lời tiếng Anh từng cảnh → chia theo lời đọc → Blender dựng khung hình
//   → ffmpeg ghép hình → trộn lời đọc + nhạc nền (nhạc tự nhỏ đi khi có lời) → MP4.
// Dùng chung bộ ghép ffmpeg / trộn tiếng của tab «Bản đồ lịch sử» (maphist-service.cjs).
const fs = require('node:fs/promises');
const path = require('node:path');
const { execFile } = require('node:child_process');
const Plan = require('./life-plan.js');
const { parseChatterbox } = require('./story-voice.cjs');
const WarSound = require('./life-war-sound.cjs');
const Ambient = require('./life-ambience.cjs');
const NamedLeads = require('./life-lead-portrait.cjs');
const { captureWarThumbs } = require('./life-war-thumb.cjs');
const Quality = require('./life-quality.cjs');
const GpuMeter = require('./gpu-meter.cjs');
const { assetsDir, frameRanges } = require('./life-blender.cjs');
const { resumeKey, openResume, concatList, segmentArgs, openSegment } = require('./life-resume.cjs');
const Subtitle = require('./life-subtitle.js');
const AutoEdit = require('./life-autoedit.cjs');
const { checkTools } = require('./merge.cjs');
const ToonBlack = require('./toon-black.cjs');
// Màu phim tài liệu cho truyện chiến tranh: ngả ấm, bớt rực, đen hơi nhấc, hào quang nhẹ ở vùng sáng, tối góc, hạt phim mịn.
const WAR_LOOK = "unsharp=5:5:0.85:5:5:0,eq=contrast=1.10:saturation=0.80:gamma=0.95,colorbalance=rs=.05:bs=-.05:rm=.05:bm=-.04:rh=.06:bh=-.06,curves=all='0/0.035 0.5/0.5 1/0.95',split[a][b];[b]gblur=sigma=7:steps=1,eq=brightness=-0.10:contrast=1.3[g];[a][g]blend=all_mode=screen:all_opacity=.30,vignette=angle=PI/4.5,noise=alls=6:allf=t+u";
const NativePreflight = require('./life-native-preflight.cjs');
const ScenicPersepolis = require('./scenic-persepolis.cjs');
const { audioPlan, videoArgs, writeChunk, cleanName, run, num, FPS, MUSIC_EXT } = require('./maphist-service.cjs');

let APP_VERSION = '';
try { APP_VERSION = require('../package.json').version || ''; } catch { /* không đọc được: khóa tiếp tục chỉ thiếu phiên bản */ }
const OUTRO = 1.5;
const EXPORT_THREADS = 4;
// .5 chỉ đổi khâu xuất; khung hình vẽ từ .4 còn tương thích.
const FRAME_CACHE_VERSION = APP_VERSION === '1.26.58' ? '1.26.57-scenic.4' : APP_VERSION;
async function runExport(file, args, { total, label, signal, cwd, report }) {
  let lastAdvance = Date.now(), position = -1, lastText = 0, percent = 0;
  report(label, 0);
  const heartbeat = setInterval(() => {
    const wait = Math.floor((Date.now() - lastAdvance) / 1000);
    if (wait >= 10) report(`${label} · ${percent}% · ${wait} giây chưa có thêm dữ liệu từ FFmpeg`, percent / 100);
  }, 5000);
  heartbeat.unref?.();
  try {
    await run(file, args, { signal, cwd, onProgress: p => {
      const ms = Number(p.out_time_us ?? p.out_time_ms);
      if (!Number.isFinite(ms) || ms <= position) return;
      position = ms; lastAdvance = Date.now();
      percent = Math.min(99, Math.max(0, Math.floor(100 * ms / 1000000 / Math.max(.001, total))));
      if (lastAdvance - lastText < 950) return;
      lastText = lastAdvance;
      const speed = /^[0-9.]+x$/.test(p.speed || '') ? ` · ${p.speed}` : '';
      report(`${label} · ${percent}%${speed}`, percent / 100);
    } });
  } finally { clearInterval(heartbeat); }
}
// Bộ lọc dài (Tự dựng của phim nhiều cảnh) có thể vượt giới hạn dòng lệnh Windows: ghi ra tệp và cho ffmpeg đọc tệp.
// ffmpeg 7.1+ đọc giá trị tùy chọn từ tệp bằng «-/vf tệp»; bản cũ hơn dùng «-filter_script:v tệp». Thử một lần rồi nhớ.
const scriptFlagCache = new Map();
function filterScriptFlag(ffmpeg, temp) {
  if (scriptFlagCache.has(ffmpeg)) return scriptFlagCache.get(ffmpeg);
  const probe = (async () => {
    const file = path.join(temp, 'thu-bo-loc.txt');
    await fs.writeFile(file, 'null', 'utf8');
    const ok = await new Promise(resolve => execFile(ffmpeg, ['-hide_banner', '-v', 'error', '-nostdin', '-f', 'lavfi', '-i', 'color=s=16x16:d=0.1', '-/vf', file, '-f', 'null', '-'], { timeout: 20000, windowsHide: true }, err => resolve(!err)));
    return ok ? '-/vf' : '-filter_script:v';
  })();
  scriptFlagCache.set(ffmpeg, probe);
  return probe;
}
async function exportPicture(file, opts, ctx, stage) {
  const cpu = videoArgs({ ...opts, ...(opts.vfScript ? { vf: '' } : {}), threads: EXPORT_THREADS, filterThreads: EXPORT_THREADS });
  if (opts.vfScript) cpu.splice(cpu.indexOf('-c:v'), 0, opts.vfScript.flag, opts.vfScript.file);
  const gpu = [...cpu], encoder = gpu.indexOf('-c:v'), end = gpu.indexOf('-pix_fmt', encoder);
  // Cùng bộ lọc, cùng timeline, chỉ thay bộ mã hóa. Không chia video thành 4 phần vì lọc nội suy và phụ đề cần đúng thời gian cả phim.
  gpu.splice(encoder, end - encoder, '-c:v', 'h264_nvenc', '-preset', 'p5', '-tune', 'hq',
    '-rc', 'vbr', '-cq', String(opts.crf ?? 20), '-b:v', '0');
  stage('Đang mở bộ mã hóa NVIDIA NVENC…');
  try {
    await runExport(file, gpu, { ...ctx, label: 'Đang xuất hình MP4 · NVIDIA NVENC' });
  } catch (e) {
    const stderr = String(e.stderr || '');
    const hardwareUnavailable = /h264_nvenc|nvenc|libcuda|nvcuda|no capable devices/i.test(stderr);
    if (e.name === 'AbortError' || !hardwareUnavailable || /no space left|disk full|not enough space|permission denied|read-only file|input\/output error/i.test(stderr)) throw e;
    const reason = stderr.split(/\r?\n/).find(l => /cannot load|minimum required|no capable|driver|busy|unsupported|OpenEncodeSession|unknown encoder|not supported|not available/i.test(l)) || '';
    stage(`Không dùng được NVIDIA NVENC${reason ? ': ' + reason.trim().slice(0, 200) : ''}. Chuyển sang CPU 4 luồng.`);
    await runExport(file, cpu, { ...ctx, label: 'Đang xuất hình MP4 · CPU 4 luồng mã hóa' });
  }
}
const filmCues = timeline => timeline.scenes.flatMap((sc,i)=>{
  const dur=timeline.eras[i].dur, out=[{t:sc.t0,kind:'room',place:sc.place,seconds:dur}];
  const walks=sc.actors.flatMap(a=>a.keys.flatMap((k,j)=>j && /^walk/.test(k.pose) && k.at !== a.keys[j-1].at
    ? [{start:k.f*dur,end:Math.min((a.keys[j+1]?.f??1)*dur,k.f*dur+3.5)}] : []));
  const hasCup=sc.actors.some(a=>a.keys.some(k=>/cup|sip/.test(k.pose)));
  const explicit = (sc.sounds || []).filter(k=> (k.kind!=='steps'||walks.some(w=>dur*k.p/100>=w.start&&dur*k.p/100<w.end)) && (k.kind!=='cup'||hasCup));
  for (const k of explicit) out.push({t:sc.t0+dur*k.p/100,kind:k.kind,gain:.56});
  if (!explicit.some(k=>k.kind==='steps')) {
    const first=walks.sort((a,b)=>a.start-b.start)[0];
    if(first && first.start<dur*.92)out.push({t:sc.t0+first.start,kind:'steps',gain:.48});
  }
  return out;
});
// Ba bản nhạc căng thẳng tự soạn (assets/audio, tools/audio/make_war_music.py); chọn theo tên truyện để các tập khác nhau.

// Phụ đề 3D: font + cỡ + vị trí người dùng chọn; tệp font nằm ở assets/fonts (không có tệp thì dùng chữ mặc định của Blender)
function subtitleFor(raw) {
  const s = Subtitle.normalize(raw), f = Subtitle.byId(s.font);
  const file = f.file ? path.join(assetsDir(), 'fonts', f.file) : '';
  let ok = false;
  try { ok = !!file && require('node:fs').statSync(file).isFile(); } catch {}
  return { ...s, file: ok ? file : '' };
}

// ffmpeg có bộ lọc «ass» (libass) không? Có thì phụ đề in lên video sau cùng, nằm trên mọi vật 3D; không thì dùng chữ vẽ trong Blender như trước.
const assCache = new Map();
function hasAss(ffmpeg) {
  if (assCache.has(ffmpeg)) return assCache.get(ffmpeg);
  const ok = new Promise(resolve => execFile(ffmpeg, ['-hide_banner', '-v', 'error', '-filters'], { timeout: 20000, windowsHide: true }, (err, out) => resolve(!err && /^\s*\S+\s+ass\s/m.test(String(out)))));
  assCache.set(ffmpeg, ok);
  return ok;
}
// Ghi subs.ass + chép font vào thư mục tạm; trả về đoạn bộ lọc (đường dẫn tương đối, ffmpeg chạy trong thư mục tạm) hoặc '' nếu không in được.
async function burnSubtitles(timeline, temp, ffmpeg) {
  try {
    if (!timeline.era || !(await hasAss(ffmpeg))) return '';
    const font = Subtitle.fontOf(timeline.sub), file = path.join(assetsDir(), 'fonts', font.file);
    await fs.mkdir(path.join(temp, 'fonts'), { recursive: true });
    await fs.copyFile(file, path.join(temp, 'fonts', font.file));
    await fs.writeFile(path.join(temp, 'subs.ass'), Subtitle.ass(timeline, timeline.sub, 1920, 1080), 'utf8');
    timeline.sub = { ...timeline.sub, burn: true };
    return 'ass=subs.ass:fontsdir=fonts';
  } catch { return ''; }
}

function builtinWarMusic(timeline) {
  const dir = path.join(assetsDir(), 'audio'), pick = 1 + (Number(timeline.visualSeed) || 0) % 3;
  for (const n of [pick, pick % 3 + 1, (pick + 1) % 3 + 1]) { const f = path.join(dir, `war_tension_${n}.mp3`); try { if (require('node:fs').existsSync(f)) return f; } catch {} }
  return '';
}
const ENV_FPS = 30;

// Đường lớn-nhỏ của lời đọc (0..1, ENV_FPS giá trị/giây) để nhân vật nhép miệng theo giọng thật. Lỗi/không có ffmpeg → null (bộ vẽ tự giả nhịp).
function envelope(ffmpeg, file, signal) {
  return new Promise(resolve => {
    if (!file) return resolve(null);
    execFile(ffmpeg, ['-v', 'error', '-nostdin', '-i', file, '-ac', '1', '-ar', '8000', '-f', 's16le', '-'], { encoding: 'buffer', maxBuffer: 64 * 1024 * 1024, signal }, (err, out) => {
      if (err || !out || out.length < 3200) return resolve(null);
      const step = Math.round(8000 / ENV_FPS), n = Math.floor(out.length / 2 / step), rms = new Array(n);
      for (let i = 0; i < n; i++) { let sum = 0; for (let j = 0; j < step; j++) { const v = out.readInt16LE((i * step + j) * 2) / 32768; sum += v * v; } rms[i] = Math.sqrt(sum / step); }
      const sorted = rms.slice().sort((a, b) => a - b), ref = sorted[Math.floor(sorted.length * 0.95)] || 0;
      if (ref < 0.004) return resolve(null);
      const v = rms.map((r, i) => { const a = (rms[i - 1] ?? r), b = (rms[i + 1] ?? r), sm = (a + 2 * r + b) / 4; return Math.min(1, Math.max(0, +(Math.pow(sm / ref, 0.8) * 0.85 - 0.04).toFixed(2))); });
      resolve({ fps: ENV_FPS, v });
    });
  });
}   // lặng cuối video (giây): nhạc nền mờ dần ra

// Dòng nhật ký «Live3D dựng gì» từ sự kiện kind 'built' của từng cảnh
const BUILT_NAME = { bridge: 'cầu', tank: 'xe tăng', truck: 'xe tải', jeep: 'xe jeep', plane: 'máy bay', helicopter: 'trực thăng', ship: 'tàu chiến', boat: 'thuyền', bunker: 'lô cốt', village: 'làng', fortress: 'pháo đài' };
const HOUSE_KIND = { euro_brick: 'nhà gạch châu Âu', euro_stone: 'nhà đá châu Âu', plaster: 'nhà trát vữa', timber: 'nhà gỗ', viet_tile: 'nhà ngói Việt', viet_thatch: 'nhà tranh Việt' };
const BRIDGE_TYPE = { steel: 'sắt', stone: 'vòm đá', wood: 'gỗ', pontoon: 'phao' };
function builtLines(liveEv) {
  const out = [], seen = new Set();
  for (const [i, list] of Object.entries(liveEv || {})) for (const e of list || []) { if (!e || e.kind !== 'built') continue;
    const name = BUILT_NAME[e.what] || String(e.what || 'vật'), sc = `Cảnh ${Number(i) + 1}: `;
    let l = '';
    if (e.made === 'built') l = sc + name + (e.what === 'bridge' && BRIDGE_TYPE[e.type] ? ' ' + BRIDGE_TYPE[e.type] : '') + (e.what === 'village' && HOUSE_KIND[e.style] ? ' ' + HOUSE_KIND[e.style] : '') + (e.what === 'fortress' ? (e.old ? ' kiểu thành cổ' : ' tường đá dày, lỗ châu mai') : '') + (e.broken || e.damage > .3 ? ' (đã bị phá)' : '') + ' tự dựng' + (e.why === 'script' ? ' theo kịch bản' : e.why === 'captions' ? ' theo lời kể' : ' theo thời kỳ (kịch bản không nói loại)');
    else if (e.made === 'substitute') l = sc + name + ' của ' + (e.asked || '?') + ' chưa có mẫu riêng, dùng mẫu của ' + (e.used || '?') + ' gắn cờ đúng (thay gần đúng)';
    else if (e.made === 'fallback') l = sc + 'gặp lỗi khi vẽ' + (e.err ? ' (' + String(e.err).slice(0, 90) + ')' : '') + ', đã vẽ ' + (e.mode === 2 ? 'nốt cảnh bằng khung hình cuối đã có' : 'lại cảnh giản lược, không có trận đánh nền') + ' để bài vẫn xong (thay gần đúng)';
    else if (e.made === 'guarded' && e.what === 'picture-wall') l = sc + 'đường đi cắt qua tường' + (e.wall ? ' (' + String(e.wall).slice(0,60) + ')' : '') + '; chặn lọt hình ở mép tường, không đổi kịch bản.';
    else if (e.made === 'guarded' && e.what === 'named-portrait') l = sc + 'có góc cận nhân vật chỉ huy ' + String(e.name || '').slice(0,40) + '.';
    else if (e.made === 'guarded' && e.what === 'picture-camera') l = sc + 'máy quay bị khuất, đã chọn góc nhìn thoáng hơn.';
    else if (e.made === 'missing') l = sc + name + ' chưa dựng được nên không có trong hình (chưa dựng được); lời kể có nhắc thì hình đang lệch';
    if (l && !seen.has(l)) { seen.add(l); out.push(l); } }
  return out;
}

function createLifeService({ getSettings = () => ({}), voice = null, ensureAllowed = async () => {}, notify = () => {}, renderFrames, isNativeRenderer = () => false } = {}) {
  const state = { busy: false, phase: '', progress: '', done: 0, total: 0, error: '', runId: '', preview: '', previewAt: 0 };
  let controller = null;
  const say = (progress, extra = {}) => { Object.assign(state, { progress }, extra); notify(); };
  const status = () => ({ ...state });

  // Đọc lời từng cảnh → [{ file, seconds }] theo thứ tự (null nếu không dùng giọng).
  async function speak({ script, config, dir, signal }) {
    if (!config.voice) return script.scenes.map(() => null);
    if (!voice) throw Error('Chưa có bộ làm giọng.');
    const items = script.scenes.map((s, i) => ({ id: `s${i + 1}`, label: String(i + 1), text: s.narration }));
    const jobs = Plan.isFilm(script) ? items.filter(x=>x.text) : items;
    if (!jobs.length) return items.map(()=>null);
    const groups = new Map();
    const vs = voice.status?.() || {};
    const installed = Plan.isFilm(script) && vs.ready?.edge !== false ? (vs.edgeVoices || []).filter(v=>v.lang==='en'||v.lang==='*') : [];   // chưa cài giọng Microsoft (chỉ có Chatterbox): mọi vai dùng giọng đã chọn
    const assigned = new Map([['me',config.voice]]), taken = new Set([config.voice]);
    for (const a of script.cast) {
      if (assigned.has(a.id)) continue;
      const female = /woman|friend|colleague/.test(a.role);
      const choices = female ? ['Jenny','Aria','Sonia'] : ['Guy','Christopher','Ryan'];
      const match = choices.map(name=>installed.find(v=>v.id.includes(name)&&!taken.has(v.id))).find(Boolean) || installed.find(v=>!taken.has(v.id));
      const id = match?.id || config.voice; assigned.set(a.id,id); taken.add(id);
    }
    for (const job of jobs) {
      const actor = script.scenes[Number(job.id.slice(1))-1]?.speaker;
      const id = assigned.get(actor) || config.voice;
      const list = groups.get(id) || []; list.push(job); groups.set(id,list);
    }
    const done = [];
    for (const [id,list] of groups) {
      const generated = await voice.synth({ engine: parseChatterbox(id) ? 'chatterbox' : 'edge', voice: id, items:list, tempo: Plan.narrationTempo(script, config.tempo), volume: config.voiceVolume === undefined ? 1 : Number(config.voiceVolume), exaggeration: config.emotion, dir, signal, onProgress: text => say(text, { phase: 'voice' }) });
      done.push(...generated);
    }
    const byId = new Map(done.map(d => [d.id, d]));
    return items.map(item => byId.get(item.id) || null);
  }

  // Dựng cả video. script: kịch bản thô hoặc đã chuẩn hóa. Trả về { output, seconds, scenes, issues, publish }.
  // Dựng cả video; Chiến tranh 2D có cảnh ra khung đen thì tự vẽ lại riêng các cảnh đó một lần với ít cửa sổ vẽ hơn (các cảnh khác giữ nguyên).
  async function make(args) {
    try { return await makeOnce(args); }
    catch (error) {
      if (!error || !error.blackRetry || args._blackRetried) throw error;
      return makeOnce({ ...args, _blackRetried: true, config: { ...(args.config || {}), workers: error.workers } });
    }
  }
  async function makeOnce({ runId, dir, name, config: input = {}, script: rawScript, onDone = () => {} }) {
    if (state.busy) throw Error('Đang dựng một video truyện. Chờ xong hoặc bấm Dừng.');
    await ensureAllowed();
    const settings = getSettings();
    const config = Plan.options(input), look = input.look === 'toon' ? 'toon' : '';   // tab «Hoạt hình»: vẽ bằng toon3d thay Live3D / Blender
    const { script, issues } = Plan.normalizeScript(rawScript);
    if (!script.scenes.length) throw Error('Kịch bản chưa có cảnh nào để dựng.');
    // 0% tắt nhạc chứ không bỏ chọn bài: không mở file nhạc khi xuất ở mức này.
    let music = config.musicVolume > 0 ? config.music : '';
    if (music && !MUSIC_EXT.includes(path.extname(music).toLowerCase())) throw Error(`Nhạc nền phải là ${MUSIC_EXT.join(', ')}.`);
    if (music) await fs.access(music).catch(() => { throw Error('Không mở được file nhạc nền. Chọn lại file nhạc.'); });
    controller = new AbortController();
    const signal = controller.signal;
    Object.assign(state, { busy: true, phase: 'prepare', progress: 'Đang chuẩn bị…', done: 0, total: 0, error: '', runId, preview: '', previewAt: 0, ueLog: '', stagePct: null, renderTrace: [] });
    notify();
    const temp = path.join(dir, '.dang-dung');
    const stopped = () => Object.assign(Error('Đã dừng.'), { name: 'AbortError' });
    try {
      const t = await checkTools(settings.ffmpeg || 'ffmpeg');
      await fs.mkdir(dir, { recursive: true });
      await fs.rm(temp, { recursive: true, force: true });
      await fs.mkdir(temp, { recursive: true });
      // 1. Lời đọc
      say('Đang đọc lời kể…', { phase: 'voice' });
      const spoken = await speak({ script, config, dir: path.join(dir, 'giong'), signal });
      if (signal.aborted) throw stopped();
      const film = Plan.isFilm(script);
      if (film && config.voice && script.scenes.some((sc,i)=>sc.narration && !spoken[i]?.file)) throw Error('Có cảnh phim chưa tạo được lời thoại. Bấm Dựng video để thử lại; kịch bản được giữ nguyên.');
      // 2. Dòng thời gian theo độ dài lời đọc thật
      say('Đang đo nhịp lời đọc để nhép miệng…', { phase: 'voice' });
      const envs = [];
      for (const sp of spoken) envs.push(sp ? await envelope(t.ffmpeg, sp.file, signal) : null);
      if (signal.aborted) throw stopped();
      const timeline = Plan.compile(script, { durations: spoken.map(s => (s ? s.seconds : 0)), fps: FPS, style: config.style, envs, look });
      ScenicPersepolis.applyPersepolisDressing(timeline, script);
      ScenicPersepolis.checkPersepolisScenery(timeline, script);
      NamedLeads.planLeadPortraits(timeline, script);
      for (const note of NativePreflight.nativeStageNotes(timeline)) say(note);
      if (look) timeline.look = look; else NativePreflight.assertNativeStages(timeline);
      const rhythm = look && settings.lifeRhythm && Array.isArray(settings.lifeRhythm.q) ? settings.lifeRhythm : null;   // Chiến tranh 2D: cắt theo nhịp video mẫu đã chọn (toon-rhythm.cjs); không chọn thì cắt như cũ
      if (rhythm) { timeline.rhythm = { q: rhythm.q, median: rhythm.median }; say(`Cắt theo nhịp video mẫu «${rhythm.name || 'video mẫu'}»: khoảng ${rhythm.median} giây một cú máy.`); }   // trận đánh thiếu phe / vũ khí sai thời: báo đúng cảnh trước khi mở cửa sổ vẽ, không tự thử lại
      if (timeline.era) timeline.sub = subtitleFor(config.subtitle);
      if (look && timeline.sub) timeline.sub = { ...timeline.sub, cards: false };   // Chiến tranh 2D: dấu ngày / nhãn bật trong cảnh thay thẻ nơi chốn góc trái (hai thứ chồng lên nhau)   // font / cỡ / vị trí phụ đề do người dùng chọn
      if (timeline.era) WarSound.assignWarFx(timeline);   // giờ bắn / giờ pháo nổ: bộ vẽ và tiếng động dùng chung để khớp nhau
      if (timeline.era && !music && config.musicVolume > 0) music = builtinWarMusic(timeline);   // không chọn file nhạc: dùng bản nhạc căng thẳng có sẵn (tự soạn, không bản quyền)
      // Truyện chiến tranh (3D nặng): vẽ ít khung hơn / nhỏ hơn theo «Chất lượng vẽ», ffmpeg phóng + nội suy về 1080p 30 khung/giây
      const Q = timeline.era ? Quality.presetOf(config.quality) : Quality.PRESETS.best;   // truyện chiến tranh, cả chế độ Phim: vẽ theo «Chất lượng vẽ» đã chọn (trước đây Phim luôn vẽ 1080p 30 khung/giây)
      const frames = Math.ceil(timeline.total * Q.fps);
      const nativeThumb = Boolean(!look && timeline.era && isNativeRenderer() && Q.engine !== 'UNREAL' && timeline.scenes.some(s => s.nativeStage));
      const subFilter = await burnSubtitles(timeline, temp, t.ffmpeg);   // phụ đề in sau cùng bằng ffmpeg (ass): luôn nằm trên người, vật 3D; thiếu libass thì dùng chữ vẽ trong Blender
      // 3. Vẽ hình. Mỗi cảnh vẽ xong được mã hóa thành một đoạn riêng trong «.tiep-tuc»: dừng giữa chừng rồi dựng lại (cùng truyện, cùng chất lượng) thì bỏ qua cảnh đã xong.
      const ranges = frameRanges(timeline, Q.fps);
      const resume = await openResume(path.join(dir, '.tiep-tuc'), resumeKey({ timeline, quality: { id: Q.id, w: Q.w, h: Q.h, fps: Q.fps, samples: Q.samples, engine: Q.engine || '', fastHaze: !!Q.fastHaze, ...(timeline.era || look ? { renderer: look ? 'toon3d' : Q.engine === 'UNREAL' ? 'Unreal' : isNativeRenderer() ? 'Live3D' : 'Blender' } : {}) }, app: FRAME_CACHE_VERSION }), ranges);
      const silent = path.join(temp, 'hinh.mp4');
      const reused = resume.frames;
      Object.assign(state, { phase: 'render', done: reused, total: frames });
      say(resume.done.size ? `Tiếp tục dựng: dùng lại ${resume.done.size}/${ranges.length} cảnh đã vẽ xong, vẽ nốt phần còn lại…` : `Đang chuẩn bị bộ vẽ · 0/${frames} khung hình`);
      // Tốc độ đo từ khung đầu tiên (không tính lúc mở Blender, nạp cảnh); vài chục khung đầu chỉ báo «đang đo tốc độ…» thay vì giờ còn lại sai
      const SPEED_WARMUP = 30;
      let firstAt = 0;
      let written = reused, fresh = 0, windows = 0, restarts = 0, gpuText = '', blenderPids = [];
      const gpuMeter = GpuMeter.start({ pids: () => blenderPids, onSample: text => { gpuText = text; } });   // mức GPU hiện trên dòng tiến độ
      const todo = ranges.filter(r => !resume.done.has(r.i));
      // Live3D gửi sự kiện âm thanh của từng cảnh (đúng giờ trên hình): lưu cạnh các đoạn cảnh để lần tiếp tục dựng vẫn có tiếng của cảnh đã vẽ
      const evFile = path.join(resume.dir, 'tieng-dong-live3d.json');
      let liveEv = {}; try { liveEv = JSON.parse(await fs.readFile(evFile, 'utf8')) || {}; } catch { liveEv = {}; }
      liveEv = Object.fromEntries(Object.entries(liveEv).filter(([i]) => resume.done.has(Number(i))));
      const keepEvents = async info => { for (const i of info.scenes || []) { const sc = timeline.scenes[i]; if (sc) liveEv[i] = info.events.filter(e => e && e.t >= sc.t0 - .01 && e.t < sc.t1); } await fs.writeFile(evFile, JSON.stringify(liveEv)).catch(() => {}); await noteBuilt(); };
      /* Live3D báo vật nào tự dựng theo kịch bản, vật nào phải thay gần đúng hoặc chưa dựng được: ghi ra tệp cạnh video và báo ngay, để hình và lời kể không lệch nhau mà không ai biết */
      const noteBuilt = async () => { const lines = builtLines(liveEv); state.built = lines; const bad = lines.filter(l => /thay gần đúng|chưa dựng được/.test(l)); if (bad.length) say(state.progress, { builtWarn: bad }); await fs.writeFile(path.join(dir, 'live3d-dung-hinh.txt'), lines.join('\n') + '\n').catch(() => {}); };
      let ti = 0, seg = null, inScene = 0;
      let lastRenderSignal = Date.now(), heartbeatText = state.progress;
      const heartbeat = setInterval(() => {
        const seconds = Math.floor((Date.now() - lastRenderSignal) / 1000);
        if (seconds >= 10) say(`${heartbeatText} · ${seconds} giây chưa nhận thêm khung`);
      }, 5000);
      heartbeat.unref?.();
      try {
        if (todo.length) await renderFrames({
          timeline, dir: temp, cacheDir: path.join(dir, '.linh-nen'), skip: [...resume.done.keys()], fps: Q.fps, width: Q.w, height: Q.h, samples: Q.samples, ...(Q.engine ? { engine: Q.engine } : {}), ...(Q.fastHaze ? { fastHaze: true } : {}), signal, workers: config.workers, onInfo: info => { if (info?.renderEvent) { const line = `[${new Date().toLocaleTimeString('vi-VN',{hour12:false})}] ${info.renderEvent}`; state.renderTrace = [...state.renderTrace.slice(-39), line]; if (info.restarts) restarts = info.restarts; lastRenderSignal=Date.now(); heartbeatText=`${info.renderEvent} · ${written}/${frames} khung đã ghép`; say(heartbeatText); return; } if (info && info.events) { keepEvents(info); return; } if (info && info.pids) { blenderPids = info.pids; return; } if (info && info.log) { state.ueLog = info.log; notify(); return; } if (info && info.stage) { lastRenderSignal=Date.now(); say(info.stage, { stagePct: Number.isFinite(info.pct) ? info.pct : null }); return; } windows = Number(info && info.workers) || 0; restarts = Number(info && info.restarts) || 0; if (restarts) say(`Một cửa sổ vẽ bị treo, đã mở lại với ${windows} cửa sổ (lần ${restarts})…`); },
          onFrame: async buffer => {
            if (signal.aborted) return { stop: true };
            const r = todo[ti];
            if (!r) throw Error('Blender trả thừa khung hình.');
            if (!seg) { seg = openSegment(t.ffmpeg, segmentArgs({ fps: Q.fps, out: resume.partPath(r.i) }), signal); inScene = 0; }
            await seg.write(Buffer.from(buffer));
            inScene++; written++; fresh++; lastRenderSignal=Date.now();
            if (inScene === r.end - r.start + 1) { const done = seg; seg = null; await done.end(); await resume.record(r.i, inScene); ti++; }
            if (fresh === 1) firstAt = Date.now();
            if (fresh === 1 || fresh % 15 === 0 || written === frames) {
              const measured = fresh > SPEED_WARMUP, speed = measured ? (fresh - 1) / Math.max(.001, (Date.now() - firstAt) / 1000) : 0, left = Math.max(0, Math.round((frames - written) / Math.max(speed, .1)));
              const rate = measured ? `${speed.toFixed(speed < 1 ? 2 : 1)} khung/giây` : 'đang đo tốc độ…';
              const extra = { done: written };
              try {
                const file = path.join(temp, `xem-truoc-${Math.floor(fresh / 15) % 2}.jpg`);
                await fs.writeFile(file, Buffer.from(buffer));
                Object.assign(extra, { preview: file, previewAt: Date.now() });
              } catch { /* không có xem trước thì thôi */ }
              heartbeatText=`Đang vẽ khung hình ${written}/${frames} · ${rate}${windows > 1 ? ` (${windows} cửa sổ vẽ song song${restarts ? `, đã tự mở lại ${restarts} lần` : ''})` : ''}${measured ? ` · còn khoảng ${left >= 60 ? Math.round(left / 60) + ' phút' : left + ' giây'}` : ''}${gpuText ? ` · ${gpuText}` : ''}`;
              say(heartbeatText, extra);
            }
            return { stop: false };
          }
        });
      } finally { clearInterval(heartbeat); gpuMeter.stop(); if (seg) await seg.cancel().catch(() => {}); }
      if (signal.aborted) throw stopped();
      if (ti < todo.length || written < frames) throw Error(`Chỉ vẽ được ${written}/${frames} khung hình. Bấm Dựng video để vẽ nốt phần còn lại.`);
      // Chiến tranh 2D: soát khung đen ở các cảnh vừa vẽ (card đồ họa mất ngữ cảnh vẽ thì hình ra đen, chỉ còn chữ). Cảnh nào đen thì bỏ đoạn đó và vẽ lại một lần với ít cửa sổ hơn.
      if (look && todo.length) {
        const bad = [];
        for (const [k, r] of todo.entries()) {
          if (signal.aborted) throw stopped();
          say(`Đang soát khung đen ${k + 1}/${todo.length} cảnh vừa vẽ…`);
          const b = await ToonBlack.blackSeconds(t.ffmpeg, resume.done.get(r.i), { signal });
          if (b.total >= .4) bad.push(r.i);
        }
        if (signal.aborted) throw stopped();
        if (bad.length) {
          for (const i of bad) await resume.drop(i);
          throw Object.assign(Error(`${bad.length} cảnh ra khung đen (card đồ họa không vẽ được hình). Đã bỏ các cảnh đó; bấm «Dựng video» để vẽ lại riêng các cảnh này, nên chọn ít «Số luồng vẽ» hơn.`), { blackRetry: true, blackScenes: bad, workers: Math.max(1, Math.floor((windows || config.workers || 2) / 2)) });
        }
      }
      // Ghép các đoạn cảnh thành một video, qua phóng + nội suy + màu phim + phụ đề (một lượt duy nhất cho cả phim)
      const stage = (message, extra = {}) => {
        const line = `[${new Date().toLocaleTimeString('vi-VN',{hour12:false})}] ${message}`;
        say(message, { phase: 'mux', stagePct: null, renderTrace: [...state.renderTrace.slice(-39),line], ...extra });
      };
      const report = (message, stagePct) => say(message, { phase: 'mux', stagePct });
      stage('Đang chuẩn bị xuất hình MP4', { preview: '', previewAt: 0 });
      const listFile = path.join(temp, 'cac-canh.txt');
      await fs.writeFile(listFile, concatList(ranges.map(r => resume.done.get(r.i))), 'utf8');
      const plainVf = timeline.era ? [Quality.finishFilter(Q), WAR_LOOK, subFilter].filter(x => x && !(look && x === WAR_LOOK)).join(',') : '';   // Chiến tranh 2D giữ màu phẳng của tranh vẽ, không phủ lớp màu phim 3D
      // ✨ Tự dựng (life-autoedit.cjs): xem từng cảnh đã vẽ rồi thêm phóng / giật zoom / lia / chớp chuyển cảnh / cân sáng vào cùng lượt xuất
      let editVf = '';
      if (timeline.era && timeline.sub && timeline.sub.edit && !look) {   // tab Hoạt hình: nhịp dựng (cắt, máy lia / kéo, nhãn bật, chớp nổ) đã nằm sẵn trong lúc vẽ
        stage('✨ Tự dựng: đang xem từng cảnh đã vẽ (độ sáng, chuyển động, chủ thể)…');
        const looks = [];
        for (const r of ranges) { if (signal.aborted) throw stopped(); looks[r.i] = await AutoEdit.inspect(t.ffmpeg, resume.done.get(r.i), { signal }).catch(() => null); }
        const shots = AutoEdit.plan(timeline, looks, { aims: Object.values(liveEv).flat() });   // Live3D ghi chỗ từng phe trên khung (aim-sample.js)
        editVf = AutoEdit.videoFilter({ shots, finish: Quality.finishFilter(Q), look: WAR_LOOK, subs: subFilter });
        await fs.writeFile(path.join(dir, 'tu-dung.json'), JSON.stringify(shots, null, 1)).catch(() => {});
        stage(AutoEdit.summary(shots));
      }
      const pictureOpts = async vf => {
        const base = { out: silent, inFps: Q.fps, input: ['-f', 'concat', '-safe', '0', '-i', listFile], ...(config.style === 'clear' ? { crf:15, preset:'medium' } : {}), ...(film ? {preset:'veryfast',crf:17} : {}) };
        if (!vf) return base;
        if (vf.length < 7000) return { ...base, vf };
        const file = path.join(temp, 'bo-loc-hinh.txt');
        await fs.writeFile(file, vf, 'utf8');
        return { ...base, vf, vfScript: { flag: await filterScriptFlag(t.ffmpeg, temp), file } };
      };
      const ctxOf = vf => ({ signal, cwd: subFilter || (vf && vf.length >= 7000) ? temp : undefined, report, total: timeline.total });
      try {
        await exportPicture(t.ffmpeg, await pictureOpts(editVf || plainVf), ctxOf(editVf || plainVf), stage);
      } catch (e) {
        if (!editVf || e.name === 'AbortError' || signal.aborted) throw e;
        // Bộ lọc Tự dựng lỗi (ffmpeg quá cũ…): xuất lại như trước, không để mất video
        stage(`✨ Tự dựng không chạy được trên ffmpeg này${String(e.stderr || '').trim() ? ': ' + String(e.stderr).trim().split(/\r?\n/).pop().slice(0, 160) : ''}. Xuất lại không có Tự dựng.`);
        await exportPicture(t.ffmpeg, await pictureOpts(plainVf), ctxOf(plainVf), stage);
      }
      if (signal.aborted) throw stopped();
      // 4. Ghép tiếng
      stage('Đã xuất hình. Đang chuẩn bị ghép âm thanh…');
      const output = path.join(dir, `${cleanName(name || script.title, 'Truyen-doi-thuong')}.mp4`);
      const voices = timeline.eras.map((e, i) => ({ file: spoken[i]?.file || '', lead: film ? e.lead : Plan.LEAD, dur: e.dur }));
      const full = voices.every(v=>v.file);
      let sfx = '';
      const sceneEvents = Object.values(liveEv).flat();
      const ambience = Ambient.fallbackCues(timeline, sceneEvents);
      if (film) {
        stage('Đang chuẩn bị tiếng động và lời thoại từng cảnh…');
        const filmWav = WarSound.Samples.render(filmCues(timeline).filter(c => c.kind !== 'room'), timeline.total, { rate: 24000, sceneAmbience: ambience });
        if (filmWav) { sfx = path.join(temp,'khong-gian-va-tieng-dong.wav'); await fs.writeFile(sfx, filmWav); }
      } else if (timeline.era) {
        stage('Đang chuẩn bị tiếng môi trường và tiếng động theo cảnh…');
        const warWav = WarSound.warSound(timeline, undefined, { events: sceneEvents, coveredScenes: Object.keys(liveEv).map(Number), sceneAmbience: ambience, fps: Q.fps });   // bản thu thật đặt đúng giờ sự kiện Live3D (không có thì đoán như Blender)
        if (warWav) { sfx = path.join(temp,'chien-tranh-tieng-dong.wav'); await fs.writeFile(sfx, warWav); }
        else say('Không có tiếng môi trường phù hợp với các cảnh đã dựng.', { phase:'mux' });
      }
      const audio = audioPlan({ voices: (film ? voices.some(v=>v.file) : full) ? voices : [], music, musicVolume: config.musicVolume, total: timeline.total, introEnd: timeline.introEnd, outroSeconds: film ? 0 : OUTRO, firstInput: 1, sfx });
      const exported = path.join(temp, 'video-hoan-chinh.mp4');
      if (audio.hasAudio) {
        stage('Đang ghép lời đọc, nhạc nền và tiếng động · không mã hóa lại hình');
        const args = ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-i', silent];
        for (const group of audio.inputs) args.push(...group);
        args.push('-filter_complex', audio.filters.join(';'), '-map', '0:v', '-map', '[aout]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-t', num(timeline.total), '-movflags', '+faststart', exported);
        await runExport(t.ffmpeg, args, { signal, report, total: timeline.total, label: 'Đang ghép âm thanh vào MP4' });
      }
      if (signal.aborted) throw stopped();
      stage('Đang lưu MP4 hoàn chỉnh…');
      await fs.rename(audio.hasAudio ? exported : silent, output);
      Object.assign(state, { preview: '', previewAt: 0 });
      await fs.rm(temp, { recursive: true, force: true });
      if (nativeThumb) stage('Đã lưu MP4. Đang lấy khung hình gợi ý ảnh bìa…');
      const nativeThumbFrames = nativeThumb ? await captureWarThumbs({ fs, timeline, parts: new Map([...resume.done].filter(([i])=>!(liveEv[i]||[]).some(e=>e.kind==='built'&&e.made==='fallback'))), dir, fps: Q.fps, ffmpeg: t.ffmpeg, signal }).catch(() => []) : [];
      await resume.finish().catch(() => {});   // dựng xong: bỏ các đoạn cảnh tạm
      say('Video truyện đã dựng xong', { phase: 'done' });
      const publish = Plan.publishPack(script, timeline);
      let publishFile = '';
      try { publishFile = path.join(dir, 'tieu-de-youtube.txt'); await fs.writeFile(publishFile, publish.text, 'utf8'); } catch { publishFile = ''; }
      const result = { output, seconds: timeline.total, scenes: script.scenes.length, issues, nativeThumbFrames, publish: { title: publish.title, description: publish.description, tags: publish.tags, hashtags: publish.hashtags, chapters: publish.chapters }, publishFile };
      onDone(result);
      return result;
    } catch (error) {
      state.error = error.name === 'AbortError' ? '' : String(error.message);
      Object.assign(state, { preview: '', previewAt: 0 });
      if (error.name === 'AbortError') state.progress = 'Đã dừng. Các cảnh vẽ xong được giữ lại: bấm «Dựng video» để vẽ tiếp từ chỗ dừng.';
      await fs.rm(temp, { recursive: true, force: true }).catch(() => {});
      throw error;
    } finally {
      state.busy = false; controller = null;
      notify();
    }
  }

  const cancel = () => controller?.abort();
  return { make, cancel, status, speak, get busy() { return state.busy; } };
}

module.exports = { builtLines, subtitleFor, hasAss, burnSubtitles, createLifeService, OUTRO, envelope, filmCues };
