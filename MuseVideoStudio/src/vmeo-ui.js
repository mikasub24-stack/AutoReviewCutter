// Giao diện tab «Video mẹo» (bộ vẽ của video 10 mẹo hôm 26/12): Muse tự nghĩ mẹo mới (mặc định) hoặc bộ mẹo làm sẵn; video dài + Shorts; Muse vẽ ảnh bìa (xem tips-service.cjs).
// Phụ thuộc renderer.js (call, toast).
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  if (!$('vmeoPanel')) return;
  const KEY = 'museStudio.vmeo';
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch { saved = {}; }
  const persist = () => { try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* không lưu được thì thôi */ } };
  let packs = [], loaded = false, picked = new Set(Array.isArray(saved.shorts) ? saved.shorts : []), shownKey = '';
  const pack = () => packs.find(p => p.id === $('vmeoPack').value) || packs[0] || null;

  function buildList() {
    const p = pack(), box = $('vmeoList');
    if (!p) { box.replaceChildren(); return; }
    box.replaceChildren(...p.tips.map((t, i) => {
      const label = document.createElement('label'), input = document.createElement('input');
      label.className = 'zoomCheck'; input.type = 'checkbox'; input.checked = picked.has(t.id);
      input.addEventListener('change', () => { input.checked ? picked.add(t.id) : picked.delete(t.id); remember(); });
      label.append(input, ` ${i + 1}. ${t.title}`);
      return label;
    }));
  }
  const mode = () => $('vmeoMode').value === 'pack' ? 'pack' : 'muse';
  const remember = () => { saved = { ...saved, mode: mode(), pack: $('vmeoPack').value, long: $('vmeoLong').checked, workers: $('vmeoWorkers').value, shorts: [...picked],
    genre: $('vmeoGenre').value, count: $('vmeoCount').value, units: $('vmeoUnits').value, topic: $('vmeoTopic').value, museShorts: $('vmeoMuseShorts').checked }; persist(); };
  const showMode = () => { const m = mode(); $('vmeoMuseBox').hidden = m !== 'muse'; $('vmeoPackBox').hidden = m !== 'pack'; $('vmeoStart').textContent = m === 'muse' ? 'Muse nghĩ mẹo và dựng video' : 'Dựng video mẹo'; };

  async function loadPacks() {
    if (loaded) return; loaded = true;
    const r = await call('vmeoPacks', {});
    packs = Array.isArray(r) ? r : [];
    $('vmeoPack').replaceChildren(...packs.map(p => { const o = document.createElement('option'); o.value = p.id; o.textContent = `${p.titleVi || p.title} (${p.tips.length} mẹo, tiếng Anh)`; return o; }));
    if (saved.pack && packs.some(p => p.id === saved.pack)) $('vmeoPack').value = saved.pack;
    if (!saved.shorts && pack()) pack().tips.forEach(t => picked.add(t.id));   // lần đầu: chọn hết Shorts
    buildList();
    if (!packs.length) $('vmeoStatus').textContent = 'Bản này chưa kèm bộ mẹo nào.';
  }

  $('vmeoLong').checked = saved.long !== false;
  $('vmeoMode').value = saved.mode === 'pack' ? 'pack' : 'muse';
  if (saved.count) $('vmeoCount').value = String(saved.count);
  if (saved.units) $('vmeoUnits').value = saved.units === 'in' ? 'in' : 'cm';
  $('vmeoTopic').value = saved.topic || '';
  $('vmeoMuseShorts').checked = saved.museShorts !== false;
  showMode();
  $('vmeoMode').addEventListener('change', () => { showMode(); remember(); });
  for (const id of ['vmeoGenre', 'vmeoCount', 'vmeoUnits', 'vmeoMuseShorts']) $(id).addEventListener('change', remember);
  $('vmeoTopic').addEventListener('input', remember);
  $('vmeoVoiceSetup').onclick = async ev => { ev.currentTarget.disabled = true; await call('vmeoSetupVoice', {}); };
  const museArgs = again => ({ options: { genre: $('vmeoGenre').value, count: Number($('vmeoCount').value) || 8, units: $('vmeoUnits').value, topic: $('vmeoTopic').value }, long: $('vmeoLong').checked, shorts: $('vmeoMuseShorts').checked, workers: Number($('vmeoWorkers').value) || 0, again });
  $('vmeoAgain').onclick = async () => { const b = $('vmeoAgain'); b.disabled = true; const r = await call('vmeoMuse', museArgs(true)); if (!r) b.disabled = false; };
  $('vmeoWorkers').value = String(saved.workers || 0);
  $('vmeoPack').addEventListener('change', () => { buildList(); remember(); });
  $('vmeoLong').addEventListener('change', remember);
  $('vmeoWorkers').addEventListener('input', remember);
  $('vmeoAll').onclick = () => { (pack()?.tips || []).forEach(t => picked.add(t.id)); buildList(); remember(); };
  $('vmeoNone').onclick = () => { picked.clear(); buildList(); remember(); };
  $('vmeoStart').onclick = async () => {
    const b = $('vmeoStart'); b.disabled = true;
    const r = mode() === 'muse' ? await call('vmeoMuse', museArgs(false))
      : await call('vmeoMake', { pack: $('vmeoPack').value, long: $('vmeoLong').checked, shorts: [...picked], workers: Number($('vmeoWorkers').value) || 0 });
    if (!r) b.disabled = false;
  };
  $('vmeoStop').onclick = async ev => { const b = ev.currentTarget; b.disabled = true; b.textContent = 'Đang dừng…'; await call('vmeoCancel', {}); };
  $('vmeoOpen').onclick = () => call('vmeoReveal', { pack: mode() === 'muse' ? 'muse' : $('vmeoPack').value });
  $('vmeoThumbs').onclick = async () => {
    const b = $('vmeoThumbs'); b.disabled = true; $('vmeoThumbStatus').textContent = 'Đang gửi lệnh vẽ ảnh bìa cho Muse…';
    const r = await call('vmeoThumbs', { pack: mode() === 'muse' ? 'muse' : $('vmeoPack').value, kind: $('vmeoThumbKind').value });
    b.disabled = false;
    if (r) $('vmeoThumbStatus').textContent = r.message || 'Muse đang vẽ ảnh bìa.';
  };

  function render(state) {
    loadPacks();
    const t = (state && state.vmeo) || {}, active = Boolean(t.busy);
    for (const id of ['vmeoStart', 'vmeoPack', 'vmeoLong', 'vmeoWorkers', 'vmeoAll', 'vmeoNone', 'vmeoMode', 'vmeoGenre', 'vmeoCount', 'vmeoUnits', 'vmeoTopic', 'vmeoMuseShorts']) $(id).disabled = active;
    const museMode = mode() === 'muse';
    $('vmeoAgain').hidden = active || !museMode || !t.museDir; if (!active) $('vmeoAgain').disabled = false;
    $('vmeoVoiceSetup').hidden = !museMode || Boolean(t.chatterbox) || Boolean(t.voiceSetup);
    if (!t.voiceSetup) $('vmeoVoiceSetup').disabled = false;
    $('vmeoVoiceState').textContent = t.voiceSetup ? t.voiceSetup : t.chatterbox ? 'Giọng đọc: Chatterbox giọng gốc (tiếng Anh).' : 'Cần cài Chatterbox để đọc lời tiếng Anh (nặng vài GB, cài một lần).';
    for (const el of $('vmeoList').querySelectorAll('input')) el.disabled = active;
    $('vmeoStop').hidden = !active; if (!active) { $('vmeoStop').disabled = false; $('vmeoStop').textContent = 'Dừng'; }
    $('vmeoProgress').hidden = !active || !(t.total > 0);
    if (t.total > 0) { $('vmeoProgress').max = t.total; $('vmeoProgress').value = Math.min(t.total, t.done || 0); }
    const writing = t.phase === 'write' && t.writer && t.writer.progress;
    $('vmeoStatus').textContent = t.error ? 'Lỗi: ' + t.error : (writing ? t.writer.progress : t.progress || (packs.length ? 'Sẵn sàng.' : $('vmeoStatus').textContent));
    const last = t.last || null, key = JSON.stringify(last);
    $('vmeoOpen').hidden = !(last || t.output || (museMode && t.museDir));
    if (key !== shownKey) {
      shownKey = key;
      const box = $('vmeoOutput');
      box.hidden = !last;
      if (last) box.textContent = [last.long && `Video dài: ${last.long.split(/[\\/]/).pop()}`, last.shorts?.length && `${last.shorts.length} Shorts trong thư mục «shorts»`, last.texts?.length && 'Chữ đăng YouTube: long-upload-text.txt, shorts-upload-text.txt'].filter(Boolean).join(' · ');
    }
    if (t.thumbs && t.thumbs.message) $('vmeoThumbStatus').textContent = t.thumbs.message;
  }
  window.vmeoUi = { render };
})();
