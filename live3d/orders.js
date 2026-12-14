// Đọc lời kể (captions có mốc giờ) -> danh sách MỆNH LỆNH cho trận đánh: nói đến đâu, hình đến đó.
// Hỗ trợ tiếng Việt (bỏ dấu) và tiếng Anh. Không đụng tới Muse: chỉ dùng scene.captions + tl.sides mà Muse đã gửi.
const strip = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase();

// loại mệnh lệnh: [tên, regex trên chữ đã bỏ dấu, kiểu: 'state' (trạng thái kéo dài) | 'burst' (một đợt)]
const RULES = [
  ['retreat', /rut lui|rut quan|rut chay|tao chay|bo chay|chay tan|tan ra|lui ve|thoai lui|vo tran|retreat|withdr[ae]w|fall(?:ing|s)? back|fled|flee|pull(?:ed|ing)? back|\brout/, 'state'],
  ['charge', /xung phong|xong len|lao (len|vao|toi)|dot kich|dot pha|tung lau|luoi le|bayonet|\bcharge|stormed|storm the|rushed|surged/, 'state'],
  ['advance', /tien (len|cong|vao|ve|sat|chiem|ve phia|dan)|tan cong|ap sat|ap dao|vuot (qua|song|cau|rao)|danh chiem|tien quan|advance|attack|assault|push(?:ed|ing)? (?:forward|on|ahead)|press(?:ed|ing) (?:forward|on)|moved? (?:forward|in)|offensive|closing in|closed in/, 'state'],
  ['march', /hanh quan|di chuyen|keo quan|dieu quan|marched|march(?:ing)?\b|column|convoy|doan quan|doan xe/, 'state'],
  ['hold', /co thu|phong thu|giu vung|giu chat|chong tra|bam tru|dung vung|cam cu|dao hao|giu tuyen|hold(?:ing)? (?:the|their|his|its)|held (?:the|their|firm|out)|defen[cd]|stand(?:ing)? (?:firm|ground)|dug in|dig in|entrench|made a stand/, 'state'],
  ['cover', /nup (sau|vao|xuong|sat)|nam (xuong|sap|rap|im|bat)|ap (sat )?mat dat|\btruon(?![a-z])|\bbo (toi|len|qua|sat|vao|duoi|ve phia)|bo trong|luon (qua|lach)|nap sau|ha thap|cui (xuong|nguoi)|take cover|took cover|crawl|creep|crept|crouch|prone|hit the (dirt|ground)|dived? for cover|belly|duck(?:ed)?\b|hunker/, 'state'],
  ['quiet', /im lang|yen tinh|ngung (ban|chien|sung)|tam ngung|tam dung|chet lang|lang le|tinh lang|cho doi|lang im|silence|silent|quiet|calm|lull|pause|hush|ceasefire|truce|waited|waiting|stillness/, 'state'],
  ['fire', /no sung|nhat sung|giao tranh|xa sung|noi lua|loat dan|mua dan|dan (bay|ban|ria)|ban (nhau|tra|xoi xa|tung loat|dap|duoi|loat)|\bban\b|tieng sung|sung may|duoi lua|bao dan|gunfire|firefight|shoot|shot\b|shots\b|volley|opened? fire|open fire|rifle|machine.?gun|rattl|hail of|exchange of fire|returned fire/, 'state'],
  ['grenade', /luu dan|bom xang|bo toc|bazooka|ba-zoka|\brpg|hand grenade|grenade|satchel|molotov|demolition charge/, 'burst'],
  ['artillery', /phao (kich|binh|dai|lon|noi|hang|loat|ban|no)|\bphao\b|bom dan|oanh tac|cu phao|loat phao|dan phao|artillery|shell(?:ing|ed|s)?\b|barrage|bombard|howitzer|mortar|cannon fire|big guns|rocket/, 'burst'],
  ['air', /may bay|khong quan|khong kich|nem bom|phi cong|phi co|tiem kich|truc thang|oanh tac|bom roi|mua bom|bomber|bombing|bombs?\b|air ?raid|air ?strike|air attack|aircraft|airplane|\bplane|fighter|strafe|strafing|dive.?bomb|helicopter|gunship|overhead|sortie|squadron/, 'burst'],
  ['tank', /xe tang|thiet giap|xe boc thep|\btank|armou?r|panzer|sherman|t-?34|cat tang|dan xe/, 'burst'],
  ['naval', /hai quan|chien ham|tau chien|tau (khu truc|ngam|tuan|chien|do bo)|phao han|ham doi|ngoai khoi|tren bien|ngoai bien|destroyer|warship|battleship|navy|naval|fleet|broadside|gunboat|cruiser|offshore|\bsea\b|ocean|\bship/, 'burst'],
  ['landing', /do bo|bai bien|len bo|bo bien|landing|beach|disembark|amphib|ramp|lcvp/, 'burst'],
  ['fall', /hy sinh|nga (xuong|guc|nhao)|guc (nga|xuong)|trung dan|bi thuong|thuong vong|tu tran|can quet|ha guc|bi ha|bi tieu diet|bi diet|ton that|mat mat|thiet hai|nhieu nguoi chet|casualt|fell\b|fall(?:ing)? (?:to|dead)|drop(?:ped)? (?:dead|to the)|\bkilled|\bdied|\bdie\b|\bdead\b|wounded|cut down|losses|slain/, 'burst'],
  ['command', /chi huy|ra lenh|hieu lenh|tieng con|tieng ken|ky hieu|vay tay|chi tay|chi vao|ra hieu|command(?:er|ed|s)?\b|order(?:ed|s)?\b|signal|officer|whistle|bugle|captain|sergeant|lieutenant|colonel|general/, 'burst'],
];

