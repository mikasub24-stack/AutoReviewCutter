// Cửa sổ ẩn dựng video «Hoạt hình 3D phẳng» (toon3d): vẽ từng khung bằng WebGL rồi gửi JPEG về tiến trình chính (maphist-frames.cjs createWindowFrames).
// timeline.frames (tùy chọn): danh sách số khung thật cần vẽ (bỏ các cảnh đã vẽ khi dựng tiếp); khung thứ k gửi về là frames[k].
import { createStage, composeFrame } from './toon3d/toon3d.js';
import { buildAuto } from './toon3d/toon-auto.js';
import { drawExplain, loadWorld } from './toon3d/toon-explain.js';

let tl = null, st = null, canvas = null, out = null, octx = null;
const toJpeg = quality => new Promise((resolve, reject) => out.toBlob(b => b ? b.arrayBuffer().then(a => resolve(new Uint8Array(a)), reject) : reject(Error('Không mã hóa được khung hình.')), 'image/jpeg', quality));
window.ToonRender = {
  async init({ timeline }) {
    tl = timeline; canvas = document.getElementById('g'); canvas.width = tl.W; canvas.height = tl.H;
    st = createStage(canvas, tl.W, tl.H, buildAuto);
    out = document.createElement('canvas'); out.width = tl.W; out.height = tl.H; octx = out.getContext('2d', { alpha: false });
    if ((tl.scenes || []).some(s => (s.explain || []).some(x => x.kind === 'map'))) await loadWorld();
    return { frames: (tl.frames || []).length || Math.ceil(tl.total * tl.fps) };
  },
  // Khung 3D rồi lớp hình giải thích (nhãn, đếm người, bản đồ, thẻ, câu trích, cận vật) vẽ 2D lên trên.
  // Mỗi khung bắt đầu từ nền đen sạch: nếu khung 3D không vẽ được thì lớp chữ không chồng lên các khung trước.
  // Card đồ họa mất ngữ cảnh vẽ (thường do đầy bộ nhớ card) thì báo lỗi ngay thay vì gửi khung đen: bộ điều phối mở lại ít cửa sổ hơn và vẽ tiếp từ khung đang dở.
  draw(t) {
    if (st.lost && st.lost()) throw Error('TOON_GL_LOST: card đồ họa mất ngữ cảnh vẽ (thường do đầy bộ nhớ card khi mở nhiều cửa sổ vẽ).');
    octx.setTransform(1, 0, 0, 1, 0, 0); octx.globalAlpha = 1; octx.filter = 'none'; octx.fillStyle = '#000'; octx.fillRect(0, 0, tl.W, tl.H);
    composeFrame(st, tl, t, octx, tl.W, tl.H, canvas, drawExplain);
    if (st.lost && st.lost()) throw Error('TOON_GL_LOST: card đồ họa mất ngữ cảnh vẽ (thường do đầy bộ nhớ card khi mở nhiều cửa sổ vẽ).');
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
      this.draw(f / fps);
      const buf = await toJpeg(quality);
      if (inflight) { const r = await inflight; if (r?.error) throw r.error; if (r?.stop) return { frames: k, stopped: true }; }
      inflight = Promise.resolve(bridge.frame(i, buf)).catch(error => ({ error }));
    }
    if (inflight) { const r = await inflight; if (r?.error) throw r.error; if (r?.stop) return { frames: list.length, stopped: true }; }
    // Giờ nổ / bắn / máy bay / động cơ của các cảnh đã vẽ: tiến trình chính trộn bản thu thật đúng lúc trong hình.
    try { const ev = st.events ? [...st.events()].map(([scene, events]) => ({ scene, events })) : []; if (ev.length && bridge.events) await bridge.events(ev); } catch { /* thiếu tiếng thì vẫn có hình */ }
    return { frames: list.length, stopped: false };
  },
};
window.__toonRenderReady = true;
