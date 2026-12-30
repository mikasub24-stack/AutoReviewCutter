// Flow (Chrome/Edge mở bình thường): proxy đi vào cờ --proxy-server; proxy có mật khẩu bị từ chối thay vì đi thẳng.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { startFlowBrowser } = require('../src/flow-browser.cjs');

test('Flow browser gets the proxy flag and refuses a proxy it cannot use', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'flowpx-')), out = path.join(dir, 'args.txt'), exe = path.join(dir, 'fake-chrome');
  fs.writeFileSync(exe, `#!/bin/sh\nprintf '%s\\n' "$@" > '${out}'\nexit 3\n`, { mode: 0o755 });
  await assert.rejects(startFlowBrowser({ executablePath: exe, profileDir: path.join(dir, 'p'), proxy: { server: 'socks5://192.0.2.4:1080' } }), /Không mở được/);
  const args = fs.readFileSync(out, 'utf8').split('\n');
  assert.ok(args.includes('--proxy-server=socks5://192.0.2.4:1080'));
  assert.ok(args.includes('--proxy-bypass-list=<-loopback>'));
  fs.rmSync(out);
  await assert.rejects(startFlowBrowser({ executablePath: exe, profileDir: path.join(dir, 'p') }), /Không mở được/);
  assert.ok(!fs.readFileSync(out, 'utf8').includes('--proxy-server'));
  await assert.rejects(startFlowBrowser({ executablePath: exe, profileDir: path.join(dir, 'p'), proxy: { server: 'http://h:1', username: 'u', password: 'p' } }), /mật khẩu/);
  await assert.rejects(startFlowBrowser({ executablePath: exe, profileDir: path.join(dir, 'p'), proxy: { server: 'http://h:1 --x' } }), /không hợp lệ/);
});
