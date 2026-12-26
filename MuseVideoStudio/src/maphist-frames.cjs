// Nguồn khung hình thật cho tab «Bản đồ lịch sử»: các cửa sổ Electron ẩn vẽ canvas và gửi từng khung JPEG về tiến trình chính.
// Nhiều cửa sổ vẽ song song (mỗi cửa sổ một khối khung liên tiếp, phát vòng tròn); khung được xếp lại đúng thứ tự trước khi đưa cho onFrame.
// Dùng qua createMapService({ renderFrames }); kiểm thử thay bằng nguồn khung giả.
const os = require('node:os');
const path = require('node:path');

const MAX_WORKERS = 16;
const CHUNK = 24;   // số khung liên tiếp mỗi cửa sổ vẽ một lượt (khung liền nhau cùng cửa sổ để tận dụng bộ nhớ đệm bản đồ)

// Số cửa sổ vẽ theo số luồng CPU và dung lượng RAM (mỗi cửa sổ vẽ tốn vài trăm MB đến ~1 GB): chừa chỗ cho bộ mã hóa video và giao diện.
// Có thể ép bằng biến môi trường MUSE_RENDER_WORKERS hoặc ô «Số cửa sổ vẽ» trong tab (1–MAX_WORKERS).
function defaultWorkers(cores = os.cpus().length, env = process.env.MUSE_RENDER_WORKERS, memGB = os.totalmem() / 2 ** 30) {
  const forced = Math.round(Number(env));
  if (forced >= 1 && forced <= MAX_WORKERS) return forced;
  // Máy mạnh thì vẽ nhiều cửa sổ hơn: khoảng một cửa sổ cho mỗi 2,5 luồng CPU (12 luồng → 5, 16 → 6, 24 → 10), mỗi cửa sổ cần ~1,5 GB RAM chừa chỗ cho hệ thống.
  const byCpu = cores >= 10 ? Math.max(4, Math.round(cores / 2.5)) : cores >= 6 ? 3 : cores >= 4 ? 2 : 1;
  const byRam = memGB >= 12 ? Math.floor((memGB - 4) / 1.5) : memGB >= 7.5 ? 3 : memGB >= 5 ? 2 : 1;
  return Math.min(byCpu, byRam, MAX_WORKERS);
}

// Nhận khung theo thứ tự bất kỳ, gọi onFrame đúng thứ tự 0,1,2,… Cửa sổ chỉ bị giữ lại khi nó vượt quá `limit` khung so với khung chờ ghi
// (giữ RAM nhỏ khi vẽ nhanh hơn mã hóa). Lỗi hoặc yêu cầu dừng từ onFrame truyền cho mọi cửa sổ qua { stop: true }.
function orderedSink({ onFrame, limit }) {
  let next = 0, pumping = false, stopped = false, failure = null, loop = Promise.resolve();
  const held = new Map();   // index -> { buffer, ack, acked }
  const release = () => {
    for (const [index, h] of held) {
      if (h.acked) continue;
      if (stopped || failure) { h.acked = true; h.ack({ stop: true }); }
      else if (index - next < limit) { h.acked = true; h.ack({ stop: false }); }
    }
  };
  // Một vòng ghi duy nhất chạy tại một thời điểm; trả về lời hứa hoàn tất khi không còn khung liền kề nào để ghi.
  function pump() {
    if (pumping) return loop;
    pumping = true;
    loop = (async () => {
      try {
        while (!stopped && !failure && held.has(next)) {
          const h = held.get(next); held.delete(next);
          const index = next++;
          try { const r = await onFrame(h.buffer, index); if (r && r.stop) stopped = true; } catch (error) { failure = error; }
          if (!h.acked) { h.acked = true; h.ack({ stop: stopped || Boolean(failure) }); }
          release();
        }
      } finally { pumping = false; release(); }
    })();
    return loop;
  }
  return {
    push(index, buffer) {
      if (stopped || failure) return Promise.resolve({ stop: true });
      if (index < next || held.has(index)) return Promise.resolve({ stop: false });
      return new Promise(ack => { held.set(index, { buffer, ack, acked: false }); release(); pump(); });
    },
    dropUnwritten() {
      for (const h of held.values()) if (!h.acked) h.ack({ stop: true });
      held.clear();
    },
    // Các cửa sổ báo xong khi khung cuối vừa được nhận (chưa chắc đã ghi): đợi ghi nốt các khung còn giữ lại.
    async flush() { await pump(); },
    get stopped() { return stopped; },
    get failure() { return failure; },
    get written() { return next; },
    get pumping() { return pumping; },
    get held() { return held.size; }
  };
}

