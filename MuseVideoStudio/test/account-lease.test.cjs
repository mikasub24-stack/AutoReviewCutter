// Viết kịch bản (So sánh, Hoang dã) và phân tích / viết (Kể chuyện) dùng tài khoản Muse rảnh khi tài khoản 1 bận,
// thay vì đòi dừng hàng đợi rồi luôn dùng tài khoản 1.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { takenAccounts, pickAccount, preferredAccounts, acquireAccount, NONE_FREE } = require('../src/account-pick.cjs');
const { createPairWriter } = require('../src/pair-write.cjs');
const { createWildWriter } = require('../src/wild-write.cjs');
const { fakeMuse: pairFake } = require('./fixtures/pair-fake-muse.cjs');
const { fakeMuse: wildFake } = require('./fixtures/wild-fake-muse.cjs');

const open = list => i => list.includes(i);

test('chọn tài khoản: đang mở và rảnh → đã đăng nhập sẵn (tự mở thêm) → tài khoản 1 nếu rảnh', () => {
  // Hàng đợi còn việc: hai tài khoản song song đều bận; chưa có tài khoản nào khác đang mở nhưng tài khoản 3 đã đăng nhập sẵn.
  const jobs = [{ status: 'running', account: 1 }, { status: 'pending' }];
  const taken = takenAccounts({ queueActive: true, jobs, accountCount: 2 });
  assert.equal(pickAccount({ taken, isOpen: open([0, 1]) }), -1, 'chưa đăng nhập tài khoản nào khác thì báo bận');
  assert.equal(pickAccount({ taken, isOpen: open([0, 1]), canOpen: open([2]) }), 2, 'tài khoản 3 đã đăng nhập sẵn thì tự mở');
  assert.equal(pickAccount({ taken, isOpen: open([0, 1, 4]), canOpen: open([2]) }), 4, 'tài khoản đang mở và rảnh được ưu tiên hơn tài khoản phải mở thêm');
  // Không có hàng đợi: tài khoản 1 rảnh thì dùng như trước.
  assert.equal(pickAccount({ taken: takenAccounts({}), isOpen: open([]), canOpen: open([]) }), 0);
  assert.equal(pickAccount({ taken: takenAccounts({}), isOpen: open([]), canOpen: open([1]) }), 1, 'tài khoản đã đăng nhập sẵn được chọn trước tài khoản 1 chưa mở');
  // Tài khoản đang được thuê thì không thuê lần nữa, kể cả khi đã đăng nhập sẵn.
  assert.equal(pickAccount({ taken: takenAccounts({ leases: [0, 2] }), isOpen: open([0]), canOpen: open([2, 3]) }), 3);
});

test('acquireAccount: có leaseAccount thì thuê tài khoản rảnh; hết tài khoản rảnh thì báo rõ; không có thì giữ cách cũ', async () => {
  const lease = { index: 2, release() {} };
  assert.equal(await acquireAccount({ leaseAccount: o => (o === 'pair' ? lease : null), owner: 'pair' }), lease);
  await assert.rejects(acquireAccount({ leaseAccount: () => null, owner: 'pair' }), e => e.message === NONE_FREE && /Mọi tài khoản Muse đang mở đều bận/.test(e.message));
  let allowed = 0;
  await assert.rejects(acquireAccount({ leaseAccount: () => lease, ensureAllowed: async () => { allowed++; throw Error('Cần gói Năm'); }, owner: 'pair' }), /Cần gói Năm/);
  assert.equal(allowed, 1);
  // Không có leaseAccount (cách cũ): bận thì từ chối, rảnh thì dùng tài khoản 1 (null).
  await assert.rejects(acquireAccount({ isBusy: () => true, busyMessage: 'Dừng hàng đợi …' }), /Dừng hàng đợi/);
  assert.equal(await acquireAccount({ isBusy: () => false }), null);
});

const leaseOf = index => { const log = { released: 0, owners: [] }; return { log, lease: owner => { log.owners.push(owner); return { index, release() { log.released++; } }; } }; };

