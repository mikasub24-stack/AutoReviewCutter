'use strict';
/* Thả dù chỉ được dựng khi lời kể (nguồn) có nói tới; không bịa thêm cảnh dù. */
const CARGO = /thả\s+dù|tiếp\s+tế\s+bằng\s+dù|thả\s+(?:hàng|kiện\s+hàng|tiếp\s+tế|đồ\s+tiếp\s+tế)|kiện\s+hàng\s+(?:rơi|dù)|dù\s+hàng|air\s*-?\s*drops?|air\s*-?\s*dropped|parachut(?:e|ed|es)|supply\s+drops?|dropped\s+(?:supplies|ammunition|bundles|cargo)|resuppl(?:y|ied)\s+by\s+air/iu;
const MEN = /nhảy\s+dù|lính\s+dù|quân\s+dù|đổ\s+bộ\s+đường\s+không\s+bằng\s+dù|paratroop(?:er|ers|s)?|parachutists?|airborne\s+(?:drop|assault|troops)|(?:parachute|combat)\s+jumps?|jumped\s+(?:from|out\s+of)\s+(?:the\s+)?(?:plane|aircraft)/iu;
function dropSourceIssues(text, events) {
  const t = String(text || ''), out = [];
  for (const e of Array.isArray(events) ? events : []) {
    if (e?.kind === 'airdrop' && !CARGO.test(t)) out.push('sự kiện airdrop (thả hàng bằng dù) chỉ dùng khi lời kể/nguồn nói có thả dù tiếp tế; cảnh này không nói, hãy bỏ đi.');
    if (e?.kind === 'paradrop' && !MEN.test(t)) out.push('sự kiện paradrop (lính nhảy dù) chỉ dùng khi lời kể/nguồn nói có lính nhảy dù; cảnh này không nói, hãy bỏ đi (quân tiếp viện bằng trực thăng thì dùng đơn vị helicopter).');
  }
  return [...new Set(out)];
}
module.exports = { dropSourceIssues };
