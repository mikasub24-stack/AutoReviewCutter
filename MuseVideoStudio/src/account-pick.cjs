// Chọn tài khoản Muse rảnh để viết kịch bản khi tài khoản khác đang bận.
// Hàng đợi còn việc chờ (hoặc có việc đang chạy mà chưa biết tài khoản) thì mọi tài khoản trong «Chạy song song» đều bận;
// hết việc chờ thì chỉ những tài khoản đang chạy việc mới bận. Tài khoản đang mở thì ưu tiên; không có thì dùng tài khoản 1 nếu nó rảnh.
function takenAccounts({ leases = [], accountOneBusy = false, queueActive = false, jobs = [], accountCount = 1 }) {
  const taken = new Set(leases);
  if (accountOneBusy) taken.add(0);
  if (queueActive) {
    const running = jobs.filter(job => job.status === 'running'), pending = jobs.some(job => job.status === 'pending');
    if (pending || running.some(job => !(Number(job.account) > 0))) for (let i = 0; i < accountCount; i++) taken.add(i);
    else for (const job of running) taken.add(Number(job.account) - 1);
  }
  return taken;
}
// Thứ tự chọn: tài khoản ĐÃ DÙNG ĐƯỢC gần đây (prefer, mới nhất trước) → tài khoản đang mở và rảnh → tài khoản rảnh đã đăng nhập sẵn (canOpen) để app tự mở thêm cửa sổ → tài khoản 1 nếu rảnh và dùng được.
// Cửa sổ Muse mở sẵn chưa chắc đã đăng nhập (cửa sổ chỉ cần mở là tính «đang mở»), nên tài khoản từng vào được chat luôn được thử trước, mở hay chưa mở.
// unusable: tài khoản tạm bỏ qua (không thấy ô chat / chưa đăng nhập / bị chặn / đang nghỉ vì hết lượt) — không chọn, kể cả tài khoản 1.
function pickAccount({ taken, isOpen, canOpen = () => false, max = 10, unusable = new Set(), prefer = [] }) {
  const ok = i => !taken.has(i) && !unusable.has(i);
  for (const i of prefer) if (Number.isInteger(i) && i >= 0 && i < max && ok(i)) return i;   // đã từng chạy được việc: app tự mở cửa sổ nếu đang đóng
  for (let i = 0; i < max; i++) if (ok(i) && isOpen(i)) return i;
  for (let i = 0; i < max; i++) if (ok(i) && canOpen(i)) return i;
  return ok(0) ? 0 : -1;
}
// Thứ tự thử tài khoản Muse khi thuê (không mở thẳng TK1 chưa đăng nhập):
//  1) đã vào được chat trong lần chạy này (good, mới nhất cuối → đảo lại);
//  2) đã lưu từ các lần mở app trước (saved, mới nhất trước) — nếu đã có danh sách lưu (kể cả rỗng) thì chỉ tin danh sách ấy;
//  3) chưa lưu gì (lần đầu sau khi cập nhật): lấy tài khoản của các việc ĐÃ HOÀN TẤT trong hàng đợi, việc mới xong trước (job.account tính từ 1).
function preferredAccounts({ good = [], saved = null, jobs = [], max = 10 } = {}) {
  const out = [], add = i => { if (Number.isInteger(i) && i >= 0 && i < max && !out.includes(i)) out.push(i); };
  [...good].reverse().forEach(add);
  if (Array.isArray(saved)) saved.forEach(add);
  else jobs.filter(j => j && ['completed', 'done'].includes(j.status) && Number(j.account) > 0 && j.finishedAt)
    .sort((a, b) => String(b.finishedAt).localeCompare(String(a.finishedAt))).forEach(j => add(Number(j.account) - 1));
  return out;
}
// Ưu tiên khi thuê: tài khoản người dùng vừa tự bấm «Mở Muse» (đang mở) → cửa sổ đang mở (cái đã dùng được trước) → tài khoản từng dùng được nhưng đang đóng.
function orderAccounts({ user = null, preferred = [], isOpen, max = 10 }) {
  const all = Array.from({ length: max }, (_, i) => i);
  return [...new Set([...(user !== null && isOpen(user) ? [user] : []), ...preferred.filter(isOpen), ...all.filter(isOpen), ...preferred])];
}
const NONE_FREE = 'Mọi tài khoản Muse đang mở đều bận. Chờ xong hoặc đăng nhập thêm một tài khoản Muse khác rồi thử lại.';
// Lấy tài khoản Muse cho một lượt việc: có leaseAccount thì thuê tài khoản rảnh (tài khoản 1 bận thì dùng tài khoản khác);
// không có thì dùng tài khoản 1 và từ chối khi hàng đợi hay thao tác khác đang chạy. Trả về {index, release()} hoặc null.
async function acquireAccount({ leaseAccount = null, isBusy = () => false, ensureAllowed = async () => {}, owner, busyMessage }) {
  if (leaseAccount) {
    await ensureAllowed();
    const lease = leaseAccount(owner);
    if (!lease) throw Error(NONE_FREE);
    return lease;
  }
  if (isBusy()) throw Error(busyMessage);
  await ensureAllowed();
  return null;
}
module.exports = { takenAccounts, pickAccount, preferredAccounts, orderAccounts, acquireAccount, NONE_FREE };