// tên quốc gia thường gặp theo id phe của Muse
const NATION = {
  us: ['my', 'hoa ky', 'american', 'americans', 'us army', 'united states', 'linh my', 'quan my'],
  de: ['duc', 'german', 'germans', 'wehrmacht', 'nazi', 'quan duc', 'phat xit duc', 'phat xit'],
  su: ['lien xo', 'xo viet', 'soviet', 'soviets', 'nuoc nga', 'quan nga', 'linh nga', 'russian', 'russians', 'red army', 'hong quan'],
  jp: ['nhat ban', 'japanese', 'japan', 'quan nhat', 'linh nhat', 'nguoi nhat'],
  gb: ['quan anh', 'nguoi anh', 'british', 'britain', 'anh quoc', 'english'],
  fr: ['nuoc phap', 'nguoi phap', 'french', 'france', 'quan phap', 'linh phap'],
  vn: ['viet nam', 'vietnam', 'vietnamese', 'viet cong', 'giai phong', 'bo doi', 'quan ta', 'nhan dan', 'du kich', 'viet minh', 'quan viet'],
  sv: ['quan nguy', 'linh nguy', 'nguy quyen', 'vnch', 'south vietnam', 'quan luc', 'quan luc vnch', 'chinh quyen sai gon'],
  cn: ['trung quoc', 'chinese', 'china', 'quan trung'],
  kr: ['han quoc', 'korean', 'korea'],
  pl: ['ba lan', 'polish', 'poland'],
  it: ['italian', 'italy', 'quan y'],
};
const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

function sideRegexes(sides) {
  return (sides || []).slice(0, 2).map(sd => {
    const names = new Set((NATION[sd.id] || []).map(s => s));
    if (sd.name) names.add(esc(strip(sd.name)));
    const parts = [...names].filter(Boolean);
    return parts.length ? new RegExp('(?:^|[^a-z])(?:' + parts.join('|') + ')(?![a-z])') : null; });
}

// caps: [{t0,t1,text}] theo giờ tuyệt đối của timeline; sc0 = giờ bắt đầu cảnh; trả về list đã sắp theo thời gian (giây trong cảnh)
export function parseOrders(caps, sc0, sides) {
  const rx = sideRegexes(sides), list = []; let lastSide = -1;
  (caps || []).forEach(c => {
    const full = strip(c.text), T0 = +c.t0 - sc0, T1 = +c.t1 - sc0, L = Math.max(1, full.length);
    // tách thành mệnh đề: mỗi mệnh đề có phe + hành động riêng, mốc giờ chia theo vị trí chữ trong câu
    const parts = []; const sp = /[,;:\u2014\u2013]|\.\s|\sva\s|\sand\s|\sroi\s|\sthi\s|\snhung\s|\sbut\s|\sthen\s|\swhile\s|\sconfident\s/g; let from = 0, m;
    while ((m = sp.exec(full))) { parts.push([from, m.index]); from = m.index + m[0].length; } parts.push([from, full.length]);
    /* câu phủ định / chỉ nhắc tới («không ai nói về xe tăng», «nobody spoke about the tanks») không phải lệnh: không cho xe tăng hiện ra */
    const neg = /\b(nobody|no one|never|not|without|didn't|did not)\b|\b(spoke|talked|thought|dreamed|remembered) (of|about)\b|khong ai|chang ai|khong co|chua he|nho ve|noi ve|ke ve/.test(full);
    for (const [i0, i1] of parts) { const txt = full.slice(i0, i1); if (txt.trim().length < 2) continue;
      const t = Math.max(0, T0 + (T1 - T0) * i0 / L), t1 = Math.max(t + .6, T0 + (T1 - T0) * i1 / L);
      const hit = rx.map((r, i) => r && r.test(txt) ? i : -1).filter(i => i >= 0);
      const side = hit.length === 1 ? hit[0] : hit.length > 1 ? -1 : lastSide; if (hit.length) lastSide = side;
      for (const [kind, re, type] of RULES) if (re.test(txt)) { if (neg && /^(tank|air|naval|landing|artillery)$/.test(kind)) continue; let sd = side;
        // "dội xuống quân Đức", "ném bom vào Đức": nước được nhắc là MỤC TIÊU, bên bắn là phe còn lại
        if (sd >= 0 && hit.length === 1 && ['artillery', 'air', 'naval', 'grenade'].includes(kind)) { const m = rx[sd].exec(txt); if (m) { const pre = txt.slice(Math.max(0, m.index - 22), m.index + 1); if (/(xuong|vao|len|tren|truoc|against|onto|upon|\bon|\bat|toward|towards)\s*(?:[a-z]+\s+){0,2}$/.test(pre)) sd = 1 - sd; } }
        list.push({ t, t1, kind, type, side: sd, text: txt.trim() }); } }
    if (/[.!?]\s*$/.test(c.text || '')) lastSide = -1; });
  list.sort((a, b) => a.t - b.t);
  return list;
}

// mô tả ngắn gọn cho gỡ lỗi
export const describeOrders = l => l.map(o => `${o.t.toFixed(1)}s ${o.kind}${o.side >= 0 ? '[' + o.side + ']' : ''}`).join(', ');
