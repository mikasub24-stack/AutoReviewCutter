// Tab «Video mẹo» · Muse tự nghĩ: hỏi Muse dàn ý rồi chi tiết từng lượt 2 mẹo, soát từng lượt và hỏi lại nếu lỗi.
// Có bản nháp (onDraft) để bấm lại thì làm tiếp từ chỗ dừng, không hỏi lại phần đã xong.
const { randomBytes } = require('node:crypto');
const { createMuseAsk, infra } = require('./muse-ask.cjs');
const defaultPlan = require('./tips-plan.js');

const ATTEMPTS = 3;

function createTipsWriter({ plan = defaultPlan, dom, openMuse, getMuse, getSettings, delay, notify = () => {}, leaseAccount = null, isBusy = () => false, ensureAllowed = async () => {}, timing = {}, ask: askOverride = null }) {
  const state = { busy: false, progress: '', error: '', done: 0, total: 0 };
  let controller = null;
  const say = (progress, extra = {}) => { Object.assign(state, { progress }, extra); notify(); };
  const status = () => ({ ...state });
  const driver = askOverride ? null : createMuseAsk({ dom, getSettings, delay, say: (...a) => say(...a), timing });
  const ask = askOverride || driver.ask;
  const check = signal => { if (signal.aborted) throw Object.assign(Error('Đã dừng.'), { name: 'AbortError' }); };
  const newMarker = () => randomBytes(3).toString('hex');

  async function askOnce(muse, instruction, marker, signal, label, attempt) {
    try { return await ask(muse, instruction, marker, signal, label); }
    catch (e) { if (!e.infra || attempt) throw e; for (let i = 0; i < 8; i++) { check(signal); await delay(250); } return null; }
  }

  async function outlineOf(muse, config, signal) {
    let fix = '', last = null;
    for (let attempt = 0; attempt < ATTEMPTS; attempt++) {
      check(signal);
      const marker = newMarker();
      const reply = await askOnce(muse, plan.buildOutlineInstruction(config, { marker, fix }), marker, signal, `Muse nghĩ ${config.count} mẹo`, attempt);
      if (reply == null) continue;
      try { return plan.parseOutline(reply, config, { last: attempt === ATTEMPTS - 1 }); }
      catch (e) { if (!e.fixable) throw e; last = e; fix = e.fix; }
    }
    throw last || Error('Muse chưa nghĩ được dàn ý mẹo. Bấm lại.');
  }

  async function batch(muse, config, outline, range, have, signal, label) {
    const good = new Map();
    let want = range, fix = '', lastIssues = [];
    for (let attempt = 0; attempt < ATTEMPTS; attempt++) {
      check(signal);
      const marker = newMarker();
      const reply = await askOnce(muse, plan.buildTipsInstruction(config, outline, { marker, range: want, fix }), marker, signal, label, attempt);
      if (reply == null) continue;
      let items;
      try { items = plan.parseTips(reply); } catch (e) { if (!e.fixable) throw e; fix = e.fix; continue; }
      const issues = [];
      for (let n = want[0]; n <= want[1]; n++) {
        if (good.has(n) || have.has(n)) continue;
        const raw = items.get(n), ot = outline.tips[n - 1];
        if (!raw) { issues.push(`Thiếu mẹo ${n}.`); continue; }
        const r = plan.normalizeTip(raw, ot, config.genre);
        if (!r.issues.length || attempt === ATTEMPTS - 1 && r.tip.steps.length >= 5) good.set(n, r.tip);
        else issues.push(...r.issues);
      }
      lastIssues = issues;
      const left = [];
      for (let n = range[0]; n <= range[1]; n++) if (!good.has(n) && !have.has(n)) left.push(n);
      if (!left.length) return good;
      want = [left[0], left[left.length - 1]];
      fix = issues.join('\n');
    }
    throw Object.assign(Error(`Muse viết mẹo ${range[0]}–${range[1]} còn lỗi: ${lastIssues.slice(0, 2).join(' ')} Bấm lại để Muse viết tiếp.`), { partial: good });
  }

  // resume = { outline, tips:{n: tip} }; onDraft(draft) sau mỗi lượt.
  // Lỗi do cửa sổ / mạng của một tài khoản (đóng cửa sổ, không tải được muse.ai, không thấy ô chat): đổi tài khoản khác và viết tiếp từ bản nháp.
  const accountTrouble = e => Boolean(e && (e.infra || e.noComposer || /ERR_[A-Z_]+|đã đóng|Chưa mở được Muse|net::/i.test(String(e.message))));
  const ACCOUNT_TRIES = 3;

  async function write({ options: input = {}, resume = null, onDraft = () => {} }) {
    if (state.busy) throw Error('Muse đang nghĩ mẹo. Chờ xong hoặc bấm Dừng.');
    const config = plan.options(input);
    if (!leaseAccount && isBusy()) throw Error('Dừng hàng đợi và các thao tác trình duyệt trước khi nhờ Muse nghĩ mẹo.');
    await ensureAllowed();
    controller = new AbortController();
    const signal = controller.signal;
    Object.assign(state, { busy: true, error: '', progress: 'Đang mở Muse…', done: 0, total: config.count });
    notify();
    let outline = resume && resume.outline && Array.isArray(resume.outline.tips) && resume.outline.tips.length ? resume.outline : null;
    const tips = new Map();
    for (const [k, v] of Object.entries((resume && resume.tips) || {})) { const n = Number(k); if (v && n >= 1) tips.set(n, v); }
    const draft = () => ({ outline, tips: Object.fromEntries(tips) });
    try {
      for (let tryNo = 1; ; tryNo++) {
        let lease = null;
        if (leaseAccount) {
          lease = leaseAccount('tips');
          if (!lease) throw Error('Mọi tài khoản Muse đang mở đều bận. Chờ xong hoặc mở thêm một tài khoản Muse rồi bấm lại.');
        }
        const account = lease ? lease.index : 0;
        try {
          let muse = null;
          if (!askOverride) {
            say(`Đang mở Muse tài khoản ${account + 1}…`);
            await openMuse(account);
            check(signal);
            muse = getMuse(account);
            if (!muse || muse.isDestroyed?.()) throw infra(`Chưa mở được Muse tài khoản ${account + 1}.`);
          }
          if (!outline) { outline = await outlineOf(muse, config, signal); onDraft(draft()); }
          state.total = outline.tips.length;
          for (const n of [...tips.keys()]) if (n > outline.tips.length) tips.delete(n);
          for (let a = 1; a <= outline.tips.length; a += plan.BATCH) {
            const range = [a, Math.min(outline.tips.length, a + plan.BATCH - 1)];
            if (tips.has(range[0]) && tips.has(range[1])) { state.done = range[1]; continue; }
            const label = `Muse viết chi tiết mẹo ${range[0]}–${range[1]}/${outline.tips.length}`;
            try { for (const [n, t] of await batch(muse, config, outline, range, tips, signal, label)) tips.set(n, t); }
            catch (e) { for (const [n, t] of e.partial || []) tips.set(n, t); onDraft(draft()); throw e; }
            state.done = range[1];
            onDraft(draft());
            say(`Muse đã viết ${range[1]}/${outline.tips.length} mẹo`);
          }
          if (lease && lease.good) lease.good();
          const script = plan.assemble(outline, tips);
          say(`Muse đã nghĩ xong ${outline.tips.length} mẹo`);
          return { script, outline, config };
        } catch (e) {
          if (e.name === 'AbortError' || signal.aborted || !accountTrouble(e) || tryNo >= ACCOUNT_TRIES || !lease) throw e;
          if (lease.fail) lease.fail();   // bỏ qua tài khoản này một lúc, lần sau thuê tài khoản khác
          say(`Muse tài khoản ${account + 1} lỗi (${String(e.message).slice(0, 80)}). Đổi sang tài khoản khác và viết tiếp…`);
          for (let i = 0; i < 8; i++) { check(signal); await delay(250); }
        } finally {
          if (lease) lease.release();
        }
      }
    } catch (error) {
      state.error = error.name === 'AbortError' ? '' : String(error.message);
      throw error;
    } finally {
      state.busy = false; controller = null;
      notify();
    }
  }

  function cancel() { controller?.abort(); }
  return { write, cancel, status, get busy() { return state.busy; } };
}

module.exports = { createTipsWriter };
