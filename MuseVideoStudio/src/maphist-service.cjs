// Tab «Bản đồ lịch sử»: dựng video từ kịch bản.
//   kịch bản → đọc lời tiếng Anh từng giai đoạn (giọng Microsoft miễn phí) → chia thời gian theo lời đọc → vẽ từng khung hình
//   (cửa sổ ẩn hoặc nguồn khung giả khi kiểm thử) → ffmpeg ghép hình → trộn lời đọc + nhạc nền (nhạc tự nhỏ đi khi có lời) → MP4.
const fs = require('node:fs/promises');
const path = require('node:path');
const zlib = require('node:zlib');
const { spawn } = require('node:child_process');
const { createHash } = require('node:crypto');
const Geo = require('./maphist-geo.js');
const Plan = require('./maphist-plan.js');
const { checkTools } = require('./merge.cjs');
const Sfx = require('./maphist-sfx.cjs');

const FPS = 30;
const MUSIC_EXT = ['.mp3', '.wav', '.m4a', '.aac', '.ogg', '.flac'];
const WORLD_FILE = path.join(__dirname, 'assets', 'maphist', 'world.json.gz');
const cleanName = (name, fallback = 'Ban-do-lich-su') => String(name || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').replace(/[^\w-]+/g, '-').replace(/-+/g, '-').replace(/^-|-$/g, '').slice(0, 60) || fallback;
const num = n => (Math.round(n * 1000) / 1000).toString();
// Match the actual art instruction, not a realm/title that can survive edits.
// The fingerprint is also in the filename so reordered entries cannot overwrite each other.
const artFingerprint = prompt => createHash('sha256').update(prompt).digest('hex').slice(0, 24);
const matchingArtFile = (entry, fingerprint) => entry?.fingerprint === fingerprint && typeof entry.file === 'string' ? entry.file : '';


// Chạy ffmpeg; `feed(stdin)` đẩy dữ liệu vào đầu vào (khung hình). Dừng được ngay khi bấm Dừng.
function run(file, args, { signal, timeout = 3 * 3600000, feed = null, cwd, onProgress } = {}) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(Object.assign(Error('Đã dừng.'), { name: 'AbortError' }));
    const child = spawn(file, onProgress ? ['-progress', 'pipe:1', '-nostats', ...args] : args, { windowsHide: true, shell: false, ...(cwd ? { cwd } : {}), stdio: [feed ? 'pipe' : 'ignore', onProgress ? 'pipe' : 'ignore', 'pipe'] });
    if (onProgress) {
      let buffer = '', report = {};
      child.stdout.setEncoding('utf8');
      child.stdout.on('data', chunk => {
        const lines = (buffer + chunk).split('\n'); buffer = lines.pop().slice(-1024);
        for (const line of lines) {
          const at = line.indexOf('=');
          if (at < 1) continue;
          const key = line.slice(0, at), value = line.slice(at + 1).trim();
          if (key === 'progress') { onProgress(report); report = {}; }
          else if (['frame','out_time_us','out_time_ms','speed','total_size'].includes(key)) report[key] = value;
        }
      });
    }
    let err = '', first = '', timedOut = false, feedError = null, spawnError = null, feeding;
    const input = new AbortController();
    const stop = () => { input.abort(); child.kill(); };
    const timer = setTimeout(() => { timedOut = true; stop(); }, timeout);
    signal?.addEventListener('abort', stop, { once: true });
    child.stderr.on('data', b => { first = (first + b).slice(0, 3000); err = (err + b).slice(-16000); });
    child.once('error', e => { spawnError = e; });
    child.stdin?.on('error', () => { /* lỗi tiến trình báo lúc close */ });
    child.once('close', async (code, exitSignal) => {
      clearTimeout(timer); signal?.removeEventListener('abort', stop);
      const inputError = feedError;
      input.abort();
      await feeding;
      if (signal?.aborted) reject(Object.assign(Error('Đã dừng.'), { name: 'AbortError' }));
      else if (spawnError) reject(Error(`Không mở được ${path.basename(file)}: ${spawnError.message}. Chọn FFmpeg và ffprobe trong Cài đặt.`));
      else if (timedOut) reject(Error('FFmpeg vượt thời gian xử lý.'));
      else if (inputError && !err.trim() && !inputError.pipeClosed) reject(inputError);
      else if (code !== 0 || inputError) {
        const stderr = (err.startsWith(first) ? err : first + '\n…\n' + err).trim();
        const details = stderr.split('\n').filter(l => !/Task finished with error code|Terminating thread with return code/i.test(l)).slice(0, 4).join(' ');
        reject(Object.assign(Error(`${path.basename(file)} thất bại (${code ?? exitSignal}): ${details || 'Đã đóng bộ mã hóa trước khi ghi xong.'}`), { ffmpegExit: code ?? exitSignal, stderr }));
      } else resolve({ err });
    });
    if (feed) feeding = Promise.resolve().then(() => feed(child.stdin, input.signal)).catch(e => { feedError = e; child.kill(); });
  });
}

