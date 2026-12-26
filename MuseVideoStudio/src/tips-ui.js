// Giao diện tab «Video mẹo»: Muse tự nghĩ mẹo mới (mặc định) hoặc bộ mẹo làm sẵn; video dài + Shorts; Muse vẽ ảnh bìa (xem tips-service.cjs).
// Phụ thuộc renderer.js (call, toast).
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  if (!$('tipsPanel')) return;
  const KEY = 'museStudio.tips';
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch { saved = {}; }
  const persist = () => { try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* không lưu được thì thôi */ } };
  let packs = [], loaded = false, picked = new Set(Array.isArray(saved.shorts) ? saved.shorts : []), shownKey = '';
  const pack = () => packs.find(p => p.id === $('tipsPack').value) || packs[0] || null;

  function buildList() {
    const p = pack(), box = $('tipsList');
    if (!p) { box.replaceChildren(); return; }
    box.replaceChildren(...p.tips.map((t, i) => {
      const label = document.createElement('label'), input = document.createElement('input');
      label.className = 'zoomCheck'; input.type = 'checkbox'; input.checked = picked.has(t.id);
      input.addEventListener('change', () => { input.checked ? picked.add(t.id) : picked.delete(t.id); remember(); });
      label.append(input, ` ${i + 1}. ${t.title}`);
      return label;
    }));
  }
  const mode = () => $('tipsMode').value === 'pack' ? 'pack' : 'muse';
  const remember = () => { saved = { ...saved, mode: mode(), pack: $('tipsPack').value, long: $('tipsLong').checked, workers: $('tipsWorkers').value, shorts: [...picked],
    genre: $('tipsGenre').value, count: $('tipsCount').value, units: $('tipsUnits').value, topic: $('tipsTopic').value, museShorts: $('tipsMuseShorts').checked }; persist(); };
  const showMode = () => { const m = mode(); $('tipsMuseBox').hidden = m !== 'muse'; $('tipsPackBox').hidden = m !== 'pack'; $('tipsStart').textContent = m === 'muse' ? 'Muse nghĩ mẹo và dựng video' : 'Dựng video mẹo'; };

  async function loadPacks() {
    if (loaded) return; loaded = true;
    const r = await call('tipsPacks', {});
    packs = Array.isArray(r) ? r : [];
    $('tipsPack').replaceChildren(...packs.map(p => { const o = document.createElement('option'); o.value = p.id; o.textContent = `${p.titleVi || p.title} (${p.tips.length} mẹo, tiếng Anh)`; return o; }));
    if (saved.pack && packs.some(p => p.id === saved.pack)) $('tipsPack').value = saved.pack;
    if (!saved.shorts && pack()) pack().tips.forEach(t => picked.add(t.id));   // lần đầu: chọn hết Shorts
    buildList();
    if (!packs.length) $('tipsStatus').textContent = 'Bản này chưa kèm bộ mẹo nào.';
  }

  $('tipsLong').checked = saved.long !== false;
  $('tipsMode').value = saved.mode === 'pack' ? 'pack' : 'muse';
  if (saved.count) $('tipsCount').value = String(saved.count);
  if (saved.units) $('tipsUnits').value = saved.units === 'in' ? 'in' : 'cm';
  $('tipsTopic').value = saved.topic || '';
  $('tipsMuseShorts').checked = saved.museShorts !== false;
  showMode();
  $('tipsMode').addEventListener('change', () => { showMode(); remember(); });
  for (const id of ['tipsGenre', 'tipsCount', 'tipsUnits', 'tipsMuseShorts']) $(id).addEventListener('change', remember);
  $('tipsTopic').addEventListener('input', remember);
  $('tipsVoiceSetup').onclick = async ev => { ev.currentTarget.disabled = true; await call('tipsSetupVoice', {}); };
  const museArgs = again => ({ options: { genre: $('tipsGenre').value, count: Number($('tipsCount').value) || 8, units: $('tipsUnits').value, topic: $('tipsTopic').value }, long: $('tipsLong').checked, shorts: $('tipsMuseShorts').checked, workers: Number($('tipsWorkers').value) || 0, again });
  $('tipsAgain').onclick = async () => { const b = $('tipsAgain'); b.disabled = true; const r = await call('tipsMuse', museArgs(true)); if (!r) b.disabled = false; };
  $('tipsWorkers').value = String(saved.workers || 0);
  $('tipsPack').addEventListener('change', () => { buildList(); remember(); });
  $('tipsLong').addEventListener('change', remember);
  $('tipsWorkers').addEventListener('input', remember);
  $('tipsAll').onclick = () => { (pack()?.tips || []).forEach(t => picked.add(t.id)); buildList(); remember(); };
  $('tipsNone').onclick = () => { picked.clear(); buildList(); remember(); };
  $('tipsStart').onclick = async () => {
    const b = $('tipsStart'); b.disabled = true;
    const r = mode() === 'muse' ? await call('tipsMuse', museArgs(false))
      : await call('tipsMake', { pack: $('tipsPack').value, long: $('tipsLong').checked, shorts: [...picked], workers: Number($('tipsWorkers').value) || 0 });
    if (!r) b.disabled = false;
  };
  $('tipsStop').onclick = async ev => { const b = ev.currentTarget; b.disabled = true; b.textContent = 'Đang dừng…'; await call('tipsCancel', {}); };
  $('tipsOpen').onclick = () => call('tipsReveal', { pack: mode() === 'muse' ? 'muse' : $('tipsPack').value });
  $('tipsThumbs').onclick = async () => {
    const b = $('tipsThumbs'); b.disabled = true; $('tipsThumbStatus').textContent = 'Đang gửi lệnh vẽ ảnh bìa cho Muse…';
    const r = await call('tipsThumbs', { pack: mode() === 'muse' ? 'muse' : $('tipsPack').value, kind: $('tipsThumbKind').value });
    b.disabled = false;
    if (r) $('tipsThumbStatus').textContent = r.message || 'Muse đang vẽ ảnh bìa.';
  };

  function render(state) {
    loadPacks();
    const t = (state && state.tips) || {}, active = Boolean(t.busy);
    for (const id of ['tipsStart', 'tipsPack', 'tipsLong', 'tipsWorkers', 'tipsAll', 'tipsNone', 'tipsMode', 'tipsGenre', 'tipsCount', 'tipsUnits', 'tipsTopic', 'tipsMuseShorts']) $(id).disabled = active;
    const museMode = mode() === 'muse';
    $('tipsAgain').hidden = active || !museMode || !t.museDir; if (!active) $('tipsAgain').disabled = false;
    $('tipsVoiceSetup').hidden = !museMode || Boolean(t.chatterbox) || Boolean(t.voiceSetup);
    if (!t.voiceSetup) $('tipsVoiceSetup').disabled = false;
    $('tipsVoiceState').textContent = t.voiceSetup ? t.voiceSetup : t.chatterbox ? 'Giọng đọc: Chatterbox giọng gốc (tiếng Anh).' : 'Cần cài Chatterbox để đọc lời tiếng Anh (nặng vài GB, cài một lần).';
    for (const el of $('tipsList').querySelectorAll('input')) el.disabled = active;
    $('tipsStop').hidden = !active; if (!active) { $('tipsStop').disabled = false; $('tipsStop').textContent = 'Dừng'; }
    $('tipsProgress').hidden = !active || !(t.total > 0);
    if (t.total > 0) { $('tipsProgress').max = t.total; $('tipsProgress').value = Math.min(t.total, t.done || 0); }
    const writing = t.phase === 'write' && t.writer && t.writer.progress;
    $('tipsStatus').textContent = t.error ? 'Lỗi: ' + t.error : (writing ? t.writer.progress : t.progress || (packs.length ? 'Sẵn sàng.' : $('tipsStatus').textContent));
    const last = t.last || null, key = JSON.stringify(last);
    $('tipsOpen').hidden = !(last || t.output || (museMode && t.museDir));
    if (key !== shownKey) {
      shownKey = key;
      const box = $('tipsOutput');
      box.hidden = !last;
      if (last) box.textContent = [last.long && `Video dài: ${last.long.split(/[\\/]/).pop()}`, last.shorts?.length && `${last.shorts.length} Shorts trong thư mục «shorts»`, last.texts?.length && 'Chữ đăng YouTube: long-upload-text.txt, shorts-upload-text.txt'].filter(Boolean).join(' · ');
    }
    if (t.thumbs && t.thumbs.message) $('tipsThumbStatus').textContent = t.thumbs.message;
  }
  window.tipsUi = { render };
})();
