// Cửa sổ ẩn dựng video «Truyện đời thường»: nhận dòng thời gian, vẽ từng khung rồi gửi JPEG về tiến trình chính.
// Chạy được cả trong trình duyệt thường (khi kiểm thử) nếu không có cầu nối `lifeBridge`: khi đó run() trả mảng khung.
(function () {
  'use strict';
  let R = null, tl = null, canvas = null;
  const encode = quality => new Promise((resolve, reject) => canvas.toBlob(blob => blob ? blob.arrayBuffer().then(b => resolve(new Uint8Array(b)), reject) : reject(Error('Không mã hóa được khung hình.')), 'image/jpeg', quality));
  window.LifeRender = {
    async init({ timeline }) {
      canvas = document.getElementById('c');
      R = window.lifeDraw.create({ canvas, W: timeline.W || 1920, H: timeline.H || 1080 });
      tl = timeline; R.setTimeline(tl);
      await Promise.all(['italic 400 44px LifeLora', 'italic 600 44px LifeLora', 'bold 54px LifeLora'].map(f => document.fonts.load(f).catch(() => null)));
      return { frames: Math.ceil(tl.total * tl.fps) };
    },
    async frame(t, quality = .92) { R.drawFrame(t); return encode(quality); },
    // Khung mà cửa sổ số `worker` (trong `workers` cửa sổ) phải vẽ: khối `chunk` khung liên tiếp, phát vòng tròn; from > 0: chỉ vẽ tiếp từ khung đó.
    framesOf(N, worker = 0, workers = 1, chunk = 24, from = 0) {
      const list = [], c0 = Math.max(0, Math.floor(from / chunk));
      for (let c = worker + (c0 > worker ? Math.ceil((c0 - worker) / workers) * workers : 0); c * chunk < N; c += workers) for (let i = Math.max(c * chunk, from); i < Math.min(N, (c + 1) * chunk); i++) list.push(i);
      return list;
    },
    async run({ fps = tl.fps, quality = .92, worker = 0, workers = 1, chunk = 24, from = 0 } = {}) {
      const bridge = window.lifeBridge, N = Math.ceil(tl.total * fps), out = [];
      const list = this.framesOf(N, worker, workers, chunk, from);
      let inflight = null;
      for (let k = 0; k < list.length; k++) {
        const i = list[k];
        R.drawFrame(i / fps);
        const encoded = encode(tl.style === 'clear' ? Math.max(quality,.98) : quality);
        if (inflight) { const r = await inflight; if (r && r.stop) return { frames: k, stopped: true }; }
        inflight = encoded.then(buf => bridge ? bridge.frame(i, buf) : (out.push(buf), null));
      }
      if (inflight) { const r = await inflight; if (r && r.stop) return { frames: list.length, stopped: true }; }
      return bridge ? { frames: list.length, stopped: false } : { frames: list.length, stopped: false, buffers: out };
    }
  };
  window.__lifeRenderReady = true;
})();
