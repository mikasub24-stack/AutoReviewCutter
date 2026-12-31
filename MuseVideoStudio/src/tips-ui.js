// Giao diện tab «Mẹo mộc 3D»: một nút cho Muse tự nghĩ bài và tool dựng video.
// Mộc dựng bằng bộ vẽ của video 10 mẹo hôm 26/12 (tips-service.cjs, lệnh vmeo*); Lát gạch dựng bằng cảnh 3D (tips/service.cjs, lệnh tips*).
// Phụ thuộc renderer.js (call, localFileUrl).
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  if (!$('tipsPanel')) return;
  const KEY = 'museStudio.tips';
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch { saved = {}; }
  const persist = () => { try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* không lưu được thì thôi */ } };
  const FIELDS = ['Genre', 'Workers', 'Count', 'Units', 'Music', 'Note'], CHECKS = ['Long', 'Shorts', 'Thumbs', 'ShortThumbs'];
  let awaiting = false, current = {}, wood = {}, voice = {}, liveAt = 0, shown = '', woodWasBusy = false, thumbQueue = [], thumbPending = false;
  // Mộc, Ống nước, Điện dựng bằng bộ vẽ hôm qua (vmeo*); Lát gạch bằng cảnh 3D (tips*).
  const OLD = { wood: 'woodworking', craft: 'craft', trim: 'trim', plumbing: 'plumbing', electrical: 'electrical', painting: 'painting', cleaning: 'cleaning', gardening: 'gardening', motorbike: 'motorbike' };
  const isWood = () => Boolean(OLD[$('meoGenre').value]);
  const options = () => ({
    genre: $('meoGenre').value, count: Number($('meoCount').value), note: $('meoNote').value, musicVolume: Number($('meoMusic').value), workers: Number($('meoWorkers').value) || 0,
    long: $('meoLong').checked, shorts: $('meoShorts').checked, thumbs: $('meoThumbs').checked, shortThumbs: $('meoShortThumbs').checked
  });
  const remember = () => {
    for (const k of FIELDS) saved[k] = $('meo' + k).value;
    for (const k of CHECKS) saved[k] = $('meo' + k).checked;
    persist();
  };

  function render(snap) {
    if (snap) { if (snap.tips) current = snap.tips; if (snap.vmeo) wood = snap.vmeo; if (snap.story) voice = snap.story.voice || {}; }
    const engineBusy = Boolean(current.busy || wood.busy);
    if (woodWasBusy && !wood.busy && wood.phase === 'done') thumbQueue = [$('meoThumbs').checked && '16x9', $('meoShortThumbs').checked && $('meoShorts').checked && '9x16'].filter(Boolean);
    woodWasBusy = Boolean(wood.busy);
    if (thumbQueue.length && !thumbPending && !(wood.thumbs && wood.thumbs.busy) && !wood.busy) { const kind = thumbQueue.shift(); thumbPending = true; Promise.resolve(call('vmeoThumbs', { pack: 'muse', kind })).finally(() => { thumbPending = false; }); }
    if (isWood()) return renderWood(engineBusy);
    $('meoStart').className = 'primary'; $('meoStart').textContent = 'Muse tự viết mẹo và dựng video';
    const t = current, active = awaiting || engineBusy;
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

  // Mộc: bộ vẽ hôm qua. Trạng thái ở snap.vmeo: busy, phase, progress, done/total, writer, last {dir,long,shorts}, museDir, thumbs.
  function renderWood(engineBusy) {
    const t = wood, active = awaiting || engineBusy, ready = Boolean(voice.ready && voice.ready.chatterbox);
    for (const k of [...FIELDS, ...CHECKS]) $('meo' + k).disabled = active;
    if ($('meoGenre').value === 'craft') { $('meoCount').value = '6'; $('meoCount').disabled = true; }   // sửa nhà: đúng 6 việc
    $('meoStart').disabled = active || Boolean(voice.setupBusy);
    $('meoStop').hidden = !t.busy;
    const last = t.last || null;
    // Muse đã viết xong mà chưa ra video (lỗi giữa chừng): «Làm tiếp» là nút chính, dựng tiếp không viết lại.
    const unfinished = !active && Boolean(t.unfinished);
    $('meoResume').hidden = !unfinished;
    $('meoResume').className = unfinished ? 'primary' : 'secondary';
    $('meoStart').className = unfinished ? 'secondary' : 'primary';
    $('meoStart').textContent = unfinished ? 'Muse viết bộ mẹo mới' : 'Muse tự viết mẹo và dựng video';
    const drawing = Boolean(t.thumbs && t.thumbs.busy);
    $('meoThumb').hidden = active || !t.hasVideo;
    $('meoThumb').disabled = drawing;
    $('meoVoiceSetup').hidden = ready || !voice.ready;
    $('meoVoiceSetup').disabled = Boolean(voice.setupBusy);
    $('meoVoiceSetup').textContent = voice.setupBusy ? 'Đang cài giọng…' : 'Cài Chatterbox (giọng đọc)';
    const writing = t.busy && t.phase === 'write' && t.writer && t.writer.progress;
    const setup = !ready && voice.setupBusy && voice.setupMessage;
    $('meoStatus').textContent = (t.error && 'Lỗi: ' + t.error) || setup || writing || t.progress || (voice.ready && !ready ? 'Cần cài giọng Chatterbox trước (bấm nút bên trên, khoảng 4–7 GB).' : 'Sẵn sàng.');
    const note = t.thumbs && t.thumbs.message;
    $('meoWarn').textContent = note || ''; $('meoWarn').hidden = !note;
    const bar = $('meoProgress');
    bar.hidden = !active;
    bar.value = t.phase === 'write' ? 0.04 : Number(t.total) > 0 ? Math.min(1, 0.05 + 0.95 * t.done / t.total) : 0.05;
    $('meoLive').hidden = true; liveAt = 0;
    const outputs = !active && last ? [last.long, ...(last.shorts || [])].filter(Boolean) : [];
    $('meoOutput').textContent = outputs.length ? `${last.long ? 'Video dài' : ''}${last.long && last.shorts && last.shorts.length ? ' và ' : ''}${last.shorts && last.shorts.length ? last.shorts.length + ' Shorts' : ''} trong: ${last.dir}. Chữ đăng YouTube: long-upload-text.txt, shorts-upload-text.txt` : '';
    $('meoOutput').hidden = !outputs.length;
    $('meoOpen').hidden = !(last && last.dir) && !t.museDir;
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
      const o = options();
      const snap = isWood()
        ? await call('vmeoMuse', { options: { genre: OLD[$('meoGenre').value], count: o.count, units: $('meoUnits').value === 'in' ? 'in' : 'cm', topic: o.note.slice(0, 200) }, long: o.long, shorts: o.shorts, workers: Number($('meoWorkers').value) || 0, again: Boolean(resume) })
        : await call('tipsMake', { options: o, resume });
      if (snap) { current = snap.tips || current; if (snap.settings && Array.isArray(snap.jobs) && typeof window.render === 'function') window.render(snap); }
    } finally { awaiting = false; render(); }
  };
  $('meoStart').onclick = () => { if (!$('meoStart').disabled) make(false); };
  $('meoResume').onclick = () => make(true);
  $('meoThumb').onclick = async () => {
    $('meoThumb').disabled = true;
    try {
      if (isWood()) { const r = await call('vmeoThumbs', { pack: 'muse', kind: '16x9' }); if (r && $('meoShortThumbs').checked) thumbQueue = ['9x16']; return; }
      const snap = await call('tipsThumb'); if (snap) render(snap);
    } finally { $('meoThumb').disabled = false; }
  };
  $('meoStop').onclick = async () => { const snap = await call(wood.busy ? 'vmeoCancel' : 'tipsCancel'); if (snap) render(snap); };
  $('meoVoiceSetup').onclick = async () => { const snap = await call('storySetupChatterbox'); if (snap) render(snap); };
  $('meoOpen').onclick = () => isWood() ? call('vmeoReveal', { pack: 'muse' }) : call('tipsReveal');
  window.tipsUi = { render };
  render();
})();