// Canh cửa sổ vẽ: không có khung mới nào được ghi trong STALL_MS (sau khung đầu tiên) hoặc FIRST_STALL_MS (lúc đang nạp bản đồ) thì coi là cửa sổ bị treo; cửa sổ bị hệ điều hành tắt (hết RAM) cũng vậy.
// Hai trường hợp này đóng hết cửa sổ, mở lại ÍT cửa sổ hơn và vẽ tiếp từ khung đang dở (tối đa MAX_RESTARTS lần). Nếu chính bộ ghi (ffmpeg) không nhận thêm khung thì khởi động lại cửa sổ cũng vô ích: báo lỗi rõ.
const STALL_MS = 90000, FIRST_STALL_MS = 240000, MAX_RESTARTS = 3;
const isEncodingFailure = error => /MAP_FRAME_ENCODE:|Không mã hóa được khung hình/i.test(String(error?.message||error||''));
const recoverable = error => Object.assign(error, { recoverable: true });

// Mặc định vẽ bản đồ lịch sử; tab «Truyện đời thường» dùng cùng bộ máy (nhiều cửa sổ ẩn, sắp lại thứ tự khung, tự mở lại khi treo) với trang, cầu nối, kênh IPC và tên đối tượng riêng.
function createWindowFrames({ BrowserWindow, ipcMain, quality = .92, workers = 0, stallMs = STALL_MS, firstStallMs = FIRST_STALL_MS, maxRestarts = MAX_RESTARTS,
  page = 'maphist-render.html', preload = 'maphist-render-preload.cjs', channel = 'maphist:frame', api = 'MapRender', ready = '__mapRenderReady', initOf = null }) {
  let current = null;   // { senders: Set, push }
  let registered = false;
  const register = () => {
    if (registered) return;
    registered = true;
    ipcMain.handle(channel, async (event, index, buffer) => {
      const cur = current;
      if (!cur || !cur.senders.has(event.sender)) return { stop: true };
      return cur.push(index, buffer);
    });
  };
  const makeWindow = timeline => new BrowserWindow({
    show: false, width: timeline.W, height: timeline.H, useContentSize: true, backgroundColor: '#000000',
    webPreferences: { preload: path.join(__dirname, preload), contextIsolation: true, nodeIntegration: false, sandbox: true, backgroundThrottling: false }
  });
  const destroy = win => { try { if (!win.isDestroyed()) win.destroy(); } catch { /* đã đóng */ } };

  // timeline đã dựng sẵn, raw = dữ liệu world.json; onFrame(buffer, index) được gọi đúng thứ tự khung và trả { stop } để dừng sớm.
  async function renderFrames({ timeline, raw, fps, signal, onFrame, onInfo = () => {}, workers: wanted = 0, chibis = null, photos = null }) {
    register();
    const total = Math.ceil(timeline.total * fps);
    let count = Math.max(1, Math.min(Math.min(MAX_WORKERS, Math.round(Number(wanted)) || workers || defaultWorkers()), Math.ceil(total / CHUNK)));
    const sink = orderedSink({ onFrame, limit: CHUNK * Math.min(count, 4) });
    let wins = [];
    const stopAll = () => wins.forEach(destroy);
    signal?.addEventListener('abort', stopAll, { once: true });
    const aborted = () => Object.assign(Error('Đã dừng.'), { name: 'AbortError' });
    const init = initOf ? initOf({ raw, timeline, chibis, photos }) : JSON.stringify({ raw, timeline, chibis: chibis && Object.keys(chibis).length ? chibis : null, photos: photos && Object.keys(photos).length ? photos : null });
    // Một lượt: mở `n` cửa sổ, vẽ các khung từ `from`; xong khi mọi cửa sổ xong, hỏng khi một cửa sổ lỗi / bị tắt / không ra khung mới.
    const pass = (n, from, restarts, software, restartReason) => new Promise((resolve, reject) => {
      const mine = Array.from({ length: n }, () => makeWindow(timeline));
      wins = mine;
      current = { senders: new Set(mine.map(w => w.webContents)), push: (index, buffer) => sink.push(index, buffer) };
      onInfo({ workers: n, restarts, software, restartReason });
      let settled = false, timer = null;
      const onAbort = () => finish(aborted());   // bấm Dừng: xong lượt ngay, không chờ cửa sổ đã đóng trả lời
      const finish = (error) => { if (settled) return; settled = true; clearInterval(timer); signal?.removeEventListener('abort', onAbort); error ? reject(error) : resolve(); };
      signal?.addEventListener('abort', onAbort, { once: true }); if (signal?.aborted) queueMicrotask(onAbort);
      for (const w of mine) {
        const wc = w.webContents;
        if (wc && typeof wc.on === 'function') wc.on('render-process-gone', (_e, d) => finish(recoverable(Error(`Một cửa sổ vẽ bị tắt đột ngột (${(d && d.reason) || 'không rõ'}), thường do thiếu RAM (đang mở ${n} cửa sổ vẽ).`))));
      }
      let last = sink.written, lastAt = Date.now(), progressed = false;
      timer = setInterval(() => {
        if (sink.written !== last) { last = sink.written; lastAt = Date.now(); progressed = true; return; }
        if (sink.stopped || sink.failure) return;
        const limit = progressed ? stallMs : firstStallMs;
        if (Date.now() - lastAt <= limit) return;
        const secs = Math.round((Date.now() - lastAt) / 1000);
        // Bộ ghi (ffmpeg) đang mắc ở khung này: cửa sổ vẽ không có lỗi, mở lại cũng không giúp.
        if (sink.pumping) finish(Object.assign(Error(`Bộ mã hóa video (ffmpeg) không nhận thêm khung hình trong ${secs} giây (đang ở khung ${sink.written}). Kiểm tra ổ đĩa còn chỗ, tắt phần mềm diệt virus quét thư mục video rồi bấm Dựng lại.`), { stalledWriter: true }));
        else finish(recoverable(Error(`Không có khung hình mới trong ${secs} giây (đang ở khung ${sink.written}): một cửa sổ vẽ bị treo.`)));
      }, Math.min(1000, Math.max(20, Math.floor(stallMs / 4))));
      Promise.all(mine.map(async (win, k) => {
        await win.loadFile(path.join(__dirname, page));
        const wc = win.webContents;
        await wc.executeJavaScript(`window.${ready} === true`);
        const config = software && api === 'MapRender' ? init.slice(0, -1) + ',"software":true}' : init;
        await wc.executeJavaScript(api + '.init(' + config + ')');
        return wc.executeJavaScript(`${api}.run(${JSON.stringify({ fps, quality, worker: k, workers: n, chunk: CHUNK, from })})`);
      })).then(() => finish(), finish);
    });
    try {
      let restarts = 0, from = 0, software = false, restartReason = '';
      for (;;) {
        try { await pass(count, from, restarts, software, restartReason); break; }
        catch (error) {
          current = null;
          stopAll();
          if (signal?.aborted) throw aborted();
          if (sink.failure) throw sink.failure;
          if (/TOON_GL_LOST/.test(String(error?.message || error || ''))) recoverable(error);   // Chiến tranh 2D: card đồ họa mất ngữ cảnh vẽ, mở lại ít cửa sổ hơn rồi vẽ tiếp
          const encoding = isEncodingFailure(error);
          if ((!error.recoverable && !encoding) || restarts >= maxRestarts) {
            if (encoding) throw Error(String(error.message || error).replace(/^.*?MAP_FRAME_ENCODE:\s*/i, '') + ' Tool đã thử mã hóa dự phòng. Thử lại với 1 cửa sổ vẽ; kịch bản vẫn được giữ.');
            throw error;
          }
          // Ghi hết khung liền kề đã nhận, bỏ buffer cũ còn lệch thứ tự.
          await sink.flush();
          if (sink.failure) throw sink.failure;
          sink.dropUnwritten();
          if (signal?.aborted) throw aborted();
          restarts++; from = sink.written; count = Math.max(1, Math.floor(count / 2));
          restartReason = encoding ? 'encoding' : 'window';
          software = software || (encoding && api === 'MapRender');
        }
      }
      await sink.flush();
      if (signal?.aborted) throw aborted();
      if (sink.failure) throw sink.failure;
      return { frames: sink.written, stopped: sink.stopped, workers: count, restarts };
    } catch (error) {
      if (signal?.aborted) throw aborted();
      throw sink.failure || error;
    } finally {
      signal?.removeEventListener('abort', stopAll);
      current = null;
      sink.dropUnwritten();
      stopAll();
    }
  }
  // Một ảnh bìa tĩnh «Trước / Sau» (giai đoạn đầu | giai đoạn cuối): cửa sổ ẩn vẽ, trả về Buffer JPEG.
  async function renderStill({ timeline, raw, quality = .92, signal, portrait = '', variant = 0 }) {
    const win = makeWindow({ ...timeline, W: 1920, H: 1080 });   // ảnh bìa luôn 16:9
    const stop = () => destroy(win);
    signal?.addEventListener('abort', stop, { once: true });
    try {
      await win.loadFile(path.join(__dirname, 'maphist-render.html'));
      const wc = win.webContents;
      await wc.executeJavaScript('window.__mapRenderReady === true');
      const b64 = await wc.executeJavaScript(`MapRender.thumbnail(${JSON.stringify({ raw, timeline, quality, portrait, variant })})`);
      const out = Buffer.from(b64, 'base64');
      out.style = String(await wc.executeJavaScript('MapRender.lastStyle || ""').catch(() => ''));   // kiểu ảnh bìa đã vẽ (campaign / clash / beforeafter)
      return out;
    } finally {
      signal?.removeEventListener('abort', stop);
      stop();
    }
  }
  return { renderFrames, renderStill };
}

module.exports = { createWindowFrames, orderedSink, defaultWorkers, CHUNK, MAX_WORKERS };
