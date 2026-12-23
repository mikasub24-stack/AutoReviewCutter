// Muse «✨ Tự dựng»: mỗi nửa giây ghi chỗ đứng của từng phe trên khung hình (sau khi máy quay đã đặt xong cho khung này),
// để khung chặt zoom đúng vào phe mà câu kể nhắc tới. Sự kiện { t, kind: 'aim', s: { idPhe: [x, y, n] } }: x, y = 0..1 tính từ góc trên trái,
// n = số người của phe đang thấy trong khung. Chỉ đọc vị trí, không đổi gì trên hình.
import * as THREE from 'three';
const v = new THREE.Vector3();
let last = -9;
export function sampleAim(story, cam, every = .5) {
  const T = Number(story && story.T) || 0;
  if (T < last) last = -9;
  if (T - last < every) return;
  last = T;
  const ids = story.sideIds || [], acc = {};
  const people = [...((story.battle && story.battle.crowd) || []), ...(story.actors || [])];
  for (const a of people) {
    if (!a || a.dead || !a.root) continue;
    const id = (a.side && a.side.id) || (a.sd === 1 ? ids[1] : a.sd === 0 ? ids[0] : '');
    if (!id) continue;
    a.root.getWorldPosition(v); v.y += 1.1; v.project(cam);
    if (v.z > 1 || Math.abs(v.x) > 1 || Math.abs(v.y) > 1) continue;
    const s = acc[id] || (acc[id] = [0, 0, 0]); s[0] += (v.x + 1) / 2; s[1] += (1 - v.y) / 2; s[2]++;
  }
  const s = {};
  for (const [id, [x, y, n]] of Object.entries(acc)) s[id] = [+(x / n).toFixed(3), +(y / n).toFixed(3), n];
  if (Object.keys(s).length) (window.__ev = window.__ev || []).push({ t: T, kind: 'aim', gain: 0, s });
}
