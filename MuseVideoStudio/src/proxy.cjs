'use strict';
// Proxy cho các tab trình duyệt Muse (tab tích hợp và Chrome / Edge ngoài).
// - Danh sách proxy miễn phí công khai theo quốc gia, thử từng cái qua kết nối thật
//   (HTTP CONNECT / SOCKS5), TLS kiểm tra chứng chỉ bình thường, đọc quốc gia thật
//   mà máy chủ nhìn thấy, và thử mở muse.ai.
// - Không bao giờ bỏ qua lỗi chứng chỉ.
const net = require('node:net');
const tls = require('node:tls');

// Các nước có nhiều proxy miễn phí trong danh sách công khai (kiểm tra 29/12/2026).
const COUNTRIES = { US: 'Mỹ', DE: 'Đức', GB: 'Anh', FR: 'Pháp', NL: 'Hà Lan', CA: 'Canada', JP: 'Nhật Bản', KR: 'Hàn Quốc', SG: 'Singapore', HK: 'Hồng Kông', TW: 'Đài Loan', VN: 'Việt Nam', TH: 'Thái Lan', ID: 'Indonesia', MY: 'Malaysia', PH: 'Philippines', IN: 'Ấn Độ', AU: 'Úc', BR: 'Brazil', MX: 'Mexico', ES: 'Tây Ban Nha', IT: 'Ý', PL: 'Ba Lan', SE: 'Thụy Điển', FI: 'Phần Lan', CH: 'Thụy Sĩ', AT: 'Áo', UA: 'Ukraina', TR: 'Thổ Nhĩ Kỳ', AE: 'UAE', ZA: 'Nam Phi', AR: 'Argentina', CL: 'Chile', CO: 'Colombia', RU: 'Nga' };
const SCHEMES = ['http', 'socks5'];
const BLACKHOLE = 'http://127.0.0.1:9';   // proxy bật mà chưa có cái chạy được: chặn hẳn, không đi thẳng

function listSources(country) {
  const cc = String(country).toUpperCase(), lc = cc.toLowerCase();
  return [
    `https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/countries/${cc}/data.txt`,
    `https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/countries/${cc}/data.txt`,
    `https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies&country=${lc}&protocol=http,socks5&proxy_format=protocolipport&format=text&timeout=6000`,
  ];
}

