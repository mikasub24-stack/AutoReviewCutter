'use strict';
/* Chi tiết công sự: lời kể có bao cát thì phải dựng tường bao cát thật (beam style "sandbags"), không để một khối dài trơn. */
const SAND = /bao\s+cát|ụ\s+cát|công\s+sự\s+cát|sand\s*bags?|sandbagged/iu;
function sandbagIssues(text, objects) {
  if (!SAND.test(String(text || ''))) return [];
  const list = Array.isArray(objects) ? objects : [];
  const has = list.some(o => o && (o.kind === 'beam' || o.part?.kind === 'beam') && ((o.style ?? o.part?.style) === 'sandbags'));
  return has ? [] : ['lời kể có bao cát: dựng tường bao cát bằng beam có style:"sandbags" (from/to nằm ngang, width là chiều cao, thick là bề dày), không dùng khối trơn.'];
}
/* Đèo núi và tường đá chặn đèo (vd. Cổng Ba Tư, Ariobarzanes): lời kể có đèo thì địa hình phải có hai dãy núi kẹp khe hẹp và sườn lộ đá,
   có tường đá chặn đèo thì dựng tường đá khan (beam style "stones"), không để bãi phẳng hay một khối hộp. */
const PASS = /\bđèo\b|hẻm\s+núi|khe\s+núi|cổng\s+ba\s+tư|\bmountain\s+pass\b|\bthe\s+pass\b|\bgorge\b|\bdefile\b|persian\s+gates|thermopylae/iu;
const WALL = /tường\s+đá|lũy\s+đá|xây\s+tường|walled|stone\s+wall|\bwall(ed)?\s+(off|the\s+pass)|rampart/iu;
function passIssues(text, plan3d) {
  const said = String(text || ''), out = [], s = plan3d || {}, ter = s.terrain || {};
  if (PASS.test(said)) {
    const ridges = (Array.isArray(ter.features) ? ter.features : []).filter(f => f && (f.kind === 'ridge' || f.kind === 'hill') && Number(f.height) >= 12);
    if (ridges.length < 2) out.push('lời kể có đèo núi: terrain.features cần ít nhất hai dãy ridge cao 15–35 m kẹp hai bên một khe hẹp 8–16 m (mỗi dãy radius ngang 12–18, dọc 50–70, đặt ở x≈±18 khi khe chạy theo trục z), không dựng bãi phẳng.');
    if (!(Number(ter.rock) >= .4)) out.push('lời kể có đèo núi: thêm terrain.rock 0.7–1 (sườn dốc lộ vách đá) và terrain.boulders 0.4–0.8 (đá tảng), rockMat là vật liệu stone màu đá vùng đó.');
  }
  if (WALL.test(said)) {
    const list = [...(Array.isArray(s.objects) ? s.objects : []), ...(Array.isArray(s.layout?.nodes) ? s.layout.nodes : [])];
    if (!list.some(o => o && (o.kind === 'beam' || o.part?.kind === 'beam') && (o.style ?? o.part?.style) === 'stones'))
      out.push('lời kể có tường đá chặn: dựng beam style:"stones" (tường đá khan) ngang qua khe, from/to nằm ngang, width là chiều cao 1.5–3 m, thick là bề dày 0.8–1.5 m, hai đầu cắm vào sườn núi, không dùng khối hộp trơn.');
  }
  return out;
}
module.exports = { sandbagIssues, passIssues };
