'use strict';
// Soát dữ liệu cảnh dựng mới (nativeStage) trước khi mở các cửa sổ vẽ: lỗi dữ liệu thì báo đúng cảnh, đúng chỗ thiếu,
// không tự thử lại (thử lại cũng hỏng y như cũ). Cùng luật với Live3D auto-film.js.
const OLD_ERAS = new Set(['ancient', 'fiction']);
const PeriodKits = require('./life-period-kits.cjs');
const { compileNativeLayout, liftLandNodes } = require('./life-native-layout.js');
const { checkNativeScene } = require('./life-native-validate.js');
const { dressScenes } = require('./life-set-dressing.cjs');
const ModelGap = require('./life-model-gap.cjs');
const { repairLofts } = require('./life-layout-repair.cjs');
const actorIds = (sc) => (Array.isArray(sc && sc.actors) ? sc.actors : []).filter(a => a && typeof a === 'object' && typeof a.id === 'string' && a.id.length).map(a => a.id);
const GUNPOWDER_EVENTS = new Set(['shell', 'airstrike', 'napalm', 'flare', 'airdrop', 'paradrop']);

function nativeStageIssues(timeline) {
  const out = [], sides = Array.isArray(timeline && timeline.sides) ? timeline.sides : [], era = timeline && timeline.era;
  (timeline && timeline.scenes || []).forEach((sc, i) => {
    const ns = sc && sc.nativeStage, battle = ns && ns.battle;
    if (!ns) return;
    const name0 = `Cảnh ${i + 1} («${(timeline.eras && timeline.eras[i] && timeline.eras[i].title) || sc.title || 'chưa đặt tên'}»)`;
    // dựng thử bố cục và soát đúng như Live3D sẽ làm: lỗi chắc chắn thì báo ngay, không mở cửa sổ vẽ để chờ
    if (ns.terrain) try { checkNativeScene(compileNativeLayout(ns, { quiet: true }), actorIds(sc)); }
    catch (e) { out.push(`${name0}: ${String(e && e.message || e).replace(/^Dựng cảnh 3D:\s*/, '')}.`); return; }
    const name = `Cảnh ${i + 1} («${(timeline.eras && timeline.eras[i] && timeline.eras[i].title) || sc.title || 'chưa đặt tên'}»)`;
    if (era && !ns.period) out.push(`${name}: thiếu năm, địa bàn hoặc danh sách phục trang/đạo cụ (period) của cảnh thời ${era}.`);
    if (!battle) return;
    if (era && sides.length < 2) out.push(`${name}: trận đánh cần đủ hai phe nhưng truyện chỉ có ${sides.length} phe (thời kỳ ${era}).`);
    const used = new Set((battle.units || []).map(u => u && u.side === 'b' ? 'b' : 'a'));
    if (used.size < 2) out.push(`${name}: trận đánh chỉ có đơn vị phe ${[...used].join('') || 'nào'}; cần đơn vị của cả phe a và phe b.`);
    if (OLD_ERAS.has(era)) {
      for (const u of battle.units || []) if (u && u.kind && u.kind !== 'infantry' && u.kind !== 'cavalry' && u.kind !== 'galley') out.push(`${name}: thời trước thuốc súng không có «${u.kind}» (đơn vị ${u.id}); chỉ dùng bộ binh, kỵ binh và galley (chiến thuyền chèo).`);
      for (const e of battle.events || []) if (e && GUNPOWDER_EVENTS.has(e.kind)) out.push(`${name}: thời trước thuốc súng không có sự kiện «${e.kind}».`);
    }
  });
  return out;
}

