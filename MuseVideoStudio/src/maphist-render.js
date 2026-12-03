// Cửa sổ ẩn dựng video bản đồ: nhận dữ liệu bản đồ + dòng thời gian, vẽ từng khung rồi gửi JPEG về tiến trình chính.
// Chạy được cả trong trình duyệt thường (khi kiểm thử) nếu không có cầu nối `maphistBridge`: khi đó run() trả mảng khung.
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
  window.MapRender = {
    async init({ raw, timeline, chibis = null, photos = null, software = false }) {
      canvas = document.getElementById('c');
      const W = timeline.W || 1920, H = timeline.H || 1080;   // khung ngang 1920×1080 hoặc dọc 1080×1920
      if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
      staging = null; useStaging = false;
      if (software) canvas.getContext('2d', { willReadFrequently: true });
      const geo = window.maphistGeo.build(raw);
      R = window.maphistDraw.create({ canvas, geo, W, H, CY: timeline.CY });
      tl = timeline; R.setTimeline(tl);
      // nhân vật chibi (tên thế lực → ảnh data URL do Muse vẽ): giải mã một lần cho mỗi cửa sổ; ảnh hỏng thì bỏ qua, video vẫn dựng
      if (chibis) {
        const bmps = {};
        for (const [name, url] of Object.entries(chibis)) { try { bmps[name] = await fetch(url).then(r => r.blob()).then(b => createImageBitmap(b)); } catch { /* bỏ ảnh này */ } }
        R.setChibis(bmps);
      }
      // ảnh thật chèn vào khung cắt cảnh (số thứ tự giai đoạn → ảnh data URL): cùng cách giải mã, ảnh hỏng thì bỏ qua
      if (photos) {
        const bmps = {};
        for (const [idx, url] of Object.entries(photos)) { try { bmps[idx] = await fetch(url).then(r => r.blob()).then(b => createImageBitmap(b)); } catch { /* bỏ ảnh này */ } }
        R.setPhotos(bmps);
      }
      await Promise.all(['400 40px MapLora', '600 40px MapLora', '700 40px MapLora', 'italic 600 40px MapLora', 'italic 700 40px MapLora', '900 40px MapImpact', '400 40px MapDisplay', '800 40px MapRound', '700 40px MapLabel'].map(f => document.fonts.load(f)));
      return { frames: Math.ceil(tl.total * tl.fps) };
    },
    // Không vẽ chồng khung đang mã hóa; vẫn gửi khung trước trong lúc dựng khung mới.
    async frame(t, quality = .92) { R.drawFrame(t); return encode(quality, Math.round(t * tl.fps)); },
    // Ảnh bìa 16:9 (một khung JPEG, trả về base64): kiểu duy nhất «Trước / Sau» (giai đoạn đầu | giai đoạn cuối, bản đồ phóng to, năm RẤT TO).
    async thumbnail({ raw, timeline, quality = .92, portrait = '', variant = 0 }) {
      await this.init({ raw, timeline: { ...timeline, W: 1920, H: 1080, CY: 505 } });   // ảnh bìa luôn 16:9, kể cả video dọc
      let img = null;   // chân dung nhân vật (data URL, do Muse vẽ): có thì ghép lên ảnh bìa «Chiến dịch»; lỗi giải mã thì bỏ qua, ảnh bìa vẫn ra
      if (portrait) { try { const bmp = await fetch(portrait).then(r => r.blob()).then(b => createImageBitmap(b)); img = bmp; } catch { img = null; } }
      this.lastStyle = R.drawThumbnail({ portrait: img, variant }) || '';   // kiểu ảnh bìa đã vẽ: campaign / clash / beforeafter (đọc bằng MapRender.lastStyle)
      const buf = await encode(quality);
      let str = '';
      for (let i = 0; i < buf.length; i += 0x8000) str += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
      return btoa(str);
    },
    // Khung mà cửa sổ số `worker` (trong `workers` cửa sổ) phải vẽ: cả video chia thành khối `chunk` khung liên tiếp, phát vòng tròn cho các cửa sổ.
    // Khung liền nhau nằm cùng một cửa sổ nên bộ nhớ đệm bản đồ vẫn có tác dụng; mỗi khung chỉ phụ thuộc thời điểm t nên vẽ ở cửa sổ nào cũng ra đúng một hình.
    // from > 0: chỉ vẽ tiếp các khung từ số `from` trở đi (khởi động lại cửa sổ sau khi một cửa sổ bị treo / tắt); khung nào cũng vẫn đúng một cửa sổ.
    framesOf(N, worker = 0, workers = 1, chunk = 24, from = 0) {
      const list = [], c0 = Math.max(0, Math.floor(from / chunk));
      for (let c = worker + (c0 > worker ? Math.ceil((c0 - worker) / workers) * workers : 0); c * chunk < N; c += workers) for (let i = Math.max(c * chunk, from); i < Math.min(N, (c + 1) * chunk); i++) list.push(i);
      return list;
    },
    async run({ fps = tl.fps, quality = .92, worker = 0, workers = 1, chunk = 24, from = 0 } = {}) {
      const bridge = window.maphistBridge, N = Math.ceil(tl.total * fps), out = [];
      const list = this.framesOf(N, worker, workers, chunk, from);
      let inflight = null;
      for (let k = 0; k < list.length; k++) {
        const i = list[k];
        R.drawFrame(i / fps);
        const buf = await encode(quality, i);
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
  window.__mapRenderReady = true;
})();