function cleanHost(host) {
  const h = String(host || '').trim().replace(/^\[|\]$/g, '');
  if (!h || h.length > 253 || /[\s/@?#]/.test(h)) return '';
  return h;
}

/** host:port · host:port:user:pass · user:pass@host:port · http:// / socks5:// … */
function parseProxy(text) {
  let s = String(text || '').trim();
  if (!s) throw Error('Chưa nhập proxy.');
  let scheme = 'http';
  const m = /^([a-z0-9]+):\/\//i.exec(s);
  if (m) {
    scheme = m[1].toLowerCase();
    if (scheme === 'https') scheme = 'http';
    if (scheme === 'socks' || scheme === 'socks5h') scheme = 'socks5';
    s = s.slice(m[0].length).replace(/\/+$/, '');
  }
  if (!SCHEMES.includes(scheme)) throw Error('Chỉ dùng được proxy HTTP hoặc SOCKS5.');
  let username = '', password = '', host, port;
  const at = s.lastIndexOf('@');
  if (at >= 0) {
    const cred = s.slice(0, at), i = cred.indexOf(':');
    username = i >= 0 ? cred.slice(0, i) : cred; password = i >= 0 ? cred.slice(i + 1) : '';
    s = s.slice(at + 1);
  }
  const v6 = /^\[([^\]]+)\]:(\d+)(?::(.*))?$/.exec(s);
  if (v6) { host = v6[1]; port = v6[2]; if (v6[3] != null && !username) { const j = v6[3].indexOf(':'); username = j >= 0 ? v6[3].slice(0, j) : v6[3]; password = j >= 0 ? v6[3].slice(j + 1) : ''; } }
  else {
    const parts = s.split(':');
    if (parts.length === 2) [host, port] = parts;
    else if (parts.length >= 4 && !username) { host = parts[0]; port = parts[1]; username = parts[2]; password = parts.slice(3).join(':'); }
    else throw Error('Proxy phải có dạng host:port hoặc host:port:user:pass.');
  }
  host = cleanHost(host); port = Number(port);
  if (!host) throw Error('Địa chỉ proxy không hợp lệ.');
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw Error('Cổng proxy không hợp lệ.');
  try { username = decodeURIComponent(username); password = decodeURIComponent(password); } catch {}
  if (scheme === 'socks5' && username) throw Error('Trình duyệt không hỗ trợ SOCKS5 có mật khẩu. Dùng proxy HTTP có mật khẩu, hoặc SOCKS5 không mật khẩu.');
  return { scheme, host, port, username, password };
}

function proxyKey(p) { return p ? `${p.scheme}://${p.host.includes(':') ? `[${p.host}]` : p.host}:${p.port}` : ''; }
function proxyLabel(p) { return p ? `${proxyKey(p)}${p.username ? ' (có mật khẩu)' : ''}` : ''; }
/** Electron session.setProxy rules: one proxy for every URL scheme. */
function electronRules(p) { return proxyKey(p); }
/** Playwright launchPersistentContext({proxy}). */
function playwrightProxy(p) { return p ? { server: proxyKey(p), ...(p.username ? { username: p.username, password: p.password } : {}) } : undefined; }

function parseList(text) {
  const out = [], seen = new Set();
  for (const line of String(text || '').split(/\r?\n/)) {
    const t = line.trim(); if (!t || t.startsWith('#')) continue;
    if (/^socks4/i.test(t) || /^https:\/\//i.test(t)) continue;   // SOCKS4 lộ DNS, HTTPS-proxy không hỗ trợ
    try {
      const p = parseProxy(/^[a-z0-9]+:\/\//i.test(t) ? t : `http://${t}`);
      if (p.username) continue;
      const k = proxyKey(p); if (seen.has(k)) continue; seen.add(k); out.push(p);
    } catch {}
  }
  return out;
}

async function fetchCandidates(country, { fetchImpl = globalThis.fetch, timeoutMs = 15000, sources = listSources(country) } = {}) {
  const all = [], seen = new Set(); let lastError;
  await Promise.all(sources.map(async url => {
    const ac = new AbortController(), t = setTimeout(() => ac.abort(), timeoutMs);
    try {
      const r = await fetchImpl(url, { signal: ac.signal, redirect: 'follow' });
      if (!r.ok) throw Error(`HTTP ${r.status}`);
      for (const p of parseList(await r.text())) { const k = proxyKey(p); if (!seen.has(k)) { seen.add(k); all.push(p); } }
    } catch (e) { lastError = e; } finally { clearTimeout(t); }
  }));
  if (!all.length) throw Error('Không tải được danh sách proxy miễn phí. Kiểm tra mạng rồi thử lại.' + (lastError ? ` (${lastError.message})` : ''));
  // Ưu tiên HTTP (đăng nhập ổn định hơn), rồi SOCKS5; trộn để không dồn vào một nguồn.
  for (let i = all.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [all[i], all[j]] = [all[j], all[i]]; }
  return all.sort((a, b) => (a.scheme === 'http' ? 0 : 1) - (b.scheme === 'http' ? 0 : 1));
}

function readUntil(socket, done, timeoutMs) {
  return new Promise((resolve, reject) => {
    let buf = Buffer.alloc(0);
    const t = setTimeout(() => finish(Error('Proxy không trả lời')), timeoutMs);
    function finish(err, value) { clearTimeout(t); socket.removeListener('data', onData); socket.removeListener('error', onErr); socket.removeListener('close', onClose); err ? reject(err) : resolve(value); }
    function onData(d) { buf = Buffer.concat([buf, d]); const r = done(buf); if (r) finish(null, r); else if (buf.length > 65536) finish(Error('Proxy trả lời lạ')); }
    function onErr(e) { finish(e); }
    function onClose() { finish(Error('Proxy đóng kết nối')); }
    socket.on('data', onData); socket.on('error', onErr); socket.on('close', onClose);
  });
}

/** Raw TCP tunnel through the proxy to host:port. */
async function openTunnel(p, host, port, { timeoutMs = 8000, connect = net.connect } = {}) {
  const socket = connect({ host: p.host, port: p.port });
  socket.setNoDelay(true);
  try {
    await new Promise((resolve, reject) => {
      const t = setTimeout(() => reject(Error('Hết thời gian kết nối proxy')), timeoutMs);
      socket.once('connect', () => { clearTimeout(t); resolve(); });
      socket.once('error', e => { clearTimeout(t); reject(e); });
    });
    if (p.scheme === 'http') {
      const auth = p.username ? `Proxy-Authorization: Basic ${Buffer.from(`${p.username}:${p.password}`).toString('base64')}\r\n` : '';
      socket.write(`CONNECT ${host}:${port} HTTP/1.1\r\nHost: ${host}:${port}\r\n${auth}\r\n`);
      const head = await readUntil(socket, b => { const i = b.indexOf('\r\n\r\n'); return i >= 0 ? b.subarray(0, i).toString('latin1') : null; }, timeoutMs);
      const code = Number(/^HTTP\/1\.[01] (\d{3})/.exec(head)?.[1]);
      if (code === 407) throw Error('Proxy cần mật khẩu, hoặc mật khẩu sai');
      if (code !== 200) throw Error(`Proxy từ chối (${code || 'trả lời lạ'})`);
    } else {
      socket.write(Buffer.from([5, 1, 0]));
      const hello = await readUntil(socket, b => (b.length >= 2 ? b : null), timeoutMs);
      if (hello[0] !== 5 || hello[1] !== 0) throw Error('SOCKS5 từ chối');
      const name = Buffer.from(host);
      socket.write(Buffer.concat([Buffer.from([5, 1, 0, 3, name.length]), name, Buffer.from([port >> 8, port & 255])]));
      const rep = await readUntil(socket, b => {
        if (b.length < 5) return null;
        const len = b[3] === 1 ? 10 : b[3] === 4 ? 22 : b[3] === 3 ? 7 + b[4] : 0;
        return len && b.length >= len ? b : null;
      }, timeoutMs);
      if (rep[1] !== 0) throw Error(`SOCKS5 từ chối (${rep[1]})`);
    }
    return socket;
  } catch (e) { socket.destroy(); throw e; }
}

/** One HTTPS GET through the proxy. Certificates are verified normally. */
async function httpsGet(p, { host, port = 443, path = '/', timeoutMs = 8000, ca, connect }) {
  const raw = await openTunnel(p, host, port, { timeoutMs, connect });
  const sock = tls.connect({ socket: raw, servername: host, ALPNProtocols: ['http/1.1'], ...(ca ? { ca } : {}) });
  try {
    await new Promise((resolve, reject) => {
      const t = setTimeout(() => reject(Error('Hết thời gian TLS')), timeoutMs);
      sock.once('secureConnect', () => { clearTimeout(t); resolve(); });
      sock.once('error', e => { clearTimeout(t); reject(e); });
    });
    sock.write(`GET ${path} HTTP/1.1\r\nHost: ${host}\r\nUser-Agent: Mozilla/5.0\r\nAccept: */*\r\nConnection: close\r\n\r\n`);
    const text = await new Promise((resolve, reject) => {
      let buf = Buffer.alloc(0);
      const t = setTimeout(() => reject(Error('Hết thời gian đọc')), timeoutMs);
      sock.on('data', d => { buf = Buffer.concat([buf, d]); if (buf.length > 65536) { clearTimeout(t); resolve(buf.toString('utf8')); sock.destroy(); } });
      sock.once('end', () => { clearTimeout(t); resolve(buf.toString('utf8')); });
      sock.once('close', () => { clearTimeout(t); resolve(buf.toString('utf8')); });
      sock.once('error', e => { clearTimeout(t); buf.length ? resolve(buf.toString('utf8')) : reject(e); });
    });
    const status = Number(/^HTTP\/1\.[01] (\d{3})/.exec(text)?.[1]);
    if (!status) throw Error('Trả lời không phải HTTP');
    const i = text.indexOf('\r\n\r\n');
    return { status, body: i >= 0 ? text.slice(i + 4) : '' };
  } finally { sock.destroy(); raw.destroy(); }
}

const TRACE = { host: 'www.cloudflare.com', path: '/cdn-cgi/trace' };
const MUSE = { host: 'muse.ai', path: '/' };

/** Kiểm tra một proxy: quốc gia thật (Cloudflare trace) và mở được muse.ai. */
async function probeProxy(p, { timeoutMs = 8000, trace = TRACE, muse = MUSE, connect, ca } = {}) {
  const t0 = Date.now();
  try {
    const tr = await httpsGet(p, { ...trace, timeoutMs, connect, ca });
    if (tr.status !== 200) throw Error(`Kiểm tra quốc gia lỗi ${tr.status}`);
    const country = /^loc=([A-Z]{2})$/m.exec(tr.body)?.[1] || '';
    const ip = /^ip=(.+)$/m.exec(tr.body)?.[1]?.trim() || '';
    if (!country) throw Error('Không đọc được quốc gia');
    const ms = Date.now() - t0;
    let museStatus = 0;
    if (muse) { const r = await httpsGet(p, { ...muse, timeoutMs, connect, ca }); museStatus = r.status; }
    return { ok: true, country, ip, ms, museStatus };
  } catch (e) {
    return { ok: false, error: e.code === 'CERT_HAS_EXPIRED' || /certificate|self.signed|unable to verify/i.test(e.message) ? 'Chứng chỉ không hợp lệ (proxy có thể chặn hoặc sửa nội dung)' : e.message };
  }
}

/** Tìm proxy miễn phí chạy được, đúng quốc gia, mở được muse.ai. Trả về danh sách tốt nhất trước. */
async function findProxies(country, { candidates, concurrency = 40, limit = 400, need = 4, timeoutMs = 8000, exclude = new Set(), probe = probeProxy, fetchImpl, onProgress, signal } = {}) {
  const cc = String(country).toUpperCase();
  const list = (candidates || await fetchCandidates(cc, { fetchImpl })).filter(p => !exclude.has(proxyKey(p))).slice(0, limit);
  const good = []; let next = 0, tried = 0;
  async function worker() {
    while (next < list.length && good.length < need && !signal?.aborted) {
      const p = list[next++];
      const r = await probe(p, { timeoutMs });
      tried++;
      if (r.ok && r.country === cc && r.museStatus && r.museStatus < 500) good.push({ ...p, country: r.country, ip: r.ip, ms: r.ms, museStatus: r.museStatus });
      onProgress?.({ tried, total: list.length, found: good.length });
    }
  }
  await Promise.all(Array.from({ length: Math.min(concurrency, list.length) }, worker));
  if (signal?.aborted) throw Error('Đã hủy tìm proxy.');
  return good.sort((a, b) => a.ms - b.ms);
}

module.exports = { COUNTRIES, BLACKHOLE, listSources, parseProxy, parseList, proxyKey, proxyLabel, electronRules, playwrightProxy, fetchCandidates, openTunnel, httpsGet, probeProxy, findProxies };