// Chờ chính callback ghi, kể cả khi EPIPE/close xảy ra trước lúc có drain.
function writeChunk(stream, chunk) {
  return new Promise((resolve, reject) => {
    const error = err => Object.assign(Error('FFmpeg đã dừng nhận khung hình.'), { pipeClosed: true, cause: err });
    if (stream.destroyed || stream.writableEnded) return reject(error());
    stream.write(chunk, err => err ? reject(error(err)) : resolve());
  });
}

function videoArgs({ fps = FPS, inFps = fps, out, threads = 0, crf = 20, preset = 'veryfast', inputThreads = 0, filterThreads = 0, lowMemory = false, vf = '', input = null }) {
  return ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y',
    ...(filterThreads ? ['-filter_threads', String(filterThreads)] : []),
    ...(input || ['-f', 'image2pipe', '-framerate', String(inFps), '-c:v', 'mjpeg',
      ...(inputThreads ? ['-threads:v', String(inputThreads)] : []), '-i', 'pipe:0']),
    '-an', ...(vf ? ['-vf', vf] : []), '-c:v', 'libx264', '-preset', preset, '-crf', String(crf), '-pix_fmt', 'yuv420p', '-r', String(fps), '-threads:v', String(threads),
    ...(lowMemory ? ['-tune', 'zerolatency'] : []), '-movflags', '+faststart', out];
}

function retryEncoder(error) {
  if (!error || error.name === 'AbortError' || !('ffmpegExit' in error)) return false;
  const msg = error.stderr || '';
  if (/no space left|disk full|not enough space|permission denied|read-only file|unknown encoder/i.test(msg)) return false;
  return /libx264|submitting video frame to the encoder|error encoding a frame|cannot allocate memory|not enough memory|resource temporarily unavailable/i.test(msg) || !msg.trim();
}

