// Cửa sổ ẩn dựng video bản đồ: nhận dữ liệu bản đồ + dòng thời gian, vẽ từng khung rồi gửi JPEG về tiến trình chính.
// Chạy được cả trong trình duyệt thường (khi kiểm thử) nếu không có cầu nối `maphistBridge`: khi đó run() trả mảng khung.
(function () {
  'use strict';
  let R = null, tl = null, canvas = null;
  const encode = quality => new Promise((resolve, reject) => canvas.toBlob(blob => blob ? blob.arrayBuffer().then(b => resolve(new Uint8Array(b)), reject) : reject(Error('Không mã hóa được khung hình.')), 'image/jpeg', quality));
  window.MapRender = {
    async init({ raw, timeline, chibis = null, photos = null }) {
      canvas = document.getElementById('c');
      const W = timeline.W || 1920, H = timeline.H || 1080;   // khung ngang 1920×1080 hoặc dọc 1080×1920
      if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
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
    // Vẽ khung i/fps. Mã hóa JPEG của khung i chạy song song với việc vẽ khung i+1.
    async frame(t, quality = .92) { R.drawFrame(t); return encode(quality); },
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
        const encoded = encode(quality);
        if (inflight) { const r = await inflight; if (r && r.stop) return { frames: k, stopped: true }; }
        inflight = encoded.then(buf => bridge ? bridge.frame(i, buf) : (out.push(buf), null));
      }
      if (inflight) { const r = await inflight; if (r && r.stop) return { frames: list.length, stopped: true }; }
      return bridge ? { frames: list.length, stopped: false } : { frames: list.length, stopped: false, buffers: out };
    }
  };
  window.__mapRenderReady = true;
})();
