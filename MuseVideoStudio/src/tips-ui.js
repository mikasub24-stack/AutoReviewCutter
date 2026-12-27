// Giao diện tab «Mẹo mộc 3D»: một nút cho Muse tự nghĩ bài và tool dựng video (xem tips/service.cjs).
// Phụ thuộc renderer.js (call, localFileUrl).
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  if (!$('tipsPanel')) return;
  const KEY = 'museStudio.tips';
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch { saved = {}; }
  const persist = () => { try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* không lưu được thì thôi */ } };
  const FIELDS = ['Genre', 'Count', 'Music', 'Note'], CHECKS = ['Long', 'Shorts', 'Thumbs', 'ShortThumbs'];
  let awaiting = false, current = {}, voice = {}, liveAt = 0, shown = '';
  const options = () => ({
    genre: $('meoGenre').value, count: Number($('meoCount').value), note: $('meoNote').value, musicVolume: Number($('meoMusic').value),
    long: $('meoLong').checked, shorts: $('meoShorts').checked, thumbs: $('meoThumbs').checked, shortThumbs: $('meoShortThumbs').checked
  });
  const remember = () => {
    for (const k of FIELDS) saved[k] = $('meo' + k).value;
    for (const k of CHECKS) saved[k] = $('meo' + k).checked;
    persist();
  };

  function render(snap) {
    if (snap) { if (snap.tips) current = snap.tips; if (snap.story) voice = snap.story.voice || {}; }
    const t = current, active = awaiting || Boolean(t.busy);
    const ready = Boolean(voice.ready && voice.ready.chatterbox);
    for (const k of [...FIELDS, ...CHECKS]) $('meo' + k).disabled = active;
    if ($('meoGenre').value === 'tile') $('meoCount').disabled = true;   // lát gạch: đủ các cảnh đã có, không chọn số mẹo
    $('meoStart').disabled = active || Boolean(voice.setupBusy);
    $('meoStop').hidden = !t.busy;
    const unfinished = !active && t.last && t.last.dir && !t.last.done;
    $('meoResume').hidden = !unfinished;
    $('meoThumb').hidden = active || !(t.last && t.last.dir && t.last.done);
    $('meoVoiceSetup').hidden = ready || !voice.ready;
    $('meoVoiceSetup').disabled = Boolean(voice.setupBusy);
    $('meoVoiceSetup').textContent = voice.setupBusy ? 'Đang cài giọng…' : 'Cài Chatterbox (giọng đọc)';
    const writing = t.busy && t.phase === 'write' && t.write && t.write.progress;
    const setup = !ready && voice.setupBusy && voice.setupMessage;
    $('meoStatus').textContent = t.error || setup || writing || t.progress || (voice.ready && !ready ? 'Cần cài giọng Chatterbox trước (bấm nút bên trên, khoảng 4–7 GB).' : 'Sẵn sàng.');
    $('meoWarn').textContent = t.warning || '';
    $('meoWarn').hidden = !t.warning;
    const bar = $('meoProgress');
    bar.hidden = !active;
    const steps = Number(t.steps) || 0, part = Number(t.total) > 0 ? Math.min(1, t.done / t.total) : 0;
    bar.value = t.phase === 'render' || t.phase === 'sound' ? (steps ? 0.15 + 0.8 * ((t.step - 1 + part) / steps) : 0.15) : t.phase === 'thumbs' ? 0.96 : t.phase === 'voice' ? 0.1 : t.phase === 'write' ? 0.04 : 0;
    const live = $('meoLive');
    if (t.busy && t.preview) { if (liveAt !== t.previewAt) { live.src = localFileUrl(t.preview); liveAt = t.previewAt; } live.hidden = false; } else { live.hidden = true; liveAt = 0; }
    const outputs = (!active && ((t.outputs && t.outputs.length && t.outputs) || (t.last && t.last.outputs))) || [];
    $('meoOutput').textContent = outputs.length ? `${outputs.length} video trong: ${t.last ? t.last.dir : t.dir}` : '';
    $('meoOutput').hidden = !outputs.length;
    $('meoOpen').hidden = !(t.last && t.last.dir) && !t.dir;
    const video = $('meoVideo'), first = outputs[0] || '';
    if (first && first !== shown) { video.src = localFileUrl(first); shown = first; }
    video.hidden = !first;
    if (!first) { shown = ''; video.removeAttribute('src'); }
  }

  for (const k of FIELDS) if (typeof saved[k] === 'string' && saved[k] !== '') $('meo' + k).value = saved[k];
  for (const k of CHECKS) if (typeof saved[k] === 'boolean') $('meo' + k).checked = saved[k];
  for (const k of [...FIELDS, ...CHECKS]) $('meo' + k).addEventListener('input', remember);
  $('meoGenre').addEventListener('change', () => render());
  const make = async resume => {
    remember(); awaiting = true; render();
    try {
      const snap = await call('tipsMake', { options: options(), resume });
      if (snap) { current = snap.tips || current; if (snap.settings && Array.isArray(snap.jobs) && typeof window.render === 'function') window.render(snap); }
    } finally { awaiting = false; render(); }
  };
  $('meoStart').onclick = () => { if (!$('meoStart').disabled) make(false); };
  $('meoResume').onclick = () => make(true);
  $('meoThumb').onclick = async () => { $('meoThumb').disabled = true; try { const snap = await call('tipsThumb'); if (snap) render(snap); } finally { $('meoThumb').disabled = false; } };
  $('meoStop').onclick = async () => { const snap = await call('tipsCancel'); if (snap) render(snap); };
  $('meoVoiceSetup').onclick = async () => { const snap = await call('storySetupChatterbox'); if (snap) render(snap); };
  $('meoOpen').onclick = () => call('tipsReveal');
  window.tipsUi = { render };
  render();
})();