// Bộ lọc âm thanh: lời đọc đặt đúng giây, nhạc nền lặp + mờ vào/ra và tự nhỏ đi khi có lời.
// voices: [{ file, start (giây trong video), dur (độ dài khoảng dành cho giai đoạn) }]; music: file hoặc ''.
function audioPlan({ voices, music, musicVolume = .2, total, introEnd, outroSeconds, firstInput = 0, sfx = '', sfxVolume = .7 }) {
  const inputs = [], filters = [];
  const norm = 'aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS';
  let narration = '';
  if (voices.length) {
    // Mỗi giai đoạn thành một đoạn đúng độ dài (lời đọc + khoảng lặng) rồi nối liền.
    const labels = [];
    const parts = [];
    const silence = (dur,label) => {
      if (!(dur > 0)) return;
      labels.push(`anullsrc=r=48000:cl=stereo:d=${num(dur)},${norm}[${label}]`);
      parts.push(`[${label}]`);
    };
    if (introEnd > 0) {
      inputs.push(['-f', 'lavfi', '-t', num(introEnd), '-i', 'anullsrc=r=48000:cl=stereo']);
      labels.push(`[${firstInput + inputs.length - 1}:a]${norm}[s0]`);
      parts.push('[s0]');
    }
    voices.forEach((v, i) => {
      if (!v.file) { silence(v.dur, 'quiet'+i); return; }
      inputs.push(['-i', v.file]);
      const k = firstInput + inputs.length - 1, lead = Math.max(0, v.lead || 0);
      labels.push(`[${k}:a]${norm},adelay=${Math.round(lead * 1000)}|${Math.round(lead * 1000)},apad=whole_dur=${num(v.dur)},atrim=0:${num(v.dur)},asetpts=PTS-STARTPTS[v${i}]`);
      parts.push(`[v${i}]`);
    });
    if (outroSeconds > 0) {
      inputs.push(['-f', 'lavfi', '-t', num(outroSeconds), '-i', 'anullsrc=r=48000:cl=stereo']);
      labels.push(`[${firstInput + inputs.length - 1}:a]${norm}[s1]`);
      parts.push('[s1]');
    }
    filters.push(...labels, `${parts.join('')}concat=n=${parts.length}:v=0:a=1[nar]`);
    narration = '[nar]';
  }
  if (music && Number(musicVolume) > 0) {
    inputs.push(['-stream_loop', '-1', '-i', music]);
    const k = firstInput + inputs.length - 1;
    filters.push(`[${k}:a]${norm},volume=${num(musicVolume)},atrim=0:${num(total)},afade=t=in:d=2,afade=t=out:st=${num(Math.max(0, total - 3))}:d=3,asetpts=PTS-STARTPTS[mus]`);
    if (narration) {
      filters.push(`${narration}asplit=2[n1][n2]`, '[mus][n1]sidechaincompress=threshold=0.04:ratio=9:attack=20:release=500[duck]',
        '[duck][n2]amix=inputs=2:duration=longest:dropout_transition=0,volume=2[amain]');
    } else filters.push('[mus]anull[amain]');
  } else if (narration) filters.push(`${narration}anull[amain]`);
  // Hiệu ứng âm thanh (file WAV đã tổng hợp, dài bằng cả video) trộn lên trên cùng, không bị nhạc nền nhấn xuống.
  if (sfx) {
    inputs.push(['-i', sfx]);
    const k = firstInput + inputs.length - 1;
    filters.push(`[${k}:a]${norm},volume=${num(sfxVolume)},atrim=0:${num(total)},asetpts=PTS-STARTPTS[sfx]`);
    if (filters.some(f => f.endsWith('[amain]'))) filters.push('[amain][sfx]amix=inputs=2:duration=longest:dropout_transition=0,volume=2,alimiter=limit=0.95[aout]');
    else filters.push('[sfx]alimiter=limit=0.95[aout]');
  } else if (filters.length) filters.push('[amain]alimiter=limit=0.95[aout]');
  return { inputs, filters, hasAudio: filters.length > 0 };
}

