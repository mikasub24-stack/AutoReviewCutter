// Tiếp tục dựng sau khi dừng («Truyện đời thường»).
// Mỗi cảnh vẽ xong được mã hóa thành một đoạn riêng (seg-0001.mp4 …) trong «.tiep-tuc» cạnh video; bảng ghi (manifest.json) nhớ cảnh nào đã xong.
// Dừng giữa chừng rồi bấm «Dựng video» lại với CÙNG truyện và CÙNG chất lượng thì các cảnh đã xong được dùng lại, chỉ vẽ phần còn lại.
// Khóa (resumeKey) gồm cả kịch bản đã biên dịch (đã tính độ dài lời đọc thật), chất lượng vẽ và phiên bản ứng dụng:
// đổi bất cứ thứ gì làm khung hình khác đi thì khóa đổi và bản lưu cũ bị bỏ, không bao giờ trộn khung cũ với khung mới.
const fs = require('node:fs/promises');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { spawn } = require('node:child_process');

const VERSION = 1;
const segName = i => `seg-${String(i).padStart(4, '0')}.mp4`;

function resumeKey({ timeline, quality, app = '' }) {
  // Phụ đề in sau cùng bằng ffmpeg (burn) không làm khung Blender khác đi: đổi font / cỡ / vị trí phụ đề không bắt vẽ lại.
  const tl = timeline && timeline.sub && timeline.sub.burn ? { ...timeline, sub: { burn: true } } : timeline;
  return createHash('sha1').update(JSON.stringify({ v: VERSION, app, quality, timeline: tl })).digest('hex');
}

// ranges: [{i, start, end}] (life-blender.cjs frameRanges). Trả về trạng thái: done (Map cảnh → tệp), frames (số khung đã có), record(), finish().
async function openResume(dir, key, ranges) {
  const manifestFile = path.join(dir, 'manifest.json');
  let m = null;
  try { m = JSON.parse(await fs.readFile(manifestFile, 'utf8')); } catch { /* chưa có hoặc hỏng: bắt đầu mới */ }
  if (!m || m.v !== VERSION || m.key !== key) {
    await fs.rm(dir, { recursive: true, force: true });
    m = { v: VERSION, key, scenes: {} };
  }
  await fs.mkdir(dir, { recursive: true });
  const need = new Map(ranges.map(r => [r.i, r.end - r.start + 1]));
  const done = new Map();
  for (const [k, rec] of Object.entries(m.scenes || {})) {
    const i = Number(k);
    if (!need.has(i) || !rec || rec.frames !== need.get(i) || rec.file !== segName(i)) continue;
    try {
      const st = await fs.stat(path.join(dir, rec.file));
      if (st.isFile() && st.size > 0 && st.size === rec.bytes) done.set(i, path.join(dir, rec.file));
    } catch { /* thiếu tệp: vẽ lại cảnh này */ }
  }
  // Dọn đoạn dở dang (.part) và đoạn không còn khớp bảng ghi.
  try {
    for (const name of await fs.readdir(dir)) {
      if (name === 'manifest.json' || name === 'tieng-dong-live3d.json') continue;   // tiếng động Live3D của các cảnh đã vẽ: giữ lại để lần tiếp tục vẫn có
      if (name.endsWith('.part') || !/^seg-\d+\.mp4$/.test(name) || ![...done.values()].some(f => path.basename(f) === name)) await fs.rm(path.join(dir, name), { force: true });
    }
  } catch { /* thư mục vừa tạo */ }
  m.scenes = Object.fromEntries([...done.keys()].map(i => [i, m.scenes[i]]));
  let saving = Promise.resolve();
  const save = () => {
    saving = saving.then(async () => {
      const tmp = manifestFile + '.tmp';
      await fs.writeFile(tmp, JSON.stringify(m), 'utf8');
      await fs.rename(tmp, manifestFile);
    });
    return saving;
  };
  await save();
  const frames = () => [...done.keys()].reduce((n, i) => n + need.get(i), 0);
  return {
    dir, key, done, get frames() { return frames(); },
    partPath: i => path.join(dir, segName(i) + '.part'),
    // Đoạn của cảnh i đã mã hóa xong (tệp .part đã đóng): đổi tên rồi ghi vào bảng.
    async record(i, count) {
      const part = path.join(dir, segName(i) + '.part'), file = path.join(dir, segName(i));
      await fs.rename(part, file);
      const st = await fs.stat(file);
      m.scenes[i] = { file: segName(i), frames: count, bytes: st.size };
      done.set(i, file);
      await save();
    },
    // Bỏ đoạn của cảnh i (ví dụ đoạn bị khung đen) để lần dựng sau vẽ lại cảnh đó.
    async drop(i) { done.delete(i); delete m.scenes[i]; await fs.rm(path.join(dir, segName(i)), { force: true }).catch(() => {}); await save(); },
    async finish() { await fs.rm(dir, { recursive: true, force: true }); },
  };
}

