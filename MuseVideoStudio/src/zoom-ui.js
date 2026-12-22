// Giao diện tab «Zoom khoa học»: chọn khổ hình, thời lượng, chú thích, nhạc → dựng video zoom bằng cửa sổ ẩn WebGL (xem zoom-service.cjs).
// Phụ thuộc renderer.js (call, localFileUrl) và zoom-plan.js.
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const Plan = window.zoomPlan;
  if (!Plan || !$('zoomPanel')) return;
  const KEY = 'museStudio.zoom';
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch { saved = {}; }
  const persist = () => { try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* không lưu được thì thôi */ } };
  const base = file => String(file || '').split(/[\\/]/).pop();
  const ACTIVE = new Set(['prepare', 'render', 'mux']);
  let music = typeof saved.music === 'string' ? saved.music : '', lines = Array.isArray(saved.lines) ? saved.lines.slice(0, 16) : [];
  let awaiting = false, current = {}, liveAt = 0, shownOutput = '';
  // «Tự chọn» theo ngôn ngữ đang dùng của app (ui-i18n.js ghi vào <html lang>): app tiếng Việt → video tiếng Việt, còn lại → tiếng Anh.
  const appLang = () => (document.documentElement.lang === 'vi' ? 'vi' : 'en');
  const lang = () => { const v = $('zoomLang').value; return v === 'vi' || v === 'en' ? v : appLang(); };
  const topic = () => Plan.TOPICS[$('zoomTopic').value] || Plan.TOPICS.photosynthesis;

  // Các ô sửa chú thích: chữ mờ là câu mặc định của tầng; để trống thì dùng câu mặc định.
  function buildLines() {
    const box = $('zoomLines'), levels = topic().levels, l = lang();
    box.replaceChildren(...levels.map((level, i) => {
      const label = document.createElement('label'), input = document.createElement('input');
      label.textContent = `Tầng ${i + 1}`;
      input.maxLength = 140; input.placeholder = level[l]; input.value = lines[i] || '';
      input.addEventListener('input', () => { lines[i] = input.value; remember(); });
      label.appendChild(input);
      return label;
    }));
  }
  const config = () => ({
    topic: $('zoomTopic').value, aspect: $('zoomAspect').value, seconds: Number($('zoomSeconds').value), lang: lang(), title: $('zoomTitle').value,
    captions: $('zoomCaptions').checked, lines: topic().levels.map((_, i) => String(lines[i] || '').trim()), music, musicVolume: Number($('zoomMusicVol').value),
    workers: Number($('zoomWorkers').value) || 0
  });
  const remember = () => {
    saved = { ...saved, topic: $('zoomTopic').value, aspect: $('zoomAspect').value, seconds: $('zoomSeconds').value, lang: $('zoomLang').value, title: $('zoomTitle').value, captions: $('zoomCaptions').checked, lines, music, musicVolume: $('zoomMusicVol').value, workers: $('zoomWorkers').value };
    persist();
  };
  function renderMusic() {
    $('zoomMusicName').textContent = music ? 'Nhạc nền: ' + base(music) : 'Không nhạc nền (video im lặng).';
    $('zoomMusicClear').hidden = !music;
    $('zoomMusicVolOut').textContent = Math.round(Number($('zoomMusicVol').value) * 100) + '%';
  }
  const fmt = n => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.');

  function render(snap) {
    if (snap && snap.zoom) current = snap.zoom;
    const z = current, active = awaiting || ACTIVE.has(z.phase) || Boolean(z.busy);
    const controls = ['Topic', 'Aspect', 'Seconds', 'Lang', 'Title', 'Captions', 'Music', 'MusicClear', 'MusicVol', 'Workers'];
    for (const k of controls) $('zoom' + k).disabled = active;
    for (const input of $('zoomLines').querySelectorAll('input')) input.disabled = active;
    $('zoomStart').disabled = active;
    $('zoomStop').hidden = !(z.busy && z.phase === 'render');
    const seconds = Plan.options(config()).seconds;
    $('zoomStatus').textContent = z.error || z.progress || `Sẵn sàng. Video ${seconds} giây khoảng ${fmt(seconds * Plan.FPS)} khung hình; máy có card đồ họa dựng nhanh hơn nhiều.`;
    const total = Number(z.total), done = Number(z.done);
    $('zoomProgress').hidden = !active && z.phase !== 'done';
    $('zoomProgress').value = z.phase === 'done' ? 1 : total > 0 ? Math.max(0, Math.min(.96, done / total * .96)) : 0;
    const live = $('zoomLive');
    if (z.busy && z.preview) { if (liveAt !== z.previewAt) { live.src = localFileUrl(z.preview); liveAt = z.previewAt; } live.hidden = false; } else { live.hidden = true; liveAt = 0; }
    const out = !active && z.phase === 'done' && z.output ? z.output : (!active && z.last && z.last.output) || '';
    $('zoomOutput').textContent = out ? 'Video: ' + out + (z.last && z.last.silent && out === z.last.output ? ' (không có tiếng)' : '') : '';
    $('zoomOutput').hidden = !out;
    $('zoomOpen').hidden = !out && !(z.last && z.last.output);
    const video = $('zoomVideo');
    if (out && out !== shownOutput) { video.src = localFileUrl(out); shownOutput = out; }
    video.hidden = !out;
    if (!out) { shownOutput = ''; video.removeAttribute('src'); }
  }

  function restore() {
    if (Plan.TOPICS[saved.topic]) $('zoomTopic').value = saved.topic;
    if (saved.aspect === '16:9' || saved.aspect === '9:16') $('zoomAspect').value = saved.aspect;
    if (saved.seconds) $('zoomSeconds').value = String(Plan.options({ seconds: saved.seconds }).seconds);
    if (saved.lang === 'en' || saved.lang === 'vi' || saved.lang === 'auto') $('zoomLang').value = saved.lang;
    if (typeof saved.title === 'string') $('zoomTitle').value = saved.title;
    if (saved.captions === false) $('zoomCaptions').checked = false;
    if (saved.musicVolume != null) $('zoomMusicVol').value = String(Plan.options({ musicVolume: saved.musicVolume }).musicVolume);
    if (saved.workers != null) $('zoomWorkers').value = String(Plan.options({ workers: saved.workers }).workers);
  }

  restore(); buildLines(); renderMusic();
  for (const k of ['Topic', 'Aspect', 'Seconds', 'Title', 'Captions', 'MusicVol', 'Workers']) $('zoom' + k).addEventListener('input', () => { remember(); renderMusic(); render(); });
  $('zoomLang').addEventListener('input', () => { buildLines(); remember(); render(); });
  // Đổi ngôn ngữ app khi đang để «Tự chọn»: câu mặc định của các tầng đổi theo.
  new MutationObserver(() => { if ($('zoomLang').value === 'auto') { buildLines(); render(); } }).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  $('zoomMusic').onclick = async () => { const file = await call('chooseMusic'); if (file) { music = file; renderMusic(); remember(); } };
  $('zoomMusicClear').onclick = () => { music = ''; renderMusic(); remember(); };
  $('zoomStart').onclick = async () => {
    if ($('zoomStart').disabled) return;
    $('zoomSeconds').value = String(Plan.options(config()).seconds);
    remember(); awaiting = true; render();
    try {
      const snap = await call('zoomMake', { config: config() });
      if (snap) { current = snap.zoom || current; if (snap.settings && Array.isArray(snap.jobs) && typeof window.render === 'function') window.render(snap); }
    } finally { awaiting = false; render(); }
  };
  $('zoomStop').onclick = async () => { const snap = await call('zoomCancel'); if (snap) render(snap); };
  $('zoomOpen').onclick = () => call('zoomReveal');
  window.zoomUi = { render };
  render();
})();
