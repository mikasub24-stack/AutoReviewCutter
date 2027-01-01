// «Sổ nhớ» của tab Truyện đời thường: mỗi truyện đã viết để lại một dòng (đề tài, câu mở/kết, bộ cảnh đã vẽ), để truyện và cảnh
// của video sau không lặp lại, kể cả khi video cũ đã bị xóa khỏi danh sách.
const Plan = require('./life-plan.js');

const KEEP = 300;
const sentences = t => Plan.splitSentences(String(t || ''));

function entryOf(run, meta = {}, script = null) {
  const scenes = script?.scenes || [];
  return {
    ...(meta.storySignature || {}), run: String(run), title: script?.title || meta.title || meta.topic || '', storyRecipe: meta.storyRecipe || '',
    createdAt: Number(meta.createdAt) || Date.now(),
    ...(script?.look ? { look: script.look } : {}),
    ...(scenes.length ? { first: sentences(scenes[0].narration)[0] || '', last: sentences(scenes[scenes.length - 1].narration).pop() || '' } : {}),
  };
}

// dòng mới đứng đầu; ghi đè dòng cũ của cùng truyện nhưng giữ những gì dòng mới không có
function remember(ledger, entry) {
  const list = Array.isArray(ledger) ? ledger : [], old = list.find(x => x && x.run === entry.run) || {};
  const fresh = Object.fromEntries(Object.entries(entry).filter(([, v]) => v !== '' && v != null));
  return [{ ...old, ...fresh }, ...list.filter(x => x && x.run !== entry.run)].slice(0, KEEP);
}

// danh sách truyện đang có + các truyện chỉ còn trong sổ nhớ (đã xóa), bỏ truyện đang viết
function pastStories(runs, ledger, skip) {
  const kept = Object.entries(runs || {}).filter(([k, r]) => k !== skip && r).map(([k, r]) => {
    const note = (ledger || []).find(x => x.run === k) || {};
    return { ...note, ...r, ...(r.storySignature || {}) };
  });
  const gone = (ledger || []).filter(x => x && x.run !== skip && !Object.hasOwn(runs || {}, x.run));
  return Plan.storyHistory([...kept, ...gone]);
}

// Bộ cảnh cho truyện mới: theo lệnh vẽ của Muse, chỗ nào trùng hai video gần nhất (hoặc Muse bỏ trống) thì đổi sang thứ lâu chưa dùng.
function freshLook(wanted, history, seedText, castIds = []) {
  let s = Plan.storySeed(seedText);
  const R = () => { s = (s + 0x6d2b79f5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const pick = (list, used) => { const free = list.filter(x => !used.includes(x)), pool = free.length ? free : list; return pool[Math.floor(R() * pool.length)]; };
  const past = (history || []).map(h => h.look).filter(Boolean), want = wanted || {}, out = {};
  for (const field of ['wall', 'paper', 'floor', 'curtain']) {
    const list = Plan.LOOK[field];
    out[field] = want[field] && !past.slice(0, 2).some(l => l[field] === want[field]) ? want[field] : pick(list, past.slice(0, Math.min(5, list.length - 1)).map(l => l[field]));
  }
  // cả bộ tường + giấy + sàn + rèm không được trùng bất kỳ video nào còn nhớ
  const same = l => ['wall', 'paper', 'floor', 'curtain'].every(f => l[f] === out[f]);
  for (let i = 0; i < 12 && past.some(same); i++) out.curtain = pick(Plan.LOOK.curtain, [out.curtain]);
  out.season = want.season || pick(Plan.LOOK.season, past.slice(0, 1).map(l => l.season));   // mùa theo truyện: Muse đã nói thì giữ
  const colors = Plan.LOOK.outfit.filter(c => c !== 'natural'), taken = [];
  out.outfits = {};
  for (const id of castIds) {
    const asked = want.outfits?.[id], recent = past.slice(0, 3).map(l => l.outfits?.[id]).filter(Boolean);
    const color = asked && !taken.includes(asked) && !recent.slice(0, 2).includes(asked) ? asked : pick(colors, [...recent, ...taken]);
    out.outfits[id] = color; taken.push(color);
  }
  return out;
}

module.exports = { KEEP, entryOf, remember, pastStories, freshLook };
