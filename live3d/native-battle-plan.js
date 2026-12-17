// Sơ đồ trận dùng chung: render Live3D và Xưởng vẽ (xem trước diễn biến) tính vị trí đơn vị bằng đúng một công thức.
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const ease = u => u * u * (3 - 2 * u);

// Vị trí đơn vị ở thời điểm p (0–100) theo các mốc: đi thẳng giữa hai mốc, đến mốc sau đúng lúc mốc sau bắt đầu.
export function unitAt(unit, p) {
  const k = unit.keys; let i = 0; while (i + 1 < k.length && k[i + 1].p <= p) i++;
  const a = k[i], b = k[i + 1];
  if (!b || a.do === 'hold' || a.do === 'fire' || a.do === 'prone' || a.do === 'fall') return { x: a.at[0], z: a.at[1], key: a, i, moving: false, u: 0 };
  const u = clamp((p - a.p) / Math.max(1e-6, b.p - a.p), 0, 1), e = ease(u);
  return { x: a.at[0] + (b.at[0] - a.at[0]) * e, z: a.at[1] + (b.at[1] - a.at[1]) * e, key: a, i, moving: u < 1, u, to: b };
}
// Chỗ đứng của từng người trong đội hình, tính theo hướng đơn vị đang nhìn.
export function slot(unit, j, n, yaw) {
  const sp = unit.spacing ?? (unit.kind === 'infantry' ? 2.2 : unit.kind === 'cavalry' ? 3.2 : 9), f = unit.formation || 'line', fx = Math.cos(yaw), fz = -Math.sin(yaw), bx = Math.sin(yaw), bz = Math.cos(yaw);
  let s = 0, b = 0;   // s: ngang mặt đơn vị, b: lùi về sau
  if (f === 'column') { s = (j % 2 ? .6 : -.6); b = Math.floor(j / 2) * sp; }
  else if (f === 'wedge') { const r = Math.ceil(j / 2); s = (j % 2 ? 1 : -1) * r * sp * .8; b = r * sp * .7; }
  else if (f === 'scatter') { const h = Math.sin(j * 12.9898 + n * 78.233) * 43758.5453, q = h - Math.floor(h); s = (j - (n - 1) / 2) * sp + (q - .5) * sp; b = ((j * 7) % 3) * sp * .6 + q * sp * .5; }
  else { s = (j - (n - 1) / 2) * sp; b = (j % 2) * sp * .35; }
  return [s * fx - b * bx, s * fz - b * bz];
}