test('viết kịch bản So sánh song song: tài khoản 1 bận thì viết bằng tài khoản được thuê, rồi trả tài khoản', async () => {
  const { log, lease } = leaseOf(1), seen = [];
  let w;
  w = createPairWriter({ ask: pairFake({ total: 7 }).ask, delay: async () => {}, leaseAccount: lease, isBusy: () => true, notify: () => seen.push(w.status().progress) });
  const result = await w.write({ options: { topic: 'Spending vs saving', minutes: 1 } });
  assert.equal(result.script.beats.length, 7);
  assert.deepEqual(log.owners, ['pair']);
  assert.equal(log.released, 1, 'trả tài khoản sau khi viết xong');
  assert.ok(seen.includes('Đang mở Muse (tài khoản 2)…'), 'báo đang dùng tài khoản 2');
  // Hết tài khoản rảnh: báo rõ, không gọi Muse; lần sau vẫn viết được.
  let asked = 0;
  const none = createPairWriter({ ask: async () => { asked++; return ''; }, delay: async () => {}, leaseAccount: () => null, isBusy: () => true });
  await assert.rejects(none.write({ options: { topic: 'x', minutes: 1 } }), /Mọi tài khoản Muse đang mở đều bận/);
  assert.equal(asked, 0);
  assert.equal(none.status().busy, false);
  // Viết lỗi giữa chừng vẫn trả tài khoản.
  const bad = leaseOf(2);
  const failing = createPairWriter({ ask: async () => { throw Error('Muse hỏng'); }, delay: async () => {}, leaseAccount: bad.lease });
  await assert.rejects(failing.write({ options: { topic: 'x', minutes: 1 } }), /Muse hỏng/);
  assert.equal(bad.log.released, 1, 'lỗi giữa chừng vẫn trả tài khoản');
});

test('viết kịch bản Động vật hoang dã: cũng dùng tài khoản được thuê và trả lại', async () => {
  const { log, lease } = leaseOf(3), seen = [];
  let w;
  w = createWildWriter({ ask: wildFake({}).ask, delay: async () => {}, leaseAccount: lease, isBusy: () => true, notify: () => seen.push(w.status().progress) });
  const result = await w.write({ options: { topic: 'Cầy mangut', minutes: 5 } });
  assert.ok(result.scenes.length > 0);
  assert.deepEqual(log.owners, ['wild']);
  assert.equal(log.released, 1);
  assert.ok(seen.includes('Đang mở Muse (tài khoản 4)…'));
});