// Hình Muse viết mà Live3D chưa có cách dựng riêng: Live3D dựng tạm bằng địa hình hoặc bỏ qua. Ghi vào nhật ký để biết mà sửa lệnh vẽ.
function nativeStageNotes(timeline) {
  enrichNativeStages(timeline);
  const out = [...(Array.isArray(timeline && timeline.__dressed) ? timeline.__dressed : []), ...((timeline && timeline.__drawn && timeline.__drawn.notes) || [])];
  (timeline && timeline.scenes || []).forEach((sc, i) => {
    const ns = sc && sc.nativeStage; if (!ns || !ns.layout) return;
    try { compileNativeLayout(ns, { strict: true }); }
    catch (e) { const m = String(e && e.message || e); if (/chưa hỗ trợ|chưa có cách dựng/.test(m)) out.push(`Cảnh ${i + 1}: ${m.replace(/; núi, đồi.*$/, '')}; Live3D dựng tạm bằng địa hình gần nhất (núi, đồi, tuyết) hoặc bỏ qua chi tiết đó.`); }
  });
  return out;
}

// Muse hiểu mùa của truyện: truyện mùa đông, tuyết (vd. Cổng Ba Tư tháng 1) thì cảnh ngoài trời có tuyết phủ dù lệnh vẽ cũ quên ghi terrain.snow.
const SNOW = /\bsnow|snowy|blizzard|tuyết/i, WINTER = /\bwinter|frost|frozen|mùa đông|giá rét/i;
// Lệnh vẽ cũ viết núi, đồi, tuyết thành hình con (kind "terrain"...): Muse viết lại thành terrain.features/snow/relief
// để Live3D dựng đúng dãy núi, không phải đoán.
function enrichNativeStages(timeline) {
  const story = String(timeline && timeline.weather || '');
  (timeline && timeline.scenes || []).forEach(sc => {
    if (sc && sc.nativeStage) repairLofts(sc.nativeStage);   // truyện đã lưu có loft rim sai chiều / lệch đỉnh: chỉnh trước khi vẽ, khỏi viết lại
    if (sc && sc.nativeStage && sc.nativeStage.layout && sc.nativeStage.terrain) { const r = liftLandNodes(sc.nativeStage); if (r.moved.length) sc.nativeStage = r.stage; }
    const t = sc && sc.nativeStage && sc.nativeStage.terrain; if (!t || t.snow != null) return;
    const said = (Array.isArray(sc.captions) ? sc.captions.map(c => c && c.text || '').join(' ') : '') + ' ' + String(sc.narration || '');
    if (SNOW.test(said)) t.snow = .7;
    else if (SNOW.test(story) || WINTER.test(story) || WINTER.test(said)) t.snow = .45;
  });
  if (timeline && !timeline.__dressed) { const said = dressScenes(timeline); Object.defineProperty(timeline, '__dressed', { value: said, enumerable: false }); }
  // Xe / pháo thiếu mẫu 3D của nước đó: gắn mẫu Muse đã vẽ (timeline.drawnModels) thay cho đơn vị; chỗ chưa có mẫu vẽ được báo ở nativeStageIssues.
  if (timeline && !timeline.__drawn) { const r = ModelGap.applyDrawn(timeline); Object.defineProperty(timeline, '__drawn', { value: r, enumerable: false }); }
  return timeline;
}

function assertNativeStages(timeline) {
  // trận thời trước thuốc súng: mỗi đơn vị phải có bộ trang phục chi tiết; Muse tự mở rộng chỗ mơ hồ/thiếu rồi kiểm lại
  enrichNativeStages(timeline);
  const issues = [...nativeStageIssues(timeline), ...((timeline && timeline.__drawn && timeline.__drawn.left) || []), ...PeriodKits.expandBattleKits(timeline)];
  if (issues.length) throw Object.assign(Error('Live3D không thể nạp cảnh: ' + issues.slice(0, 4).join(' ') + (issues.length > 4 ? ` (còn ${issues.length - 4} lỗi nữa)` : '') + ' Viết lại cảnh đó trong tab Truyện rồi dựng tiếp; các cảnh đã vẽ xong được giữ.'), { code: 'LIVE3D_INVALID_SCENE' });
}

module.exports = { nativeStageIssues, nativeStageNotes, enrichNativeStages, assertNativeStages };
