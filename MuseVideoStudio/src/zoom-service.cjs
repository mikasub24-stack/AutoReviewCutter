// Tab «Zoom khoa học»: dựng video phóng to liên tục qua các thang đo (rừng → lá → tế bào → lục lạp → phân tử), dọc 9:16 cho Shorts / Reels hoặc ngang 16:9.
//   cấu hình → dòng thời gian (zoom-plan.js) → cửa sổ ẩn vẽ từng khung bằng WebGL (zoom-render.js) → ffmpeg ghép hình → (tùy chọn) trộn nhạc nền của người dùng → MP4.
// Hình hoàn toàn do code vẽ: không ảnh, không mô hình 3D, không âm thanh tổng hợp. Không chọn nhạc thì video im lặng (thêm nhạc bằng bộ trộn có sẵn của Muse).
const fs = require('node:fs/promises');
const path = require('node:path');
const Plan = require('./zoom-plan.js');
const { checkTools } = require('./merge.cjs');
const { run, videoArgs, writeChunk, cleanName, num, FPS, MUSIC_EXT } = require('./maphist-service.cjs');

const FOLDER = 'ZoomKhoaHoc';

// Lệnh trộn nhạc: lặp nhạc cho đủ độ dài, mờ vào / mờ ra, giữ nguyên hình (-c:v copy).
function musicArgs({ silent, music, volume, total, output }) {
  const fadeOut = Math.max(0, total - 2.5);
  return ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-i', silent, '-stream_loop', '-1', '-i', music,
    '-filter_complex', `[1:a]aresample=48000,volume=${num(volume)},afade=t=in:st=0:d=1.5,afade=t=out:st=${num(fadeOut)}:d=2.5[aout]`,
    '-map', '0:v', '-map', '[aout]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-t', num(total), '-movflags', '+faststart', output];
}

function createZoomService({ getSettings = () => ({}), ensureAllowed = async () => {}, notify = () => {}, renderFrames } = {}) {
  const state = { busy: false, phase: '', progress: '', done: 0, total: 0, error: '', output: '', preview: '', previewAt: 0 };
  let controller = null;
  const say = (progress, extra = {}) => { Object.assign(state, { progress }, extra); notify(); };
  const status = () => ({ ...state });

  // Dựng cả video. Trả về { output, seconds, frames, aspect }.
  async function make({ dir, name, config: input = {} }) {
    if (state.busy) throw Error('Đang dựng một video zoom. Chờ xong hoặc bấm Dừng.');
    // Đặt cờ bận ngay (trước mọi await) để hai lần bấm sát nhau không cùng qua được cửa kiểm tra.
    controller = new AbortController();
    const signal = controller.signal;
    Object.assign(state, { busy: true, phase: 'prepare', progress: 'Đang chuẩn bị…', done: 0, total: 0, error: '', output: '', preview: '', previewAt: 0 });
    notify();
    const temp = path.join(dir, '.dang-dung');
    try {
      await ensureAllowed();
      const settings = getSettings();
      const config = Plan.options(input);
      const music = config.music && config.musicVolume > 0 ? config.music : '';
      if (music && !MUSIC_EXT.includes(path.extname(music).toLowerCase())) throw Error(`Nhạc nền phải là ${MUSIC_EXT.join(', ')}.`);
      if (music) await fs.access(music).catch(() => { throw Error('Không mở được file nhạc nền. Chọn lại file nhạc.'); });
      const timeline = Plan.compile(config);
      const frames = Math.ceil(timeline.total * FPS);
      state.total = frames;
      const t = await checkTools(settings.ffmpeg || 'ffmpeg');
      await fs.mkdir(dir, { recursive: true });
      await fs.rm(temp, { recursive: true, force: true });
      await fs.mkdir(temp, { recursive: true });
      const silent = path.join(temp, 'hinh.mp4');
      const log = path.join(dir, 'loi-ma-hoa-zoom.txt');
      await fs.rm(log, { force: true }).catch(() => {});
      Object.assign(state, { phase: 'render' });
      for (const fallback of [false, true]) {
        const label = fallback ? 'Mã hóa tương thích' : 'Đang vẽ khung hình';
        say(`${label} 0/${frames}…`, { done: 0, preview: '', previewAt: 0 });
        const started = Date.now();
        let written = 0, windows = 0, restarts = 0;
        const opts = fallback ? { threads: 1, inputThreads: 1, filterThreads: 1, lowMemory: true, preset: 'ultrafast', crf: 18 } : { threads: 2, inputThreads: 1, filterThreads: 1 };
        try {
          await run(t.ffmpeg, videoArgs({ out: silent, ...opts }), {
            signal,
            feed: async (stdin, inputSignal) => {
              await renderFrames({
                timeline, raw: null, fps: FPS, signal: inputSignal, workers: fallback ? 1 : config.workers,
                onInfo: info => { windows = Number(info && info.workers) || 0; restarts = Number(info && info.restarts) || 0; },
                onFrame: async buffer => {
                  if (inputSignal.aborted || signal.aborted) return { stop: true };
                  await writeChunk(stdin, Buffer.from(buffer));
                  written++;
                  if (written % 15 === 0 || written === frames) {
                    const speed = written / Math.max(1, (Date.now() - started) / 1000), left = Math.max(0, Math.round((frames - written) / Math.max(speed, .1)));
                    const extra = { done: written };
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
          await fs.appendFile(log, `${new Date().toISOString()} · ${label} · ${written}/${frames} khung · exit=${error.ffmpegExit}\n${error.stderr || error.message}\n\n`, 'utf8').catch(() => {});
          if (fallback) { error.message = `Không xuất được H.264 ở bước dựng hình (${written}/${frames} khung). ${error.message}`; throw error; }
          await fs.rm(silent, { force: true });
          say('FFmpeg lỗi H.264. Đang thử lại với 1 cửa sổ vẽ, giữ nguyên độ phân giải…');
        }
      }
      const base = cleanName(name || timeline.title, 'Zoom-khoa-hoc');
      let output = path.join(dir, `${base}.mp4`);
      for (let n = 2; await fs.access(output).then(() => true, () => false); n++) output = path.join(dir, `${base}-${n}.mp4`);   // không ghi đè bản trước
      if (music) {
        say('Đang trộn nhạc nền…', { phase: 'mux' });
        await run(t.ffmpeg, musicArgs({ silent, music, volume: config.musicVolume, total: timeline.total, output }), { signal });
      } else await fs.copyFile(silent, output);
      await fs.rm(temp, { recursive: true, force: true });
      say('Video zoom đã dựng xong', { phase: 'done', output, preview: '', previewAt: 0 });
      return { output, seconds: timeline.total, frames, aspect: timeline.aspect, silent: !music };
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

  const cancel = () => controller?.abort();
  return { make, cancel, status, get busy() { return state.busy; } };
}

module.exports = { createZoomService, musicArgs, FOLDER };
