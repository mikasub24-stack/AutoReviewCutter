// Giao diện tab «Truyện đời thường»: Muse viết truyện tiếng Anh theo cảnh → (xem, sửa được) → tool tự vẽ tranh minh họa động + giọng đọc + nhạc → MP4.
// Phụ thuộc renderer.js (call, toast, localFileUrl, askDelete) và life-plan.js / life-draw.js / life-places.js.
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const Plan = window.lifePlan;
  const KEY = 'museStudio.life';
  let engineAuto = false;
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch { saved = {}; }
  const base = file => String(file || '').split(/[\\/]/).pop();
  const node = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  const button = (text, cls, onclick, disabled) => { const b = node('button', cls, text); b.type = 'button'; b.disabled = Boolean(disabled); b.onclick = onclick; return b; };
  const live = Object.assign(document.createElement('img'), { className: 'restoreLive', alt: 'Khung hình đang vẽ' });
  let liveAt = 0, category = Plan.categoryOf(saved.category) ? saved.category : '', music = saved.music || '', titlesBusy = '', thumbBusy = '', thumbDrawer = null, runsKey = '', shownVoiceKey = '', listening = false, audio = null, lastState = null, advancedShown = false;
  const refresh = async () => { runsKey = ''; const st = await call('state'); if (st) render(st); };
  const remember = () => { saved = { ...saved, toonKind: $('lifeToonKind')?.value ?? saved.toonKind, nativeStage: $('lifeNativeStage')?.checked === true, topic: $('lifeTopic').value, category, era: $('lifeEra').value, warKind: $('lifeWarKind').value, mode: $('lifeMode').value, minutes: $('lifeMinutes').value, narrator: $('lifeNarrator').value, style: $('lifeStyle').value, tempo: tempo(), voiceVolume: voiceVolume(), engine: engineAuto ? saved.engine : engine(), engineChosen: saved.engineChosen, musicVolume: musicVolume(), workers: $('lifeWorkers').value, quality: $('lifeQuality').value, subFont: $('lifeSubFont').value, subSize: $('lifeSubSize').value, subPos: $('lifeSubPos').value, music, emotion: emotion(), auto: $('lifeAuto').checked }; try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* không lưu được thì thôi */ } };
  const tempo = () => Math.min(1.3, Math.max(0.7, Number($('lifeTempo').value) || 1));
  const voiceVolume = () => { const n = Number($('lifeVoiceVol').value); return Number.isFinite(n) ? Math.min(2, Math.max(0.3, n)) : 1; };
  const engine = () => ($('lifeEngine').value === 'edge' ? 'edge' : 'chatterbox');
  // Bộ giọng là chọn một trong hai: chọn Chatterbox mà chưa có giọng Chatterbox thì không âm thầm đổi sang giọng Microsoft.
  const voiceOk = () => {
    const id = $('lifeVoice').value;
    if (engine() === 'chatterbox' && !isCb(id)) { toast('Bộ giọng đang là Chatterbox nhưng chưa có giọng Chatterbox: bấm «Cài Chatterbox» trong mục Giọng đọc, hoặc đổi «Bộ giọng» sang Microsoft.'); $('lifeAdvanced').open = true; return false; }
    if (engine() === 'edge' && (!id || isCb(id))) { toast('Bộ giọng đang là Microsoft nhưng chưa có giọng: bấm «Cài giọng miễn phí», hoặc đổi «Bộ giọng» sang Chatterbox.'); $('lifeAdvanced').open = true; return false; }
    return true;
  };
  const emotion = () => Math.min(2, Math.max(0.25, Number($('lifeEmotion').value) || 0.5));
  const isCb = id => /^(original|turbo):/.test(String(id || ''));
  const SAMPLE = 'It happened on an ordinary Tuesday morning, on an ordinary train. I was holding the rail a little tighter than before.';
  const WAR_SAMPLE = 'We held the ridge road that morning with eleven men and one working radio. Nobody spoke. Then the first shell came over the trees.';
  const musicVolume = () => {
    const raw = $('lifeMusicVol').value, volume = Number(raw);
    return raw !== '' && Number.isFinite(volume) ? Math.min(0.6, Math.max(0, volume)) : 0.18;
  };
  const quality = () => (look() === 'toon' ? 'toon1080' : $('lifeQuality').value || 'photo720');
  const subtitle = () => window.lifeSubtitle.normalize({ font: $('lifeSubFont').value, size: $('lifeSubSize').value, pos: $('lifeSubPos').value });
  const workers = () => Math.min(16, Math.max(0, Math.round(Number($('lifeWorkers').value) || 0)));
  const toon = () => look() === 'toon';   // tab «Hoạt hình»: luôn vẽ 2.5D (toon3d); không dùng Live3D / Blender / Unreal, không có chế độ Phim 3D
  const config = () => Plan.options({ nativeStage: toon() ? true : $('lifeNativeStage')?.checked === true, topic: $('lifeTopic').value, category: toon() ? 'war' : category, toonKind: toon() ? ($('lifeToonKind')?.value || '') : '', era: $('lifeEra').value, warKind: toon() ? ({ battle: 'battle', vehicle: 'human', person: 'human' }[$('lifeToonKind')?.value] || '') : $('lifeWarKind').value, mode: toon() ? 'story' : $('lifeMode').value, minutes: $('lifeMinutes').value, narrator: $('lifeNarrator').value });

  // ---- form
  const MINUTES = [8, 10, 12, 15, 18, 20];
  function fillSelects(value = saved.minutes) {
    const list = $('lifeMode').value === 'film2d' ? [15,20] : MINUTES;
    $('lifeMinutes').replaceChildren(...list.map(m => { const o = document.createElement('option'); o.value = String(m); o.textContent = `${m} phút`; return o; }));
    $('lifeMinutes').value = list.includes(Number(value)) ? String(value) : String($('lifeMode').value === 'film2d' ? 15 : Plan.DEFAULT_MINUTES);
  }
  function renderCount() {
    const c = config(), n = Plan.sceneCount(c.minutes);
    if (toon()) { $('lifeCount').textContent = `Video khoảng ${c.minutes} phút = khoảng ${n} cảnh (mỗi cảnh ~${Plan.SCENE_SECONDS} giây lời đọc). Vẽ kiểu tranh phẳng có viền mực, người vẽ tay, ngay trong Muse (không cần Live3D, Blender hay Unreal).`; return; }
    if (Plan.isFilm(c)) { $('lifeCount').textContent = `Phim ${c.minutes} phút · khoảng ${Plan.filmCount(c.minutes)} cảnh, mỗi cảnh có các góc quay riêng. Ít lời thoại, có đoạn chỉ nghe tiếng động theo cảnh.`; return; }
    // Truyện 3D: không đoán số phút (công thức cũ "32–64 phút" cho 20 phút là sai); ghi số khung Blender phải vẽ theo «Chất lượng vẽ».
    // Khớp life-quality.cjs: chỉ truyện chiến tranh vẽ ít khung hơn rồi nội suy; truyện khác vẽ đủ 30 khung/giây.
    const Q = { toon1080: { label: 'Chiến tranh 2D', fps: 30, res: '1080p' }, fast: { label: 'Nhanh', fps: 12, res: '720p' }, balanced: { label: 'Cân bằng', fps: 15, res: '720p' }, best: { label: 'Đẹp nhất', fps: 30, res: '1080p' }, photo: { label: 'Ảnh thật (Cycles)', fps: 24, res: '1080p' }, live1080: { label: 'Ảnh thật 1080p (Live3D)', fps: 15, res: '1080p' }, photo720: { label: 'Ảnh thật 720p (Cycles)', fps: 15, res: '720p' }, unreal: { label: 'Unreal (thử)', fps: 15, res: '720p' } };
    const q = category === 'war' ? (Q[quality()] || Q.photo720) : Q.best, frames = Math.ceil(c.minutes * 60 * q.fps);
    $('lifeCount').textContent = `Video khoảng ${c.minutes} phút = khoảng ${n} cảnh (mỗi cảnh ~${Plan.SCENE_SECONDS} giây lời đọc). Live3D phải vẽ khoảng ${frames.toLocaleString('vi-VN')} khung (${q.res}, ${q.fps} khung/giây${q.fps < 30 ? ', rồi nội suy lên 30' : ''}). Thời gian dựng tùy máy: app đo tốc độ sau vài chục khung đầu rồi mới báo giờ còn lại.`;
  }
  function renderGroups() {
    const box = $('lifeGroups');
    if (!box.childElementCount) box.append(...Plan.CATEGORIES.map(c => { const b = button(c.label, 'topicChip', () => pickGroup(c.id)); b.dataset.group = c.id; return b; }));
    for (const b of box.children) { const on = b.dataset.group === category; b.classList.toggle('active', on); b.setAttribute('aria-pressed', String(on)); }
    const cur = $('lifeTopic').value.trim(), group = Plan.categoryOf(category);
    $('lifeWar').hidden = !toon() && category !== 'war';
    if (toon()) { const kind = $('lifeToonKind')?.selectedOptions?.[0]; $('lifeCreate').textContent = cur ? 'Viết chuyện này và làm video chiến tranh 2D' : kind && kind.value ? `Muse chọn chuyện «${kind.textContent}» và làm video` : 'Muse tự chọn chuyện chiến tranh và làm video'; return; }
    if ($('lifeMode').value === 'film2d') { $('lifeCreate').textContent = cur ? 'Làm phim 3D theo đề tài này' : 'Muse tự chọn và làm phim 3D'; return; }
    $('lifeCreate').textContent = cur ? 'Viết truyện này và làm video' : group ? `Muse chọn truyện «${group.label}» và làm video` : 'Muse tự chọn truyện và làm video';
  }
  function pickGroup(id) { category = category === id ? '' : id; updateTopicField(); remember(); renderGroups(); renderMusic(); renderCount(); }
  function renderMusic() {
    $('lifeMusicName').textContent = music ? 'Nhạc nền: ' + base(music) : category === 'war' ? 'Chưa chọn file: truyện chiến tranh dùng nhạc căng thẳng có sẵn (tự soạn, không bản quyền). Kéo âm lượng về 0 để tắt.' : 'Không nhạc nền (chỉ có giọng đọc).';
    $('lifeMusicClear').hidden = !music;
  }
  // ---- giọng đọc (tiếng Anh; giọng Microsoft miễn phí dùng chung bộ làm giọng của Muse Studio)
  function renderVoice(s) {
    const v = (s && s.story && s.story.voice) || {}, ready = v.ready || {};
    if (engineAuto && v.ready) { engineAuto = false; $('lifeEngine').value = ready.chatterbox || !ready.edge ? 'chatterbox' : 'edge'; }   // chưa tự chọn: Chatterbox khi máy đã cài; chỉ dùng Microsoft khi Chatterbox chưa cài mà Microsoft đã có
    const edge = (v.edgeVoices || []).filter(x => x.lang === 'en' || x.lang === '*');
    const cb = ready.chatterbox ? ((v.chatterbox && v.chatterbox.voices) || []) : [];
    const eng = engine(), cbAll = (v.chatterbox && v.chatterbox.voices) || [];
    const choices = eng === 'chatterbox' ? cb : edge;
    const key = eng + '|' + choices.map(x => x.id).join(',');
    const select = $('lifeVoice');
    if (key !== shownVoiceKey) {
      shownVoiceKey = key;
      const opt = x => { const o = document.createElement('option'); o.value = x.id; o.textContent = x.name; return o; };
      const group = (label, list) => { const g = document.createElement('optgroup'); g.label = label; g.append(...list.map(opt)); return g; };
      const cbGroups = [['Giọng gốc', cb.filter(x => !x.catalog && !x.own)], ['Danh mục giọng nam tiếng Anh', cb.filter(x => x.catalog)], ['Giọng clone của bạn', cb.filter(x => x.own)]].filter(([, l]) => l.length);
      const empty = eng === 'chatterbox' ? (cbAll.length ? 'Chưa cài Chatterbox: bấm «Cài Chatterbox»' : 'Chưa có giọng Chatterbox') : 'Chưa cài giọng Microsoft: bấm «Cài giọng miễn phí»';
      select.replaceChildren(...(choices.length ? (eng === 'chatterbox' ? cbGroups.map(([l, list]) => group(l, list)) : [group('Microsoft – miễn phí, cần mạng', edge)]) : [Object.assign(document.createElement('option'), { value: '', textContent: empty })]));
      const pick = choices.find(x => x.id === saved.voice) || (eng === 'chatterbox' ? choices.find(x => x.id === 'original:cat:deep-narrator') : choices.find(x => x.id === 'en-US-GuyNeural')) || choices[0];
      select.value = pick ? pick.id : '';
    }
    select.disabled = !choices.length;
    const cur = select.value, cbOn = isCb(cur);
    $('lifeEmotionBox').hidden = !cbOn || cur.startsWith('turbo:');
    $('lifeEmotionOut').textContent = emotion().toFixed(2);
    const canListen = id => !listening && !v.setupBusy && (isCb(id) ? ready.chatterbox : ready.edge);
    $('lifeListen').disabled = !cur || !canListen(cur);
    $('lifeListen').textContent = listening === cur && cur ? 'Đang tạo giọng…' : '▶ Nghe thử giọng';
    $('lifeSetup').hidden = eng === 'chatterbox';
    $('lifeCbSetup').hidden = eng !== 'chatterbox';
    $('lifeCloneBox').hidden = eng !== 'chatterbox';
    $('lifeSetup').disabled = Boolean(v.setupBusy);
    $('lifeSetup').textContent = v.setupBusy ? 'Đang cài giọng…' : ready.edge ? 'Cài lại giọng miễn phí' : 'Cài giọng miễn phí';
    $('lifeCbSetup').disabled = Boolean(v.setupBusy);
    $('lifeCbSetup').textContent = ready.chatterbox ? 'Cài lại Chatterbox' : 'Cài Chatterbox (giọng truyền cảm)';
    renderVoiceList(v, edge, canListen);
    let info = '';
    const c = v.chatterbox || {};
    if (v.setupBusy) info = v.setupMessage || 'Đang cài giọng…';
    else if (v.setupError) info = v.setupError;
    else if (cbOn) info = `Chatterbox (Resemble AI, mã nguồn mở MIT) đọc ngay trên máy${c.gpu ? ', bằng card ' + c.gpu : ', bằng CPU (máy không có card NVIDIA nên chậm)'}. Lần nghe thử đầu của mỗi mô hình phải tải khoảng 3 GB.${c.speed ? ` Đo trên máy bạn: 1 phút lời đọc mất khoảng ${Math.max(1, Math.round(c.speed))} phút để tạo.` : ''} Mỗi file có dấu nước ẩn (không nghe thấy) của Resemble.`;
    else if (eng === 'chatterbox' && !ready.chatterbox) info = 'Chưa cài Chatterbox. Bấm «Cài Chatterbox» (giọng truyền cảm chạy trên máy, nặng 4–7 GB kể cả mô hình), hoặc đổi «Bộ giọng» sang Microsoft.';
    else if (eng === 'edge' && !ready.edge) info = 'Chưa cài giọng Microsoft. Bấm «Cài giọng miễn phí» (cần Python 3.10–3.13 và có mạng), hoặc đổi «Bộ giọng» sang Chatterbox.';
    else if (!ready.edge && !ready.chatterbox) info = 'Chưa cài giọng. Bấm «Cài giọng miễn phí» (giọng Microsoft, cần Python 3.10–3.13 và có mạng) hoặc «Cài Chatterbox» (giọng truyền cảm chạy trên máy, nặng 4–7 GB).';
    else info = 'Lời đọc và chữ trên video luôn bằng tiếng Anh (làm cho khán giả nước ngoài). Giọng Microsoft cần có mạng lúc đọc.';
    $('lifeVoiceInfo').textContent = info;
    if (v.ready && !ready.edge && !ready.chatterbox && !advancedShown) { advancedShown = true; $('lifeAdvanced').open = true; }
  }
  // Danh sách giọng có nút «Nghe thử» từng giọng: các giọng Chatterbox (giọng gốc + giọng từ file mẫu của bạn) và giọng nam tiếng Anh của Microsoft.
  let shownListKey = '';
  function renderVoiceList(v, edge, canListen) {
    const box = $('lifeVoiceList'), ready = v.ready || {};
    const cb = (v.chatterbox && v.chatterbox.voices) || [];
    const male = edge.filter(x => /male/i.test(x.gender || '') && !/female/i.test(x.gender || '')).slice(0, 14);
    const eng = engine();
    const rows = eng === 'chatterbox' ? cb.map(x => ({ ...x, kind: x.catalog ? 'Danh mục' : x.own ? 'Clone' : 'Giọng gốc' })) : male.map(x => ({ ...x, kind: 'Microsoft', desc: x.locale || '' }));
    const key = eng + '|' + rows.map(x => x.id).join(',') + '|' + listening + '|' + ready.chatterbox + ready.edge + v.setupBusy + '|' + $('lifeVoice').value;
    if (key === shownListKey) return;
    shownListKey = key;
    const nCat = cb.filter(x => x.catalog && x.model === 'original').length;
    const head = node('p', 'hint', eng === 'chatterbox'
      ? `Nghe thử rồi bấm «Chọn». Có ${nCat} giọng nam tiếng Anh trong danh mục (giọng tổng hợp, được phép dùng thương mại), mỗi giọng đọc được bằng bản đầy đủ (chỉnh cảm xúc) hoặc Turbo (nhanh). Thêm giọng của bạn ở ô «Thêm giọng clone» bên dưới.${ready.chatterbox ? '' : ' Cần cài Chatterbox trước khi nghe thử.'}`
      : 'Nghe thử rồi bấm «Chọn». Giọng nam tiếng Anh của Microsoft (cần mạng lúc đọc).');
    box.replaceChildren(head, ...rows.map(x => {
      const row = node('div', 'voiceRow' + ($('lifeVoice').value === x.id ? ' active' : ''));
      const name = node('span', 'voiceName', x.name);
      const desc = node('small', 'hint', `${x.kind}${x.desc ? ' · ' + x.desc : ''}${x.kind === 'Chatterbox' && !ready.chatterbox ? ' · cần cài Chatterbox' : ''}`);
      const play = button(listening === x.id ? 'Đang tạo…' : '▶ Nghe thử', 'secondary', () => listen(x.id), !canListen(x.id));
      const pick = button($('lifeVoice').value === x.id ? 'Đang dùng' : 'Chọn', 'secondary', () => { if ([...$('lifeVoice').options].some(o => o.value === x.id)) { $('lifeVoice').value = x.id; $('lifeVoice').onchange(); } }, $('lifeVoice').value === x.id || ![...$('lifeVoice').options].some(o => o.value === x.id));
      row.append(name, desc, play, pick);
      if (x.own && x.model === 'original') row.append(button('Xóa', 'secondary', async () => { if (!confirm(`Xóa giọng clone «${x.name.split(' – ')[0]}»?`)) return; const r = await call('storyRemoveVoice', x.cloneKey); if (r) render(r); }));
      return row;
    }));
  }
  async function listen(id) {
    listening = id; renderVoice(lastState);
    try {
      const file = await call('storyListen', { engine: isCb(id) ? 'chatterbox' : 'edge', voice: id, tempo: tempo(), volume: voiceVolume(), exaggeration: emotion(), text: category === 'war' ? WAR_SAMPLE : SAMPLE });
      if (file) { audio = audio || new Audio(); audio.src = localFileUrl(file); audio.play().catch(() => {}); }
    } finally { listening = false; renderVoice(lastState); }
  }
  function renderLock(s) {
    const ok = Boolean(s.license && s.license.plan === 'lifetime');
    $('lifeLock').hidden = ok; $('lifeBody').hidden = !ok;
    $('lifeLockText').textContent = 'Tab này chỉ dành cho gói Vĩnh viễn. Bản dùng thử, gói 30 ngày và gói Năm không dùng được. Nâng cấp lên gói Vĩnh viễn rồi nhập key mới.';
  }

  // ---- danh sách truyện
  const STATUS = { writing: 'Đang viết truyện', draft: 'Truyện chưa viết xong', script: 'Truyện đã sẵn sàng', building: 'Đang dựng video', done: 'Đã dựng xong' };
  const look = () => (window.museLifeLook && window.museLifeLook() === 'toon' ? 'toon' : '');   // tab «Hoạt hình» (vẽ bằng toon3d) hay «Truyện đời thường»
  const runsOf = s => Object.entries((s.life && s.life.runs) || {}).map(([id, meta]) => ({ id, meta })).filter(r => (r.meta.look === 'toon' ? 'toon' : '') === look()).sort((a, b) => (b.meta.createdAt || 0) - (a.meta.createdAt || 0));
  function copyButton(label, value, done) {
    return button(label, 'secondary', async () => { try { await navigator.clipboard.writeText(value); toast(done); } catch { toast('Không sao chép được. Hãy chọn chữ rồi nhấn Ctrl+C.'); } });
  }
  const foldOpen = new Map();
  function publishBox(meta, id) {
    const p = meta.publish, title = (p && p.title) || meta.title || meta.name || '', box = node('div', 'publishBox');
    const whole = node('details', 'publishWhole'), head = node('summary', 'publishHead', 'Thông tin đăng YouTube'), body = node('div', 'publishBody');
    whole.open = foldOpen.has(id) ? foldOpen.get(id) : true;
    head.addEventListener('click', () => foldOpen.set(id, !whole.open));
    whole.addEventListener('toggle', () => foldOpen.set(id, whole.open));
    whole.append(head, body); box.append(whole);
    const input = node('input', 'publishTitle'); input.type = 'text'; input.readOnly = true; input.value = title; input.onfocus = () => input.select();
    const row = node('div', 'publishRow'); row.append(input, copyButton('Sao chép tiêu đề', title, 'Đã sao chép tiêu đề.'));
    body.append(row);
    const tl = meta.titleList, ideas = node('div', 'publishIdeas'), warTitles = Plan.warTitleMode(meta);
    if (tl && tl.titles && tl.titles.length) {
      ideas.append(node('small', 'hint', warTitles ? `${tl.offline ? 'Gợi ý tại chỗ' : 'Muse viết'}: ${tl.titles.length} tiêu đề tiếng Anh (Sao chép chỉ lấy tiếng Anh):` : `Muse viết ${tl.titles.length} tiêu đề khác (bấm Sao chép cái bạn chọn):`));
      tl.titles.forEach((x, i) => {
        const n = i + 1, inp = node('input', 'publishIdea'), r = node('div', 'publishRow'); inp.type = 'text'; inp.readOnly = true; inp.value = x.t; inp.onfocus = () => inp.select();
        r.append(inp, copyButton('Sao chép', x.t, 'Đã sao chép tiêu đề.'));
        ideas.append(r);
        if (x.vi) ideas.append(node('small', 'hint', 'Nghĩa tiếng Việt: ' + x.vi));
        const tags = [n === tl.best ? 'Đề xuất: hút nhấp nhất' : '', n === tl.safe && n !== tl.best ? (warTitles ? 'Cách diễn đạt thận trọng' : 'Trung thực nhất') : ''].filter(Boolean);
        if (tags.length) { const b = node('small', 'hint', tags.join(' · ')); b.style.cssText = 'color:#2fb98f;font-weight:600;'; ideas.append(b); }
      });
    }
    if (tl?.reason) ideas.append(node('small', 'hint', tl.reason));
    if (meta.status === 'done' || meta.status === 'script') ideas.append(button(titlesBusy === id ? 'Muse đang viết tiêu đề…' : warTitles ? (tl ? 'Gợi ý lại tiêu đề tiếng Anh' : 'Gợi ý tiêu đề tiếng Anh + nghĩa Việt') : (tl ? 'Viết lại 10 tiêu đề' : 'Muse viết 10 tiêu đề hút nhấp'), 'secondary', async () => {
      titlesBusy = id; runsKey = ''; render(lastState);
      try { const r = await call('lifeTitles', { runId: id }); if (warTitles) { if (r?.titles?.length) toast(`Có ${r.titles.length} gợi ý tiêu đề${r.offline ? ' tại chỗ' : ''}.`); else if (r?.reason) toast(r.reason); } else if (r) toast('Muse đã viết 10 tiêu đề. Xem trong khung «Thông tin đăng YouTube».'); }
      finally { titlesBusy = ''; await refresh(); }
    }, Boolean(titlesBusy)));
    body.append(ideas);
    if (p) {
      const more = node('details', 'publishMore'), desc = node('textarea', 'publishDesc'), tags = node('textarea', 'publishTags');
      desc.readOnly = true; desc.rows = 9; desc.value = p.description || ''; tags.readOnly = true; tags.rows = 2; tags.value = (p.tags || []).join(', ');
      more.append(node('summary', '', 'Mô tả (có chương, đã gồm hashtag) và thẻ'), desc, copyButton('Sao chép mô tả', desc.value, 'Đã sao chép mô tả.'), tags, copyButton('Sao chép thẻ', tags.value, 'Đã sao chép thẻ.'));
      body.append(more);
      if (meta.publishFile) body.append(node('small', 'hint', 'Cả ba đã được lưu trong file tieu-de-youtube.txt cạnh video (bấm «Mở video» để tới thư mục).'));
    }
    return box;
  }
  // ---- ảnh bìa YouTube: vẽ ngay trong giao diện bằng cùng bộ vẽ với video (mặt cận + chữ hook to), 3 ảnh khác nhau, lưu cạnh video
  const THUMB_N = 3;
  $('lifeBlenderStop').addEventListener('click', () => call('lifeCancel'));
  $('lifeStudio')?.addEventListener('click', async () => { try { await call('lifeOpenStudio',{}); toast('Đang mở Live3D Studio…'); } catch (e) { toast(e.message || String(e)); } });
  $('lifeBlender').addEventListener('click', async () => {
    try { const r=await call('lifeChooseBlender',{});if(r?.path)toast('Đã chọn Blender: '+r.path); }
    catch(e){toast(e.message);}
  });
  async function drawBlenderThumb(ctx,id,index,text){
    const r=await call('lifeBlenderThumb',{runId:id,index});
    if(!r?.image)throw Error('Bộ dựng chưa trả ảnh bìa.');
    const image=await createImageBitmap(new Blob([r.image],{type:'image/jpeg'}));
    const g=ctx.canvas.getContext('2d');g.drawImage(image,0,0,1920,1080);image.close();
    if(text && r.source==='live3d'){
      const band=g.createLinearGradient(0,800,0,1080);
      band.addColorStop(0,'rgba(12,10,8,0)');band.addColorStop(1,'rgba(12,10,8,.85)');
      g.fillStyle=band;g.fillRect(0,800,1920,280);
      g.font='bold 104px Georgia, serif';g.textAlign='center';g.textBaseline='middle';
      g.lineJoin='round';g.lineWidth=10;g.strokeStyle='#211a11';g.fillStyle='#f4dfab';
      g.strokeText(text,960,964,1690);g.fillText(text,960,964,1690);
    } else if(text){
      g.font='900 112px system-ui';g.textAlign='center';g.textBaseline='middle';
      g.lineJoin='round';g.lineWidth=14;g.strokeStyle='#18161a';g.fillStyle='#fff2bd';
      g.strokeText(text,960,914,1690);g.fillText(text,960,914,1690);
    }
    return r.moment;
  }
  // Nhân vật 3D của Muse (lính ta, xe, quân địch) tách nền: Live3D dựng mỗi vai hai lần cùng góc máy (có / không có nhân vật), ở đây lấy phần khác nhau làm lớp tách nền.
  // Dựng một lần cho cả 3 ảnh bìa (nhớ trong ctx). Lỗi dựng không làm hỏng ảnh bìa: chỉ còn nền và chữ.
  async function loadCuts(ctx, id, reuse) {
    if (ctx.cuts !== undefined) return ctx.cuts;
    ctx.cuts = null;
    let r = null;
    try { r = await call('lifeThumbCut', { runId: id, reuse: reuse === true, force: reuse !== true }); }   // «Tạo ảnh bìa» dựng mới; «Vẽ lại chữ» dùng lại ảnh đã dựng
    catch (e) { toast('Chưa dựng được nhân vật 3D cho ảnh bìa (' + e.message + '). Ảnh bìa chỉ có nền và chữ.'); return null; }
    if (!r || !Array.isArray(r.cuts)) return null;
    const bmp = async bytes => bytes ? createImageBitmap(new Blob([bytes])).catch(() => null) : null;
    const cuts = {};
    for (const c of r.cuts) {
      const [a, b] = [await bmp(c.a), await bmp(c.b)];
      const cut = a && b ? lifeThumbText.makeCutout(a, b) : null;
      if (cut) cuts[c.role] = cut;
      for (const x of [a, b]) if (x && x.close) x.close();
      await new Promise(res => setTimeout(res, 0));
    }
    ctx.cuts = Object.keys(cuts).length ? cuts : null;
    return ctx.cuts;
  }
  // Ảnh bìa (truyện chiến tranh), kiểu phối ảnh: nền minh họa Muse vẽ + nhân vật 3D của Muse tách nền ở tiền cảnh + dải cọ đỏ với chữ ngắn.
  // reuse = true: chỉ dùng ảnh đã có (không tốn thêm lượt vẽ); chưa có nền thì trả null.
  async function drawAiThumb(ctx, id, index, text, reuse) {
    const r = await call('lifeThumbArt', { runId: id, index, reuse: reuse === true });
    if (!r || !r.back) return null;
    const back = await createImageBitmap(new Blob([r.back])).catch(() => null);
    if (!back) return null;
    const cuts = await loadCuts(ctx, id, reuse);
    try { await document.fonts.load('900 100px MapImpact'); } catch { /* dùng font dự phòng */ }
    lifeThumbText.composeCut(ctx.canvas.getContext('2d'), { back, cuts: cuts || {}, index, lines: text ? Plan.thumbLines(text, 2) : [] });
    if (back.close) back.close();
    return { source: 'ai' };
  }
  // Tab «Chiến tranh 2D»: Muse vẽ trọn ảnh bìa theo kiểu 2D (khung cận mặt do bộ vẽ 2D vẽ làm tham chiếu); app chỉ viết chữ. Không bao giờ dùng cảnh 3D.
  async function drawToonThumb(ctx, id, index, text, reuse) {
    const r = await call('lifeToonThumb', { runId: id, index, reuse: reuse === true });
    if (!r || !r.image) { if (reuse) return null; throw Error('Bộ vẽ 2D chưa trả ảnh bìa.'); }
    const back = await createImageBitmap(new Blob([r.image])).catch(() => null);
    if (!back) throw Error('Không đọc được ảnh bìa.');
    try { await document.fonts.load('900 100px MapImpact'); } catch { /* dùng font dự phòng */ }
    lifeThumbText.composeToon(ctx.canvas.getContext('2d'), { back, index, lines: text ? Plan.thumbLines(text, 2) : [] });
    if (back.close) back.close();
    if (r.error) toast(`Muse chưa vẽ được ảnh bìa ${index + 1} (${String(r.error).slice(0, 140)}). Tạm dùng khung 2D cận cảnh; bấm «Vẽ lại 3 ảnh bìa» để thử Muse lại.`);
    return { source: r.source || 'muse' };
  }
  async function thumbJpeg(canvas) {
    let bytes = null;
    for (const q of [0.92, 0.85, 0.78, 0.7]) {
      const blob = await new Promise(r => canvas.toBlob(r, 'image/jpeg', q));
      if (!blob) throw Error('Không mã hóa được ảnh bìa.');
      bytes = new Uint8Array(await blob.arrayBuffer());
      if (bytes.length <= 1900000) break;      // YouTube nhận ảnh bìa tối đa 2 MB
    }
    return bytes;
  }
  async function thumbPrepare(id, meta) {
    const r = await call('lifeScript', { runId: id });
    if (!r || !r.script) { toast('Chưa có truyện để làm ảnh bìa.'); return null; }
    const { script } = Plan.normalizeScript(r.script);
    const tl = Plan.compile(script, { style: meta.style });
    if (!thumbDrawer) { const canvas=document.createElement('canvas');canvas.width=1920;canvas.height=1080;thumbDrawer={canvas}; }
    return {script,tl,canvas:thumbDrawer.canvas};
  }
  const freshMeta = (id, meta) => (((lastState || {}).life || {}).runs || {})[id] || meta;
  async function makeThumbs(id, meta) {
    thumbBusy = id; runsKey = ''; render(lastState);
    try {
      const m = freshMeta(id, meta), ctx = await thumbPrepare(id, m);
      if (!ctx) return;
      const moments = Plan.thumbMoments(ctx.tl, THUMB_N), texts = Plan.thumbTexts(ctx.script, m.titleList);
      if (m.look === 'toon') {
        for (let i = 0; i < THUMB_N; i++) {
          const text = texts.length ? texts[i % texts.length].text : '';
          toast(`Muse đang vẽ ảnh bìa 2D ${i + 1}/${THUMB_N} (khoảng 1–3 phút)…`);
          const actual = await drawToonThumb(ctx, id, i, text, false);
          await call('lifeThumbSet', { runId: id, index: i, image: await thumbJpeg(ctx.canvas), text, spec: { ...actual, theme: i } });
          await new Promise(r => setTimeout(r, 0));
        }
        toast(`Đã vẽ ${THUMB_N} ảnh bìa. Xem trong thẻ truyện, bấm «Lưu…» để chép ra nơi khác.`);
        return;
      }
      const count = ctx.tl.era ? (m.nativeThumbFrames?.length || ctx.tl.scenes.filter(s => s.nativeStage).length) : moments.length;
      if (!count && ctx.tl.era) throw Error('Chưa có cảnh Live3D để làm ảnh bìa.');
      const total = Math.min(THUMB_N,count);
      for (let i = 0; i < total; i++) {
        const text = texts.length ? texts[i % texts.length].text : '';
        let actual = null;
        if (ctx.tl.era) {
          if (i === 0) { toast('Đang dựng nhân vật 3D của Muse cho ảnh bìa (khoảng 2–4 phút)…'); await loadCuts(ctx, id, false); }
          toast(`Muse đang vẽ nền cho ảnh bìa ${i + 1}/${total} (khoảng 1–3 phút)…`); actual = await drawAiThumb(ctx,id,i,text,false);
        }
        if (!actual) actual = await drawBlenderThumb(ctx,id,i,text);
        const spec = { ...(actual || moments[i]), theme: i };
        await call('lifeThumbSet', { runId: id, index: i, image: await thumbJpeg(ctx.canvas), text, spec });
        await new Promise(r => setTimeout(r, 0));          // nhường giao diện giữa các ảnh
      }
      toast(`Đã vẽ ${Math.min(THUMB_N,count)} ảnh bìa. Xem trong thẻ truyện, bấm «Lưu…» để chép ra nơi khác.`);
    } catch (e) { toast('Không vẽ được ảnh bìa: ' + e.message); }
    finally { thumbBusy = ''; await refresh(); }
  }
  async function redrawThumb(id, meta, index, text) {
    const m = freshMeta(id, meta), t = m.thumbs && m.thumbs[index];
    if (!t) return;
    thumbBusy = id; runsKey = ''; render(lastState);
    try {
      const ctx = await thumbPrepare(id, m);
      if (!ctx) return;
      if (m.look === 'toon') {
        if (!await drawToonThumb(ctx, id, index, text, true)) throw Error('Chưa có ảnh bìa 2D. Bấm «Tạo 3 ảnh bìa» trước.');
        await call('lifeThumbSet', { runId: id, index, image: await thumbJpeg(ctx.canvas), text, spec: t.spec });
        toast(`Đã vẽ lại ảnh bìa ${index + 1}.`);
        return;
      }
      const ai = ctx.tl.era ? await drawAiThumb(ctx,id,index,text,true) : null;   // «Vẽ lại chữ» dùng lại nền Muse đã vẽ, không tốn thêm lượt
      if (!ai) await drawBlenderThumb(ctx,id,index,text);
      await call('lifeThumbSet', { runId: id, index, image: await thumbJpeg(ctx.canvas), text, spec: t.spec });
      toast(`Đã vẽ lại ảnh bìa ${index + 1}.`);
    } catch (e) { toast('Không vẽ lại được ảnh bìa: ' + e.message); }
    finally { thumbBusy = ''; await refresh(); }
  }
  function thumbBox(meta, id) {
    const box = node('div', 'lifeThumbs'), grid = node('div', 'lifeThumbGrid');
    box.append(node('small', 'hint', thumbBusy === id ? 'Đang vẽ ảnh bìa… (dựng nhân vật 3D và vẽ nền mất vài phút, đừng chạy hàng đợi khác lúc này)' : 'Ảnh bìa YouTube 1920×1080 (dưới 2 MB), lưu cạnh video trong thư mục anh-bia. Sửa chữ rồi bấm «Vẽ lại chữ» nếu muốn đổi (dùng lại nền và nhân vật, không tốn thêm lượt vẽ).'));
    (meta.thumbs || []).forEach((t, i) => {
      if (!t) return;
      const fig = node('div', 'lifeThumb'), img = node('img'), input = node('input'), row = node('div', 'publishRow');
      img.src = localFileUrl(t.file) + '?v=' + (t.at || 0); img.alt = `Ảnh bìa ${i + 1}: ${t.text || ''}`;
      input.type = 'text'; input.maxLength = 40; input.value = t.text || ''; input.setAttribute('aria-label', `Chữ trên ảnh bìa ${i + 1}`);
      row.append(button('Vẽ lại chữ', 'secondary', () => redrawThumb(id, meta, i, input.value), Boolean(thumbBusy)), button('Lưu…', 'primary', async () => { const r = await call('lifeThumbSave', { runId: id, index: i }); if (r && r.file) toast('Đã lưu ảnh bìa: ' + r.file); }));
      fig.append(img, input, row); grid.append(fig);
    });
    box.append(grid);
    return box;
  }
  function renderRuns(s) {
    const info = s.life || {}, runs = runsOf(s), write = info.write || {}, build = info.build || {};
    const key = JSON.stringify([look(), Boolean(s.active), Boolean(s.starting), Boolean(s.merging), info.busy, info.phase, info.progress, info.error, info.runId, write.progress, write.done, write.total, build.phase, build.progress, build.done, build.total, build.previewAt, build.ueLog, build.stagePct, (build.builtWarn || []).join('|'), (build.renderTrace || []).join('|'), titlesBusy, thumbBusy,
      runs.map(r => [r.id, r.meta.status || '', r.meta.output || '', r.meta.builtAt || 0, r.meta.error || '', (r.meta.renderTrace || []).join('|'), r.meta.name || '', r.meta.publish ? 1 : 0, r.meta.titleList ? r.meta.titleList.at : 0, (r.meta.thumbs || []).map(t => (t ? t.at : 0)).join(',')])]);
    if (key === runsKey) return;
    runsKey = key;
    const hint = $('lifeRunHint');
    const settingUp = info.busy && info.phase === 'blender';
    $('lifeBlenderSetupStatus').hidden = !settingUp;
    $('lifeBlenderSetupText').textContent = settingUp ? info.progress : '';
    $('lifeBlender').disabled = Boolean(info.busy);
    if (settingUp) hint.textContent = 'Đang chuẩn bị Blender';
    else if (info.busy && info.phase === 'write') hint.textContent = `Đang viết truyện · ${write.done || 0}/${write.total || '?'} cảnh`;
    else if (info.busy && info.phase === 'build') hint.textContent = build.phase === 'mux' ? (build.progress || 'Đang xuất MP4') : build.total ? `Đang dựng video · ${Math.round(100 * (build.done || 0) / build.total)}%` : 'Đang dựng video';
    hint.hidden = !info.busy; $('lifeIdleHint').hidden = Boolean(info.busy);
    $('lifeRuns').replaceChildren(...runs.map(({ id, meta }) => {
      const mine = info.runId === id, writing = mine && info.busy && info.phase === 'write', building = mine && info.busy && info.phase === 'build';
      const err = !info.busy && mine && info.error ? info.error : meta.error || '';
      const box = node('div', 'restoreRun' + (meta.status === 'done' ? ' done' : err ? ' error' : ''));
      const top = node('div', 'restoreRunTop'), title = node('strong', '', meta.name || id);
      top.append(title, node('span', '', writing ? 'Đang viết truyện' : building ? 'Đang dựng video' : (STATUS[meta.status] || '') + (meta.scenes ? ` · ${meta.scenes} cảnh` : '') + (meta.seconds ? ` · ${Math.floor(meta.seconds / 60)}:${String(meta.seconds % 60).padStart(2, '0')}` : '')));
      const bar = node('div', 'autoBar'); bar.setAttribute('role', 'progressbar');
      const fill = document.createElement('i');
      const pct = writing ? (write.done || 0) / Math.max(1, write.total || 1) : building ? (build.phase === 'mux' ? (build.stagePct ?? 0) : !build.done && Number.isFinite(build.stagePct) ? build.stagePct : (build.done || 0) / Math.max(1, build.total || 1)) : meta.status === 'done' ? 1 : 0;
      fill.style.width = Math.round(100 * pct) + '%'; bar.append(fill);
      const text = node('p', 'restoreRunText');
      if (writing) text.textContent = write.progress || info.progress || 'Muse đang viết truyện…';
      else if (building) text.textContent = (build.busy ? build.progress : '') || info.progress || 'Đang dựng video…';
      else if (err) { text.textContent = err; text.classList.add('warn'); }
      else if (meta.status === 'done') text.textContent = 'Video hoàn chỉnh: ' + base(meta.output) + '.';
      else if (meta.status === 'draft') { text.textContent = 'Truyện chưa viết xong. Bấm «Viết tiếp» để Muse làm tiếp từ chỗ dở (phần đã viết được giữ lại).'; text.classList.add('warn'); }
      else if (meta.status === 'script') text.textContent = 'Truyện đã sẵn sàng. Bấm «Xem và sửa truyện» để kiểm tra, hoặc «Dựng video» để làm luôn.';
      const extra = [];
      if (building && (build.builtWarn || []).length) { const w = node('p', 'restoreRunText warn', 'Hình chưa khớp hẳn kịch bản: ' + build.builtWarn.join('; ') + '.'); extra.push(w); }   /* Live3D báo vật phải thay gần đúng hoặc chưa dựng được */
      if (building && build.preview) { if (liveAt !== build.previewAt) { live.src = localFileUrl(build.preview); liveAt = build.previewAt; } extra.push(live); } else liveAt = 0;
      if (!building && ((meta.output && meta.status === 'done') || (meta.status === 'script' && Plan.warTitleMode(meta)))) extra.push(publishBox(meta, id));
      if (!building && !writing && ((meta.thumbs || []).some(Boolean) || thumbBusy === id)) extra.push(thumbBox(meta, id));
      if (meta.output && meta.status === 'done' && !building) { const video = node('video', 'restoreVideo'); video.controls = true; video.preload = 'metadata'; video.src = localFileUrl(meta.output); extra.push(video); }
      const actions = node('div', 'restoreRunActions');
      const busy = Boolean(info.busy || s.active || s.starting || s.merging || s.packaging);
      const active = build.runId === id;
      const trace = [...new Set([...(meta.renderTrace || []), ...(active ? build.renderTrace || [] : [])])].slice(-40);
      const renderLog = [active ? build.progress : '', active && build.total > 0 ? `Khung cảnh đã xử lý: ${build.done || 0}/${build.total}` : '', ...trace, err].filter(Boolean).join('\n');
      if (renderLog) actions.append(copyButton('Sao chép log', 'Muse · Log dựng\n'+(meta.name || id)+'\n\n'+renderLog, 'Đã sao chép log dựng. Bấm Ctrl+V để dán.'));
      if (writing || building) actions.append(button(writing ? 'Dừng viết' : 'Dừng dựng', 'secondary', async ev => { const b = ev?.currentTarget; if (b) { b.disabled = true; b.textContent = 'Đang dừng…'; } await call('lifeCancel'); await refresh(); }));   // bấm là đổi chữ ngay, không để người dùng tưởng nút hỏng
      // Dựng bằng Unreal: luôn có nút lấy log trên ô video đang dựng (và khi vừa lỗi), không cần đợi lỗi
      const ueLog = mine && build.ueLog;
      if (ueLog && (building || err)) actions.append(
        button('Sao chép log', 'secondary', async () => { try { const r = await call('lifeUnrealCopyLog', { file: ueLog, note: err || (build.progress || '') }); toast(r && r.file ? 'Đã sao chép log Unreal. Dán (Ctrl+V) để gửi.' : 'Chưa có tệp log.'); } catch (e) { toast(e.message); } }),
        button('Mở thư mục log', 'secondary', () => call('lifeUnrealOpenLog', { file: ueLog }).catch(e => toast(e.message))));
      else {
        if (meta.status === 'draft') actions.append(button('Viết tiếp', 'primary', async () => { if (!voiceOk()) return; const r = await call('lifeMake', { resumeId: id, auto: $('lifeAuto').checked, voice: $('lifeVoice').value, emotion: emotion(), tempo: tempo(), voiceVolume: voiceVolume() }); if (r) await refresh(); }, busy));
        if (['script', 'done'].includes(meta.status)) {
          actions.append(button(meta.status === 'done' ? 'Dựng lại' : 'Dựng video', meta.status === 'done' ? 'secondary' : 'primary', async () => {
            if (!voiceOk()) return;
            const r = await call('lifeRender', { runId: id, voice: $('lifeVoice').value, emotion: emotion(), style: $('lifeStyle').value, tempo: tempo(), voiceVolume: voiceVolume(), music, musicVolume: musicVolume(), workers: workers(), quality: quality(), subtitle: subtitle() });
            if (r) await refresh();
          }, busy));
          actions.append(button('Xem và sửa truyện', 'secondary', () => openEditor(id), busy));
          actions.append(button(thumbBusy === id ? 'Đang vẽ ảnh bìa…' : (meta.thumbs || []).some(Boolean) ? 'Vẽ lại 3 ảnh bìa' : 'Tạo 3 ảnh bìa', 'secondary', () => makeThumbs(id, meta), Boolean(thumbBusy)));
        }
        if (meta.status === 'done') {
          actions.append(button('Lưu video…', 'primary', async () => { const r = await call('lifeSave', { runId: id }); if (r && r.file) toast('Đã lưu video: ' + r.file); }));
          actions.append(button('Mở video', 'secondary', () => call('lifeReveal', { runId: id })));
        } else actions.append(button('Mở thư mục', 'secondary', () => call('lifeReveal', { runId: id })));
        actions.append(button('Xóa', 'secondary', async () => {
          const pick = await askDelete({ title: 'Xóa truyện này?', text: `«${meta.name || id}» sẽ bị bỏ khỏi danh sách.`, label: `Xóa luôn file đã lưu về máy (thư mục TruyenDoiThuong/${id}: truyện, lời đọc, video)`, hint: 'File được chuyển vào Thùng rác nên khôi phục được. Bản bạn đã bấm «Lưu video…» ra nơi khác không bị đụng tới.' });
          if (!pick) return;
          const r = await call('lifeRemove', { runId: id, deleteFiles: pick.files });
          if (r) { await refresh(); toast(pick.files ? 'Đã xóa truyện và chuyển file đã lưu vào Thùng rác.' : 'Đã xóa truyện khỏi danh sách (file vẫn còn trong thư mục).'); }
        }));
      }
      const recipe = meta.look === 'toon' ? null : Plan.recipeOf(meta.storyRecipe), TOON_KIND = { vehicle: 'Đời sống bên trong một cỗ xe / đơn vị', battle: 'Trận đánh kể từng bước', person: 'Chuyện một người có thật' };   // Chiến tranh 2D: hiện kiểu tập của tab, không hiện «hướng tập» của tab 3D
      const kindLine = meta.look === 'toon' ? 'Kiểu tập: ' + (TOON_KIND[meta.toonKind] || 'Muse tự chọn') : recipe ? 'Kiểu kể: ' + recipe.label : '';
      box.append(top, ...(Plan.isFilm(meta) ? [node('p', 'hint', `Phim 3D · ${meta.minutes} phút`)] : []), ...(kindLine ? [node('p', 'hint', kindLine)] : []), bar, text, ...extra, actions);
      return box;
    }));
  }

  // ---- tạo truyện
  async function create() {
    const c = config(), bad = Plan.problems(c);
    if (bad.length) { toast(bad[0]); $('lifeTopic').focus(); return; }
    if (!voiceOk()) return;
    $('lifeCreate').disabled = true;
    try {
      const fresh = await call('lifeMake', { look: look(), toonKind: c.toonKind, topic: c.topic, category: c.category, era: c.era, warKind: c.warKind, mode: c.mode, minutes: c.minutes, narrator: c.narrator, nativeStage: c.nativeStage, style: $('lifeStyle').value, voice: $('lifeVoice').value, emotion: emotion(), tempo: tempo(), voiceVolume: voiceVolume(), music, musicVolume: musicVolume(), workers: workers(), quality: quality(), subtitle: subtitle(), auto: $('lifeAuto').checked });
      if (fresh) {
        $('lifeForm').open = false;
        toast(!c.topic ? 'Muse đang chọn truyện và viết. Tên truyện hiện ở danh sách ngay khi có dàn ý.' : $('lifeAuto').checked ? 'Muse đang viết truyện. Các bước vẽ, đọc, ghép nhạc sẽ tự chạy tiếp.' : 'Muse đang viết truyện. Viết xong bạn xem và sửa rồi bấm «Dựng video».');
        await refresh();
      }
    } finally { $('lifeCreate').disabled = Boolean(lastState && createBlocked(lastState)); }
  }

  // ---- xem và sửa truyện
  let edit = null, preview = 0;
  const field = (label, control) => { const l = node('label', 'mapField'); l.append(node('span', '', label), control); return l; };
  function sceneCard(sc, i) {
    const card = node('details', 'mapEra'), head = node('summary', '');
    const showHead = () => { head.textContent = `${i + 1}. ${sc.title || sc.place || '(chưa có tên)'} · ${sc.place || ''}`; };
    showHead(); card.append(head);
    const who = (sc.actors || []).map(a => `${a.id}${a.at ? ' @' + a.at : ''}`).join(', ');
    card.append(node('small', 'hint', `Bối cảnh: ${sc.place || '?'} · ${sc.tod || ''}${who ? ' · ' + who : ''}`));
    const nar = node('textarea'); nar.value = sc.narration || ''; nar.maxLength = 1400; nar.rows = 5;
    const count = node('small', 'hint', ''), showCount = () => { count.textContent = `${Plan.words(nar.value)} từ · ${Plan.splitSentences(nar.value).length} câu · khoảng ${Math.round(Plan.estimateSpoken(nar.value))} giây khi đọc`; };
    nar.oninput = () => { sc.narration = nar.value; showCount(); }; showCount();
    const place = node('select'), time = node('select');
    const choice = (id, label) => { const o = node('option', '', label); o.value = id; return o; };
    place.replaceChildren(...Object.entries(Plan.PLACES).map(([id, v]) => choice(id, v.label)));
    place.value = Plan.placeOf(sc.place);
    time.replaceChildren(...Object.entries(Plan.TODS).map(([id, v]) => choice(id, v)));
    time.value = Plan.todOf(sc.tod);
    const info = card.querySelector('small');
    const change = () => {
      sc.place = place.value; sc.tod = time.value;
      info.textContent = `Bối cảnh: ${sc.place} · ${sc.tod}`;
      showHead();
      if (!$('lifePreviewBox').hidden) showPreview(i, { keepTime: true });
    };
    place.onchange = time.onchange = change;
    const opts = node('div', 'mapRow'); opts.append(field('Bối cảnh', place), field('Giờ trong ngày', time));
    if (Plan.isFilm(edit?.script)) card.append(node('p', 'hint', sc.action || ''), opts, field('Lời thoại tiếng Anh (để trống nếu cảnh im lặng)', nar), count);
    else card.append(opts, field('Lời đọc (tiếng Anh)', nar), count);
    card.append(button('Xem thử hình', 'secondary', () => showPreview(i)));
    return card;
  }
  function drawEditor() {
    $('lifeEditTitle').value = edit.script.title || ''; $('lifeEditHook').value = edit.script.hook || '';
    const box = $('lifeIssues');
    box.hidden = !edit.issues.length;
    box.replaceChildren(...(edit.issues.length ? [node('strong', '', 'Cần kiểm tra'), ...edit.issues.slice(0, 8).map(x => node('span', '', x.text || String(x)))] : []));
    $('lifeScenes').replaceChildren(...edit.script.scenes.map(sceneCard));
  }
  async function showPreview(i, { keepTime = false } = {}) {
    const status = $('lifePreviewNote');
    try {
      const { script } = Plan.normalizeScript(collect());
      const tl = Plan.compile(script, { style: $('lifeStyle').value });

      const sc = tl.scenes[Math.min(i, tl.scenes.length - 1)];
      if (!sc) throw new Error('Cảnh chưa có lời đọc.');
      let seek = $('lifePreviewTime');
      if (!seek) {
        seek = node('input');
        seek.id = 'lifePreviewTime'; seek.type = 'range'; seek.step = '0.05'; seek.min = '0';
        seek.style.display = 'block'; seek.style.width = 'min(100%, 760px)';
        seek.setAttribute('aria-label', 'Thời điểm xem thử cảnh / Scene preview time');
        status.before(seek);
      }
      const dur = sc.t1 - sc.t0;
      const first = (sc.details || [])[0];
      const previousTime = keepTime && seek.dataset.scene === String(i) ? Number(seek.value) : null;
      seek.dataset.scene = String(i);
      seek.max = String(Math.max(0, dur - 0.05));
      seek.value = String(previousTime ?? (first ? (first.t0 + first.t1) * 0.5 - sc.t0 : Math.min(dur * 0.5, 8)));
      const redraw = async () => {
        const token=preview=(Number(preview)||0)+1, id=edit.runId, at=Number(seek.value), img=$('lifePreview');
        status.textContent=`Live3D đang dựng cảnh ${i+1} tại ${at.toFixed(1)} giây…`;
        seek.disabled=true;
        try {
          const r=await call('lifeBlenderThumb',{runId:id,preview:true,scene:i,seconds:at,script:collect()});
          if(token!==preview || edit?.runId!==id)return;
          if(!r?.image)throw Error('Blender chưa trả ảnh.');
          const url=URL.createObjectURL(new Blob([r.image],{type:'image/jpeg'}));
          if(img.dataset.objectUrl)URL.revokeObjectURL(img.dataset.objectUrl);
          img.src=url;img.dataset.objectUrl=url;
          status.textContent=`Cảnh ${i + 1} (${sc.place}) · ${at.toFixed(1)} / ${dur.toFixed(1)} giây · Blender`;
        } catch(e) {if(token===preview)status.textContent='Không dựng được hình xem thử: '+e.message;}
        finally {if(token===preview)seek.disabled=false;}
      };
      seek.onchange=redraw;
      void redraw();
      $('lifePreviewBox').hidden = false;
      $('lifePreviewBox').scrollIntoView({ block: 'nearest' });
    } catch (error) { if ($('lifePreviewTime')) $('lifePreviewTime').remove(); status.textContent = 'Không dựng được hình xem thử: ' + error.message; $('lifePreviewBox').hidden = false; }
  }
  function collect() { edit.script.title = $('lifeEditTitle').value; edit.script.hook = $('lifeEditHook').value.trim(); return edit.script; }
  async function saveEdit() {
    const r = await call('lifeSaveScript', { runId: edit.runId, script: collect() });
    if (r) { edit.issues = r.issues || []; drawEditor(); toast(edit.issues.length ? `Đã lưu truyện. Còn ${edit.issues.length} chỗ cần kiểm tra.` : 'Đã lưu truyện.'); }
    return r;
  }
  async function openEditor(runId) {
    const r = await call('lifeScript', { runId });
    if (!r || !r.script) { if (r) toast('Chưa có truyện để sửa.'); return; }
    edit = { runId, script: r.script, issues: r.issues || [] };
    preview=(Number(preview)||0)+1;
    const image=$('lifePreview');if(image.dataset.objectUrl)URL.revokeObjectURL(image.dataset.objectUrl);image.removeAttribute('src');delete image.dataset.objectUrl;
    $('lifePreviewBox').hidden = true;
    drawEditor();
    $('lifeEditor').showModal();
  }
  $('lifeEditClose').onclick = () => $('lifeEditor').close();
  $('lifeEditSave').onclick = saveEdit;
  $('lifeEditBuild').onclick = async () => {
    if (!edit) return;
    if (!await saveEdit()) return;
    if (!voiceOk()) return;
    const r = await call('lifeRender', { runId: edit.runId, voice: $('lifeVoice').value, emotion: emotion(), style: $('lifeStyle').value, tempo: tempo(), voiceVolume: voiceVolume(), music, musicVolume: musicVolume(), workers: workers(), quality: quality(), subtitle: subtitle() });
    if (r) { $('lifeEditor').close(); await refresh(); toast('Đang dựng video. Có thể theo dõi tiến độ ở danh sách.'); }
  };

  // ---- «Unreal (thử)»: tìm Unreal đã cài, báo dung lượng ổ, mở Epic Games Launcher, chuẩn bị lần đầu (dịch shader)
  let unrealInfo = null, unrealTimer = 0, unrealChecking = false, unrealLogShown = false;
  async function checkUnreal() {
    if (unrealChecking) return;
    unrealChecking = true;
    try { unrealInfo = await call('lifeUnrealCheck', {}); } catch (e) { unrealInfo = { error: e.message }; }
    finally { unrealChecking = false; }
    renderUnreal(lastState);
  }
  function renderUnreal(s) {
    const box = $('lifeUnrealBox'), on = quality() === 'unreal';
    box.hidden = !on;
    $('lifeWorkers').disabled = on; $('lifeWorkersNote').hidden = !on;   // Unreal luôn chạy 1 tiến trình (createUnrealFrames), số luồng không có tác dụng
    if (!on) { clearInterval(unrealTimer); unrealTimer = 0; return; }
    const st = ((s && s.life) || {}).unreal || {}, info = unrealInfo;
    const use = info && info.use;
    if (!info) $('lifeUnrealState').textContent = 'Đang tìm Unreal trên máy…';
    else if (info.error) $('lifeUnrealState').textContent = 'Không tìm được Unreal vì lỗi: ' + info.error;
    else if (st.busy) $('lifeUnrealState').textContent = st.progress || 'Đang chuẩn bị Unreal…';
    else if (st.error) $('lifeUnrealState').textContent = 'Chuẩn bị Unreal bị lỗi: ' + st.error;
    else if (use && info.prepared) $('lifeUnrealState').textContent = `Đã có Unreal ${use.version} và đã chuẩn bị xong. Chọn «Unreal (thử)» rồi dựng như bình thường.`;
    else if (use) $('lifeUnrealState').textContent = st.done || `Đã tìm thấy Unreal ${use.version}. Bấm «Chuẩn bị Unreal» một lần (dịch shader, 20–60 phút) trước khi dựng.`;
    else if (info.pending && info.pending.length) $('lifeUnrealState').textContent = info.pending.map(p => `Unreal ${p.version ? p.version + ' ' : ''}đang tải dở ở ${p.root}.`).join(' ') + ' Muse chỉ dùng được khi Epic Games Launcher tải và cài xong (xem thanh tiến độ trong Launcher). Muse tự kiểm tra lại mỗi 20 giây.';
    else $('lifeUnrealState').textContent = info.launcher ? 'Chưa có Unreal Engine 5 trên máy. Đã có Epic Games Launcher: làm theo bước 2 bên dưới. Muse tự nhận ra khi cài xong.' : 'Chưa có Unreal Engine trên máy. Làm theo các bước bên dưới; Muse tự nhận ra khi cài xong.';
    if (info && !use && !st.busy) $('lifeUnrealState').textContent += ' Muse đã tìm trong danh sách cài của Epic Games Launcher, registry và các ổ C–Z. Nếu bạn cài Unreal ở thư mục khác, bấm «Chọn thư mục Unreal…».';
    $('lifeUnrealLogBox').hidden = !(info && info.log && info.log.length);
    $('lifeUnrealLog').textContent = info && info.log ? info.log.join('\n') : '';
    if (info && !use && info.log && !unrealLogShown) { unrealLogShown = true; $('lifeUnrealLogBox').open = true; }   // không thấy Unreal: mở sẵn một lần để chụp màn hình
    const b = info && info.build;
    $('lifeUnrealBuild').textContent = b && b.sha ? ` · bản thử ${b.sha}${b.at ? ', build ' + new Date(b.at).toLocaleString('vi-VN', {hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit'}) : ''}` : '';
    const drives = (info && info.drives) || [], need = (info && info.need) || 100;
    $('lifeUnrealDrives').textContent = drives.length ? 'Dung lượng trống: ' + drives.map(d => `${d.drive.replace(/\\$/, '')} ${d.freeGb} GB${d.freeGb >= need ? ' (đủ)' : ''}`).join(' · ') + `. Cần khoảng ${need} GB cho Unreal và bộ nhớ đệm.` : '';
    $('lifeUnrealSteps').hidden = Boolean(use);
    $('lifeUnrealEpic').hidden = Boolean(use);
    $('lifeUnrealPrepare').disabled = !use || Boolean(st.busy);
    $('lifeUnrealPrepare').textContent = info && info.prepared ? 'Chuẩn bị lại Unreal' : 'Chuẩn bị Unreal (dịch shader lần đầu)';
    $('lifeUnrealStop').hidden = !st.busy;
    $('lifeUnrealCopyLog').hidden = $('lifeUnrealOpenLog').hidden = !(st.error && !st.busy);
    const bar = $('lifeUnrealProgress');
    bar.hidden = !st.busy;
    if (st.busy && typeof st.pct === 'number') bar.value = st.pct; else bar.removeAttribute('value');   // chưa biết số shader: thanh chạy liên tục
    $('lifeUnrealLast').hidden = !(st.busy && st.last);
    $('lifeUnrealLast').textContent = st.busy && st.last ? 'Unreal đang làm: ' + st.last : '';
    const poll = !use || Boolean(st.busy);
    if (poll && !unrealTimer) unrealTimer = setInterval(() => { if (!document.hidden) checkUnreal(); }, 20000);   // cài xong trong Launcher là Muse tự nhận ra
    else if (!poll && unrealTimer) { clearInterval(unrealTimer); unrealTimer = 0; }
  }
  $('lifeUnrealEpic').addEventListener('click', async () => {
    try { const r = await call('lifeUnrealOpenEpic', {}); toast(r && r.launcher ? 'Đã mở Epic Games Launcher ở mục Unreal Engine.' : 'Đã mở trang tải Epic Games Launcher. Cài xong, đăng nhập rồi làm bước 2.'); }
    catch (e) { toast(e.message); }
  });
  $('lifeUnrealRecheck').addEventListener('click', checkUnreal);
  $('lifeUnrealChoose').addEventListener('click', async () => {
    try { unrealInfo = await call('lifeUnrealChoose', {}); renderUnreal(lastState); } catch (e) { toast(e.message); }
  });
  $('lifeUnrealPrepare').addEventListener('click', async () => {
    try { const r = await call('lifeUnrealPrepare', {}); await checkUnreal(); if (r && r.ok) toast('Unreal đã sẵn sàng.'); } catch (e) { toast(e.message); await checkUnreal(); }
  });
  $('lifeUnrealStop').addEventListener('click', () => call('lifeUnrealStop', {}));
  $('lifeUnrealCopyLog').addEventListener('click', async () => {
    try { const r = await call('lifeUnrealCopyLog', {}); toast(r && r.file ? 'Đã sao chép lỗi và toàn bộ log. Dán (Ctrl+V) để gửi.' : 'Đã sao chép dòng lỗi (không tìm thấy tệp log).'); } catch (e) { toast(e.message); }
  });
  $('lifeUnrealOpenLog').addEventListener('click', () => call('lifeUnrealOpenLog', {}).catch(e => toast(e.message)));

  const createBlocked = s => Boolean(((s && s.life) || {}).busy || (s && (s.active || s.starting || s.merging || s.packaging)));
  function render(s) {
    if (!s) return;
    lastState = s;
    applyLook();
    try { rhythmRow.showRhythm((s.life || {}).rhythm || null); } catch { /* ô nhịp cắt chưa dựng xong */ }
    // Danh sách truyện (kể cả truyện dựng dở) vẽ trước tiên: lỗi ở phần giọng đọc / khoá gói không được làm danh sách trống khi mở app
    try { renderRuns(s); } catch (e) { runsKey = ''; console.error(e); }
    renderLock(s); renderVoice(s); renderCount();
    renderUnreal(s);
    $('lifeCreate').disabled = createBlocked(s);
  }

  // ---- khởi tạo
  $('lifeMode').value = saved.mode === 'film2d' ? 'film2d' : 'story';
  fillSelects();
  $('lifeTopic').value = saved.topic || '';
  const nativeToggle = document.createElement('input');
  nativeToggle.type = 'checkbox'; nativeToggle.id = 'lifeNativeStage';
  nativeToggle.checked = saved.nativeStage === true;
  const nativeLabel = node('label','mapField');
  nativeLabel.append(nativeToggle,node('span','','Tự dựng cảnh mới trong Live3D (thử nghiệm)'));
  const nativeHint=node('small','hint','Muse đọc mô tả, tách từng chi tiết rồi gửi lệnh vẽ cho Live3D. Thiếu chi tiết thì Muse làm lại cảnh đó. Không cần Blender.');
  const oldTopicHint = $('lifeTopic').placeholder;
  const updateTopicField = () => {
    const native = nativeToggle.checked && (category === 'war' || $('lifeMode').value !== 'film2d');
    $('lifeTopic').maxLength = native ? 2400 : 300;
    $('lifeTopic').placeholder = native ? 'Mô tả cảnh, hình dáng, chất liệu, vị trí và chi tiết bắt buộc' : oldTopicHint;
  };
  $('lifeTopic').insertAdjacentElement('afterend',nativeHint);
  $('lifeTopic').insertAdjacentElement('afterend',nativeLabel);
  nativeToggle.addEventListener('change',()=>{updateTopicField();remember();});
  updateTopicField();
  $('lifeNarrator').value = ['man', 'woman'].includes(saved.narrator) ? saved.narrator : '';
  $('lifeStyle').value = 'clear';
  $('lifeEra').value = Plan.WAR_ERAS[saved.era] ? saved.era : '';
  $('lifeWarKind').value = Plan.WAR_KINDS.includes(saved.warKind) ? saved.warKind : '';
  $('lifeTempo').value = String(saved.tempo || 1);
  $('lifeVoiceVol').value = String(saved.voiceVolume || 1);
  // Chưa từng chọn bộ giọng: lấy theo giọng đã lưu, nếu cũng chưa có thì đợi trạng thái máy (đã cài Chatterbox thì Chatterbox, chưa thì Microsoft).
  engineAuto = !saved.engineChosen;   // giọng lưu tự động từ bản cũ không giữ Microsoft: chọn lại theo bộ giọng máy đã cài
  $('lifeEngine').value = saved.engine === 'edge' && saved.engineChosen ? 'edge' : 'chatterbox';   // chỉ dùng Microsoft khi chính bạn đã chọn Microsoft; giọng Microsoft lưu từ bản cũ không làm ẩn Chatterbox
  $('lifeMusicVol').value = String(saved.musicVolume == null ? 0.18 : saved.musicVolume);
  $('lifeWorkers').value = String(saved.workers || 0);
  $('lifeQuality').value = ['photo720', 'live1080', 'unreal'].includes(saved.quality) ? saved.quality : 'photo720';   // bản thử: 3 mức (Live3D 720p, Live3D 1080p, Unreal); mức cũ đã lưu chuyển sang Ảnh thật 720p
  if (quality() === 'unreal') checkUnreal();
  $('lifeAuto').checked = saved.auto !== false;
  // Phụ đề: font, cỡ, vị trí + khung xem trước (font nạp từ byte do tiến trình chính gửi sang, vì CSP không cho nạp tệp font)
  const Sub = window.lifeSubtitle, fontLoaded = new Map();
  for (const f of Sub.FONTS) { const o = document.createElement('option'); o.value = f.id; o.textContent = f.label + (f.vi ? '' : ' *'); $('lifeSubFont').append(o); }
  const sub0 = Sub.normalize({ font: saved.subFont, size: saved.subSize, pos: saved.subPos });
  $('lifeSubFont').value = sub0.font; $('lifeSubSize').value = String(sub0.size); $('lifeSubPos').value = String(sub0.pos);
  const showSub = async () => {
    const s = subtitle(), f = Sub.fontOf(s), box = $('lifeSubPreview'), t = $('lifeSubPreviewText');
    $('lifeSubSizeOut').textContent = Math.round(s.size * 100) + '%'; $('lifeSubPosOut').textContent = Math.round(s.pos * 100) + '%';
    const h = box.clientHeight || 200, px = Math.max(6, Math.round(h * 64 / 1080 * s.size));   // đúng tỉ lệ như video: chữ cao 64/1080 chiều cao khung ở 100%
    t.style.fontSize = px + 'px'; t.style.bottom = Math.max(2, Math.round((1 - s.pos) * h - px * .55)) + 'px';
    t.style.fontWeight = f.bold ? '700' : '400';
    const key = f.id || 'montserrat';
    if (!fontLoaded.has(key)) {
      fontLoaded.set(key, null);
      try {
        const r = await call('lifeFont', { id: s.font });
        if (r && r.bytes) { const face = new FontFace('MuseSub-' + key, r.bytes.buffer ? r.bytes.buffer.slice(r.bytes.byteOffset, r.bytes.byteOffset + r.bytes.byteLength) : r.bytes); await face.load(); document.fonts.add(face); fontLoaded.set(key, 'MuseSub-' + key); }
      } catch { /* không nạp được thì xem trước bằng font hệ thống */ }
    }
    const fam = fontLoaded.get(key);
    t.style.fontFamily = fam ? `"${fam}", sans-serif` : 'sans-serif';
    t.textContent = f.vi ? 'Tôi không biết đại úy sẽ hỏi tôi.' : 'I did not know the captain would ask me.';
  };
  showSub();
  const showTempo = () => { $('lifeTempoOut').textContent = tempo().toFixed(2) + '×'; $('lifeVoiceVolOut').textContent = Math.round(voiceVolume() * 100) + '%'; };
  showTempo(); renderMusic(); renderCount(); renderGroups();
  $('lifeMode').onchange = () => { fillSelects($('lifeMinutes').value); updateTopicField(); remember(); renderCount(); renderGroups(); };
  $('lifeMinutes').onchange = () => { remember(); renderCount(); };
  $('lifeNarrator').onchange = remember;
  $('lifeEra').onchange = remember;
  $('lifeWarKind').onchange = remember;
  $('lifeStyle').onchange = remember;
  $('lifeTopic').oninput = () => { remember(); renderGroups(); };
  $('lifeTempo').oninput = () => { showTempo(); remember(); };
  $('lifeVoiceVol').oninput = () => { showTempo(); remember(); };
  $('lifeEngine').onchange = () => { engineAuto = false; saved = { ...saved, engineChosen: true }; shownVoiceKey = ''; shownListKey = ''; remember(); renderVoice(lastState); saved = { ...saved, voice: $('lifeVoice').value }; remember(); };
  $('lifeCloneAdd').onclick = async () => {
    const name = $('lifeCloneName').value.trim();
    if (!name) { toast('Đặt tên cho giọng clone trước.'); $('lifeCloneName').focus(); return; }
    if (!$('lifeCloneConsent').checked) { toast('Tick xác nhận đây là giọng của bạn hoặc của người đã đồng ý cho bạn nhân bản.'); return; }
    $('lifeCloneAdd').disabled = true; $('lifeCloneInfo').textContent = 'Đang thêm giọng…';
    try {
      const before = new Set(((lastState?.story?.voice?.clones) || []).map(c => c.key));
      const r = await call('storyAddVoice', { name, consent: true });
      if (r) {
        render(r);
        const added = ((r.story?.voice?.clones) || []).find(c => !before.has(c.key));
        if (added) { $('lifeCloneName').value = ''; const id = `original:clone:${added.key}`; if ([...$('lifeVoice').options].some(o => o.value === id)) { $('lifeVoice').value = id; $('lifeVoice').onchange(); } $('lifeCloneInfo').textContent = `Đã thêm «${added.name}». Bấm «▶ Nghe thử» ở dòng giọng đó để nghe.`; }
        else $('lifeCloneInfo').textContent = 'File một người nói rõ, không nhạc nền. Giọng clone hiện trong danh sách Chatterbox cho cả hai mô hình.';
      }
    } catch (e) { $('lifeCloneInfo').textContent = String(e && e.message || e); }
    finally { $('lifeCloneAdd').disabled = false; }
  };
  $('lifeMusicVol').oninput = remember;
  $('lifeWorkers').onchange = remember;
  $('lifeQuality').onchange = () => { remember(); renderCount(); if (quality() === 'unreal') checkUnreal(); else renderUnreal(lastState); };
  for (const id of ['lifeSubFont', 'lifeSubSize', 'lifeSubPos']) $(id).oninput = () => { remember(); showSub(); };
  $('lifeSubFont').onchange = () => { remember(); showSub(); };
  $('lifeAuto').onchange = remember;
  $('lifeVoice').onchange = () => { saved = { ...saved, voice: $('lifeVoice').value }; remember(); renderVoice(lastState); };
  $('lifeEmotion').value = String(saved.emotion || 0.5);
  $('lifeEmotion').oninput = () => { $('lifeEmotionOut').textContent = emotion().toFixed(2); remember(); };
  $('lifeCbSetup').onclick = async () => { const r = await call('storySetupChatterbox'); if (r) render(r); };
  $('lifeTopic').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); create(); } });
  $('lifeCreate').onclick = create;
  $('lifeKey').onclick = () => $('licenseDialog').showModal();
  $('lifeSetup').onclick = async () => { const r = await call('storySetupVoice'); if (r) render(r); };
  $('lifeMusic').onclick = async () => { const file = await call('chooseMusic'); if (file) { music = file; renderMusic(); remember(); } };
  $('lifeMusicClear').onclick = () => { music = ''; renderMusic(); remember(); };
  $('lifeListen').onclick = () => listen($('lifeVoice').value);
  // Tab «Hoạt hình»: đổi chữ và ẩn mọi lựa chọn chỉ dành cho Live3D / Blender / Unreal / Phim 3D, để không nhầm với kiểu 3D cũ.
  let lookShown = null;
  const TOON_TEXT = { title: 'Chiến tranh 2D', hint: 'Muse viết chuyện chiến tranh có thật → vẽ kiểu tranh phẳng có viền, người vẽ tay → đọc lời, thêm nhạc → video', intro: 'Chỉ cần bấm một nút. Muse viết một chuyện chiến tranh CÓ THẬT theo kiểu tập bạn chọn, rồi tự vẽ từng cảnh bằng tranh màu phẳng có viền mực, người vẽ tay có nét mặt; thêm hình giải thích (ngày, bản đồ mũi tên, số liệu, thẻ tên người thật), đọc lời, thêm nhạc rồi xuất MP4. Bạn có thể xem và sửa chuyện trước khi vẽ.' };
  const toonKindSel = (() => { const sel = document.createElement('select'); sel.id = 'lifeToonKind';
    for (const [v, l] of [['', 'Muse tự chọn (đổi kiểu giữa các tập)'], ['vehicle', 'Đời sống bên trong một cỗ xe / đơn vị'], ['battle', 'Trận đánh kể từng bước'], ['person', 'Chuyện một người có thật']]) { const o = document.createElement('option'); o.value = v; o.textContent = l; sel.append(o); }
    sel.value = ['vehicle', 'battle', 'person'].includes(saved.toonKind) ? saved.toonKind : '';
    const lab = node('label', 'toonOnly'); lab.append('Kiểu tập', sel); $('lifeWarKind')?.closest('label')?.insertAdjacentElement('beforebegin', lab);
    sel.onchange = () => { saved = { ...saved, toonKind: sel.value }; try { remember(); } catch {} renderGroups(); renderCount(); };
    return sel; })();
  // Chiến tranh 2D: dựng theo nhịp cắt của một video mẫu (đo độ dài từng cú máy). Để trống thì cắt như cũ.
  const rhythmRow = (() => { const lab = node('label', 'toonOnly lifeRhythm'), txt = node('span', 'hint'), pick = button('Chọn video mẫu…', 'secondary', async () => {
      pick.disabled = true; pick.textContent = 'Đang đo nhịp cắt…';
      try { const r = await call('lifeChooseRhythm', {}); showRhythm(r && r.rhythm); if (r && r.rhythm) toast(`Đã đo nhịp video mẫu: ${r.rhythm.perMinute} lần cắt mỗi phút, mỗi cú máy khoảng ${r.rhythm.median} giây. Lần dựng sau sẽ cắt theo nhịp này.`); }
      catch (e) { toast('Không đo được nhịp cắt: ' + (e.message || e)); }
      finally { pick.disabled = false; pick.textContent = 'Chọn video mẫu…'; } }),
      clear = button('Bỏ video mẫu', 'secondary', async () => { const r = await call('lifeClearRhythm', {}); showRhythm(r && r.rhythm); });
    const showRhythm = r => { txt.textContent = r ? `Cắt theo «${r.name}»: ${r.perMinute} lần cắt mỗi phút, mỗi cú máy khoảng ${r.median} giây (ngắn nhất ${r.p25}, dài ${r.p75})` : 'Chưa chọn: cắt theo nhịp sẵn có (khoảng 2,3 giây một cú)'; clear.hidden = !r; };
    lab.title = 'Chọn một video bạn muốn học nhịp dựng. App đo chỗ chuyển cảnh và độ dài từng cú máy, rồi Muse cắt video của bạn theo nhịp đó (dài ngắn xen kẽ như video mẫu). Chỉ đo nhịp, không chép hình hay tiếng của video mẫu.';
    lab.append('Nhịp cắt theo video mẫu', txt, pick, clear); $('lifeWorkers')?.closest('label')?.insertAdjacentElement('afterend', lab);
    showRhythm(null); return { lab, showRhythm }; })();
  const fictionOpt = $('lifeEra')?.querySelector('option[value="fiction"]');
  function applyLook() {
    const t = toon(); if (t === lookShown) return; lookShown = t;
    toonKindSel.closest('label').hidden = !t; rhythmRow.lab.hidden = !t;
    for (const el of [$('lifeGroups'), $('lifeGroups')?.previousElementSibling?.matches?.('p.hint') ? $('lifeGroups').previousElementSibling : null, $('lifeWarKind')?.closest('label')]) if (el) el.classList.toggle('toonHide', t);
    if (fictionOpt) { fictionOpt.hidden = t; fictionOpt.disabled = t; if (t && $('lifeEra').value === 'fiction') $('lifeEra').value = ''; }
    const tp = $('lifeTopic'); if (tp) { if (tp.dataset.ph0 == null) tp.dataset.ph0 = tp.placeholder; tp.placeholder = t ? 'Ví dụ: Life inside a T-34 crew, winter 1941 · The Battle of Kursk, July 1943 · Lyudmila Pavlichenko. Để trống: Muse tự chọn' : tp.dataset.ph0; }
    document.body.classList.toggle('lifeToon', t);
    const sum = $('lifePanel')?.querySelector(':scope > summary'), tn = sum && [...sum.childNodes].find(x => x.nodeType === 3);
    const keep = el => { if (el && el.dataset.text0 == null) el.dataset.text0 = el.textContent; return el; };
    if (tn) { if (sum.dataset.text0 == null) sum.dataset.text0 = tn.textContent; tn.textContent = t ? TOON_TEXT.title : sum.dataset.text0; }
    const idle = keep($('lifeIdleHint')); if (idle) idle.textContent = t ? TOON_TEXT.hint : idle.dataset.text0;
    const intro = keep($('lifePanel')?.querySelector('.adIntro')); if (intro) intro.textContent = t ? TOON_TEXT.intro : intro.dataset.text0;
    for (const el of [$('lifeMode')?.closest('label'), $('lifeQuality')?.closest('label'), nativeLabel, nativeHint, $('lifeBlender')?.parentElement]) if (el) el.classList.toggle('toonHide', t);
    const war = $('lifeWar')?.querySelector('p.hint'); if (keep(war)) war.textContent = t ? 'Không đồ họa (không máu, không cảnh bị bắn trước mắt). Chuyện có thật: người, nơi, ngày tháng đúng như sử ghi.' : war.dataset.text0;
    fillSelects($('lifeMinutes').value); updateTopicField(); renderGroups(); renderCount();
  }
  window.lifeUi = { render };
  // Mở app: hỏi trạng thái ngay để danh sách truyện hiện liền, không đợi lần cập nhật đầu tiên từ tiến trình chính
  refresh().catch(() => {});
})();
