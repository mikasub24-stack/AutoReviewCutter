// Cửa sổ ẩn dựng video «Hoạt hình 3D phẳng» (toon3d): vẽ từng khung bằng WebGL rồi gửi JPEG về tiến trình chính (maphist-frames.cjs createWindowFrames).
// timeline.frames (tùy chọn): danh sách số khung thật cần vẽ (bỏ các cảnh đã vẽ khi dựng tiếp); khung thứ k gửi về là frames[k].
import { createStage } from './toon3d/toon3d.js';
import { buildAuto } from './toon3d/toon-auto.js';

let tl = null, st = null, canvas = null;
const toJpeg = quality => new Promise((resolve, reject) => canvas.toBlob(b => b ? b.arrayBuffer().then(a => resolve(new Uint8Array(a)), reject) : reject(Error('Không mã hóa được khung hình.')), 'image/jpeg', quality));
window.ToonRender = {
  async init({ timeline }) {
    tl = timeline; canvas = document.getElementById('g'); canvas.width = tl.W; canvas.height = tl.H;
    st = createStage(canvas, tl.W, tl.H, buildAuto);
    return { frames: (tl.frames || []).length || Math.ceil(tl.total * tl.fps) };
  },
  framesOf(N, worker = 0, workers = 1, chunk = 24, from = 0) {
    const list = [], c0 = Math.max(0, Math.floor(from / chunk));
    for (let c = worker + (c0 > worker ? Math.ceil((c0 - worker) / workers) * workers : 0); c * chunk < N; c += workers) for (let i = Math.max(c * chunk, from); i < Math.min(N, (c + 1) * chunk); i++) list.push(i);
    return list;
  },
  async run({ fps = tl.fps, quality = .92, worker = 0, workers = 1, chunk = 24, from = 0 } = {}) {
    const bridge = window.toonBridge, real = tl.frames && tl.frames.length ? tl.frames : null, N = real ? real.length : Math.ceil(tl.total * fps);
    const list = this.framesOf(N, worker, workers, chunk, from);
    let inflight = null;
    for (let k = 0; k < list.length; k++) {
      const i = list[k], f = real ? real[i] : i;
      st.frame(tl, f / fps);
      const buf = await toJpeg(quality);
      if (inflight) { const r = await inflight; if (r?.error) throw r.error; if (r?.stop) return { frames: k, stopped: true }; }
      inflight = Promise.resolve(bridge.frame(i, buf)).catch(error => ({ error }));
    }
    if (inflight) { const r = await inflight; if (r?.error) throw r.error; if (r?.stop) return { frames: list.length, stopped: true }; }
    return { frames: list.length, stopped: false };
  },
};
window.__toonRenderReady = true;
