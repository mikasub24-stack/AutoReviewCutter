// Giao diện tab «Bản đồ lịch sử»: gõ chủ đề → Muse soạn kịch bản (tiếng Anh, Đức, Pháp hoặc Nga) → (xem, sửa được) → dựng video bản đồ động có giọng đọc + nhạc.
// Phụ thuộc renderer.js (call, toast, localFileUrl, askDelete, el) và maphist-geo/plan/draw.js.
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const Plan = window.maphistPlan, Geo = window.maphistGeo, Draw = window.maphistDraw;
  const KEY = 'museStudio.maphist';
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch { saved = {}; }
  const persist = () => { try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* không lưu được thì thôi */ } };
  const base = file => String(file || '').split(/[\\/]/).pop();
  // Thông báo sau khi tạo thumbnail: nói rõ ra kiểu nào và có chân dung hay không để người dùng biết ngay bản đang chạy có kiểu mới.
  const thumbMessage = r => {
    const style = { atlas:'«Bản đồ nổi bật»', zoom:'«Phóng gần, mũi tên dài»', campaign: '«Chiến dịch» (bản đồ + mũi tên + câu hỏi)', clash: '«Đối đầu» (hai phe)', beforeafter: '«Trước / Sau»' }[r.style] || '';
    const head = (r.again ? 'Đã tạo lại thumbnail (lần ' + ((r.variant || 0) + 1) + ')' : 'Đã tạo thumbnail') + ' 1920×1080' + (style ? ' kiểu ' + style : '');
    const who = r.figure ? String(r.figure).split(',')[0] : 'nhân vật';
    if (r.portrait && r.again && !r.newPortrait) return head + ', chân dung ' + who + (r.note ? '. ' + r.note : ' (dùng lại ảnh cũ).');
    if (r.portrait) return head + ', ' + (r.again ? 'chân dung ' + who + ' MỚI do Muse vẽ.' : 'có chân dung ' + who + ' do Muse vẽ.');
    return head + (r.note ? '. ' + r.note : '.');
  };
  const MINUTES = Plan.LENGTHS;
  const fillMode = (select, val) => {
    select.replaceChildren(...Object.entries(Plan.STORY_MODES).map(([id,m]) => Object.assign(document.createElement('option'),{value:id,textContent:m.label})));
    select.value=Plan.storyModeOf(val);
  };
  const themeOf = v => (Plan.THEMES || []).includes(v) ? v : 'cartoon';   // kiểu hình video: cartoon | classic | docu
  const CATS = Plan.CATEGORIES;
  const FORMATS = Plan.VIDEO_FORMATS;
  const activeFormat = () => Plan.isVideoFormat($('mapStoryMode').value) ? $('mapStoryMode').value : 'borders';
  const ALL_TOPICS = [...new Set([...CATS.flatMap(c=>c.topics), ...Object.values(FORMATS).flatMap(c=>c.topics)])];
  const live = Object.assign(document.createElement('img'), { className: 'restoreLive', alt: 'Khung hình đang vẽ' });
  let liveAt = 0, thumbBusy = '', titlesBusy = '', advancedShown = false, shownVoiceKey = '', runsKey = '', listening = false, audio = null, lastState = null, music = saved.music || '';
  const node = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  const button = (text, cls, onclick, disabled) => { const b = node('button', cls, text); b.type = 'button'; b.disabled = Boolean(disabled); b.onclick = onclick; return b; };
  const refresh = async () => { runsKey = ''; const st = await call('state'); if (st) render(st); };

  // ---- ô chọn tĩnh + cấu hình
  function fillSelects() {
    $('mapMinutes').replaceChildren(...MINUTES.map(m => { const o = document.createElement('option'); o.value = String(m); o.textContent = `${m} phút`; return o; }));
    $('mapMinutes').value = MINUTES.includes(Number(saved.minutes)) ? String(saved.minutes) : String(Plan.DEFAULT_MINUTES);
    $('mapLang').replaceChildren(...Plan.LANGUAGES.map(l => { const o = document.createElement('option'); o.value = l.id; o.textContent = `${l.label} (${l.vi})`; return o; }));
    $('mapLang').value = Plan.langOf(saved.language).id;
  }
  // Ngôn ngữ video (en/de/fr/ru): quyết định ngôn ngữ kịch bản, giọng đọc, chữ trên video và gói đăng YouTube.
  const lang = () => Plan.langOf($('mapLang').value).id;
  const HINTS = {
    en: 'Lời đọc và chữ trên video luôn bằng tiếng Anh (làm cho khán giả nước ngoài). Cần có mạng lúc đọc.',
    de: 'Lời đọc và chữ trên video bằng tiếng Đức (làm cho khán giả nói tiếng Đức). Cần có mạng lúc đọc.',
    fr: 'Lời đọc và chữ trên video bằng tiếng Pháp (làm cho khán giả nói tiếng Pháp). Cần có mạng lúc đọc.',
    ru: 'Lời đọc và chữ trên video bằng tiếng Nga (làm cho khán giả nói tiếng Nga). Cần có mạng lúc đọc.',
  };
  const tempo = () => Math.min(1.2, Math.max(0.8, Number($('mapTempo').value) || 1));
  const musicVolume = () => Plan.options({ musicVolume: $('mapMusicVol').value }).musicVolume;
  const workers = () => Math.min(16, Math.max(0, Math.round(Number($('mapWorkers').value) || 0)));
  const config = () => Plan.options({ topic: $('mapTopic').value, category: FORMATS[activeFormat()].kind, country: $('mapCountry').value, minutes: $('mapMinutes').value, language: lang(), theme: $('mapTheme').value, storyMode: $('mapStoryMode').value, aspect: $('mapAspect').value, chibi: $('mapChibi').value, photos: $('mapPhotos').value });
  function renderCount() {
    const c = config(), n = Plan.eraCount(c.minutes);
    const formatHint = {
      migration:'Theo một cộng đồng: vì sao rời đi, đi qua đâu, đổi phương tiện lúc nào, rồi đến hoặc định cư ở đâu.',
      trade:'Kể kinh tế qua một mặt hàng: nơi xuất phát, chỗ trung chuyển, chợ hoặc cảng nhận và điều thay đổi ở đó.'
    };
    $('mapModeHint').textContent = formatHint[c.storyMode] || Plan.STORY_MODES[c.storyMode].hint;
    $('mapCount').textContent = `Video khoảng ${c.minutes} phút = khoảng ${n} giai đoạn (mỗi giai đoạn ~${Plan.ERA_SECONDS} giây). Dựng trên máy bạn: khoảng ${Math.max(2, Math.round(c.minutes * 1.8))}–${Math.max(4, Math.round(c.minutes * 3.5))} phút tùy cấu hình máy (có card đồ họa thì nhanh hơn).`;
  }
  // ---- nhóm chủ đề (thẻ có khung video mẫu) + đề tài gợi ý bằng chữ của nhóm đang chọn
  function renderGroups() {
    const box = $('mapGroups');
    if (!box.childElementCount) {
      box.append(...Object.entries(FORMATS).map(([id,c]) => {
        const card = button('', 'groupCard', () => pickGroup(id)), img = document.createElement('img');
        card.dataset.group = id; img.src = 'assets/maphist/formats/' + id + '.svg'; img.alt = ''; img.width = 400; img.height = 225;
        card.append(img, node('strong', 'groupName', c.label), node('span', 'groupDesc', c.hint));
        return card;
      }));
    }
    for (const card of box.children) { const on = card.dataset.group === activeFormat(); card.classList.toggle('active', on); card.setAttribute('aria-pressed', String(on)); }
  }
  function renderTopics() {
    const box = $('mapTopics'), cur = $('mapTopic').value.trim(), group = FORMATS[activeFormat()];
    const list = $('mapTopicList');
    if (!list.childElementCount) list.replaceChildren(...ALL_TOPICS.map(t => Object.assign(node('option'),{value:t})));
    const chips = group.topics.map(t => {
      const b = button(t, 'topicChip' + (t === cur ? ' active' : ''), () => pickTopic(t)); b.dataset.topic = t;return b;
    });
    box.replaceChildren(node('span', 'hint', `Gợi ý đề tài cho «${group.label}»:`), ...chips);
    $('mapCreate').textContent = cur ? 'Làm video bản đồ' : `Muse chọn đề tài «${group.label}» và làm video`;
  }
  function pickGroup(id) {
    $('mapStoryMode').value = id;
    remember(); renderGroups(); renderTopics(); renderCount();
  }
  function pickTopic(t) { $('mapTopic').value = t; remember(); renderTopics(); renderCount(); }
  function renderMusic() {
    $('mapMusicName').textContent = music ? 'Nhạc nền: ' + base(music) : 'Không nhạc nền (chỉ có giọng đọc).';
    $('mapMusicClear').hidden = !music;
  }

  // ---- giọng đọc theo ngôn ngữ video (giọng Microsoft miễn phí, dùng chung bộ làm giọng của Muse Studio)
  function voiceChoices(v, id = lang()) {
    const list = [...(v.edgeVoices || [])].filter(x => x.lang === id || x.lang === '*');
    list.sort((a, b) => (b.lang === id) - (a.lang === id));
    return list;
  }
  // Giọng gửi kèm khi dựng lại một video đã có: chỉ khi ô giọng đang đúng ngôn ngữ của video đó, không thì để máy dùng giọng cũ của video.
  const voiceFor = meta => (Plan.langOf(meta && meta.language).id === lang() ? { voice: $('mapVoice').value } : {});
  function renderVoice(s) {
    const v = (s && s.story && s.story.voice) || {}, ready = v.ready || {};
    const choices = voiceChoices(v), key = lang() + ':' + choices.map(x => x.id).join(',');
    const select = $('mapVoice');
    if (key !== shownVoiceKey) {
      shownVoiceKey = key;
      select.replaceChildren(...(choices.length ? choices.map(x => { const o = document.createElement('option'); o.value = x.id; o.textContent = x.name; return o; }) : [Object.assign(document.createElement('option'), { value: '', textContent: 'Chưa có giọng' })]));
      const pick = choices.find(x => x.id === ((saved.voices || {})[lang()] || (lang() === 'en' ? saved.voice : ''))) || choices.find(x => x.id === Plan.langOf(lang()).voice) || choices[0];
      select.value = pick ? pick.id : '';
    }
    select.disabled = !choices.length;
    $('mapListen').disabled = listening || !ready.edge || !choices.length || Boolean(v.setupBusy);
    $('mapListen').textContent = listening ? 'Đang tạo giọng…' : '▶ Nghe thử giọng';
    $('mapSetup').disabled = Boolean(v.setupBusy);
    $('mapSetup').textContent = v.setupBusy ? 'Đang cài giọng…' : ready.edge ? 'Cài lại giọng miễn phí' : 'Cài giọng miễn phí';
    let info;
    if (v.setupBusy) info = v.setupMessage || 'Đang cài giọng…';
    else if (v.setupError) info = v.setupError;
    else if (!ready.edge) info = 'Chưa cài giọng Microsoft. Bấm «Cài giọng miễn phí» (cần Python 3.10–3.13 trên máy và có mạng), đợi cài xong rồi làm video.';
    else info = HINTS[lang()];
    $('mapVoiceInfo').textContent = info;
    if (v.ready && !ready.edge && !advancedShown) { advancedShown = true; $('mapAdvanced').open = true; }
  }

  // ---- khóa theo gói
  function renderLock(s) {
    const ok = Boolean(s.license && s.license.longTerm);
    $('mapLock').hidden = ok; $('mapBody').hidden = !ok;
    $('mapLockText').textContent = 'Bản dùng thử và gói 30 ngày không dùng được tab này. Nâng cấp lên gói Năm hoặc Vĩnh viễn rồi nhập key mới.';
  }

  // ---- danh sách video
  const STATUS = { writing: 'Đang soạn kịch bản', draft: 'Kịch bản chưa xong', script: 'Kịch bản đã sẵn sàng', building: 'Đang dựng video', done: 'Đã dựng xong' };
  function runsOf(s) {
    const runs = (s.maphist && s.maphist.runs) || {};
    return Object.entries(runs).map(([id, meta]) => ({ id, meta })).sort((a, b) => (b.meta.createdAt || 0) - (a.meta.createdAt || 0));
  }
  // Tiêu đề đăng YouTube: luôn hiện ngay dưới video đã dựng xong, có nút sao chép; mô tả (có chương) và thẻ ở mục bên dưới.
  function copyButton(label, value, done) {
    return button(label, 'secondary', async () => {
      try { await navigator.clipboard.writeText(value); toast(done); } catch { toast('Không sao chép được. Hãy chọn chữ rồi nhấn Ctrl+C.'); }
    });
  }
  const publishAsked = new Set();
  const foldOpen = new Map();   // khung đăng YouTube đang mở hay thu gọn theo từng video: giữ nguyên khi danh sách vẽ lại
  function publishBox(meta, id) {
    const p = meta.publish, title = (p && p.title) || meta.title || meta.name || '', box = node('div', 'publishBox');
    // Video cũ chưa có gói đăng: nhờ máy lập từ kịch bản (tiêu đề đúng như trên video, không phải tên dự án).
    if ((!p || !p.titles) && id && !publishAsked.has(id)) { publishAsked.add(id); call('mapPublish', { runId: id }).then(r => { if (r) refresh(); }); }
    const input = node('input', 'publishTitle'); input.type = 'text'; input.readOnly = true; input.value = title; input.onfocus = () => input.select();
    const row = node('div', 'publishRow'); row.append(input, copyButton('Sao chép tiêu đề', title, 'Đã sao chép tiêu đề.'));
    const whole = node('details', 'publishWhole'), head = node('summary', 'publishHead', 'Thông tin đăng YouTube (đúng như trên video)'), body = node('div', 'publishBody');
    whole.open = foldOpen.has(id) ? foldOpen.get(id) : true;
    head.addEventListener('click', () => foldOpen.set(id, !whole.open));   // ghi ngay lúc bấm (trước khi trình duyệt đổi trạng thái); sự kiện toggle đến muộn hơn một nhịp
    whole.addEventListener('toggle', () => foldOpen.set(id, whole.open));
    whole.append(head, body); box.append(whole);
    body.append(row);
    // Tiêu đề gợi ý khác (kiểu các kênh bản đồ hay được xem): chọn một cái rồi dán lúc đăng, không cần dựng lại video.
    if (p && p.titles && p.titles.length) {
      const ideas = node('div', 'publishIdeas');
      ideas.append(node('small', 'hint', 'Tiêu đề gợi ý khác để đăng (chọn cái bạn thích, bấm Sao chép):'));
      for (const t of p.titles) { const inp = node('input', 'publishIdea'); inp.type = 'text'; inp.readOnly = true; inp.value = t; inp.onfocus = () => inp.select(); const r = node('div', 'publishRow'); r.append(inp, copyButton('Sao chép', t, 'Đã sao chép tiêu đề gợi ý.')); ideas.append(r); }
      body.append(ideas);
    }
    // 10 tiêu đề hút nhấp do Muse viết (mỗi cái kèm nghĩa tiếng Việt, có nhãn «hút view nhất» và «chính xác nhất», kèm lý do). Video cũ bấm nút để Muse viết.
    {
      const tl = meta.titleList, box2 = node('div', 'publishIdeas');
      if (tl && tl.titles && tl.titles.length) {
        box2.append(node('small', 'hint', `Muse viết ${tl.titles.length} tiêu đề hút nhấp (bấm Sao chép cái bạn chọn):`));
        tl.titles.forEach((x, i) => {
          const n = i + 1, card = node('div', 'publishCard'), inp = node('input', 'publishIdea'), r = node('div', 'publishRow');
          card.style.cssText = 'margin:6px 0;padding:6px 8px;border-radius:8px;' + (n === tl.best ? 'border:1px solid #2fb98f;background:rgba(47,185,143,.10);' : 'border:1px solid rgba(255,255,255,.10);');
          inp.type = 'text'; inp.readOnly = true; inp.value = x.t; inp.onfocus = () => inp.select();
          r.append(inp, copyButton('Sao chép', x.t, 'Đã sao chép tiêu đề.'));
          card.append(r);
          const tags = [n === tl.best ? 'Đề xuất: hút view nhất' : '', n === tl.safe && n !== tl.best ? 'Chính xác lịch sử nhất' : ''].filter(Boolean);
          if (tags.length) { const b = node('small', 'hint', tags.join(' · ')); b.style.cssText = 'color:#2fb98f;font-weight:600;'; card.append(b); }
          if (x.vi) card.append(node('small', 'hint', x.vi));
          if (x.why) card.append(node('small', 'hint', '→ ' + x.why));
          box2.append(card);
        });
        if (tl.reason) box2.append(node('small', 'hint', tl.reason));
      } else box2.append(node('small', 'hint', 'Tiêu đề do máy ghép chỉ để tham khảo. Muốn tiêu đề dài, cụ thể, hút nhấp như ChatGPT viết: bấm nút dưới để Muse viết 10 tiêu đề (kèm nghĩa tiếng Việt và cái nên chọn).'));
      const done = meta.status === 'done' || meta.status === 'script';
      if (done && id) box2.append(button(titlesBusy === id ? 'Muse đang viết tiêu đề…' : tl ? 'Viết lại 10 tiêu đề' : 'Muse viết 10 tiêu đề hút nhấp', 'secondary', async () => {
        titlesBusy = id; runsKey = ''; render(lastState);
        try { const r = await call('mapTitles', { runId: id }); if (r) toast('Muse đã viết 10 tiêu đề. Xem trong khung «Thông tin đăng YouTube».'); }
        finally { titlesBusy = ''; await refresh(); }
      }, Boolean(titlesBusy)));
      body.append(box2);
    }
    if (p) {
      const more = node('details', 'publishMore'), desc = node('textarea', 'publishDesc'), tags = node('textarea', 'publishTags');
      desc.readOnly = true; desc.rows = 9; desc.value = p.description || ''; tags.readOnly = true; tags.rows = 2; tags.value = (p.tags || []).join(', ');
      more.append(node('summary', '', 'Mô tả (có chương, đã gồm hashtag) và thẻ'), desc, copyButton('Sao chép mô tả', desc.value, 'Đã sao chép mô tả.'));
      if ((p.hashtags || []).length) more.append(node('small', 'hint', `${p.hashtags.length} hashtag đã nằm cuối mô tả; 3 cái đầu hiện ngay trên tiêu đề video.`));
      more.append(tags, copyButton('Sao chép thẻ', tags.value, 'Đã sao chép thẻ.'));
      body.append(more);
      if (p.partial) body.append(node('small', 'hint', 'Video này dựng bằng bản cũ nên chưa có chương (mô tả và thẻ lập từ kịch bản). Bấm «Dựng lại» để có chương đúng giờ.'));
      else if (meta.publishFile) body.append(node('small', 'hint', 'Cả ba đã được lưu trong file tieu-de-youtube.txt cạnh video (bấm «Mở video» để tới thư mục).'));
    } else body.append(node('small', 'hint', 'Đang lập mô tả và thẻ từ kịch bản…'));
    if (title.length > 70) body.append(node('small', 'hint', 'Tiêu đề hơi dài: YouTube thường chỉ hiện khoảng 60–70 ký tự. Muốn gọn hơn, bấm «Xem và sửa kịch bản», sửa tiêu đề rồi «Dựng lại» (tiêu đề trên video và tiêu đề đăng luôn khớp nhau).'));
    return box;
  }
  function renderRuns(s) {
    const info = s.maphist || {}, runs = runsOf(s), write = info.write || {}, build = info.build || {};
    const key = JSON.stringify([Boolean(s.active), Boolean(s.starting), Boolean(s.merging), info.busy, info.phase, info.progress, info.error, info.runId, write.progress, write.done, write.total, build.progress, build.done, build.total, build.previewAt || 0,
      thumbBusy, runs.map(r => [r.id, r.meta.status || '', r.meta.output || '', r.meta.builtAt || 0, r.meta.error || '', r.meta.name || '', r.meta.thumb || '', r.meta.thumbAt || 0, r.meta.publish ? 1 : 0, r.meta.titleList ? r.meta.titleList.at : 0, titlesBusy === r.id ? 1 : 0])]);
    if (key === runsKey) return;
    runsKey = key;
    const hint = $('mapRunHint');
    if (info.busy && info.phase === 'write') hint.textContent = `Đang soạn kịch bản · ${write.done || 0}/${write.total || '?'} giai đoạn`;
    else if (info.busy && info.phase === 'build') hint.textContent = build.total ? `Đang dựng video · ${Math.round(100 * (build.done || 0) / build.total)}%` : 'Đang dựng video';
    hint.hidden = !info.busy; $('mapIdleHint').hidden = Boolean(info.busy);
    $('mapRuns').replaceChildren(...runs.map(({ id, meta }) => {
      const mine = info.runId === id, writing = mine && info.busy && info.phase === 'write', building = mine && info.busy && info.phase === 'build';
      const err = !info.busy && mine && info.error ? info.error : meta.error || '';
      const box = node('div', 'restoreRun' + (meta.status === 'done' ? ' done' : err ? ' error' : ''));
      const top = node('div', 'restoreRunTop'), title = node('strong', '', meta.name || id);
      top.append(title, node('span', '', writing ? 'Đang soạn kịch bản' : building ? 'Đang dựng video' : (STATUS[meta.status] || '') + (meta.eras ? ` · ${meta.eras} giai đoạn` : '') + (meta.seconds ? ` · ${Math.floor(meta.seconds / 60)}:${String(meta.seconds % 60).padStart(2, '0')}` : '')));
      const bar = node('div', 'autoBar'); bar.setAttribute('role', 'progressbar');
      const fill = document.createElement('i');
      const pct = writing ? (write.done || 0) / Math.max(1, write.total || 1) : building ? (build.done || 0) / Math.max(1, build.total || 1) : meta.status === 'done' ? 1 : 0;
      fill.style.width = Math.round(100 * pct) + '%'; bar.append(fill);
      const text = node('p', 'restoreRunText');
      if (writing) text.textContent = write.progress || info.progress || 'Muse đang soạn kịch bản…';
      else if (building) text.textContent = (build.busy ? build.progress : '') || info.progress || 'Đang dựng video…';
      else if (err) { text.textContent = err; text.classList.add('warn'); }
      else if (meta.status === 'done') text.textContent = 'Video hoàn chỉnh: ' + base(meta.output) + '.';
      else if (meta.status === 'draft') { text.textContent = 'Kịch bản chưa soạn xong. Bấm «Viết tiếp» để Muse làm tiếp từ chỗ dở (phần đã soạn được giữ lại).'; text.classList.add('warn'); }
      else if (meta.status === 'script') text.textContent = 'Kịch bản đã sẵn sàng. Bấm «Xem và sửa kịch bản» để kiểm tra, hoặc «Dựng video» để làm luôn.';
      const extra = [];
      // Vẽ tới đâu hiện tới đó: khung hình vừa vẽ xong (một thẻ img dùng lại, đổi nguồn khi có khung mới nên không nháy).
      if (building && build.preview) { if (liveAt !== build.previewAt) { live.src = localFileUrl(build.preview); liveAt = build.previewAt; } extra.push(live); } else liveAt = 0;
      if (meta.output && meta.status === 'done' && !building) extra.push(publishBox(meta, id));
      if (meta.output && meta.status === 'done' && !building) { const video = node('video', 'restoreVideo'); video.controls = true; video.preload = 'metadata'; video.src = localFileUrl(meta.output); extra.push(video); }
      if (meta.thumb && meta.status === 'done' && !building) { const img = node('img', 'restoreThumb'); img.alt = 'Thumbnail 16:9'; img.src = localFileUrl(meta.thumb) + '?v=' + (meta.thumbAt || 0); extra.push(img); }
      const actions = node('div', 'restoreRunActions');
      const busy = Boolean(info.busy || s.active || s.starting || s.merging || s.packaging);
      if (writing || building) actions.append(button(writing ? 'Dừng soạn' : 'Dừng dựng', 'secondary', async () => { const r = await call('mapCancel'); if (r) { runsKey = ''; render(r); } }));
      else {
        if (meta.status === 'draft') actions.append(button('Viết tiếp', 'primary', async () => { const r = await call('mapMake', { resumeId: id, auto: $('mapAuto').checked, ...voiceFor(meta) }); if (r) await refresh(); }, busy));
        if (['script', 'done'].includes(meta.status)) {
          actions.append(button(meta.status === 'done' ? 'Dựng lại' : 'Dựng video', meta.status === 'done' ? 'secondary' : 'primary', async () => {
            const r = await call('mapRender', { runId: id, ...voiceFor(meta), tempo: tempo(), music, musicVolume: musicVolume(), workers: workers(), chibi: $('mapChibi').value, photos: $('mapPhotos').value });
            if (r) await refresh();
          }, busy));
          actions.append(button('Xem và sửa kịch bản', 'secondary', () => openEditor(id), busy));
        }
        if (meta.status === 'done') {
          actions.append(button('Lưu video…', 'primary', async () => { const r = await call('mapSave', { runId: id }); if (r && r.file) toast('Đã lưu video: ' + r.file); }));
          actions.append(button('Mở video', 'secondary', () => call('mapReveal', { runId: id })));
          const makeThumb = (style='') => async () => {
            thumbBusy = id; runsKey = ''; render(lastState);
            if (style==='zoom') toast('Đang làm thumb phóng gần. Không dựng lại video hoặc tạo chân dung mới.');
            else if (meta.thumb) toast('Đang tạo lại thumbnail: đổi bố cục và thử vẽ chân dung mới nếu có nhân vật. Ảnh cũ giữ nguyên tới khi xong.');
            try { const r = await call('mapThumb', { runId: id, ...(style ? { style } : {}) }); if (r) toast(thumbMessage(r)); }
            finally { thumbBusy = ''; await refresh(); }
          };
          actions.append(button(thumbBusy === id ? 'Đang tạo thumbnail…' : meta.thumb ? 'Tạo lại thumbnail' : 'Tạo thumbnail 16:9', 'secondary', makeThumb(), busy || Boolean(thumbBusy)),
            button('Thumb bản đồ nổi bật', 'secondary', makeThumb('atlas'), busy || Boolean(thumbBusy)),
            button('Thumb phóng gần', 'secondary', makeThumb('zoom'), busy || Boolean(thumbBusy)));
          if (meta.thumb) actions.append(button('Lưu thumbnail…', 'primary', async () => { const r = await call('mapSave', { runId: id, thumb: true }); if (r && r.file) toast('Đã lưu thumbnail: ' + r.file); }), button('Mở thumbnail', 'secondary', () => call('mapReveal', { runId: id, thumb: true })));
        } else actions.append(button('Mở thư mục', 'secondary', () => call('mapReveal', { runId: id })));
        const del = button('Xóa', 'secondary', async () => {
          const pick = await askDelete({
            title: 'Xóa video bản đồ này?',
            text: `«${meta.name || id}» sẽ bị bỏ khỏi danh sách.`,
            label: `Xóa luôn file đã lưu về máy (thư mục BanDo/${id}: kịch bản, lời đọc, video)`,
            hint: 'File được chuyển vào Thùng rác nên khôi phục được. Bản bạn đã bấm «Lưu video…» ra nơi khác không bị đụng tới.'
          });
          if (!pick) return;
          const r = await call('mapRemove', { runId: id, deleteFiles: pick.files });
          if (r) { runsKey = ''; render(r); toast(pick.files ? 'Đã xóa video và chuyển file đã lưu vào Thùng rác.' : 'Đã xóa video khỏi danh sách (file vẫn còn trong thư mục).'); }
        });   // xóa video cũ được cả khi đang làm video mới (video đang chạy thì hiện «Dừng», không có nút Xóa)
        actions.append(del);
      }
      box.append(top, bar, text, ...extra, actions);
      return box;
    }));
  }

  // ---- tạo video
  async function create() {
    const c = config();
    const bad = Plan.problems(c);
    if (bad.length) { toast(bad[0]); $('mapTopic').focus(); return; }
    $('mapCreate').disabled = true;
    try {
      const fresh = await call('mapMake', { topic: c.topic, category: c.category, country: c.country, minutes: c.minutes, language: c.language, theme: c.theme, storyMode: c.storyMode, aspect: c.aspect, chibi: c.chibi, photos: c.photos, voice: $('mapVoice').value, tempo: tempo(), music, musicVolume: musicVolume(), workers: workers(), auto: $('mapAuto').checked });
      if (fresh) {
        $('mapForm').open = false;
        toast(!c.topic ? 'Muse đang chọn chủ đề và soạn kịch bản. Tên video sẽ hiện ở danh sách ngay khi có dàn ý.' : $('mapAuto').checked ? 'Muse đang soạn kịch bản. Các bước sau (vẽ bản đồ, giọng đọc, nhạc) tự chạy, bạn không cần bấm gì thêm.' : 'Muse đang soạn kịch bản. Xong bạn bấm «Xem và sửa kịch bản» để kiểm tra rồi mới dựng.');
        await refresh();
      }
    } finally { $('mapCreate').disabled = Boolean(lastState && createBlocked(lastState)); }
  }

  // ---- trình xem và sửa kịch bản
  let edit = null, geoCache = null, previewDraw = null, previewRAF = 0, previewToken = 0, previewEra = -1;
  async function loadGeo() {
    if (geoCache) return geoCache;
    const raw = await call('mapGeo');
    if (!raw) return null;
    geoCache = Geo.build(raw);
    return geoCache;
  }
  const textInput = (value, placeholder, onChange, cls) => { const i = node('input', cls || ''); i.type = 'text'; i.value = value == null ? '' : value; i.placeholder = placeholder || ''; i.maxLength = 400; i.oninput = () => onChange(i.value); return i; };
  const field = (label, control) => { const l = node('label', 'mapField'); l.append(node('span', '', label), control); return l; };
  function eraCard(era, i) {
    const card = node('details', 'mapEra');
    const head = node('summary', '', ''), refreshHead = () => { head.textContent = `${i + 1}. ${Plan.yearLabel(era.year, edit.script.lang)} · ${era.title || '(chưa có tên)'}`; };
    refreshHead(); card.append(head);
    const row = node('div', 'mapRow');
    const year = node('input'); year.type = 'number'; year.value = era.year; year.oninput = () => { const n = Number(year.value); if (Number.isFinite(n)) era.year = Math.round(n); refreshHead(); };
    const pop = node('input'); pop.type = 'number'; pop.min = '0'; pop.value = era.population || ''; pop.oninput = () => { era.population = Math.max(0, Number(pop.value) || 0); };
    row.append(field('Năm (số âm = trước Công nguyên)', year), field('Tên giai đoạn', textInput(era.title, '', v => { era.title = v; refreshHead(); })), field('Dân số (người, bỏ trống nếu không rõ)', pop));
    card.append(row, field('Câu chữ trên thẻ (ngắn)', textInput(era.caption, '', v => { era.caption = v; })));
    // cảnh minh hoạ có người chèn giữa giai đoạn (để trống = tự chọn theo biểu tượng và ký hiệu của giai đoạn)
    const SCENE_NAMES = { voyage: 'Tàu ra khơi', arrival: 'Tàu cập bến', battle: 'Trận đánh', court: 'Vua và triều đình', market: 'Chợ, thương mại', build: 'Xây dựng', volcano: 'Núi lửa, thiên tai' };
    const scene = node('select'); for (const [v, label] of [['', 'Tự chọn theo nội dung'], ['none', 'Không chèn cảnh'], ...Plan.SCENES.map(k => [k, SCENE_NAMES[k]])]) { const o = document.createElement('option'); o.value = v; o.textContent = label; scene.append(o); }
    scene.value = era.scene || ''; scene.onchange = () => { era.scene = scene.value; };
    const sceneRow = node('div', 'mapRow'); sceneRow.append(field('Cảnh minh hoạ có người', scene), field('Tiếng hô trên cảnh (ngắn, bỏ trống = mặc định)', textInput(era.shout || '', '', v => { era.shout = v.slice(0, 22); }))); card.append(sceneRow);
    const nar = node('textarea'); nar.value = era.narration || ''; nar.maxLength = 1200; nar.rows = 4;
    const count = node('small', 'hint', ''), showCount = () => { count.textContent = `${Plan.words(nar.value)} từ · khoảng ${Math.round(Plan.speakSeconds(nar.value))} giây khi đọc`; };
    nar.oninput = () => { era.narration = nar.value; showCount(); }; showCount();
    card.append(field('Lời đọc (giọng kể chuyện)', nar), count);
    const illuRow=node('div','mapRow'), illu=node('select');
    illu.append(Object.assign(node('option','', 'Tự chọn theo lời kể'),{value:''}));
    for(const [id,label] of Object.entries(Plan.ILLUSTRATIONS))illu.append(Object.assign(node('option','',label),{value:id}));
    illu.value=era.illustration?.kind||'';
    const illuCue=textInput(era.illustration?.cue||'','Dán đoạn nhắc tới hình (tùy chọn)',updateIllu);
    illuCue.maxLength=120;
    const illuHint=node('small','hint','');
    function updateIllu(){
      const value=illuCue.value.trim();
      era.illustration=illu.value ? {kind:illu.value,cue:value} : null;
      illuCue.disabled=!illu.value;
      illuHint.textContent=illu.value && value && (value.length<5 || !nar.value.toLocaleLowerCase().includes(value.toLocaleLowerCase()))
        ? 'Cụm từ chưa khớp lời; chương trình sẽ tự chọn lúc chèn hình.'
        : 'Hình minh họa là tranh mô phỏng, không phải tư liệu gốc.';
    }
    illu.onchange=()=>{if(illu.value&&era.scene==='none'){era.scene='';scene.value='';}updateIllu();};
    nar.addEventListener('input',updateIllu); updateIllu();
    illuRow.append(field('Hình minh họa chuyển động',illu),field('Cụm lời khớp hình',illuCue));
    card.append(illuRow,illuHint);

    const visualRow=node('div','mapRow'), visual=node('select');
    const visualChoices=[['','Tự chọn từ kịch bản'],...(era.markers||[]).map((m,j)=>['place:'+ (j+1),'Đánh dấu: '+m.name]),
      ...(era.routes||[]).map((_,j)=>['route:'+(j+1),'Chạy tuyến '+(j+1)]),['compare','So sánh với mốc trước']];
    for(const [value,text] of visualChoices)visual.append(Object.assign(node('option','',text),{value}));
    const current=era.visual;
    visual.value=current ? current.action+(current.action==='compare'?'':':'+current.index) : '';
    const cue=textInput(current?.cue||'','Dán 5–120 ký tự nguyên văn trong lời đọc',updateProof);
    cue.maxLength=120;
    const tip=node('small','hint','');
    function updateProof(){
      const [action,index]=visual.value.split(':');
      era.visual=action ? {action,cue:cue.value.trim(),...(index?{index:+index}:{})} : null;
      cue.disabled=!action;
      tip.textContent=action && (cue.value.trim().length<5 || !nar.value.toLocaleLowerCase().includes(cue.value.trim().toLocaleLowerCase())) ?
        'Cụm từ chưa khớp lời đọc; bản đồ sẽ tự chọn điểm nhấn.' : '';
    }
    visual.onchange=updateProof; nar.addEventListener('input',updateProof);updateProof();
    visualRow.append(field('Điểm nhấn trên bản đồ',visual),field('Lúc lời kể nhắc đến',cue));
    card.append(visualRow,tip);
    const conflict=edit.script.storyMode==='conflict';
    const historySelect=(options,value,change)=>{
      const select=node('select');
      for(const [id,label] of Object.entries(options))select.append(Object.assign(node('option','',label),{value:id}));
      select.value=value;select.onchange=()=>change(select.value);return select;
    };
    function peopleFields(owner,key='people'){
      const fields=node('div','mapRow'), now=owner[key]||{};
      const change=(key2,value)=>{owner[key]={...owner[key],[key2]:value};};
      fields.append(field('Tên cộng đồng / nhóm',textInput(now.group,'Tên nhóm trong lời kể',v=>change('group',v))),
        field('Bối cảnh trang phục',textInput(now.context,'Khu vực, thời kỳ, hoặc nguồn tư liệu',v=>change('context',v))),
        field('Dáng trang phục',historySelect(Plan.HISTORY_LOOKS,now.body||'plain',v=>change('body',v))),
        field('Đồ đội đầu',historySelect(Plan.MIGRATION_HEADWEAR,now.headwear||'auto',v=>change('headwear',v))),
        field('Vật mang theo',historySelect(Plan.MIGRATION_CARRIES,now.carry||'none',v=>change('carry',v))),
        field('Dáng nhóm',historySelect({residents:'Người dân',family:'Gia đình',delegates:'Đại diện'},now.cast||'residents',v=>change('cast',v))),
        field('Trang phục dùng từ năm',textInput(now.from,'Không giới hạn nếu bỏ trống',v=>change('from',v))),
        field('Trang phục dùng đến năm',textInput(now.through,'Không giới hạn nếu bỏ trống',v=>change('through',v))));
      return fields;
    }
    if(conflict){
      const row=node('div','mapRow');
      const patch=change=>{era.historyLook={...era.historyLook,...change};};
      const cue=textInput(era.historyCue,'Dán đúng cụm trong lời đọc',v=>{era.historyCue=v;refreshCue();});cue.maxLength=120;
      const hint=node('small','hint','');
      const refreshCue=()=>{const v=cue.value.trim();hint.textContent=v && (v.length<5||!nar.value.toLocaleLowerCase().includes(v.toLocaleLowerCase()))?'Cụm từ chưa khớp lời đọc. Cờ sẽ đổi gần đầu giai đoạn.':'Cờ, năm và dáng người đổi cùng lúc. Trang phục chỉ là minh họa.';};nar.addEventListener('input',refreshCue);refreshCue();
      row.append(field('Trang phục thời kỳ',historySelect(Plan.HISTORY_LOOKS,era.historyLook?.body||'plain',body=>patch({body}))),
        field('Dáng nhân vật',historySelect({residents:'Người dân',family:'Gia đình',delegates:'Đại diện'},era.historyLook?.cast||'residents',cast=>patch({cast}))),
        field('Cụm lời đổi sang mốc mới',cue));
      card.append(row,hint);
    }


    // thế lực + vùng tô
    const realms = node('div', 'mapRealms'), drawRealms = () => {
      realms.replaceChildren(node('strong', '', 'Thế lực hiện trên bản đồ'), ...era.realms.map((r, k) => {
        const line = node('div', 'mapRealm');
        const regions = textInput((r.regions || []).join(', '), 'Tên nước hoặc tỉnh, cách nhau bằng dấu phẩy', v => { r.regions = v.split(',').map(x => x.trim()).filter(Boolean); delete r.unknown; });
        const mood = node('select'); for (const m of Plan.MOODS) { const o = document.createElement('option'); o.value = m; o.textContent = { happy: 'Vui', proud: 'Tự hào', tired: 'Mệt', angry: 'Giận', sad: 'Buồn', calm: 'Bình thản' }[m]; mood.append(o); }
        mood.value = r.mood || 'happy'; mood.onchange = () => { r.mood = mood.value; };
        const color = node('input'); color.type = 'color'; color.value = r.colors && r.colors[0] && /^#[0-9a-f]{6}$/i.test(r.colors[0]) ? r.colors[0] : (r.color || '#b5412f'); color.oninput = () => { r.color = color.value; r.colors = [color.value]; r.flag = 'solid'; };
        if(conflict)color.title='Màu vùng trên bản đồ, không phải màu cờ';
        const face = node('input'); face.type = 'checkbox'; face.checked = r.face !== false; face.onchange = () => { r.face = face.checked; };
        const faceLabel = node('label', 'checkLine'); faceLabel.append(face, node('span', '', 'Lá cờ có mặt'));
        const rm = button('✕', 'secondary', () => { era.realms.splice(k, 1); drawRealms(); });
        line.append(textInput(r.name, 'Tên', v => { r.name = v; }, 'mapRealmName'), regions, mood, color, faceLabel, rm);
        if(conflict){
          const details=node('details','mapHistoryBanner'), summary=node('summary','','Cờ của '+r.name+' tại mốc này');details.append(summary);
          line.querySelector('.mapRealmName').addEventListener('input',()=>{summary.textContent='Cờ của '+r.name+' tại mốc này';});
          const years=node('div','mapRow');
          const changes=patch=>{r.banner={...r.banner,...patch};};
          const patterns={'':'Không có mẫu cờ',solid:'Một màu',h:'Sọc ngang',v:'Sọc dọc',disc:'Hình tròn giữa',cross:'Chữ thập',saltire:'Chữ thập chéo',star:'Sao',quartered:'Chia bốn ô'};
          const pattern=historySelect(patterns,r.banner?.pattern||'',value=>changes({pattern:value}));
          const palette=textInput((r.banner?.colors||[]).join(', '),'#RRGGBB, #RRGGBB',v=>changes({colors:v.split(',').map(x=>x.trim()).filter(Boolean)}));
          const from=textInput(r.banner?.from??'','Ví dụ: 1800',from=>changes({from}));
          const through=textInput(r.banner?.through??'','Ví dụ: 1850',through=>changes({through}));
          const source=textInput(r.banner?.source||'','Bỏ trống nếu không chắc',source=>changes({source}));source.maxLength=180;
          years.append(field('Mẫu',pattern),field('Màu cờ (khác màu bản đồ)',palette),field('Dùng từ năm',from),field('Dùng đến năm',through));
          details.append(years,field('Tài liệu tham chiếu',source),node('small','hint','Nếu thiếu tham chiếu, mẫu màu hợp lệ hoặc năm nằm ngoài khoảng trên, video hiển thị “?” thay cho cờ.'));
          line.append(details);
        }
        if(conflict||edit.script.kind==='empire'||edit.script.storyMode==='empire'){
          const looks=node('details','mapHistoryBanner');
          looks.append(node('summary','','Tạo hình riêng · '+r.name),peopleFields(r),
            node('small','hint','Chỉ chọn trang phục khi biết bối cảnh. Khi thiếu bối cảnh hoặc sai khoảng năm, chương trình chỉ dùng dáng trung tính.'));
          line.append(looks);
        }
        if (r.unknown && r.unknown.length) line.append(node('p', 'restoreRunText warn', 'Không tìm thấy trên bản đồ: ' + r.unknown.join(', ') + '. Sửa tên cho khớp tên nước/tỉnh trong dữ liệu (tên tiếng Anh hoặc tên bản địa).'));
        return line;
      }), button('+ Thêm thế lực', 'secondary', () => { era.realms.push({ name: 'New realm', regions: [], circles: [], color: Plan.PALETTE[era.realms.length % Plan.PALETTE.length], colors: [Plan.PALETTE[era.realms.length % Plan.PALETTE.length]], flag: 'solid', mood: 'calm', face: false }); drawRealms(); }));
    };
    drawRealms(); card.append(realms);
    if(edit.script.storyMode==='city'){
      const box=node('section','mapRealms'), rows=node('div','mapRealms');
      const siteNames={'':'Chỉ đánh dấu địa danh',bridge:'Cầu',port:'Cảng',rail:'Ga',district:'Khu phố'};
      const forms={unknown:'Không rõ · hình trung tính',wood:'Gỗ',stone:'Đá',iron:'Sắt / thép',modern:'Hiện đại'};
      function drawSites(){
        rows.replaceChildren(...(era.markers||[]).map((m,j)=>{
          const entry=node('details','mapHistoryBanner');entry.open=true;
          const form=node('div','mapRow'), coords=node('div','mapRow');
          form.append(field('Tên địa điểm',textInput(m.name,'Ví dụ: bến phía đông',v=>{m.name=v;})),
            field('Loại công trình',historySelect(siteNames,m.site||'',v=>{m.site=v;})),
            field('Chất liệu / thời kỳ',historySelect(forms,m.form||'unknown',v=>{m.form=v;})));
          const coordinate=(i,label)=>field(label,textInput(m.at?.[i],'Tọa độ thập phân',v=>{m.at=m.at||['',''];m.at[i]=v;}));
          coords.append(coordinate(0,'Kinh độ'),coordinate(1,'Vĩ độ'),
            field('Chi tiết có căn cứ',textInput(m.context,'Ví dụ: ga dọc khu công nghiệp',v=>{m.context=v;})),
            field('Cụm lời nhắc tới công trình',textInput(m.cue,'Dán cụm có trong lời đọc',v=>{m.cue=v;})));
          entry.append(node('summary','','Địa điểm '+(j+1)),form,coords,
            button('Xóa địa điểm','secondary',()=>{era.markers.splice(j,1);era.visual=null;drawEditor();}));
          return entry;
        }));
      }
      box.append(node('strong','','Cầu, cảng, ga và khu phố'),node('small','hint','Chọn loại công trình để bật cảnh minh họa. Chỉ điền chất liệu nếu có căn cứ.'),
        rows,button('+ Thêm địa điểm thành phố','secondary',()=>{era.markers=era.markers||[];if(era.markers.length>=6)return toast('Mỗi giai đoạn có tối đa 6 địa điểm.');era.markers.push({name:'',type:'city',at:['',''],site:'',form:'unknown'});drawEditor();}));
      drawSites();card.append(box);
    }else
    if (era.markers && era.markers.length) {
      const marks = node('div', 'mapRealms'), drawMarks = () => {
        marks.replaceChildren(node('strong', '', 'Địa danh'), ...era.markers.map((m, k) => { const line = node('div', 'mapRealm'); const site=node('select');
          site.append(Object.assign(node('option','','Ký hiệu thường'),{value:''}));
          for(const k of Plan.CITY_SITES)site.append(Object.assign(node('option','',{bridge:'Cầu',port:'Cảng',rail:'Ga',district:'Khu phố'}[k]),{value:k}));
          site.value=m.site||'';site.onchange=()=>{if(site.value)m.site=site.value;else delete m.site;};
          line.append(textInput(m.name, 'Tên địa danh', v => { m.name = v; }), site, button('✕', 'secondary', () => { era.markers.splice(k, 1); drawMarks(); })); return line; }));
      };
      drawMarks(); card.append(marks);
    }
    if(edit.script.storyMode==='migration'){
      const flows=node('section','mapRealms'), status=node('small','hint',''), rows=node('div','mapRealms');
      const needed=node('input');needed.type='checkbox';needed.checked=era.routesNeeded!==false;
      const update=()=>{
        const legs=(era.routes||[]).map(r=>Plan.migrationRoute(r,era.year));
        const good=legs.filter(Boolean);
        status.textContent=!good.length?(needed.checked?'Chưa có tuyến hợp lệ: nhập điểm đi và điểm đến để nhân vật xuất hiện.':'Giai đoạn này chỉ kể bối cảnh: không cần tuyến.'):
          good.length<(era.routes||[]).length?'Có tuyến chưa đủ tọa độ hoặc chưa chia ở đường đổi ngày.':
          good.some(r=>r.transport==='unknown')?'Chưa chọn phương tiện cho một số tuyến; chỉ hiện đường đi.':
          good.length+' tuyến sẵn sàng. Chỉ nhập các điểm có căn cứ; hình vẽ là sơ đồ.';
      };
      needed.onchange=()=>{era.routesNeeded=needed.checked;update();}; year.addEventListener('input',update);
      function drawLegs(){
        rows.replaceChildren(...(era.routes||[]).map((r,j)=>{
          const box=node('details','mapHistoryBanner');box.open=true;
          const row=node('div','mapRow');
          const choice=historySelect(Plan.MIGRATION_TRANSPORTS,r.transport||(r.ship===false?'land':r.ship===true?'sea':'unknown'),v=>{r.transport=v;r.ship=v==='sea';update();});
          const title=(label,key)=>field(label,textInput(r[key],'Nhập tên điểm',v=>{r[key]=v;}));
          row.append(field('Phương tiện',choice),title('Tên điểm đi','from'),title('Tên điểm đến','to'),field('Lúc lời kể nói đến tuyến',textInput(r.cue,'Dán nguyên cụm lời đọc',v=>{r.cue=v;})));
          const place=node('div','mapRow');
          const points=textInput((r.points||[]).map(p=>p.join(', ')).join('; '),'Kinh độ, vĩ độ; kinh độ, vĩ độ; …',v=>{r.points=v.trim().split(';').filter(p=>p.trim()).map(p=>p.split(',').map(x=>x.trim()));update();});
          points.maxLength=700;points.dataset.migrationPoints=String(j);
          place.append(field('Tọa độ theo thứ tự đi',points));
          for(const [fieldName,key] of [['Chọn điểm đi đã có','from'],['Chọn điểm đến đã có','to']]){
            if(!(era.markers||[]).length)break;
            const options={'':'Chọn một địa danh…',...Object.fromEntries(era.markers.map((m,k)=>[String(k),m.name]))};
            const select=historySelect(options,'',v=>{
              if(v==='')return;
              const m=era.markers[+v], old=(r.points||[]).slice();
              if(!m||!m.at)return;
              if(key==='from')r.points=old.length>=2?[m.at,...old.slice(1)]:old.length&&r.to?[m.at,old[0]]:[m.at];
              else r.points=old.length>=2?[...old.slice(0,-1),m.at]:old.length&&r.from?[old[0],m.at]:[m.at];
              r[key]=m.name;drawLegs();
            });
            place.append(field(fieldName,select));
          }
          const flags=node('div','mapRow');
          for(const [k,l] of [['settled','Có định cư ở điểm đến'],['cart','Có xe chở đồ (đường bộ)']]){
            const check=node('input');check.type='checkbox';check.checked=r[k]===true;check.onchange=()=>{r[k]=check.checked;};flags.append(field(l,check));
          }
          box.append(node('summary','','Chặng '+(j+1)),row,place,peopleFields(r),flags,
            button('Xóa chặng', 'secondary',()=>{era.routes.splice(j,1);era.visual=null;drawEditor();}));
          return box;
        }));update();
      }
      const storyFields=node('div','mapRow');
      const phase=historySelect({'':'Tự theo tuyến',departure:'Rời quê',obstacle:'Trở ngại',transfer:'Đổi chặng / phương tiện',arrival:'Đến nơi',settlement:'Định cư'},era.migrationStory?.phase||'',v=>{
        if(v)era.migrationStory={phase:v,cue:cue.value};else delete era.migrationStory;
        cue.disabled=!v;
      });
      const cue=textInput(era.migrationStory?.cue,'Chép nguyên cụm trong lời đọc',v=>{if(era.migrationStory)era.migrationStory.cue=v;});
      cue.maxLength=120;cue.disabled=!phase.value;
      const syncStoryCue=()=>{const bad=!!phase.value && (cue.value.trim().length<5 || !nar.value.toLocaleLowerCase().includes(cue.value.trim().toLocaleLowerCase()));
        cue.setAttribute('aria-invalid',String(bad));cue.title=bad?'Cụm này chưa khớp lời đọc; video sẽ dùng nhịp tự động.':'';};
      storyFields.append(field('Nhịp kể ở mốc này',phase),field('Cụm lời bật thẻ hành trình',cue));
      phase.addEventListener('change',syncStoryCue);cue.addEventListener('input',syncStoryCue);nar.addEventListener('input',syncStoryCue);syncStoryCue();
      flows.append(node('strong','','Đoàn người & tuyến di cư'),
        node('small','hint','Ghi tên cộng đồng và mốc xuất phát ở chặng đầu. Chặng nào đổi tàu, đi bộ hoặc tới nơi mới thì tách riêng; chỉ bật định cư khi có căn cứ.'),storyFields,field('Cần tuyến di chuyển ở giai đoạn này',needed),status,rows,
        button('+ Thêm chặng di cư','secondary',()=>{era.routes=era.routes||[];if(era.routes.length>=3)return toast('Mỗi giai đoạn có tối đa 3 chặng.');era.routes.push({points:[],transport:'land',ship:false});era.routesNeeded=true;needed.checked=true;drawLegs();}));
      drawLegs();card.append(flows);
    }else if(edit.script.storyMode==='trade'){
      const flows=node('section','mapRealms'), rows=node('div','mapRealms');
      const transports={land:'Đường bộ',sea:'Đường biển',rail:'Đường sắt',unknown:'Chưa rõ · chỉ hiện tuyến'};
      function drawTrade(){
        rows.replaceChildren(...(era.routes||[]).map((r,j)=>{
          const box=node('details','mapHistoryBanner');box.open=true;
          const fields=node('div','mapRow');
          fields.append(field('Tên mặt hàng hoặc tuyến',textInput(r.label,'Ví dụ: muối, vải, trà',v=>{r.label=v;})),
            field('Phương tiện',historySelect(transports,r.transport||(r.ship===true?'sea':r.ship===false?'land':'unknown'),v=>{r.transport=v;r.ship=v==='sea';})),
            field('Điểm gửi',textInput(r.from,'Tên địa danh',v=>{r.from=v;})),field('Điểm nhận',textInput(r.to,'Tên địa danh',v=>{r.to=v;})));
          const coords=node('div','mapRow');
          const points=textInput((r.points||[]).map(p=>p.join(', ')).join('; '),'Kinh độ, vĩ độ; kinh độ, vĩ độ',v=>{r.points=v.trim().split(';').filter(x=>x.trim()).map(x=>x.split(',').map(y=>y.trim()));});
          points.maxLength=700;
          coords.append(field('Tọa độ đi theo thứ tự',points),field('Cụm lời về chuyến hàng',textInput(r.cue,'Dán cụm trong lời đọc',v=>{r.cue=v;})));
          const story=node('div','mapRow');
          const goods=textInput(r.goods,'Ví dụ: tơ lụa',v=>{r.goods=v;});goods.maxLength=48;
          const effect=textInput(r.effect,'Ví dụ: hình thành chợ đầu mối',v=>{r.effect=v;});effect.maxLength=88;
          const source=textInput(r.source,'Tên tài liệu hoặc kho lưu trữ',v=>{r.source=v;});source.maxLength=120;
          story.append(field('Mặt hàng theo suốt tuyến',goods),field('Thay đổi ở điểm đến',effect),field('Nguồn cho thay đổi',source));
          box.append(node('summary','','Tuyến '+(j+1)),fields,coords,story,button('Xóa tuyến','secondary',()=>{era.routes.splice(j,1);era.visual=null;drawEditor();}));return box;
        }));
      }
      flows.append(node('strong','','Tuyến thương mại & hàng hóa'),node('small','hint','Tuyến phải có hai điểm thật. Kể rõ mặt hàng đi từ đâu, đổi tay ở đâu, tới chợ nào. Không suy đoán phương tiện hay số lượng khi chưa có tài liệu.'),rows,
        button('+ Thêm tuyến thương mại','secondary',()=>{era.routes=era.routes||[];if(era.routes.length>=3)return toast('Mỗi giai đoạn có tối đa 3 tuyến.');era.routes.push({points:[],transport:'unknown'});drawEditor();}));
      drawTrade();card.append(flows);
    }else if(edit.script.storyMode==='empire'){
      const flows=node('section','mapRealms');
      flows.append(node('strong','','Tuyến biển dân sự'));
      flows.append(node('small','hint','Chỉ thêm khi có căn cứ về điểm đi và bến đến. Lời kể cần nhắc thương nhân hoặc sứ đoàn cập bến.'));
      for(const [j,r] of (era.routes||[]).entries()){
        const f=node('div','mapRow');
        f.append(field('Tên tuyến '+(j+1),textInput(r.label,'Tên tuyến hoặc tên cảng',v=>{r.label=v.slice(0,42);})),
          field('Tọa độ từ điểm đi tới bến',textInput((r.points||[]).map(p=>p.join(', ')).join('; '),'Kinh độ, vĩ độ; kinh độ, vĩ độ',v=>{r.points=v.trim().split(';').filter(x=>x.trim()).map(x=>x.split(',').map(y=>y.trim()));})),
          button('Xóa tuyến','secondary',()=>{era.routes.splice(j,1);era.visual=null;drawEditor();}));
        flows.append(f);
      }
      flows.append(button('+ Thêm tuyến biển','secondary',()=>{era.routes=era.routes||[];if(era.routes.length>=3)return toast('Mỗi giai đoạn có tối đa 3 tuyến.');era.routes.push({ship:true,points:[]});drawEditor();}));
      card.append(flows);
    }else if(era.routes?.length){
      const flows=node('div','mapRealms');flows.append(node('strong','','Tuyến di chuyển / hàng hóa'));
      for(const [j,r] of era.routes.entries()){
        const row=node('div','mapRow'), vessel=node('select'), end=node('input'), cart=node('input');end.type='checkbox';end.checked=r.settled===true;cart.type='checkbox';cart.checked=r.cart===true;
        vessel.append(Object.assign(node('option','','Đường bộ'),{value:'land'}),Object.assign(node('option','','Đường biển'),{value:'sea'}));
        vessel.value=r.ship?'sea':'land';vessel.onchange=()=>{r.ship=vessel.value==='sea';};
        end.onchange=()=>{r.settled=end.checked;};cart.onchange=()=>{r.cart=cart.checked;};
        row.append(field('Tên hàng / tuyến '+(j+1),textInput(r.label,'Bỏ trống nếu chưa biết',v=>{r.label=v.slice(0,42);})),field('Đường đi',vessel),field('Có định cư ở điểm đến',end),field('Có xe chở đồ',cart));
        flows.append(row);
      }
      card.append(flows);
    }
    const acts = node('div', 'restoreRunActions');
    acts.append(button('Xem thử hình', 'secondary', () => preview(i)), button('Xóa giai đoạn này', 'secondary', () => { if (edit.script.eras.length <= 1) return toast('Kịch bản cần ít nhất một giai đoạn.'); edit.script.eras.splice(i, 1); drawEditor(); }));
    card.append(acts);
    return card;
  }
  function eraTemplate(prev) {
    return { year: prev ? prev.year + 50 : 1000, title: 'New era', caption: '', narration: '', population: 0, icon: 'star', realms: prev ? JSON.parse(JSON.stringify(prev.realms)).map(r => { delete r.unknown; return r; }) : [], markers: [], routes: [], view: null };
  }
  function drawEditor() {
    const s = edit.script;
    $('mapEditTitle').value = s.title || ''; $('mapEditSubtitle').value = s.subtitle || ''; $('mapEditHook').value = s.hook || Plan.hookOf(s).toLowerCase(); $('mapEditTheme').value = themeOf(s.theme);
    const sel=$('mapEditStoryMode');
    fillMode(sel,s.storyMode);
    sel.onchange=()=>{s.title=$('mapEditTitle').value;s.subtitle=$('mapEditSubtitle').value;s.hook=$('mapEditHook').value;s.theme=themeOf($('mapEditTheme').value);s.storyMode=sel.value;drawEditor();if(!$('mapPreviewBox').hidden&&previewEra>=0)void preview(previewEra);};
    const issues = $('mapIssues'); issues.hidden = !edit.issues.length;
    issues.replaceChildren(node('strong', '', `Cần kiểm tra (${edit.issues.length})`), ...edit.issues.slice(0, 40).map(x => node('div', '', x)));
    $('mapEras').replaceChildren(...s.eras.map(eraCard), button('+ Thêm giai đoạn cuối', 'secondary', () => { s.eras.push(eraTemplate(s.eras[s.eras.length - 1])); drawEditor(); }));
  }
  async function preview(i) {
    const token=++previewToken;
    if(previewRAF)cancelAnimationFrame(previewRAF); previewRAF=0;
    const geo = await loadGeo();
    if (!geo || !edit || token!==previewToken) return;
    const status = $('mapPreviewNote');
    try {
      edit.script.theme = themeOf($('mapEditTheme').value);
      const { script } = Plan.normalizeScript(JSON.parse(JSON.stringify(edit.script)), geo);
      const tl = Plan.compile(script, geo, { durations: [], fps: 30, aspect: edit.aspect });
      const cv = $('mapPreview');
      if (cv.width !== tl.W || cv.height !== tl.H) { cv.width = tl.W; cv.height = tl.H; previewDraw = null; }   // khung dọc: canvas xem thử đổi sang 1080×1920
      cv.classList.toggle('tall', tl.H > tl.W);
      if (!previewDraw || previewDraw.geo !== geo) previewDraw = { geo, lib: Draw.create({ canvas: cv, geo, W: tl.W, H: tl.H, CY: tl.CY }) };
      previewDraw.lib.setTimeline(tl);
      await Promise.all(['700 40px MapLora', '900 40px MapImpact', '400 40px MapDisplay', '700 40px MapLabel'].map(f => document.fonts.load(f)));
      const e = tl.eras[Math.min(i, tl.eras.length - 1)];
      if(token!==previewToken || !$('mapEditor').open) return;
      previewEra=i;
      const seek=$('mapPreviewTime'),play=$('mapPreviewPlay');
      seek.max=String(Math.floor((e.dur-.06)*20)/20);
      const opening = tl.storyMode==='trade' && e.tradeFlow?.length ? e.tradeFlow[0].at+.4 :
        tl.storyMode==='migration' && Number.isFinite(e.migrationStory?.at) ? e.migrationStory.at+.2 : null;
      seek.value=String(opening??(tl.storyMode==='migration'&&e.migrationLegs?.length ? e.migrationLegs[0].at+.25 : e.spotlights?.length ? e.spotlights[0].at+e.spotlights[0].dur*.39 : e.cut?.editorial ? e.cut.at+e.cut.dur*.43 : e.proof ? e.proof.at+e.proof.dur*.46 : e.historyAt!=null ? Math.min(e.dur-.1,e.historyAt+.4) : Math.min(e.dur-1.2,7)));
      const label='Phát thử (không tiếng)';
      const stop=()=>{if(previewRAF)cancelAnimationFrame(previewRAF); previewRAF=0; play.textContent=label;};
      const draw=()=>{const at=+seek.value;previewDraw.lib.drawFrame(e.start+at);
        const art=e.cut?.editorial && at>=e.cut.at && at<e.cut.at+e.cut.dur ? ' · '+Plan.ILLUSTRATIONS[e.cut.kind] : '';
        const spot=(e.spotlights||[]).find(f=>at>=f.at&&at<f.at+f.dur);
        const storyNote=spot?' · '+[Plan.SPOTLIGHT_LABELS[spot.variant],spot.title].filter(Boolean).join(': '):
          tl.storyMode==='city'&&!e.spotlights?.length&&e.scene!=='none'?' · Chưa có cầu, cảng, ga hoặc khu phố đủ dữ liệu để minh họa.':
          tl.storyMode==='trade'&&!e.spotlights?.length&&e.scene!=='none'?' · Chưa có tuyến biết phương tiện hoặc cảnh chợ theo lời kể.':'';
        const flow=(e.tradeFlow||[]).find(f=>at>=f.at&&at<=Math.min(e.dur,f.end+1.8));
        const cargo=flow?' · '+flow.goods+': '+flow.from+' → '+flow.to:'';
        const routeNote=tl.storyMode==='migration'&&!e.migrationLegs?.length && e.routesNeeded!==false?' · Thiếu điểm đi/đến để vẽ đoàn người.':'';
        status.textContent=`Hình xem thử: giai đoạn ${i+1} (${e.label}) · ${at.toFixed(1)} s · ${Plan.STORY_MODES[tl.storyMode].label}`+art+routeNote+(cargo||storyNote);
        return at;};
      seek.oninput=()=>{stop();draw();};
      play.onclick=()=>{
        if(previewRAF){stop();return;}
        const wall=performance.now(), initial=+seek.max-+seek.value<.15?0:+seek.value;
        play.textContent='Dừng xem thử';
        const tick=now=>{
          if(token!==previewToken||!$('mapEditor').open||$('mapPreviewBox').hidden){stop();return;}
          const at=Math.min(+seek.max,initial+(now-wall)/1000);
          seek.value=String(at);
          if(tick.last!==+seek.value)tick.last=draw();
          if(at>=+seek.max)stop();else previewRAF=requestAnimationFrame(tick);
        };
        previewRAF=requestAnimationFrame(tick);
      };
      stop();draw();
      $('mapPreviewBox').hidden = false;
      $('mapPreviewBox').scrollIntoView({ block: 'nearest' });
    } catch (error) { status.textContent = 'Không dựng được hình xem thử: ' + error.message; $('mapPreviewBox').hidden = false; }
  }
  function collect() { edit.script.title = $('mapEditTitle').value; edit.script.subtitle = $('mapEditSubtitle').value; edit.script.hook = $('mapEditHook').value.trim(); edit.script.theme = themeOf($('mapEditTheme').value); return JSON.parse(JSON.stringify(edit.script, (k, v) => (k === 'units' ? undefined : v))); }
  async function saveEdit() {
    const r = await call('mapSaveScript', { runId: edit.runId, script: collect() });
    if (r) { edit.issues = r.issues || []; drawEditor(); toast(edit.issues.length ? `Đã lưu kịch bản. Còn ${edit.issues.length} chỗ cần kiểm tra.` : 'Đã lưu kịch bản.'); }
    return r;
  }
  async function openEditor(runId) {
    const r = await call('mapScript', { runId });
    if (!r || !r.script) { if (r) toast('Chưa có kịch bản để sửa.'); return; }
    edit = { runId, script: r.script, issues: r.issues || [], aspect: r.meta && r.meta.aspect === '9:16' ? '9:16' : '16:9' };
    for (const era of edit.script.eras) for (const realm of era.realms) delete realm.units;
    $('mapPreviewBox').hidden = true; previewEra=-1;
    drawEditor();
    $('mapEditor').showModal();
  }
  $('mapEditClose').onclick = () => $('mapEditor').close();
  $('mapEditSave').onclick = saveEdit;
  $('mapEditBuild').onclick = async () => {
    if (!edit) return;
    const saved1 = await saveEdit();
    if (!saved1) return;
    const r = await call('mapRender', { runId: edit.runId, ...voiceFor({ language: edit.script.lang }), tempo: tempo(), music, musicVolume: musicVolume(), workers: workers(), chibi: $('mapChibi').value, photos: $('mapPhotos').value });
    if (r) { $('mapEditor').close(); await refresh(); toast('Đang dựng video. Có thể theo dõi tiến độ ở danh sách.'); }
  };

  const createBlocked = s => Boolean(((s && s.maphist) || {}).busy || (s && (s.active || s.starting || s.merging || s.packaging)));
  function render(s) {
    if (!s) return;
    lastState = s;
    renderLock(s);
    renderVoice(s);
    renderCount();
    $('mapCreate').disabled = createBlocked(s);
    renderRuns(s);
  }

  // ---- khởi tạo
  fillSelects();
  $('mapTopic').value = saved.topic || '';
  $('mapCountry').value = saved.country || '';
  $('mapTempo').value = String(saved.tempo || 1);
  $('mapMusicVol').value = String(saved.musicVolume == null ? 0.2 : saved.musicVolume);
  $('mapWorkers').value = String(saved.workers || 0);
  $('mapTheme').value = themeOf(saved.theme);
  const rememberedFormat=Plan.isVideoFormat(saved.storyMode) ? saved.storyMode : saved.storyMode==='journey'?'migration':saved.category==='war'?'conflict':saved.category==='explore'?'trade':saved.category==='empire'?'empire':'borders';
  fillMode($('mapStoryMode'),rememberedFormat);
  $('mapAspect').value = saved.aspect === '9:16' ? '9:16' : '16:9';
  $('mapChibi').value = saved.chibi === '1' ? '1' : '0';
  $('mapPhotos').value = saved.photos === '1' ? '1' : '0';
  $('mapAuto').checked = saved.auto !== false;
  const showTempo = () => { $('mapTempoOut').textContent = tempo().toFixed(2) + '×'; };
  showTempo(); renderMusic(); renderCount(); renderGroups(); renderTopics();
  const remember = () => { saved = { ...saved, topic: $('mapTopic').value, category: FORMATS[activeFormat()].kind, country: $('mapCountry').value, minutes: $('mapMinutes').value, tempo: tempo(), musicVolume: musicVolume(), workers: workers(), music, language: lang(), theme: $('mapTheme').value, storyMode: $('mapStoryMode').value, aspect: $('mapAspect').value, chibi: $('mapChibi').value, photos: $('mapPhotos').value, auto: $('mapAuto').checked }; persist(); };
  $('mapMinutes').onchange = () => { remember(); renderCount(); };
  $('mapTopic').oninput = () => { remember(); renderCount(); renderTopics(); };
  $('mapCountry').oninput = remember;
  $('mapTempo').oninput = () => { showTempo(); remember(); };
  $('mapMusicVol').oninput = remember;
  $('mapWorkers').onchange = remember;
  $('mapTheme').onchange = remember;
  $('mapStoryMode').onchange = () => { remember(); renderGroups(); renderTopics(); renderCount(); };
  $('mapAspect').onchange = remember;
  $('mapChibi').onchange = remember;
  $('mapPhotos').onchange = remember;
  $('mapAuto').onchange = remember;
  // Nhớ giọng riêng cho từng ngôn ngữ; chỉ ghi khi người dùng tự đổi giọng (đổi ngôn ngữ thì ô giọng còn giữ giọng ngôn ngữ cũ, không được ghi nhầm).
  $('mapVoice').onchange = () => { saved = { ...saved, voices: { ...(saved.voices || {}), [lang()]: $('mapVoice').value } }; remember(); };
  $('mapLang').onchange = () => { remember(); renderVoice(lastState); renderCount(); };
  $('mapTopic').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); create(); } });
  $('mapCreate').onclick = create;
  $('mapKey').onclick = () => $('licenseDialog').showModal();
  $('mapSetup').onclick = async () => { const r = await call('storySetupVoice'); if (r) render(r); };
  $('mapMusic').onclick = async () => { const file = await call('chooseMusic'); if (file) { music = file; renderMusic(); remember(); } };
  $('mapMusicClear').onclick = () => { music = ''; renderMusic(); remember(); };
  $('mapListen').onclick = async () => {
    listening = true; renderVoice(lastState);
    try {
      const file = await call('storyListen', { engine: 'edge', voice: $('mapVoice').value, tempo: tempo(), volume: 1, text: Plan.langOf(lang()).sample });
      if (file) { audio = audio || new Audio(); audio.src = localFileUrl(file); audio.play().catch(() => {}); }
    } finally { listening = false; renderVoice(lastState); }
  };
  window.mapUi = { render };
})();
