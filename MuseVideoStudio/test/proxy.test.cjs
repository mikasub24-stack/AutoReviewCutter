// Proxy tab Muse: phân tích proxy, đi qua HTTP CONNECT / SOCKS5 thật trên máy,
// TLS kiểm tra chứng chỉ (không bao giờ bỏ qua), đọc nước thật, lọc đúng nước.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const net = require('node:net');
const tls = require('node:tls');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const px = require('../src/proxy.cjs');

function cert() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'pxc-'));
  execFileSync('openssl', ['req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', '/CN=trace.test',
    '-addext', 'subjectAltName=DNS:trace.test,DNS:muse.test', '-keyout', path.join(dir, 'k.pem'), '-out', path.join(dir, 'c.pem')], { stdio: 'ignore' });
  return { key: fs.readFileSync(path.join(dir, 'k.pem')), cert: fs.readFileSync(path.join(dir, 'c.pem')) };
}
const { key, cert: crt } = cert();

// Một máy chủ HTTPS giả cho cả trace và muse; trả loc theo cổng proxy đã đi qua.
function origin(loc) {
  const srv = tls.createServer({ key, cert: crt }, s => {
    let b = '';
    s.on('data', d => {
      b += d; if (!b.includes('\r\n\r\n')) return;
      const body = b.startsWith('GET /cdn-cgi/trace') ? `fl=1\nip=198.51.100.7\nloc=${loc}\n` : '<html>muse</html>';
      s.end(`HTTP/1.1 200 OK\r\nContent-Length: ${Buffer.byteLength(body)}\r\nConnection: close\r\n\r\n${body}`);
    });
  });
  return new Promise(r => srv.listen(0, '127.0.0.1', () => r(srv)));
}
// HTTP CONNECT proxy; mọi đích được nối tới `to` (máy chủ giả).
function httpProxy(to, { auth } = {}) {
  const srv = net.createServer(c => {
    let b = Buffer.alloc(0);
    c.on('data', function first(d) {
      b = Buffer.concat([b, d]); const i = b.indexOf('\r\n\r\n'); if (i < 0) return;
      c.removeListener('data', first);
      const head = b.subarray(0, i).toString();
      if (auth && !head.includes(`Proxy-Authorization: Basic ${Buffer.from(auth).toString('base64')}`)) { c.end('HTTP/1.1 407 Auth\r\n\r\n'); return; }
      const up = net.connect(to.address().port, '127.0.0.1', () => { c.write('HTTP/1.1 200 Connection established\r\n\r\n'); c.pipe(up); up.pipe(c); });
      up.on('error', () => c.destroy());
    });
    c.on('error', () => {});
  });
  return new Promise(r => srv.listen(0, '127.0.0.1', () => r(srv)));
}
function socks5(to) {
  const srv = net.createServer(c => {
    let stage = 0;
    c.on('data', function h(d) {
      if (stage === 0) { assert.equal(d[0], 5); c.write(Buffer.from([5, 0])); stage = 1; return; }
      c.removeListener('data', h);
      assert.equal(d[3], 3);   // tên miền, không phân giải DNS ở máy
      const up = net.connect(to.address().port, '127.0.0.1', () => { c.write(Buffer.from([5, 0, 0, 1, 127, 0, 0, 1, 0, 0])); c.pipe(up); up.pipe(c); });
    });
    c.on('error', () => {});
  });
  return new Promise(r => srv.listen(0, '127.0.0.1', () => r(srv)));
}
const checks = { trace: { host: 'trace.test', path: '/cdn-cgi/trace' }, muse: { host: 'muse.test', path: '/' } };

test('parseProxy reads the usual forms and refuses what browsers cannot use', () => {
  assert.deepEqual(px.parseProxy('1.2.3.4:8080'), { scheme: 'http', host: '1.2.3.4', port: 8080, username: '', password: '' });
  assert.deepEqual(px.parseProxy('p.example:3128:me:se:cret'), { scheme: 'http', host: 'p.example', port: 3128, username: 'me', password: 'se:cret' });
  assert.deepEqual(px.parseProxy('http://me:pw@p.example:80'), { scheme: 'http', host: 'p.example', port: 80, username: 'me', password: 'pw' });
  assert.equal(px.parseProxy('socks5://5.6.7.8:1080').scheme, 'socks5');
  assert.throws(() => px.parseProxy('socks5://u:p@5.6.7.8:1080'), /SOCKS5 có mật khẩu/);
  assert.throws(() => px.parseProxy('ftp://1.2.3.4:21'), /HTTP hoặc SOCKS5/);
  assert.throws(() => px.parseProxy('1.2.3.4:99999'), /Cổng/);
  assert.throws(() => px.parseProxy(''), /Chưa nhập/);
  assert.equal(px.electronRules(px.parseProxy('1.2.3.4:8080')), 'http://1.2.3.4:8080');
  assert.deepEqual(px.playwrightProxy(px.parseProxy('h.x:1:u:p')), { server: 'http://h.x:1', username: 'u', password: 'p' });
  assert.deepEqual(px.parseList('socks4://1.1.1.1:1\nhttp://2.2.2.2:80\n3.3.3.3:81\nsocks5://4.4.4.4:1080\nhttp://2.2.2.2:80\n').map(px.proxyKey), ['http://2.2.2.2:80', 'http://3.3.3.3:81', 'socks5://4.4.4.4:1080']);
  assert.ok(Object.keys(px.COUNTRIES).length >= 30 && px.COUNTRIES.US === 'Mỹ' && px.COUNTRIES.DE === 'Đức');
});

