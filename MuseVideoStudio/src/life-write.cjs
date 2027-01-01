// Tab «Truyện đời thường»: Muse soạn truyện NGAY TRONG APP, hai bước nhỏ:
//   1. dàn ý (tên truyện, nhân vật, danh sách cảnh: bối cảnh + giờ + diễn biến);
//   2. chi tiết từng lượt ≤ BATCH cảnh (lời đọc tiếng Anh + diễn viên: chỗ đứng, tư thế, nét mặt theo từng câu).
// Mỗi lượt được soát (đủ cảnh, lời đọc đủ dài, tên khớp bộ từ vựng của bộ vẽ) và hỏi lại nếu lỗi. Có thể làm tiếp từ bản nháp.
const { randomBytes } = require('node:crypto');
const { createMuseAsk, infra } = require('./muse-ask.cjs');
const defaultPlan = require('./life-plan.js');
const Drawing = require('./life-drawing-brief.cjs');
const { compileNativeLayout } = require('./life-native-layout.js');
const { checkNativeScene } = require('./life-native-validate.js');
const { dropSourceIssues } = require('./life-airdrop.cjs');
const { sandbagIssues, passIssues } = require('./life-war-detail.cjs');
const { repairBattle } = require('./life-battle-repair.cjs');
const { repairLayoutKinds, repairArchitecture, repairLofts } = require('./life-layout-repair.cjs');
const Gap = require('./life-model-gap.cjs');
const Seeds = require('./life-model-seeds.cjs');

const ATTEMPTS = 3;

