/* Tab «Bản đồ lịch sử»: bộ vẽ video bản đồ lên canvas 2D (1920×1080), phong cách riêng «Atlas sống» (bản đồ cổ sống dậy).
   Dùng chung cho khung xem thử trong app và cửa sổ ẩn dựng video; không phụ thuộc Electron.
   Nhận diện: nền giấy da có thớ, biển xanh mực với đường nước kẻ như bản khắc, lãnh thổ lan ra như MỰC LOANG rồi cắm cờ gợn sóng,
   viền vàng dập nổi, năm hiện bằng đồng hồ số cơ học, lời đọc hiện thành thẻ ghi chép sáng từng từ theo giọng, địa cầu nhỏ chỉ vùng đang xem. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('./maphist-plan.js'), require('./maphist-geo.js'), require('./maphist-cartoon.js'), require('./maphist-scenes.js'), require('./maphist-docu.js'), { trade:require('./maphist-trade-art.js'), borders:require('./maphist-borders-art.js'), city:require('./maphist-city-art.js') });
  else root.maphistDraw = factory(root.maphistPlan, root.maphistGeo, root.maphistCartoon, root.maphistScenes, root.maphistDocu, {trade:root.maphistTradeArt,borders:root.maphistBordersArt,city:root.maphistCityArt});
})(typeof window !== 'undefined' ? window : globalThis, function (Plan, Geo, Cart, Scenes, Docu, details) {
  'use strict';
  const { W, H, CY } = Plan;
  const TAU = Math.PI * 2, DEG = Math.PI / 180;
  const clamp = Plan.clamp, lerp = Plan.lerp, easeInOut = Plan.easeInOut;
  const easeOut = t => 1 - Math.pow(1 - clamp(t, 0, 1), 3);
  const easeBack = t => { t = clamp(t, 0, 1); const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); };
  // A screen-space visual comparison, not a claim about force strength,
  // actual deployment, direction of travel, or the location of a unit.
  function conflictDisplay(st, width, height) {
    if(!st?.era)return null;
    const wait=!!st.prev&&st.local<(st.era.historyAt||0);
    const era=wait?st.prev:st.era;
    const visible=(era.realms||[]).filter(r=>r?.units?.length&&r.name);
    const sides=Array.isArray(era.opponents)?era.opponents.map(name=>visible.find(r=>r.name===name)).filter(Boolean).slice(0,2):visible.slice(0,2);
    if(sides.length<2||sides[0].name===sides[1].name)return null;
    const tall=height>width, center=width*(tall?.50:.43), y=height*(tall?.64:.57);
    const scale=clamp(width/(tall?1150:1700),.40,1.28);
    const age=wait?2:Math.max(0,st.local-(era.historyAt||0)), p=easeInOut(clamp(age/1.55,0,1));
    const gap=width*(tall?.18:.119), move=width*.042*(1-p);
    return { year:era.year, center, y, scale, p, sides:sides.map((r,i)=>{
      const dir=i?-1:1;
      return {name:r.name, look:r.people||era.historyLook||{}, banner:r.banner, color:r.color, dir, x:center-dir*(gap+move)};
    }) };
  }
  const merY = lat => Math.log(Math.tan(Math.PI / 4 + clamp(lat, -82, 82) * Math.PI / 360));
  // Fit the drawn itinerary, not the enclosing countries. Tiny or perfectly
  // horizontal/vertical routes still fill the available dimension.
  function atlasRouteFit(points, width, height, cy, { portrait=false, heading=false } = {}) {
    if (!Array.isArray(points) || points.length < 2 || points.some((p,i)=>!Array.isArray(p)||!p.every(Number.isFinite)||p.length<2 || (i&&Math.abs(p[0]-points[i-1][0])>=180))) return null;
    const lons=points.map(p=>p[0]), ys=points.map(p=>merY(p[1]));
    const lo=Math.min(...lons),hi=Math.max(...lons),y0=Math.min(...ys),y1=Math.max(...ys);
    if (hi-lo>=180 || (!(hi-lo>1e-6) && !(y1-y0>1e-8))) return null;
    const left=width*.10, right=width*(portrait?.67:.90);
    const top=height*.255, bottom=height*(heading?.675:.855);
    const span=clamp(Math.max((hi-lo)*width/(right-left),(y1-y0)/DEG*width/(bottom-top)),.025,335);
    const scale=width/span/DEG, x=(left+right)/2, y=(top+bottom)/2;
    const lon=(hi+lo)/2+(width*.5-x)/scale/DEG;
    const lat=(2*Math.atan(Math.exp((y0+y1)*.5+(y-cy)/scale))-Math.PI/2)/DEG;
    return {span,lon,lat,left,right,top,bottom};
  }

  // A change on the cover is a comparison between snapshots, not a route.
  function thumbnailGrowth(eras) {
    const out=[];
    for(let i=1;i<eras.length;i++){
      const before=eras[i-1], after=eras[i];
      if(!(after.year>before.year))continue;
      for(const realm of after.realms||[]){
        if(!realm.name)continue;
        const old=(before.realms||[]).find(x=>x.name===realm.name);
        const earlier=new Set((old?.units||[]).filter(k=>!String(k).startsWith('B:')));
        const later=new Set((realm.units||[]).filter(k=>!String(k).startsWith('B:')));
        if(!earlier.size || later.size<=earlier.size)continue;
        const held=[...earlier].filter(k=>later.has(k)).length;
        if(held<earlier.size*.75)continue;
        const added=[...later].filter(k=>!earlier.has(k));
        if(added.length>=2)out.push({i,realm,added});
      }
    }
    return out.sort((a,b)=>b.added.length-a.added.length||a.i-b.i);
  }

  // Keep annotations wholly on the map side, even when the portrait moves.
  function campaignMapBounds(width, height, { portrait = false, portraitLeft = false, guards = false, expansion = false } = {}) {
    const left = width * (guards ? .035 : .034);
    const right = width * (portrait ? (guards ? (expansion ? .59 : .53) : .644) : (guards ? .93 : .952));
    return { left: portrait && portraitLeft ? width - right : left,
      right: portrait && portraitLeft ? width - left : right,
      top: height * .055, bottom: height * (guards ? .60 : .685) };
  }

  function growthPointers(anchors, {left,right,top,bottom}, height) {
    const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
    const minGap=height*.174, minLength=height*.262;
    const targets=anchors.filter(a=>a.p[0]>=left+46&&a.p[0]<=right-46&&a.p[1]>=top+46&&a.p[1]<=bottom-46);
    if(targets.length<2)return [];
    const kept=[];
    for(const a of targets)if(kept.length<3&&kept.every(b=>distance(a.p,b.p)>=minGap))kept.push(a);
    if(kept.length<2)return [];
    const w=right-left,h=bottom-top;
    const tails=[[.04,.25],[.04,.84],[.28,.07],[.63,.06],[.96,.18],[.96,.82],[.45,.94]]
      .map(([x,y])=>[left+x*w,top+y*h]);
    const orient=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
    const cross=(a,b)=>orient(a.a,a.p,b.a)*orient(a.a,a.p,b.p)<0&&orient(b.a,b.p,a.a)*orient(b.a,b.p,a.p)<0;
    const lineGap=(p,a,b)=>{
      const vx=b[0]-a[0],vy=b[1]-a[1],f=clamp(((p[0]-a[0])*vx+(p[1]-a[1])*vy)/(vx*vx+vy*vy||1),0,1);
      return distance(p,[a[0]+vx*f,a[1]+vy*f]);
    };
    let best=null,bestCost=Infinity;
    const place=(j, plan, cost)=>{
      if(j>=kept.length){if(cost<bestCost){best=plan;bestCost=cost;}return;}
      for(const [n,start] of tails.entries()){
        const p=kept[j].p,len=distance(start,p);
        if(len<minLength||plan.some(z=>z.n===n||distance(z.a,start)<height*.12))continue;
        if(kept.some((z,k)=>k!==j&&lineGap(z.p,start,p)<height*.088))continue;
        const next={...kept[j],a:start,n,len};
        if(plan.some(z=>cross(next,z)))continue;
        const lengths=plan.reduce((sum,z)=>sum+Math.abs(z.len-len),0);
        place(j+1,[...plan,next],cost+Math.abs(len-height*.35)+.10*lengths);
      }
    };
    place(0,[],0);
    if(!best&&kept.length===3)return growthPointers(kept.slice(0,2),{left,right,top,bottom},height);
    return best||[];
  }

  const SERIF = '"MapLora", "Lora", Georgia, "DejaVu Serif", serif';
  const INK = '#2a1c10', PAPER = '#f1e6c8', GOLD = '#e6c36a', GOLD_DEEP = '#a47a2c', NAVY = '#10324c';
  const GROW = Plan.TIMING.grow, GROW_DELAY = Plan.TIMING.growDelay;          // thời gian mực loang ra và độ trễ sau khi sang giai đoạn mới
  const FINE_SPAN = 48;                       // zoom gần hơn mức này thì dùng ranh giới tỉnh (độ phân giải cao) thay cho ranh giới nước

  // Màu cờ → màu pigment tô lãnh thổ: chọn màu có sắc (không trắng / đen), pha chút nâu đất cho hợp tông giấy cổ.
  const hexRgb = h => { const m = /^#([0-9a-f]{6})$/i.exec(h || ''); const n = m ? parseInt(m[1], 16) : 0xb5412f; return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
  const rgbHex = a => '#' + a.map(v => clamp(Math.round(v), 0, 255).toString(16).padStart(2, '0')).join('');
  function pigment(realm) {
    const list = (realm.colors && realm.colors.length ? realm.colors : [realm.color]).map(hexRgb);
    let best = list[0], score = -1;
    for (const c of list) {
      const mx = Math.max(...c), mn = Math.min(...c), sat = mx ? (mx - mn) / mx : 0, lum = (.3 * c[0] + .59 * c[1] + .11 * c[2]) / 255;
      const s = sat * .8 + (1 - Math.abs(lum - .42)) * .5;
      if (s > score) { score = s; best = c; }
    }
    const earth = [138, 98, 58];
    let out = best.map((v, i) => lerp(v, earth[i], .2));
    const lum = (.3 * out[0] + .59 * out[1] + .11 * out[2]) / 255;
    if (lum > .62) out = out.map(v => v * .72);
    if (lum < .16) out = out.map(v => v * .5 + 40);
    return rgbHex(out);
  }
  const shade = (hex, k) => rgbHex(hexRgb(hex).map(v => k < 0 ? v * (1 + k) : v + (255 - v) * k));

  // Chia tiêu đề thành 1–3 dòng cân đối (ưu tiên ngắt sau : – — ,) rồi chọn cỡ chữ lớn nhất cho vừa maxW; dòng ít hơn được ưu tiên nếu chữ còn đủ to.
  // Đóng hình nhị phân bằng ô vuông bán kính r (nở rồi co, dùng ảnh tích phân nên O(n)): lấp các khe hẹp hơn 2r giữa các điểm sáng.
  function closeMask(mask, w, h, r) {
    const W1 = w + 1, S = new Int32Array(W1 * (h + 1)), count = (x0, y0, x1, y1) => S[(y1 + 1) * W1 + x1 + 1] - S[y0 * W1 + x1 + 1] - S[(y1 + 1) * W1 + x0] + S[y0 * W1 + x0];
    const integral = m => { for (let y = 0; y < h; y++) { let row = 0; for (let x = 0; x < w; x++) { row += m[y * w + x]; S[(y + 1) * W1 + x + 1] = S[y * W1 + x + 1] + row; } } };
    const dil = new Uint8Array(w * h), out = new Uint8Array(w * h);
    integral(mask);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) dil[y * w + x] = count(Math.max(0, x - r), Math.max(0, y - r), Math.min(w - 1, x + r), Math.min(h - 1, y + r)) > 0 ? 1 : 0;
    integral(dil);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const x0 = Math.max(0, x - r), y0 = Math.max(0, y - r), x1 = Math.min(w - 1, x + r), y1 = Math.min(h - 1, y + r);
      out[y * w + x] = count(x0, y0, x1, y1) === (x1 - x0 + 1) * (y1 - y0 + 1) ? 1 : 0;
    }
    return out;
  }
  // Tách nền chân dung (Muse được dặn vẽ trên nền đen): chỉ bỏ vùng tối NỐI LIỀN với mép trên/trái của ảnh (rồi mép phải/dưới nếu ảnh không bị cắt ở đó).
  // Điểm tối nằm TRONG nhân vật (tóc, râu, hốc mắt, bóng áo) vẫn đục; sát mép nhân vật chuyển trong suốt mềm vài điểm ảnh để không để quầng đen. Trả về false nếu nền không tối (giữ nguyên ảnh).
  // Chống «lủng»: tượng đá / áo tối có bóng đổ đen mịn nối sang vùng tối ngoài rìa; nền chỉ được lan qua kẽ giữa các điểm SÁNG khi kẽ rộng hơn 2r (r ≈ 7% cạnh ngắn). Hốc tối chỉ nối với ngoài bằng kẽ hẹp thì giữ đục.
  function cutBackground(d, w, h, edges) {
    const n = w * h; if (!(n > 0)) return false;
    const v = new Uint8Array(n); for (let i = 0, j = 0; i < n; i++, j += 4) v[i] = Math.max(d[j], d[j + 1], d[j + 2]);
    const e = edges || {}, seeds = [];
    if (e.top !== false) for (let x = 0; x < w; x++) seeds.push(x);
    if (e.left !== false) for (let y = 0; y < h; y++) seeds.push(y * w);
    if (e.right) for (let y = 0; y < h; y++) seeds.push(y * w + w - 1);
    if (e.bottom) for (let x = 0; x < w; x++) seeds.push((h - 1) * w + x);
    if (!seeds.length) return false;
    const lv = seeds.map(i => v[i]).sort((a, b) => a - b), p85 = lv[Math.floor(lv.length * .85)];
    if (p85 > 56) return false;   // nền không tối: không đoán
    const T = clamp(p85 + 16, 26, 64), T2 = clamp(T + 40, 70, 96), STEP = 6, bg = new Uint8Array(n), q = new Int32Array(n);
    // nền lan theo hai luật: điểm rất tối (< T) luôn nhận; điểm sáng hơn (< T2) chỉ nhận khi sáng dần ĐỀU từ điểm kề (quầng sáng mờ sau đầu), gặp mép nhân vật (sáng vọt) thì dừng.
    const ok = (j, i) => v[j] < T || (v[j] < T2 && v[j] <= v[i] + STEP);
    let qh = 0, qt = 0;
    for (const i of seeds) if (v[i] < T && !bg[i]) { bg[i] = 1; q[qt++] = i; }
    while (qh < qt) {
      const i = q[qh++], x = i % w;
      if (x > 0 && !bg[i - 1] && ok(i - 1, i)) { bg[i - 1] = 1; q[qt++] = i - 1; }
      if (x < w - 1 && !bg[i + 1] && ok(i + 1, i)) { bg[i + 1] = 1; q[qt++] = i + 1; }
      if (i >= w && !bg[i - w] && ok(i - w, i)) { bg[i - w] = 1; q[qt++] = i - w; }
      if (i < n - w && !bg[i + w] && ok(i + w, i)) { bg[i + w] = 1; q[qt++] = i + w; }
    }
    // Chống lủng: «nền thô» ở trên có thể chui qua bóng đen mịn vào hốc tối bên trong nhân vật. Bịt các kẽ hẹp giữa điểm sáng, cho nền lan lại từ mép nhưng KHÔNG qua chỗ đã bịt,
    // rồi nới thêm r+2 điểm ảnh để lấy lại các vịnh hẹp ở mép nhân vật. Hốc tối nằm sau kẽ hẹp thì không còn là nền.
    const bgRaw = bg.slice(), r = clamp(Math.round(.07 * Math.min(w, h)), 4, 64), B = T2, bright = new Uint8Array(n);
    let nb = 0; for (let i = 0; i < n; i++) if (v[i] >= B) { bright[i] = 1; nb++; }
    if (nb > 0) {
      const seal = closeMask(bright, w, h, r);
      bg.fill(0); qh = 0; qt = 0;
      for (const i of seeds) if (bgRaw[i] && !seal[i] && !bg[i]) { bg[i] = 1; q[qt++] = i; }
      while (qh < qt) {
        const i = q[qh++], x = i % w;
        if (x > 0 && !bg[i - 1] && bgRaw[i - 1] && !seal[i - 1]) { bg[i - 1] = 1; q[qt++] = i - 1; }
        if (x < w - 1 && !bg[i + 1] && bgRaw[i + 1] && !seal[i + 1]) { bg[i + 1] = 1; q[qt++] = i + 1; }
        if (i >= w && !bg[i - w] && bgRaw[i - w] && !seal[i - w]) { bg[i - w] = 1; q[qt++] = i - w; }
        if (i < n - w && !bg[i + w] && bgRaw[i + w] && !seal[i + w]) { bg[i + w] = 1; q[qt++] = i + w; }
      }
      const dist = new Uint8Array(n), reach = r + 2, edge = [];
      for (let i = 0; i < qt; i++) { const k = q[i], x = k % w; if ((x > 0 && bgRaw[k - 1] && !bg[k - 1]) || (x < w - 1 && bgRaw[k + 1] && !bg[k + 1]) || (k >= w && bgRaw[k - w] && !bg[k - w]) || (k < n - w && bgRaw[k + w] && !bg[k + w])) edge.push(k); }
      qh = 0; qt = 0; for (const k of edge) q[qt++] = k;
      while (qh < qt) {
        const i = q[qh++], x = i % w, dn = dist[i]; if (dn >= reach) continue;
        if (x > 0 && !bg[i - 1] && bgRaw[i - 1]) { bg[i - 1] = 1; dist[i - 1] = dn + 1; q[qt++] = i - 1; }
        if (x < w - 1 && !bg[i + 1] && bgRaw[i + 1]) { bg[i + 1] = 1; dist[i + 1] = dn + 1; q[qt++] = i + 1; }
        if (i >= w && !bg[i - w] && bgRaw[i - w]) { bg[i - w] = 1; dist[i - w] = dn + 1; q[qt++] = i - w; }
        if (i < n - w && !bg[i + w] && bgRaw[i + w]) { bg[i + w] = 1; dist[i + w] = dn + 1; q[qt++] = i + w; }
      }
    }
    const band = new Uint8Array(n), ref = new Uint8Array(n);   // band 1..4 = cách nền 1..4 điểm ảnh; ref = độ sáng nền gần nhất
    for (let k = 1; k <= 4; k++) for (let i = 0; i < n; i++) {
      if (bg[i] || band[i]) continue;
      const x = i % w, near = j => bg[j] || (band[j] && band[j] < k);
      const j = x > 0 && near(i - 1) ? i - 1 : x < w - 1 && near(i + 1) ? i + 1 : i >= w && near(i - w) ? i - w : i < n - w && near(i + w) ? i + w : -1;
      if (j >= 0) { band[i] = k; ref[i] = bg[j] ? v[j] : ref[j]; }
    }
    const al = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      if (bg[i]) continue;
      if (!band[i]) { al[i] = 1; continue; }
      const u = clamp((v[i] - ref[i] - 8) / 72, 0, 1), r = u * u * (3 - 2 * u);
      al[i] = r + (1 - r) * (band[i] - 1) / 4;
    }
    for (let i = 0, j = 3; i < n; i++, j += 4) {
      let a = al[i];
      if (band[i]) {   // làm mềm mép bằng trung bình 3×3
        const x = i % w, y = (i - x) / w; let s = 0, c = 0;
        for (let yy = Math.max(0, y - 1); yy <= Math.min(h - 1, y + 1); yy++) for (let xx = Math.max(0, x - 1); xx <= Math.min(w - 1, x + 1); xx++) { s += al[yy * w + xx]; c++; }
        a = s / c;
      }
      d[j] = Math.round(d[j] * a);
    }
    return true;
  }
  function titleLayout(c, title, maxW) {
    const words = String(title || '').trim().split(/\s+/).filter(Boolean), W100 = s => { c.font = `700 100px ${SERIF}`; return c.measureText(s).width; };
    if (!words.length) return { lines: [''], size: 128 };
    const cuts = n => { const out = []; const go = (from, left, acc) => { if (left === 1) { out.push([...acc, words.slice(from).join(' ')]); return; } for (let i = from + 1; i <= words.length - left + 1; i++) go(i, left - 1, [...acc, words.slice(from, i).join(' ')]); }; go(0, n, []); return out; };
    let best = null;
    for (let n = 1; n <= Math.min(3, words.length); n++) {
      let pick = null;
      for (const lines of cuts(n)) {
        const widest = Math.max(...lines.map(W100)), nice = lines.slice(0, -1).every(l => /[:–—,]$/.test(l));
        const cost = widest * (n > 1 && nice ? .9 : 1);
        if (!pick || cost < pick.cost) pick = { lines, cost, widest };
      }
      const size = Math.min(128, Math.floor(maxW * 100 / pick.widest));
      if (!best || (best.size < 92 && size > best.size)) best = { lines: pick.lines, size };
      if (best.size >= 92) break;
    }
    return { lines: best.lines, size: Math.max(40, best.size) };
  }
  // Ngắt chữ thành tối đa maxLines dòng vừa maxW, thu nhỏ từ size0 xuống min (dùng cho tiêu đề khung dọc, nơi một dòng không đủ rộng).
  function fitLines(c, text, maxW, fontOf, size0, min, maxLines) {
    const words = String(text || '').split(/\s+/).filter(Boolean);
    for (let size = size0; size >= min; size -= 6) {
      c.font = fontOf(size);
      const lines = []; let cur = '';
      for (const w of words) { const t = cur ? cur + ' ' + w : w; if (cur && c.measureText(t).width > maxW) { lines.push(cur); cur = w; } else cur = t; }
      if (cur) lines.push(cur);
      if (lines.length <= maxLines && lines.every(l => c.measureText(l).width <= maxW)) return { lines, size };
    }
    c.font = fontOf(min);
    return { lines: [String(text || '')], size: min };
  }
  function create({ canvas, geo, makeCanvas, W: width = W, H: height = H, CY: cyIn }) {
    const CY = cyIn || (width < height ? Plan.layoutOf('9:16').CY : Plan.CY);   // điểm neo camera: khung dọc đặt thấp hơn (đồng hồ năm + địa cầu ở trên, thẻ lời đọc ở dưới)
    const tall = height > width;   // khung dọc 9:16 (Shorts, TikTok, Reels): chữ xuống dòng theo bề ngang hẹp, thẻ chữ nâng lên khỏi vùng nút của ứng dụng
    const ctx = canvas.getContext('2d');
    const mkSize = (w, h) => makeCanvas ? makeCanvas(w, h) : (typeof OffscreenCanvas !== 'undefined' ? new OffscreenCanvas(w, h) : Object.assign(document.createElement('canvas'), { width: w, height: h }));
    const sceneCv = mkSize(width, height), sc = sceneCv.getContext('2d'), landCv = mkSize(width, height), lowCv = mkSize(width >> 1, height >> 1), lowc = lowCv.getContext('2d');
    const oceanCv = mkSize(width, height), oc = oceanCv.getContext('2d');
    let tl = null, curT = 0, minD = 1, oceanReady = false;
    const cache = { key: '', paths: new Map(), landAll: null, landKey: '', moving: null };
    const stats = { frames: 0, ms: 0 };
    const docuOn = () => Boolean(tl && tl.theme === 'docu' && Docu);   // kiểu «tài liệu tối» (maphist-docu.js)
    const toon = () => Boolean(tl && tl.theme === 'cartoon');   // kiểu «hoạt hình sáng» (maphist-cartoon.js); các kiểu khác dùng «Atlas sống»
    let profile = null, lapAt = 0;   // profile: đối tượng để ghi thời gian từng công đoạn (chỉ dùng khi đo tốc độ)
    const lap = (name, c) => { if (!profile) return; c.getImageData(0, 0, 1, 1); const n = performance.now(); profile[name] = (profile[name] || 0) + n - lapAt; lapAt = n; };

    // ---------- Thớ giấy + nét gạch chéo (tạo một lần) ----------
    const grain = (() => {
      const c = mkSize(256, 256), g = c.getContext('2d'), img = g.createImageData(256, 256);
      let seed = 12345; const rnd = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296;
      for (let i = 0; i < img.data.length; i += 4) { const v = 118 + rnd() * 120; img.data[i] = img.data[i + 1] = img.data[i + 2] = v; img.data[i + 3] = 255; }
      g.putImageData(img, 0, 0);
      return ctx.createPattern(c, 'repeat');
    })();
    const hatch = (() => {
      const c = mkSize(10, 10), g = c.getContext('2d');
      g.strokeStyle = 'rgba(30,14,4,.2)'; g.lineWidth = 1.6; g.beginPath(); g.moveTo(-2, 12); g.lineTo(12, -2); g.moveTo(-2, 2); g.lineTo(2, -2); g.moveTo(8, 12); g.lineTo(12, 8); g.stroke();
      return ctx.createPattern(c, 'repeat');
    })();

    // ---------- Phép chiếu ----------
    function projector(cam) {
      const S = width / (cam.span * DEG), mx = cam.lon * DEG, my = merY(cam.lat);
      return { S, mx, my, cam, P: (lo, la) => [width / 2 + (lo * DEG - mx) * S, CY - (merY(la) - my) * S] };
    }
    function ensureMerc(r) {
      if (r.mx) return;
      const n = r.pts.length / 2;
      r.mx = new Float32Array(n); r.my = new Float32Array(n);
      for (let i = 0; i < n; i++) { r.mx[i] = r.pts[2 * i] / 100 * DEG; r.my[i] = merY(r.pts[2 * i + 1] / 100); }
    }
    const visible = (bb, pr, pad = 90) => {
      const x0 = width / 2 + (bb[0] * DEG - pr.mx) * pr.S, x1 = width / 2 + (bb[2] * DEG - pr.mx) * pr.S;
      const y0 = CY - (merY(bb[3]) - pr.my) * pr.S, y1 = CY - (merY(bb[1]) - pr.my) * pr.S;
      return x1 > -pad && x0 < width + pad && y1 > -pad && y0 < height + pad;
    };
    // Đường bờ được làm mượt: nối các điểm bằng cung bậc hai qua trung điểm nên không còn góc cạnh răng cưa.
    function addRing(path, r, pr) {
      if (!visible(r.bb, pr)) return;
      ensureMerc(r);
      const { mx, my } = r, n = mx.length, S = pr.S, ox = width / 2 - pr.mx * S, oy = CY + pr.my * S;
      let px = 1e9, py = 1e9, drawn = 0, lx = 0, ly = 0;
      for (let i = 0; i < n; i++) {
        const x = ox + mx[i] * S, y = oy - my[i] * S;
        if (i && i < n - 1 && Math.abs(x - px) + Math.abs(y - py) < minD) continue;
        if (drawn) path.quadraticCurveTo(lx, ly, (x + lx) / 2, (y + ly) / 2); else path.moveTo(x, y);
        lx = x; ly = y; px = x; py = y; drawn++;
      }
      if (drawn > 2) { path.lineTo(lx, ly); path.closePath(); }
    }
    // Hình của một đơn vị ở zoom hiện tại: nước dùng các tỉnh khi zoom gần (nét hơn), vùng tròn dựng từ tâm + bán kính.
    function ringsOf(unit, span) {
      if (unit.kind === 'country' && span <= FINE_SPAN && geo.provinceIndex.has(unit.a3)) {
        if (!unit._fine) unit._fine = geo.provinceIndex.get(unit.a3).flatMap(p => p.rings);
        return unit._fine;
      }
      return unit.rings;
    }
    const blobBox = blob => { const dLat = blob.km / 111, dLon = blob.km / (111 * Math.max(.2, Math.cos(blob.lat * DEG))); return [blob.lon - dLon, blob.lat - dLat, blob.lon + dLon, blob.lat + dLat]; };
    function unitPath(key, pr) {
      const hit = cache.paths.get(key);
      if (hit) return hit;
      const path = buildPath(key, pr);
      cache.paths.set(key, path);
      return path;
    }
    function buildPath(key, pr) {
      const path = new Path2D(), blob = Geo.parseBlob(key);
      if (blob) {
        const dLat = blob.km / 111, dLon = blob.km / (111 * Math.max(.2, Math.cos(blob.lat * DEG)));
        for (let i = 0; i < 64; i++) { const a = i / 64 * TAU, wob = 1 + .06 * Math.sin(a * 5 + blob.lon) + .04 * Math.sin(a * 9 + blob.lat), [x, y] = pr.P(blob.lon + Math.cos(a) * dLon * wob, blob.lat + Math.sin(a) * dLat * wob); i ? path.lineTo(x, y) : path.moveTo(x, y); }
        path.closePath();
      } else {
        const unit = geo.units.get(key);
        if (unit) for (const r of ringsOf(unit, pr.cam.span)) addRing(path, r, pr);
      }
      return path;
    }
    // Hộp bao của cả nhóm khóa. core = true: chỉ PHẦN CHÍNH (vòng lớn phủ 96% diện tích CẢ NHÓM, bỏ đảo xa nhỏ); vùng tròn (B:…) luôn tính nguyên.
    function boxOf(keys, pr, core = false) {
      let a = 1e9, b = 1e9, c = -1e9, d = -1e9;
      const add = box => {
        if (!box) return;
        const [x0, y0] = pr.P(box[0], box[3]), [x1, y1] = pr.P(box[2], box[1]);
        a = Math.min(a, x0, x1); c = Math.max(c, x0, x1); b = Math.min(b, y0, y1); d = Math.max(d, y0, y1);
      };
      const units = [];
      for (const key of keys) {
        const blob = Geo.parseBlob(key), unit = blob ? null : geo.units.get(key);
        if (blob) add(blobBox(blob)); else if (unit) { if (core) units.push(unit); else add(unit.bb); }
      }
      if (units.length) {
        const sig = units.map(u => u.key).join('|'), memo = (boxOf.memo = boxOf.memo || new Map());
        if (!memo.has(sig)) memo.set(sig, Geo.coreBoxOf(units));
        add(memo.get(sig));
      }
      return a > c ? null : { x: a, y: b, w: c - a, h: d - b, cx: (a + c) / 2, cy: (b + d) / 2 };
    }
    // Trọng tâm vòng lớn nhất của đơn vị (để cắm cờ).
    function centroidOf(key) {
      const blob = Geo.parseBlob(key);
      if (blob) return [blob.lon, blob.lat];
      const unit = geo.units.get(key);
      if (!unit) return null;
      if (unit._cent) return unit._cent;
      let best = unit.rings[0];
      for (const r of unit.rings) if (r.area > best.area) best = r;
      let a = 0, cx = 0, cy = 0; const p = best.pts, n = p.length / 2;
      for (let i = 0; i < n; i++) { const j = (i + 1) % n, x1 = p[2 * i], y1 = p[2 * i + 1], x2 = p[2 * j], y2 = p[2 * j + 1], f = x1 * y2 - x2 * y1; a += f; cx += (x1 + x2) * f; cy += (y1 + y2) * f; }
      unit._cent = Math.abs(a) < 1 ? [(best.bb[0] + best.bb[2]) / 2, (best.bb[1] + best.bb[3]) / 2] : [cx / (3 * a) / 100, cy / (3 * a) / 100];
      return unit._cent;
    }
    function bigUnit(keys) {
      let best = null, size = -1;
      for (const key of keys) {
        const blob = Geo.parseBlob(key);
        const s = blob ? blob.km * blob.km / 12321 : (geo.units.get(key)?.area || 0);
        if (s > size) { size = s; best = key; }
      }
      return best;
    }

    // ---------- Biển: xanh mực, đường sóng kẻ mảnh, ánh sao lấp lánh ----------
    function ocean(c, t) {
      if (!oceanReady) {
        const g = oc.createLinearGradient(0, 0, 0, height); g.addColorStop(0, '#0d2f49'); g.addColorStop(.5, '#14506c'); g.addColorStop(1, '#0e3b55');
        oc.fillStyle = g; oc.fillRect(0, 0, width, height);
        const r = oc.createRadialGradient(width / 2, height * .5, 60, width / 2, height * .5, width * .65); r.addColorStop(0, 'rgba(120,200,205,.2)'); r.addColorStop(1, 'rgba(0,20,40,0)');
        oc.fillStyle = r; oc.fillRect(0, 0, width, height);
        oc.save(); oc.globalAlpha = .025; oc.fillStyle = grain; oc.fillRect(0, 0, width, height); oc.restore();
        oceanReady = true;
      }
      c.drawImage(oceanCv, 0, 0);
      c.save(); c.strokeStyle = 'rgba(175,220,225,.075)'; c.lineWidth = 1.6;
      const drift = t * 10;
      for (let y = 90, k = 0; y < height; y += 46, k++) {
        c.beginPath();
        for (let x = -20; x <= width + 20; x += 28) { const yy = y + Math.sin((x + drift * (k % 2 ? 1 : -1)) / 90 + k * 1.7) * 5; x === -20 ? c.moveTo(x, yy) : c.lineTo(x, yy); }
        c.stroke();
      }
      c.restore();
    }
    function sparkles(c, t) {
      c.save(); c.fillStyle = '#fff';
      for (let i = 0; i < 40; i++) {
        const a = Math.pow(Math.max(0, Math.sin(t * 1.5 + i * 1.37)), 12);
        if (a < .05) continue;
        const x = (i * 997 + 131) % width, y = (i * 613 + 71) % height, r = 4 + (i % 4) * 2;
        c.globalAlpha = a * .6; c.beginPath(); c.moveTo(x, y - r * 1.8); c.lineTo(x + r * .3, y - r * .3); c.lineTo(x + r * 1.8, y); c.lineTo(x + r * .3, y + r * .3); c.lineTo(x, y + r * 1.8); c.lineTo(x - r * .3, y + r * .3); c.lineTo(x - r * 1.8, y); c.lineTo(x - r * .3, y - r * .3); c.closePath(); c.fill();
      }
      c.restore();
    }
    // Bóng mây trôi chậm trên bản đồ.
    function clouds(c, t) {
      c.save();
      for (let i = 0; i < 6; i++) {
        const x = ((i * 463 + t * (11 + i * 3)) % (width + 900)) - 450, y = 160 + (i * 211) % 760, rx = 260 + (i % 3) * 90, ry = 110 + (i % 2) * 40;
        c.save(); c.translate(x, y); c.scale(rx / ry, 1);
        const g = c.createRadialGradient(0, 0, 0, 0, 0, ry); g.addColorStop(0, 'rgba(10,20,40,.12)'); g.addColorStop(1, 'rgba(10,20,40,0)');
        c.fillStyle = g; c.beginPath(); c.arc(0, 0, ry, 0, TAU); c.fill(); c.restore();
      }
      c.restore();
    }

    // ---------- Đất liền: giấy da, bờ biển nâu mực, hai vòng nước kẻ như bản khắc (lớp được lưu lại khi camera đứng yên) ----------
    function landLayer(pr, low) {
      const key = cache.key + (low ? 'L' : '');
      const target = low ? lowCv : landCv, lc = low ? lowc : landCv.getContext('2d');
      if (cache.landKey === key) return target;
      const all = new Path2D();
      for (const u of geo.countries) {
        if (u.a3 === 'ATA' || !visible(u.bb, pr)) continue;
        all.addPath(unitPath(u.key, pr));
      }
      cache.landAll = all; cache.landKey = key;
      lc.setTransform(1, 0, 0, 1, 0, 0); lc.clearRect(0, 0, width, height);
      if (toon()) { toonLand(lc, all, low); return target; }
      if (docuOn()) { docuLand(lc, all, low, pr); return target; }
      lc.save(); if (low) lc.scale(.5, .5); lc.lineJoin = 'round';
      // đường nước kẻ: vòng mảnh cách bờ 11 px và 24 px (tô dải rộng rồi khoét lõi bằng destination-out)
      for (const [d, a] of [[24, .3], [11, .5]]) {
        lc.strokeStyle = `rgba(190,228,230,${a})`; lc.lineWidth = d * 2 + 1.4; lc.stroke(all);
        lc.globalCompositeOperation = 'destination-out'; lc.lineWidth = d * 2 - 1.4; lc.stroke(all); lc.globalCompositeOperation = 'source-over';
      }
      lc.strokeStyle = 'rgba(160,215,220,.13)'; lc.lineWidth = 34; lc.stroke(all);
      // đất nổi lên khỏi mặt biển: bóng đổ xuống nước + thành đất dày như giấy bồi nhiều lớp
      if (!low) { lc.save(); lc.translate(3, 13); lc.fillStyle = 'rgba(2,12,26,.55)'; lc.shadowColor = 'rgba(0,8,22,.55)'; lc.shadowBlur = 16; lc.fill(all); lc.restore(); }
      lc.save(); lc.translate(0, low ? 6 : 8); lc.fillStyle = '#6b5636'; lc.strokeStyle = '#3d2c17'; lc.lineWidth = 4.5; lc.fill(all); lc.stroke(all); lc.restore();
      if (!low) { lc.save(); lc.translate(0, 4); lc.fillStyle = '#8a7550'; lc.fill(all); lc.restore(); }
      lc.strokeStyle = 'rgba(84,60,34,.9)'; lc.lineWidth = 3.4; lc.stroke(all);
      const g = lc.createLinearGradient(0, 0, 0, height); g.addColorStop(0, '#f1e8cc'); g.addColorStop(1, '#ddcca2');
      lc.fillStyle = g; lc.fill(all);
      if (!low) {
        // ranh giới nước mảnh, mờ; bóng nhẹ dọc bờ (tối dần vào trong) và ánh sáng mềm từ góc trên-trái
        lc.strokeStyle = 'rgba(110,80,46,.3)'; lc.lineWidth = 1.3; lc.stroke(all);
        lc.save(); lc.clip(all);
        for (const [w, a2] of [[30, .05], [18, .06], [9, .07]]) { lc.strokeStyle = `rgba(104,76,42,${a2})`; lc.lineWidth = w; lc.stroke(all); }
        for (const [w, a2, d] of [[20, .12, 6], [9, .2, 3.5]]) { lc.save(); lc.translate(d, d * 1.1); lc.strokeStyle = `rgba(255,252,238,${a2})`; lc.lineWidth = w; lc.stroke(all); lc.restore(); }
        lc.restore();
      }
      lc.restore();
      return target;
    }


    // ---------- Kiểu «tài liệu tối» ----------
    let reliefTile = null, reliefPat = null, placed = [];
    const reliefOf = () => { if (!reliefTile) { reliefTile = Docu.reliefTile(mkSize); reliefPat = ctx.createPattern(reliefTile, 'repeat'); } return reliefPat; };
    const viewOf = pr => ({ S: pr.S, ox: width / 2 - pr.mx * pr.S, oy: CY + pr.my * pr.S });
    const FULL = () => ({ x: 0, y: 0, w: width, h: height });
    function docuLand(lc, all, low, pr) {
      lc.save(); if (low) lc.scale(.5, .5); lc.lineJoin = 'round';
      if (!low) Docu.shelf(lc, all);
      lc.fillStyle = Docu.LAND; lc.fill(all);
      lc.save(); lc.clip(all);
      Docu.paintRelief(lc, reliefTile || (reliefOf(), reliefTile), reliefPat, viewOf(pr), { alpha: .9, fast: low, box: FULL() });
      if (!low) for (const [w, a] of [[30, .1], [14, .12]]) { lc.strokeStyle = `rgba(0,0,0,${a})`; lc.lineWidth = w; lc.stroke(all); }
      lc.restore();
      lc.strokeStyle = 'rgba(255,255,255,.1)'; lc.lineWidth = 1; lc.stroke(all);     // ranh giới tỉnh: rất mờ
      lc.save(); lc.clip(all); lc.strokeStyle = 'rgba(255,255,255,.62)'; lc.lineWidth = 1.5; lc.stroke(coarse(pr)); lc.restore();   // ranh giới nước: nét trắng mảnh
      lc.restore();
    }
    function coarse(pr) {
      const path = new Path2D();
      for (const u of geo.countries) { if (u.a3 === 'ATA' || !visible(u.bb, pr)) continue; for (const r of u.rings) addRing(path, r, pr); }
      return path;
    }
    // Lãnh thổ: tô PHẲNG màu rực, viền trắng mảnh ở đường biên với đất khác (không viền ở bờ biển), địa hình nổi nhẹ bên trong, mép dày dần vào trong như dập nổi.
    function docuGroup(c, keys, realm, pr, { alpha = 1, reveal = null } = {}) {
      if (!keys.length || alpha <= 0) return;
      const plain = new Path2D(), blobs = new Path2D(); let hasBlob = false;
      for (const k of keys) { if (k.startsWith('B:')) { blobs.addPath(unitPath(k, pr)); hasBlob = true; } else plain.addPath(unitPath(k, pr)); }
      const cols = realm.colors && realm.colors.length ? realm.colors : [realm.color], base = Docu.flat(Docu.main(cols));
      const fill = realm.hatch && cols.length > 1 ? Docu.hatchPattern(c, mkSize, Docu.flat(cols[0]), Docu.flat(cols[1])) : base;
      c.save(); c.globalAlpha = alpha; c.lineJoin = 'round';
      if (reveal) { c.beginPath(); c.arc(reveal.cx, reveal.cy, Math.max(1, reveal.r), 0, TAU); c.clip(); }
      const view = viewOf(pr), tile = (reliefOf(), reliefTile);
      const paint = (path, landClip) => {
        c.save(); if (landClip && cache.landAll) c.clip(cache.landAll);
        c.save(); c.translate(2, 4); c.strokeStyle = 'rgba(0,0,0,.34)'; c.lineWidth = 12; c.stroke(path); c.restore();           // bóng đổ ra ngoài mép (phần trong bị lớp tô che)
        c.save(); if (cache.landAll) c.clip(cache.landAll); c.strokeStyle = 'rgba(255,255,255,.96)'; c.lineWidth = 7; c.stroke(path); c.restore();   // viền trắng chỉ ở đường biên với đất khác
        c.fillStyle = fill; c.fill(path);
        if (typeof fill === 'string') { c.strokeStyle = fill; c.lineWidth = 1.6; c.stroke(path); }
        c.save(); c.clip(path); Docu.paintRelief(c, tile, reliefPat, view, { alpha: .42, fast: cache.moving, box: FULL() }); c.restore();
        c.restore();
      };
      paint(plain, false);
      if (hasBlob) paint(blobs, true);
      c.restore();
    }
    // Vị trí đặt tên thế lực: điểm xa bờ nhất (biến đổi khoảng cách trên mặt nạ nhỏ) trong phần thế lực nằm trong khung và vùng an toàn của chữ,
    // tính một lần cho máy quay cuối của giai đoạn rồi quy về kinh vĩ độ, nên nhãn đứng yên theo bản đồ khi máy quay đang bay.
    const unMerY = y => (2 * Math.atan(Math.exp(y)) - Math.PI / 2) / DEG;
    let spotMemo = new Map();
    function realmSpots(era) {
      if (spotMemo.has(era.index)) return spotMemo.get(era.index);
      const prT = projector(era.view), MW = 240, MH = 135, k = MW / width, out = new Map();
      const mk = mkSize(MW, MH), mc = mk.getContext('2d', { willReadFrequently: true });
      const x0 = Math.floor(110 * k), x1 = Math.ceil((width - 110) * k), y0 = Math.floor(150 * k), y1 = Math.ceil((height - 300) * k);
      for (const r of era.realms) {
        const path = new Path2D(); for (const key of r.units) path.addPath(buildPath(key, prT));
        mc.setTransform(1, 0, 0, 1, 0, 0); mc.clearRect(0, 0, MW, MH); mc.setTransform(k, 0, 0, k, 0, 0); mc.fillStyle = '#fff'; mc.fill(path);
        const px = mc.getImageData(0, 0, MW, MH).data, d = new Float32Array(MW * MH), INF = 1e6;
        for (let i = 0; i < d.length; i++) d[i] = px[4 * i + 3] > 127 ? INF : 0;
        for (let y = 0; y < MH; y++) for (let x = 0; x < MW; x++) { const i = y * MW + x; if (!d[i]) continue; let v = d[i]; if (x) v = Math.min(v, d[i - 1] + 1); if (y) { v = Math.min(v, d[i - MW] + 1); if (x) v = Math.min(v, d[i - MW - 1] + 1.414); if (x < MW - 1) v = Math.min(v, d[i - MW + 1] + 1.414); } d[i] = v; }
        for (let y = MH - 1; y >= 0; y--) for (let x = MW - 1; x >= 0; x--) { const i = y * MW + x; if (!d[i]) continue; let v = d[i]; if (x < MW - 1) v = Math.min(v, d[i + 1] + 1); if (y < MH - 1) { v = Math.min(v, d[i + MW] + 1); if (x < MW - 1) v = Math.min(v, d[i + MW + 1] + 1.414); if (x) v = Math.min(v, d[i + MW - 1] + 1.414); } d[i] = v; }
        let best = -1, bx = 0, by = 0;
        for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const v = d[y * MW + x]; if (v >= INF) continue; const score = v - Math.hypot(x - MW / 2, (y - MH / 2) * 1.2) * .035; if (score > best) { best = score; bx = x; by = y; } }
        if (best <= 0) continue;
        const X = bx / k, Y = by / k;
        out.set(r, { lon: (prT.mx + (X - width / 2) / prT.S) / DEG, lat: unMerY(prT.my - (Y - CY) / prT.S), r: d[by * MW + bx] / k });
      }
      spotMemo.set(era.index, out);
      return out;
    }
    const clashes = rc => placed.some(p => rc.x < p.x + p.w && p.x < rc.x + rc.w && rc.y < p.y + p.h && p.y < rc.y + rc.h);
    function docuRealm(c, r, pr, local, st) {
      if (!r.units.length || !r.name) return;
      const k = clamp((local - GROW_DELAY - GROW * .5) / 1.1, 0, 1); if (k <= 0) return;
      const sp = realmSpots(st.era).get(r); if (!sp || sp.r < 26 * (pr.S / projector(st.era.view).S)) return;
      const [x0, y0] = pr.P(sp.lon, sp.lat), scale = pr.S / projector(st.era.view).S, rad = sp.r * scale, a = easeOut(k);
      let size = clamp(rad * .34, 15, 40);
      c.save(); c.font = `800 ${size}px ${Docu.LABEL}`; const tw = c.measureText(r.name.toUpperCase()).width * 1.06; c.restore();
      if (tw > rad * 2 * .96) size = Math.max(13, size * rad * 2 * .96 / tw);
      c.save(); c.font = `800 ${size}px ${Docu.LABEL}`; const w = c.measureText(r.name.toUpperCase()).width * 1.06 + 12; c.restore();
      const crestR = r.face ? clamp(size * .85, 19, 28) : 0;
      for (const dy of [0, size * 1.7, -size * 1.7, size * 3.2, -size * 3.2]) {
        const y = y0 + dy + (crestR ? crestR : 0), xc = clamp(x0, w / 2 + 50, width - w / 2 - 50); if (y < 150 || y > height - 290 || x0 < 20 || x0 > width - 20) continue;
        const rc = { x: xc - w / 2, y: y - size * .7, w, h: size * 1.4 }, full = crestR ? { x: rc.x, y: rc.y - crestR * 2 - 12, w: rc.w, h: rc.h + crestR * 2 + 12 } : rc;
        if (clashes(full)) continue;
        Docu.realmLabel(c, r.name, xc, y, size, a); placed.push(full);
        if (crestR) Docu.crest(c, xc, y - size * .7 - crestR - 6, crestR, (cc, box) => fillFlag(cc, r, box), .7 + .3 * easeBack(k));
        return;
      }
    }
    function docuMarker(c, m, x, y, s, t, k) {
      const a = clamp((k - .25) / .5, 0, 1), size = 17;
      const tag = (dy = 24) => { const rc = Docu.cityTag(c, m.name, x, y + dy - 12, { size, alpha: a, below: true }); if (rc) placed.push(rc); };
      if (m.type === 'battle') { Docu.swords(c, x, y, 20, s, t); tag(26); }
      else if (m.type === 'capital') { Docu.crown(c, x, y, 20, s); tag(26); }
      else if (m.type === 'temple') { Docu.pyramidIcon(c, x, y, 19, s); tag(25); }
      else if (m.type === 'castle') { Docu.towerIcon(c, x, y, 19, s); tag(25); }
      else if (m.type === 'ship') Docu.shipIcon(c, x, y, 19, 1, s);
      else { Docu.dot(c, x, y, 6, s); tag(8); }
    }
    function docuHud(c, st, t) {
      const S = Plan.strings(tl.lang), era = st.era, local = st.local, ms = tl.milestones, n = ms.length;
      const pos = st.index + clamp(local / era.dur, 0, 1); let k = 0; while (k < n - 1 && pos >= ms[k + 1].era) k++;
      const top = easeOut(local / .7), counters = Plan.counterAt(st), yr = Math.round(counters.year == null ? era.year : counters.year);
      Docu.chapterHead(c, k + 1, Math.max(1, n), String(era.title || ''), top);
      Docu.subtitle(c, width, height, Plan.subtitleAt(era, local), easeOut((local - .3) / .6) * easeOut(clamp((era.dur - local) / .35, 0, 1)));
      Docu.yearPill(c, width, height, `${Math.abs(yr)}${yr < 0 ? ' ' + S.bcTag : yr < 1000 && S.adTag ? ' ' + S.adTag : ''}`, top, clamp(1 - (local - 1.3) / .5, 0, 1) * clamp((local - .9) / .4, 0, 1));
    }
    function docuIntro(c, st, t) {
      const p = st.p, out = 1 - easeOut(clamp((p - .76) / .24, 0, 1)), rise = easeOut(p / .3);
      c.save(); c.globalAlpha = out;
      const vg = c.createLinearGradient(0, 0, 0, height); vg.addColorStop(0, 'rgba(5,6,9,.62)'); vg.addColorStop(.5, 'rgba(5,6,9,.4)'); vg.addColorStop(1, 'rgba(5,6,9,.72)'); c.fillStyle = vg; c.fillRect(0, 0, width, height);
      const title = String(tl.title || '').toUpperCase(); c.textAlign = 'center'; c.textBaseline = 'middle';
      const fit = fitLines(c, title, tall ? width - 120 : 1640, s => `900 ${s}px ${Docu.IMPACT}`, 150, 60, tall ? 4 : 1), size = fit.size, lh = Math.round(size * 1.08), n = fit.lines.length;
      const yTop = height * .45 - (n - 1) * lh / 2 + (1 - rise) * 40, yLast = yTop + (n - 1) * lh;
      c.font = `900 ${size}px ${Docu.IMPACT}`; c.lineJoin = 'round'; c.strokeStyle = 'rgba(0,0,0,.7)'; c.lineWidth = size * .14; c.fillStyle = '#fff';
      fit.lines.forEach((ln, i) => { c.strokeText(ln, width / 2, yTop + i * lh); c.fillText(ln, width / 2, yTop + i * lh); });
      c.fillStyle = Docu.GOLD; c.fillRect(width / 2 - 260 * rise, yLast + size * .62 - (1 - rise) * 40, 520 * rise, 5);
      if (tl.subtitle) { let fs = 40; c.font = `700 ${fs}px ${Docu.LABEL}`; while (c.measureText(tl.subtitle).width > (tall ? width - 100 : 1800) && fs > 22) { fs -= 2; c.font = `700 ${fs}px ${Docu.LABEL}`; } const ys = yLast - (1 - rise) * 40 + size * .62 + 62; c.lineWidth = 9; c.strokeStyle = 'rgba(0,0,0,.7)'; c.strokeText(tl.subtitle, width / 2, ys); c.fillStyle = Docu.GOLD; c.fillText(tl.subtitle, width / 2, ys); }
      c.restore();
    }
    function docuOutro(c, st) {
      const a = easeOut(st.p / .6); c.save(); c.fillStyle = `rgba(5,6,9,${.72 * a})`; c.fillRect(0, 0, width, height); c.globalAlpha = a;
      c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineJoin = 'round'; const S = Plan.strings(tl.lang);
      const fit = fitLines(c, S.thanks.toUpperCase(), tall ? width - 120 : 1700, sz => `900 ${sz}px ${Docu.IMPACT}`, 96, 44, tall ? 3 : 1), lh = Math.round(fit.size * 1.1), n = fit.lines.length, y0 = height * .46 - (n - 1) * lh / 2, yL = y0 + (n - 1) * lh;
      c.font = `900 ${fit.size}px ${Docu.IMPACT}`; c.strokeStyle = 'rgba(0,0,0,.7)'; c.lineWidth = 14; c.fillStyle = '#fff';
      fit.lines.forEach((ln, i) => { c.strokeText(ln, width / 2, y0 + i * lh); c.fillText(ln, width / 2, y0 + i * lh); });
      c.fillStyle = Docu.GOLD; c.fillRect(width / 2 - 240, yL + 66, 480, 5);
      if (tl.outro) { let fo = 42; c.font = `700 ${fo}px ${Docu.LABEL}`; while (c.measureText(tl.outro).width > (tall ? width - 100 : 1800) && fo > 22) { fo -= 2; c.font = `700 ${fo}px ${Docu.LABEL}`; } c.strokeStyle = 'rgba(0,0,0,.7)'; c.lineWidth = 9; c.strokeText(tl.outro, width / 2, yL + 124); c.fillStyle = Docu.GOLD; c.fillText(tl.outro, width / 2, yL + 124); }
      c.restore();
    }

    // Đất hoạt hình: xanh lá phẳng, viền xanh đậm mảnh, quầng bọt sáng quanh bờ, bóng nhẹ dưới đất.
    function toonLand(lc, all, low) {
      lc.save(); if (low) lc.scale(.5, .5); lc.lineJoin = 'round';
      for (const [w, a] of [[48, .13], [32, .2], [18, .34]]) { lc.strokeStyle = `rgba(220,246,255,${a})`; lc.lineWidth = w; lc.stroke(all); }
      lc.save(); lc.translate(0, 7); lc.fillStyle = 'rgba(0,70,130,.22)'; lc.fill(all); lc.restore();
      const g = lc.createLinearGradient(0, 0, 0, height); g.addColorStop(0, '#66cb7e'); g.addColorStop(1, '#44a866');
      lc.fillStyle = g; lc.fill(all);
      if (!low) { lc.save(); lc.clip(all); lc.strokeStyle = 'rgba(255,255,255,.16)'; lc.lineWidth = 18; lc.stroke(all); lc.strokeStyle = 'rgba(20,90,50,.14)'; lc.lineWidth = 7; lc.stroke(all); lc.restore(); }
      lc.strokeStyle = '#2b8b55'; lc.lineWidth = 3.2; lc.stroke(all);
      lc.restore();
    }

    // ---------- Lãnh thổ: pigment + gạch chéo + viền vàng dập nổi; mực loang khi mọc ----------
    // Mép mực loang: đường tròn méo bằng vài sóng sin, bán kính r.
    function inkEdge(c, cx, cy, r, seed) {
      c.beginPath();
      const n = 56;
      for (let i = 0; i <= n; i++) {
        const a = i / n * TAU, k = 1 + .13 * Math.sin(a * 3 + seed) + .08 * Math.sin(a * 7 + seed * 2.1) + .045 * Math.sin(a * 13 + seed * .7), rr = Math.max(.1, r * k);
        const x = cx + Math.cos(a) * rr, y = cy + Math.sin(a) * rr;
        i ? c.lineTo(x, y) : c.moveTo(x, y);
      }
      c.closePath();
    }
    function drawGroup(c, keys, realm, pr, { alpha = 1, reveal = null, shadow = true, rise = 1, pop = null } = {}) {
      if (!keys.length || alpha <= 0) return;
      const hot = !!(pop && realm && realm.name === pop.name); realm = popRealm(realm, pop);
      const fill = pigment(realm);
      c.save();
      c.globalAlpha = alpha; c.lineJoin = 'round';
      if (reveal) { inkEdge(c, reveal.cx, reveal.cy, reveal.r, reveal.seed); c.clip(); }
      for (const cluster of clustersOf(keys, pr)) {
        const plain = cluster.keys.filter(k => !k.startsWith('B:')), blobs = cluster.keys.filter(k => k.startsWith('B:')), b = cluster.box;
        const draw = (list, landClip) => {
          if (!list.length) return;
          const all = new Path2D();
          for (const k of list) all.addPath(unitPath(k, pr));
          c.save();
          if (landClip && cache.landAll) c.clip(cache.landAll);
          if (hot && !landClip) popHalo(c, all, pop);
          // khối nổi: bóng đổ xuống biển, rồi thành khối dày dưới lãnh thổ (các lớp dịch xuống), viền mực ở chân khối
          const D = 17 * clamp(rise, 0, 1);
          if (shadow && !landClip && D > .6) {
            c.save(); c.translate(3, D + 8); c.fillStyle = 'rgba(2,10,24,.62)'; c.shadowColor = 'rgba(0,8,22,.55)'; c.shadowBlur = cache.moving ? 0 : 22; c.fill(all); c.restore();
            c.save(); c.translate(0, D); c.strokeStyle = INK; c.lineWidth = 9; c.stroke(all); c.restore();
            const steps = cache.moving ? 3 : 9;
            for (let i = steps; i >= 1; i--) { c.save(); c.translate(0, D * i / steps); c.fillStyle = shade(fill, -.62 + .2 * (1 - i / steps)); c.fill(all); c.restore(); }
          }
          c.strokeStyle = INK; c.lineWidth = 7; c.stroke(all);
          c.save(); c.clip(all);
          const g = c.createLinearGradient(0, b.y, 0, b.y + b.h); g.addColorStop(0, shade(fill, .24)); g.addColorStop(1, shade(fill, -.12));
          c.fillStyle = g; c.fillRect(b.x - 8, b.y - 8, b.w + 16, b.h + 16);
          // dải sáng lướt qua (ánh kim)
          const span = b.w + b.h + 480, pos = ((curT * 120 + b.x) % span) - 240;
          const wv = c.createLinearGradient(b.x + pos - 130, b.y, b.x + pos + 130, b.y + b.h * .7);
          wv.addColorStop(0, 'rgba(255,240,200,0)'); wv.addColorStop(.5, 'rgba(255,240,200,.2)'); wv.addColorStop(1, 'rgba(255,240,200,0)');
          c.fillStyle = wv; c.fillRect(b.x - 8, b.y - 8, b.w + 16, b.h + 16);
          // viền vàng mảnh + bóng mềm dọc mép (tối dần vào trong) + ánh sáng mềm từ góc trên-trái: mặt khối mịn như đất sét
          c.strokeStyle = 'rgba(230,195,106,.9)'; c.lineWidth = 4.5; c.stroke(all);
          for (const [w, a2] of [[34, .05], [20, .07], [10, .09]]) { c.strokeStyle = `rgba(40,14,4,${a2})`; c.lineWidth = w; c.stroke(all); }
          for (const [w, a2, d] of [[22, .13, 7], [10, .22, 4]]) { c.save(); c.translate(d, d * 1.1); c.strokeStyle = `rgba(255,246,220,${a2})`; c.lineWidth = w; c.stroke(all); c.restore(); }
          // mép mực đang loang: vệt tối sẫm chạy theo mép
          if (reveal && reveal.p < 1) { c.save(); c.strokeStyle = `rgba(30,14,6,${.6 * (1 - reveal.p)})`; c.lineWidth = 22; inkEdge(c, reveal.cx, reveal.cy, Math.max(.1, reveal.r - 6), reveal.seed); c.stroke(); c.restore(); }
          c.restore();
          c.restore();
        };
        draw(plain, false);
        draw(blobs, true);
      }
      c.restore();
    }
    // Lãnh thổ hoạt hình: tô đúng lá cờ, viền đen dày, bóng đổ xuống biển, ánh bóng nhẹ; mọc ra như vòng tròn nảy.
    // Ảnh bìa «nổi bản đồ»: thế lực chính đổi sang màu RỰC đặc (không theo màu kịch bản, tránh màu vàng xỉn), có quầng sáng trắng + quầng màu quanh lãnh thổ.
    const popRealm = (realm, pop) => pop && !pop.keep && realm && realm.name === pop.name ? { ...realm, colors: [pop.color], color: pop.color, flag: 'solid' } : realm;
    function popHalo(c, all, pop) {
      c.save(); c.lineJoin = 'round';
      c.shadowColor = pop.glow; c.shadowBlur = 90; c.strokeStyle = pop.glow; c.lineWidth = 46; c.stroke(all); c.stroke(all);
      c.shadowBlur = 26; c.strokeStyle = '#ffffff'; c.lineWidth = 24; c.stroke(all);
      c.restore();
    }
    function toonGroup(c, keys, realm, pr, { alpha = 1, reveal = null, pop = null } = {}) {
      if (!keys.length || alpha <= 0) return;
      const hot = !!(pop && realm && realm.name === pop.name); realm = popRealm(realm, pop);
      c.save(); c.globalAlpha = alpha; c.lineJoin = 'round';
      if (reveal) { inkEdge(c, reveal.cx, reveal.cy, reveal.r, reveal.seed); c.clip(); }
      for (const cluster of clustersOf(keys, pr)) {
        const plain = cluster.keys.filter(k => !k.startsWith('B:')), blobs = cluster.keys.filter(k => k.startsWith('B:')), b = cluster.box;
        const draw = (list, landClip) => {
          if (!list.length) return;
          const all = new Path2D();
          for (const k of list) all.addPath(unitPath(k, pr));
          c.save();
          if (landClip && cache.landAll) c.clip(cache.landAll);
          if (hot && !landClip) popHalo(c, all, pop);
          if (!landClip) { c.save(); c.translate(2, 9); c.fillStyle = 'rgba(0,45,100,.32)'; c.fill(all); c.restore(); }
          c.strokeStyle = INK; c.lineWidth = hot ? 16 : 10; c.stroke(all);
          c.save(); c.clip(all);
          fillFlag(c, realm, { x: b.x - 6, y: b.y - 6, w: b.w + 12, h: b.h + 12, cx: b.cx, cy: b.cy });
          const gl = c.createLinearGradient(b.x, b.y, b.x + b.w * .4, b.y + b.h); gl.addColorStop(0, 'rgba(255,255,255,.22)'); gl.addColorStop(.5, 'rgba(255,255,255,0)'); gl.addColorStop(1, 'rgba(0,0,40,.12)');
          c.fillStyle = gl; c.fillRect(b.x - 8, b.y - 8, b.w + 16, b.h + 16);
          if (!cache.moving) { c.strokeStyle = 'rgba(0,0,30,.13)'; c.lineWidth = 14; c.stroke(all); c.save(); c.translate(2, 3); c.strokeStyle = 'rgba(255,255,255,.2)'; c.lineWidth = 6; c.stroke(all); c.restore(); }
          c.restore();
          c.strokeStyle = INK; c.lineWidth = hot ? 8 : 5; c.stroke(all);
          c.restore();
        };
        draw(plain, false);
        draw(blobs, true);
      }
      c.restore();
    }
    // Gom các đơn vị có hộp bao trên màn hình chạm nhau (nới thêm một chút) thành từng cụm.
    function clustersOf(keys, pr) {
      const items = keys.map(k => ({ key: k, box: boxOf([k], pr) })).filter(x => x.box);
      const group = items.map((_, i) => i), find = i => { while (group[i] !== i) { group[i] = group[group[i]]; i = group[i]; } return i; };
      const gap = 40;
      for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
        const a = items[i].box, b = items[j].box;
        if (a.x - gap < b.x + b.w && b.x - gap < a.x + a.w && a.y - gap < b.y + b.h && b.y - gap < a.y + a.h) group[find(i)] = find(j);
      }
      const out = new Map();
      items.forEach((it, i) => { const g = find(i); if (!out.has(g)) out.set(g, []); out.get(g).push(it); });
      return [...out.values()].map(list => ({ keys: list.map(x => x.key), box: boxOf(list.map(x => x.key), pr) }));
    }
    // Chia các đơn vị của giai đoạn hiện tại thành: giữ nguyên / mới thêm (mực loang) / mất đi (mờ dần).
    function partsFor(st) {
      const out = { removed: [], stable: [], added: [] };
      const { era, prev } = st;
      if (!era) return out;
      const owner = new Map();
      if (prev) for (const r of prev.realms) for (const k of r.units) owner.set(k, r);
      const now = new Set();
      for (const r of era.realms) {
        const keep = [], add = [];
        for (const k of r.units) { now.add(k); (owner.get(k)?.name === r.name ? keep : add).push(k); }
        if (keep.length) out.stable.push({ realm: r, keys: keep });
        if (add.length) out.added.push({ realm: r, keys: add });
      }
      if (prev) {
        const gone = new Map();
        for (const [k, r] of owner) if (!now.has(k) || !era.realms.some(x => x.name === r.name && x.units.includes(k))) { if (!gone.has(r)) gone.set(r, []); gone.get(r).push(k); }
        for (const [realm, keys] of gone) out.removed.push({ realm, keys });
      }
      return out;
    }

    // ---------- Chữ ----------
    function text(c, str, x, y, { size = 24, weight = 700, style = '', fill = INK, align = 'center', halo = '', haloW = 5, alpha = 1, spacing = 0 } = {}) {
      c.save(); c.globalAlpha *= alpha; c.font = `${style} ${weight} ${size}px ${SERIF}`.trim(); c.textAlign = align; c.lineJoin = 'round';
      if ('letterSpacing' in c) c.letterSpacing = spacing + 'px';
      if (halo) { c.lineWidth = haloW; c.strokeStyle = halo; c.strokeText(str, x, y); }
      c.fillStyle = fill; c.fillText(str, x, y); c.restore();
    }
    // Nhãn địa danh: thẻ giấy nhỏ viền mực.
    function tag(c, label, x, y, s = 1, size = 20) {
      if (!label) return;
      c.save(); c.translate(x, y); c.scale(s, s); c.font = `700 ${size}px ${SERIF}`;
      const w = c.measureText(label.toUpperCase()).width + 26, h = size + 14;
      c.shadowColor = 'rgba(0,0,0,.35)'; c.shadowBlur = 8; c.shadowOffsetY = 3; c.fillStyle = PAPER; c.beginPath(); c.roundRect(-w / 2, -h / 2, w, h, 4); c.fill();
      c.shadowColor = 'transparent'; c.strokeStyle = INK; c.lineWidth = 2; c.stroke();
      c.strokeStyle = 'rgba(164,122,44,.8)'; c.lineWidth = 1; c.beginPath(); c.roundRect(-w / 2 + 3, -h / 2 + 3, w - 6, h - 6, 2); c.stroke();
      c.fillStyle = INK; c.textAlign = 'center'; c.textBaseline = 'middle'; if ('letterSpacing' in c) c.letterSpacing = '1px'; c.fillText(label.toUpperCase(), 0, 1);
      c.restore();
    }

    // ---------- Cờ cắm trên lãnh thổ ----------
    function fillFlag(c, realm, b) {
      const cols = realm.colors && realm.colors.length ? realm.colors : [realm.color];
      const x = b.x - 2, y = b.y - 2, w = b.w + 4, h = b.h + 4;
      if (realm.flag === 'h' && cols.length > 1) cols.forEach((col, i) => { c.fillStyle = col; c.fillRect(x, y + h * i / cols.length, w, h / cols.length + 1); });
      else if (realm.flag === 'v' && cols.length > 1) cols.forEach((col, i) => { c.fillStyle = col; c.fillRect(x + w * i / cols.length, y, w / cols.length + 1, h); });
      else if (realm.flag === 'disc' && cols.length > 1) { c.fillStyle = cols[0]; c.fillRect(x, y, w, h); c.fillStyle = cols[1]; c.beginPath(); c.arc(b.cx, b.cy, Math.max(10, Math.min(b.w, b.h) * .26), 0, TAU); c.fill(); }
      else if (realm.flag === 'cross' && cols.length > 1) { c.fillStyle = cols[0]; c.fillRect(x, y, w, h); c.fillStyle = cols[1]; const t = Math.max(6, Math.min(b.w, b.h) * .14); c.fillRect(x, b.cy - t / 2, w, t); c.fillRect(b.cx - t * .9, y, t, h); }
      else { c.fillStyle = cols[0] || realm.color; c.fillRect(x, y, w, h); }
    }
    // Mặt trên lá cờ: mắt chớp, đảo nhìn quanh, lông mày + miệng đổi theo tâm trạng (happy, proud, tired, angry, sad, calm).
    const seedOf = str => { let h = 7; for (const ch of String(str || '')) h = (h * 31 + ch.charCodeAt(0)) % 997; return h / 997 * 6.28; };
    function drawFace(c, b, mood, t, seed) {
      if (mood === 'shock') mood = 'sad';   // khung cờ kiểu Atlas cổ chưa có nét choáng
      const e1 = b.x + b.w * .33, e2 = b.x + b.w * .67, ey = b.y + b.h * .43, rx = b.w * .078, ry = b.h * .155;
      const ph = (t + seed * 1.3) % 3.7, blink = ph < .16 ? Math.sin(ph / .16 * Math.PI) : 0;
      const lid = mood === 'tired' ? .5 : mood === 'calm' ? .22 : mood === 'angry' ? .18 : 0, closed = Math.max(blink, lid);
      const lx = Math.sin(t * .85 + seed) * rx * .38, ly = (mood === 'sad' ? .3 : mood === 'tired' ? .22 : Math.cos(t * .55 + seed) * .12) * ry;
      c.save(); c.lineCap = 'round'; c.lineJoin = 'round';
      for (const ex of [e1, e2]) {
        const h = Math.max(1.5, ry * (1 - closed * .9));
        c.save(); c.beginPath(); c.ellipse(ex, ey, rx, h, 0, 0, TAU); c.fillStyle = '#fffdf2'; c.fill(); c.clip();
        c.fillStyle = INK; c.beginPath(); c.arc(ex + lx, ey + ly, rx * .56, 0, TAU); c.fill();
        c.fillStyle = '#fff'; c.beginPath(); c.arc(ex + lx - rx * .18, ey + ly - rx * .2, rx * .17, 0, TAU); c.fill();
        c.restore();
        c.strokeStyle = INK; c.lineWidth = Math.max(2, b.w * .016); c.beginPath(); c.ellipse(ex, ey, rx, h, 0, 0, TAU); c.stroke();
      }
      // lông mày: [độ cao so với mắt, độ nghiêng đầu trong (+ = đầu trong thấp xuống)]
      const brow = { happy: [-.5, -.1], proud: [-.7, -.2], tired: [-.15, .28], angry: [-.2, .9], sad: [-.4, -.75], calm: [-.35, 0] }[mood] || [-.4, 0];
      c.strokeStyle = INK; c.lineWidth = Math.max(2.4, b.w * .022);
      const by = ey - ry + ry * brow[0] * 1.1 - 3;
      for (const [ex, dir] of [[e1, 1], [e2, -1]]) {
        const inner = by + brow[1] * ry * .6, outer = by - brow[1] * ry * .25;
        c.beginPath(); c.moveTo(ex - dir * rx * 1.15, outer); c.quadraticCurveTo(ex, by - (mood === 'happy' || mood === 'proud' ? ry * .25 : 0), ex + dir * rx * 1.15, inner); c.stroke();
      }
      // miệng
      const mx = b.x + b.w * .5, my = b.y + b.h * .76, mw = b.w * (mood === 'happy' ? .12 : .09);
      c.lineWidth = Math.max(2.4, b.w * .02);
      if (mood === 'happy') { c.beginPath(); c.moveTo(mx - mw, my - 2); c.quadraticCurveTo(mx, my + b.h * .3, mx + mw, my - 2); c.closePath(); c.fillStyle = '#5a1810'; c.fill(); c.stroke(); }
      else if (mood === 'angry' || mood === 'sad') { c.beginPath(); c.moveTo(mx - mw, my + 3); c.quadraticCurveTo(mx, my - b.h * .12, mx + mw, my + 3); c.stroke(); }
      else if (mood === 'tired') { c.beginPath(); c.moveTo(mx - mw * .8, my); c.lineTo(mx + mw * .8, my + 1); c.stroke(); }
      else { c.beginPath(); c.moveTo(mx - mw, my - 1); c.quadraticCurveTo(mx, my + b.h * (mood === 'proud' ? .14 : .09), mx + mw * (mood === 'proud' ? 1.15 : 1), my - (mood === 'proud' ? 4 : 1)); c.stroke(); }
      if (mood === 'sad') { const d = (t * .7 + seed) % 1; c.fillStyle = 'rgba(130,200,240,.95)'; c.strokeStyle = INK; c.lineWidth = 1.4; c.beginPath(); c.ellipse(e1 - rx * .3, ey + ry + 3 + d * b.h * .22, rx * .22, rx * .36, 0, 0, TAU); c.fill(); c.stroke(); }
      c.restore();
    }
    // Cột cờ mọc lên, lá cờ mở ra và gợn sóng; cắm xuống thì có vòng bụi lan ra.
    function flagAt(c, x, y, s, realm, t, k) {
      if (k <= 0) return;
      const pole = 118 * s * easeOut(k * 1.6), open = easeOut((k - .35) / .6), fw = 150 * s * open, fh = 92 * s, top = -pole;
      c.save(); c.translate(x, y);
      c.fillStyle = 'rgba(10,6,2,.28)'; c.beginPath(); c.ellipse(0, 4 * s, 22 * s, 7 * s, 0, 0, TAU); c.fill();
      const ring = clamp((k - .2) / .5, 0, 1);
      if (ring > 0 && ring < 1) { c.strokeStyle = `rgba(255,236,190,${.7 * (1 - ring)})`; c.lineWidth = 4 * (1 - ring) + 1; c.beginPath(); c.ellipse(0, 3 * s, 20 * s + ring * 80 * s, 6 * s + ring * 26 * s, 0, 0, TAU); c.stroke(); }
      c.lineCap = 'round'; c.strokeStyle = INK; c.lineWidth = 5.5 * s; c.beginPath(); c.moveTo(0, 0); c.lineTo(0, -pole); c.stroke();
      c.strokeStyle = '#d9d2c0'; c.lineWidth = 2.6 * s; c.beginPath(); c.moveTo(0, 0); c.lineTo(0, -pole); c.stroke();
      c.fillStyle = GOLD; c.strokeStyle = INK; c.lineWidth = 2 * s; c.beginPath(); c.arc(0, -pole - 5 * s, 6.5 * s, 0, TAU); c.fill(); c.stroke();
      if (fw > 4) {
        const slices = 40, sw = fw / slices, amp = 7 * s, flagBox = { x: 0, y: 0, w: fw, h: fh, cx: fw / 2, cy: fh / 2 };
        for (let i = 0; i < slices; i++) {
          const u = i / slices, off = Math.sin(u * 7 - t * 4.2) * amp * (.25 + u), dark = Math.cos(u * 7 - t * 4.2) * .16;
          c.save(); c.beginPath(); c.rect(i * sw, top - 2 * amp - 4, sw + .8, fh + 4 * amp + 8); c.clip();
          c.translate(0, top + off);
          c.save(); c.beginPath(); c.rect(0, 0, fw, fh); c.clip(); fillFlag(c, realm, flagBox); if (realm.face && fw > 80 * s) drawFace(c, { x: 0, y: 0, w: fw, h: fh }, realm.mood, t, seedOf(realm.name)); c.restore();
          c.fillStyle = dark > 0 ? `rgba(0,0,0,${dark})` : `rgba(255,255,255,${-dark * .7})`; c.fillRect(i * sw, 0, sw + .8, fh);
          c.restore();
        }
        c.strokeStyle = INK; c.lineWidth = 2.4 * s; c.beginPath();
        for (let i = 0; i <= slices; i++) { const u = i / slices; c.lineTo(u * fw, top + Math.sin(u * 7 - t * 4.2) * amp * (.25 + u)); }
        for (let i = slices; i >= 0; i--) { const u = i / slices; c.lineTo(u * fw, top + fh + Math.sin(u * 7 - t * 4.2) * amp * (.25 + u)); }
        c.closePath(); c.stroke();
      }
      c.restore();
    }

    // ---------- Ký hiệu địa danh (khắc mực) ----------
    function dot(c, x, y, s, label, kind) {
      c.save(); c.translate(x, y); c.scale(s, s); c.lineJoin = 'round';
      if (kind === 'capital') { c.fillStyle = GOLD; c.strokeStyle = INK; c.lineWidth = 3; c.beginPath(); for (let i = 0; i < 10; i++) { const r = i % 2 ? 7 : 17, a = -Math.PI / 2 + i * Math.PI / 5; c.lineTo(Math.cos(a) * r, Math.sin(a) * r); } c.closePath(); c.fill(); c.stroke(); }
      else { c.fillStyle = PAPER; c.strokeStyle = INK; c.lineWidth = 3.4; c.beginPath(); c.arc(0, 0, 9, 0, TAU); c.fill(); c.stroke(); c.fillStyle = INK; c.beginPath(); c.arc(0, 0, 3.4, 0, TAU); c.fill(); }
      c.restore();
      tag(c, label, x, y + 36 * s, s, 19);
    }
    function temple(c, x, y, s, label) {
      c.save(); c.translate(x, y); c.scale(s, s); c.fillStyle = PAPER; c.strokeStyle = INK; c.lineWidth = 2.6; c.lineJoin = 'round';
      for (let i = 0; i < 4; i++) { const w = 44 - i * 9, h = 9; c.beginPath(); c.rect(-w / 2, -i * h - h, w, h); c.fill(); c.stroke(); }
      c.beginPath(); c.moveTo(0, -48); c.lineTo(-6, -36); c.lineTo(6, -36); c.closePath(); c.fill(); c.stroke(); c.restore();
      tag(c, label, x, y + 26 * s, s, 19);
    }
    function castle(c, x, y, s, label) {
      c.save(); c.translate(x, y); c.scale(s, s); c.fillStyle = PAPER; c.strokeStyle = INK; c.lineWidth = 2.6; c.lineJoin = 'round';
      c.beginPath(); c.rect(-26, -28, 52, 28); c.fill(); c.stroke();
      for (const dx of [-26, -8, 10]) { c.beginPath(); c.rect(dx, -38, 16, 12); c.fill(); c.stroke(); }
      c.fillStyle = INK; c.beginPath(); c.rect(-6, -16, 12, 16); c.fill(); c.restore();
      tag(c, label, x, y + 26 * s, s, 19);
    }
    function battle(c, x, y, s, label, t = 0) {
      c.save(); c.translate(x, y); c.scale(s, s); c.lineCap = 'round'; c.lineJoin = 'round';
      for (let k = 0; k < 2; k++) { const ph = (t * .9 + k * .5) % 1; c.strokeStyle = `rgba(${k ? '255,236,190' : '168,40,28'},${.8 * (1 - ph)})`; c.lineWidth = 2 + 6 * (1 - ph); c.beginPath(); c.arc(0, 0, 24 + ph * 54, 0, TAU); c.stroke(); }
      c.beginPath(); c.arc(0, 0, 24, 0, TAU); c.fillStyle = '#9d2b1f'; c.fill(); c.strokeStyle = INK; c.lineWidth = 4; c.stroke();
      c.strokeStyle = PAPER; c.lineWidth = 5; c.beginPath(); c.moveTo(-11, -11); c.lineTo(11, 11); c.moveTo(11, -11); c.lineTo(-11, 11); c.stroke();
      c.restore();
      tag(c, label, x, y + 52 * s, s, 19);
    }
    function ship(c, x, y, s, flip = 1, t = 0) {
      c.save(); c.translate(x, y + Math.sin(t * 2.4) * 3); c.rotate(Math.sin(t * 1.9) * .05); c.scale(s * flip, s); c.lineJoin = 'round';
      c.fillStyle = '#5e3a1c'; c.strokeStyle = INK; c.lineWidth = 3; c.beginPath(); c.moveTo(-34, 0); c.lineTo(34, 0); c.lineTo(24, 14); c.lineTo(-24, 14); c.closePath(); c.fill(); c.stroke();
      c.beginPath(); c.moveTo(0, 0); c.lineTo(0, -52); c.stroke();
      c.fillStyle = PAPER; c.beginPath(); c.moveTo(3, -50); c.quadraticCurveTo(34, -30, 28, -4); c.lineTo(3, -4); c.closePath(); c.fill(); c.stroke();
      c.fillStyle = '#9d2b1f'; c.beginPath(); c.moveTo(-3, -48); c.quadraticCurveTo(-26, -32, -22, -6); c.lineTo(-3, -6); c.closePath(); c.fill(); c.stroke();
      c.restore();
    }
    function drawMarker(c, m, pr, local, i, t, cue) {
      const delay = cue ?? Plan.TIMING.marker0 + i * Plan.TIMING.markerStep, k = (local - delay) / .5;
      if (k <= 0) return;
      const s = easeBack(k), [x, y] = pr.P(m.at[0], m.at[1]);
      if (docuOn()) { docuMarker(c, m, x, y, s, t, k); return; }
      if (toon()) { toonMarker(c, m, x, y, s, t, k); return; }
      if (m.type === 'temple') temple(c, x, y + 6, 1.1 * s, m.name);
      else if (m.type === 'castle') castle(c, x, y + 6, 1.1 * s, m.name);
      else if (m.type === 'battle') battle(c, x, y, s, m.name, t);
      else if (m.type === 'ship') ship(c, x, y, 1.1 * s, 1, t);
      else dot(c, x, y, s, m.name, m.type);
    }
    // Ký hiệu hoạt hình: huy hiệu kiếm chéo (trận đánh), ghim đỏ (thủ đô), kim tự tháp (đền), pháo đài (thành), thuyền, chấm trắng (thành phố).
    function toonMarker(c, m, x, y, s, t, k) {
      const a = clamp((k - .3) / .5, 0, 1), lab = (dy, size = 22) => { c.save(); c.globalAlpha *= a; Cart.label(c, m.name, x, y + dy, size); c.restore(); };
      if (m.type === 'battle') { Cart.battleMedal(c, x, y - 4, s, t); lab(64); }
      else if (m.type === 'capital') { Cart.pin(c, x, y + 4, s); lab(38); }
      else if (m.type === 'temple') { Cart.pyramid(c, x, y + 8, 1.05 * s); lab(36); }
      else if (m.type === 'castle') { Cart.fort(c, x, y + 8, 1.05 * s); lab(36); }
      else if (m.type === 'ship') Cart.boat(c, x, y, .95 * s, 1, t);
      else { Cart.townDot(c, x, y, s); lab(38); }
    }
    // The two transport formats read differently: one walking group versus many linked goods nodes.
    function routeGeometry(route,pr){
      const pts=route.points.map(p=>pr.P(p[0],p[1])), parts=[]; let sum=0;
      for(let i=1;i<pts.length;i++){
        // Never draw a single long screen chord across the date line.
        if(Math.abs(route.points[i][0]-route.points[i-1][0])>180)continue;
        const d=Math.hypot(pts[i][0]-pts[i-1][0],pts[i][1]-pts[i-1][1]);
        if(d<.03)continue;
        parts.push({a:pts[i-1],b:pts[i],d,offset:sum});sum+=d;
      }
      if(!sum)return null;
      const at=f=>{
        const x=clamp(f,0,1)*sum,s=parts.find(z=>x<=z.offset+z.d)||parts.at(-1), k=clamp((x-s.offset)/s.d,0,1);
        return [lerp(s.a[0],s.b[0],k),lerp(s.a[1],s.b[1],k),s.b[0]>=s.a[0]?1:-1];
      };
      const pathTo=f=>{
        const p=new Path2D(), stop=clamp(f,0,1)*sum;
        for(const s of parts){if(stop<=s.offset)break;const k=Math.min(1,(stop-s.offset)/s.d);
          p.moveTo(...s.a);p.lineTo(lerp(s.a[0],s.b[0],k),lerp(s.a[1],s.b[1],k));}
        return p;
      };
      return {at,pathTo,pts};
    }
    function pinRing(c,x,y,color='#fae7a8',r=12){
      c.beginPath();c.arc(x,y,r,0,TAU);c.fillStyle='#18343f';c.fill();c.lineWidth=3;c.strokeStyle=color;c.stroke();
      c.beginPath();c.arc(x,y,r*.32,0,TAU);c.fillStyle=color;c.fill();
    }
    function boxSprite(c,x,y,color){
      c.save();c.translate(x,y);c.beginPath();c.roundRect(-9,-8,18,16,3);
      c.fillStyle=color;c.strokeStyle='#182b38';c.lineWidth=2.5;c.fill();c.stroke();
      c.strokeStyle='#503d32';c.lineWidth=1.2;c.beginPath();c.moveTo(-7,-5);c.lineTo(7,5);c.moveTo(7,-5);c.lineTo(-7,5);c.stroke();c.restore();
    }
    function migrants(c,p,phase,stopped,cart,look) {
      const s=tall?1:1.14; c.save();c.translate(p[0],p[1]-16);c.scale(p[2]*s,s);
      c.fillStyle='rgba(11,29,36,.84)';c.strokeStyle='#9cf4d2';c.lineWidth=2.5;
      c.beginPath();c.ellipse(0,-40,82,62,0,0,TAU);c.fill();c.stroke();
      if(cart){
        c.save();c.translate(-78,-2);
        c.strokeStyle='#262631';c.lineWidth=4;c.beginPath();c.moveTo(-4,-12);c.lineTo(23,-12);c.stroke();
        c.fillStyle='#966e4e';c.beginPath();c.roundRect(-17,-23,29,16,4);c.fill();c.stroke();boxSprite(c,-5,-25,'#e6bd86');
        c.beginPath();c.arc(0,0,9,0,TAU);c.fillStyle='#303540';c.fill();c.strokeStyle='#ecc58b';c.lineWidth=3;c.stroke();
        const a=stopped?0:phase*5;c.beginPath();c.moveTo(-7*Math.cos(a),-7*Math.sin(a));c.lineTo(7*Math.cos(a),7*Math.sin(a));c.stroke();c.restore();
      }
      const family=look?.cast==='family';
      const group=[[-37,-6,.70,0],[-3,3,family?.51:.75,1],[35,-9,.77,2]];
      for(const [x,y,size,variant] of group)periodPerson(c,x,y,size,look?.body||'plain',variant,phase,{...look,walking:!stopped});
      c.restore();
    }
    function migrationVessel(c,p,t){
      const [x,y,dir]=p;
      c.save();c.translate(x,y-20);c.scale(dir,1);c.rotate(Math.sin(t*3)*.05);
      c.fillStyle='#192d3c';c.strokeStyle='#98ebc8';c.lineWidth=2.5;
      c.beginPath();c.ellipse(0,-24,57,49,0,0,TAU);c.fill();c.stroke();
      // Neutral vessel glyph, not a guess about historical hull or propulsion.
      c.beginPath();c.moveTo(-35,-22);c.lineTo(37,-22);c.lineTo(24,-7);c.lineTo(-22,-7);c.closePath();
      c.fillStyle='#bb945f';c.fill();c.strokeStyle='#efd498';c.stroke();
      c.fillStyle='#eed8b0';c.beginPath();c.roundRect(-17,-40,41,15,3);c.fill();
      c.fillStyle='#6b9caf';for(const x of [-11,1,13])c.fillRect(x,-36,6,5);
      c.strokeStyle='#adeadc';c.lineWidth=2.6;for(const q of [1,8]){c.beginPath();c.moveTo(-27,q);c.quadraticCurveTo(-1,q+4,27,q);c.stroke();}
      c.restore();
    }
    function migrationTrain(c,p){
      const [x,y,dir]=p;
      c.save();c.translate(x,y-21);c.scale(dir,1);
      c.fillStyle='#192d3c';c.strokeStyle='#98ebc8';c.lineWidth=2.5;c.beginPath();c.ellipse(0,-20,55,44,0,0,TAU);c.fill();c.stroke();
      c.fillStyle='#e0bb77';c.beginPath();c.roundRect(-34,-44,68,36,9);c.fill();c.strokeStyle='#f2d99c';c.stroke();
      c.fillStyle='#395762';for(const a of [-24,-9,6,21])c.fillRect(a,-37,9,10);
      c.fillStyle='#101a28';for(const a of [-21,20]){c.beginPath();c.arc(a,-9,6,0,TAU);c.fill();}
      c.restore();
    }
    function migrationPaths(c,pr,st,t){
      const legs=st.era.migrationLegs||[], latest=legs.filter(r=>st.local>=r.at-.34).at(-1);
      if(!latest)return;
      // Keep only the immediately preceding completed leg visible behind the current one.
      const past=legs[latest.index-1];
      if(past && st.local>=past.at+past.dur){
        const trail=routeGeometry(past,pr);
        if(trail){
          c.save();c.strokeStyle='#78a69c';c.globalAlpha=.6;c.lineWidth=4;c.setLineDash([8,11]);
          c.stroke(trail.pathTo(1));c.restore();
        }
      }
      const g=routeGeometry(latest,pr); if(!g)return;
      const f=clamp((st.local-latest.at)/latest.dur,0,1), pos=easeInOut(f), p=g.at(pos), a=g.at(0),z=g.at(1);
      const color=latest.transport==='unknown'?'#e6c786':'#91f0ca';
      c.save();c.lineCap='round';c.lineJoin='round';
      c.strokeStyle='rgba(14,35,45,.86)';c.lineWidth=13;c.stroke(g.pathTo(1));
      c.strokeStyle=color;c.globalAlpha=.58;c.lineWidth=3.6;c.setLineDash([8,11]);c.stroke(g.pathTo(1));
      c.globalAlpha=1;c.setLineDash([]);c.lineWidth=6;c.stroke(g.pathTo(pos));
      pinRing(c,a[0],a[1],color,13);
      if(f>=.985 && latest.settled) settlement(c,z[0],z[1],t);
      else pinRing(c,z[0],z[1],color,14);
      // Walkers remain on their supplied ground route; never put them on a sea leg.
      if(latest.transport==='sea')migrationVessel(c,p,t);
      else if(latest.transport==='rail')migrationTrain(c,p);
      else if(latest.transport==='land')migrants(c,p,t,f>.99||f===0,latest.cart,latest.people);
      if((latest.from||latest.to)&&Math.hypot(a[0]-z[0],a[1]-z[1])>85){
        if(latest.from)tag(c,latest.from,a[0],a[1]+24,1,22);
        if(latest.to)tag(c,latest.to,z[0],z[1]+24,1,22);
      }
      c.restore();
    }
    function migrationKey(c,st){
      const beat=Plan.migrationBeatAt(st.era,st.local);if(!beat)return;
      const r=beat.route,vn=tl.lang==='vi';
      const kinds=vn?{land:'Đường bộ',sea:'Đường biển',rail:'Đường sắt',unknown:'Chưa rõ phương tiện'}:
        {land:'Overland',sea:'By sea',rail:'By rail',unknown:'Transport uncertain'};
      const phases=vn?{departure:'Rời đi',travel:'Trên đường',obstacle:'Trở ngại',transfer:'Đổi phương tiện',arrival:'Đến nơi',settlement:'Định cư'}:
        {departure:'Departure',travel:'On the journey',obstacle:'Obstacle',transfer:'Change of transport',arrival:'Arrival',settlement:'Settlement'};
      const head=r?.people?.group||(vn?'Hành trình di cư':'Migration journey'), kind=r?kinds[r.transport]:'';
      const stops=r?[r.from,r.to].filter(Boolean).join(' → '):'';
      const w=Math.min(width-70,480),x=width-w-35,y=tall?353:146, extra=stops&&beat.cue?20:0, h=136+extra;
      const steps=vn?['Rời đi','Hành trình','Đến nơi']:['Departure','Journey','Arrival'];
      const active=beat.phase==='departure'?0:['arrival','settlement'].includes(beat.phase)?2:1;
      c.save();c.fillStyle='rgba(17,34,44,.94)';c.strokeStyle='#8acdb5';c.lineWidth=1.5;c.beginPath();c.roundRect(x,y,w,h,12);c.fill();c.stroke();
      c.beginPath();c.rect(x+12,y,w-24,h);c.clip();
      text(c,head,x+15,y+27,{size:22,weight:800,align:'left',fill:'#b5f4da'});
      text(c,[phases[beat.phase],kind].filter(Boolean).join(' · '),x+15,y+51,{size:18,weight:700,align:'left',fill:'#fff1c5'});
      text(c,stops||beat.cue,x+15,y+72,{size:16,align:'left',fill:'#f3e9d3'});
      if(extra)text(c,beat.cue,x+15,y+91,{size:13,align:'left',fill:'#decba5'});
      steps.forEach((label,i)=>{
        const sw=(w-32)/3,sx=x+15+i*sw;
        c.fillStyle=i===active?'#7be0c1':'#546d76';c.fillRect(sx,y+92+extra,sw-8,3);
        text(c,label,sx,y+111+extra,{size:13,align:'left',fill:i===active?'#b5f4da':'#b9c4c1'});
      });
      if(r)text(c,vn?'Tuyến minh họa · không phải lộ trình chính xác':'Illustrative connection · not a precise itinerary',
        x+15,y+129+extra,{size:13,align:'left',fill:'#c9c7b4'});
      c.restore();
    }
    function settlement(c,x,y,t){
      c.save();c.translate(x,y);pinRing(c,0,0,'#9de0c3',15);
      for(const [a,b] of [[-18,-12],[5,-19],[18,-7]]){
        c.beginPath();c.moveTo(a-7,b);c.lineTo(a,b-8);c.lineTo(a+7,b);c.lineTo(a+7,b+7);c.lineTo(a-7,b+7);c.closePath();
        c.fillStyle='#ffdaa4';c.fill();c.strokeStyle='#354338';c.lineWidth=2;c.stroke();
      }c.restore();
    }
    function mobility(c,route,pr,st,t,i){
      const g=routeGeometry(route,pr); if(!g)return;
      const cue=st.era.proof?.action==='route'?st.era.proof:null;
      const beat=st.era.spotlights?.find(f=>f.routeIndex===i);
      const leg=st.era.tradeFlow?.find(f=>f.routeIndex===i);
      const at=leg?.at??beat?.at??((cue?.at??1.1)+i*.52), age=st.local-at;
      if(age<-.45)return;
      const f=clamp(age/(leg?Math.max(.1,leg.end-leg.at):3.5),0,1),color=['#f4bd61','#80ded1','#d3a5f0'][i%3],a=g.at(0),z=g.at(1);
      c.save();c.lineCap='round';c.lineJoin='round';
      c.strokeStyle='rgba(14,35,45,.72)';c.lineWidth=8;c.stroke(g.pathTo(1));
      c.globalAlpha=.57;c.strokeStyle=color;c.lineWidth=2.7;c.setLineDash([6,11]);c.stroke(g.pathTo(1));
      c.globalAlpha=1;c.setLineDash([]);c.lineWidth=4;c.stroke(g.pathTo(f));pinRing(c,a[0],a[1],color,9);pinRing(c,z[0],z[1],color,11);
      if(leg){
        const p=g.at(easeInOut(f));boxSprite(c,p[0],p[1],color); // one parcel symbol, not a volume estimate
      }else for(let j=0;j<4 && route.transport!=='unknown';j++){const q=age*.30-j*.19;if(q<0)continue;const p=g.at((q%1)*f);boxSprite(c,p[0],p[1],color);}
      if(route.label&&!leg)tag(c,route.label,z[0],z[1]+22,1,19);
      c.restore();
    }
    function tradeLedger(c,st,pr){
      const leg=(st.era.tradeFlow||[]).findLast(r=>st.local>=r.at-.3);
      if(!leg || st.local>leg.end+5)return;
      const vn=tl.lang==='vi', u=clamp((st.local-leg.at)/Math.max(.1,leg.end-leg.at),0,1);
      const panelW=Math.min(tall?width*.83:width*.37,665), panelH=leg.effect&&u>=.99?162:128;
      const anchor=spotlightOf(st)?.anchor, insetLeft=anchor&&pr.P(anchor[0],anchor[1])[0]>width*.56;
      const x=tall?(width-panelW)/2:insetLeft?width-panelW-width*.042:width*.042, y=height*(tall?.137:.228);
      const cap=(value,w)=>{let s=String(value||'');while(s.length>1&&c.measureText(s).width>w)s=s.slice(0,-1);return s===value?s:s.slice(0,-1)+'…';};
      c.save();c.translate(x,y);
      c.fillStyle='#142836f2';c.strokeStyle='#e5bd79';c.lineWidth=2;
      c.beginPath();c.roundRect(0,0,panelW,panelH,14);c.fill();c.stroke();
      text(c,vn?'HÀNH TRÌNH HÀNG HÓA':'COMMODITY JOURNEY',16,25,{align:'left',size:13,weight:800,fill:'#ffd491'});
      c.font='800 27px system-ui';text(c,cap(leg.goods,panelW-32),16,56,{align:'left',size:27,weight:800,fill:'#fff8e7'});
      const left=18,right=panelW-19,bar=83;
      c.strokeStyle='#77929c';c.lineWidth=3;c.beginPath();c.moveTo(left,bar);c.lineTo(right,bar);c.stroke();
      c.strokeStyle='#f5bd61';c.lineWidth=4;c.beginPath();c.moveTo(left,bar);c.lineTo(lerp(left,right,u),bar);c.stroke();
      pinRing(c,left,bar,'#f5bd61',4);pinRing(c,right,bar,u>=.99?'#f5bd61':'#9bb3b9',4);boxSprite(c,lerp(left,right,u),bar, '#f5bd61');
      c.font='600 16px system-ui';
      text(c,cap(leg.from,(panelW-50)*.47),left,110,{align:'left',size:16,weight:600,fill:'#f7edde'});
      text(c,cap(leg.to,(panelW-50)*.47),right,110,{align:'right',size:16,weight:600,fill:'#f7edde'});
      if(u>=.99&&leg.effect){
        c.font='600 15px system-ui';text(c,cap(leg.effect,panelW-34),16,133,{align:'left',size:15,weight:600,fill:'#f9dab2'});
        c.font='400 12px system-ui';text(c,cap((vn?'Nguồn ghi: ':'Listed source: ')+leg.source,panelW-34),16,151,{align:'left',size:12,fill:'#aecdcd'});
      }else if(u>=.99&&leg.handoff)text(c,vn?'Sang chặng kế tiếp':'Handoff to the next leg',panelW/2,121,{size:12,weight:600,fill:'#ffd491'});
      c.restore();
    }
    function citySites(c,st,pr,t){
      const previous=new Set((st.prev?.markers||[]).map(m=>m.name.toLocaleLowerCase()));
      const used=[];
      for(const [i,m] of st.era.markers.entries()){
        const beat=st.era.spotlights?.find(f=>f.markerIndex===i);
        const base=beat?.at??(st.era.proof?.action==='place'&&st.era.proof.index===i?st.era.proof.at:1.4+i*.85);
        const age=st.local-base,k=easeInOut(clamp(age/.52,0,1));if(k<=0)continue;
        const [x,y]=pr.P(m.at[0],m.at[1]);
        if(x<12||x>width-12||y<100||y>height-170)continue;
        const site=m.site||'place', fresh=!previous.has(m.name.toLocaleLowerCase());
        const offsets=[[0,0],[-150,-22],[155,-76],[-148,85],[158,78],[5,-140],[6,142]];
        let [xx,yy]=[x,y];
        for(const [dx,dy] of offsets){
          xx=clamp(x+dx,120,width-120);yy=clamp(y+dy,200,height-230);
          if(used.every(([a,b])=>Math.abs(xx-a)>180||Math.abs(yy-b)>75))break;
        }
        used.push([xx,yy]);
        if(Math.abs(xx-x)+Math.abs(yy-y)>2) {
          c.save();c.strokeStyle='#dbc295';c.lineWidth=2.3;c.globalAlpha=k*.66;
          c.beginPath();c.moveTo(x,y);c.lineTo(xx,y);c.lineTo(xx,yy);c.stroke();pinRing(c,x,y,'#e8cb99',5);c.restore();
        }
        c.save();c.translate(xx,yy);c.scale(k,k);
        if(fresh && age<2.15){c.strokeStyle='#edcf92';c.globalAlpha=(1-age/2.15)*.63;c.lineWidth=3;c.beginPath();c.arc(0,0,22+age*14,0,TAU);c.stroke();c.globalAlpha=1;}
        c.fillStyle='#142c3b';c.strokeStyle='#f7d493';c.lineWidth=2;
        c.beginPath();c.roundRect(-25,-53,50,42,9);c.fill();c.stroke();
        c.strokeStyle='#f2cf8f';c.lineWidth=3.2;c.lineCap='round';c.beginPath();
        if(site==='bridge'){c.moveTo(-16,-23);c.lineTo(16,-23);c.moveTo(-13,-23);c.quadraticCurveTo(0,-48,13,-23);c.moveTo(-10,-23);c.lineTo(-10,-17);c.moveTo(10,-23);c.lineTo(10,-17);}
        else if(site==='port'){c.moveTo(-15,-23);c.lineTo(15,-23);c.moveTo(1,-23);c.lineTo(1,-43);c.lineTo(15,-43);c.lineTo(15,-32);c.moveTo(-12,-18);c.lineTo(12,-18);}
        else if(site==='rail'){c.roundRect(-17,-43,34,19,4);c.moveTo(-11,-24);c.lineTo(-15,-17);c.moveTo(11,-24);c.lineTo(15,-17);c.moveTo(-10,-19);c.lineTo(10,-19);}
        else if(site==='district'){c.rect(-15,-36,10,17);c.rect(-3,-44,10,25);c.rect(9,-32,8,13);}
        else {c.arc(0,-32,7,0,TAU);}
        c.stroke();pinRing(c,0,0,'#e9c084',7);
        if(m.name)tag(c,m.name,0,28,1,21);c.restore();
      }
    }
    function markChange(c,keys,pr,alpha){
      if(!keys.length||alpha<=0)return;
      const p=new Path2D();
      for(const k of new Set(keys))p.addPath(unitPath(k,pr));
      c.save();c.globalAlpha=alpha;
      c.strokeStyle='rgba(33,30,46,.64)';c.lineWidth=9;c.stroke(p);
      c.strokeStyle='#ffe7a2';c.lineWidth=3.5;c.setLineDash([12,7]);c.stroke(p);
      c.restore();
    }

    function drawRoute(c, route, pr, local, t, cue) {
      const start = cue?.at ?? 1.4, grow = clamp((local - start) / (cue ? cue.dur * .84 : 3.2), 0, 1);
      if (grow <= 0) return;
      const pts = route.points.map(p => pr.P(p[0], p[1]));
      const seg = []; let total = 0;
      for (let i = 1; i < pts.length; i++) { const d = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); seg.push(d); total += d; }
      let need = total * easeInOut(grow), head = pts[0], heading = 1, angle = 0;
      const arrow = !route.ship, path = new Path2D();
      path.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < pts.length; i++) {
        const d = seg[i - 1], ang = Math.atan2(pts[i][1] - pts[i - 1][1], pts[i][0] - pts[i - 1][0]);
        if (need >= d) { path.lineTo(pts[i][0], pts[i][1]); need -= d; head = pts[i]; heading = Math.sign(pts[i][0] - pts[i - 1][0]) || heading; angle = ang; }
        else { const f = need / d; head = [lerp(pts[i - 1][0], pts[i][0], f), lerp(pts[i - 1][1], pts[i][1], f)]; heading = Math.sign(pts[i][0] - pts[i - 1][0]) || heading; angle = ang; path.lineTo(head[0], head[1]); break; }
      }
      if (docuOn()) {
        Docu.routeLine(c,path,head,angle,{ship:route.ship,t,color:cue?.dock?'#bfe4ed':'#fff'});
        if(route.ship)Docu.shipIcon(c,head[0],head[1]-(cue?.dock?12:4),cue?.dock?27:19,heading<0?-1:1);
        if(cue?.dock && grow>.56){
          const z=pts.at(-1);
          pinRing(c,z[0],z[1],'#e6c68e',11+2*Math.sin(t*4));
        }
        return;
      }
      if (toon()) {
        c.save(); c.lineCap = 'round'; c.lineJoin = 'round';
        if (arrow) {
          c.strokeStyle = INK; c.lineWidth = 21; c.stroke(path); c.strokeStyle = '#e8343a'; c.lineWidth = 12; c.stroke(path);
          c.strokeStyle = 'rgba(255,255,255,.75)'; c.lineWidth = 3; c.setLineDash([2, 18]); c.lineDashOffset = -t * 30; c.stroke(path); c.setLineDash([]);
          c.translate(head[0], head[1]); c.rotate(angle); c.fillStyle = '#e8343a'; c.strokeStyle = INK; c.lineWidth = 6;
          c.beginPath(); c.moveTo(30, 0); c.lineTo(-14, -26); c.lineTo(-4, 0); c.lineTo(-14, 26); c.closePath(); c.stroke(); c.fill();
        } else { c.strokeStyle = 'rgba(0,50,100,.3)'; c.lineWidth = 10; c.stroke(path); c.strokeStyle = '#fff'; c.lineWidth = 5.5; c.setLineDash([16, 14]); c.lineDashOffset = -t * 26; c.stroke(path); c.setLineDash([]); }
        c.restore();
        if (route.ship) Cart.boat(c, head[0], head[1] - 6, .95, heading < 0 ? -1 : 1, t);
        return;
      }
      c.save(); c.lineCap = 'round'; c.lineJoin = 'round';
      if (arrow) {
        c.strokeStyle = INK; c.lineWidth = 17; c.stroke(path); c.strokeStyle = '#b8322a'; c.lineWidth = 9; c.stroke(path);
        c.strokeStyle = 'rgba(255,230,180,.7)'; c.lineWidth = 2; c.setLineDash([10, 14]); c.lineDashOffset = -t * 30; c.stroke(path); c.setLineDash([]);
        c.translate(head[0], head[1]); c.rotate(angle); c.fillStyle = '#b8322a'; c.strokeStyle = INK; c.lineWidth = 6;
        c.beginPath(); c.moveTo(28, 0); c.lineTo(-14, -25); c.lineTo(-4, 0); c.lineTo(-14, 25); c.closePath(); c.stroke(); c.fill();
      } else { c.setLineDash([2, 15]); c.strokeStyle = 'rgba(244,232,200,.95)'; c.lineWidth = 5.5; c.lineDashOffset = -t * 20; c.stroke(path); }
      c.restore();
      if (route.ship) ship(c, head[0], head[1] - 6, 1.05, heading < 0 ? -1 : 1, t);
    }
    // Chọn chỗ cắm cờ gần trọng tâm sao cho cả chân cột lẫn lá cờ (lệch phải, phía trên) không đè lên ký hiệu địa danh.
    function clearSpot(x, y, spots, fs, k = 100) {
      const tries = [[0, 0], [-1, 0], [1, 0], [0, -1], [0, 1], [-1.6, 0], [1.6, 0], [-1, -1], [1, -1], [-1, 1], [1, 1]].map(([dx, dy]) => [dx * k, dy * k]);
      let best = [x, y], far = -1;
      for (const [dx, dy] of tries) {
        const bx = x + dx, by = y + dy, fx = bx + 75 * fs, fy = by - 72 * fs;
        let d = 1e9;
        for (const [sx, sy] of spots) d = Math.min(d, Math.hypot(sx - bx, (sy - by) * 1.2) / (46 * fs + 20), Math.hypot(sx - fx, (sy - fy) * 1.2) / (92 * fs + 20));
        if (d >= 1) return [bx, by];
        if (d > far) { far = d; best = [bx, by]; }
      }
      return best;
    }

    // ---------- Giao diện ----------
    // Đồng hồ số cơ học: mỗi chữ số lăn như công tơ mét. yearF có thể lẻ khi đang đếm.
    function odometer(c, yearF, slide) {
      const x0 = 44, y0 = 30 - (1 - slide) * 140, cw = 66, ch = 98, gap = 7, cells = 4, tagW = 90;
      const w = 28 + cells * (cw + gap) + tagW, h = ch + 38;
      c.save(); c.translate(x0, y0);
      c.shadowColor = 'rgba(0,0,0,.45)'; c.shadowBlur = 22; c.shadowOffsetY = 9;
      const brass = c.createLinearGradient(0, 0, 0, h); brass.addColorStop(0, '#f1d98d'); brass.addColorStop(.5, '#c99a43'); brass.addColorStop(1, '#8f6422');
      c.fillStyle = brass; c.strokeStyle = INK; c.lineWidth = 4; c.beginPath(); c.roundRect(0, 0, w, h, 16); c.fill(); c.shadowColor = 'transparent'; c.stroke();
      c.strokeStyle = 'rgba(255,245,200,.6)'; c.lineWidth = 2; c.beginPath(); c.roundRect(5, 5, w - 10, h - 10, 12); c.stroke();
      const v = Math.abs(yearF);
      for (let i = 0; i < cells; i++) {
        const pow = Math.pow(10, cells - 1 - i), x = 16 + i * (cw + gap), y = 19;
        c.save(); c.beginPath(); c.roundRect(x, y, cw, ch, 8); c.clip();
        const bg = c.createLinearGradient(0, y, 0, y + ch); bg.addColorStop(0, '#120c08'); bg.addColorStop(.5, '#34261a'); bg.addColorStop(1, '#120c08');
        c.fillStyle = bg; c.fillRect(x, y, cw, ch);
        // công tơ cơ học: chữ số chỉ lăn khi các chữ số thấp hơn chạy qua 9→0
        const base = Math.floor(v / pow), low = v % pow;
        const frac = clamp(low - (pow - 1), 0, 1), show = base > 0 || i === cells - 1;
        if (show) for (const [off, d] of [[0, base % 10], [1, (base + 1) % 10]]) {
          text(c, String(d), x + cw / 2, y + ch / 2 + (off - easeInOut(frac)) * ch * .9 + 27, { size: 80, weight: 700, fill: '#f6ecd0' });
        }
        const gl = c.createLinearGradient(0, y, 0, y + ch); gl.addColorStop(0, 'rgba(255,255,255,.18)'); gl.addColorStop(.5, 'rgba(255,255,255,0)'); gl.addColorStop(.5, 'rgba(0,0,0,.18)'); gl.addColorStop(1, 'rgba(0,0,0,.45)');
        c.fillStyle = gl; c.fillRect(x, y, cw, ch);
        c.restore();
      }
      const tx = 16 + cells * (cw + gap) + 4;
      c.fillStyle = '#1a1009'; c.beginPath(); c.roundRect(tx, 19 + ch / 2 - 30, tagW - 22, 60, 8); c.fill();
      // «BC / AD» theo ngôn ngữ video; chữ dài hơn (v. Chr., apr. J.-C., до н.э.) thì thu nhỏ cho vừa ô
      const era = Plan.strings(tl.lang)[yearF < 0 ? 'bcTag' : 'adTag'];
      c.save(); c.font = `700 32px ${SERIF}`; const w32 = c.measureText(era).width; c.restore();
      const es = w32 > 58 ? Math.max(14, Math.floor(32 * 58 / w32)) : 32;
      text(c, era, tx + (tagW - 22) / 2, 19 + ch / 2 + 11 - (32 - es) * .34, { size: es, weight: 700, fill: GOLD });
      c.restore();
      return { x: x0, y: y0 + h, w, h };
    }
    // Dải băng ghi tên giai đoạn, trượt từ trái vào.
    function ribbon(c, label, x, y, slide, w0) {
      if (slide <= 0) return;
      c.save(); c.translate(x - (1 - slide) * 460, y);
      const shown = label.toUpperCase(), MAXW = tall ? width - 300 : 860;
      let fs = 32; c.font = `700 ${fs}px ${SERIF}`; if ('letterSpacing' in c) c.letterSpacing = '2px';
      let textW = c.measureText(shown).width;
      if (textW + 90 > MAXW) {          // tên dài: thu nhỏ chữ cho vừa dải (dải dài tối đa 860 px), không để tràn ra ngoài khung hình
        fs = Math.max(18, Math.floor(fs * (MAXW - 90) / textW)); c.font = `700 ${fs}px ${SERIF}`; textW = c.measureText(shown).width;
      }
      const tw = Math.min(MAXW, Math.max(w0, textW + 90)), h = 56;
      c.shadowColor = 'rgba(0,0,0,.4)'; c.shadowBlur = 14; c.shadowOffsetY = 6;
      c.fillStyle = NAVY; c.beginPath(); c.moveTo(0, 0); c.lineTo(tw, 0); c.lineTo(tw + 18, h / 2); c.lineTo(tw, h); c.lineTo(0, h); c.lineTo(18, h / 2); c.closePath(); c.fill();
      c.shadowColor = 'transparent'; c.strokeStyle = GOLD; c.lineWidth = 3; c.stroke();
      c.strokeStyle = 'rgba(230,195,106,.5)'; c.lineWidth = 1.2; c.beginPath(); c.moveTo(24, 6); c.lineTo(tw - 6, 6); c.moveTo(24, h - 6); c.lineTo(tw - 6, h - 6); c.stroke();
      c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillStyle = '#f7edd0'; c.fillText(shown, tw / 2 + 4, h / 2 + 2);
      c.restore();
    }
    function population(c, n, x, y, slide) {
      if (!n || slide <= 0) return;
      c.save(); c.globalAlpha = slide; c.translate(x - (1 - slide) * 80, y);
      c.fillStyle = '#f6ecd0'; c.strokeStyle = 'rgba(10,20,34,.85)'; c.lineWidth = 5; c.lineJoin = 'round';
      c.beginPath(); c.arc(14, -22, 7, 0, TAU); c.stroke(); c.fill(); c.beginPath(); c.arc(14, -3, 12, Math.PI, 0); c.stroke(); c.fill();
      text(c, Plan.strings(tl.lang).people(n), 42, 0, { size: 30, weight: 700, style: 'italic', fill: '#f6ecd0', align: 'left', halo: 'rgba(10,20,34,.85)', haloW: 6 });
      c.restore();
    }
    // Đường thời gian mảnh trên đỉnh khung hình: mốc kim cương theo từng giai đoạn chính.
    function rail(c, st, slide) {
      const ms = tl.milestones; if (!ms.length || slide <= 0) return;
      const x0 = tall ? 64 : 560, x1 = tall ? width - 64 : 1590, y = (tall ? 340 : 44) - (1 - slide) * 80, n = ms.length;
      const pos = st.index + clamp(st.local / st.era.dur, 0, 1);
      let k = 0; while (k < n - 1 && pos >= ms[k + 1].era) k++;
      const a = ms[k].era, b = ms[Math.min(k + 1, n - 1)].era, prog = n === 1 ? 1 : (k + (b === a ? 0 : clamp((pos - a) / (b - a), 0, 1))) / (n - 1);
      c.save(); c.lineCap = 'round';
      c.strokeStyle = 'rgba(8,18,30,.7)'; c.lineWidth = 9; c.beginPath(); c.moveTo(x0, y); c.lineTo(x1, y); c.stroke();
      c.strokeStyle = 'rgba(240,226,190,.35)'; c.lineWidth = 3; c.beginPath(); c.moveTo(x0, y); c.lineTo(x1, y); c.stroke();
      c.strokeStyle = GOLD; c.lineWidth = 4; c.beginPath(); c.moveTo(x0, y); c.lineTo(x0 + (x1 - x0) * prog, y); c.stroke();
      ms.forEach((m, i) => {
        const mx = n === 1 ? (x0 + x1) / 2 : x0 + (x1 - x0) * i / (n - 1), on = pos >= m.era;
        c.save(); c.translate(mx, y); c.rotate(Math.PI / 4); c.fillStyle = on ? GOLD : '#51606c'; c.strokeStyle = INK; c.lineWidth = 2.5; c.beginPath(); c.rect(-9, -9, 18, 18); c.fill(); c.stroke(); c.restore();
        text(c, m.label, mx, y + 36, { size: 17, weight: 700, fill: on ? '#f7edd0' : 'rgba(247,237,208,.6)', halo: 'rgba(8,18,30,.85)', haloW: 5 });
      });
      const px = x0 + (x1 - x0) * prog;
      c.fillStyle = '#fff4cf'; c.strokeStyle = INK; c.lineWidth = 3; c.beginPath(); c.arc(px, y, 8 + Math.sin(curT * 4) * 1.2, 0, TAU); c.fill(); c.stroke();
      c.restore();
    }
    // Địa cầu nhỏ (chiếu trực giao) quay về đúng vùng camera đang xem; lãnh thổ hiện tại tô màu.
    function globe(c, cam, era, slide, t) {
      if (slide <= 0) return;
      const R = 92, cx = width - 44 - R - 10, cy = 40 + R + 8 - (1 - slide) * 260, lon0 = cam.lon * DEG, lat0 = clamp(cam.lat, -75, 75) * DEG;
      const sinL = Math.sin(lat0), cosL = Math.cos(lat0);
      const pt = (lon, lat) => {
        const ph = lat * DEG, la = lon * DEG - lon0, cosc = sinL * Math.sin(ph) + cosL * Math.cos(ph) * Math.cos(la);
        let x = R * Math.cos(ph) * Math.sin(la), y = -R * (cosL * Math.sin(ph) - sinL * Math.cos(ph) * Math.cos(la));
        if (cosc < 0) { const m = Math.hypot(x, y) || 1; x = x / m * R; y = y / m * R; }
        return [x, y];
      };
      const facing = bb => { const mlon = (bb[0] + bb[2]) / 2 * DEG - lon0, mlat = (bb[1] + bb[3]) / 2 * DEG; return sinL * Math.sin(mlat) + cosL * Math.cos(mlat) * Math.cos(mlon) > -.35; };
      const pathOf = rings => {
        const p = new Path2D();
        for (const r of rings) {
          if (!facing(r.bb)) continue;
          const n = r.pts.length / 2; let px = 1e9, py = 1e9, drawn = 0;
          for (let i = 0; i < n; i++) {
            const [x, y] = pt(r.pts[2 * i] / 100, r.pts[2 * i + 1] / 100);
            if (i && i < n - 1 && Math.abs(x - px) + Math.abs(y - py) < 1.6) continue;
            drawn ? p.lineTo(x, y) : p.moveTo(x, y); px = x; py = y; drawn++;
          }
          if (drawn > 2) p.closePath();
        }
        return p;
      };
      c.save(); c.translate(cx, cy);
      c.shadowColor = 'rgba(0,0,0,.5)'; c.shadowBlur = 20; c.shadowOffsetY = 8; c.fillStyle = '#0d2f49'; c.beginPath(); c.arc(0, 0, R + 9, 0, TAU); c.fill(); c.shadowColor = 'transparent';
      c.save(); c.beginPath(); c.arc(0, 0, R, 0, TAU); c.clip();
      const sea = c.createRadialGradient(-R * .3, -R * .35, 8, 0, 0, R); sea.addColorStop(0, '#2c7a93'); sea.addColorStop(1, '#0d3350'); c.fillStyle = sea; c.fillRect(-R, -R, R * 2, R * 2);
      const land = new Path2D();
      for (const u of geo.countries) if (u.a3 !== 'ATA') land.addPath(pathOf(u.rings));
      c.fillStyle = '#e4d6b2'; c.fill(land); c.strokeStyle = 'rgba(70,48,26,.8)'; c.lineWidth = .9; c.stroke(land);
      if (era) for (const realm of era.realms) {
        const p = new Path2D();
        for (const k of realm.units.filter(k => !k.startsWith('B:'))) { const u = geo.units.get(k); if (u) p.addPath(pathOf(u.rings)); }
        c.fillStyle = pigment(realm); c.fill(p); c.strokeStyle = GOLD; c.lineWidth = 1.4; c.stroke(p);
        for (const k of realm.units.filter(k => k.startsWith('B:'))) { const b = Geo.parseBlob(k), [x, y] = pt(b.lon, b.lat); c.fillStyle = pigment(realm); c.beginPath(); c.arc(x, y, Math.max(3, b.km / 111 * 1.3), 0, TAU); c.fill(); }
      }
      const sh = c.createRadialGradient(-R * .35, -R * .4, R * .1, 0, 0, R * 1.05); sh.addColorStop(0, 'rgba(255,255,255,.22)'); sh.addColorStop(.6, 'rgba(255,255,255,0)'); sh.addColorStop(1, 'rgba(0,10,30,.5)');
      c.fillStyle = sh; c.fillRect(-R, -R, R * 2, R * 2);
      c.restore();
      c.strokeStyle = '#fff4cf'; c.lineWidth = 2.4; c.beginPath(); c.arc(0, 0, 8 + Math.sin(t * 3) * 1.6, 0, TAU); c.stroke(); c.fillStyle = '#b8322a'; c.beginPath(); c.arc(0, 0, 3.5, 0, TAU); c.fill();
      c.strokeStyle = GOLD; c.lineWidth = 6; c.beginPath(); c.arc(0, 0, R + 4, 0, TAU); c.stroke(); c.strokeStyle = INK; c.lineWidth = 2.5; c.beginPath(); c.arc(0, 0, R + 8, 0, TAU); c.stroke(); c.beginPath(); c.arc(0, 0, R + .5, 0, TAU); c.stroke();
      for (let i = 0; i < 4; i++) { c.save(); c.rotate(i * Math.PI / 2); c.fillStyle = i ? GOLD : '#b8322a'; c.strokeStyle = INK; c.lineWidth = 1.6; c.beginPath(); c.moveTo(0, -R - 18); c.lineTo(5, -R - 6); c.lineTo(-5, -R - 6); c.closePath(); c.fill(); c.stroke(); c.restore(); }
      c.restore();
    }
    // Thẻ lời đọc: tiêu đề nhỏ + câu đang đọc, từng từ sáng lên theo giọng.
    function wrapWords(c, words, maxW) {
      const lines = []; let line = [], w = 0; const space = c.measureText(' ').width;
      for (let i = 0; i < words.length; i++) {
        const ww = c.measureText(words[i].w).width;
        if (line.length && w + space + ww > maxW) { lines.push(line); line = []; w = 0; }
        line.push({ ...words[i], i, width: ww }); w += (line.length > 1 ? space : 0) + ww;
      }
      if (line.length) lines.push(line);
      return lines;
    }
    function captionCard(c, era, sub, slide) {
      if (!sub || slide <= 0) return;
      const w = Math.min(1500, width - 64), x = (width - w) / 2, pad = tall ? 44 : 54, fz = tall ? 40 : 36, lh = tall ? 56 : 50;
      c.save(); c.font = `italic 600 ${fz}px ${SERIF}`; if ('letterSpacing' in c) c.letterSpacing = '0px';
      const lines = wrapWords(c, sub.chunk.words, w - pad * 2 - 150), h = 78 + lines.length * lh + (tall ? 8 : 0), y = height - h - (tall ? 300 : 34) + (1 - slide) * (h + 80 + (tall ? 300 : 0));
      c.shadowColor = 'rgba(0,0,0,.5)'; c.shadowBlur = 28; c.shadowOffsetY = 12;
      const g = c.createLinearGradient(0, y, 0, y + h); g.addColorStop(0, '#f4ead0'); g.addColorStop(1, '#e3d3a8');
      c.fillStyle = g; c.beginPath(); c.roundRect(x, y, w, h, 10); c.fill(); c.shadowColor = 'transparent';
      c.save(); c.beginPath(); c.roundRect(x, y, w, h, 10); c.clip(); c.globalAlpha = .05; c.fillStyle = grain; c.fillRect(x, y, w, h); c.restore();
      c.strokeStyle = INK; c.lineWidth = 4; c.beginPath(); c.roundRect(x, y, w, h, 10); c.stroke();
      c.strokeStyle = GOLD_DEEP; c.lineWidth = 1.6; c.beginPath(); c.roundRect(x + 8, y + 8, w - 16, h - 16, 6); c.stroke();
      const main = era.realms.find(r => r.face) || era.realms[0];
      c.save(); c.translate(x + 40, y + h / 2 - 34); c.beginPath(); c.roundRect(0, 0, 92, 68, 5); c.save(); c.clip();
      if (main) fillFlag(c, main, { x: 0, y: 0, w: 92, h: 68, cx: 46, cy: 34 }); else { c.fillStyle = '#3d6e91'; c.fillRect(0, 0, 92, 68); }
      const gl = c.createLinearGradient(0, 0, 0, 68); gl.addColorStop(0, 'rgba(255,255,255,.25)'); gl.addColorStop(1, 'rgba(0,0,0,.2)'); c.fillStyle = gl; c.fillRect(0, 0, 92, 68); c.restore();
      c.strokeStyle = INK; c.lineWidth = 3.4; c.stroke(); c.restore();
      const tx = x + pad + 130;
      if (era.caption) text(c, era.caption.toUpperCase().slice(0, 90), tx, y + 38, { size: 17, weight: 700, fill: GOLD_DEEP, align: 'left', spacing: 2.4 });
      c.font = `italic 600 ${fz}px ${SERIF}`; if ('letterSpacing' in c) c.letterSpacing = '0px'; c.textBaseline = 'alphabetic'; c.textAlign = 'left';
      const space = c.measureText(' ').width, a = easeOut(sub.entered);
      lines.forEach((line, li) => {
        let px = tx; const py = y + 90 + li * lh;
        for (const word of line) {
          const spoken = word.i < sub.done, current = word.i === sub.done;
          c.globalAlpha = (spoken || current ? 1 : .42) * a;
          c.fillStyle = spoken ? INK : current ? '#9d2b1f' : '#4a3318';
          c.fillText(word.w, px, py - (current ? 2 * Math.sin(sub.within * Math.PI) : 0));
          if (current) { c.fillStyle = 'rgba(157,43,31,.7)'; c.fillRect(px, py + 6, word.width * sub.within, 3); }
          px += word.width + space;
        }
      });
      c.restore();
    }
    // Phủ nhẹ: thớ giấy toàn khung + tối viền, để cả khung hình có chất in ấn.
    function finish(c) {
      c.save(); c.globalAlpha = .02; c.globalCompositeOperation = 'overlay'; c.fillStyle = grain; c.fillRect(0, 0, width, height); c.restore();
      const g = c.createRadialGradient(width / 2, height / 2, height * .42, width / 2, height / 2, height * 1.05); g.addColorStop(0, 'rgba(8,14,28,0)'); g.addColorStop(1, 'rgba(8,14,28,.5)'); c.fillStyle = g; c.fillRect(0, 0, width, height);
    }
    // Hoa văn la bàn (màn hình mở đầu / kết).
    function compass(c, x, y, r, rot, alpha = 1) {
      c.save(); c.globalAlpha *= alpha; c.translate(x, y); c.rotate(rot); c.lineJoin = 'round';
      c.strokeStyle = GOLD; c.lineWidth = 3; c.beginPath(); c.arc(0, 0, r, 0, TAU); c.stroke(); c.lineWidth = 1.5; c.beginPath(); c.arc(0, 0, r * .86, 0, TAU); c.stroke();
      for (let i = 0; i < 16; i++) {
        const long = i % 4 === 0, mid = i % 2 === 0, len = long ? r * .98 : mid ? r * .66 : r * .44, wd = long ? r * .12 : r * .07;
        c.save(); c.rotate(i * Math.PI / 8); c.fillStyle = long ? (i === 0 ? '#b8322a' : GOLD) : 'rgba(244,232,200,.8)'; c.strokeStyle = 'rgba(8,18,30,.9)'; c.lineWidth = 1.6;
        c.beginPath(); c.moveTo(0, -len); c.lineTo(wd, -wd); c.lineTo(0, 0); c.lineTo(-wd, -wd); c.closePath(); c.fill(); c.stroke(); c.restore();
      }
      c.restore();
    }

    // Đôi mắt thế lực: đặt ở trọng tâm phần lớn nhất; nhích sang bên nếu đè lên ký hiệu địa danh.
    function eyeSpot(x, y, spots, R) {
      const step = R * 2.4, tries = [[0, 0], [0, -1], [0, 1], [-1, 0], [1, 0], [-1, -1], [1, -1], [-1, 1], [1, 1]];
      let best = [x, y], far = -1;
      for (const [dx, dy] of tries) {
        const bx = x + dx * step, by = y + dy * step; let d = 1e9;
        for (const [sx, sy] of spots) d = Math.min(d, Math.hypot(sx - bx, (sy - by) * 1.1));
        if (d >= R * 2.6 + 34) return [bx, by];
        if (d > far) { far = d; best = [bx, by]; }
      }
      return best;
    }
    // Biểu cảm theo sự kiện: mất ≥ 20% vùng so với giai đoạn trước -> choáng (đổ mồ hôi); mở rộng mạnh -> cười lớn; còn lại theo mood kịch bản.
    function reaction(r, idx) {
      const prev = idx > 0 ? tl.eras[idx - 1] : null, was = prev && (prev.realms || []).find(x => x.name === r.name);
      if (was && was.units.length >= 3) {
        const a = was.units.length, n = r.units.length;
        if (n <= a * .8) return 'shock';
        if (n >= a * 1.3 + 1) return 'happy';
      }
      return r.mood;
    }
    // Điểm THOÁNG nhất bên trong lãnh thổ (xa mép nhất), chỉ xét trong vùng nhìn thấy của nửa ảnh; né một vòng tròn nếu cần. Cắt tỉa: chỉ tính đầy đủ khi điểm có thể hơn kỷ lục hiện tại.
    function roomySpot(c, r, pr, vis, avoid) {
      const all = new Path2D();
      for (const k of r.units) if (!k.startsWith('B:')) all.addPath(unitPath(k, pr));
      const inside = (x, y) => c.isPointInPath(all, x, y), DIRS = 14;
      const ok = (x, y, d) => { for (let k = 0; k < DIRS; k++) { const a = k / DIRS * TAU; if (!inside(x + Math.cos(a) * d, y + Math.sin(a) * d)) return false; } return true; };
      const b = boxOf(r.units, pr); if (!b) return null;
      const x0 = Math.max(b.x, vis[0]), y0 = Math.max(b.y, vis[1]), x1 = Math.min(b.x + b.w, vis[2]), y1 = Math.min(b.y + b.h, vis[3]);
      if (x1 <= x0 || y1 <= y0) return null;
      const avoids = avoid ? [].concat(avoid) : [], sx = Math.max(8, (x1 - x0) / 24), sy = Math.max(8, (y1 - y0) / 30), mx = (x0 + x1) / 2, my = (y0 + y1) / 2, K = .2; let best = null;
      for (let y = y0; y <= y1; y += sy) for (let x = x0; x <= x1; x += sx) {
        if (avoid && avoids.some(a => Math.hypot((x - a.x) * .8, y - a.y) < a.r)) continue;
        if (!inside(x, y)) continue;
        const pen = K * Math.hypot(x - mx, y - my), need = best ? best.score + pen + 6 : 8;
        if (best && !ok(x, y, need)) continue;
        let rho = best ? need : 0;
        for (let d = best ? need + 6 : 8; d <= 240 && ok(x, y, d); d += 6) rho = d;
        if (!best || rho - pen > best.score) best = { x, y, rho, score: rho - pen };
      }
      return best;
    }
    // Mặt to vẽ thẳng lên lãnh thổ của thế lực pop (ảnh bìa): mắt, lông mày, má hồng, miệng theo mood; đặt ở chỗ thoáng nhất của phần bản đồ nhìn thấy; không kèm tên.
    function popFace(c, r, pr, spots, t, opts) {
      const pop = opts.pops ? opts.pops[r.name] : opts.pop && r.name === opts.pop.name ? opts.pop : null;
      if (!pop || !r.units.length) return;
      const vis = pop.vis || [0, 0, width, height]; let spot = roomySpot(c, r, pr, vis, null);
      if (!spot) {   // lãnh thổ quá nhỏ để lấy điểm thoáng: đặt mặt ở trọng tâm đơn vị lớn nhất
        const k0 = bigUnit(r.units), cl0 = k0 && centroidOf(k0); if (!cl0) return;
        const [x0, y0] = pr.P(cl0[0], cl0[1]); if (x0 < vis[0] || x0 > vis[2] || y0 < vis[1] || y0 > vis[3]) return;
        spot = { x: x0, y: y0, rho: 0 };
      }
      const bx = boxOf(r.units, pr), fit = bx ? Math.min(Math.sqrt(bx.w * bx.h) * .17, Math.min(bx.w, bx.h) * .22) : 0;
      const R = clamp(Math.max(spot.rho / 1.35, fit), pop.minR || 30, pop.maxR || 110);
      spot.x = clamp(spot.x, vis[0] + R * 2.1, vis[2] - R * 2.1); spot.y = clamp(spot.y, vis[1] + R * 1.5, vis[3] - R * 2);
      if (pop.star) popStar(c, r, pr, vis, spot.x, spot.y, R);
      Cart.eyes(c, spot.x, spot.y, R, { mood: pop.mood, t: pop.t == null ? 1.3 : pop.t, seed: seedOf(r.name), k: 1, lid: pop.color });
    }
    // Quốc kỳ Việt Nam: sao vàng 5 cánh trên nền đỏ, đặt chỗ thoáng nhất còn lại (cách xa khuôn mặt).
    const isVietnam = name => /\b(vietnam|viet nam|dai nam|dai viet)\b/.test(String(name || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/gi, 'd').toLowerCase());
    function popStar(c, r, pr, vis, fx, fy, fR) {
      const best = roomySpot(c, r, pr, vis, { x: fx, y: fy, r: fR * 1.7 });
      if (!best || best.rho < 12) return;
      starSpot = { x: best.x, y: best.y, R: clamp(best.rho * .95, 20, fR * 1.4) };   // vẽ sau cùng (sau lớp tối viền) để sao luôn vàng chói
    }
    let starSpot = null;
    function drawStar(c, { x, y, R }) {
      c.save(); c.lineJoin = 'round';
      c.beginPath(); for (let k = 0; k < 10; k++) { const rr = k % 2 ? R * .382 : R, a = -Math.PI / 2 + k / 10 * TAU; c.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); } c.closePath();
      c.shadowColor = 'rgba(255,240,80,.95)'; c.shadowBlur = 22; c.fillStyle = '#ffee00'; c.fill(); c.shadowColor = 'transparent';
      c.strokeStyle = INK; c.lineWidth = Math.max(4, R * .16); c.stroke();
      c.restore();
    }
    // ---------- Không khí riêng theo dạng chủ đề ----------
    // Mỗi dạng video có "gương mặt" riêng ngoài khung bản đồ: Chiến tranh tối viền + tàn lửa + khói; Khám phá lưới hải đồ + la bàn; Cổ đại sắc cát nắng + bụi;
    // Triều đại khung vàng + cánh hoa; Đế chế sóng lan từ kinh đô; Độc lập từ xám u ám sang rực rỡ + pháo giấy. Vẽ trên lớp bản đồ, dưới giao diện (thanh thời gian, năm, cuộn chữ).
    const hash01 = (i, k) => { const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };
    function edgeShade(c, rgb, a) {
      const g = c.createRadialGradient(width / 2, height * .5, height * .3, width / 2, height * .5, height * 1.0);
      g.addColorStop(0, `rgba(${rgb},0)`); g.addColorStop(1, `rgba(${rgb},${a})`); c.fillStyle = g; c.fillRect(0, 0, width, height);
    }
    function compassRose(c, x, y, R, t) {
      c.save(); c.translate(x, y); c.rotate(Math.sin(t * .5) * .06); c.lineJoin = 'round';
      c.fillStyle = 'rgba(241,230,200,.82)'; c.strokeStyle = INK; c.lineWidth = 5; c.beginPath(); c.arc(0, 0, R * .9, 0, TAU); c.fill(); c.stroke();
      c.lineWidth = 3; c.beginPath(); c.arc(0, 0, R * .72, 0, TAU); c.stroke();
      for (let k = 0; k < 16; k++) {
        const a = -Math.PI / 2 + k * TAU / 16, long = k % 4 === 0, mid = k % 2 === 0, rr = long ? R * 1.12 : mid ? R * .78 : R * .5, w = long ? .17 : .12;
        c.beginPath(); c.moveTo(Math.cos(a - w) * R * .16, Math.sin(a - w) * R * .16); c.lineTo(Math.cos(a) * rr, Math.sin(a) * rr); c.lineTo(Math.cos(a + w) * R * .16, Math.sin(a + w) * R * .16); c.closePath();
        c.fillStyle = long ? (k === 0 ? '#c0392b' : GOLD_DEEP) : mid ? '#b99a5a' : '#d8c590'; c.fill(); if (long) { c.lineWidth = 3; c.stroke(); }
      }
      c.fillStyle = INK; c.beginPath(); c.arc(0, 0, R * .1, 0, TAU); c.fill();
      c.font = `900 ${Math.round(R * .42)}px "MapLabel",sans-serif`; c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineWidth = 6; c.strokeStyle = PAPER; c.fillStyle = INK; c.strokeText('N', 0, -R * 1.42); c.fillText('N', 0, -R * 1.42);
      c.restore();
    }
    function kindLook(c, st, pr, t) {
      const kind = tl && tl.kind; if (!kind || kind === 'country' || !st.era || st.phase === 'intro') return;
      const W = width, H = height, local = st.local, idx = st.index || 0, n = Math.max(1, tl.eras.length), p = n > 1 ? idx / (n - 1) : 1, era = st.era;
      const fight = (era.markers || []).some(m => m.type === 'battle') || era.icon === 'swords';
      c.save();
      if (kind === 'war') {
        edgeShade(c, '35,5,5', fight ? .62 : .42);
        c.fillStyle = `rgba(120,20,10,${fight ? .09 : .04})`; c.fillRect(0, 0, W, H);
        c.globalCompositeOperation = 'source-over';
        for (let i = 0; i < 5; i++) {      // khói trôi dọc đáy khung
          const x = ((i * 470 + t * (14 + i * 4)) % (W + 600)) - 300, y = H - 150 + Math.sin(t * .4 + i) * 22 - (i % 2) * 70, r = 190 + (i % 3) * 50;
          const g = c.createRadialGradient(x, y, 10, x, y, r); g.addColorStop(0, `rgba(25,22,22,${fight ? .30 : .18})`); g.addColorStop(1, 'rgba(25,22,22,0)'); c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2);
        }
        c.globalCompositeOperation = 'lighter';
        for (let i = 0; i < (fight ? 54 : 26); i++) {   // tàn lửa bay lên
          const sp = 55 + hash01(i, 2) * 110, y = H + 20 - ((t * sp + hash01(i, 3) * (H + 80)) % (H + 80)), x = hash01(i, 1) * W + Math.sin(t * .9 + i * 1.7) * 34, r = 1.6 + hash01(i, 4) * 3.4, a = (.25 + .5 * hash01(i, 5)) * clamp(y / H + .15, 0, 1);
          c.fillStyle = `rgba(255,${130 + Math.floor(hash01(i, 6) * 90)},40,${a})`; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill();
        }
      } else if (kind === 'explore') {
        edgeShade(c, '95,60,20', .30);
        const cam = pr.cam, step = cam.span > 150 ? 30 : cam.span > 60 ? 10 : cam.span > 28 ? 5 : 2;
        c.strokeStyle = 'rgba(255,255,255,.26)'; c.lineWidth = 2.5; c.setLineDash([16, 12]);
        for (let lo = Math.ceil((cam.lon - cam.span * .7) / step) * step; lo <= cam.lon + cam.span * .7; lo += step) { const [x] = pr.P(lo, cam.lat); c.beginPath(); c.moveTo(x, 0); c.lineTo(x, H); c.stroke(); }
        for (let la = Math.ceil(clamp(cam.lat - cam.span * .6, -80, 80) / step) * step; la <= Math.min(80, cam.lat + cam.span * .6); la += step) { const [, y] = pr.P(cam.lon, la); c.beginPath(); c.moveTo(0, y); c.lineTo(W, y); c.stroke(); }
        c.setLineDash([]);
        compassRose(c, 150, 770, 62, t);
      } else if (kind === 'ancient') {
        c.fillStyle = 'rgba(232,160,60,.26)'; c.fillRect(0, 0, W, H);
        edgeShade(c, '110,55,15', .55);
        c.globalCompositeOperation = 'lighter';
        const g = c.createRadialGradient(W * .9, H * .08, 20, W * .9, H * .08, 620); g.addColorStop(0, 'rgba(255,225,140,.34)'); g.addColorStop(1, 'rgba(255,225,140,0)'); c.fillStyle = g; c.fillRect(0, 0, W, H);
        for (let i = 0; i < 36; i++) { const x = ((hash01(i, 1) * W + t * (18 + hash01(i, 2) * 30)) % (W + 40)) - 20, y = 140 + hash01(i, 3) * (H - 260) + Math.sin(t * .7 + i) * 14; c.fillStyle = `rgba(255,236,170,${.12 + hash01(i, 4) * .22})`; c.beginPath(); c.arc(x, y, 1.6 + hash01(i, 5) * 2.8, 0, TAU); c.fill(); }
      } else if (kind === 'dynasty') {
        edgeShade(c, '90,35,10', .26);
        c.globalCompositeOperation = 'source-over';
        for (let i = 0; i < 20; i++) {      // cánh hoa rơi
          const sp = 38 + hash01(i, 2) * 40, y = ((t * sp + hash01(i, 3) * (H + 100)) % (H + 100)) - 50, x = hash01(i, 1) * W + Math.sin(t * .8 + i * 2.1) * 60;
          c.save(); c.translate(x, y); c.rotate(t * (.6 + hash01(i, 6)) + i); c.fillStyle = `rgba(255,${170 + Math.floor(hash01(i, 7) * 50)},190,.62)`; c.beginPath(); c.ellipse(0, 0, 9, 5, 0, 0, TAU); c.fill(); c.restore();
        }
        c.lineJoin = 'round';
        c.strokeStyle = GOLD_DEEP; c.lineWidth = 12; c.strokeRect(46, 46, W - 92, H - 92);      // khung lùi vào ~46px vì Ken Burns phóng 3.5% cắt mất mép
        c.strokeStyle = GOLD; c.lineWidth = 5; c.strokeRect(58, 58, W - 116, H - 116);
        for (const [x, y] of [[58, 58], [W - 58, 58], [58, H - 58], [W - 58, H - 58]]) { c.save(); c.translate(x, y); c.rotate(Math.PI / 4); c.fillStyle = GOLD; c.strokeStyle = INK; c.lineWidth = 4; c.fillRect(-15, -15, 30, 30); c.strokeRect(-15, -15, 30, 30); c.restore(); }
      } else if (kind === 'empire') {
        edgeShade(c, '45,15,70', .34);
        const cap = (era.markers || []).find(m => m.type === 'capital') || (era.markers || [])[0], k0 = GROW_DELAY + GROW + 1.8;
        let cx = W / 2, cy = CY; if (cap) [cx, cy] = pr.P(cap.at[0], cap.at[1]);
        if (local < k0) for (let i = 0; i < 3; i++) {      // sóng uy quyền lan ra từ kinh đô khi bước sang giai đoạn mới
          const q = clamp((local - i * .35) / (k0 - 1), 0, 1); if (q <= 0 || q >= 1) continue;
          c.strokeStyle = `rgba(255,215,90,${(1 - q) * .7})`; c.lineWidth = 10 * (1 - q) + 2; c.beginPath(); c.arc(cx, cy, easeOut(q) * W * .42, 0, TAU); c.stroke();
        }
      } else if (kind === 'independence') {
        const dull = 1 - p;      // đầu video xám, u ám (bị đô hộ) → cuối rực rỡ (độc lập)
        if (dull > .02) {
          c.globalCompositeOperation = 'saturation'; c.fillStyle = `rgba(128,128,128,${dull * .72})`; c.fillRect(0, 0, W, H);
          c.globalCompositeOperation = 'source-over'; c.fillStyle = `rgba(35,40,70,${dull * .22})`; c.fillRect(0, 0, W, H); edgeShade(c, '10,12,30', dull * .5);
        }
        if (p > .55) {
          const f = clamp((p - .55) / .45, 0, 1), main = (era.realms || []).find(r => r.face) || (era.realms || [])[0], cols = main && main.colors && main.colors.length ? [...main.colors, '#ffffff', GOLD] : ['#ffd23f', '#ff4d4d', '#ffffff'];
          c.globalCompositeOperation = 'lighter';
          const g = c.createRadialGradient(W / 2, -80, 40, W / 2, -80, 900); g.addColorStop(0, `rgba(255,230,150,${.38 * f})`); g.addColorStop(1, 'rgba(255,230,150,0)'); c.fillStyle = g; c.fillRect(0, 0, W, H);
          c.globalCompositeOperation = 'source-over';
          for (let i = 0; i < Math.round(46 * f); i++) {      // pháo giấy màu cờ
            const sp = 90 + hash01(i, 2) * 120, y = ((t * sp + hash01(i, 3) * (H + 80)) % (H + 80)) - 40, x = hash01(i, 1) * W + Math.sin(t * 1.2 + i) * 40;
            c.save(); c.translate(x, y); c.rotate(t * 2 + i); c.fillStyle = cols[i % cols.length]; c.fillRect(-7, -3.5, 14, 7); c.restore();
          }
        }
      }
      c.restore();
    }
    // Vị trí mặt/tên thế lực: mặc định ở trọng tâm đơn vị lớn nhất (nhích tránh ký hiệu). Nhưng nếu điểm đó nằm NGOÀI lãnh thổ, ngoài khung hình, hoặc đè lên thanh thời gian/năm ở trên và cuộn chữ ở dưới
    // (camera bám chiến trường nên trọng tâm của nước ở xa có thể ra khỏi màn hình) -> chuyển vào chỗ thoáng nhất của phần lãnh thổ đang nhìn thấy, và thu nhỏ mặt cho vừa lãnh thổ.
    function faceSpot(c, r, pr, spots, x, y, R) {
      const vis = [70, 340, width - 70, height - 240], [ax, ay] = eyeSpot(x, y, spots, R);
      const all = new Path2D(); for (const k of r.units) if (!k.startsWith('B:')) all.addPath(unitPath(k, pr));
      const fits = ax >= vis[0] + R && ax <= vis[2] - R && ay >= vis[1] + R && ay <= vis[3] - R * 2.2 && c.isPointInPath(all, ax, ay);
      if (fits) return [ax, ay, R];
      const keep = pad => spots.flatMap(([sx, sy]) => [{ x: sx, y: sy, r: 52 + pad }, { x: sx, y: sy + 38, r: 46 + pad }]);   // ký hiệu địa danh + tên của nó (nằm ngay dưới) — không để mặt/tên thế lực đè lên
      const lw = R2 => (r.name || '').length * 7.2 * clamp(R2 * .62, 15, 28) / 22 + 20;
      const hits = (x, y, R2) => spots.some(([sx, sy]) => (Math.abs(sx - x) < R2 * 2.2 + 26 && Math.abs(sy - y) < R2 * 1.5 + 26) || (Math.abs(sx - x) < lw(R2) && Math.abs(sy - (y + R2 * 2.7)) < 34));
      let out = null;
      for (const pad of [0, 50, 110]) {
        const sp = roomySpot(c, r, pr, vis, keep(pad)); if (!sp || sp.rho < 18) continue;
        const R2 = clamp(sp.rho / 1.9, Math.min(28, R), R), x2 = clamp(sp.x, vis[0] + R2 * 1.7, vis[2] - R2 * 1.7), y2 = clamp(sp.y, vis[1] + R2, vis[3] + 20 - R2 * 2.7);
        out = [x2, y2, R2]; if (!hits(x2, y2, R2)) return out;
      }
      if (out) return out;
      const sp = roomySpot(c, r, pr, vis, null);
      if (!sp) return [clamp(ax, vis[0] + R, vis[2] - R), clamp(ay, vis[1] + R, vis[3] - R * 2.2), R];
      const R2 = clamp(sp.rho / 1.9, Math.min(28, R), R);
      return [clamp(sp.x, vis[0] + R2 * 1.7, vis[2] - R2 * 1.7), clamp(sp.y, vis[1] + R2, vis[3] + 20 - R2 * 2.7), R2];
    }
    function toonRealm(c, r, pr, spots, local, t, opts, idx = 0) {
      if ((opts.pop || opts.pops) && opts.clean) { if (!opts.noFace) popFace(c, r, pr, spots, t, opts); return; }
      if (!r.units.length || opts.clean) return;
      const key2 = bigUnit(r.units), cl = key2 && centroidOf(key2), b = boxOf(r.units, pr);
      if (!cl || !b) return;
      const [x, y] = pr.P(cl[0], cl[1]), ub = boxOf([key2], pr) || b, R = clamp(Math.sqrt(ub.w * ub.h * .5 + b.w * b.h * .5) * .19, 14, 74), k = (local - GROW_DELAY - GROW * .45) / .6;
      if (k <= 0) return;
      const [ax, ay, R2] = faceSpot(c, r, pr, spots, x, y, R), cols = r.colors && r.colors.length ? r.colors : [r.color];
      if (r.face) Cart.eyes(c, ax, ay, R2, { mood: reaction(r, idx), t, seed: seedOf(r.name), k: Cart.easeBack(k), lid: cols[0] });
      if (r.name && Math.min(b.w, b.h) > 60 && R2 >= 18 && k > .7) { c.save(); c.globalAlpha *= clamp((k - .7) / .3, 0, 1); Cart.label(c, r.name, ax, ay + R2 * 2.7, clamp(R2 * .62, 15, 28)); c.restore(); }
    }
    // Biển ngả xám xanh ở giai đoạn có trận đánh (chuyển mượt khi sang giai đoạn mới).
    const warOf = e => e && (e.markers || []).some(m => m.type === 'battle') ? .6 : 0;
    function toonTone(st) { const b = tl && tl.kind === 'war' ? .35 : 0; return Math.max(b, lerp(st.prev ? warOf(st.prev) : warOf(st.era), warOf(st.era), easeOut(clamp(st.local / 1.2, 0, 1)))); }
    function toonHud(c, st, t) {
      const S = Plan.strings(tl.lang), outro = st.phase === 'outro', local = st.local, era = st.era, ms = tl.milestones, n = ms.length;
      const pos = outro ? tl.eras.length : st.index + clamp(local / era.dur, 0, 1), top = outro ? 1 : easeOut(local / .8);
      let k = 0; while (k < n - 1 && pos >= ms[k + 1].era) k++;
      const a = n ? ms[k].era : 0, b = n ? ms[Math.min(k + 1, n - 1)].era : 0, prog = n <= 1 ? 1 : (k + (b === a ? 0 : clamp((pos - a) / (b - a), 0, 1))) / (n - 1);
      Cart.timeline(c, { ms, pos, prog, slide: top, t, durOf: i => (tl.eras[i] || {}).dur || 6, startLabel: tl.eras[0] ? tl.eras[0].label : '', ...(tall ? { x0: 120, x1: width - 90 } : {}) });
      const counters = Plan.counterAt(st), yr = Math.round(counters.year == null ? era.year : counters.year), pop = clamp((local - 1.3) / .6, 0, 1);
      Cart.year(c, Math.abs(yr), yr < 0 ? S.bcTag : yr < 1000 ? S.adTag : '', width / 2, 246, { size: 150, pop: pop >= 1 ? 0 : pop, slide: top });
      Cart.population(c, counters.pop, S.est, { en: ',', de: '.' }[tl.lang] || ' ', width / 2, 306, outro ? 1 : easeOut((local - .45) / .6));
      const main = era.realms.find(r => r.face) || era.realms[0], flag = main ? (cc, box) => fillFlag(cc, main, box) : null;
      const bw = tall ? width - 40 : 1180, maxW = bw - (34 + 30 + (flag ? 126 : 6)) - (34 + 36 + (outro ? 70 : 0));
      let title, lines, slide;
      if (outro) { title = S.fav.toLocaleUpperCase(tl.lang); lines = Cart.wrap(c, S.favSub, maxW, 30, 700, Cart.TEXT, 1); slide = clamp((st.p - .02) / .25, 0, 1); }
      else { title = String(era.title || '').toLocaleUpperCase(tl.lang); lines = Cart.wrap(c, era.caption, maxW, 30, 700, Cart.TEXT, 2); slide = clamp((local - .3) / .5, 0, 1) * clamp((era.dur - local) / .3, 0, 1); }
      Cart.scroll(c, width, height, { cx: width / 2, bottom: height - (tall ? 300 : 20), w: bw, title, lines, flag, slide, arrow: outro ? 1 : 0, t });
      if (outro) Cart.subscribe(c, width, S.sub.toLocaleUpperCase(tl.lang), clamp((st.p - .12) / .3, 0, 1), t);
    }
    // Cảnh minh hoạ có người chèn giữa giai đoạn: khung ảnh nảy ra giữa màn hình, bản đồ tối đi phía sau.
    function toonCutaway(c, st, t) {
      const cut = st.era && st.era.cut;
      if (!cut || !Scenes) return;
      const u = (st.local - cut.at) / cut.dur;
      const ph = photos[st.index], art = ph ? (cc,w,h)=>{
        const k=Math.max(w/ph.w,h/ph.h);
        cc.drawImage(ph.cv,(w-ph.w*k)*.5,(h-ph.h*k)*.5,ph.w*k,ph.h*k);
      } : null;   // có ảnh thật cho giai đoạn này thì thay cảnh vẽ tay
      if (cut.editorial) {
        const label=({vi:'HÌNH MINH HỌA',en:'ILLUSTRATION',fr:'ILLUSTRATION',de:'ILLUSTRATION',ru:'ИЛЛЮСТРАЦИЯ'})[tl.lang] || 'ILLUSTRATION';
        const seed=Array.from(st.era.title||'').reduce((n,ch)=>(n*31+ch.codePointAt(0))%32761,0);
        const look=st.era.historyLook?.body;
        return Scenes.featurePanel(c,{kind:cut.kind,u,t,screenW:width,screenH:height,style:tl.theme,label,art,inset:cut.inset,layout:cut.layout,
          info:{seed,gift:cut.gift,style:look==='fitted'?'coat':look==='longrobe'?'robe':look==='draped'?'draped':undefined}});
        return;
      }
      if (u > 0 && u < 1) Scenes.panel(c, { kind: cut.kind, u, t, shout: cut.shout, cx: width / 2, cy: tall ? 960 : 618, w: tall ? width - 110 : 1400, h: tall ? 760 : 540, screenW: width, screenH: height, art });
    }
    // Chữ dán «BOOM!» / «LAND HO!» bật ra cạnh ký hiệu trận đánh / tàu đến (tín hiệu lấy từ Plan.cuesOf).
    function toonStickers(c, st, pr, t) {
      if (tl.stickerCues === undefined) tl.stickerCues = Plan.cuesOf(tl).filter(q => q.kind === 'sticker');
      for (const q of tl.stickerCues) {
        if (q.era !== st.index) continue;
        const m = st.era.markers[q.marker], age = t - q.t, k = clamp(age / .32, 0, 1), fade = clamp((q.dur - age) / .3, 0, 1);
        if (!m || age < 0 || fade <= 0) continue;
        const [mx, my] = pr.P(m.at[0], m.at[1]);
        const x = clamp(mx + 170, 330, width - 330), y = clamp(my - 130, 400, height - 330);
        c.save(); c.globalAlpha = fade; Cart.sticker(c, q.text, x, y, { k, rot: -.08, size: 84, t }); c.restore();
      }
    }
    function toonIntro(c, st, t) {
      const S = Plan.strings(tl.lang), p = st.p, fade = clamp(1 - (p - .76) / .24, 0, 1), out = 1 - easeOut(clamp((p - .76) / .24, 0, 1));   // chữ nhiều lớp: thoát bằng thu nhỏ, không mờ dần (mờ làm lộ các lớp viền)
      c.save();
      const vg = c.createRadialGradient(width / 2, height * .45, 140, width / 2, height * .45, width * .7); vg.addColorStop(0, `rgba(0,50,110,${.34 * fade})`); vg.addColorStop(1, `rgba(0,40,90,${.08 * fade})`);
      c.fillStyle = vg; c.fillRect(0, 0, width, height);
      const fit = Cart.layout(c, tl.title, tall ? width - 120 : 1640, { maxLines: tall ? 4 : 3, maxSize: 160 }), size = fit.size, lh = Math.round(size * 1.06), n = fit.lines.length, y0 = height * .4 - (n - 1) * lh / 2 + size * .3;
      fit.lines.forEach((ln, i) => {
        const kk = Cart.easeBack(clamp(p / .15 - i * .25, 0, 1)); if (kk <= 0) return;
        const g = Cart.pink(c, -size * .8, size * .15);
        c.save(); c.translate(width / 2, y0 + i * lh); c.rotate(-.03 + i * .012); c.scale(kk * out, kk * out);
        Cart.heavy(c, ln, 0, 0, { kind: 'display', size, fill: i % 2 ? g : Cart.CREAM, stroke: Cart.OUT, sw: Math.max(14, size * .2), shadow: { dx: 0, dy: size * .07, color: 'rgba(0,15,50,.45)' } });
        c.restore();
      });
      if (tl.subtitle) {
        const lines = Cart.wrap(c, tl.subtitle, tall ? width - 200 : 880, 30, 700, Cart.TEXT, tall ? 3 : 2);
        Cart.scroll(c, width, height, { cx: width / 2, bottom: height - (tall ? 320 : 70), w: tall ? width - 40 : undefined, title: '', lines, flag: null, slide: clamp((p - .3) / .22, 0, 1) * out, t, center: true });
      }
      c.restore();
    }

    // ---------- Một khung hình ----------
    function setTimeline(next) { tl = next; spotMemo = new Map(); cache.key = ''; cache.paths.clear(); cache.landKey = ''; }
    // opts.bare: chỉ vẽ bản đồ (không đồng hồ năm, thẻ lời đọc, địa cầu) để làm hình mẫu chủ đề và ảnh bìa. opts.shift: dời bản đồ sang phải (tỉ lệ bề rộng); opts.spanMul: thu nhỏ bản đồ (>1).
    // ---- Nhân vật chibi: Muse vẽ trên nền đen; tách nền, cắt sát người và thêm viền trắng kiểu sticker MỘT lần, rồi đứng trên lãnh thổ của thế lực tương ứng (nhún nhẹ, bật ra khi sang giai đoạn mới).
    let chibis = {};   // tên thế lực → { cv, w, h }
    const chibiSpots = new Map();
    function setChibis(map) {
      chibis = {}; chibiSpots.clear();
      for (const [name, bmp] of Object.entries(map || {})) {
        if (!bmp || !(bmp.width > 8)) continue;
        const w0 = bmp.width, h0 = bmp.height, src = mkSize(w0, h0), sx = src.getContext('2d');
        sx.drawImage(bmp, 0, 0);
        try { const img = sx.getImageData(0, 0, w0, h0); if (cutBackground(img.data, w0, h0, { top: true, left: true, right: true, bottom: true })) sx.putImageData(img, 0, 0); } catch { /* không đọc được điểm ảnh: dùng ảnh nguyên */ }
        // cắt sát phần có hình (bỏ lề trong suốt) để chân nhân vật chạm đúng đáy
        let x0 = w0, y0 = h0, x1 = -1, y1 = -1;
        try { const d = sx.getImageData(0, 0, w0, h0).data; for (let y = 0; y < h0; y++) for (let x = 0; x < w0; x++) if (d[(y * w0 + x) * 4 + 3] > 24) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } } catch { x0 = 0; y0 = 0; x1 = w0 - 1; y1 = h0 - 1; }
        if (x1 < x0 || y1 < y0) continue;   // ảnh trống (toàn nền): bỏ
        const cw = x1 - x0 + 1, ch = y1 - y0 + 1, pad = Math.max(5, Math.round(Math.max(cw, ch) * .02)), out = mkSize(cw + pad * 2, ch + pad * 2), ox = out.getContext('2d');
        const sil = mkSize(cw, ch), six = sil.getContext('2d'); six.drawImage(src, x0, y0, cw, ch, 0, 0, cw, ch); six.globalCompositeOperation = 'source-in'; six.fillStyle = '#ffffff'; six.fillRect(0, 0, cw, ch);
        for (let k = 0; k < 20; k++) { const a = k / 20 * TAU; ox.drawImage(sil, pad + Math.cos(a) * pad * .95, pad + Math.sin(a) * pad * .95); }
        ox.shadowColor = 'rgba(0,0,0,.35)'; ox.shadowBlur = pad * 1.4; ox.shadowOffsetY = pad * .5; ox.drawImage(sil, pad, pad); ox.shadowColor = 'transparent';
        ox.drawImage(src, x0, y0, cw, ch, pad, pad, cw, ch);
        chibis[name] = { cv: out, w: out.width, h: out.height };
      }
    }
    // ---- Ảnh thật (Muse vẽ) chèn vào khung «cắt cảnh» thay cho cảnh vẽ tay: giai đoạn → ảnh đã cắt vừa khung (cover) MỘT lần.
    let photos = {};
    function setPhotos(map) {
      photos = {};
      const tall = height > width, pw = tall ? width - 110 : 1400, ph = tall ? 760 : 540;
      for (const [idx, bmp] of Object.entries(map || {})) {
        if (!bmp || !(bmp.width > 32) || !(bmp.height > 32)) continue;
        const cv = mkSize(pw, ph), cx = cv.getContext('2d'), k = Math.max(pw / bmp.width, ph / bmp.height), dw = bmp.width * k, dh = bmp.height * k;
        cx.drawImage(bmp, (pw - dw) / 2, (ph - dh) / 2, dw, dh);
        photos[idx] = { cv, w: pw, h: ph };
      }
    }
    function drawChibis(c, st, pr, spots, local, t, camKey) {
      if (!st.era || st.moving || !Object.keys(chibis).length) return;
      const tall = height > width, vis = tall ? [34, 400, width - 34, height - 380] : [70, 190, width - 70, height - 210];
      const shown = [];
      st.era.realms.forEach(r => { const ch = chibis[r.name]; if (ch && r.units.length) shown.push({ r, ch }); });
      shown.sort((a, b) => b.r.units.length - a.r.units.length);
      shown.slice(0, 2).forEach(({ r, ch }, i) => {
        const k = easeBack(clamp((local - GROW_DELAY - GROW * .55 - i * .3) / .55, 0, 1)); if (k <= 0) return;
        const b = boxOf(r.units, pr, true); if (!b) return;
        const hFull = tall ? width * .52 : height * .36, hh = clamp(Math.min(b.w, b.h) * 1.5, hFull * .72, hFull), ww = hh * ch.w / ch.h;
        const key = st.index + '|' + r.name + '|' + camKey;
        let at = chibiSpots.get(key);
        if (!at) {
          // chỗ đứng: thoáng nhất trong lãnh thổ, tránh mặt hoạt hình của thế lực (nếu có) và các ký hiệu địa danh
          const avoid = spots.flatMap(([sx, sy]) => [{ x: sx, y: sy, r: 60 }]);
          const key2 = bigUnit(r.units), cl = key2 && centroidOf(key2);
          if (toon() && r.face && cl) { const [x, y] = pr.P(cl[0], cl[1]), ub = boxOf([key2], pr) || b, R = clamp(Math.sqrt(ub.w * ub.h * .5 + b.w * b.h * .5) * .19, 14, 74), f = faceSpot(c, r, pr, spots, x, y, R); avoid.push({ x: f[0], y: f[1] + f[2], r: f[2] * 2.7 }); }
          const sp = roomySpot(c, r, pr, vis, avoid) || (cl ? (() => { const [x, y] = pr.P(cl[0], cl[1]); return { x, y }; })() : { x: b.cx, y: b.cy });
          at = { x: clamp(sp.x, vis[0] + ww * .5, vis[2] - ww * .5), y: clamp(sp.y + hh * .3, vis[1] + hh * .85, vis[3]) };
          if (chibiSpots.size > 60) chibiSpots.clear();
          chibiSpots.set(key, at);
        }
        const bob = -Math.abs(Math.sin(t * 3.1 + seedOf(r.name) + i)) * hh * .028, sq = 1 + (k < 1 ? (1 - k) * .0 : 0);
        c.save();
        c.globalAlpha = clamp(k * 1.6, 0, 1);
        c.fillStyle = 'rgba(0,0,0,.28)'; c.beginPath(); c.ellipse(at.x, at.y + 2, ww * .34 * Math.max(.2, k), hh * .045 * Math.max(.2, k), 0, 0, TAU); c.fill();
        c.translate(at.x, at.y + bob); c.scale(Math.max(.01, k) * sq, Math.max(.01, k)); c.rotate(Math.sin(t * 2.1 + i) * .025);
        c.drawImage(ch.cv, -ww / 2, -hh, ww, hh);
        c.restore();
      });
    }
    let compareCanvas;
    function compareAt(st, opts) {
      const p=st.era?.proof;
      if (opts.bare || opts.clean || st.phase!=='era' || p?.action!=='compare' || !st.prev) return null;
      const u=(st.local-p.at)/p.dur;
      if (u<=0 || u>=1) return null;
      const f=easeInOut(u/.19)*(1-easeInOut((u-.78)/.22));
      const div=width*(u<.2 ? lerp(.96,.50,easeInOut(u/.2)) : u>.78 ? lerp(.50,.04,easeInOut((u-.78)/.22)) : .5);
      return { div, f };
    }
    function overlayCompare(c, st, div, strength) {
      const L={vi:['TRƯỚC','SAU'],en:['BEFORE','AFTER'],de:['VORHER','NACHHER'],fr:['AVANT','APRÈS'],ru:['ДО','ПОСЛЕ']}[tl.lang] || ['BEFORE','AFTER'];
      c.save(); c.globalAlpha=strength;
      c.strokeStyle='#fff1bf'; c.lineWidth=tall?4:5; c.shadowColor='#282738';c.shadowBlur=12;
      c.beginPath(); c.moveTo(div,0);c.lineTo(div,height);c.stroke(); c.shadowBlur=0;
      const w=tall?218:245,y=tall?410:216, fs=tall?27:26;
      [st.prev,st.era].forEach((era,i)=>{
        const x=i ? Math.min(width-w-16,div+24) : Math.max(16,div-w-24);
        c.fillStyle=i?'#144446':'#3e3656';
        c.beginPath();c.roundRect(x,y,w,47,12);c.fill();
        c.strokeStyle=i?'#76e6d7':'#cfb7f4';c.lineWidth=2;c.stroke();
        text(c,L[i]+' · '+era.label,x+w/2,y+30,{size:fs,fill:'#fff8e2'});
      });
      c.restore();
    }
    function spotBeat(c, st, pr) {
      const b=st.era.proof;
      if (b?.action!=='place') return;
      const mark=st.era.markers[b.index], age=st.local-b.at;
      if (!mark || age<0 || age>b.dur) return;
      const [x,y]=pr.P(mark.at[0],mark.at[1]);
      const a=easeOut(age/.25)*easeOut((b.dur-age)/.45);
      c.save();c.globalAlpha=a;c.strokeStyle='#fff0ac';c.lineWidth=4;c.shadowColor='#472633';c.shadowBlur=8;
      const r=29+14*easeOut(age/1.15);
      c.beginPath();c.arc(x,y,r,0,TAU);c.stroke();
      c.globalAlpha=a*.6; c.lineWidth=2;
      c.beginPath();c.arc(x,y,r+8+5*Math.sin(age*3),0,TAU);c.stroke();
      c.restore();
    }
    // These are illustrative civilians, not portraits, uniforms or a reenactment.
    function periodPerson(c,x,y,s,body,variant,t,look={}){
      if(!Scenes?.portraitActor)return;
      const compact=variant===1,walk=look.walking===true;
      const style=body==='draped'?'draped':body==='longrobe'?'robe':body==='fitted'?'coat':'work';
      const defaultHead=body==='longrobe'?'cloth':body==='fitted'?'brim':body==='civilian'?'cap':'auto';
      Scenes.portraitActor(c,x,y,s*(compact?.92:1),{variant,style,headwear:!look.headwear||look.headwear==='auto'?defaultHead:look.headwear,
        step:t*9+variant*2.1,motion:walk?.88:0,t,gesture:look.carry&&look.carry!=='none'?.25:0,object:look.carry||''});
    }
    function periodBanner(c,b,x,y,w,h,t){
      c.save();c.translate(x,y);
      if(!b){
        c.fillStyle='#5c6b72';c.fillRect(0,0,w,h);c.setLineDash([5,4]);
        c.strokeStyle='#d7dee0';c.lineWidth=2;c.strokeRect(0,0,w,h);c.setLineDash([]);
        text(c,'?',w/2,h*.69,{size:h*.8,weight:700,fill:'#f3ece1'});c.restore();return;
      }
      const bob=2*Math.sin(t*2.1);c.transform(1,bob/w,0,1,0,0);
      const colors=b.colors;c.fillStyle=colors[0];c.fillRect(0,0,w,h);
      c.fillStyle=colors[1]||colors[0];
      if(b.pattern==='h'||b.pattern==='v'){
        const n=colors.length;colors.forEach((col,i)=>{c.fillStyle=col;if(b.pattern==='h')c.fillRect(0,h*i/n,w,h/n+.3);else c.fillRect(w*i/n,0,w/n+.3,h);});
      } else if(b.pattern==='disc'){c.beginPath();c.arc(w/2,h/2,h*.28,0,TAU);c.fill();}
      else if(b.pattern==='cross'){c.fillRect(0,h*.42,w,h*.16);c.fillRect(w*.45,0,w*.1,h);}
      else if(b.pattern==='saltire'){c.save();c.beginPath();c.rect(0,0,w,h);c.clip();c.strokeStyle=colors[1];c.lineWidth=h*.18;c.beginPath();c.moveTo(0,0);c.lineTo(w,h);c.moveTo(w,0);c.lineTo(0,h);c.stroke();c.restore();}
      else if(b.pattern==='quartered'){c.fillRect(w/2,0,w/2,h/2);c.fillRect(0,h/2,w/2,h/2);}
      else if(b.pattern==='star'){
        c.beginPath();for(let i=0;i<10;i++){const a=i*Math.PI/5-Math.PI/2,r=h*(i%2?.15:.34);c.lineTo(w*.5+Math.cos(a)*r,h*.5+Math.sin(a)*r);}c.closePath();c.fill();
      }
      c.strokeStyle='#e9dac1';c.lineWidth=1.4;c.strokeRect(0,0,w,h);c.restore();
    }
    function drawConflictDisplay(c,st,t){
      const d=conflictDisplay(st,width,height);
      if(!d)return;
      const {center,y,scale,p,sides}=d,vn=tl.lang==='vi';
      c.save();
      // A short, neutral signal links the two badges without suggesting a real route.
      c.globalAlpha=.7;c.strokeStyle='#fff1c7';c.lineWidth=2.5*scale;
      c.setLineDash([7*scale,8*scale]);c.beginPath();
      c.moveTo(sides[0].x+72*scale,y+11*scale);c.lineTo(sides[1].x-72*scale,y+11*scale);c.stroke();c.setLineDash([]);
      c.globalAlpha=1;
      for(const [i,side] of sides.entries()){
        c.save();c.translate(side.x,y);c.scale(scale,scale);
        c.fillStyle='#192e3f';c.strokeStyle=side.color||'#d8bf83';c.lineWidth=3;
        c.beginPath();c.roundRect(-84,-91,168,121,15);c.fill();c.stroke();
        periodBanner(c,side.banner,-24,-84,48,24,t+i);
        const look={...side.look,walking:p<.99,carry:'none'};
        for(let n=0;n<3;n++){
          const x=(n-1)*34, k=(i+n)%3;
          // The three figures are decorative silhouette marks, not a force count.
          c.save();c.translate(x,0);c.scale(side.dir,1);
          periodPerson(c,0,-1,n===1?.58:.49,look.body||'plain',(k+3)%3,t,look);
          c.restore();
        }
        c.save();c.beginPath();c.rect(-77,3,154,24);c.clip();
        text(c,side.name,0,20,{size:16,weight:800,fill:'#fff6e2'});c.restore();c.restore();
      }
      const pulse=1+Math.sin(Math.max(0,p-.75)*Math.PI*4)*.25;
      c.fillStyle='#263c4c';c.strokeStyle='#e6c783';c.lineWidth=2;
      c.beginPath();c.arc(center,y+11*scale,12*scale*pulse,0,TAU);c.fill();c.stroke();
      const label=vn?'Hai phe · minh họa':'Opposing sides · illustration';
      const box=vn?152:214;
      c.fillStyle='#213544';c.beginPath();c.roundRect(center-box*scale/2,y+41*scale,box*scale,24*scale,8*scale);c.fill();
      text(c,label,center,y+58*scale,{size:15*scale,weight:700,fill:'#f4deb2'});
      c.restore();
    }
    function historyPanel(c,st,t,empire=false){
      const current=st.prev&&st.local<st.era.historyAt?st.prev:st.era, old=current.historyLook||{};
      const parties=current.realms.filter(r=>r.units.length&&(empire?!!r.people:true)).slice(0,3);
      if(!parties.length)return;
      const u=Math.min(width/1300,1.26), panelW=350, panelH=74+62*parties.length, vn=tl.lang==='vi';
      c.save();c.translate(width-(panelW+36)*u,height*.24);c.scale(u,u);
      const gradient=c.createLinearGradient(0,0,350,panelH);gradient.addColorStop(0,'#273746');gradient.addColorStop(1,'#19252f');
      c.fillStyle=gradient;c.beginPath();c.roundRect(0,0,panelW,panelH,17);c.fill();c.strokeStyle='#c6a46c';c.lineWidth=1.5;c.stroke();
      text(c,current.label,15,31,{align:'left',size:24,weight:900,fill:'#f4d598'});
      for(const [i,r] of parties.entries()){
        const y=46+62*i, look=r.people||old, label=r.people?.group||r.name;
        if(!empire)periodBanner(c,r.banner,16,y+10,38,24,t+i);
        else {c.fillStyle=r.color;c.fillRect(17,y+11,33,18);}
        c.save();c.beginPath();c.rect(62,y,203,47);c.clip();
        text(c,r.name,62,y+17,{size:15,align:'left',weight:700,fill:'#f4ebd9'});
        if(label!==r.name)text(c,label,62,y+35,{size:12,align:'left',fill:'#badecf'});
        c.restore();
        periodPerson(c,287,y+47,.46,look.body||'plain',i,t,look);
        periodPerson(c,319,y+46,look.cast==='family'?.32:.40,look.body||'plain',(i+1)%3,t,look);
      }
      c.strokeStyle='#7a7165';c.beginPath();c.moveTo(16,panelH-31);c.lineTo(333,panelH-31);c.stroke();
      text(c,empire?(vn?'Trang phục dân sự · hình minh họa':'Illustrative civilian clothing'):(vn?'Trang phục minh họa · ? = chưa có mẫu cờ':'Illustrative clothing · ? = flag undocumented'),16,panelH-12,{align:'left',size:12.5,fill:'#ded7cc'});
      c.restore();
    }
    function spotlightOf(st, forced){
      const list=st.era?.spotlights||[];
      if(Number.isInteger(forced))return list[forced]||null;
      return list.find(f=>st.local>=f.at&&st.local<f.at+f.dur)||null;
    }
    function drawSpotlight(c, st, pr, t, item, opening=false){
      if(!item)return false;
      const art=details[tl.storyMode];
      if(!art?.draw)return false;
      const u=clamp((st.local-item.at)/item.dur,0,1);
      const ramp=opening?1:Math.min(easeOut(u/.09),easeOut((1-u)/.14));
      if(ramp<=.01)return false;
      const border=tl.storyMode==='borders';
      const w=Math.round(width*(tall?.86:border?.39:.40));
      const h=Math.round(w*(tall?.57:border?.53:.55));
      const a=item.anchor&&pr.P(item.anchor[0],item.anchor[1]);
      // Put the inset on the other side of the landmark/route end. The border
      // evidence remains on one side of the wipe instead of hiding its center.
      const pos=tall?(width-w)/2:(!border&&a&&a[0]>width*.56 ? 44 : width-w-48);
      const y=(tall ? height*(a&&a[1]<height*.48?.51:.23) : height*(border?.27:.22))+(1-ramp)*20;
      const ctxDetail={x:pos,y,w,h,variant:item.variant,t,u,title:item.title,label:tl.lang==='vi'?'HÌNH MINH HỌA':'ILLUSTRATION',theme:tl.theme,year:st.era.year,lang:tl.lang,detail:item.detail};
      c.save();c.globalAlpha=ramp;
      const rendered=art.draw(c,ctxDetail);
      if(rendered){
        c.beginPath();c.roundRect(pos+.7,y+.7,w-1.4,h-1.4,13);c.strokeStyle='#f3d9a4a8';c.lineWidth=tall?2:2.7;c.stroke();
        if(!border){
          const french=tl.lang==='fr', vi=tl.lang==='vi';
          const defaults={sea:'Sea corridor',land:'Overland trade',market:'Market exchange',rail:'Railway',bridge:'Bridge',port:'Harbor',district:'District'};
          const title=item.title||(vi?Plan.SPOTLIGHT_LABELS[item.variant]:defaults[item.variant])||'';
          c.save();c.beginPath();c.roundRect(pos+1,y+1,w-2,h-2,13);c.clip();
          const shade=c.createLinearGradient(0,y,0,y+h*.31);shade.addColorStop(0,'#0b141deb');shade.addColorStop(1,'#121a2300');c.fillStyle=shade;c.fillRect(pos,y,w,h*.31);
          const left=pos+w*.045, fs=Math.max(16,w*.047), tagSize=Math.max(12,w*.024);
          c.font=`700 ${fs}px system-ui`;let txt=title;
          while(c.measureText(txt).width>w*.87 && txt.length>1)txt=txt.slice(0,-1);
          text(c,(txt===title?txt:txt.slice(0,-1)+'…'),left,y+h*.19,{size:fs,weight:700,align:'left',fill:'#fff5d6'});
          text(c,vi?'HÌNH MINH HỌA':french?'ILLUSTRATION':'ILLUSTRATION',left,y+h*.075,{size:tagSize,weight:700,align:'left',fill:'#ecc58d'});
          c.restore();
        }
      }
      c.restore();return Boolean(rendered);
    }

    function drawFrame(t, opts = {}) {
      const started = typeof performance !== 'undefined' ? performance.now() : Date.now();
      if (profile) lapAt = performance.now();
      const open=!opts.bare&&!opts.clean&&Plan.isVideoFormat(tl.storyMode)&&t<tl.introEnd;
      const signature=open?(tl.opening===undefined?Plan.openingOf(tl.eras,tl.storyMode):tl.opening):null;
      const opening=signature&&tl.eras[signature.index];
      const st = Plan.stateAt(tl, opening ? opening.start+signature.at+signature.dur*(.24+.29*t/tl.introEnd) : t);
      if (opts.cam) st.cam = opts.cam;
      const conflict = tl.storyMode==='conflict', migration=tl.storyMode==='migration', empire=tl.kind==='empire', waitHistory=conflict&&st.prev&&st.local<st.era.historyAt;
      const mapState = !conflict ? st : waitHistory
        ? {...st,era:st.prev,prev:st.prev,local:st.prev.dur}
        : {...st,local:Math.max(0,st.local-(st.era?.historyAt||0))};
      const compare = compareAt(st,opts);
      if (opts.shift || opts.spanMul) { const span = st.cam.span * (opts.spanMul || 1); st.cam = { ...st.cam, span, lon: st.cam.lon - span * (opts.shift || 0) }; }
      const hint=st.era?.proof;
      if(!opts.cam&&!opts.clean&&!opts.bare&&!compare&&hint?.dock&&!st.era.userView){
        const age=st.local-hint.at, inK=easeInOut(clamp((age-hint.dur*.59)/Math.max(.6,hint.dur*.49),0,1));
        const outK=1-easeInOut(clamp((st.local-(st.era.cut.at+st.era.cut.dur-.30))/.9,0,1));
        const k=inK*outK*.82;
        st.cam={...st.cam,lon:lerp(st.cam.lon,hint.dock[0],k),lat:lerp(st.cam.lat,hint.dock[1],k),span:lerp(st.cam.span,Math.min(st.cam.span,Math.max(8,st.cam.span*.61)),k)};
        if(k>0&&k<.82)st.moving=true;
      }
      const cam = st.cam, pr = projector(cam);
      const key = [cam.lon, cam.lat, cam.span].join(',');   // khóa chính xác (không làm tròn): khung vẽ không phụ thuộc khung nào được vẽ trước nó, nên chia khung cho nhiều cửa sổ vẫn ra đúng một hình
      if (cache.key !== key) { cache.key = key; cache.paths.clear(); cache.landKey = ''; }
      const wasMoving = cache.moving; cache.moving = st.moving;
      if (wasMoving !== st.moving) { cache.paths.clear(); cache.landKey = ''; }
      minD = st.moving ? 3 : 2;
      curT = t;
      const cartoon = toon(), docu = docuOn();
      placed = [];
      if (docu) Docu.sea(sc, width, height); else if (cartoon) Cart.sea(sc, width, height, t, toonTone(st)); else { ocean(sc, t); sparkles(sc, t); }
      lap('ocean', sc);
      const land = landLayer(pr, st.moving); lap('landLayer', land.getContext('2d'));
      sc.drawImage(land, 0, 0, width, height); lap('landBlit', sc);
      if (cartoon) Cart.clouds(sc, width, height, t, .38);
      if (st.era) {
        const local = st.local, partLocal=mapState.local, parts = tl.storyMode==='city'&&!opts.bare ? {removed:[],stable:[],added:[]} : partsFor(mapState);
        const g = conflict && st.era.historyAt ? clamp(partLocal / Math.min(GROW,st.era.dur-st.era.historyAt),0,1) : clamp((partLocal - GROW_DELAY) / GROW, 0, 1), grow = easeOut(g);
        const group = docu ? docuGroup : cartoon ? toonGroup : drawGroup;
        if (compare) {
          if (!compareCanvas) compareCanvas=mkSize(width,height);
          const before=compareCanvas.getContext('2d');
          before.clearRect(0,0,width,height); before.drawImage(sceneCv,0,0);
          for (const r of st.prev.realms) if(r.units?.length) group(before,r.units,r,pr);
        }
        const popOf = realm => opts.pops ? (opts.pops[realm && realm.name] || null) : opts.pop;   // ảnh bìa «Đối đầu»: mỗi phe một nhân vật riêng
        for (const p of parts.removed) group(sc, p.keys, p.realm, pr, { alpha: 1 - clamp(partLocal / 1.1, 0, 1), rise: 1 - clamp(partLocal / .9, 0, 1), pop: popOf(p.realm) });
        for (const p of parts.stable) group(sc, p.keys, p.realm, pr, { pop: popOf(p.realm) });
        for (const p of parts.added) {
          const b = boxOf(p.keys, pr);
          if (!b) continue;
          const first = bigUnit(p.keys), cl = first && centroidOf(first), c0 = cl ? pr.P(cl[0], cl[1]) : [b.cx, b.cy];
          const R = Math.max(Math.hypot(b.w, b.h) * .75, 40);
          group(sc, p.keys, p.realm, pr, { pop: popOf(p.realm), rise: easeOut(clamp(g * 1.25, 0, 1)), reveal: { cx: c0[0], cy: c0[1], r: R * (cartoon ? Cart.easeBack(g) : grow), p: g, seed: (st.index + 1) * 1.7 } });
        }
        if (!cartoon && !docu && !opts.noMarkers) clouds(sc, t);
        if (!opts.noMarkers && !['conflict','borders','city','migration'].includes(tl.storyMode)) st.era.routes.forEach((r,i)=>{
          if(tl.storyMode==='empire'&&(!st.era.proof?.dock||st.era.proof.action!=='route'||st.era.proof.index!==i))return;
          if(tl.storyMode==='trade')mobility(sc,r,pr,st,t,i);
          else drawRoute(sc,r,pr,local,t,!opts.bare&&st.era.proof?.action==='route'&&st.era.proof.index===i?st.era.proof:null);
        });   // noMarkers: ảnh bìa «Chiến dịch» tự vẽ mũi tên, không lẫn tuyến / biểu tượng của kịch bản
        if (tl.storyMode==='city' && !opts.bare && !opts.noMarkers) citySites(sc,st,pr,t);
        else if (!opts.noMarkers && !waitHistory) st.era.markers.forEach((m, i) => drawMarker(sc, opts.clean ? { ...m, name: '' } : m, pr, local, i, t, !opts.bare && st.era.proof?.action==='place' && st.era.proof.index===i ? st.era.proof.at : null));
        const spots = st.era.markers.map(m => pr.P(m.at[0], m.at[1]));
        if (!compare && !conflict && tl.storyMode!=='city') st.era.realms.forEach((r, ri) => {
          if (docu) { if (!opts.clean) docuRealm(sc, r, pr, local, st); return; }
          if (cartoon) { toonRealm(sc, r, pr, spots, local, t, opts, st.index); return; }
          if ((opts.pop || opts.pops) && opts.clean) { if (!opts.noFace) popFace(sc, r, pr, spots, t, opts); return; }
          if (!r.units.length) return;
          const key2 = bigUnit(r.units), cl = key2 && centroidOf(key2), b = boxOf(r.units, pr);
          if (!cl || !b) return;
          const [x, y] = pr.P(cl[0], cl[1]), ub = boxOf([key2], pr) || b, fs = clamp(Math.sqrt(ub.w * ub.h) / 260, .45, 1.15);
          const [ax, ay] = clearSpot(x, y, spots, fs, 70 * fs + 20);
          const k = (local - GROW_DELAY - GROW * .6) / 1.3;
          if (r.face && !opts.clean) flagAt(sc, ax, ay + 24 * fs, fs, r, t, k);
          if (r.name && !opts.clean && Math.min(b.w, b.h) > 60 && k > .5) tag(sc, r.name, ax, ay + 24 * fs + (r.face ? 34 * fs + 8 : 0), clamp(easeOut((k - .5) / .5), 0, 1) * clamp(fs + .35, .8, 1.15), clamp(Math.min(b.w, b.h) / 11, 17, 26));
        });
        if(!opts.bare && (!opts.clean) && (tl.storyMode==='conflict'&&st.era.proof?.action==='control'||tl.storyMode==='borders'&&compare)){
          const b=st.era.proof, u=b?(local-b.at)/b.dur:1;
          if(u>0&&u<1)markChange(sc,[...parts.added,...parts.removed].flatMap(g=>g.keys),pr,Math.min(1,u*8,(1-u)*7));
        }
        if (migration && !opts.noMarkers) migrationPaths(sc,pr,st,t);
        if (!opts.clean && !opts.bare) {
          if(!conflict&&!migration) drawChibis(sc, st, pr, spots, local, t, key);
          spotBeat(sc,st,pr);
        }
      }
      if (!opts.clean && !opts.bare && st.era && !docu) kindLook(sc, st, pr, t);
      if(compare) {
        sc.save();sc.beginPath();sc.rect(0,0,compare.div,height);sc.clip();
        sc.drawImage(compareCanvas,0,0);sc.restore();
      }
      lap('realms+markers', sc);
      // ghép lên khung ra: thu phóng nhẹ (Ken Burns) rồi vẽ giao diện
      ctx.save();
      const zoom = opts.bare || compare ? 1 : docu ? (st.phase === 'era' ? 1 + .06 * easeInOut(st.p) : st.phase === 'outro' ? 1.06 : 1) : st.phase === 'era' ? 1 + .035 * easeInOut(st.p) : st.phase === 'outro' ? 1.035 : 1;
      ctx.fillStyle = '#000'; ctx.fillRect(0, 0, width, height);
      ctx.translate(width / 2, CY); ctx.scale(zoom, zoom); ctx.translate(-width / 2, -CY);
      ctx.drawImage(sceneCv, 0, 0);
      ctx.restore();
      lap('compose', ctx);
      if (docu) Docu.finish(ctx, width, height, grain); else if (!cartoon) finish(ctx);
      if (opts.bare) { stats.frames++; stats.ms += (typeof performance !== 'undefined' ? performance.now() : Date.now()) - started; return st; }
      if(opening){
        const cutOpen=signature.kind==='illustration'&&toonCutaway(ctx,st,t);
        const title=String(tl.title||'').slice(0,89);
        const fs=width<1200?33:43;
        ctx.font=`700 ${fs}px system-ui, sans-serif`; const len=ctx.measureText(title).width;
        ctx.save();ctx.fillStyle='rgba(16,28,36,.9)';ctx.beginPath();
        ctx.roundRect(38,35,Math.min(width-76,len+52),fs+28,10);ctx.fill();
        text(ctx,title,60,fs+39,{size:fs,weight:700,align:'left',fill:'#fff0cc'});ctx.restore();
        if(conflict){if(!cutOpen&&!opts.noMarkers)drawConflictDisplay(ctx,st,t);historyPanel(ctx,st,t);}
        if(migration)migrationKey(ctx,st);
        if(empire&&!cutOpen)historyPanel(ctx,st,t,true);
        if(compare)overlayCompare(ctx,st,compare.div,compare.f);
        if(!opts.noMarkers)drawSpotlight(ctx,st,pr,t,spotlightOf(st,signature.spotlightIndex),true);
        stats.frames++;stats.ms+=(typeof performance!=='undefined'?performance.now():Date.now())-started;return st;
      }
      let cutOn=false;
      if (st.era && st.phase === 'era' && !opts.clean) {
        if(cartoon) toonStickers(ctx,st,pr,t);
        if(cartoon || st.era.cut?.editorial) cutOn=toonCutaway(ctx,st,t);
      }
      if (st.phase === 'intro') { if (docu) docuIntro(ctx, st, t); else if (cartoon) toonIntro(ctx, st, t); else drawIntro(ctx, st, t); }
      else if (st.era && docu) { if (st.phase === 'outro') docuOutro(ctx, st); else docuHud(ctx, st, t); }
      else if (st.era && cartoon) toonHud(ctx, st, t);
      else if (st.era) {
        const local = st.local, out = st.phase === 'outro' ? 1 - easeOut(st.p / .4) : 1;
        const counters = Plan.counterAt(st), top = easeOut(local / .8) * out;
        globe(ctx, st.cam, st.era, top, t);
        rail(ctx, st, top);
        const plate = odometer(ctx, counters.yearF, top);
        ribbon(ctx, st.era.title, 44, plate.y + 14, easeOut((local - .2) / .6) * out, plate.w - 40);
        population(ctx, counters.pop, 50, plate.y + 118, easeOut((local - .45) / .6) * out);
        if (st.phase !== 'outro') captionCard(ctx, st.era, Plan.subtitleAt(st.era, local), easeOut((local - .3) / .6) * easeOut(clamp((st.era.dur - local) / .35, 0, 1)));
        else drawOutro(ctx, st);
      }
      if(conflict && st.phase==='era' && !opts.clean){if(!cutOn&&!opts.noMarkers)drawConflictDisplay(ctx,st,t);historyPanel(ctx,st,t);}
      if(migration&&st.phase==='era'&&!opts.clean)migrationKey(ctx,st);
      if(tl.storyMode==='trade'&&st.phase==='era'&&!opts.clean&&!opts.noMarkers&&!cutOn)tradeLedger(ctx,st,pr);
      if(empire&&st.phase==='era'&&!opts.clean&&!cutOn)historyPanel(ctx,st,t,true);
      if(compare) overlayCompare(ctx,st,compare.div,compare.f);
      if(st.phase==='era'&&!opts.clean&&!opts.noMarkers)drawSpotlight(ctx,st,pr,t,spotlightOf(st));
      lap('hud', ctx);
      const done = typeof performance !== 'undefined' ? performance.now() : Date.now();
      stats.frames++; stats.ms += done - started;
      return st;
    }
    function drawIntro(c, st, t) {
      const a = clamp(1 - (st.p - .74) / .26, 0, 1), rise = easeOut(st.p / .35);
      c.save();
      const vg = c.createRadialGradient(width / 2, height * .5, 120, width / 2, height * .5, width * .62); vg.addColorStop(0, `rgba(6,16,30,${.78 * a})`); vg.addColorStop(1, `rgba(6,16,30,${.3 * a})`);
      c.fillStyle = vg; c.fillRect(0, 0, width, height);
      c.globalAlpha = a;
      const fit = titleLayout(c, tl.title, tall ? width - 130 : 1560), size = fit.size, lineH = Math.round(size * 1.12);
      compass(c, width / 2, height * (fit.lines.length >= 3 ? .2 : .27) + (1 - rise) * 30, 74, t * .25, rise);   // tiêu đề 3 dòng thì la bàn lên cao hơn để không chạm chữ
      const y = height * (fit.lines.length === 1 ? .54 : fit.lines.length === 2 ? .58 : .6) + (1 - rise) * 40;   // dòng cuối; các dòng trước nằm phía trên
      fit.lines.forEach((ln, k) => text(c, ln, width / 2, y - (fit.lines.length - 1 - k) * lineH, { size, weight: 700, fill: '#f7edd0', halo: 'rgba(8,18,30,.9)', haloW: Math.max(12, size / 6) }));
      c.strokeStyle = GOLD; c.lineWidth = 3; c.beginPath(); c.moveTo(width / 2 - 360 * rise, y + 36); c.lineTo(width / 2 + 360 * rise, y + 36); c.stroke();
      if (tl.subtitle) {
        let sub = 42; c.font = `italic 600 ${sub}px ${SERIF}`;
        while (c.measureText(tl.subtitle).width > (tall ? width - 100 : 1700) && sub > 26) { sub -= 2; c.font = `italic 600 ${sub}px ${SERIF}`; }
        text(c, tl.subtitle, width / 2, y + 96, { size: sub, weight: 600, style: 'italic', fill: GOLD, halo: 'rgba(8,18,30,.9)', haloW: 9 });
      }
      c.restore();
    }
    function drawOutro(c, st) {
      const a = easeOut(st.p / .6);
      c.save();
      const vg = c.createRadialGradient(width / 2, height * .5, 120, width / 2, height * .5, width * .62); vg.addColorStop(0, `rgba(6,16,30,${.8 * a})`); vg.addColorStop(1, `rgba(6,16,30,${.35 * a})`);
      c.fillStyle = vg; c.fillRect(0, 0, width, height); c.globalAlpha = a;
      compass(c, width / 2, height * .3, 70, curT * .25);
      text(c, Plan.strings(tl.lang).thanks, width / 2, height * .55, { size: 96, weight: 700, fill: '#f7edd0', halo: 'rgba(8,18,30,.9)', haloW: 16 });
      c.strokeStyle = GOLD; c.lineWidth = 3; c.beginPath(); c.moveTo(width / 2 - 300, height * .55 + 34); c.lineTo(width / 2 + 300, height * .55 + 34); c.stroke();
      if (tl.outro) text(c, tl.outro, width / 2, height * .55 + 100, { size: 44, weight: 600, style: 'italic', fill: GOLD, halo: 'rgba(8,18,30,.9)', haloW: 9 });
      c.restore();
    }
    // Thời điểm trong giai đoạn i khi lãnh thổ đã mọc đủ và máy quay đã dừng.
    function stillTime(i) {
      const e = tl.eras[Math.max(0, Math.min(tl.eras.length - 1, i))];
      return e.start + Math.min(Math.max(.5, e.dur - .8), 6.2);   // máy quay đã bay xong, lãnh thổ đã mọc đủ
    }
    // Hình mẫu chủ đề: chỉ bản đồ của giai đoạn i.
    function drawStill(i, opts = {}) { return drawFrame(stillTime(i), { bare: true, shift: opts.shift || 0, spanMul: opts.spanMul || 1 }); }
    // ---------- Ảnh bìa 16:9 «giật mắt» ----------
    // Bản đồ phóng to vào lãnh thổ chính, màu rực; hai năm RẤT TO viền đen; mặt nhân vật vẽ thẳng lên lãnh thổ.
    const IMPACT = '"MapImpact", "Impact", "Arial Black", "Segoe UI Black", "Inter", "DejaVu Sans", sans-serif';
    const unMer = y => (2 * Math.atan(Math.exp(y)) - Math.PI / 2) / DEG;
    // Chỉnh máy quay cho các ô `keys` vừa khít khung chữ nhật (tx, ty là tâm; tw, th là cỡ), không zoom ra xa quá máy quay của giai đoạn.
    function fitCam(cam, keys, tx, ty, tw, th, minSpan = 0, farMul = 0) {
      let c = { ...cam }; const far = farMul ? Math.min(cam.span * farMul, Math.max(cam.span, 360)) : cam.span * (keys.length > 1 ? 1.35 : 1), near = Math.max(4, minSpan);   // near cố định: giai đoạn cuối có thể có view toàn cầu, nếu giới hạn theo view thì bản đồ nước nhỏ bị bé tí
      for (let it = 0; it < 3; it++) {
        const b0 = boxOf(keys, projector(c), true);
        if (!b0 || b0.w < 1 || b0.h < 1) return c;
        c = { ...c, span: clamp(c.span * Math.max(b0.w / tw, b0.h / th), near, far) };
        const pr = projector(c), b = boxOf(keys, pr, true);
        c = { ...c, lon: c.lon + (b.cx - tx) / pr.S / DEG, lat: unMer(merY(c.lat) + (ty - b.cy) / pr.S) };
      }
      return c;
    }
    // Lõi của một thế lực để lấy khung hình ảnh bìa: bỏ đơn vị có hộp bao vắt kinh tuyến 180 (làm hộp bao phình ra cả thế giới), giữ các đơn vị lớn nhất phủ ~88% diện tích (đủ để không cắt mất đơn vị nào của phần chính).
    function coreKeys(keys) {
      if (keys.length <= 4) return keys;
      const items = keys.map(k => { const u = geo.units.get(k), bb = u && u.bb; return bb ? { k, w: bb[2] - bb[0], a: (bb[2] - bb[0]) * (bb[3] - bb[1]) } : null; }).filter(x => x && x.w <= 150).sort((p, q) => q.a - p.a);
      if (!items.length) return keys;
      const total = items.reduce((t, x) => t + x.a, 0); let acc = 0; const out = [];
      for (const x of items) { out.push(x.k); acc += x.a; if (acc >= total * .88 && out.length >= 3) break; }
      return out;
    }
    let thumbCv = null, thumbCv2 = null;
    function rays(c, x, y, rot, color, alpha, n = 18) {
      c.save(); c.translate(x, y); c.rotate(rot);
      for (let k = 0; k < n; k++) {
        const a0 = k / n * TAU, a1 = a0 + TAU / n * .5, R = Math.hypot(width, height);
        const g = c.createRadialGradient(0, 0, 40, 0, 0, R * .75); g.addColorStop(0, `rgba(${color},${alpha})`); g.addColorStop(1, `rgba(${color},0)`);
        c.fillStyle = g; c.beginPath(); c.moveTo(0, 0); c.lineTo(Math.cos(a0) * R, Math.sin(a0) * R); c.lineTo(Math.cos(a1) * R, Math.sin(a1) * R); c.closePath(); c.fill();
      }
      c.restore();
    }
    // Năm RẤT TO kiểu thumbnail (số + BC/AD nhỏ bên phải), viền đen dày; fit: bề rộng tối đa.
    function bigYear(c, year, cx, baseY, { maxW = 700, maxSize = 250, gold = false, rot = -.03 } = {}) {
      const S = Plan.strings(tl.lang), yr = Math.round(year), num = String(Math.abs(yr)), suf = yr < 0 ? S.bcTag : yr < 1000 ? S.adTag : '';
      const meas = (str, size) => { c.save(); c.font = `900 ${size}px ${IMPACT}`; const w = c.measureText(str).width; c.restore(); return w; };
      const unit = meas(num, 100) + (suf ? meas(suf, 38) + 14 : 0), size = Math.min(maxSize, maxW / unit * 100), sw = size * .2;
      const numW = meas(num, size), sufW = suf ? meas(suf, size * .38) : 0, total = numW + (suf ? sufW + size * .14 : 0);
      c.save(); c.translate(cx, baseY); c.rotate(rot); c.lineJoin = 'round'; c.miterLimit = 2; c.textBaseline = 'alphabetic'; c.textAlign = 'left';
      const parts = [[num, -total / 2, size]]; if (suf) parts.push([suf, -total / 2 + numW + size * .14, size * .38]);
      for (const [str, x, sz] of parts) {
        c.font = `900 ${sz}px ${IMPACT}`;
        c.save(); c.translate(0, sz * .07); c.strokeStyle = 'rgba(0,0,0,.55)'; c.lineWidth = sw * (sz / size) * 1.12; c.shadowColor = 'rgba(0,0,0,.6)'; c.shadowBlur = sz * .12; c.strokeText(str, x, 0); c.restore();
        c.strokeStyle = '#0b0705'; c.lineWidth = sw * (sz / size); c.strokeText(str, x, 0);
        const g = c.createLinearGradient(0, -sz * .78, 0, 0);
        if (gold) { g.addColorStop(0, '#fff27a'); g.addColorStop(.55, '#ffd21f'); g.addColorStop(1, '#ff9d0a'); } else { g.addColorStop(0, '#ffffff'); g.addColorStop(1, '#d9e4f7'); }
        c.fillStyle = g; c.fillText(str, x, 0);
      }
      c.restore();
    }
    // «Trước / Sau» (kiểu thumbnail duy nhất): màn hình chia đôi bằng vết nứt tia sét. Trái = giai đoạn đầu (nhạt, nhân vật bình thản);
    // phải = giai đoạn cuối (rực, nhân vật choáng ngợp, đội vương miện). Hai bên cùng tỉ lệ bản đồ nên thấy lãnh thổ lớn lên; mỗi bên một năm RẤT TO.
    function drawBeforeAfter(variant = '', v = 0) {
      const free = variant === 'free';   // «Độc lập»: bên trái bị đô hộ (xám, buồn), bên phải giành độc lập (rực, tự hào)
      const c = ctx, W2 = width, H2 = height, n = tl.eras.length;
      // Cặp giai đoạn «Trước | Sau»: v = 0 là đầu | cuối; tạo lại thì lùi điểm cuối / dời điểm đầu để ra cặp khác (còn ít nhất hai giai đoạn cách nhau).
      const pairs = []; for (let a = 0; a < n; a++) for (let b = n - 1; b > a; b--) pairs.push([a, b]);
      pairs.sort((p, q) => (q[1] - q[0]) - (p[1] - p[0]) || p[0] - q[0]);
      const [i0, i1] = n > 1 ? pairs[v % pairs.length] : [0, 0], e0 = tl.eras[i0], e1 = tl.eras[i1];
      const big = e => (e.realms || []).filter(r => r.units && r.units.length).sort((a, b) => b.units.length - a.units.length)[0] || null;
      const A = big(e1) || big(e0), keys = A ? A.units : [];
      // Thế lực "diễn viên": bên phải là thế lực lớn nhất hiện tại, bên trái là CHÍNH thế lực đó thời xưa (nếu chưa có thì thế lực lớn nhất thời đó).
      const L = A ? (e0.realms || []).find(r => r.name === A.name && r.units && r.units.length) || big(e0) : null;
      const popL = L ? { name: L.name, color: '#2e6bff', glow: '#a8dcff', mood: free ? 'sad' : 'calm', t: 1.3, maxR: 80, vis: [W2 * .03, H2 * .27, W2 * .47, H2 * .97] } : null;
      const popR = A ? { name: A.name, color: '#ff2f3c', glow: '#ffc24a', mood: free ? 'proud' : 'shock', t: 1.3, maxR: 80, vis: [W2 * .53, H2 * .27, W2 * .97, H2 * .97], star: isVietnam(A.name) } : null;   // Việt Nam: có sao vàng của quốc kỳ
      const t0 = stillTime(i0), t1 = stillTime(i1), base = Plan.stateAt(tl, t1).cam;
      // Bên phải: PHÓNG TO vừa khít thế lực hiện tại (phần lãnh thổ chính chiếm ~90% bề rộng nửa ảnh / ~70% chiều cao, như thumbnail «so sánh» của các kênh bản đồ). Bên trái: vừa khít thế lực thời xưa nhưng không nhỏ hơn 27% khung bên phải (xưa nhỏ thì phóng gần hơn, để bản đồ vẫn TO và đọc được).
      const camR = keys.length ? fitCam(base, coreKeys(keys), W2 * .74, H2 * .59, W2 * .46, H2 * .72, 0, 4) : { ...base, span: base.span * .8 };
      const camL = L ? fitCam(base, coreKeys(L.units), W2 * .26, H2 * .59, W2 * .46, H2 * .72, camR.span * .27, 4) : keys.length ? fitCam(base, coreKeys(keys), W2 * .26, H2 * .59, W2 * .46, H2 * .72, 0, 4) : { ...camR };   // chưa có thế lực xưa: cùng vùng đất đó ở nửa trái (đất trống), không phải một vùng khác
      thumbCv = thumbCv || mkSize(W2, H2); thumbCv2 = thumbCv2 || mkSize(W2, H2);
      drawFrame(t0, { bare: true, clean: true, cam: camL, pop: popL });
      { const x = thumbCv.getContext('2d'); x.clearRect(0, 0, W2, H2); x.drawImage(canvas, 0, 0); }
      starSpot = null;
      drawFrame(t1, { bare: true, clean: true, cam: camR, pop: popR });
      { const x = thumbCv2.getContext('2d'); x.clearRect(0, 0, W2, H2); x.drawImage(canvas, 0, 0); }
      // đường nứt: các điểm tâm vết nứt (tỉ lệ khung)
      const P = [[.548, -.03], [.505, .2], [.542, .215], [.488, .47], [.526, .485], [.468, .75], [.502, .765], [.452, 1.03]].map(([x, y]) => [x * W2, y * H2]);
      const crack = () => { c.beginPath(); P.forEach(([x, y], k) => k ? c.lineTo(x, y) : c.moveTo(x, y)); };
      const half = side => { c.beginPath(); c.moveTo(side < 0 ? -20 : W2 + 20, P[0][1]); P.forEach(([x, y]) => c.lineTo(x, y)); c.lineTo(side < 0 ? -20 : W2 + 20, P[P.length - 1][1]); c.closePath(); };
      const sat = toon() ? 1.2 : 1.6;
      c.save(); half(-1); c.clip();   // TRÁI: nhạt, hơi lạnh
      c.filter = free ? 'saturate(.3) contrast(1.12) brightness(.82)' : 'saturate(.9) contrast(1.06) brightness(.98)'; c.drawImage(thumbCv, 0, 0); c.filter = 'none';
      c.fillStyle = free ? 'rgba(70,20,20,.28)' : 'rgba(30,70,140,.12)'; c.fillRect(0, 0, W2, H2); c.restore();
      c.save(); half(1); c.clip();   // PHẢI: rực, vầng sáng ấm
      c.filter = `saturate(${sat}) contrast(1.1) brightness(1.02)`; c.drawImage(thumbCv2, 0, 0); c.filter = 'none';
      c.globalCompositeOperation = 'screen'; rays(c, W2 * .74, H2 * .52, .2, '255,230,170', .14);
      const glow = [['255,170,90', '255,120,40'], ['255,110,160', '220,40,110'], ['110,210,255', '40,140,230']][v % 3];   // tạo lại: đổi màu vầng sáng bên phải
      const gl = c.createRadialGradient(W2 * .74, H2 * .52, 30, W2 * .74, H2 * .52, W2 * .42); gl.addColorStop(0, `rgba(${glow[0]},.2)`); gl.addColorStop(1, `rgba(${glow[1]},0)`);
      c.fillStyle = gl; c.fillRect(0, 0, W2, H2); c.restore();
      // tối viền + tối đỉnh cho năm, tối đáy cho nhân vật
      c.save();
      const vg = c.createRadialGradient(W2 / 2, H2 * .5, H2 * .34, W2 / 2, H2 * .5, W2 * .68); vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(4,8,20,.5)');
      c.fillStyle = vg; c.fillRect(0, 0, W2, H2);
      const tg = c.createLinearGradient(0, 0, 0, H2 * .42); tg.addColorStop(0, 'rgba(4,8,20,.55)'); tg.addColorStop(1, 'rgba(4,8,20,0)'); c.fillStyle = tg; c.fillRect(0, 0, W2, H2 * .42);
      const bt = c.createLinearGradient(0, H2 * .62, 0, H2); bt.addColorStop(0, 'rgba(4,8,20,0)'); bt.addColorStop(1, 'rgba(4,8,20,.5)'); c.fillStyle = bt; c.fillRect(0, H2 * .62, W2, H2 * .38);
      c.restore();
      if (starSpot) drawStar(c, starSpot);   // sao vàng quốc kỳ (Việt Nam)
      // vết nứt tia sét: viền đen có quầng vàng, lõi trắng
      c.save(); c.lineJoin = 'miter'; c.miterLimit = 8; c.lineCap = 'butt';
      crack(); c.shadowColor = 'rgba(255,214,80,.95)'; c.shadowBlur = 46; c.strokeStyle = '#0b0705'; c.lineWidth = 50; c.stroke(); c.shadowColor = 'transparent';
      crack(); c.strokeStyle = '#ffffff'; c.lineWidth = 28; c.stroke();
      crack(); c.strokeStyle = '#ffe9a0'; c.lineWidth = 9; c.stroke();
      c.restore();
      // năm RẤT TO hai bên
      bigYear(c, e0.year, W2 * .25, 232, { maxW: W2 * .38, rot: -.035 });
      bigYear(c, e1.year, W2 * .75, 232, { maxW: W2 * .38, gold: true, rot: .03 });
      // mặt nhân vật nằm TRÊN lãnh thổ (popFace): trái bình thản, phải choáng ngợp
    }
    // Chữ RẤT TO viền đen (tên phe, «VS», khoảng năm): cùng kiểu với bigYear nhưng cho chuỗi bất kỳ; fit: bề rộng tối đa.
    function bigWord(c, str, cx, baseY, { maxW = 700, maxSize = 230, gold = false, rot = 0, tint = null } = {}) {
      c.save(); c.font = `900 100px ${IMPACT}`;
      const w100 = c.measureText(str).width; c.restore();
      const size = Math.min(maxSize, maxW / Math.max(1, w100) * 100), sw = size * .2;
      c.save(); c.translate(cx, baseY); c.rotate(rot); c.lineJoin = 'round'; c.miterLimit = 2; c.textBaseline = 'alphabetic'; c.textAlign = 'center'; c.font = `900 ${size}px ${IMPACT}`;
      c.save(); c.translate(0, size * .07); c.strokeStyle = 'rgba(0,0,0,.55)'; c.lineWidth = sw * 1.12; c.shadowColor = 'rgba(0,0,0,.6)'; c.shadowBlur = size * .12; c.strokeText(str, 0, 0); c.restore();
      c.strokeStyle = '#0b0705'; c.lineWidth = sw; c.strokeText(str, 0, 0);
      const g = c.createLinearGradient(0, -size * .78, 0, 0);
      if (tint) { g.addColorStop(0, tint[0]); g.addColorStop(1, tint[1]); } else if (gold) { g.addColorStop(0, '#fff27a'); g.addColorStop(.55, '#ffd21f'); g.addColorStop(1, '#ff9d0a'); } else { g.addColorStop(0, '#ffffff'); g.addColorStop(1, '#d9e4f7'); }
      c.fillStyle = g; c.fillText(str, 0, 0);
      c.restore();
    }
    function burst(c, x, y, R, spikes, rot, fill, line) {
      c.save(); c.beginPath();
      for (let k = 0; k < spikes * 2; k++) { const a = rot + k * Math.PI / spikes, r = k % 2 ? R * .55 : R * (.92 + .1 * Math.sin(k * 7.3)); c.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r); }
      c.closePath(); c.lineJoin = 'round'; c.lineWidth = R * .07; c.fillStyle = fill; c.strokeStyle = line; c.fill(); c.stroke(); c.restore();
    }
    // «Đối đầu» (video chiến tranh): hai phe lớn nhất ở giai đoạn giao tranh quyết liệt nhất, xanh đối đỏ, mặt giận dữ nhìn nhau qua mặt trận có nổ lửa; «VS» ở giữa, khoảng năm của cuộc chiến ở trên, tên hai phe ở dưới.
    // Trả về false (không vẽ gì) nếu kịch bản không có giai đoạn nào có hai thế lực để đối đầu: khi đó dùng «Trước / Sau».
    function drawClash() {
      const c = ctx, W2 = width, H2 = height, eras = tl.eras || [];
      let best = null;
      eras.forEach((e, i) => {
        const rs = (e.realms || []).filter(r => r.units && r.units.length).sort((a, b) => b.units.length - a.units.length);
        if (rs.length < 2) return;
        const score = Math.min(rs[0].units.length, rs[1].units.length) + (i + 1) * .001;
        if (!best || score > best.score) best = { i, rs: [rs[0], rs[1]], score };
      });
      if (!best) return false;
      // Điểm giáp mặt: cặp đơn vị (một của mỗi phe) gần nhau nhất; ảnh bìa chỉ lấy khung quanh chỗ đó (mặt trận), không phóng ra cả hai liên minh trải khắp thế giới.
      const cen = k => { if (String(k).startsWith('B:')) return null; try { return centroidOf(k) || null; } catch { return null; } };
      const km = (a, b) => { const p = Math.PI / 180, dLat = (b[1] - a[1]) * p, dLon = (b[0] - a[0]) * p, h = Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * p) * Math.cos(b[1] * p) * Math.sin(dLon / 2) ** 2; return 12742 * Math.asin(Math.min(1, Math.sqrt(h))); };
      const pts = r => r.units.map(k => ({ k, c: cen(k) })).filter(x => x.c);
      const pa = pts(best.rs[0]), pb = pts(best.rs[1]);
      if (!pa.length || !pb.length) return false;
      let near = null;
      for (const a of pa) for (const b of pb) { const d = km(a.c, b.c); if (!near || d < near.d) near = { d, a: a.c, b: b.c }; }
      const mid = [(near.a[0] + near.b[0]) / 2, (near.a[1] + near.b[1]) / 2], reach = Math.max(1800, near.d * 1.6 + 1200);
      const pick = list => { const sorted = list.map(x => ({ ...x, d: km(x.c, mid) })).sort((p, q) => p.d - q.d); const near2 = sorted.filter(x => x.d <= reach); return (near2.length >= 2 ? near2 : sorted.slice(0, 3)).slice(0, 14).map(x => x.k); };
      const ka = pick(pa), kb = pick(pb);
      const sideA = { ...best.rs[0], units: ka }, sideB = { ...best.rs[1], units: kb };
      const lonMean = ks => ks.reduce((t2, k) => t2 + ((cen(k) || [0])[0]), 0) / Math.max(1, ks.length);
      const [L, R] = lonMean(ka) <= lonMean(kb) ? [sideA, sideB] : [sideB, sideA];
      const t = stillTime(best.i), base = Plan.stateAt(tl, t).cam;
      // Khung hình theo tâm các đơn vị quanh mặt trận (không theo hộp bao: Pháp/Nga... có lãnh thổ hải ngoại hay vắt kinh tuyến làm hộp bao phình ra cả châu lục).
      const cs = [...L.units, ...R.units].map(cen).filter(Boolean), lo = cs.map(q => q[0]), la = cs.map(q => q[1]);
      const lo0 = Math.min(...lo), lo1 = Math.max(...lo), la0 = Math.min(...la), la1 = Math.max(...la), lat0 = (la0 + la1) / 2;
      const cam0 = { ...base, lon: (lo0 + lo1) / 2, lat: lat0, span: clamp(Math.max((lo1 - lo0) * 1.5 + 8, (merY(la1) - merY(la0)) / DEG * 2.4 + 8, 34), 34, 120) };
      const pr0 = projector(cam0), cam = { ...cam0, lat: unMer(merY(lat0) - (CY - H2 * .6) / pr0.S) };
      const pops = {
        [L.name]: { name: L.name, color: '#2e6bff', glow: '#9fd2ff', mood: 'angry', t: 1.3, maxR: 84, vis: [W2 * .03, H2 * .3, W2 * .4, H2 * .82] },
        [R.name]: { name: R.name, color: '#ff2f3c', glow: '#ffb347', mood: 'angry', t: 1.3, maxR: 84, vis: [W2 * .6, H2 * .3, W2 * .97, H2 * .82] }
      };
      starSpot = null;
      const st = drawFrame(t, { bare: true, clean: true, cam, pops, noFace: true });   // bản đồ + màu hai phe; mặt vẽ sau cùng để nằm trên khói và vụ nổ
      thumbCv = thumbCv || mkSize(W2, H2);
      { const x = thumbCv.getContext('2d'); x.clearRect(0, 0, W2, H2); x.drawImage(canvas, 0, 0); }
      // bản đồ tối và đục hơn: không khí chiến tranh
      c.save(); c.filter = 'saturate(.8) contrast(1.15) brightness(.78)'; c.drawImage(thumbCv, 0, 0); c.filter = 'none'; c.restore();
      c.save();
      const fire = c.createRadialGradient(W2 / 2, H2 * .58, 20, W2 / 2, H2 * .58, W2 * .5); fire.addColorStop(0, 'rgba(255,140,40,.55)'); fire.addColorStop(.5, 'rgba(210,50,20,.22)'); fire.addColorStop(1, 'rgba(120,10,10,0)');
      c.globalCompositeOperation = 'screen'; c.fillStyle = fire; c.fillRect(0, 0, W2, H2); c.globalCompositeOperation = 'source-over';
      const vg = c.createRadialGradient(W2 / 2, H2 * .5, H2 * .3, W2 / 2, H2 * .5, W2 * .7); vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(20,0,0,.72)'); c.fillStyle = vg; c.fillRect(0, 0, W2, H2);
      const tg = c.createLinearGradient(0, 0, 0, H2 * .4); tg.addColorStop(0, 'rgba(10,0,0,.7)'); tg.addColorStop(1, 'rgba(10,0,0,0)'); c.fillStyle = tg; c.fillRect(0, 0, W2, H2 * .4);
      const bt = c.createLinearGradient(0, H2 * .62, 0, H2); bt.addColorStop(0, 'rgba(10,0,0,0)'); bt.addColorStop(1, 'rgba(10,0,0,.78)'); c.fillStyle = bt; c.fillRect(0, H2 * .62, W2, H2 * .38);
      // khói bốc lên từ mặt trận
      for (const [x, y, r, a] of [[.47, .74, 120, .34], [.54, .68, 150, .3], [.5, .85, 190, .36], [.4, .62, 90, .22], [.6, .6, 100, .24]]) {
        const g = c.createRadialGradient(W2 * x, H2 * y, 4, W2 * x, H2 * y, r); g.addColorStop(0, `rgba(18,14,14,${a})`); g.addColorStop(1, 'rgba(18,14,14,0)'); c.fillStyle = g; c.fillRect(W2 * x - r, H2 * y - r, r * 2, r * 2);
      }
      c.restore();
      // vụ nổ ở mặt trận (giữa hai phe)
      burst(c, W2 * .5, H2 * .56, 215, 14, .2, '#ff4b1f', '#1a0804');
      burst(c, W2 * .5, H2 * .56, 160, 12, .5, '#ffb21f', '#1a0804');
      burst(c, W2 * .5, H2 * .56, 96, 10, .1, '#fff3b0', '#1a0804');
      burst(c, W2 * .385, H2 * .74, 96, 11, .7, '#ff7a1f', '#1a0804');
      burst(c, W2 * .385, H2 * .74, 58, 9, .2, '#ffe27a', '#1a0804');
      burst(c, W2 * .615, H2 * .4, 84, 10, .4, '#ff7a1f', '#1a0804');
      burst(c, W2 * .615, H2 * .4, 50, 9, .9, '#ffe27a', '#1a0804');
      bigWord(c, 'VS', W2 * .5, H2 * .56 + 70, { maxW: 280, maxSize: 210, gold: true, rot: -.05 });
      // hai nhân vật giận dữ nhìn nhau (vẽ sau vụ nổ để luôn thấy mặt)
      { const pr = projector(cam), spots = (st.era.markers || []).map(m => pr.P(m.at[0], m.at[1])); [L, R].forEach(r => popFace(c, r, pr, spots, t, { pops })); }
      // khoảng năm của cuộc chiến
      const S = Plan.strings(tl.lang), y0 = eras[0].year, y1 = eras[eras.length - 1].year, yr = y => `${Math.abs(Math.round(y))}${y < 0 ? ' ' + S.bcTag : ''}`;
      bigWord(c, y0 === y1 ? yr(y0) : `${yr(y0)} – ${yr(y1)}`, W2 / 2, 212, { maxW: W2 * .7, maxSize: 215, rot: -.01 });
      // tên hai phe
      const nm = r => String(r.name || '').toLocaleUpperCase(tl.lang);
      bigWord(c, nm(L), W2 * .25, H2 - 58, { maxW: W2 * .42, maxSize: 110, tint: ['#e8f3ff', '#7fb6ff'], rot: -.02 });
      bigWord(c, nm(R), W2 * .75, H2 - 58, { maxW: W2 * .42, maxSize: 110, tint: ['#fff0e0', '#ff9a73'], rot: .02 });
      return true;
    }
    // «Chiến dịch» (video chiến tranh / đế chế có nhân vật): bản đồ phóng vào nơi diễn ra, MŨI TÊN trắng viền đen to chỉ hướng tiến quân, CHÂN DUNG nhân vật chính của chủ đề ở bên phải
    // (ảnh do Muse vẽ theo tên nhân vật trong kịch bản; chưa có ảnh thì dùng mặt hoạt hình của thế lực chính), CÂU HỎI TO viền đen hai dòng trắng + vàng ở góc dưới trái
    // («Why could no one defeat him?» / «How did Russia get so big?»). Trả về false nếu kịch bản không có giai đoạn nào có lãnh thổ để vẽ.
    function arrowTo(c, a, b, bend, w) {
      const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy) || 1, nx = -dy / len, ny = dx / len, q = [(a[0] + b[0]) / 2 + nx * len * bend, (a[1] + b[1]) / 2 + ny * len * bend];
      const hl = Math.min(w * 2.6, len * .45), tx = b[0] - q[0], ty = b[1] - q[1], tl2 = Math.hypot(tx, ty) || 1, ux = tx / tl2, uy = ty / tl2, base = [b[0] - ux * hl, b[1] - uy * hl];
      const shaft = () => { c.beginPath(); c.moveTo(a[0], a[1]); c.quadraticCurveTo(q[0], q[1], base[0], base[1]); };
      const head = () => { c.beginPath(); c.moveTo(b[0], b[1]); c.lineTo(base[0] - uy * w * 1.35, base[1] + ux * w * 1.35); c.lineTo(base[0] + uy * w * 1.35, base[1] - ux * w * 1.35); c.closePath(); };
      c.save(); c.lineCap = 'round'; c.lineJoin = 'round';
      c.shadowColor = 'rgba(0,0,0,.7)'; c.shadowBlur = 26; c.shadowOffsetY = 8;
      shaft(); c.strokeStyle = '#0b0705'; c.lineWidth = w + 16; c.stroke(); head(); c.fillStyle = '#0b0705'; c.strokeStyle = '#0b0705'; c.lineWidth = 16; c.fill(); c.stroke();
      c.shadowColor = 'transparent';
      shaft(); c.strokeStyle = '#ffffff'; c.lineWidth = w; c.stroke(); head(); c.fillStyle = '#ffffff'; c.fill();
      c.restore();
    }
    function headlineBlock(c, text, x, bottom, maxW, maxLines = 3) {
      const words = String(text || '').split(/\s+/).filter(Boolean);
      if (!words.length) return;
      let size = 150, lines = [];
      for (const sz of [150, 138, 126, 116, 106, 98, 90, 82, 74, 66]) {
        size = sz; c.font = `900 ${sz}px ${IMPACT}`; lines = []; let cur = '';
        for (const w of words) { const t = cur ? cur + ' ' + w : w; if (cur && c.measureText(t).width > maxW) { lines.push(cur); cur = w; } else cur = t; }
        if (cur) lines.push(cur);
        if (lines.length <= maxLines && lines.every(l => c.measureText(l).width <= maxW)) break;
      }
      c.save(); c.textAlign = 'left'; c.textBaseline = 'alphabetic'; c.lineJoin = 'round'; c.miterLimit = 2; c.font = `900 ${size}px ${IMPACT}`;
      const lh = size * 1.04, sw = size * .2, y0 = bottom - (lines.length - 1) * lh;
      lines.forEach((ln, i) => {
        const y = y0 + i * lh, last = i === lines.length - 1 && lines.length > 1 || lines.length === 1;
        c.save(); c.translate(0, size * .07); c.strokeStyle = 'rgba(0,0,0,.55)'; c.lineWidth = sw * 1.12; c.shadowColor = 'rgba(0,0,0,.6)'; c.shadowBlur = size * .12; c.strokeText(ln, x, y); c.restore();
        c.strokeStyle = '#0b0705'; c.lineWidth = sw; c.strokeText(ln, x, y);
        const g = c.createLinearGradient(0, y - size * .78, 0, y);
        if (last) { g.addColorStop(0, '#fff27a'); g.addColorStop(.55, '#ffd21f'); g.addColorStop(1, '#ff9d0a'); } else { g.addColorStop(0, '#ffffff'); g.addColorStop(1, '#dfe8f7'); }
        c.fillStyle = g; c.fillText(ln, x, y);
      });
      c.restore();
    }
    // Editorial troop illustration: generic historical dress, not unit
    // positions or strength. The outline reads at small thumbnail sizes.
    function atlasGuard(c,x,y,s,tint,look=1) {
      c.save();c.translate(x,y);c.scale(s*look,s);
      const poly=(pts,fill,stroke='#121a25',lw=3)=>{c.beginPath();for(let i=0;i<pts.length;i++)i?c.lineTo(...pts[i]):c.moveTo(...pts[i]);c.closePath();c.fillStyle=fill;c.fill();c.strokeStyle=stroke;c.lineWidth=lw;c.lineJoin='round';c.stroke();};
      c.fillStyle='#10172493';c.beginPath();c.ellipse(0,0,26,6,0,0,TAU);c.fill();
      poly([[-13,-31],[12,-31],[16,-5],[8,0],[0,-17],[-5,0],[-16,-1]],'#2d313b','#111722',4);
      poly([[-11,-82],[10,-82],[20,-65],[17,-40],[14,-22],[-16,-22],[-20,-59]],'rgba(8,13,22,.73)','#f6e8bc',3);
      poly([[-9,-81],[10,-81],[17,-67],[11,-36],[-13,-36],[-16,-65]],tint,'#171d26',3);
      poly([[-14,-66],[-21,-49],[-16,-34],[-8,-40],[-9,-60]],'#8e7967');
      poly([[12,-65],[20,-51],[15,-36],[10,-40],[11,-60]],'#8e7967');
      c.strokeStyle='#eccc81';c.lineWidth=3;c.beginPath();c.moveTo(-10,-47);c.lineTo(11,-43);c.stroke();
      c.fillStyle='#dcc4a6';c.beginPath();c.ellipse(1,-83,10,11,0,0,TAU);c.fill();c.strokeStyle='#121a25';c.lineWidth=3;c.stroke();
      poly([[-13,-86],[-9,-98],[-3,-102],[8,-99],[14,-88],[11,-84],[-13,-84]],'#aa915a','#171d26',3);
      c.strokeStyle='#e7cca0';c.lineWidth=2;c.beginPath();c.moveTo(-10,-94);c.lineTo(-4,-99);c.lineTo(5,-98);c.stroke();
      c.restore();
    }

    function thumbnailGuards(c, pr, keys, arrows, bounds, color) {
      const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
      const clean=(p,edge)=>{
        const a=edge.a,b=edge.p,v=[b[0]-a[0],b[1]-a[1]],d=v[0]*v[0]+v[1]*v[1]||1;
        const q=clamp(((p[0]-a[0])*v[0]+(p[1]-a[1])*v[1])/d,0,1);
        return dist(p,[a[0]+v[0]*q,a[1]+v[1]*q])>90 && dist(p,b)>125;
      };
      const anchors=keys.map(k=>centroidOf(k)).filter(Boolean).map(p=>pr.P(...p));
      const offsets=[[0,0],[38,68],[-38,64],[54,-56],[-58,-54],[90,75],[-92,74],[150,12],[-150,12],[0,142],[0,-110]];
      const positions=anchors.flatMap(p=>offsets.map(([dx,dy])=>[p[0]+dx,p[1]+dy]));
      // When the exact region anchor is next to an arrow, move the vignette
      // to free space in the map panel. It isn't a position on an order of battle.
      const free=[];
      for(let x=bounds.left+86;x<=bounds.right-65;x+=52)for(let y=bounds.top+125;y<=bounds.bottom-4;y+=47)free.push([x,y]);
      const near=p=>anchors.length?Math.min(...anchors.map(a=>dist(a,p))):dist(p,[(bounds.left+bounds.right)/2,(bounds.top+bounds.bottom)/2]);
      free.sort((a,b)=>near(a)-near(b));
      positions.push(...free);
      const placed=[];
      for(const p of positions){
        if(placed.length===2)break;
        if(p[0]<bounds.left+73||p[0]>bounds.right-64||p[1]<bounds.top+118||p[1]>bounds.bottom||!arrows.every(x=>clean([p[0],p[1]-48],x))||placed.some(x=>dist(p,x)<139))continue;
        placed.push(p);
      }
      for(const [j,[x,y]] of placed.entries()){
        atlasGuard(c,x-18,y-8,.83,Docu.mix(color,'#e9be72',.28),1);
        atlasGuard(c,x+13,y,1.02,Docu.mix(color,'#d8b77c',.12),-1);
      }
      return placed.length;
    }

    function drawCampaign(portrait, v = 0, highlightGrowth = false) {
      const c = ctx, W2 = width, H2 = height, eras = tl.eras || [];
      const left = Boolean(portrait) && v % 2 === 1;   // «Tạo lại thumbnail»: lần lẻ đặt chân dung bên TRÁI, bản đồ bên phải
      const headlineWords=String(tl.title||'')+' '+String(tl.headline||'');
      const cands = eras.flatMap((e,i) => {
        const realms=(e.realms||[]).filter(r=>r.units?.length).sort((a,b)=>b.units.length-a.units.length);
        const main=realms[0];
        if(!main)return [];
        // Cover art highlights a mapped subject, not an inferred movement.
        const named=(e.markers||[]).filter(m=>['capital','city','temple'].includes(m.type)&&m.at?.length===2&&m.at.every(Number.isFinite));
        const match=named.find(m=>m.name?.length>2&&headlineWords.toLowerCase().includes(m.name.toLowerCase()));
        const keyPlace=match||named.find(m=>m.type==='capital');
        const lead=bigUnit(coreKeys(main.units)), focal=keyPlace?.at || (lead&&centroidOf(lead));
        return focal ? [{i,main,focal,score:Math.min(main.units.length,14)+(match?18:keyPlace?5:0)+i*.001}] : [];
      }).sort((a,b)=>b.score-a.score);
      if(!cands.length) return false;
      let {i,main,focal}=cands[Math.floor(v/2)%Math.min(cands.length,3)];
      let expansion=[];
      if(highlightGrowth&&['empire','dynasty','country'].includes(tl.kind)){
        const candidates=thumbnailGrowth(eras);
        const offset=Math.floor(v/2)%Math.max(1,Math.min(candidates.length,3));
        for(const item of [...candidates.slice(offset),...candidates.slice(0,offset)]){
          const bounds=campaignMapBounds(W2,H2,{portrait:Boolean(portrait),portraitLeft:left});
          const {left:leftEdge,right:rightEdge,top,bottom}=bounds;
          const atX=(leftEdge+rightEdge)/2, atY=(top+bottom)/2;
          const significant=coreKeys(item.added).filter(k=>centroidOf(k)).sort((a,b)=>{
            const size=k=>{const u=geo.units.get(k),b=u?.bb;return b?(b[2]-b[0])*(b[3]-b[1]):0;};return size(b)-size(a);
          }).slice(0,24);
          if(significant.length<2)continue;
          const base=Plan.stateAt(tl,stillTime(item.i)).cam;
          const next=fitCam(base,significant,atX,atY,(rightEdge-leftEdge)*.81,(bottom-top)*.72,3.8,6);
          const pr=projector(next);
          const arrows=growthPointers(significant.map(k=>({key:k,p:pr.P(...centroidOf(k))})),bounds,H2);
          if(arrows.length>=2){i=item.i;main=item.realm;expansion=arrows;expansion.cam=next;break;}
        }
      }
      const t=stillTime(i),base=Plan.stateAt(tl,t).cam;
      const tx=W2*(portrait?(left?.70:.385):.60),ty=H2*.38;
      const keys=coreKeys(main.units);
      const fitted=fitCam(base,keys,tx,ty,W2*(portrait?.53:.77),H2*.62,4,6);
      const span=clamp(fitted.span*.83,3.8,130), S0=W2/(span*DEG);
      const cam=expansion.cam || { ...base,span,lon:focal[0]+(W2/2-tx)/S0/DEG,lat:unMer(merY(focal[1])+(ty-CY)/S0) };
      const pops = {};   // không có chân dung thì bản đồ nằm giữa khung; không vẽ mặt hoạt hình thay cho nhân vật thật của chủ đề
      starSpot = null;
      drawFrame(t, { bare: true, clean: true, cam, pops, noFace: true, noMarkers: true });
      thumbCv = thumbCv || mkSize(W2, H2);
      { const x = thumbCv.getContext('2d'); x.clearRect(0, 0, W2, H2); x.drawImage(canvas, 0, 0); }
      c.save(); c.filter = 'saturate(.95) contrast(1.12) brightness(.86)'; c.drawImage(thumbCv, 0, 0); c.filter = 'none';
      const tint = [null, 'rgba(24,60,140,.20)', 'rgba(150,30,20,.18)'][v % 3];   // tạo lại: đổi tông màu (lạnh / đỏ) cho khác hẳn lần trước
      if (tint) { c.globalCompositeOperation = 'multiply'; c.fillStyle = tint; c.fillRect(0, 0, W2, H2); c.globalCompositeOperation = 'source-over'; }
      c.restore();
      c.save();
      const vg = c.createRadialGradient(W2 * (left ? .6 : .4), H2 * .45, H2 * .3, W2 * .5, H2 * .5, W2 * .72); vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(6,4,10,.62)'); c.fillStyle = vg; c.fillRect(0, 0, W2, H2);
      const bt = c.createLinearGradient(0, H2 * .5, 0, H2); bt.addColorStop(0, 'rgba(6,4,10,0)'); bt.addColorStop(1, 'rgba(6,4,10,.86)'); c.fillStyle = bt; c.fillRect(0, H2 * .5, W2, H2 * .5);
      c.restore();
      const pr=projector(cam);
      const storyPin=pr.P(focal[0],focal[1]);
      const pointerStart=[W2*(left?.91:.086),H2*.55];
      if(expansion.length){
        // Each arrow is an annotation from an independent margin, toward a
        // different new area. It does not imply a point of origin on the map.
        for(const edge of expansion){
          c.save();c.fillStyle='#f5b64573';c.strokeStyle='#ffe59e';c.lineWidth=4;
          const shape=unitPath(edge.key,pr);c.fill(shape);c.stroke(shape);c.restore();
        }
        for(const edge of expansion){
          pinRing(c,edge.p[0],edge.p[1],'#ffcf66',22);
          const B=[lerp(edge.p[0],edge.a[0],19/edge.len),lerp(edge.p[1],edge.a[1],19/edge.len)];
          arrowTo(c,edge.a,B,0,W2*.016);
        }
      }else{
        // Single mapped subject: one pointer. Don't add arrows just for effect.
        const P=storyPin,A=pointerStart;
        const len=Math.hypot(P[0]-A[0],P[1]-A[1])||1;
        const B=[lerp(P[0],A[0],21/len),lerp(P[1],A[1],21/len)];
        pinRing(c,P[0],P[1],'#ffcf66',25);
        arrowTo(c,A,B,left?.15:-.16,W2*.021);
      }
      if(highlightGrowth && ['war','empire','dynasty'].includes(tl.kind)){
        const regions=(eras[i]?.realms||[]).slice().sort((a,b)=>(b.units?.length||0)-(a.units?.length||0));
        const units=[...new Set(regions.slice(0,2).flatMap(r=>coreKeys(r.units||[])))].slice(0,24);
        const bounds=campaignMapBounds(W2,H2,{portrait:Boolean(portrait),portraitLeft:left,guards:true,expansion:Boolean(expansion.length)});
        thumbnailGuards(c,pr,units,expansion.length?expansion:[{a:pointerStart,p:storyPin}],main.color||'#af6351');
      }
      // chân dung bên phải (viền mờ dần để hòa vào bản đồ) hoặc mặt hoạt hình của thế lực chính
      if (portrait && portrait.width) {
        const ph = expansion.length ? Math.min(H2*.94, W2*.40*portrait.height/portrait.width) : H2, pw = portrait.width / portrait.height * ph, px = left ? -pw * .06 : W2 - pw * .94, py = H2 - ph + H2 * .02;
        thumbCv2 = thumbCv2 || mkSize(W2, H2);
        const x2 = thumbCv2.getContext('2d'); x2.clearRect(0, 0, W2, H2); x2.imageSmoothingQuality = 'high'; x2.save(); if (left) { x2.translate(2 * px + pw, 0); x2.scale(-1, 1); } x2.drawImage(portrait, px, py, pw, ph); x2.restore();   // bên trái thì lật ngang để nhân vật vẫn nhìn vào bản đồ
        // Nền đen của ảnh chân dung → trong suốt bằng cutBackground (chỉ vùng nền nối liền mép ảnh; phần tối bên trong nhân vật giữ nguyên).
        try {
          const gx = clamp(Math.floor(px), 0, W2 - 1), gy = clamp(Math.floor(py), 0, H2 - 1), gw = Math.min(W2 - gx, Math.ceil(pw)), gh = Math.min(H2 - gy, Math.ceil(ph));
          const img = x2.getImageData(gx, gy, gw, gh);
          if (cutBackground(img.data, gw, gh, { top: py >= 0, left: px >= 0, right: px + pw <= W2, bottom: py + ph <= H2 })) x2.putImageData(img, gx, gy);
        } catch { /* không đọc được điểm ảnh: dùng ảnh nguyên */ }
        x2.globalCompositeOperation = 'destination-in';
        const mk = x2.createLinearGradient(px, 0, px + pw, 0); if (left) { mk.addColorStop(0, 'rgba(0,0,0,1)'); mk.addColorStop(.72, 'rgba(0,0,0,1)'); mk.addColorStop(1, 'rgba(0,0,0,0)'); } else { mk.addColorStop(0, 'rgba(0,0,0,0)'); mk.addColorStop(.28, 'rgba(0,0,0,1)'); mk.addColorStop(1, 'rgba(0,0,0,1)'); } x2.fillStyle = mk; x2.fillRect(0, 0, W2, H2);
        x2.globalCompositeOperation = 'destination-in';
        const mv = x2.createLinearGradient(0, 0, 0, H2); mv.addColorStop(0, 'rgba(0,0,0,.2)'); mv.addColorStop(.18, 'rgba(0,0,0,1)'); mv.addColorStop(1, 'rgba(0,0,0,1)'); x2.fillStyle = mv; x2.fillRect(0, 0, W2, H2);
        x2.globalCompositeOperation = 'source-over';
        c.save(); c.shadowColor = 'rgba(255,190,110,.55)'; c.shadowBlur = 40; c.drawImage(thumbCv2, 0, 0); c.restore();
      }
      headlineBlock(c, tl.headline || (Plan.headlineOf ? Plan.headlineOf({ lang: tl.lang, title: tl.title, subtitle: tl.subtitle, hook: tl.hook, country: tl.country }) : ''), left ? W2 * .4 : 60, H2 - 52, left ? W2 * .56 : W2 * .62, expansion.length ? 2 : 3);
      return true;
    }
    // Editorial atlas cover: actual scripted route OR a comparison of mapped
    // extents, never synthetic arrows between political regions.
    function drawAtlas(portrait, variant) {
      const eras=tl.eras||[], W=width,H=height,c=ctx;
      const places= e=>(e.realms||[]).filter(r=>r.units?.length);
      const civil=['migration','trade','journey'].includes(tl.storyMode);
      const travel=civil?eras.flatMap(e=>{
        const routes=tl.storyMode==='migration'?(e.migrationLegs||[]):(e.routes||[]);
        return routes.filter(r=>r.points?.length>1 && r.transport!=='unknown' &&
          atlasRouteFit(r.points,W,H,CY))
          .map(r=>({e,r,score:Number(Boolean(r.cue))*4+Number(Boolean(r.from&&r.to))*3+Math.min(3,r.points.length)}));
      }).sort((a,b)=>b.score-a.score||a.e.index-b.e.index):[];
      const cand=eras.filter(e=>places(e).length);
      const signature=e=>new Set(places(e).flatMap(r=>r.units.map(k=>r.name+'\0'+k)));
      const comparisons=cand.slice(1).map((e,i)=>{
        const old=cand[i],a=signature(old),b=signature(e);
        return {e,old,diff:[...a].filter(k=>!b.has(k)).length+[...b].filter(k=>!a.has(k)).length};
      }).filter(p=>p.diff&&p.e.year!==p.old.year).sort((a,b)=>b.diff-a.diff||a.e.index-b.e.index);
      const take=items=>items.length?items[variant%Math.min(4,items.length)]:null;
      const trip=take(travel), pair=trip?null:take(comparisons), main=trip?.e||pair?.e||take(cand);
      if(!main)return false;
      const withFace=Boolean(portrait?.width), range=Boolean(pair), mapX=W*(withFace?.40:.51);
      const heading=String(tl.headline||tl.hook||tl.title||'').trim().split(/\s+/).slice(0,9).join(' ').toLocaleUpperCase(tl.lang);
      // Let a strong dated change or labeled route tell the story without also
      // cramming a full sentence across the same mobile-sized composition.
      const showHeading=Boolean(heading)&&(!range&&!trip||variant%3===1);
      const mapY=H*(range?.56:.52), mapW=W*(withFace?.76:.97), mapH=H*(showHeading?.60:range?.76:.80);
      const t=stillTime(main.index), base={...Plan.stateAt(tl,t).cam};
      const groupKeys=e=>places(e).flatMap(r=>coreKeys(r.units));
      const keys=[...new Set([...groupKeys(main),...(pair?groupKeys(pair.old):[])])];
      let cam=keys.length?fitCam(base,keys,mapX,mapY,mapW,mapH,4,6):base;
      const compared = pair && keys.length > 3 ? keys.filter(k=>places(main).find(r=>r.units.includes(k))?.name !== places(pair.old).find(r=>r.units.includes(k))?.name) : [];
      if (compared.length) {
        const focus=fitCam(base,compared,mapX,mapY,mapW,mapH,4,6);
        // Tight crop on the changed region, retaining context if isolated.
        if(focus.span < cam.span*.82) cam=fitCam({...focus,span:Math.max(focus.span*1.16,cam.span*.54)},compared,mapX,mapY,mapW*.84,mapH*.82,Math.max(4,cam.span*.54),6);
      }
      const routeFit = trip && atlasRouteFit(trip.r.points,W,H,CY,{portrait:withFace,heading:showHeading});
      if (routeFit) cam={...base,span:routeFit.span,lon:routeFit.lon,lat:routeFit.lat};
      const pr=projector(cam);
      drawFrame(t,{bare:true,clean:true,cam,noFace:true,noMarkers:true});
      // Reuse the elevation tile from the renderer but choose a stronger palette
      // for the cover. Painted regions below keep only the data in the script.
      c.save();
      const sea=c.createLinearGradient(0,0,W,H);
      sea.addColorStop(0,'#143260');sea.addColorStop(.5,'#0e2f4a');sea.addColorStop(1,'#0a182b');
      c.fillStyle=sea;c.fillRect(0,0,W,H);
      const land=cache.landAll||coarse(pr);
      c.fillStyle='#5c6b78';c.strokeStyle='#b8c9d7';c.lineWidth=3.5;c.stroke(land);c.fill(land);
      const tile=(reliefOf(),reliefTile);
      c.save();c.clip(land);Docu.paintRelief(c,tile,reliefPat,viewOf(pr),{alpha:.65,fast:false,box:FULL()});
      c.strokeStyle='#a7bbcb6e';c.lineWidth=2;c.stroke(coarse(pr));c.restore();
      const palette=trip?['#2994dd','#efaf38','#74c963','#d5698d']:range?['#ef5036','#e3af4d','#56a4df','#a889d9']:['#e19428','#755bd2','#4bb6b7','#e36158'];
      const regions=places(main).slice().sort((a,b)=>b.units.length-a.units.length);
      const tags=[];
      for(const [i,r] of regions.entries()){
        const path=new Path2D();for(const k of r.units)path.addPath(unitPath(k,pr));
        const color=palette[i%palette.length], oldKeys=new Set(pair?(places(pair.old).find(z=>z.name===r.name)?.units||[]):[]);
        const g=c.createLinearGradient(0,95,W*.8,H*.88);g.addColorStop(0,Docu.mix(color,'#ffffff',.20));g.addColorStop(.64,color);g.addColorStop(1,Docu.mix(color,'#152638',.27));
        c.save();c.clip(land);c.shadowColor='#101628';c.shadowBlur=14;c.shadowOffsetY=5;
        c.strokeStyle='#15263c';c.lineWidth=14;c.stroke(path);c.shadowBlur=0;c.shadowOffsetY=0;
        c.fillStyle=r.hatch&&r.colors?.length>1?Docu.hatchPattern(c,mkSize,Docu.flat(r.colors[0]),Docu.flat(r.colors[1])):g;
        c.fill(path); c.strokeStyle='#fff0c2';c.lineWidth=5.5;c.stroke(path);
        c.save();c.clip(path);Docu.paintRelief(c,tile,reliefPat,viewOf(pr),{alpha:.28,fast:false,box:FULL()});c.restore();
        if(oldKeys.size&&r.units.some(k=>!oldKeys.has(k))){
          const older=new Path2D();for(const k of r.units)if(oldKeys.has(k))older.addPath(unitPath(k,pr));
          c.fillStyle='#5e1639c0';c.fill(older);c.strokeStyle='#ffdc8d';c.lineWidth=3;c.stroke(older);
        }
        c.restore();
        const core=bigUnit(r.units), loc=core&&centroidOf(core);
        if(loc)tags.push({r,pt:pr.P(loc[0],loc[1])});
      }
      const vign=c.createRadialGradient(mapX,mapY,420,mapX,mapY,W*.8);vign.addColorStop(0,'#07172800');vign.addColorStop(1,'#070d1bcd');
      c.fillStyle=vign;c.fillRect(0,0,W,H);
      const bottom=c.createLinearGradient(0,H*.63,0,H);bottom.addColorStop(0,'#09162400');bottom.addColorStop(1,showHeading?'#071321f3':'#0713218e');c.fillStyle=bottom;c.fillRect(0,H*.63,W,H*.37);

      if(trip){
        const points=trip.r.points.map(([x,y])=>pr.P(x,y)), A=points[0], B=points.at(-1);
        // A continuous, contrasted shaft with a head sized for the whole route,
        // not for just the final (sometimes very short) hop.
        const long=Math.hypot(B[0]-A[0],B[1]-A[1]), stroke=W*.014;
        const clampY=y=>clamp(y,H*.23,H*(showHeading?.72:.88));
        const samples=points.slice();
        pinRing(c,A[0],A[1],'#ffdc83',17);
        if(long>3&&points.length===2) {
          const dx=B[0]-A[0],dy=B[1]-A[1],bx=(A[0]+B[0])/2,by=(A[1]+B[1])/2;
          const sign=variant%2?-1:1, q=[clamp(bx-sign*dy*.22,W*.075,W*(withFace?.686:.93)),clampY(by+sign*dx*.22)];
          const bend=((q[0]-bx)*(-dy)+(q[1]-by)*dx)/(long*long);
          arrowTo(c,A,B,bend,stroke);
          for(let i=1;i<8;i++){const t=i/8,u=1-t;samples.push([u*u*A[0]+2*u*t*q[0]+t*t*B[0],u*u*A[1]+2*u*t*q[1]+t*t*B[1]]);}
        }else if(points.length>2){
          c.save();c.beginPath();c.moveTo(...A);
          for(let i=1;i<points.length-1;i++){
            const a=points[i-1],b=points[i],d=points[i+1];
            c.lineTo(lerp(a[0],b[0],.80),lerp(a[1],b[1],.80));c.quadraticCurveTo(...b,lerp(b[0],d[0],.20),lerp(b[1],d[1],.20));
          }
          c.lineTo(...B);c.lineJoin='round';c.lineCap='round';
          c.strokeStyle='#091829';c.lineWidth=stroke+18;c.stroke();c.strokeStyle='#fff9e8';c.lineWidth=stroke;c.stroke();
          let k=points.length-2;while(k>0&&Math.hypot(B[0]-points[k][0],B[1]-points[k][1])<stroke*2.6)k--;
          const p=points[k],len=Math.hypot(B[0]-p[0],B[1]-p[1]);
          if(len>5){
            const ux=(B[0]-p[0])/len,uy=(B[1]-p[1])/len,sz=Math.min(stroke*2.7,len+stroke*.7);
            const v=[B[0]-ux*sz,B[1]-uy*sz],r=stroke*1.19;
            c.beginPath();c.moveTo(B[0]+ux*stroke*.4,B[1]+uy*stroke*.4);
            c.lineTo(v[0]-uy*r,v[1]+ux*r);c.lineTo(v[0]+uy*r,v[1]-ux*r);c.closePath();
            c.strokeStyle='#091829';c.lineWidth=13;c.stroke();c.fillStyle='#fff9e8';c.fill();
          }
          c.restore();
          for(let i=1;i<points.length;i++)for(let f=.25;f<1;f+=.25)samples.push([lerp(points[i-1][0],points[i][0],f),lerp(points[i-1][1],points[i][1],f)]);
        }
        const occupied=[];
        const routeLabel=(name,pt)=>{
          if(!name)return;
          const label=String(name).trim().slice(0,31), size=36;
          c.save();c.font=`700 ${size}px ${SERIF}`;const w=c.measureText(label.toUpperCase()).width+34;c.restore();
          const boxW=w/2, maxX=W*(withFace?.72:.97), loY=H*.255,hiY=H*(showHeading?.748:.956);
          const positions=[[0,69],[0,-69],[-(boxW+42),0],[boxW+42,0],[0,115],[0,-115]].map(([dx,dy])=>[clamp(pt[0]+dx,W*.025+boxW,maxX-boxW),clamp(pt[1]+dy,loY,hiY)]);
          const dBox=([x,y],[a,b])=>Math.hypot(Math.max(0,Math.abs(x-a)-boxW),Math.max(0,Math.abs(y-b)-29));
          const cost=p=>samples.reduce((sum,u)=>sum+Math.max(0,47-dBox(p,u)),0)+occupied.reduce((sum,[x,y,w2])=>sum+(Math.abs(p[0]-x)<boxW+w2+14&&Math.abs(p[1]-y)<70?1600:0),0)+Math.hypot(p[0]-pt[0],p[1]-pt[1])*.12;
          positions.sort((a,b)=>cost(a)-cost(b));const [x,y]=positions[0];occupied.push([x,y,boxW]);tag(c,label,x,y,1,size);
        };
        if(!withFace&&routeFit?.span<1.2){
          const ww=W*.185,hh=ww*H/W, ox=W*.78, oy=H*.04;
          const center=trip.r.points[Math.floor(trip.r.points.length/2)];
          const p2=projector({span:17,lon:center[0],lat:center[1]});
          const pin=p2.P(center[0],center[1]);
          c.save();c.translate(ox,oy);c.scale(ww/W,hh/H);
          c.beginPath();c.rect(0,0,W,H);c.clip();c.fillStyle='#102641';c.fillRect(0,0,W,H);
          c.fillStyle='#8496a4';c.fill(coarse(p2));c.strokeStyle='#c4d2dc';c.lineWidth=10;c.stroke(coarse(p2));
          c.fillStyle='#ffdb72';c.strokeStyle='#102641';c.lineWidth=11;c.beginPath();c.arc(pin[0],pin[1],33,0,TAU);c.fill();c.stroke();
          c.restore();c.strokeStyle='#bdd0dd';c.lineWidth=4;c.strokeRect(ox,oy,ww,hh);
        }
        routeLabel(trip.r.from,A);routeLabel(trip.r.to,B);
      }else{
        for(const [i,{r,pt:[x,y]}] of tags.slice(0,3).entries()){
          if(x<175||y<H*.24||x>W*(withFace?.63:.89)||y>H*.77)continue;
          const label=String(r.name||'').trim().slice(0,28).toLocaleUpperCase(tl.lang);
          if(label)bigWord(c,label,x,y+22,{maxW:W*.22,maxSize:i?42:55});
        }
      }
      if(range){
        const markX=W*(withFace?.186:.23), endX=W*(withFace?.61:.78), mid=(markX+endX)/2;
        const gap=W*(withFace?.068:.115);
        arrowTo(c,[mid-gap,H*.132],[mid+gap,H*.132],0,W*.013);
        bigYear(c,pair.old.year,markX,H*.21,{maxW:W*.25,maxSize:169,rot:-.045});
        bigYear(c,main.year,endX,H*.21,{maxW:W*.25,maxSize:182,gold:true,rot:.025});
      }else{
        bigYear(c,main.year,W*.145,H*.155,{maxW:W*.25,maxSize:136,gold:!!trip,rot:-.035});
      }
      if(withFace){
        const scale=Math.max(H*1.00/portrait.height,W*.31/portrait.width),pw=portrait.width*scale,ph=portrait.height*scale;
        const px=W-pw*.83,py=-H*.025;
        thumbCv2=thumbCv2||mkSize(W,H);
        const pc=thumbCv2.getContext('2d');pc.clearRect(0,0,W,H);pc.imageSmoothingQuality='high';pc.drawImage(portrait,px,py,pw,ph);
        try{
          const gx=Math.max(0,Math.floor(px)),gw=W-gx;
          const img=pc.getImageData(gx,0,gw,H);
          if(cutBackground(img.data,gw,H,{top:true,left:true,right:false,bottom:false}))pc.putImageData(img,gx,0);
        }catch{ /* leave pixels if the browser can't read them */ }
        const fade=pc.createLinearGradient(px,0,px+pw*.31,0);fade.addColorStop(0,'#0000');fade.addColorStop(1,'#000');
        pc.globalCompositeOperation='destination-in';pc.fillStyle=fade;pc.fillRect(0,0,W,H);pc.globalCompositeOperation='source-over';
        c.save();c.shadowColor='#e2bd81a0';c.shadowBlur=30;c.drawImage(thumbCv2,0,0);c.restore();
      }
      if(showHeading)headlineBlock(c,heading,68,H-56,W*(withFace?.57:.88),2);
      c.restore();
      return true;
    }
    // Ảnh bìa theo dạng chủ đề: chiến tranh / đế chế / triều đại / lịch sử quốc gia → «Chiến dịch» (bản đồ tối, mũi tên chỉ vùng chính, câu hỏi How/Why, chân dung nếu có);
    // chiến tranh không vẽ được «Chiến dịch» → «Đối đầu» (hai phe, «VS»); độc lập / cổ đại / khám phá hoặc không có chỗ vẽ mũi tên → «Trước / Sau». Trả về tên kiểu đã vẽ.
    const CAMPAIGN = ['war', 'empire', 'dynasty', 'country'];
    // opts.variant (số lần đã bấm «Tạo lại thumbnail», 0 = lần đầu): đổi kiểu (Chiến dịch → [Đối đầu] → Trước / Sau), rồi trong từng kiểu đổi giai đoạn, bên đặt chân dung, tông màu.
    function drawThumbnail(opts = {}) {
      const kind = tl && tl.kind, n = Math.max(0, Math.floor(Number(opts.variant) || 0));
      if(tl?.thumbStyle==='zoom'){
        const routeMode=['migration','trade','journey'].includes(tl.storyMode);
        if(!routeMode && CAMPAIGN.includes(kind) && drawCampaign(opts.portrait,n,true))return 'zoom';
        if(drawAtlas(opts.portrait,n))return 'atlas';
      }
      if(tl?.thumbStyle==='atlas' && drawAtlas(opts.portrait,n))return 'atlas';
      const tries = [];
      if (CAMPAIGN.includes(kind)) tries.push(['campaign', v => drawCampaign(opts.portrait, v)]);
      if (kind === 'war') tries.push(['clash', () => drawClash()]);
      tries.push(['beforeafter', v => { drawBeforeAfter(kind === 'independence' ? 'free' : '', v); return true; }]);
      const v = Math.floor(n / tries.length);
      for (let k = 0; k < tries.length; k++) { const [name, fn] = tries[(n + k) % tries.length]; if (fn(v + k)) return name; }   // kiểu không vẽ được thì kiểu kế tiếp lấy biến thể khác, khỏi trùng lần bấm sau
      return 'beforeafter';
    }
    return { setTimeline, setChibis, setPhotos, drawFrame, drawStill, drawThumbnail, stillTime, stats, projector, moodOf: (r, idx) => reaction(r, idx), profile: p => { profile = p; }, get timeline() { return tl; } };
  }
  return { create, conflictDisplay, FONT: SERIF, GROW, FINE_SPAN, pigment, titleLayout, cutBackground, atlasRouteFit, thumbnailGrowth, growthPointers, campaignMapBounds };
});
