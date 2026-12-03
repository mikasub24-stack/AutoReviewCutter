// Cửa sổ ẩn dựng video «Truyện đời thường»: nhận dòng thời gian, vẽ từng khung rồi gửi JPEG về tiến trình chính.
// Chạy được cả trong trình duyệt thường (khi kiểm thử) nếu không có cầu nối `lifeBridge`: khi đó run() trả mảng khung.
(function () {
  'use strict';
  let R = null, tl = null, canvas = null, staging = null, useStaging = false;
  const isJpeg = b => b?.length > 4 && b[0] === 255 && b[1] === 216 && b[2] === 255;
  const toJpeg = (target, quality) => new Promise((resolve, reject) => {
    target.toBlob(blob => {
      if (!blob || blob.type !== 'image/jpeg') { reject(Error('Chromium không trả ảnh JPEG.')); return; }
      blob.arrayBuffer().then(b => {
        const bytes = new Uint8Array(b);
        if (isJpeg(bytes)) resolve(bytes); else reject(Error('Ảnh JPEG không hợp lệ.'));
      }, reject);
    }, 'image/jpeg', quality);
  });
  async function encode(quality, index) {
    const source = canvas.getContext('2d');
    try {
      if (source.isContextLost?.()) throw Error('Canvas bị mất kết nối.');
      if (!useStaging) {
        try { return await toJpeg(canvas, quality); }
        catch { /* Canvas vẫn giữ chính khung hiện tại để sao lưu. */ }
      }
      if (source.isContextLost?.()) throw Error('Canvas bị mất kết nối.');
      if (!staging || staging.width !== canvas.width || staging.height !== canvas.height) {
        staging = document.createElement('canvas');
        staging.width = canvas.width; staging.height = canvas.height;
      }
      const ctx = staging.getContext('2d', { alpha: false, willReadFrequently: true });
      const pixels = source.getImageData(0, 0, canvas.width, canvas.height);
      if (source.isContextLost?.()) throw Error('Mất dữ liệu khung hình.');
      ctx.putImageData(pixels, 0, 0);
      let bytes;
      try { bytes = await toJpeg(staging, quality); }
      catch {
        const prefix = 'data:image/jpeg;base64,', url = staging.toDataURL('image/jpeg', quality);
        if (!url.startsWith(prefix)) throw Error('Không tạo được ảnh JPEG dự phòng.');
        bytes = Uint8Array.from(atob(url.slice(prefix.length)), c => c.charCodeAt(0));
        if (!isJpeg(bytes)) throw Error('Ảnh JPEG dự phòng không hợp lệ.');
      }
      useStaging = true;
      return bytes;
    } catch (e) {
      const detail = e?.message ? ' ' + e.message : '';
      throw Error('MAP_FRAME_ENCODE: Không mã hóa được khung hình' + (Number.isInteger(index) ? ' số ' + (index + 1) : '') + '.' + detail);
    }
  }
  window.LifeRender = {
    async init({ timeline, software = false }) {
      canvas = document.getElementById('c');
      staging = null; useStaging = false;
      if (software) canvas.getContext('2d', { willReadFrequently:true });
      R = window.lifeDraw.create({ canvas, W: timeline.W || 1920, H: timeline.H || 1080 });
      tl = timeline; R.setTimeline(tl);
      await Promise.all(['italic 400 44px LifeLora', 'italic 600 44px LifeLora', 'bold 54px LifeLora'].map(f => document.fonts.load(f).catch(() => null)));
      return { frames: Math.ceil(tl.total * tl.fps) };
    },
    async frame(t, quality = .92) { R.drawFrame(t); return encode(quality, Math.round(t * tl.fps)); },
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
        const buf = await encode(tl.style === 'clear' ? Math.max(quality,.98) : quality, i);
        if (inflight) {
          const r = await inflight;
          if (r?.error) throw r.error;
          if (r?.stop) return { frames: k, stopped: true };
        }
        if (bridge) inflight = Promise.resolve(bridge.frame(i, buf)).catch(error => ({ error }));
        else out.push(buf);
      }
      if (inflight) { const r = await inflight; if (r?.error) throw r.error; if (r?.stop) return { frames: list.length, stopped: true }; }
      return bridge ? { frames: list.length, stopped: false } : { frames: list.length, stopped: false, buffers: out };
    }
  };
  window.__lifeRenderReady = true;
})();