function createMapService({ getSettings = () => ({}), voice = null, ensureAllowed = async () => {}, notify = () => {}, renderFrames, renderStill = null, loadRaw = null, userDataDir = '' } = {}) {
  const state = { busy: false, phase: '', progress: '', done: 0, total: 0, error: '', runId: '', preview: '', previewAt: 0 };
  let controller = null, geoCache = null, rawCache = null;
  const say = (progress, extra = {}) => { Object.assign(state, { progress }, extra); notify(); };
  const status = () => ({ ...state });

  async function raw() {
    if (rawCache) return rawCache;
    rawCache = loadRaw ? await loadRaw() : JSON.parse(zlib.gunzipSync(await fs.readFile(WORLD_FILE)).toString('utf8'));
    return rawCache;
  }
  async function geo() { return geoCache || (geoCache = Geo.build(await raw())); }

  // Đọc lời tiếng Anh từng giai đoạn → [{ file, seconds }] theo thứ tự (null nếu không dùng giọng).
  async function speak({ script, config, dir, signal }) {
    if (!config.voice) return script.eras.map(() => null);
    if (!voice) throw Error('Chưa có bộ làm giọng.');
    const items = script.eras.map((e, i) => ({ id: `e${i + 1}`, label: String(i + 1), text: e.narration }));
    const done = await voice.synth({ engine: 'edge', voice: config.voice, items, tempo: config.tempo, volume: 1, dir, signal, onProgress: text => say(text, { phase: 'voice' }) });
    const byId = new Map(done.map(d => [d.id, d]));
    return items.map(item => byId.get(item.id) || null);
  }

  // Dựng cả video. script: kịch bản thô hoặc đã chuẩn hóa. Trả về { output, seconds, issues }.
  async function make({ runId, dir, name, config: input = {}, script: rawScript, onDone = () => {}, chibis = null, photos = null }) {
    if (state.busy) throw Error('Đang dựng một video bản đồ. Chờ xong hoặc bấm Dừng.');
    await ensureAllowed();
    const settings = getSettings();
    const config = Plan.options(input);
    const g = await geo();
    const { script, issues } = Plan.normalizeScript(rawScript, g);
    if (!script.eras.length) throw Error('Kịch bản chưa có giai đoạn nào để dựng.');
    if (script.eras.some(e => Plan.words(e.narration) < 3)) throw Error('Có giai đoạn chưa có lời đọc. Điền lời đọc rồi dựng lại.');
    const music = config.musicVolume > 0 ? config.music : '';
    if (music && !MUSIC_EXT.includes(path.extname(music).toLowerCase())) throw Error(`Nhạc nền phải là ${MUSIC_EXT.join(', ')}.`);
    if (music) await fs.access(music).catch(() => { throw Error('Không mở được file nhạc nền. Chọn lại file nhạc.'); });
    controller = new AbortController();
    const signal = controller.signal;
    Object.assign(state, { busy: true, phase: 'prepare', progress: 'Đang chuẩn bị…', done: 0, total: 0, error: '', runId, preview: '', previewAt: 0 });
    notify();
    const temp = path.join(dir, '.dang-dung');
    try {
      const t = await checkTools(settings.ffmpeg || 'ffmpeg');
      await fs.mkdir(dir, { recursive: true });
      await fs.rm(temp, { recursive: true, force: true });
      await fs.mkdir(temp, { recursive: true });
      // 1. Lời đọc
      say('Đang đọc lời thuyết minh…', { phase: 'voice' });
      const spoken = await speak({ script, config, dir: path.join(dir, 'giong'), signal });
      if (signal.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' });
      // 2. Dòng thời gian theo độ dài lời đọc thật
      const timeline = Plan.compile(script, g, { durations: spoken.map(s => (s ? s.seconds : 0)), fps: FPS, aspect: config.aspect });
      const frames = Math.ceil(timeline.total * FPS);
      // 3. Vẽ + mã hóa hình
      const silent = path.join(temp, 'hinh.mp4');
      Object.assign(state, { phase: 'render', done: 0, total: frames });
      const log = path.join(dir, 'loi-ma-hoa-ban-do.txt');
      await fs.rm(log, { force: true }).catch(() => {});
      for (const fallback of [false, true]) {
        const label = fallback ? 'Mã hóa tương thích' : 'Đang vẽ khung hình';
        say(`${label} 0/${frames}…`, { done: 0, preview: '', previewAt: 0 });
        const started = Date.now();
        let written = 0, windows = 0, restarts = 0;
        const opts = fallback
          ? { threads: 1, inputThreads: 1, filterThreads: 1, lowMemory: true, preset: 'ultrafast', crf: 18 }
          : { threads: 2, inputThreads: 1, filterThreads: 1 };
        try {
          await run(t.ffmpeg, videoArgs({ out: silent, ...opts }), {
            signal,
            feed: async (stdin, inputSignal) => {
              await renderFrames({
                timeline, raw: await raw(), fps: FPS, signal: inputSignal, workers: fallback ? 1 : config.workers, chibis, photos, onInfo: info => { windows = Number(info && info.workers) || 0; restarts = Number(info && info.restarts) || 0; if (restarts) say(info.restartReason === 'encoding' ? 'Mã hóa khung hình bị gián đoạn. Đã chuyển sang chế độ tương thích với ' + windows + ' cửa sổ và vẽ tiếp từ khung ' + (written + 1) + '.' : 'Đã mở lại ' + windows + ' cửa sổ vẽ và vẽ tiếp từ khung ' + (written + 1) + ' (lần ' + restarts + ').'); },
                onFrame: async buffer => {
                  if (inputSignal.aborted || signal.aborted) return { stop: true };
                  await writeChunk(stdin, Buffer.from(buffer));
                  written++;
                  if (written % 15 === 0 || written === frames) {
                    const speed = written / Math.max(1, (Date.now() - started) / 1000), left = Math.max(0, Math.round((frames - written) / Math.max(speed, .1)));
                    const extra = { done: written };
                    // Khung xem trước: ghi luân phiên hai file (file đang hiện không bị ghi đè), lỗi ghi thì bỏ qua.
                    try {
                      const file = path.join(temp, `xem-truoc-${Math.floor(written / 15) % 2}.jpg`);
                      await fs.writeFile(file, Buffer.from(buffer));
                      Object.assign(extra, { preview: file, previewAt: Date.now() });
                    } catch { /* không có xem trước thì thôi */ }
                    say(`${label} ${written}/${frames} · ${speed.toFixed(1)} khung/giây${windows > 1 ? ` (${windows} cửa sổ vẽ song song${restarts ? `, đã tự mở lại ${restarts} lần` : ''})` : ''} · còn khoảng ${left >= 90 ? Math.round(left / 60) + ' phút' : left + ' giây'}`, extra);
                  }
                  return { stop: false };
                }
              });
              stdin.end();
            }
          });
          if (signal.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' });
          if (written < frames) throw Error(`Chỉ vẽ được ${written}/${frames} khung hình. Thử dựng lại.`);
          break;
        } catch (error) {
          if (signal.aborted || error.name === 'AbortError' || !('ffmpegExit' in error)) throw error;
          const date = new Date().toISOString();
          await fs.appendFile(log, `${date} · ${label} · ${written}/${frames} khung · exit=${error.ffmpegExit}\n${error.stderr || error.message}\n\n`, 'utf8').catch(() => {});
          if (fallback || !retryEncoder(error)) {
            error.message = `Không xuất được H.264 ở bước dựng hình (${written}/${frames} khung). ${error.message}`;
            throw error;
          }
          await fs.rm(silent, { force: true });
          say('FFmpeg lỗi H.264. Đang thử lại với 1 cửa sổ vẽ, giữ nguyên độ phân giải…');
        }
      }
      // 4. Ghép tiếng
      say('Đang ghép lời đọc và nhạc nền…', { phase: 'mux' });
      const output = path.join(dir, `${cleanName(name || script.title)}.mp4`);
      // Preserve the timeline slot when TTS deliberately skips an era (e.g.
      // notes-only text). Dropping the slot moves all later narration to the
      // wrong map/year, even though the frames still keep that era.
      const voices = spoken.some(s => s?.file)
        ? timeline.eras.map((e, i) => ({ file: spoken[i]?.file, lead: Plan.LEAD, dur: e.dur }))
        : [];
      // Hiệu ứng âm thanh: chỉ kiểu hoạt hình có (tự tổng hợp, nằm trong thư mục tạm).
      let sfx = '';
      if (timeline.theme === 'cartoon') { sfx = path.join(temp, 'hieu-ung.wav'); await fs.writeFile(sfx, Sfx.synth(Plan.cuesOf(timeline), timeline.total)); }
      const audio = audioPlan({ voices, music, musicVolume: config.musicVolume, total: timeline.total, introEnd: timeline.introEnd, outroSeconds: Plan.OUTRO, firstInput: 1, sfx });   // đầu vào 0 là video đã vẽ
      if (audio.hasAudio) {
        const args = ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-i', silent];
        for (const group of audio.inputs) args.push(...group);
        args.push('-filter_complex', audio.filters.join(';'), '-map', '0:v', '-map', '[aout]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-t', num(timeline.total), '-movflags', '+faststart', output);
        await run(t.ffmpeg, args, { signal });
      } else await fs.copyFile(silent, output);
      Object.assign(state, { preview: '', previewAt: 0 });
      await fs.rm(temp, { recursive: true, force: true });
      say('Video bản đồ đã dựng xong', { phase: 'done' });
      // Tiêu đề đăng YouTube (đúng tiêu đề trên video) + mô tả có chương + thẻ; ghi sẵn thành file cạnh video.
      const publish = Plan.publishPack(script, timeline);
      let publishFile = '';
      try { publishFile = path.join(dir, 'tieu-de-youtube.txt'); await fs.writeFile(publishFile, publish.text, 'utf8'); } catch { publishFile = ''; }
      const result = { output, seconds: timeline.total, eras: script.eras.length, issues, publish: { title: publish.title, description: publish.description, tags: publish.tags, hashtags: publish.hashtags, titles: publish.titles, chapters: publish.chapters }, publishFile };
      onDone(result);
      return result;
    } catch (error) {
      state.error = error.name === 'AbortError' ? '' : String(error.message);
      Object.assign(state, { preview: '', previewAt: 0 });
      await fs.rm(temp, { recursive: true, force: true }).catch(() => {});
      throw error;
    } finally {
      state.busy = false; controller = null;
      notify();
    }
  }

  // Ảnh bìa 16:9 (1920×1080 JPEG ≤ 2 MB, đúng giới hạn YouTube) của video đã có kịch bản: MỘT kiểu duy nhất «Trước / Sau» (giai đoạn đầu | giai đoạn cuối,
  // bản đồ phóng to vào lãnh thổ chính, hai năm RẤT TO, vết nứt tia sét ở giữa). Các kiểu cũ (đối đầu, nhân vật lớn, hoảng loạn) đã bỏ.
  async function thumbnail({ dir, name, script: rawScript, portrait = '', variant = 0, thumbStyle = '' }) {
    if (state.busy) throw Error('Đang dựng một video bản đồ. Chờ dựng xong rồi tạo thumbnail.');
    await ensureAllowed();
    if (!renderStill) throw Error('Chưa có bộ vẽ ảnh bìa.');
    const g = await geo();
    const { script } = Plan.normalizeScript(rawScript, g);
    if (!script.eras.length) throw Error('Kịch bản chưa có giai đoạn nào.');
    const timeline = Plan.compile(script, g, { durations: [], fps: FPS });
    if(['atlas','zoom'].includes(thumbStyle)) timeline.thumbStyle=thumbStyle;
    let buffer = null, style = '';
    for (const quality of [.92, .86, .8, .72, .64]) {
      const shot = await renderStill({ timeline, raw: await raw(), quality, portrait, variant });
      style = (shot && shot.style) || style;
      buffer = Buffer.from(shot);
      if (buffer.length <= 1.9e6) break;
    }
    await fs.mkdir(dir, { recursive: true });
    const file = path.join(dir, 'thumbnail.jpg'), part = file + '.tmp';
    await fs.writeFile(part, buffer);
    await fs.rename(part, file);
    return { file, bytes: buffer.length, style };
  }

  const cancel = () => controller?.abort();
  return { make, thumbnail, cancel, status, geo, raw, speak, get busy() { return state.busy; } };
}

module.exports = { createMapService, artFingerprint, matchingArtFile, audioPlan, videoArgs, writeChunk, cleanName, run, num, FPS, MUSIC_EXT, WORLD_FILE };
