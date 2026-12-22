// Cửa sổ ẩn dựng video «Zoom khoa học»: shader WebGL vẽ phần hình, lớp chữ và thanh tỉ lệ vẽ bằng canvas 2D, rồi gửi JPEG về tiến trình chính.
// Chạy được cả trong trình duyệt thường (khi kiểm thử) nếu không có cầu nối `zoomBridge`: khi đó run() trả mảng khung.
(function () {
  'use strict';
  let tl = null, out = null, ctx = null, glc = null, gl = null, loc = null, plan = window.zoomPlan, lost = false;
  const FONT = '"ZoomInter", "Inter", "Segoe UI", system-ui, sans-serif';
  const isJpeg = b => b?.length > 4 && b[0] === 255 && b[1] === 216 && b[2] === 255;
  const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

  function compile(type, src) {
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src); gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) throw Error('Shader WebGL không biên dịch được: ' + gl.getShaderInfoLog(sh));
    return sh;
  }
  function setupGl(W, H) {
    glc = document.createElement('canvas'); glc.width = W; glc.height = H;
    glc.addEventListener('webglcontextlost', e => { e.preventDefault(); lost = true; });
    gl = glc.getContext('webgl', { antialias: false, alpha: false, depth: false, stencil: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
    if (!gl) throw Error('Máy này không bật được WebGL nên không dựng được video zoom. Cập nhật driver card đồ họa rồi thử lại.');
    const prog = gl.createProgram();
    gl.attachShader(prog, compile(gl.VERTEX_SHADER, window.zoomShader.VERTEX));
    gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, window.zoomShader.FRAGMENT));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw Error('Shader WebGL không nối được: ' + gl.getProgramInfoLog(prog));
    gl.useProgram(prog);
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const a = gl.getAttribLocation(prog, 'a');
    gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
    loc = {};
    for (const n of ['uRes', 'uT', 'uW0', 'uW1', 'uS0', 'uS1', 'uRot', 'uFade', 'uDrift', 'uK0', 'uK1']) loc[n] = gl.getUniformLocation(prog, n);
    gl.viewport(0, 0, W, H);
    lost = false;
  }

  function wrap(c, text, maxW) {
    const words = String(text).split(/\s+/).filter(Boolean), lines = [];
    let cur = '';
    for (const w of words) {
      const next = cur ? cur + ' ' + w : w;
      if (cur && c.measureText(next).width > maxW) { lines.push(cur); cur = w; } else cur = next;
    }
    if (cur) lines.push(cur);
    return lines;
  }
  function roundRect(c, x, y, w, h, r) {
    c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r);
    c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
  }

  // Lớp chữ: tiêu đề, thước log bên trái, thanh tỉ lệ ở giữa, chú thích. Ở khổ dọc né vùng giao diện của Shorts / Reels (đáy ~25%, mép phải ~12%).
  function overlay(st) {
    const W = tl.W, H = tl.H, portrait = H > W, u = (portrait ? W : H) / (portrait ? 1080 : 1080);
    const c = ctx, fade = st.fade;
    c.save();
    c.shadowColor = 'rgba(0,0,0,.65)'; c.shadowBlur = 10 * u;
    c.textAlign = 'center'; c.textBaseline = 'alphabetic';
    // tiêu đề
    c.globalAlpha = .94 * fade; c.fillStyle = '#ffffff';
    c.font = `700 ${Math.round(44 * u)}px ${FONT}`;
    const titleY = portrait ? H * .135 : H * .085;
    const tl1 = wrap(c, tl.title, W * (portrait ? .84 : .7));
    tl1.forEach((line, i) => c.fillText(line, W / 2, titleY + i * 56 * u));
    c.globalAlpha = .62 * fade;
    c.font = `500 ${Math.round(25 * u)}px ${FONT}`;
    c.fillText(tl.lang === 'en' ? 'Illustration, not to exact scale' : 'Mô phỏng minh họa, không theo đúng tỉ lệ', W / 2, titleY + tl1.length * 56 * u + 6 * u);

    // thước log: mỗi vạch là một bậc 10 lần, đánh dấu vị trí hiện tại
    const rx = (portrait ? .075 : .045) * W, ry0 = (portrait ? .30 : .22) * H, ry1 = (portrait ? .60 : .72) * H;
    const a = tl.from, b = tl.to, yOf = lw => ry0 + (a - lw) / (a - b) * (ry1 - ry0);
    c.shadowBlur = 6 * u; c.lineWidth = 2 * u; c.textAlign = 'left';
    c.strokeStyle = 'rgba(255,255,255,.35)'; c.globalAlpha = fade;
    c.beginPath(); c.moveTo(rx, ry0); c.lineTo(rx, ry1); c.stroke();
    for (let k = Math.floor(a); k >= Math.ceil(b); k--) {
      const y = yOf(k), major = [2, 0, -3, -6, -9].includes(k);
      c.strokeStyle = major ? 'rgba(255,255,255,.85)' : 'rgba(255,255,255,.4)';
      c.beginPath(); c.moveTo(rx, y); c.lineTo(rx + (major ? 20 : 11) * u, y); c.stroke();
      if (major) { c.fillStyle = 'rgba(255,255,255,.82)'; c.font = `500 ${Math.round(24 * u)}px ${FONT}`; c.fillText(plan.formatLength(k, tl.lang).text, rx + 30 * u, y + 8 * u); }
    }
    const my = yOf(Math.min(a, Math.max(b, st.logW)));
    c.fillStyle = '#ffd24a'; c.shadowColor = 'rgba(255,190,40,.85)'; c.shadowBlur = 14 * u;
    c.beginPath(); c.moveTo(rx - 4 * u, my); c.lineTo(rx - 22 * u, my - 11 * u); c.lineTo(rx - 22 * u, my + 11 * u); c.closePath(); c.fill();
    c.shadowColor = 'rgba(0,0,0,.65)';

    // ngắm ở tâm
    const cx = W / 2, cy = H / 2, rr = 30 * u;
    c.strokeStyle = 'rgba(255,255,255,.55)'; c.lineWidth = 2 * u; c.globalAlpha = .8 * fade;
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { c.beginPath(); c.moveTo(cx + dx * rr, cy + dy * rr); c.lineTo(cx + dx * (rr + 16 * u), cy + dy * (rr + 16 * u)); c.stroke(); }
    c.beginPath(); c.arc(cx, cy, 3.5 * u, 0, 6.2832); c.stroke();

    // thanh tỉ lệ
    const barA = smooth(.043, .075, st.bar.frac) * (1 - smooth(.385, .418, st.bar.frac));
    if (barA > .01) {
      const len = st.bar.frac * W, by = portrait ? H * .655 : H * .79, x0 = (W - len) / 2;
      c.globalAlpha = barA * fade; c.strokeStyle = '#ffffff'; c.lineWidth = 4 * u; c.shadowBlur = 8 * u;
      c.beginPath(); c.moveTo(x0, by - 12 * u); c.lineTo(x0, by + 12 * u); c.moveTo(x0, by); c.lineTo(x0 + len, by); c.moveTo(x0 + len, by - 12 * u); c.lineTo(x0 + len, by + 12 * u); c.stroke();
      c.fillStyle = '#ffffff'; c.textAlign = 'center'; c.font = `700 ${Math.round(34 * u)}px ${FONT}`;
      c.fillText(st.bar.label, W / 2, by - 24 * u);
    }

    // chú thích
    if (tl.captions && st.caption.alpha > .01 && st.caption.text) {
      const font = Math.round((portrait ? 43 : 40) * u), lh = Math.round(font * 1.38);
      c.font = `500 ${font}px ${FONT}`; c.textAlign = 'center';
      const lines = wrap(c, st.caption.text, W * (portrait ? .74 : .66));
      const pad = 26 * u, bw = Math.max(...lines.map(l => c.measureText(l).width)) + pad * 2, bh = lines.length * lh + pad * 1.4;
      const bottom = portrait ? H * .745 : H * .93, top = bottom - bh, bx = (W - bw) / 2;
      c.globalAlpha = st.caption.alpha * fade;
      c.shadowColor = 'transparent';
      roundRect(c, bx, top, bw, bh, 22 * u); c.fillStyle = 'rgba(4,12,14,.62)'; c.fill();
      c.strokeStyle = 'rgba(255,255,255,.14)'; c.lineWidth = 1.5 * u; c.stroke();
      c.shadowColor = 'rgba(0,0,0,.5)'; c.shadowBlur = 6 * u; c.fillStyle = '#ffffff';
      lines.forEach((line, i) => c.fillText(line, W / 2, top + pad * .7 + lh * (i + .78)));
    }
    c.restore();
  }

  function draw(t) {
    if (lost || gl.isContextLost()) throw Error('MAP_FRAME_ENCODE: WebGL bị mất kết nối giữa chừng (thường do card đồ họa quá tải).');
    const st = plan.stateAt(tl, t);
    gl.uniform2f(loc.uRes, tl.W, tl.H);
    gl.uniform1f(loc.uT, t); gl.uniform1f(loc.uW0, st.w0); gl.uniform1f(loc.uW1, st.w1);
    gl.uniform1f(loc.uS0, st.s0); gl.uniform1f(loc.uS1, st.s1);
    gl.uniform1f(loc.uRot, st.rot); gl.uniform1f(loc.uFade, st.fade);
    gl.uniform2f(loc.uDrift, st.driftX, st.driftY);
    gl.uniform1i(loc.uK0, st.k0); gl.uniform1i(loc.uK1, st.k1);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    ctx.drawImage(glc, 0, 0, tl.W, tl.H);
    overlay(st);
    return st;
  }

  const toJpeg = (quality, index) => new Promise((resolve, reject) => {
    const fail = e => reject(Error('MAP_FRAME_ENCODE: Không mã hóa được khung hình' + (Number.isInteger(index) ? ' số ' + (index + 1) : '') + '. ' + (e?.message || e || '')));
    out.toBlob(blob => {
      if (!blob || blob.type !== 'image/jpeg') { fail('Chromium không trả ảnh JPEG.'); return; }
      blob.arrayBuffer().then(b => { const bytes = new Uint8Array(b); if (isJpeg(bytes)) resolve(bytes); else fail('Ảnh JPEG không hợp lệ.'); }, fail);
    }, 'image/jpeg', quality);
  });

  window.ZoomRender = {
    async init({ timeline, options }) {
      tl = timeline || plan.compile(options || {});
      out = document.getElementById('c'); out.width = tl.W; out.height = tl.H;
      ctx = out.getContext('2d', { alpha: false });
      setupGl(tl.W, tl.H);
      await Promise.all(['500 40px ZoomInter', '700 40px ZoomInter'].map(f => document.fonts.load(f, 'Ắ Ế Ợ µ₂').catch(() => null)));
      return { frames: Math.ceil(tl.total * tl.fps) };
    },
    draw,
    async frame(t, quality = .92) { draw(t); return toJpeg(quality, Math.round(t * tl.fps)); },
    framesOf(N, worker = 0, workers = 1, chunk = 24, from = 0) {
      const list = [], c0 = Math.max(0, Math.floor(from / chunk));
      for (let c = worker + (c0 > worker ? Math.ceil((c0 - worker) / workers) * workers : 0); c * chunk < N; c += workers) for (let i = Math.max(c * chunk, from); i < Math.min(N, (c + 1) * chunk); i++) list.push(i);
      return list;
    },
    async run({ fps = tl.fps, quality = .92, worker = 0, workers = 1, chunk = 24, from = 0 } = {}) {
      const bridge = window.zoomBridge, N = Math.ceil(tl.total * fps), res = [];
      const list = this.framesOf(N, worker, workers, chunk, from);
      let inflight = null;
      for (let k = 0; k < list.length; k++) {
        const i = list[k];
        draw(i / fps);
        const buf = await toJpeg(quality, i);
        if (inflight) {
          const r = await inflight;
          if (r?.error) throw r.error;
          if (r?.stop) return { frames: k, stopped: true };
        }
        if (bridge) inflight = Promise.resolve(bridge.frame(i, buf)).catch(error => ({ error }));
        else res.push(buf);
      }
      if (inflight) { const r = await inflight; if (r?.error) throw r.error; if (r?.stop) return { frames: list.length, stopped: true }; }
      return bridge ? { frames: list.length, stopped: false } : { frames: list.length, stopped: false, buffers: res };
    }
  };
  window.__zoomRenderReady = true;
})();