test('probe goes through HTTP CONNECT and SOCKS5, reads the country, and verifies certificates', async () => {
  const o = await origin('US'), hp = await httpProxy(o), sp = await socks5(o), ap = await httpProxy(o, { auth: 'u:p' });
  try {
    const r1 = await px.probeProxy({ scheme: 'http', host: '127.0.0.1', port: hp.address().port }, { ...checks, ca: crt, timeoutMs: 3000 });
    assert.equal(r1.ok, true, r1.error); assert.equal(r1.country, 'US'); assert.equal(r1.ip, '198.51.100.7'); assert.equal(r1.museStatus, 200);
    const r2 = await px.probeProxy({ scheme: 'socks5', host: '127.0.0.1', port: sp.address().port }, { ...checks, ca: crt, timeoutMs: 3000 });
    assert.equal(r2.ok, true, r2.error); assert.equal(r2.country, 'US');
    // Chứng chỉ không tin cậy (không đưa CA) thì hỏng, không bỏ qua.
    const r3 = await px.probeProxy({ scheme: 'http', host: '127.0.0.1', port: hp.address().port }, { ...checks, timeoutMs: 3000 });
    assert.equal(r3.ok, false); assert.match(r3.error, /Chứng chỉ/);
    const r4 = await px.probeProxy({ scheme: 'http', host: '127.0.0.1', port: ap.address().port }, { ...checks, ca: crt, timeoutMs: 3000 });
    assert.equal(r4.ok, false); assert.match(r4.error, /mật khẩu/);
    const r5 = await px.probeProxy({ scheme: 'http', host: '127.0.0.1', port: ap.address().port, username: 'u', password: 'p' }, { ...checks, ca: crt, timeoutMs: 3000 });
    assert.equal(r5.ok, true, r5.error);
    const dead = net.createServer(); await new Promise(r => dead.listen(0, '127.0.0.1', r)); const port = dead.address().port; dead.close();
    const r6 = await px.probeProxy({ scheme: 'http', host: '127.0.0.1', port }, { ...checks, ca: crt, timeoutMs: 2000 });
    assert.equal(r6.ok, false);
  } finally { for (const s of [o, hp, sp, ap]) s.close(); }
});

test('findProxies keeps only working proxies in the chosen country, fastest first', async () => {
  const us = await origin('US'), de = await origin('DE');
  const a = await httpProxy(us), b = await httpProxy(de), c = await socks5(us);
  try {
    const cands = [{ scheme: 'http', host: '127.0.0.1', port: 1 }, ...[a, b].map(s => ({ scheme: 'http', host: '127.0.0.1', port: s.address().port })), { scheme: 'socks5', host: '127.0.0.1', port: c.address().port }];
    const probe = (p, o) => px.probeProxy(p, { ...o, ...checks, ca: crt, timeoutMs: 2000 });
    const got = await px.findProxies('US', { candidates: cands, probe, need: 5 });
    assert.deepEqual(got.map(p => p.port).sort(), [a.address().port, c.address().port].sort());
    assert.ok(got.every(p => p.country === 'US'));
    const de1 = await px.findProxies('de', { candidates: cands, probe });
    assert.deepEqual(de1.map(p => p.port), [b.address().port]);
    const none = await px.findProxies('US', { candidates: cands, probe, exclude: new Set(got.map(px.proxyKey)) });
    assert.deepEqual(none, []);
  } finally { for (const s of [us, de, a, b, c]) s.close(); }
});

test('fetchCandidates merges list sources and fails clearly when none load', async () => {
  const fake = async url => url.includes('a') ? { ok: true, text: async () => 'http://9.9.9.9:80\nsocks5://8.8.8.8:1080' } : { ok: false, status: 503 };
  const got = await px.fetchCandidates('US', { fetchImpl: fake, sources: ['https://a', 'https://b'] });
  assert.deepEqual(got.map(px.proxyKey), ['http://9.9.9.9:80', 'socks5://8.8.8.8:1080']);
  await assert.rejects(px.fetchCandidates('US', { fetchImpl: async () => ({ ok: false, status: 500 }), sources: ['https://b'] }), /danh sách proxy/);
});
