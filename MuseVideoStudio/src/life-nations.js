// Các nước trong «Truyện chiến tranh» (Thế chiến 2, chiến tranh Việt Nam): màu quân phục (áo, quần, mũ / kim loại) và cờ thật.
// Cờ là ảnh trong assets/env/flags (tools/flags/make_flags.py dựng từ bộ flag-icons, MIT, và hai lá cờ lịch sử vẽ riêng).
// Đơn vị, nhân vật vẫn hư cấu. Cờ Đức quốc xã KHÔNG được vẽ, không có chữ vạn: phe Đức dùng quân phục xám xanh, cờ ba sọc đen-trắng-đỏ có chữ thập sắt (de_bwr), xe và máy bay mang chữ thập Balkenkreuz.
// Thời cổ đại / thế giới hư cấu không dùng nước thật: giữ hai phe màu như cũ.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.lifeNations = factory();
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';
  const NATIONS = {
    us: { name: 'the United States', flag: 'us', banner: '3C3B6E', uni: { ww2: ['6A6F4A', '5E6044', '5D6143'], vietnam: ['5F6B44', '4E5A38', '56603E'] } },
    gb: { name: 'Britain', flag: 'gb', banner: '1B2A5E', uni: { ww2: ['6E6347', '62593F', '666246'] } },
    fr: { name: 'France', flag: 'fr', banner: '2A4C8A', uni: { ww2: ['7B7253', '6A6249', '6E6650'] } },
    su: { name: 'the Soviet Union', flag: 'su', banner: 'A6231F', uni: { ww2: ['6B6A3E', '4F5A3D', '6A6B48'] } },
    de: { name: 'Germany', flag: 'de_bwr', banner: '3A3C40', uni: { ww2: ['5E6862', '4E5752', '545D57'] } },
    pl: { name: 'Poland', flag: 'pl', banner: 'B3262F', uni: { ww2: ['72684A', '5E5840', '6A6D55'] } },
    jp: { name: 'Japan', flag: 'jp', banner: 'B3262F', uni: { ww2: ['A08F4C', '8C7E43', '857B48'] } },
    it: { name: 'Italy', flag: 'it', banner: '2F7A45', uni: { ww2: ['7C8268', '676C58', '6E7462'] } },
    au: { name: 'Australia', flag: 'au', banner: '1F2F6B', uni: { ww2: ['78744A', '646140', '6C6C45'], vietnam: ['6E6A3A', '5A5730', '626036'] } },
    ca: { name: 'Canada', flag: 'ca', banner: 'B3262F', uni: { ww2: ['746B48', '655D41', '6C6B4A'] } },
    nl: { name: 'the Netherlands', flag: 'nl', banner: '21468B', uni: { ww2: ['6F6B4E', '5A5A44', '66684E'] } },
    gr: { name: 'Greece', flag: 'gr', banner: '0D5EAF', uni: { ww2: ['8A7552', '736143', '7A6C4B'] } },
    fi: { name: 'Finland', flag: 'fi', banner: '1F4A8C', uni: { ww2: ['767B6A', '5C6252', '6A7060'] } },
    cn: { name: 'China', flag: 'tw', banner: 'B3262F', uni: { ww2: ['76828A', '5D6770', '6B7679'] } },
    vn: { name: 'North Vietnam', flag: 'vn', banner: 'B3262F', uni: { vietnam: ['8C9460', '767E52', '9A9C6C'] } },
    sv: { name: 'South Vietnam', flag: 'sv', banner: 'E0B52E', uni: { vietnam: ['5C6C46', '4B5A3A', '54633F'] } },
    kr: { name: 'South Korea', flag: 'kr', banner: '2B4A8C', uni: { vietnam: ['5E6A44', '4C5836', '55603C'] } },
    nz: { name: 'New Zealand', flag: 'nz', banner: '1F2F6B', uni: { vietnam: ['677040', '545D38', '5C6640'] } }
  };
  const PAIRS = {
    ww2: [['us', 'de'], ['gb', 'de'], ['su', 'de'], ['fr', 'de'], ['pl', 'de'], ['ca', 'de'], ['nl', 'de'], ['us', 'jp'], ['au', 'jp'], ['gb', 'jp'], ['cn', 'jp'], ['gr', 'it'], ['gb', 'it'], ['su', 'fi']],
    vietnam: [['us', 'vn'], ['sv', 'vn'], ['au', 'vn'], ['kr', 'vn'], ['nz', 'vn']]
  };
  const FLAG_IDS = [...new Set(Object.values(NATIONS).map(n => n.flag).filter(Boolean))];

  const has = (era, id) => !!NATIONS[id]?.uni[era];
  const validSides = (era, sides) => {
    const s = Array.isArray(sides) ? sides.map(String) : [];
    return s.length === 2 && s[0] !== s[1] && has(era, s[0]) && has(era, s[1]) ? s : [];
  };
  // Chọn cặp nước cho một tập, tránh cặp xuất hiện trong các tập gần đây; đổi bên trái / phải ngẫu nhiên.
  function pickSides(era, rand = Math.random, recent = []) {
    const pairs = PAIRS[era];
    if (!pairs) return [];
    const used = new Set(recent.map(r => [...(r || [])].sort().join('|')));
    const fresh = pairs.filter(p => !used.has([...p].sort().join('|')));
    const pool = fresh.length ? fresh : pairs;
    const p = pool[Math.floor(rand() * pool.length) % pool.length];
    return rand() < .5 ? [p[0], p[1]] : [p[1], p[0]];
  }
  const infoOf = (era, id) => ({ id, name: NATIONS[id].name, flag: NATIONS[id].flag, banner: NATIONS[id].banner, uniform: NATIONS[id].uni[era] });
  // Thông tin hai phe cho bộ vẽ; ids hỏng / thiếu thì chọn lại ổn định theo hạt giống của truyện. Thời kỳ không có nước thật: [].
  function sidesOf(era, ids, seed = 0) {
    if (!PAIRS[era]) return [];
    let s = validSides(era, ids);
    if (!s.length) { let x = (Number(seed) >>> 0) || 1; s = pickSides(era, () => (x = (Math.imul(x, 1664525) + 1013904223) >>> 0) / 4294967296); }
    return s.map(id => infoOf(era, id));
  }
  const nameOf = ids => ids.map(id => NATIONS[id].name);

  return { NATIONS, PAIRS, FLAG_IDS, validSides, pickSides, sidesOf, nameOf };
});
