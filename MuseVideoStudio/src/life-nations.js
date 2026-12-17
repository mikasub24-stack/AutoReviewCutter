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
    nz: { name: 'New Zealand', flag: 'nz', banner: '1F2F6B', uni: { vietnam: ['677040', '545D38', '5C6640'] } },
    // Thời cổ / trung đại: các dân tộc, đế quốc theo nguồn (áo, quần / váy giáp, kim loại); không có cờ quốc gia, chỉ màu cờ hiệu
    persia: { name: 'the Persians', banner: 'B8862B', uni: { ancient: ['6E3B6B', '4A3A2E', '9A8A60'] }, re: /persia|achaemenid|sassanid|parthian|ariobarzan|darius|xerxes|cyrus|ba tư/i },
    macedon: { name: 'the Macedonians', banner: '7A1E1A', uni: { ancient: ['8E2F25', '5A4636', 'B08D57'] }, re: /macedon|alexander|philip ii|parmenion|craterus|hephaestion|makedon/i },
    greece: { name: 'the Greeks', banner: '2E4C8A', uni: { ancient: ['3E5A8A', '5A4A38', 'B08D57'] }, re: /\bgreeks?\b|greece|hellen|athen|sparta|leonidas|themistocles|thermopyl|hy lạp/i },
    rome: { name: 'the Romans', banner: 'A6231F', uni: { ancient: ['9E2A22', '5A3E2A', '8C8C8C'] }, re: /\brom(e|an|ans)\b|legion|caesar|scipio|la mã/i },
    carthage: { name: 'Carthage', banner: '3A5E7A', uni: { ancient: ['3A5E7A', '4E3E2E', '9A8A60'] }, re: /carthag|hannibal|hasdrubal|punic/i },
    gaul: { name: 'the Gauls', banner: '4E6A30', uni: { ancient: ['5E7A3A', '6A4E34', '8A7A60'] }, re: /\bgaul|gallic|\bcelt|vercinget|brennus/i },
    germanic: { name: 'the Germanic tribes', banner: '5A4A30', uni: { ancient: ['6A5A40', '4A3E30', '7A7060'] }, re: /germanic|\bgoths?\b|visigoth|ostrogoth|vandal|arminius|cherusc|teutoburg/i },
    egypt: { name: 'Egypt', banner: 'B8963A', uni: { ancient: ['D8CFB8', '8A6E4A', 'B8963A'] }, re: /egypt|pharaoh|ramesses|ai cập/i },
    china: { name: 'the Chinese imperial army', banner: 'A6231F', uni: { ancient: ['6A2A22', '3A3430', '7A7A7A'] }, re: /\bhan dynasty|\bqin\b|\btang\b|\bsong dynasty|\bming\b|chinese|nhà (hán|tần|đường|tống|minh|thanh)|quân (hán|tống|minh)|trung quốc/i },
    mongol: { name: 'the Mongols', banner: '3A5A6A', uni: { ancient: ['3A5A6A', '5A4630', '6A6460'] }, re: /mongol|genghis|kublai|khan\b|\byuan\b|nguyên mông|mông cổ|quân nguyên/i },
    daiviet: { name: 'Đại Việt', banner: 'C8A030', uni: { ancient: ['5A3A2A', '3A3630', '6A6A60'] }, re: /đại việt|dai viet|trần hưng đạo|tran hung dao|bạch đằng|bach dang|lý thường kiệt|ly thuong kiet|lê lợi|le loi|lam sơn|quang trung|tây sơn|tay son|hai bà trưng|ngô quyền|ngo quyen/i },
    england: { name: 'the English', banner: 'B83A2E', uni: { ancient: ['B83A2E', '3A3A40', '8A8A8A'] }, re: /english|england|\bedward iii|henry v\b|agincourt|crécy|crecy|anh quốc/i },
    france: { name: 'the French', banner: '2E4A8A', uni: { ancient: ['2E4A8A', '4A4038', '8A8A8A'] }, re: /\bfrench\b|kingdom of france|joan of arc|jeanne d'arc|pháp/i },
    byzantium: { name: 'the Byzantines', banner: '6A2A5A', uni: { ancient: ['6A2A5A', '4A3E34', '9A8A60'] }, re: /byzant|constantinople|belisarius|eastern roman/i },
    arab: { name: 'the Arab armies', banner: '2F6A3A', uni: { ancient: ['E0D8C0', '6A5A44', '8A8A8A'] }, re: /\barabs?\b|caliph|umayyad|abbasid|saracen|rashidun|khalid ibn/i },
    ottoman: { name: 'the Ottomans', banner: 'A83A2E', uni: { ancient: ['A83A2E', '3E4A6A', '9A9A9A'] }, re: /ottoman|janissar|mehmed|suleiman/i },
    crusaders: { name: 'the Crusaders', banner: 'DCD6C8', uni: { ancient: ['DCD6C8', '5A4A3A', '8C8C8C'] }, re: /crusad|templar|hospitaller|richard the lionheart|godfrey/i },
    samurai: { name: 'the samurai clans', banner: '3A3A3A', uni: { ancient: ['3A3A3A', '5A4A3A', '6A5A50'] }, re: /samurai|shogun|daimyo|takeda|nobunaga|tokugawa|minamoto|taira/i },
    // không xác định được dân tộc / thế giới hư cấu: hai đạo quân màu tương phản
    host_a: { name: 'the first army', banner: '9E2A22', uni: { ancient: ['8E2F25', '5A4636', '9A8A60'], fiction: ['8E2F25', '5A4636', '9A8A60'] } },
    host_b: { name: 'the second army', banner: '2E4C8A', uni: { ancient: ['34507A', '4A4038', '8A8A8A'], fiction: ['34507A', '4A4038', '8A8A8A'] } }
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
  const infoOf = (era, id) => ({ id, name: NATIONS[id].name, ...(NATIONS[id].flag ? { flag: NATIONS[id].flag } : {}), banner: NATIONS[id].banner, uniform: NATIONS[id].uni[era] });
  // Thời cổ / trung đại: đoán hai dân tộc từ lời truyện. ctx.a / ctx.b là chữ về nhân vật phe a / b (tên, ghi chú), ctx.all là cả truyện.
  function guessPeoples(era, ctx = {}) {
    if (era !== 'ancient') return ['host_a', 'host_b'];
    const peoples = Object.entries(NATIONS).filter(([, v]) => v.re && v.uni[era]);
    const score = text => peoples.map(([id, v]) => { const t = String(text || ''), m = t.match(new RegExp(v.re.source, 'gi')); return { id, n: m ? m.length : 0, at: m ? t.search(v.re) : 1e9 }; }).filter(x => x.n).sort((p, q) => q.n - p.n || p.at - q.at);
    const A = score(ctx.a), B = score(ctx.b), all = score(ctx.all).sort((p, q) => p.at - q.at || q.n - p.n);
    let a = A[0]?.id || '', b = (B.find(x => x.id !== a) || {}).id || '';
    for (const x of all) { if (!a && x.id !== b) a = x.id; else if (!b && x.id !== a) b = x.id; }
    if (!a) a = b === 'host_a' ? 'host_b' : 'host_a';
    if (!b) b = a === 'host_b' ? 'host_a' : 'host_b';
    return [a, b];
  }
  // Thông tin hai phe cho bộ vẽ. Trận nào cũng cần đủ hai phe (Live3D không vẽ trận thiếu phe):
  // Thế chiến 2 / Việt Nam: ids hỏng / thiếu thì chọn lại ổn định theo hạt giống; cổ / trung đại: lấy mã truyện ghi, không có thì đoán từ lời truyện; hư cấu: hai đạo quân màu tương phản.
  function sidesOf(era, ids, seed = 0, ctx = {}) {
    let s = validSides(era, ids);
    if (PAIRS[era]) {
      if (!s.length) { let x = (Number(seed) >>> 0) || 1; s = pickSides(era, () => (x = (Math.imul(x, 1664525) + 1013904223) >>> 0) / 4294967296); }
    } else if (era === 'ancient' || era === 'fiction') {
      if (!s.length) s = guessPeoples(era, ctx);
    } else return [];
    return s.map(id => infoOf(era, id));
  }
  const nameOf = ids => ids.map(id => NATIONS[id].name);

  return { NATIONS, PAIRS, FLAG_IDS, validSides, pickSides, sidesOf, guessPeoples, nameOf };
});