// Danh sách cho bộ ghép «concat» của ffmpeg: đường dẫn tuyệt đối, dấu «/», nháy đơn được thoát.
function concatList(files) {
  return files.map(f => `file '${String(f).replace(/\\/g, '/').replace(/'/g, "'\\''")}'`).join('\n') + '\n';
}

// Đoạn mã hóa trung gian: chất lượng cao, không dùng khung B (đoạn nào cũng đúng số khung, ghép nối không lệch).
function segmentArgs({ fps, out }) {
  return ['-hide_banner', '-loglevel', 'error', '-nostdin', '-y', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', 'pipe:0',
    '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '12', '-bf', '0', '-g', '60', '-pix_fmt', 'yuv420p', '-r', String(fps), '-f', 'mp4', out];
}

// Mở một tiến trình ffmpeg nhận khung JPEG qua ống dẫn. write(buf) ghi một khung; end() đóng ống và chờ ffmpeg xong (lỗi thì ném ra); cancel() bỏ dở.
function openSegment(ffmpeg, args, signal) {
  let child = null, stderr = '', spawnError = null, closed = false;
  const exited = new Promise(resolve => {
    child = spawn(ffmpeg, args, { windowsHide: true, shell: false, stdio: ['pipe', 'ignore', 'pipe'] });
    child.stderr.on('data', b => { stderr = (stderr + b).slice(-4000); });
    child.stdin.on('error', () => { /* báo ở lúc đóng */ });
    child.once('error', e => { spawnError = e; });
    child.once('close', (code, sig) => { closed = true; resolve({ code, sig }); });
  });
  // Dừng: đóng đầu vào và tắt ffmpeg; ffmpeg còn chờ đọc tiếp thì sau 1,5 giây tắt hẳn (đoạn đang dở sẽ bỏ, các đoạn xong vẫn giữ).
  const abort = () => { try { child.stdin.destroy(); } catch { /* đã đóng */ } try { child.kill(); } catch { /* đã thoát */ } const t = setTimeout(() => { if (!closed) try { child.kill('SIGKILL'); } catch { /* đã thoát */ } }, 1500); t.unref?.(); };
  signal?.addEventListener('abort', abort, { once: true });
  const fail = async cause => {
    const r = await exited;
    if (spawnError) return Error(`Không mở được ffmpeg: ${spawnError.message}`);
    return Object.assign(Error(`ffmpeg thất bại (${r.code ?? r.sig}): ${stderr.trim().split('\n').slice(0, 3).join(' ') || (cause && cause.message) || 'đã đóng trước khi ghi xong'}`), { ffmpegExit: r.code ?? r.sig });
  };
  return {
    write: buf => new Promise((resolve, reject) => {
      if (closed || child.stdin.destroyed || child.stdin.writableEnded) return fail().then(reject);
      child.stdin.write(buf, err => err ? fail(err).then(reject) : resolve());
    }),
    async end() {
      try { child.stdin.end(); } catch { /* đã đóng */ }
      const r = await exited;
      signal?.removeEventListener('abort', abort);
      if (signal?.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' });
      if (spawnError || r.code !== 0) throw await fail();
    },
    async cancel() {
      abort();
      signal?.removeEventListener('abort', abort);
      await exited;
    },
  };
}

module.exports = { VERSION, segName, resumeKey, openResume, concatList, segmentArgs, openSegment };
