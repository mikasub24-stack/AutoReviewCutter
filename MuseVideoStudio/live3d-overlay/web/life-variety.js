// «Truyện đời thường»: mỗi video một bộ cảnh riêng. Hạt giống lấy từ video (tên truyện), nên trong một video
// cùng một nơi luôn giống nhau, còn sang video khác thì màu tường, sàn, rèm, đồ đạc, hướng phòng, mùa cây, màu áo đều đổi.
export const hashText = s => Array.from(String(s)).reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);
export const videoSeed = tl => (Number(tl?.visualSeed) >>> 0) || hashText(tl?.title || JSON.stringify((tl?.scenes || []).map(s => [s.place, (s.actors || []).map(a => a.id)])));
export function chooser(seed, key) {
  let s = hashText(seed + '|' + key);
  const R = () => { s = (s + 0x6d2b79f5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  R.pick = list => list[Math.floor(R() * list.length)];
  R.two = list => { const a = Math.floor(R() * list.length), b = (a + 1 + Math.floor(R() * (list.length - 1))) % list.length; return [list[a], list[b]]; };
  return R;
}

const warm = [['paper', '#a9b39a', '#e8e0c8'], ['stripe', '#c9b391', '#f2e8d4'], ['paper', '#9fb0bf', '#eef2f4'], ['plaster', '#dcc4a8'], ['dots', '#b9968a', '#f4e4da'], ['plaster', '#b4c4ac'], ['stripe', '#8a9a8a', '#c8d4bc'], ['plaster', '#e4d8bc'], ['paper', '#c7a66a', '#f4e6c4'], ['stripe', '#a88a9a', '#d8c4d0']];
const WALLS = {
  living: warm,
  bedroom: [...warm, ['dots', '#8a96b0', '#dce2f0'], ['paper', '#b7a5a0', '#f0e6da']],
  library: [['paper', '#5f7058', '#a8a488'], ['stripe', '#6a3a34', '#94604e'], ['plaster', '#3f5260'], ['paper', '#7a6446', '#b49a6c'], ['plaster', '#5a4a5e']],
  kitchen: [['plaster', '#d9cdaa'], ['plaster', '#c8d5c4'], ['stripe', '#e6d4bc', '#d4b894'], ['plaster', '#cfd9e0'], ['plaster', '#e6c89a'], ['dots', '#e0ccc0', '#c89a8a'], ['plaster', '#e4e0d4']],
  cafe: [['plaster', '#b98a68'], ['plaster', '#6f8478'], ['stripe', '#8a4a40', '#a86a5a'], ['plaster', '#c3a071'], ['plaster', '#5f6a7a'], ['plaster', '#8a6f5a']],
  office: [['plaster', '#a4aaa8'], ['plaster', '#b9b3a6'], ['plaster', '#9aa8b4'], ['plaster', '#d0ccc0'], ['stripe', '#a8a090', '#bcb4a2']],
  classroom: [['plaster', '#d8d2b8'], ['plaster', '#c4d6c4'], ['plaster', '#d0dae6'], ['plaster', '#e6d4b4']],
  museum: [['plaster', '#7d3f3a'], ['plaster', '#2f4a56'], ['plaster', '#3f5642'], ['plaster', '#5a4a6a'], ['plaster', '#8a7a62']],
  clinic: [['plaster', '#d8e0dc'], ['plaster', '#dce4ee'], ['plaster', '#e8e4d8'], ['plaster', '#d2e4d6']],
  workshop: [['plaster', '#9a8a70'], ['plaster', '#8a9088'], ['plaster', '#a08060'], ['plaster', '#b0a48c']],
};
const FLOORS = ['#8a5a32', '#6a4428', '#a87848', '#7a5038', '#b08a5c', '#5a3a26', '#96704e', '#86603e'];
const CURTAINS = ['#a8532f', '#cdbfa6', '#c9a84a', '#3a5a6a', '#6a2f28', '#5a7a52', '#8a5a7a', '#e0d8c6', '#35507a', '#b8745a'];
const CLOTHS = ['#7c3f36', '#3f5a5c', '#6a5a7a', '#8a6a4a', '#35507a', '#5a6a3a', '#a86a3a', '#4a4a52', '#9a7a8a', '#2f6a5a', '#b09a6a', '#8a2f3a'];
const RUGS = [['#6e2a24', '#d8b878', '#24424a'], ['#3a4a62', '#d0c0a0', '#7a3a3a'], ['#3a5a46', '#e0d0a8', '#8a3b34'], ['#2c3e55', '#c8a868', '#6a2a28'], ['#8a6a4a', '#e8dcc4', '#5a3a2a'], ['#5a3a5a', '#d8c0a8', '#2f4a4a'], ['#b0703a', '#f0e0c0', '#3a4a3a'], ['#48545a', '#c8ccc4', '#8a5a3a']];
const WOODS = ['#5a361c', '#3a2414', '#7a4a26', '#9a6a3c', '#b89a6a', '#6a3a2a', '#8a7a62', '#c8b08a'];
const SEATWOOD = ['#6b4022', '#3a2414', '#8a5a30', '#a8804a', '#4a2c18', '#5a3a2a'];
const CABINETS = ['#6f8a7c', '#5a7090', '#c8b890', '#a85a48', '#dcd8c8', '#7a8a58', '#4a5a62', '#c89a3a', '#8a6a7a'];
const FRIDGES = ['#d9d4c4', '#a8c0c8', '#b84a3a', '#e8e0c8', '#5a6a72', '#9ab09a'];
const TILES = ['#e8e4d8', '#b8d0d0', '#e8d0a8', '#d8c4c0', '#c8d4b8', '#8aa0b4'];
const PLAIN = ['cafe', 'office', 'classroom', 'museum', 'clinic', 'workshop'];

// tên trong «lệnh vẽ» của Muse (khớp LOOK ở life-plan.js) → màu thật
const ORDER_WALL = { cream: '#e4d8bc', sage: '#a9b39a', blue: '#9fb0bf', peach: '#dcc4a8', mustard: '#c7a66a', rose: '#b9968a', mint: '#b4c4ac', grey: '#b6b6b0', brick: '#a86a54', teal: '#6a8c8e' };
const ORDER_PAPER = { plain: 'plaster', stripes: 'stripe', dots: 'dots', pattern: 'paper' };
const ORDER_FLOOR = { honey: '#a87848', oak: '#96704e', walnut: '#6a4428', cherry: '#7a3a28', pale: '#c4a678', dark: '#4a3020' };
const ORDER_CURTAIN = { rust: '#a8532f', linen: '#cdbfa6', mustard: '#c9a84a', navy: '#2f3f63', wine: '#6a2f28', green: '#5a7a52', plum: '#8a5a7a', ivory: '#e0d8c6', denim: '#5a7090', terracotta: '#b8745a' };
const OUTFITS = ['natural', 'blue', 'green', 'red', 'mustard', 'teal', 'plum', 'tan', 'slate', 'rust'];   // thứ tự khớp CLOTH_TINTS
const HOME = ['living', 'kitchen', 'bedroom'];
const lighten = (hex, k = .45) => '#' + [1, 3, 5].map(i => { const v = parseInt(hex.slice(i, i + 2), 16); return Math.round(v + (255 - v) * k).toString(16).padStart(2, '0'); }).join('');

// nhà người kể vẽ theo lệnh; quán, phòng khám, lớp học... giữ bộ bốc theo video
function ordered(style, S, want) {
  if (!want || !HOME.includes(style)) return S;
  const col = ORDER_WALL[want.wall], kind = ORDER_PAPER[want.paper];
  if (col) { const k = kind || 'plaster'; S.wall = k === 'plaster' ? [k, col] : [k, col, lighten(col)]; }
  if (ORDER_FLOOR[want.floor]) S.floor = ORDER_FLOOR[want.floor];
  if (ORDER_CURTAIN[want.curtain]) S.curtain = ORDER_CURTAIN[want.curtain];
  return S;
}

export function roomLook(style, base, V, want) {
  const [cloth0, cloth1] = V.two(CLOTHS);
  return ordered(style, {
    ...base, wall: V.pick(WALLS[style] || WALLS.living), floor: V.pick(FLOORS), planks: 10 + Math.floor(V() * 7), turned: V() < .35,
    curtain: V.pick(CURTAINS), cloth: [cloth0, cloth1], rug: PLAIN.includes(style) ? null : V.pick(RUGS), rugSize: .85 + V() * .3,
    wood: style === 'clinic' ? V.pick(['#b89a6a', '#c8b08a', '#8a7a62']) : V.pick(WOODS), seatWood: V.pick(SEATWOOD),
    cabinet: V.pick(CABINETS), fridge: V.pick(FRIDGES), tile: V.pick(TILES), mirror: V() < .5,
    variant: Math.floor(V() * 3), art: 2 + Math.floor(V() * 900), photo: 2 + Math.floor(V() * 900), books: Math.floor(V() * 900),
    accent: V.pick(CLOTHS), plant: 1 + Math.floor(V() * 30),
  }, want);
}

const HOUSES = ['#9db0ac', '#c8a890', '#a8b8c8', '#d8ccb0', '#a87868', '#8a9a80', '#c8b0c0', '#d8d8d0'];
export function yardLook(V, want) {
  const drawn = V.pick(['summer', 'summer', 'autumn', 'autumn', 'spring']), season = ['spring', 'summer', 'autumn'].includes(want?.season) ? want.season : drawn;
  const leaves = { summer: [null], autumn: ['#e8862a', '#e0b030', '#c8542a', '#d89a38'], spring: [null, null, '#f4b8c8', '#f2e8ee'] }[season];
  return {
    season, leaves, grass: { summer: V.pick(['#a8c878', '#98c070', '#b4cc80']), autumn: V.pick(['#d0b478', '#c8a868']), spring: '#bcdc88' }[season],
    tuft: season === 'autumn' ? '#c8a050' : null, trees: 26 + Math.floor(V() * 16), depth: V() * 3,
    sky: V() * Math.PI * 2, hills: 3 + Math.floor(V() * 4), path: V.pick(['#e8dac4', '#c8b49a', '#d8d4cc', '#c89a80', '#b8c0b0']), pathW: 2.8 + V() * 1.2,
    bench: V.pick(['#8a5a2c', '#6a3a1c', '#a8804a', '#3f5a46', '#7a3028', '#d8d0bc']), iron: V.pick(['#26302a', '#1c2432', '#2a2a2c', '#3a2a22']),
    house: V.pick(HOUSES), deck: V.pick(['#8a6a4a', '#a88a62', '#6a4a34', '#9a8a74']), rail: V.pick(['#e8e2d2', '#e8e2d2', '#7a5a3a', '#c8d4d8']),
    cloth: V.two(CLOTHS), flowers: V.pick([['#e4b23c', '#d9567a', '#f2efe6', '#8a6ad0'], ['#f08030', '#f4d040', '#c83c2c', '#f2efe6'], ['#6a8ad8', '#a878d8', '#f2efe6', '#e890b8'], ['#f2efe6', '#f4d040', '#f2efe6', '#d9567a']]),
    water: V.pick(['#4a6a7a', '#3a6a68', '#5a728a', '#48586a']), mirror: V() < .5, wet: V() < .3,   // video «sau cơn mưa»
  };
}

// lật cả phòng trái <-> phải (cửa sổ, kệ, giường, đèn... đổi bên); chỗ ngồi của người diễn giữ nguyên
export function mirror(group, from, to = group.children.length) {
  for (const o of group.children.slice(from, to)) {
    o.position.x *= -1; o.rotation.y *= -1; o.rotation.z *= -1;
    if (!o.userData.noMirror) o.scale.x *= -1;
  }
}

// màu áo quần riêng cho từng video: nhân với màu vải, giữ nguyên độ sáng; da (tay, cổ) được chừa ra
const CLOTH_TINTS = [null, [.55, .75, 1.75], [.7, 1.22, .68], [1.75, .68, .66], [1.5, 1.1, .45], [.55, 1.18, 1.3], [1.3, .76, 1.42], [1.28, 1.02, .76], [.86, .98, 1.18], [1.4, .9, .62]];
export const clothTint = (seed, id, ask) => OUTFITS.includes(ask) ? CLOTH_TINTS[OUTFITS.indexOf(ask)] : CLOTH_TINTS[Math.floor(chooser(seed, 'cloth|' + id)() * CLOTH_TINTS.length)];
export const tintGLSL = t => {
  const w = .2126 * t[0] + .7152 * t[1] + .0722 * t[2], v = t.map(x => (x / w).toFixed(3)).join(', ');
  return `
 { vec3 q = pow(max(diffuseColor.rgb, vec3(0.)), vec3(0.4545)); float mx = max(q.r, max(q.g, q.b)), mn = min(q.r, min(q.g, q.b)), d = mx - mn;
   float hue = d < 1e-4 ? 0.5 : (mx == q.r ? mod((q.g - q.b) / d, 6.0) : mx == q.g ? (q.b - q.r) / d + 2.0 : (q.r - q.g) / d + 4.0) / 6.0;
   float sat = mx < 1e-4 ? 0.0 : d / mx;
   float skin = smoothstep(0.02, 0.04, hue) * (1.0 - smoothstep(0.11, 0.13, hue)) * smoothstep(0.14, 0.22, sat) * (1.0 - smoothstep(0.7, 0.82, sat)) * smoothstep(0.26, 0.4, mx);
   float l = dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722));
   diffuseColor.rgb = mix(diffuseColor.rgb, l * vec3(${v}), 0.82 * (1.0 - skin)); }`;
};
