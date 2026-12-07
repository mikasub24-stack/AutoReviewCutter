// Giao diện tab «Dọn nhà · Sinh tồn». Dùng chung hàng đợi, đăng nhập và tài khoản với các tab khác.
// Phụ thuộc renderer.js (call, toast, state, localFileUrl) và restore-plan.js. Chữ động chọn theo ngôn ngữ giao diện bằng tr(vi, en).
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const P = window.restorePlan;
  const KEY = 'museStudio.restore';
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch { saved = {}; }
  const persist = () => { try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* không lưu được thì thôi */ } };
  const lang = () => (window.studioI18n && window.studioI18n.language === 'vi' ? 'vi' : 'en');
  const tr = (vi, en) => (lang() === 'vi' ? vi : en);
  const base = file => String(file || '').split(/[\\/]/).pop();

  let theme = P.themeOf(saved.theme).id, photo = '', portrait = '', music = '', shownLang = '', runsKey = '', wasBusy = false, secsForced = false, secsBefore = '8';
  const isThumb = j => j.phase === 'image' && j.number >= P.THUMB_NUMBER;   // việc tạo ảnh thumbnail 16:9 (không tính vào các cảnh)
  const builtSeen = new Map(), thumbSeen = new Map();

  // ---- ô chọn tĩnh
  function fillSelects() {
    const min = $('restoreMinutes'), secs = $('restoreSecs');
    const minNow = min.value || String(saved.minutes || 2), secNow = secs.value || String(saved.seconds || 8);
    min.replaceChildren(...P.MINUTES.map(m => { const o = document.createElement('option'); o.value = String(m); o.textContent = lang() === 'vi' ? `${m} phút` : `${m} min`; return o; }));
    secs.replaceChildren(...P.SECONDS.map(n => { const o = document.createElement('option'); o.value = String(n); o.textContent = lang() === 'vi' ? `${n} giây` : `${n} s`; return o; }));
    const par = $('restoreParallel'), parNow = par.value || String(saved.parallel || 'auto');
    par.replaceChildren(...['auto', 1, 2, 3, 4, 5, 6, 8, 10].map(v => {
      const o = document.createElement('option'); o.value = String(v);
      o.textContent = v === 'auto' ? tr('Tự động: dùng hết các tài khoản đã cài', 'Automatic: use all the accounts you set up')
        : v === 1 ? tr('1 chuỗi (đồng nhất nhất, chậm)', '1 chain (most consistent, slow)') : tr(`${v} đoạn cùng lúc`, `${v} parts at once`);
      return o;
    }));
    par.value = [...par.options].some(o => o.value === parNow) ? parNow : 'auto';
    min.value = P.MINUTES.includes(Number(minNow)) ? minNow : '2';
    secs.value = P.SECONDS.includes(Number(secNow)) ? secNow : '8';
  }

  // ---- cấu hình đang chọn
  function config() {
    return P.options({
      theme, hasPhoto: Boolean(photo), hasPortrait: Boolean(portrait), name: $('restoreName').value, provider: $('restoreProvider').value, parallel: $('restoreParallel').value, minutes: $('restoreMinutes').value, seconds: $('restoreSecs').value, aspect: $('restoreAspect').value, camera: $('restoreCamera').value, place: $('restorePlace').value,
      person: $('restorePerson').checked, who: $('restoreWho').value, personDesc: $('restorePersonDesc').value, light: $('restoreLight').value, anchor: $('restoreAnchor').checked, faceless: $('restoreFaceless').checked,
      customSteps: $('restoreCustom').value, lang: lang()
    });
  }
  function remember() {
    Object.assign(saved, {
      theme, provider: $('restoreProvider').value, parallel: $('restoreParallel').value, minutes: Number($('restoreMinutes').value), seconds: Number(secsForced ? secsBefore : $('restoreSecs').value), aspect: $('restoreAspect').value, camera: $('restoreCamera').value, place: $('restorePlace').value,
      person: $('restorePerson').checked, who: $('restoreWho').value, personDesc: $('restorePersonDesc').value, light: $('restoreLight').value, anchor: $('restoreAnchor').checked, faceless: $('restoreFaceless').checked,
      custom: $('restoreCustom').value, auto: $('restoreAuto').checked
    });
    persist();
  }

  // Bản nháp thuộc chủ đề đã chọn. Không lấy ảnh nhà làm ảnh bữa ăn khi người dùng chuyển chủ đề.
  const themeDrafts = new Map();
  const themeInputs = ['restoreName', 'restorePlace', 'restorePersonDesc', 'restoreLight', 'restoreCustom'];
  function switchTheme(next) {
    if (next === theme) return;
    themeDrafts.set(theme, { photo, portrait, values: themeInputs.map(id => $(id).value) });
    theme = next;
    const draft = themeDrafts.get(next);
    photo = draft?.photo || '';
    portrait = draft?.portrait || '';
    themeInputs.forEach((id, i) => { $(id).value = draft?.values[i] || ''; });
  }
  // ---- chủ đề
  function renderThemes() {
    $('restoreTheme').replaceChildren(...P.THEMES.map(t => {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'chip'; b.dataset.theme = t.id; b.textContent = P.text(t, lang()).label;
      b.setAttribute('aria-pressed', String(t.id === theme));
      b.onclick = () => {
        // Chủ đề xây bếp: chọn là tự đặt 8 phút (đủ 18 bước, mỗi bước ~25 giây); chọn lại đúng chủ đề đó thì giữ số phút người dùng đã đổi.
        if (t.defaultMinutes && t.id !== theme) $('restoreMinutes').value = String(t.defaultMinutes);
        // Cảnh bếp: mặc định cố định một góc quay (đổi góc giữa các cảnh làm bếp bị đổi hình dạng); vẫn đổi lại được ở «Tùy chọn thêm».
        if (t.defaultCamera && t.id !== theme) $('restoreCamera').value = t.defaultCamera;
        switchTheme(t.id); remember(); renderThemes(); syncTheme(); renderPhoto(); renderCount();
      };
      return b;
    }));
  }
  function syncTheme() {
    const t = P.themeOf(theme), text = P.text(t, lang());
    $('restoreHint').textContent = text.hint;
    $('restorePlace').placeholder = text.placeholder;
    $('restorePlaceLabel').textContent = t.meal
      ? tr('Mô tả bàn ăn và món ăn (không bắt buộc nếu đã có ảnh)', 'Describe the table and the food (optional if you chose a photo)')
      : tr('Mô tả nơi chốn (không bắt buộc nếu đã có ảnh)', 'Describe the place (optional if you chose a photo)');
    const person = $('restorePerson');
    if (t.person) { person.checked = true; person.disabled = true; } else { person.disabled = false; person.checked = saved.person !== false; }
    $('restorePersonDesc').placeholder = P.personFor(t, $('restoreWho').value);
    $('restoreWhoLine').hidden = !person.checked;
    $('restorePersonDescLabel').hidden = !person.checked;
    $('restoreFacelessLine').hidden = !person.checked;
    const camera = $('restoreCamera');
    if (t.forceVaried) { camera.value = 'varied'; camera.disabled = true; } else { camera.disabled = false; camera.value = saved.camera === 'fixed' ? 'fixed' : 'varied'; }
    // Mukbang: «xen kẽ» nghĩa là trung cảnh và cận miếng ăn (không có cảnh «ngoài xa · trong cố định» của dọn nhà).
    const [optVaried, optFixed] = camera.options;
    if (optVaried && optFixed) {
      optVaried.textContent = t.meal ? tr('Xen kẽ trung cảnh và cận miếng ăn (cứ 3 cảnh cắt một lần)', 'Alternate medium shot and close-up of the bite (a cut every 3 scenes)') : tr('Đổi góc theo công việc (khuyên dùng)', 'Task-based angles (recommended)');
      optFixed.textContent = t.meal ? tr('Cố định một góc trung cảnh (khuyên dùng, giống nhau nhất)', 'One fixed medium shot (recommended, most consistent)') : tr('Cố định một góc (giống nhau nhất)', 'One fixed angle (most consistent)');
    }
    $('restoreCustomLabel').hidden = t.id !== 'custom';
  }
  // Số tài khoản chạy song song thật sự (chế độ «Lần lượt» chỉ dùng 1).
  const settingsNow = () => (typeof state !== 'undefined' && state && state.settings) || {};
  const isFlow = () => $('restoreProvider').value === 'flow';
  const accountsNow = () => {
    const st = settingsNow();
    if (isFlow()) return Math.max(1, Math.min(6, Number($('flowParallel').value) || Number(st.flowParallel) || 3));
    return st.dispatchMode === 'parallel' ? Math.max(1, Number(st.accountCount) || 1) : 1;
  };
  function renderCount() {
    renderPortrait();
    const flow = isFlow(), secs = $('restoreSecs'), long = !flow && Number($('restoreMinutes').value) >= P.LONG_MINUTES;
    // Từ 20 phút ép 10 giây (Flow luôn 8 giây); đổi lại thì trả về số giây người dùng đã chọn.
    const forced = flow ? '8' : long ? '10' : '';
    if (forced) { if (!secsForced) { secsBefore = secs.value; secsForced = true; } secs.value = forced; }
    else if (secsForced) { secs.value = secsBefore; secsForced = false; }
    secs.disabled = Boolean(forced);
    $('restoreFlowBox').hidden = !flow;
    const c = config(), n = P.clipCount(c), total = n * c.seconds, mins = (total / 60).toFixed(total % 60 ? 1 : 0);
    const credit = { lite: 5, fast: 10, quality: 100 }[$('flowModel').value] || 5;
    let text = flow
      ? tr(`${n} clip × 8 giây ≈ ${mins} phút, khoảng ${n * credit} tín dụng Flow (${credit} tín dụng mỗi clip, chưa tính ảnh mốc). Mỗi clip bắt đầu đúng từ khung hình cuối của clip trước. Chạy ${accountsNow()} clip cùng lúc trên một tài khoản Google.`,
        `${n} clips × 8 s ≈ ${mins} min, about ${n * credit} Flow credits (${credit} per clip, key images not counted). Each clip starts exactly from the last frame of the previous one. Runs ${accountsNow()} clips at once on one Google account.`)
      : tr(`${n} cảnh × ${c.seconds} giây ≈ ${mins} phút. Các cảnh chạy lần lượt vì mỗi cảnh nối tiếp cảnh trước; thời gian tạo phụ thuộc Muse.`,
        `${n} scenes × ${c.seconds} s ≈ ${mins} min. Scenes run one after another because each one continues from the previous; the time depends on Muse.`);
    if (long) text += ' ' + tr('Từ 20 phút tool dùng cảnh 10 giây. Video rất dài có thể chạy nhiều giờ; tool tự thử lại cảnh lỗi nhưng hình có thể lệch dần, nên thử 1–3 phút trước.', 'From 20 minutes the tool uses 10-second scenes. A very long video can run for hours; the tool retries failed scenes by itself, but the picture can drift, so try 1–3 minutes first.');
    if (Number($('restoreMinutes').value) >= P.VERY_LONG_MINUTES) text += ' ' + tr(`⚠ ${n} cảnh nối tiếp là rất nhiều: có thể chạy cả ngày hoặc nhiều ngày, tốn khoảng ${Math.ceil(n * 12 / 1024 * 10) / 10} GB ổ đĩa (tạm tính 12 MB mỗi cảnh) và nhiều lượt tạo. Hình càng về sau càng dễ lệch; nên thử 1–3 phút trước, hoặc làm nhiều video ngắn rồi ghép.`, `⚠ ${n} chained scenes is a lot: it can run for a day or several days, uses about ${Math.ceil(n * 12 / 1024 * 10) / 10} GB of disk (roughly 12 MB per scene) and many generation credits. The picture drifts more and more; try 1–3 minutes first, or make several short videos and join them.`);
    else if (n > 30) text += ' ' + tr('Video dài: càng nhiều cảnh nối tiếp thì hình càng dễ lệch dần, nên thử 1–3 phút trước.', 'Long video: the more chained scenes, the more the picture can drift; try 1–3 minutes first.');
    const segs = P.segmentsOf(c, accountsNow()).length;
    if (c.mealPhoto) text += ' ' + tr(
      'Ảnh đã chọn là mẫu chính cho người, món, bàn và ánh sáng; mô tả chữ không thay chi tiết trên ảnh. Tự động dùng 1 chuỗi để bám ảnh. Chỉ chọn nhiều đoạn nếu chấp nhận có thể lệch ở chỗ nối.',
      'Your photo is the master for the diner, food, table and light. Written notes do not replace visible details. Auto uses one chain; select multiple parts only if slight differences at joins are acceptable.');
    if (c.mealPhoto && c.faceless) text += ' ' + tr(
      'Không lộ mặt: tạo khung mở đầu chỉ thấy nửa mặt dưới, tay và món ăn từ ảnh đã chọn.',
      'No face: make a lower-face, hands and food opening frame from your photo.');
    if (segs > 1) text += ' ' + tr(`Chạy song song ${segs} đoạn trên ${segs} ${flow ? 'luồng Flow' : 'tài khoản'} (mỗi đoạn khoảng ${Math.ceil(n / segs)} cảnh nối tiếp), nhanh hơn khoảng ${segs} lần. Chỗ nối giữa các đoạn dựng từ ảnh mốc ${flow ? 'Flow' : 'Muse'} tạo nên nhà và người ở chỗ nối có thể hơi khác một chút (tool làm mờ nhẹ chỗ nối). Chọn «1 chuỗi» nếu cần đồng nhất tuyệt đối.`,
      `Runs ${segs} parts in parallel on ${segs} ${flow ? 'Flow lanes' : 'accounts'} (about ${Math.ceil(n / segs)} chained scenes each), roughly ${segs}× faster. The joins between parts are built from key images made by ${flow ? 'Flow' : 'Muse'}, so the house and the person can look slightly different at a join (the tool fades the join). Choose “1 chain” if you need perfect consistency.`);
    else if (!flow && accountsNow() > 1 && n >= P.MIN_SEGMENT * 2) text += ' ' + tr('Đang chạy 1 chuỗi nên chỉ dùng 1 tài khoản mỗi lần: rất chậm với video dài.', 'Running a single chain, so only one account is used at a time: very slow for long videos.');
    const names = P.screenConfig(c);
    if (names.length) text += ' ' + (P.problems(c, { hasPhoto: Boolean(photo), hasPortrait: Boolean(portrait) }).pop() || '');
    $('restoreCount').textContent = text;
    $('restorePersonDescLabel').hidden = !$('restorePerson').checked;
    $('restoreFacelessLine').hidden = !$('restorePerson').checked;
    $('restoreWhoLine').hidden = !$('restorePerson').checked;
    $('restorePersonDesc').placeholder = P.personFor(P.themeOf(theme), $('restoreWho').value);
  }

  // ---- ảnh gốc, nhạc nền
  function renderPhoto() {
    $('restorePhotoName').textContent = photo ? base(photo) : tr(`Chưa chọn. ${isFlow() ? 'Flow' : 'Muse'} sẽ tạo ảnh gốc từ mô tả bên dưới.`, `None chosen. ${isFlow() ? 'Flow' : 'Muse'} will create the first image from the description below.`);
    $('restorePhotoClear').hidden = !photo;
    const img = $('restorePhotoPreview');
    if (photo && typeof localFileUrl === 'function') { img.src = localFileUrl(photo); img.hidden = false; } else { img.removeAttribute('src'); img.hidden = true; }
    $('restorePhoto').textContent = photo ? tr('Đổi ảnh gốc', 'Change photo') : tr('Chọn ảnh gốc', 'Choose photo');
  }
  function renderPortrait() {
    const box = $('restorePortraitBox');
    box.hidden = P.themeOf(theme).meal;
    $('restorePortraitLabel').textContent = tr('Ảnh mặt riêng (không bắt buộc)', 'Separate face reference (optional)');
    $('restorePortrait').textContent = portrait ? tr('Đổi ảnh mặt', 'Change portrait') : tr('Chọn ảnh mặt', 'Choose portrait');
    $('restorePortrait').disabled = isFlow();
    $('restorePortraitClear').textContent = tr('Bỏ ảnh mặt', 'Remove portrait');
    $('restorePortraitClear').hidden = !portrait;
    $('restorePortraitHint').textContent = isFlow()
      ? tr('Ảnh mặt riêng hiện dùng với Muse.', 'Separate face reference currently requires Muse.')
      : (portrait ? base(portrait) + ' · ' : '') + tr('Chọn ảnh một người có quyền sử dụng. Ảnh gửi tới Muse khi tạo ảnh mở đầu; ảnh gốc bên trên chỉ giữ bối cảnh.', 'Use a single-person portrait you have permission to use. It goes to Muse to make the opening image; the source photo above only sets the place.');
  }
  function renderMusic() {
    $('restoreMusicName').textContent = music ? base(music) : tr('Không nhạc nền (chỉ tiếng động gốc của clip).', 'No background music (only the clips’ own sounds).');
    $('restoreMusicClear').hidden = !music;
    $('restoreMusic').textContent = music ? tr('Đổi nhạc nền', 'Change music') : tr('Chọn nhạc nền', 'Choose music');
  }

  // ---- tạo cảnh
  async function create() {
    const lic = state && state.license;
    if (!lic || !lic.longTerm) { toast(tr('Tab này chỉ dùng được với gói Năm hoặc Vĩnh viễn.', 'This tab is available with the Year or Lifetime plan only.')); return; }
    const c = config();
    if(portrait && portrait===photo){toast(tr('Ảnh mặt cần khác ảnh bối cảnh.', 'Choose a different file for the face and the setting.'));return;}
    const problems = P.problems(c, { hasPhoto: Boolean(photo), hasPortrait: Boolean(portrait) });
    if (problems.length) { toast(problems[0]); return; }
    if (c.provider === 'flow') {
      if (!FLOW_URL_RE.test($('flowProject').value.trim())) { toast(tr('Dán đường dẫn dự án Flow vào ô «Đường dẫn dự án Flow» trước (tạo một dự án trống trong Flow rồi copy địa chỉ).', 'Paste your Flow project address first (create an empty project in Flow and copy its address).')); $('flowProject').focus(); return; }
      if (!(await saveFlow())) return;
    }
    remember();
    const accounts = accountsNow();
    const jobs = P.buildJobs(c, { storyId: 'x', photo, portrait, accounts });
    $('restoreCreate').disabled = true;
    try {
      const result = await call('restoreCreate', { jobs, idBase: P.storyIdBase(c), meta: { name: P.videoTitle(c), provider: c.provider, parallel: c.parallel || (c.mealPhoto || c.personalPortrait ? 1 : 0), aspect: c.aspect, music, seams: P.seamsOf(c, accounts), auto: $('restoreAuto').checked, theme } });
      if (result) {
        toast(result.startError
          ? tr('Đã thêm các cảnh nhưng chưa chạy được: ', 'Scenes added but could not start: ') + result.startError
          : $('restoreAuto').checked ? tr(`Đã thêm ${jobs.filter(j => j.phase === 'clip').length} cảnh và bắt đầu chạy. Video sẽ tự dựng khi xong.`, `Added ${jobs.filter(j => j.phase === 'clip').length} scenes and started. The video builds itself when done.`)
            : tr('Đã thêm các cảnh. Bấm «Chạy hàng đợi» để bắt đầu.', 'Scenes added. Click “Run queue” to start.'));
        $('restoreName').value = '';
        const fresh = await call('state'); if (fresh) render(fresh);
      }
    } finally { $('restoreCreate').disabled = false; }
  }

  // ---- danh sách video đang làm / đã xong
  function runsOf(s) {
    const groups = new Map();
    for (const j of s.jobs || []) if (j.kind === 'restore') { if (!groups.has(j.storyId)) groups.set(j.storyId, []); groups.get(j.storyId).push(j); }
    return [...groups.entries()].map(([id, list]) => ({ id, list })).reverse();
  }
  function renderRuns(s) {
    const info = s.restore || {}, stories = info.stories || {};
    const runs = runsOf(s);
    const key = JSON.stringify([lang(), Boolean(s.active), Boolean(s.starting), info.busy, info.progress, info.error, info.storyId,
      runs.map(r => [r.id, r.list.map(j => j.status + (j.stage || '') + (isThumb(j) ? j.output || '' : '')), (stories[r.id] || {}).output || '', (stories[r.id] || {}).builtAt || 0, ((stories[r.id] || {}).excluded || []).join(','), (stories[r.id] || {}).clipSig || ''])]);
    if (key === runsKey) return;
    runsKey = key;
    // Phần nhập dài chiếm hết màn hình: khi bắt đầu chạy thì thu gọn lại để thấy ngay tiến độ và hàng đợi (bấm «Tạo video mới» để mở lại).
    const busyNow = Boolean(s.active || s.starting);
    if (busyNow && !wasBusy) $('restoreForm').open = false;
    wasBusy = busyNow;
    const live = runs.find(r => r.list.some(j => !isThumb(j) && ['pending', 'running', 'interrupted', 'failed'].includes(j.status)));
    const runHint = $('restoreRunHint');
    if (live) {
      const work = live.list.filter(j => !isThumb(j)), clips = work.filter(j => j.phase === 'clip'), done = clips.filter(j => j.status === 'completed').length;
      const pct = Math.round(100 * work.filter(j => j.status === 'completed').length / Math.max(1, work.length));
      runHint.textContent = tr(`${busyNow ? 'Đang chạy' : 'Tạm dừng'} · ${done}/${clips.length} cảnh · ${pct}%`, `${busyNow ? 'Running' : 'Paused'} · ${done}/${clips.length} scenes · ${pct}%`);
    }
    runHint.hidden = !live; $('restoreIdleHint').hidden = Boolean(live);
    let focusBox = null;
    $('restoreRuns').replaceChildren(...runs.map(({ id, list: everything }) => {
      const list = everything.filter(j => !isThumb(j)), thumb = everything.find(isThumb);
      const meta = stories[id] || {}, clips = list.filter(j => j.phase === 'clip'), done = list.filter(j => j.status === 'completed').length;
      const failed = list.some(j => ['failed', 'interrupted'].includes(j.status)), running = list.some(j => j.status === 'running');
      const allClips = clips.length > 0 && clips.every(j => j.status === 'completed');
      const building = info.busy && info.storyId === id, builtErr = info.error && info.storyId === id;
      const box = document.createElement('div'); box.className = 'restoreRun' + (meta.output ? ' done' : builtErr || failed ? ' error' : '');
      const top = document.createElement('div'); top.className = 'restoreRunTop';
      const title = document.createElement('strong'); title.textContent = meta.name || id;
      const count = document.createElement('span'); count.textContent = tr(`${clips.filter(j => j.status === 'completed').length}/${clips.length} cảnh`, `${clips.filter(j => j.status === 'completed').length}/${clips.length} scenes`);
      top.append(title, count);
      const bar = document.createElement('div'); bar.className = 'autoBar'; bar.setAttribute('role', 'progressbar');
      const fill = document.createElement('i'); fill.style.width = Math.round(100 * done / Math.max(1, list.length)) + '%'; bar.append(fill);
      const text = document.createElement('p'); text.className = 'restoreRunText';
      if (building) text.textContent = info.progress || tr('Đang dựng video…', 'Building the video…');
      else if (builtErr) { text.textContent = tr('Dựng video lỗi: ', 'Video build failed: ') + info.error; text.classList.add('warn'); }
      else if (meta.output) text.textContent = tr('Video hoàn chỉnh: ', 'Finished video: ') + base(meta.output);
      else if (failed) { text.textContent = tr('Có cảnh dở hoặc lỗi. Sửa rồi bấm «Tiếp tục hàng đợi»: các cảnh sau chỉ chạy khi cảnh trước đã xong.', 'A scene is unfinished or failed. Fix it and click “Continue queue”: later scenes only run after the earlier ones are done.'); text.classList.add('warn'); }
      else if (running || s.active || s.starting) text.textContent = list.some(j => j.provider === 'flow') ? tr('Đang tạo các cảnh nối tiếp nhau trên Google Flow…', 'Creating the connected scenes on Google Flow…') : tr('Đang tạo các cảnh nối tiếp nhau trên Muse…', 'Creating the connected scenes on Muse…');
      else if (allClips) text.textContent = tr('Đã đủ cảnh. Bấm «Dựng video» để dựng.', 'All scenes are ready. Click “Build video”.');
      else text.textContent = tr('Chờ chạy. Bấm «Chạy hàng đợi» ở dưới.', 'Waiting. Click “Run queue” below.');
      // Video xong: báo ngay (hộp thông báo + cuộn tới video) và cho xem thử ngay trong ô này.
      if (meta.builtAt) {
        if (builtSeen.has(id) && builtSeen.get(id) !== meta.builtAt) { toast(tr('Video đã dựng xong: ', 'Video is ready: ') + (meta.name || id)); focusBox = box; }
        builtSeen.set(id, meta.builtAt);
      } else builtSeen.set(id, 0);
      const thumbNow = thumb ? thumb.status : '';
      if (thumbSeen.has(id) && thumbSeen.get(id) !== 'completed' && thumbNow === 'completed') { toast(tr('Thumbnail 16:9 đã xong. Bấm «Lưu thumbnail…» để lưu về máy.', 'The 16:9 thumbnail is ready. Click “Save thumbnail…” to save it.')); focusBox = box; }
      thumbSeen.set(id, thumbNow);
      const extra = [];
      if (meta.output && !building) {
        const video = document.createElement('video'); video.className = 'restoreVideo'; video.controls = true; video.preload = 'metadata'; video.src = localFileUrl(meta.output);
        extra.push(video);
      }
      if (thumb) {
        const tbox = document.createElement('div'); tbox.className = 'restoreThumb';
        const note = document.createElement('p'); note.className = 'restoreRunText';
        if (thumb.status === 'completed' && thumb.output) {
          const img = document.createElement('img'); img.alt = tr('Ảnh thumbnail 16:9', '16:9 thumbnail'); img.src = localFileUrl(thumb.output); tbox.append(img);
          note.textContent = tr('Thumbnail 16:9: ', '16:9 thumbnail: ') + base(thumb.output);
        } else if (['failed', 'interrupted'].includes(thumb.status)) { note.textContent = tr('Thumbnail lỗi: ', 'Thumbnail failed: ') + (thumb.error || thumb.stageMessage || tr('chưa tạo được', 'could not be created')); note.classList.add('warn'); }
        else note.textContent = tr('Đang nhờ Muse vẽ thumbnail 16:9 từ ảnh gốc và khung cuối của video…', 'Asking Muse to draw the 16:9 thumbnail from the original photo and the last frame…');
        tbox.append(note); extra.push(tbox);
      }
      // Cảnh bị loại khỏi video (sai đồ vật / hành động): nói rõ cảnh nào, và nhắc dựng lại nếu video đang xem chưa phản ánh thay đổi.
      {
        const clipsAll = list.filter(j => j.phase === 'clip').sort((a, b) => (a.number || 0) - (b.number || 0));
        const left = (meta.excluded || []).map(Number).filter(n => clipsAll.some(j => Number(j.number) === n));
        const usedSig = clipsAll.filter(j => !left.includes(Number(j.number))).map(j => j.output).join('|');
        const stale = Boolean(meta.output && allClips && meta.clipSig && meta.clipSig !== usedSig);
        if (left.length || stale) {
          const note = document.createElement('p'); note.className = 'restoreRunText' + (stale ? ' warn' : '');
          note.textContent = (left.length ? tr('Đang bỏ khỏi video: cảnh ', 'Left out of the video: scene ') + left.join(', ') + '. ' : '') + (stale ? tr('Bấm «Dựng lại video» để áp dụng thay đổi.', 'Click “Rebuild video” to apply the change.') : '');
          extra.push(note);
        }
      }
      const actions = document.createElement('div'); actions.className = 'restoreRunActions';
      const busy = Boolean(s.active || s.starting), unfinished = list.some(j => ['pending', 'interrupted', 'failed'].includes(j.status));
      if (busy) {
        const stop = document.createElement('button'); stop.type = 'button'; stop.className = 'secondary';
        stop.textContent = tr('Dừng', 'Stop'); stop.disabled = Boolean(s.stopping);
        stop.onclick = async () => { const r = await call('stop'); if (r) { runsKey = ''; render(r); } };
        actions.append(stop);
      } else if (unfinished && !meta.output) {
        const go = document.createElement('button'); go.type = 'button'; go.className = 'primary';
        const started = list.some(j => j.startedAt || ['interrupted', 'failed', 'completed'].includes(j.status));
        go.textContent = started ? tr('Tạo tiếp', 'Continue') : tr('Chạy', 'Run');
        go.disabled = Boolean(s.stopping || s.merging || s.packaging || info.busy);
        go.onclick = async () => { const r = await call('start', { kind: 'restore' }); if (r) { runsKey = ''; render(r); } };
        actions.append(go);
      }
      if (allClips) {
        const build = document.createElement('button'); build.type = 'button'; build.className = 'secondary';
        build.textContent = meta.output ? tr('Dựng lại video', 'Rebuild video') : tr('Dựng video', 'Build video');
        build.disabled = Boolean(s.active || s.starting || info.busy);
        build.onclick = async () => { const r = await call('restoreBuild', { storyId: id, music }); if (r) { runsKey = ''; render(r); } };
        actions.append(build);
      }
      if (meta.output) {
        const saveBtn = document.createElement('button'); saveBtn.type = 'button'; saveBtn.className = 'primary';
        saveBtn.textContent = tr('Lưu video…', 'Save video…');
        saveBtn.onclick = async () => { const r = await call('restoreSave', { storyId: id }); if (r && r.file) toast(tr('Đã lưu video: ', 'Video saved: ') + r.file); };
        actions.append(saveBtn);
        const open = document.createElement('button'); open.type = 'button'; open.className = 'secondary';
        open.textContent = tr('Mở video', 'Show video'); open.onclick = () => call('restoreReveal', { storyId: id });
        actions.append(open);
        if (!busy && allClips && !(info.busy)) {
          const make = document.createElement('button'); make.type = 'button'; make.className = thumb && thumb.status === 'completed' ? 'secondary' : 'primary';
          make.textContent = !thumb ? tr('Tạo thumbnail 16:9', 'Create 16:9 thumbnail') : thumb.status === 'completed' ? tr('Tạo lại thumbnail', 'Redo thumbnail') : ['failed', 'interrupted'].includes(thumb.status) ? tr('Thử lại thumbnail', 'Retry thumbnail') : tr('Tạo thumbnail 16:9', 'Create 16:9 thumbnail');
          make.disabled = Boolean(s.stopping || s.merging || s.packaging);
          make.onclick = async () => { const r = await call('restoreThumb', { storyId: id }); if (r) { runsKey = ''; render(r); } };
          actions.append(make);
        }
        if (thumb && thumb.status === 'completed' && thumb.output) {
          const save = document.createElement('button'); save.type = 'button'; save.className = 'primary';
          save.textContent = tr('Lưu thumbnail…', 'Save thumbnail…');
          save.onclick = async () => { const r = await call('restoreThumbSave', { storyId: id }); if (r && r.file) toast(tr('Đã lưu thumbnail: ', 'Thumbnail saved: ') + r.file); };
          actions.append(save);
        }
      }
      const folder = document.createElement('button'); folder.type = 'button'; folder.className = 'secondary';
      folder.textContent = tr('Mở thư mục', 'Open folder'); folder.onclick = () => call('openOutput', { kind: 'restore' });
      actions.append(folder);
      // «Xóa»: bỏ video khỏi danh sách, tùy chọn xóa luôn file đã tự lưu về máy (chuyển vào Thùng rác).
      const del = document.createElement('button'); del.type = 'button'; del.className = 'secondary';
      del.textContent = tr('Xóa', 'Delete');
      del.disabled = Boolean(running || building || info.busy || s.stopping || s.merging || s.packaging);
      del.title = del.disabled ? tr('Dừng hàng đợi / chờ dựng xong rồi mới xóa được', 'Stop the queue or wait for the build to finish before deleting') : '';
      del.onclick = async () => {
        const pick = await askDelete({   // hộp xóa dùng chung (renderer.js): mặc định KHÔNG tick, file vào Thùng rác
          title: tr('Xóa video này?', 'Delete this video?'),
          text: tr(`«${meta.name || id}» sẽ bị bỏ khỏi danh sách, kể cả các cảnh và thumbnail của nó.`, `“${meta.name || id}” will be removed from the list, including its scenes and thumbnail.`),
          label: tr(`Xóa luôn file đã tự lưu về máy (thư mục DonNha/${id}: clip, ảnh, khung cuối, video đã dựng)`, `Also delete the files saved on this computer (folder DonNha/${id}: clips, images, last frames, built video)`),
          hint: tr('File được chuyển vào Thùng rác nên khôi phục được. Bản bạn đã bấm «Lưu video…» ra nơi khác không bị đụng tới.', 'Files go to the Recycle Bin, so they can be restored. Copies you saved elsewhere with “Save video…” are not touched.')
        });
        if (!pick) return;
        const r = await call('restoreRemove', { storyId: id, deleteFiles: pick.files });
        if (r) {
          runsKey = ''; render(r);
          toast(pick.files
            ? tr('Đã xóa video và chuyển file đã lưu vào Thùng rác.', 'Video deleted; its saved files were moved to the Recycle Bin.')
            : tr('Đã xóa video khỏi danh sách (file vẫn còn trong thư mục).', 'Video removed from the list (its files are still in the folder).'));
        }
      };
      actions.append(del);
      box.append(top, bar, text, ...extra, actions);
      return box;
    }));
    if (focusBox) focusBox.scrollIntoView({ block: 'nearest' });
  }

  // ---- khóa theo gói
  function renderLock(s) {
    const ok = Boolean(s.license && s.license.longTerm);
    $('restoreLock').hidden = ok; $('restoreBody').hidden = !ok;
    $('restoreLockText').textContent = tr('Bản dùng thử và gói 30 ngày không dùng được tab này. Nâng cấp lên gói Năm hoặc Vĩnh viễn rồi nhập key mới.', 'The trial and the 30-day plan cannot use this tab. Upgrade to the Year or Lifetime plan and enter the new key.');
  }

  function syncFlowFields(s) {
    const st = s.settings || {};
    if (document.activeElement !== $('flowProject') && !flowTimer) $('flowProject').value = st.flowProjectUrl || '';
    if (document.activeElement !== $('flowModel')) $('flowModel').value = ['lite', 'fast', 'quality'].includes(st.flowModel) ? st.flowModel : 'lite';
    if (document.activeElement !== $('flowParallel')) $('flowParallel').value = String(st.flowParallel || 3);
  }

  function render(s) {
    if (!s) return;
    if (shownLang !== lang()) { shownLang = lang(); fillSelects(); renderThemes(); syncTheme(); renderPhoto(); renderMusic(); runsKey = ''; }
    renderLock(s);
    syncFlowFields(s);
    renderCount();
    renderRuns(s);
    renderFlowHint(s);
  }

  // ---- Google Flow: lưu cài đặt, trạng thái cửa sổ Flow
  const FLOW_URL_RE = /^https:\/\/flow\.google\.com\/(?:[a-z-]+\/)?project\/[\w-]+/i;
  function renderFlowHint(s) {
    const open = Boolean(s && s.flow && s.flow.open);
    const url = $('flowProject').value.trim();
    let text;
    if (!url) text = tr('Bước 1: mở Flow, tạo một dự án trống, copy đường dẫn trên thanh địa chỉ rồi dán vào ô trên.', 'Step 1: open Flow, create an empty project, copy its address and paste it above.');
    else if (!FLOW_URL_RE.test(url)) text = tr('Đường dẫn phải dạng https://flow.google.com/project/…', 'The address must look like https://flow.google.com/project/…');
    else if (!open) text = tr('Bước 2: bấm «Mở Flow để đăng nhập Google» (chỉ cần đăng nhập một lần), rồi quay lại đây bấm «Tạo và chạy tự động». Nên thử 1–2 cảnh trước.', 'Step 2: click “Open Flow to sign in to Google” (once only), then come back and press “Create and run automatically”. Try 1–2 scenes first.');
    else text = tr('Cửa sổ Flow đang mở. Đừng đóng cửa sổ đó khi đang chạy; dùng máy bình thường được.', 'The Flow window is open. Do not close it while running; you can keep using the computer.');
    $('flowHint').textContent = text;
    $('flowOpen').disabled = !FLOW_URL_RE.test(url) || Boolean(s && s.flow && s.flow.opening);
  }
  let flowTimer = 0;
  const flowForm = () => ({ flowProjectUrl: $('flowProject').value.trim(), flowModel: $('flowModel').value, flowParallel: Number($('flowParallel').value) });
  async function saveFlow() {
    const data = flowForm();
    if (data.flowProjectUrl && !FLOW_URL_RE.test(data.flowProjectUrl)) { renderFlowHint(); return false; }
    try { const fresh = await call('flowSettings', data); renderFlowHint(fresh || undefined); return true; }
    catch (e) { toast(String((e && e.message) || e)); return false; }
  }
  const saveFlowSoon = () => { clearTimeout(flowTimer); flowTimer = setTimeout(() => { flowTimer = 0; saveFlow(); }, 500); };

  // ---- khởi tạo
  fillSelects();
  $('restoreAspect').value = ['16:9', '9:16'].includes(saved.aspect) ? saved.aspect : '16:9';
  $('restoreCamera').value = saved.camera === 'fixed' ? 'fixed' : 'varied';
  $('restorePlace').value = saved.place || '';
  $('restorePerson').checked = saved.person !== false;
  $('restoreProvider').value = P.PROVIDERS.includes(saved.provider) ? saved.provider : 'muse';
  $('restoreWho').value = P.WHO.includes(saved.who) ? saved.who : 'female';
  $('restorePersonDesc').value = saved.personDesc || '';
  $('restoreLight').value = saved.light || '';
  $('restoreAnchor').checked = Boolean(saved.anchor);
  $('restoreFaceless').checked = Boolean(saved.faceless);
  $('restoreCustom').value = saved.custom || '';
  $('restoreAuto').checked = saved.auto !== false;
  shownLang = lang();
  renderThemes(); syncTheme(); renderPhoto(); renderMusic(); renderCount();

  for (const id of ['restoreProvider', 'restoreMinutes', 'restoreParallel', 'restoreSecs', 'restoreAspect', 'restoreCamera', 'restorePerson', 'restoreWho', 'restoreFaceless', 'restoreAnchor', 'restoreAuto']) $(id).onchange = () => { remember(); renderCount(); };
  for (const id of ['restorePlace', 'restorePersonDesc', 'restoreLight', 'restoreCustom']) $(id).oninput = () => { remember(); renderCount(); };
  $('restoreProvider').addEventListener('change', renderPhoto);
  $('flowProject').oninput = () => { renderFlowHint(); saveFlowSoon(); };
  $('flowProject').onchange = () => { clearTimeout(flowTimer); flowTimer = 0; saveFlow(); };
  for (const id of ['flowModel', 'flowParallel']) $(id).onchange = async () => { await saveFlow(); renderCount(); };
  $('flowOpen').onclick = async () => {
    if (!(await saveFlow())) return;
    $('flowOpen').disabled = true;
    try { const fresh = await call('flowOpen'); if (fresh) render(fresh); } catch (e) { toast(String((e && e.message) || e)); } finally { renderFlowHint(); }
  };
  $('restorePhoto').onclick = async () => { const sourceTheme = theme, list = await call('images', { multiple: false }); if (sourceTheme === theme && list && list[0]) { photo = list[0]; renderPhoto(); renderCount(); } };
  $('restorePortrait').onclick = async () => {
    const kind = theme, files = await call('images', { multiple: false });
    if (theme !== kind || !files?.[0]) return;
    portrait = files[0];
    $('restorePerson').checked = true;
    $('restoreFaceless').checked = false;
    remember();syncTheme();renderCount();
  };
  $('restorePortraitClear').onclick = () => { portrait = ''; renderCount(); };
  $('restorePhotoClear').onclick = () => { photo = ''; renderPhoto(); renderCount(); };
  $('restoreMusic').onclick = async () => { const file = await call('chooseMusic'); if (file) { music = file; renderMusic(); } };
  $('restoreMusicClear').onclick = () => { music = ''; renderMusic(); };
  $('restoreKey').onclick = () => $('licenseDialog').showModal();
  $('restoreCreate').onclick = create;

  window.restoreUi = { render };
})();