test('main.cjs: mọi trình viết / phân tích đều nhận leaseAccount, tài khoản 1 không còn bị coi là bận vì việc ở tài khoản khác', () => {
  const main = fs.readFileSync(path.join(__dirname, '../src/main.cjs'), 'utf8');
  for (const name of ['createStoryAnalyzer', 'createWildWriter', 'createPairWriter', 'createMapWriter']) {
    assert.match(main, new RegExp(name + '\\(\\{[^}]*leaseAccount:owner=>leaseMuseAccount\\(owner\\)'), name);
  }
  assert.doesNotMatch(main, /accountOneBusy: Boolean\(storyAnalyzer/, 'không đánh dấu tài khoản 1 bận theo trình viết nữa');
  assert.match(main, /canOpen: hasSavedLogin/);
  for (const f of ['pair-write', 'wild-write', 'story-analyze']) {
    const src = fs.readFileSync(path.join(__dirname, `../src/${f}.cjs`), 'utf8');
    assert.doesNotMatch(src, /openMuse\(0\)/, f + ' không còn mở cứng tài khoản 1');
    assert.match(src, /lease\.release\(\)/, f + ' trả tài khoản');
  }
});

test('chọn tài khoản: tài khoản hỏng / đang nghỉ bị bỏ qua, kể cả tài khoản 1', () => {
  const none = new Set(), bad0 = new Set([0]);
  assert.equal(pickAccount({ taken: none, isOpen: open([0, 1]), unusable: bad0 }), 1, 'TK1 hỏng thì dùng TK2 đang mở');
  assert.equal(pickAccount({ taken: none, isOpen: open([]), canOpen: open([2]), unusable: bad0 }), 2, 'không có tài khoản nào đang mở thì mở tài khoản đã đăng nhập sẵn');
  assert.equal(pickAccount({ taken: none, isOpen: open([]), canOpen: open([]), unusable: bad0 }), -1, 'chỉ còn TK1 hỏng thì báo không có tài khoản, không cố dùng TK1');
  assert.equal(pickAccount({ taken: none, isOpen: open([0]), unusable: new Set() }), 0, 'bình thường vẫn dùng TK1');
});

// Lỗi thật (Wewak): cửa sổ Muse tài khoản 1 mở sẵn nhưng chưa đăng nhập vẫn được chọn trước tài khoản đã đăng nhập.
test('tài khoản từng vào được chat (prefer) được chọn trước cửa sổ chỉ «đang mở»; bận / bị bỏ qua thì không chọn', () => {
  const open = list => i => list.includes(i);
  const taken = new Set();
  assert.equal(pickAccount({ taken, isOpen: open([0, 1, 2]) }), 0, 'không có thông tin tốt thì như cũ');
  assert.equal(pickAccount({ taken, isOpen: open([0, 1, 2]), prefer: [2] }), 2);
  assert.equal(pickAccount({ taken, isOpen: open([0, 1, 2]), prefer: [1, 2] }), 1, 'phần tử đầu của prefer thử trước');
  assert.equal(pickAccount({ taken: new Set([2]), isOpen: open([0, 1, 2]), prefer: [2] }), 0, 'tài khoản tốt đang bận thì dùng tài khoản khác');
  assert.equal(pickAccount({ taken, isOpen: open([0, 1, 2]), prefer: [2], unusable: new Set([2]) }), 0, 'tài khoản bị bỏ qua thì không ưu tiên');
  assert.equal(pickAccount({ taken, isOpen: open([0]), prefer: [3] }), 3, 'tài khoản tốt đang đóng vẫn được chọn (app tự mở), không mở thẳng tài khoản 1 chưa đăng nhập');
  assert.equal(pickAccount({ taken, isOpen: open([0]), prefer: [12], max: 10 }), 0, 'chỉ số ngoài phạm vi thì bỏ qua');
});

test('thứ tự ưu tiên: vừa dùng được → đã lưu → (lần đầu) việc đã hoàn tất trong hàng đợi, không mở thẳng TK1', () => {
  const job = (account, status, finishedAt) => ({ account, status, finishedAt });
  const jobs = [job(1, 'failed', '2026-12-21T01:00:00Z'), job(3, 'completed', '2026-12-20T09:00:00Z'), job(2, 'completed', '2026-12-21T08:00:00Z'), job(0, 'completed', '2026-12-21T09:00:00Z'), job(4, 'pending', null), job(2, 'completed', '2026-12-19T09:00:00Z')];
  assert.deepEqual(preferredAccounts({ jobs }), [1, 2], 'lần đầu: lấy từ việc hoàn tất, mới xong trước, bỏ việc lỗi / chưa xong / chưa gán tài khoản');
  assert.deepEqual(preferredAccounts({ jobs, saved: [] }), [], 'đã có danh sách lưu (rỗng) thì không quay lại lịch sử');
  assert.deepEqual(preferredAccounts({ jobs, saved: [4, 2] }), [4, 2]);
  assert.deepEqual(preferredAccounts({ good: [1, 3], saved: [3, 2], jobs }), [3, 1, 2], 'lần này mới nhất (cuối good) trước, rồi danh sách lưu');
  assert.deepEqual(preferredAccounts({ saved: [11, -1, 'x', 1.5, 2], max: 10 }), [2], 'chỉ số lạ bị bỏ');
  assert.deepEqual(preferredAccounts(), []);
  assert.equal(pickAccount({ taken: new Set(), isOpen: i => i === 0, prefer: preferredAccounts({ jobs }) }), 1, 'TK1 đang mở nhưng chưa từng chạy được: tài khoản có lịch sử được chọn trước');
});

test('ưu tiên tài khoản đang mở hơn tài khoản từng dùng được nhưng đang đóng; tài khoản người dùng tự mở đứng đầu', () => {
  const { orderAccounts } = require('../src/account-pick.cjs');
  const pick = (user, preferred, list) => pickAccount({ taken: new Set(), isOpen: open(list), prefer: orderAccounts({ user, preferred, isOpen: open(list) }) });
  assert.equal(pick(null, [6], [1]), 1, 'TK7 đang đóng, TK2 đang mở thì dùng TK2');
  assert.equal(pick(1, [6], [1, 6]), 1, 'người dùng vừa mở TK2');
  assert.equal(pick(null, [6], []), 6, 'không cửa sổ nào mở thì như cũ');
});