function createLifeWriter({ plan = defaultPlan, dom, openMuse, getMuse, getSettings, delay, notify = () => {}, isBusy = () => false, leaseAccount = null, ensureAllowed = async () => {}, timing = {}, ask: askOverride = null, modelLibrary = null }) {
  const state = { busy: false, progress: '', error: '', done: 0, total: 0, phase: '' };
  let controller = null;
  const say = (progress, extra = {}) => { Object.assign(state, { progress }, extra); notify(); };
  const status = () => ({ busy: state.busy, progress: state.progress, error: state.error, done: state.done, total: state.total, phase: state.phase });
  const driver = askOverride ? null : createMuseAsk({ dom, getSettings, delay, say: (...a) => say(...a), timing });
  const ask = askOverride || driver.ask;
  const check = signal => { if (signal.aborted) throw Object.assign(Error('Đã dừng soạn truyện.'), { name: 'AbortError' }); };
  const wait = async (ms, signal) => { const end = Date.now() + ms; while (Date.now() < end) { check(signal); await delay(Math.min(250, end - Date.now())); } check(signal); };
  const newMarker = () => randomBytes(3).toString('hex');

  // Hỏi Muse một lượt; lỗi hạ tầng (Muse chưa nhận được yêu cầu) thì chờ rồi thử lại một lần.
  async function askOnce(muse, instruction, marker, signal, label, attempt) {
    try { return await ask(muse, instruction, marker, signal, label); }
    catch (e) { if (e.noComposer || !e.infra || attempt) throw e; await wait(2000, signal); return null; }   // không thấy ô chat (chưa đăng nhập): đổi tài khoản ngay, không chờ thêm 45 giây
  }

  // Muse đọc lại dàn ý, sửa chỗ vô lý trước khi viết cảnh. Lượt này hỏng thì vẫn dùng dàn ý gốc.
  async function reviewOutline(muse, config, outline, signal) {
    check(signal);
    const marker = newMarker();
    const request = plan.buildLogicCheckInstruction?.(config, outline, { marker });
    if (!request) return outline;
    say('Muse soát lại truyện cho hợp lý…', { phase: 'outline' });
    try {
      const better = plan.parseOutline(await ask(muse, request, marker, signal, 'Soát truyện'), config);
      check(signal);
      // lượt soát quên lệnh vẽ thì giữ lệnh vẽ của dàn ý gốc
      if (!better.look && outline.look) better.look = outline.look;
      better.scenes.forEach((s, i) => { if (!s.props && outline.scenes[i]?.props) s.props = outline.scenes[i].props; });
      if (Math.abs(better.scenes.length - outline.scenes.length) <= Math.max(2, Math.round(outline.scenes.length * .1))) return better;
    } catch (e) { if (e.name === 'AbortError') throw e; check(signal); }
    say('Bản soát chưa dùng được, giữ dàn ý gốc.', { phase: 'outline' });
    return outline;
  }

  async function writeOutline(muse, config, signal) {
    let fix = '', last = null;
    for (let attempt = 0; attempt < ATTEMPTS; attempt++) {
      check(signal);
      const marker = newMarker();
      say(attempt && fix ? 'Đang sửa dàn ý cho khác và rõ chuyện hơn…' : 'Lập dàn ý · chuẩn bị yêu cầu…', { phase: 'outline' });
      const reply = await askOnce(muse, plan.buildOutlineInstruction(config, { marker, fix }), marker, signal, 'Lập dàn ý', attempt);
      if (reply == null) continue;
      let outline;
      try { outline = plan.parseOutline(reply, config); }
      catch (e) { if (!e.fixable) throw e; last = e; fix = e.fix; continue; }
      return reviewOutline(muse, config, outline, signal);
    }
    throw last || Error('Muse chưa lập được dàn ý. Bấm làm lại.');
  }

  function explainNativeStage(raw){
    const plan3d=raw?.nativeStage,layout=plan3d?.layout;
    const validLayout=Array.isArray(layout?.nodes)&&layout.nodes.length>0&&
      (Array.isArray(layout.shots)||Array.isArray(plan3d?.cameras))&&(layout.cast||plan3d?.blocking);
    const validDirect=Array.isArray(plan3d?.objects)&&plan3d.objects.length>0&&Array.isArray(plan3d.cameras)&&plan3d.blocking;
    if(!plan3d||plan3d.version!==1||!(validLayout||validDirect))return 'chưa có bản dựng nativeStage đầy đủ.';
    repairLayoutKinds(plan3d);   // «kind:"shelter"» ở node bố cục → bọc vào node part (lỗi lặp lại ở cảnh vật tự vẽ)
    repairLofts(plan3d);   // loft: rim thuận kim đồng hồ / lệch số đỉnh / có đỉnh lõm, wall quá dày → chỉnh nhẹ (Wewak: «đối tượng 2.rim»)
    repairArchitecture(plan3d);   // «architecture» sai dạng (khóa lạ, kiểu cửa / vách ngoài danh sách…) → chỉnh nhẹ thay vì trả cả cảnh về viết lại
    if(plan3d.battle)repairBattle(plan3d.battle);   // lỗi nhỏ trong diễn biến trận (pháo «move» đứng yên…) tự sửa, không bắt viết lại cả cảnh
    try{checkNativeScene(compileNativeLayout(plan.bindNativeCueTimes(plan3d,raw.narration),{strict:true}),(Array.isArray(raw.actors)?raw.actors:[]).map(a=>a.id));}catch(e){return e.message;}
    const said=[raw.title,raw.summary,raw.description,raw.narration].filter(x=>typeof x==='string').join('\n');
    const drops=[...dropSourceIssues(said,plan3d.battle?.events),...sandbagIssues(said,[...(plan3d.objects||[]),...(plan3d.layout?.nodes||[])]),...passIssues(said,plan3d)];
    if(drops.length)return drops.join(' ');
    return '';
  }
  async function understandDrawings(muse, config, outline, numbers, signal) {
    let fix = '';
    const label = 'Bóc tách chi tiết cảnh ' + numbers.join(', ');
    for (let attempt = 0; attempt < ATTEMPTS; attempt++) {
      check(signal);
      const marker = newMarker();
      say(attempt ? label + ' · kiểm lại bản hiểu…' : label + ' từ mô tả…', { phase: 'scenes' });
      const reply = await askOnce(muse, Drawing.instruction(config, outline, numbers, marker, fix), marker, signal, label, attempt);
      if (reply == null) continue;
      try { return Drawing.check(plan.extractJson(reply), config, outline, numbers); }
      catch (e) { if (!e.fixable) throw e; fix = e.fix; }
    }
    throw Error(label + ': Muse chưa hiểu rõ mô tả. ' + fix + ' Bấm «Viết tiếp» để thử lại.');
  }
  async function writeRange({ muse, config, outline, range, previous, signal, label, have = new Map(), drawings, onUnderstood }) {
    const good = new Map();
    for (let n = range[0]; n <= range[1]; n++) if (have.has(n)) good.set(n, have.get(n));   // làm tiếp: chỉ hỏi lại những cảnh còn thiếu
    const todo = [];
    for (let n = range[0]; n <= range[1]; n++) if (!good.has(n)) todo.push(n);
    if (config.nativeStage) {
      const unread = todo.filter(n => !drawings.has(n));
      if (unread.length) {
        const newBriefs = await understandDrawings(muse, config, outline, unread, signal);
        for (const [n, brief] of newBriefs) drawings.set(n, brief);
        onUnderstood();
      }
    }
    let want = todo.length ? [todo[0], todo[todo.length - 1]] : range, fix = '';
    for (let attempt = 0; attempt < ATTEMPTS; attempt++) {
      check(signal);
      const marker = newMarker();
      say(`${label} · chuẩn bị yêu cầu…`, { phase: 'scenes' });
      const prior = good.get(want[0]-1) || have.get(want[0]-1) || previous;
      const earlier = [];
      for (let n = Math.max(1, want[0] - 4); n < want[0]; n++) { const s = good.get(n) || have.get(n); if (s?.narration) earlier.push({ n, narration: String(s.narration) }); }
      const request = plan.buildScenesInstruction(config, outline, { marker, range: want, previous: prior, earlier, fix });
      const briefs = config.nativeStage ? [...drawings.values()].filter(b => b.n >= want[0] && b.n <= want[1] && !good.has(b.n)) : [];
      const reply = await askOnce(muse, config.nativeStage ? Drawing.forDrawing(request, briefs) : request, marker, signal, label, attempt);
      if (reply == null) continue;
      let items;
      try { items = plan.parseScenes(reply); }
      catch (e) { if (!e.fixable) throw e; fix = e.fix; continue; }
      const result = plan.checkScenes(items, want, outline);
      if(config.nativeStage){for(const [n,raw] of items) {
        if(n<want[0]||n>want[1]||good.has(n))continue;
        const reasons = Drawing.verify(raw,drawings.get(n),{cinematic:config.cinematic});
        const geometry = explainNativeStage(raw);
        if(geometry) reasons.push(geometry);
        // Lượt cuối: cảnh dựng được hẳn (hình hợp lệ) mà chỉ lệch vài chi tiết so với bản bóc tách thì nhận luôn và ghi chú, không dừng cả truyện bắt người dùng bấm «Viết tiếp».
        if(reasons.length&&attempt===ATTEMPTS-1&&!geometry){
          say(`Cảnh ${n}: nhận bản vẽ còn lệch chi tiết (${reasons.join(' ').slice(0,260)})`,{phase:'scenes'});
          continue;
        }
        if(reasons.length) {result.bad.push(n);result.issues.push('Cảnh '+n+': '+reasons.join(' '));}
      }}
      const bad = new Set([...result.missing, ...result.bad]);
      for (const [n, raw] of items) if (n >= want[0] && n <= want[1] && !bad.has(n) && !good.has(n)) good.set(n, raw);
      const left = [];
      for (let n = range[0]; n <= range[1]; n++) if (!good.has(n)) left.push(n);
      // Lượt cuối: nhận bản còn lỗi nhỏ (tên pose lạ, chỗ ngồi sai… sẽ được chuẩn hóa) miễn là có lời đọc đủ dài.
      if (left.length && attempt === ATTEMPTS - 1 && !plan.isFilm(outline) && !config.nativeStage) {
        for (const n of left) { const raw = items.get(n); if (raw && plan.words(raw.narration) >= 20) good.set(n, raw); }
      }
      const rest = [];
      for (let n = range[0]; n <= range[1]; n++) if (!good.has(n)) rest.push(n);
      if (!rest.length) return good;
      want = [rest[0], rest[rest.length - 1]];
      fix = plan.fixText({ missing: result.missing.filter(n => rest.includes(n)), bad: result.bad.filter(n => rest.includes(n)), issues: result.issues.filter(x => rest.some(n => new RegExp(`^Cảnh ${n}\\b`).test(x))) }, want);
    }
    const left = [];
    for (let n = range[0]; n <= range[1]; n++) if (!good.has(n)) left.push(n);
    throw Object.assign(Error(`Muse viết thiếu hoặc sai cảnh ${left.join(', ')}. Bấm «Viết tiếp» để Muse làm tiếp từ chỗ này.${config.nativeStage && fix ? ' Còn lỗi: ' + fix.split('\n').slice(0,-1).join(' ').slice(0,480) : ''}`), { partial: good });
  }

  // Xe / pháo thiếu mẫu 3D có sẵn của nước đó (vd. pháo lựu của Nhật): Muse nhận ra «hình này chưa có», nhờ ChatMuse viết lệnh vẽ chi tiết
  // đúng mẫu thật, kiểm bằng bộ dựng hình thật (chạy được, đúng cỡ, đủ chi tiết), rồi lưu vào truyện (script.drawnModels) và thư viện dùng chung.
  // Lúc dựng video, mẫu tự vẽ được gắn vào cảnh thay cho đơn vị, chạy theo đúng đường đi. Chưa ChatMuse nào đạt thì dùng mẫu viết sẵn của app.
  async function drawGaps({ muse, script, signal }) {
    const done = [], drawn = script.drawnModels && typeof script.drawnModels === 'object' && !Array.isArray(script.drawnModels) ? { ...script.drawnModels } : {};
    const need = [...Gap.collect(script).values()];
    for (let i = 0; i < need.length; i++) {
      const gap = need[i], who = `${gap.kind} của ${Gap.natName(gap.nat)}`;
      const valid = m => { try { return m && Array.isArray(m.steps) ? Gap.parseModel(m, gap) : null; } catch { return null; } };
      let model = valid(drawn[gap.key]) || valid(modelLibrary && modelLibrary.get(gap.key));
      if (model) { drawn[gap.key] = model; continue; }
      let fix = '', last = null;
      for (let attempt = 0; attempt < ATTEMPTS && !model; attempt++) {
        check(signal);
        const label = `Vẽ chi tiết ${who} (${i + 1}/${need.length})`, marker = newMarker();
        say(attempt ? label + ' · sửa theo góp ý của Live3D…' : label + ' · Live3D chưa có mẫu, nhờ Muse viết lệnh vẽ…', { phase: 'models' });
        const reply = await askOnce(muse, Gap.buildRequest(gap, { marker, fix }), marker, signal, label, attempt);
        if (reply == null) continue;
        try { model = Gap.parseModel(plan.extractJson(reply), gap); }
        catch (e) { if (!e.fixable) throw e; last = e; fix = e.fix; }
      }
      if (!model) {
        const seed = Seeds.seed(gap.kind, gap.nat), ok = valid(seed);
        if (!ok) throw Object.assign(Error(`Muse chưa vẽ được ${who} đạt yêu cầu chi tiết sau ${ATTEMPTS} lần${last ? ': ' + last.fix.slice(0, 300) : ''}. Bấm làm lại, phần đã viết được giữ.`), { partial: true });
        model = ok; say(`Muse chưa viết được ${who} đạt, dùng mẫu vẽ sẵn của app (chi tiết, đúng cỡ).`, { phase: 'models' });
      }
      drawn[gap.key] = model;
      if (modelLibrary) try { modelLibrary.set(gap.key, model); } catch { /* thư viện hỏng thì bỏ, mẫu vẫn nằm trong truyện */ }
      done.push(`${who}: ${model.name || 'đã vẽ'} (${model.steps.length} bước)`);
    }
    if (need.length) script.drawnModels = drawn;
    return done;
  }

  // Mượn một tài khoản Muse rảnh (nhiều tài khoản thì chọn tài khoản đang rảnh).
  async function lend(busyMessage, tabMessage) {
    let lease = null;
    if (leaseAccount) {
      await ensureAllowed();
      lease = leaseAccount('life');
      if (!lease) throw Error(busyMessage);
    } else {
      if (isBusy()) throw Error(tabMessage);
      await ensureAllowed();
    }
    return lease;
  }
  async function openAccount(lease, signal) {
    const account = lease ? lease.index : 0;
    if (askOverride) return { account, muse: null };
    await openMuse(account);
    check(signal);
    const muse = getMuse(account);
    if (!muse) throw infra(`Chưa mở được Muse tài khoản ${account + 1}.`);
    return { account, muse };
  }
  // Tài khoản Muse không vào được chat (chưa đăng nhập, bị chặn…) ở BẤT KỲ bước nào (lập dàn ý, viết cảnh, vẽ bù, tiêu đề), kể cả khi «Viết tiếp» từ bản nháp:
  // nhả tài khoản đó, bỏ qua nó một lúc, thuê tài khoản khác (ưu tiên tài khoản vừa dùng được) rồi chạy lại đúng bước đang dở.
  // h = { lease, muse } do hàm gọi giữ để nhả đúng tài khoản cuối cùng.
  const MAX_SWAPS = 6;
  async function swapAccount(h, signal) {
    const old = h.lease;
    old.fail();
    h.lease = null;
    const next = leaseAccount('life');
    if (!next) throw Object.assign(Error('Tài khoản Muse vừa dùng không vào được chat và không còn tài khoản nào khác rảnh. Đăng nhập thêm một tài khoản Muse rồi bấm làm lại.'), { infra: true });
    h.lease = next;
    say(`Tài khoản ${old.index + 1} chưa đăng nhập hoặc không vào được chat Muse, chuyển sang tài khoản ${next.index + 1}…`);
    h.muse = (await openAccount(next, signal)).muse;
  }
  async function onAccount(h, signal, fn) {
    for (let swaps = 0; ; swaps++) {
      try { const out = await fn(h.muse); if (h.lease && h.lease.good) h.lease.good(); return out; }
      catch (e) { if (!e.noComposer || !h.lease || !h.lease.fail || !leaseAccount || swaps >= MAX_SWAPS) throw e; await swapAccount(h, signal); }
    }
  }

  // resume = { outline, items:{n: sceneRaw} } từ bản nháp đã lưu. onDraft({outline, items}) được gọi sau mỗi lượt để lưu nháp.
  // Đề tài để trống: Muse tự chọn; onOutline(outline) báo ngay khi có dàn ý (có tên truyện thật).
  async function write({ options: input = {}, resume = null, onDraft = () => {}, onOutline = () => {} }) {
    if (state.busy) throw Error('Muse đang soạn truyện. Chờ xong hoặc bấm Dừng.');
    const config = plan.options(input), bad = plan.problems(config);
    if (bad.length) throw Error(bad[0]);
    const h = { lease: await lend('Mọi tài khoản Muse đang mở đều bận. Chờ xong hoặc mở thêm một tài khoản Muse khác rồi bấm «Viết tiếp».', 'Dừng hàng đợi và các thao tác trình duyệt trước khi nhờ Muse soạn truyện.'), muse: null };
    controller = new AbortController();
    const signal = controller.signal;
    Object.assign(state, { busy: true, error: '', progress: 'Đang mở Muse…', done: 0, total: 0, phase: 'outline' });
    notify();
    try {
      h.muse = (await openAccount(h.lease, signal)).muse;
      let outline = resume && resume.outline && Array.isArray(resume.outline.scenes) && resume.outline.scenes.length && Array.isArray(resume.outline.cast) ? resume.outline : null;
      if (!outline) {
        // Tài khoản không vào được chat (chưa đăng nhập, bị chặn…) thì tự chuyển sang tài khoản Muse khác (onAccount).
        outline = await onAccount(h, signal, muse => writeOutline(muse, config, signal));
        onDraft({ outline, items: {} });
      }
      if (!config.topic) config.topic = outline.title;
      onOutline(outline);
      state.total = outline.scenes.length;
      const items = new Map();
      for (const [k, v] of Object.entries((resume && resume.items) || {})) { const n = Number(k); if (v && Number.isInteger(n) && n >= 1 && n <= outline.scenes.length && (!config.nativeStage||!explainNativeStage(v))) items.set(n, v); }
      const drawings = new Map();
      if (config.nativeStage) {
        for (const b of Array.isArray(resume?.drawingBriefs) ? resume.drawingBriefs : []) {
          if (!Number.isInteger(b?.n) || b.n < 1 || b.n > outline.scenes.length) continue;
          try { drawings.set(b.n, Drawing.check({briefs:[b]}, config, outline, [b.n]).get(b.n)); }
          catch (e) { if (!e.fixable) throw e; }
        }
        for (const [n, raw] of items) {
          if (drawings.has(n) && Drawing.verify(raw, drawings.get(n),{cinematic:config.cinematic}).length) items.delete(n);
          else if ((config.cinematic || raw.drawingLinks) && !drawings.has(n)) items.delete(n);
          // Legacy draft entries retain prior behavior only outside the new cinema mode.
        }
      }
      const draft = () => ({ outline, items: Object.fromEntries(items), ...(config.nativeStage ? {drawingBriefs:[...drawings.values()]} : {}) });
      const batches = [];
      const step=config.nativeStage?Math.min(3,plan.BATCH):plan.BATCH;
      for (let a = 1; a <= outline.scenes.length; a += step) batches.push([a, Math.min(outline.scenes.length, a + step - 1)]);
      for (let i = 0; i < batches.length; i++) {
        const range = batches[i];
        const complete = Array.from({ length: range[1] - range[0] + 1 }, (_, k) => range[0] + k).every(n => items.has(n));
        if (complete) { state.done = Math.max(state.done, range[1]); continue; }
        const label = `Viết cảnh ${range[0]}–${range[1]} (lượt ${i + 1}/${batches.length})`;
        const last = items.get(range[0] - 1);
        const previous = last ? { narration: String(last.narration || ''), actors: last.actors } : null;
        try {
          const got = await onAccount(h, signal, async muse => {
            try { return await writeRange({ muse, config, outline, range, previous, signal, label, have: items, drawings, onUnderstood: () => onDraft(draft()) }); }
            catch (e) { for (const [n, raw] of e.partial || []) items.set(n, raw); throw e; }   // phần đã viết được giữ lại khi đổi tài khoản giữa lượt
          });
          for (const [n, raw] of got) items.set(n, raw);
        } catch (e) {
          for (const [n, raw] of e.partial || []) items.set(n, raw);
          onDraft(draft());
          throw e;
        }
        state.done = range[1];
        onDraft(draft());
        say(`Đã viết ${range[1]}/${outline.scenes.length} cảnh`);
      }
      const raw = plan.assemble(outline, items);
      if (raw.scenes.length !== outline.scenes.length) throw Error(`Truyện mới có ${raw.scenes.length}/${outline.scenes.length} cảnh. Bấm «Viết tiếp».`);
      if (config.nativeStage && Gap.collect(raw).size) await onAccount(h, signal, muse => drawGaps({ muse, script: raw, signal }));
      say(`Muse đã viết xong truyện (${raw.scenes.length} cảnh)`, { phase: 'done' });
      return { script: raw, outline, config };
    } catch (error) {
      state.error = error.name === 'AbortError' ? '' : String(error.message);
      if (error.noComposer && h.lease && h.lease.fail) h.lease.fail();
      throw error;
    } finally {
      state.busy = false; controller = null;
      if (h.lease) h.lease.release();
      notify();
    }
  }

  // Muse viết 10 tiêu đề YouTube từ truyện đã có. Trả về { titles, best, safe, reason }.
  async function writeTitles({ script }) {
    if (state.busy) throw Error('Muse đang soạn truyện. Chờ xong hoặc bấm Dừng.');
    const h = { lease: await lend('Mọi tài khoản Muse đang mở đều bận. Chờ xong rồi bấm lại.', 'Dừng hàng đợi và các thao tác trình duyệt trước khi nhờ Muse viết tiêu đề.'), muse: null };
    controller = new AbortController();
    const signal = controller.signal;
    Object.assign(state, { busy: true, error: '', progress: 'Muse đang nghĩ 10 tiêu đề…', done: 0, total: 0, phase: 'titles' });
    notify();
    try {
      h.muse = (await openAccount(h.lease, signal)).muse;
      return await onAccount(h, signal, async muse => {
        let fix = '', last = null;
        for (let attempt = 0; attempt < ATTEMPTS; attempt++) {
          check(signal);
          const marker = newMarker();
          const reply = await askOnce(muse, plan.buildTitlesInstruction(script, { marker, fix }), marker, signal, 'Viết 10 tiêu đề', attempt);
          if (reply == null) continue;
          try { const out = plan.parseTitles(reply, { script }); say(`Muse đã viết ${out.titles.length} tiêu đề`, { phase: 'done' }); return out; }
          catch (e) { if (!e.fixable) throw e; last = e; fix = e.fix; }
        }
        throw last || Error('Muse chưa viết được tiêu đề. Bấm làm lại.');
      });
    } catch (error) {
      state.error = error.name === 'AbortError' ? '' : String(error.message);
      if (error.noComposer && h.lease && h.lease.fail) h.lease.fail();
      throw error;
    } finally {
      state.busy = false; controller = null;
      if (h.lease) h.lease.release();
      notify();
    }
  }

  // Truyện đã viết sẵn mà còn đơn vị thiếu mẫu 3D (viết trước khi có bước vẽ bù): vẽ bù rồi trả về danh sách việc đã làm; script được sửa tại chỗ.
  async function heal({ script }) {
    if (!script || !Gap.collect(script).size) return [];
    if (state.busy) throw Error('Muse đang soạn truyện. Chờ xong hoặc bấm Dừng.');
    const h = { lease: await lend('Mọi tài khoản Muse đang mở đều bận. Chờ xong rồi bấm lại.', 'Dừng hàng đợi và các thao tác trình duyệt trước khi nhờ Muse vẽ chi tiết.'), muse: null };
    controller = new AbortController();
    const signal = controller.signal;
    Object.assign(state, { busy: true, error: '', progress: 'Muse đang vẽ chi tiết phần còn thiếu…', done: 0, total: 0, phase: 'models' });
    notify();
    try {
      h.muse = (await openAccount(h.lease, signal)).muse;
      return await onAccount(h, signal, muse => drawGaps({ muse, script, signal }));
    } catch (error) {
      state.error = error.name === 'AbortError' ? '' : String(error.message);
      if (error.noComposer && h.lease && h.lease.fail) h.lease.fail();
      throw error;
    } finally {
      state.busy = false; controller = null;
      if (h.lease) h.lease.release();
      notify();
    }
  }

  function cancel() { controller?.abort(); }
  return { write, titles: writeTitles, heal, cancel, status, get busy() { return state.busy; } };
}

module.exports = { createLifeWriter };
