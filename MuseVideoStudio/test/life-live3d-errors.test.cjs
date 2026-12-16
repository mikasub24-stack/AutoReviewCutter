const test = require('node:test');
const assert = require('node:assert/strict');
const { tailLines } = require('../src/life-blender.cjs');
const { builtLines } = require('../src/life-service.cjs');

// Đúng đoạn Tâm gặp ở truyện Plei Me 55 cảnh: cảnh báo kỹ thuật lẫn trước câu lỗi thật
const PLEI_ME_TAIL = [
  "(electron) 'console-message' arguments are deprecated and will be removed. Please use Event<WebContentsConsoleMessageEventParams> object instead.",
  '[page] RGBELoader has been deprecated. Please use HDRLoader instead.',
  "Live3D lỗi: Cannot read properties of undefined (reading '0')",
].join('\n');

test('báo lỗi Live3D chỉ còn câu lỗi, không còn cảnh báo Electron hay three.js', () => {
  const msg = tailLines(PLEI_ME_TAIL, true, 7);
  assert.equal(msg, "Live3D lỗi: Cannot read properties of undefined (reading '0')");
  assert.doesNotMatch(msg, /deprecated|\[page\]|\(electron\)/);
});

test('không có dòng nào của Live3D thì vẫn giữ dòng lỗi khác, bỏ cảnh báo', () => {
  const msg = tailLines('[page] RGBELoader has been deprecated.\nError: spawn EACCES', true, 7);
  assert.equal(msg, 'Error: spawn EACCES');
});

test('chỉ có cảnh báo thì vẫn trả về chúng chứ không để trống', () => {
  assert.match(tailLines('(electron) x is deprecated', true, 3), /deprecated/);
  assert.equal(tailLines('', true, 3), '');
});

test('cảnh vẽ giản lược sau lỗi hiện thành dòng cảnh báo có số cảnh', () => {
  const lines = builtLines({ 41: [{ kind: 'built', what: 'scene', made: 'fallback', err: "Cannot read properties of undefined (reading '0') (battle.js:251)", mode: 1 }] });
  assert.equal(lines.length, 1);
  assert.match(lines[0], /^Cảnh 42: gặp lỗi khi vẽ/);
  assert.match(lines[0], /không có trận đánh nền/);
  assert.match(lines[0], /thay gần đúng/);
});

test('dòng nhật ký Chromium không lọt vào câu báo lỗi', () => {
  const t = '[2157:1216/071355.004874:ERROR:dbus/bus.cc:406] Failed to connect to the bus\n[88:1216/071355.1:ERROR:gpu_init.cc:9] Passthrough is not supported\nLive3D lỗi: hết bộ nhớ';
  assert.equal(tailLines(t, true, 7), 'Live3D lỗi: hết bộ nhớ');
});
