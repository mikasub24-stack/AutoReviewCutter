// Kỷ luật bắn: chọn mục tiêu cho người và xe. Thuần tính toán, không phụ thuộc THREE.

// Bắn vào nhóm địch GẦN NHẤT thay vì rải lên cả đơn vị địch: người ở xa nhau cùng nhắm về một cụm, nên các đường đạn
// chụm lại có hướng, không tỏa khắp khung hình («bắn loạn xạ»). count = số địch gần nhất được chọn, n đổi dần theo từng loạt.
export function pickFoe(foes, from, slot, n, count = 4) {
  if (!foes || !foes.length) return null;
  const near = foes.map(m => ({ m, d: Math.hypot(m.pos.x - from[0], m.pz - from[1]) })).sort((a, b) => a.d - b.d).slice(0, Math.max(1, Math.min(count, foes.length)));
  return near[(((slot * 3 + n) % near.length) + near.length) % near.length].m;
}

// Xe tăng đứng yên không có mục tiêu ghi trong mốc, trong khi trận đang đánh: tự yểm trợ, bắn vào đơn vị địch gần nhất trong tầm
// (xoay nòng, nổ súng) thay vì trơ trơ giữa trận. Trả về đơn vị địch, hoặc null.
export function supportTarget(unit, units, centreOf, range = 380) {
  const side = unit.def.side, mine = centreOf(unit);
  let best = null, bd = range;
  for (const e of units) {
    if (e === unit || e.def.side === side) continue;
    if (!e.men.some(a => !a.dead) && !e.cars.some(v => !v.burning)) continue;
    const c = centreOf(e), d = Math.hypot(c[0] - mine[0], c[1] - mine[1]);
    if (d < bd) { bd = d; best = e; }
  }
  return best;
}

// Địch là xe (xe tăng, xe tải): bắn vào thân chiếc xe gần nhất, không rải ngẫu nhiên quanh tâm đơn vị. Trả về xe còn nguyên, hoặc null.
export function pickCar(cars, from) {
  let best = null, bd = Infinity;
  for (const v of cars || []) { if (v.burning) continue; const d = Math.hypot(v.g.position.x - from[0], v.g.position.z - from[1]); if (d < bd) { bd = d; best = v; } }
  return best;
}
