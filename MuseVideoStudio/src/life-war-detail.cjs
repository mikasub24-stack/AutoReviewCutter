'use strict';
/* Chi tiết công sự: lời kể có bao cát thì phải dựng tường bao cát thật (beam style "sandbags"), không để một khối dài trơn. */
const SAND = /bao\s+cát|ụ\s+cát|công\s+sự\s+cát|sand\s*bags?|sandbagged/iu;
function sandbagIssues(text, objects) {
  if (!SAND.test(String(text || ''))) return [];
  const list = Array.isArray(objects) ? objects : [];
  const has = list.some(o => o && (o.kind === 'beam' || o.part?.kind === 'beam') && ((o.style ?? o.part?.style) === 'sandbags'));
  return has ? [] : ['lời kể có bao cát: dựng tường bao cát bằng beam có style:"sandbags" (from/to nằm ngang, width là chiều cao, thick là bề dày), không dùng khối trơn.'];
}
module.exports = { sandbagIssues };
