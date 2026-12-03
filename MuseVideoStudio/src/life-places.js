/* Tab «Truyện đời thường»: các bối cảnh (tàu điện, quán ăn, nhà, văn phòng, phòng triển lãm, phố, công viên). Mỗi bối cảnh trả về
   { bg(t,tod), fg?(t,tod), slots:{tên:{x,seat?}}, hipSit, railY?, tableY?, extras?(t,n,occupied,H) }.
   Thêm bối cảnh mới: gọi lifeDraw.registerPlace('tên', G => ({...})). */
(function (root, factory) {
  const lifeDraw = typeof module === 'object' && module.exports ? require('./life-draw.js') : root.lifeDraw;
  factory(lifeDraw);
})(typeof window !== 'undefined' ? window : globalThis, function (lifeDraw) {
  'use strict';
  const SKY = {
    morning: ['#f2d7b6', '#fbf0dc', '#fff3d4'], day: ['#bfe0f0', '#f6f9ee', '#fffbe0'], evening: ['#f0a470', '#fbd9a8', '#ffe9b8'], night: ['#1f2b4d', '#3e4f7d', '#d8dcec']
  };
  const sky = tod => SKY[tod] || SKY.day;

  // ------------------------------------------------------------------ tàu điện
  lifeDraw.registerPlace('train', G => {
    const { x, W, wash, blob, rectPts, ellPts, line, shade, lerp, FLOOR } = G;
    const PAL = { wall: '#efe2c9', wall2: '#e6d4b4', ceil: '#d9c6a2', frame: '#6f9893', seatBack: '#5c8c88', seat: '#79a9a3', seatBase: '#456b69', floor: '#b79f7c', floor2: '#a58d6a', rail: '#9aa7ad' };
    const WINS = [[120, 140, 560, 520], [660, 140, 1100, 520], [1200, 140, 1640, 520]], RAIL = 240;
    const slots = { seat1: { x: 250, seat: 1 }, seat2: { x: 470, seat: 1 }, seat3: { x: 690, seat: 1 }, seat4: { x: 910, seat: 1 }, seat5: { x: 1130, seat: 1 }, seat6: { x: 1350, seat: 1 }, seat7: { x: 1570, seat: 1 }, seat8: { x: 1790, seat: 1 },
      stand1: { x: 380 }, stand2: { x: 700 }, stand3: { x: 1020 }, stand4: { x: 1340 }, stand5: { x: 1620 }, door: { x: 1760 } };
    function landscape(t, tod) {
      const off = t * 210, sk = sky(tod);
      const g = x.createLinearGradient(0, 130, 0, 540); g.addColorStop(0, sk[0]); g.addColorStop(0.6, sk[1]); g.addColorStop(1, sk[1]);
      x.fillStyle = g; x.fillRect(100, 120, 1580, 420);
      x.globalAlpha = 0.5; x.fillStyle = sk[2]; x.beginPath(); x.arc(980, 330, 70, 0, 6.283); x.fill(); x.globalAlpha = 1;
      const night = tod === 'night';
      const layers = [[0.18, night ? '#4a5878' : '#c4cdb0', 400, 26, 410, 5], [0.4, night ? '#3b4a68' : '#a8bd94', 440, 34, 330, 9], [0.8, night ? '#2f3d58' : '#86a477', 480, 28, 270, 17]];
      for (const [sp, col, base, amp, per, sd] of layers) {
        x.beginPath(); x.moveTo(90, 560);
        for (let px = 90; px <= 1690; px += 8) { const u = px + off * sp * 3.2; x.lineTo(px, base + Math.sin(u / per * 6.283) * amp + Math.sin(u / (per * 0.37) + sd) * amp * 0.28); }
        x.lineTo(1690, 560); x.closePath(); x.globalAlpha = 0.95; x.fillStyle = col; x.fill(); x.globalAlpha = 1;
      }
      for (let i = 0; i < 9; i++) {
        const per = 1900, px = ((i * 260 - off * 1.15) % per + per) % per - 150, base = 497 + Math.sin((px + off * 0.8 * 3.2) / 270 * 6.283) * 28;
        x.fillStyle = '#6d4f3a'; x.fillRect(px - 4, base - 50, 8, 56);
        x.globalAlpha = 0.95; x.fillStyle = night ? '#35523f' : (i % 3 ? '#5c8460' : '#7d9a55'); x.beginPath(); x.arc(px, base - 70, 42 + (i % 3) * 7, 0, 6.283); x.fill();
        x.fillStyle = 'rgba(255,255,255,.14)'; x.beginPath(); x.arc(px - 12, base - 84, 26, 0, 6.283); x.fill(); x.globalAlpha = 1;
      }
      for (let i = 0; i < 4; i++) { const px = ((i * 520 - off * 2.3) % 2080 + 2080) % 2080 - 200; x.strokeStyle = 'rgba(70,56,48,.55)'; x.lineWidth = 7; x.beginPath(); x.moveTo(px, 540); x.lineTo(px, 200); x.stroke(); x.lineWidth = 5; x.beginPath(); x.moveTo(px - 36, 236); x.lineTo(px + 36, 236); x.stroke(); }
    }
    function bg(t, tod) {
      wash(blob(rectPts(-300, -40, W + 300, 970, 3), 1, 4), PAL.wall, { ink: false, edge: 0 });
      wash(blob(rectPts(-300, 540, W + 300, 970, 3), 2, 4), PAL.wall2, { ink: false, edge: 0, a: 0.55 });
      wash(blob(rectPts(-300, -40, W + 300, 118, 3), 3, 3), PAL.ceil, { ink: false, edge: 0 });
      for (let i = 0; i < WINS.length; i++) {
        const [a, b, c2, d] = WINS[i], p = blob(rectPts(a, b, c2, d, 3), 10 + i, 3);
        x.save(); x.clip(p); landscape(t, tod);
        x.globalAlpha = 0.18; x.fillStyle = '#fff'; x.beginPath(); x.moveTo(a + 60, b); x.lineTo(a + 130, b); x.lineTo(a + 30, d); x.lineTo(a - 40, d); x.closePath(); x.fill(); x.restore();
        x.save(); x.strokeStyle = PAL.frame; x.lineWidth = 26; x.lineJoin = 'round'; x.stroke(p); x.strokeStyle = 'rgba(58,44,40,.7)'; x.lineWidth = 2.6; x.stroke(p); x.restore();
        line([[a - 18, d + 14], [c2 + 18, d + 14]], shade(PAL.frame, 0.25), 14, 0.9);
      }
      if (tod !== 'night') {
        x.save(); x.globalCompositeOperation = 'screen';
        for (let i = 0; i < WINS.length; i++) { const [a, , c2, d] = WINS[i], sl = Math.sin(t * 0.8 + i) * 12; x.globalAlpha = tod === 'evening' ? 0.2 : 0.16; x.fillStyle = tod === 'evening' ? '#ffb877' : '#ffe2a8'; x.beginPath(); x.moveTo(a, d); x.lineTo(c2, d); x.lineTo(c2 + 260 + sl, 975); x.lineTo(a + 260 + sl, 975); x.closePath(); x.fill(); }
        x.restore();
      }
      wash(blob(rectPts(90, 600, 1860, 840, 3), 20, 4), PAL.seatBack);
      wash(blob(rectPts(80, 826, 1870, 884, 3), 21, 3), PAL.seat);
      wash(blob(rectPts(90, 884, 1860, 966, 3), 22, 3), PAL.seatBase);
      for (const dx of [360, 580, 800, 1020, 1240, 1460, 1680]) line([[dx, 610], [dx + 2, 832]], shade(PAL.seatBack, 0.4), 3, 0.5);
      wash(blob(rectPts(-300, 962, W + 300, 1120, 3), 23, 4), PAL.floor, { ink: false, edge: 0 });
      for (let i = 0; i < 9; i++) line([[-20 + i * 250, 1000], [-70 + i * 260, 1100]], PAL.floor2, 5, 0.6);
      x.save(); x.globalCompositeOperation = 'screen'; x.globalAlpha = 0.12; x.fillStyle = '#ffd990'; x.beginPath(); x.moveTo(300, 962); x.lineTo(1500, 962); x.lineTo(1700, 1080); x.lineTo(60, 1080); x.closePath(); x.fill(); x.restore();
      line([[90, 118], [90, 960]], PAL.rail, 12, 0.9); line([[1830, 118], [1830, 960]], PAL.rail, 12, 0.9);
      const rail = blob([[60, RAIL], [600, RAIL - 1], [1200, RAIL + 1], [1860, RAIL]], 31, 0.8, false);
      x.save(); x.strokeStyle = shade(PAL.rail, 0.4); x.lineWidth = 17; x.lineCap = 'round'; x.stroke(rail); x.strokeStyle = PAL.rail; x.lineWidth = 13; x.stroke(rail);
      x.strokeStyle = 'rgba(255,255,255,.65)'; x.lineWidth = 4; x.translate(0, -3); x.stroke(rail); x.restore();
      for (const sx of [330, 560, 1300, 1560]) { const sw = Math.sin(t * 2.1 + sx) * 9; x.save(); x.translate(sx, RAIL); x.rotate(sw * 0.006); wash(blob(ellPts(0, 105, 22, 28, 8), sx, 1.5), '#4b5a68', { edge: 6 }); line([[0, 0], [0, 78]], '#3d4a56', 8, 0.95); x.restore(); }
    }
    const crowd = [['seat1', 'young_woman'], ['seat2', 'man'], ['seat8', 'woman'], ['seat7', 'woman'], ['seat3', 'man'], ['seat6', 'man'], ['seat4', 'young_woman'], ['seat5', 'woman']];
    function extras(t, n, occupied, H) {
      let left = n;
      crowd.forEach(([sn, role], i) => {
        if (left <= 0) return; const sl = slots[sn]; if ([...occupied].some(ox => Math.abs(ox - sl.x) < 150)) return; left--;
        const X = sl.x + Math.sin(t * 2.1 + i) * 4, hip = 846, P = H.roleOf(role, 'x' + i);
        H.drawPerson({ x: X, hipY: hip, f: 1, pal: P, seed: 200 + i * 37, legs: H.seatLegs(X, hip, 1), hl: [X - 22, hip - 74], hr: [X + 22, hip - 72], hold: 'phone', down: 1, expr: { mouth: 'flat', brow: 0, eye: 1, shut: true }, look: [0, 0.6], tilt: 0.18 + 0.1 * Math.sin(t * 0.5 + i), blink: false, t, shrug: 0, slump: 8, headDy: 20, headDx: 6, hpOn: 0, cupTilt: 0 });
      });
    }
    return { bg, slots, hipSit: 846, railY: RAIL, extras };
  });

  // ------------------------------------------------------------------ quán ăn / cà phê
  lifeDraw.registerPlace('cafe', G => {
    const { x, W, wash, blob, rectPts, ellPts, line, shade, FLOOR } = G;
    const slots = { seat1: { x: 420, seat: 1 }, seat2: { x: 760, seat: 1 }, seat3: { x: 1160, seat: 1 }, seat4: { x: 1500, seat: 1 }, stand1: { x: 250 }, stand2: { x: 960 }, stand3: { x: 1700 }, door: { x: 1760 } };
    function street(t, tod) {
      const sk = sky(tod), g = x.createLinearGradient(0, 130, 0, 560); g.addColorStop(0, sk[0]); g.addColorStop(1, sk[1]); x.fillStyle = g; x.fillRect(100, 120, 640, 460);
      const cols = tod === 'night' ? ['#4a5578', '#3a4566', '#556087'] : ['#d9b48f', '#c7a07c', '#e6c9a5'];
      for (let i = 0; i < 5; i++) { const bx = 110 + i * 130, bh = 190 + (i * 53) % 90; x.fillStyle = cols[i % 3]; x.fillRect(bx, 560 - bh, 120, bh); x.fillStyle = tod === 'night' ? '#f3d990' : 'rgba(255,255,255,.4)'; for (let r = 0; r < 3; r++) for (let c = 0; c < 2; c++) x.fillRect(bx + 20 + c * 50, 560 - bh + 24 + r * 48, 28, 30); }
      const px = ((t * 60) % 900) - 120; x.fillStyle = '#6b5a52'; x.beginPath(); x.arc(px, 515, 16, 0, 6.28); x.fill(); x.fillRect(px - 14, 530, 28, 40);
    }
    function bg(t, tod) {
      wash(blob(rectPts(-300, -40, W + 300, 980, 3), 1, 4), '#ead7b5', { ink: false, edge: 0 });
      for (let i = 0; i < 14; i++) line([[60 + i * 140, 10], [60 + i * 140, 600]], 'rgba(160,120,80,.12)', 26, 1);
      wash(blob(rectPts(-300, 600, W + 300, 980, 3), 2, 4), '#a9764a', { ink: false, edge: 0 });
      for (let i = 0; i < 8; i++) line([[i * 250 + 40, 604], [i * 250 + 44, 976]], 'rgba(60,36,20,.22)', 3, 1);
      const win = blob(rectPts(120, 140, 740, 560, 3), 10, 3);
      x.save(); x.clip(win); street(t, tod); x.globalAlpha = 0.16; x.fillStyle = '#fff'; x.beginPath(); x.moveTo(200, 140); x.lineTo(280, 140); x.lineTo(160, 560); x.lineTo(90, 560); x.closePath(); x.fill(); x.restore();
      x.save(); x.strokeStyle = '#7d4f2f'; x.lineWidth = 24; x.stroke(win); x.strokeStyle = 'rgba(58,44,40,.7)'; x.lineWidth = 2.6; x.stroke(win); x.restore();
      line([[430, 140], [430, 560]], '#7d4f2f', 12, 0.95);
      for (const [lx, ly] of [[920, 200], [1320, 230], [1680, 190]]) {
        line([[lx, 0], [lx, ly - 40]], '#4a3a30', 4, 0.9);
        x.save(); x.globalCompositeOperation = 'screen'; x.globalAlpha = tod === 'day' ? 0.18 : 0.36; const gl = x.createRadialGradient(lx, ly + 10, 6, lx, ly + 10, 150); gl.addColorStop(0, '#ffd890'); gl.addColorStop(1, 'rgba(255,216,144,0)'); x.fillStyle = gl; x.fillRect(lx - 170, ly - 140, 340, 320); x.restore();
        wash(blob([[lx - 44, ly - 40], [lx + 44, ly - 40], [lx + 66, ly + 24], [lx - 66, ly + 24]], lx, 2), '#f0c36b', { edge: 8 });
      }
      wash(blob(rectPts(1000, 250, 1250, 440, 3), 40, 2), '#8c5a35', { edge: 8 }); wash(blob(rectPts(1018, 268, 1232, 422, 3), 41, 2), '#c7d6c2', { edge: 6, lw: 2 });
      wash(blob(rectPts(1440, 270, 1640, 400, 3), 42, 2), '#8c5a35', { edge: 8 }); wash(blob(rectPts(1456, 286, 1624, 384, 3), 43, 2), '#e3c6a0', { edge: 6, lw: 2 });
      for (const sn of ['seat1', 'seat2', 'seat3', 'seat4']) { const sx = slots[sn].x; wash(blob(rectPts(sx - 84, 610, sx + 84, 880, 3), sx, 3), '#8a5632', { edge: 10 }); }
      wash(blob(rectPts(-300, 962, W + 300, 1120, 3), 23, 4), '#8c6b46', { ink: false, edge: 0 });
    }
    function fg(t, tod) {
      wash(blob(rectPts(220, 800, 1700, 834, 3), 50, 2), '#c99b63', { edge: 8 });
      wash(blob(rectPts(250, 834, 1670, 990, 3), 51, 3), '#9a6f42', { edge: 12 });
      line([[260, 840], [1660, 840]], 'rgba(255,255,255,.35)', 4, 1);
      for (const sn of ['seat1', 'seat2', 'seat3', 'seat4']) {
        const sx = slots[sn].x;
        wash(blob(ellPts(sx - 20, 812, 54, 12, 8), sx + 1, 1), '#f7f2e8', { edge: 5, lw: 2 });
        wash(blob(rectPts(sx + 40, 780, sx + 86, 816, 2), sx + 2, 1), '#f0e6d4', { edge: 4, lw: 2 });
        x.save(); x.fillStyle = '#c9876b'; x.beginPath(); x.ellipse(sx - 20, 804, 28, 10, 0, 0, 6.28); x.fill(); x.restore();
      }
      wash(blob(rectPts(950, 770, 976, 810, 1), 60, 1), '#f4eee0', { edge: 4, lw: 2 });
      x.save(); x.fillStyle = '#ffb44a'; x.beginPath(); x.ellipse(963, 760 + Math.sin(t * 9) * 1.5, 7, 13, 0, 0, 6.28); x.fill(); x.restore();
    }
    return { bg, fg, slots, hipSit: 846, tableY: 800, sway: false };
  });

  // ------------------------------------------------------------------ trong nhà
  lifeDraw.registerPlace('home', (G, seed = 0) => {
    const { x, W, wash, blob, rectPts, ellPts, line, shade } = G;
    const [wall, sofa, cushion] = [['#eadcc2','#b5646b','#c97b82'],['#d7dfd0','#678981','#86a99c'],['#e6d7db','#7b728d','#9f92ad'],['#e8dfc4','#a67c56','#c49c70'],['#d8dfe6','#647d97','#839bb2'],['#efdfd1','#9c6e58','#bc8c73']][seed % 6];
    const slots = { stand1: { x: 300 }, stand2: { x: 700 }, stand3: { x: 1000 }, stand4: { x: 1300 }, stand5: { x: 1560 }, sofa1: { x: 1280, seat: 1 }, sofa2: { x: 1500, seat: 1 }, sofa3: { x: 1720, seat: 1 }, door: { x: 130 } };
    function bg(t, tod) {
      wash(blob(rectPts(-300, -40, W + 300, 970, 3), 1, 4), wall, { ink: false, edge: 0 });
      for (let i = 0; i < 16; i++) line([[40 + i * 128, 10], [40 + i * 128, 780]], 'rgba(190,150,110,.14)', 36, 1);
      wash(blob(rectPts(-300, 780, W + 300, 970, 3), 2, 4), '#cdb691', { ink: false, edge: 0 });
      wash(blob(rectPts(-300, 962, W + 300, 1120, 3), 3, 4), '#a67f58', { ink: false, edge: 0 });
      for (let i = 0; i < 9; i++) line([[i * 250, 1000], [i * 250 - 40, 1100]], 'rgba(60,36,20,.22)', 4, 1);
      // gương lớn bên trái
      wash(blob(rectPts(110, 200, 330, 800, 3), 10, 2), '#8c5a35', { edge: 10 });
      const mirror = blob(rectPts(130, 220, 310, 780, 3), 11, 2);
      x.save(); x.clip(mirror); const mg = x.createLinearGradient(130, 220, 310, 780); mg.addColorStop(0, '#dfeaee'); mg.addColorStop(1, '#bfd2d8'); x.fillStyle = mg; x.fillRect(130, 220, 180, 560); x.globalAlpha = 0.5; x.fillStyle = '#fff'; x.beginPath(); x.moveTo(150, 220); x.lineTo(205, 220); x.lineTo(160, 780); x.lineTo(130, 780); x.fill(); x.restore();
      // giá sách + khung ảnh
      wash(blob(rectPts(480, 480, 1030, 512, 2), 20, 1), '#8c5a35', { edge: 8 });
      const fr = [[520, 330, 90, 120, '#9ab07e'], [650, 350, 110, 100, '#d9b48f'], [800, 320, 90, 130, '#7c8fa6'], [930, 360, 80, 90, '#d9a09a']];
      for (const [fx, fy, fw, fh, c] of fr) { wash(blob(rectPts(fx, fy, fx + fw, fy + fh, 2), fx, 1.5), '#6b4528', { edge: 6 }); x.fillStyle = c; x.fillRect(fx + 9, fy + 9, fw - 18, fh - 18); }
      wash(blob(ellPts(560, 456, 22, 24, 7), 21, 1), '#c9564a', { edge: 6 }); line([[560, 428], [560, 410]], '#3f7a4a', 5, 1); wash(blob(ellPts(600, 410, 24, 16, 6), 22, 1), '#5f9a5a', { edge: 5 });
      // cửa sổ có rèm
      const wn = blob(rectPts(1200, 150, 1700, 560, 3), 30, 3), sk = sky(tod);
      x.save(); x.clip(wn); const sg = x.createLinearGradient(0, 150, 0, 560); sg.addColorStop(0, sk[0]); sg.addColorStop(1, sk[1]); x.fillStyle = sg; x.fillRect(1200, 150, 500, 410);
      x.fillStyle = tod === 'night' ? '#3a4668' : '#b6c9a3'; x.beginPath(); x.moveTo(1200, 520); x.quadraticCurveTo(1350, 440, 1500, 500); x.quadraticCurveTo(1620, 540, 1700, 470); x.lineTo(1700, 560); x.lineTo(1200, 560); x.fill(); x.restore();
      x.save(); x.strokeStyle = '#8c5a35'; x.lineWidth = 20; x.stroke(wn); x.restore(); line([[1450, 150], [1450, 560]], '#8c5a35', 10, 1); line([[1200, 350], [1700, 350]], '#8c5a35', 10, 1);
      wash(blob([[1150, 140], [1230, 150], [1250, 600], [1180, 610], [1140, 400]], 31, 2), '#c97f6a', { edge: 12 }); wash(blob([[1750, 140], [1670, 150], [1650, 600], [1720, 610], [1760, 400]], 32, 2), '#c97f6a', { edge: 12 });
      if (tod !== 'night') { x.save(); x.globalCompositeOperation = 'screen'; x.globalAlpha = 0.16; x.fillStyle = tod === 'evening' ? '#ffb877' : '#ffe2a8'; x.beginPath(); x.moveTo(1200, 560); x.lineTo(1700, 560); x.lineTo(1500, 975); x.lineTo(700, 975); x.closePath(); x.fill(); x.restore(); }
      // sofa
      wash(blob(rectPts(1130, 640, 1860, 860, 3), 40, 4), sofa, { edge: 14 });
      wash(blob(rectPts(1110, 800, 1880, 905, 3), 41, 3), cushion, { edge: 12 });
      for (const dx of [1390, 1610]) line([[dx, 650], [dx, 880]], shade(sofa, 0.3), 3, 0.6);
      wash(blob(rectPts(1100, 700, 1160, 900, 3), 42, 2), shade(sofa,.17), { edge: 8 }); wash(blob(rectPts(1850, 700, 1910, 900, 3), 43, 2), shade(sofa,.17), { edge: 8 });
      // thảm
      wash(blob(ellPts(900, 1020, 520, 60, 12), 50, 3), '#c9a07a', { edge: 10 });
    }
    return { bg, slots, hipSit: 850, sway: false };
  });

  // ------------------------------------------------------------------ văn phòng
  lifeDraw.registerPlace('office', G => {
    const { x, W, wash, blob, rectPts, ellPts, line, shade } = G;
    const slots = { seat1: { x: 700, seat: 1 }, seat2: { x: 1160, seat: 1 }, stand1: { x: 300 }, stand2: { x: 1480 }, stand3: { x: 1690 }, stand4: { x: 930 }, door: { x: 130 } };
    function bg(t, tod) {
      wash(blob(rectPts(-300, -40, W + 300, 970, 3), 1, 4), '#e4dac4', { ink: false, edge: 0 });
      wash(blob(rectPts(-300, 640, W + 300, 970, 3), 2, 4), '#d3c6a8', { ink: false, edge: 0, a: .6 });
      wash(blob(rectPts(-300, 962, W + 300, 1120, 3), 3, 4), '#8d7f6c', { ink: false, edge: 0 });
      for (let i = 0; i < 9; i++) line([[i * 250, 1000], [i * 250 - 40, 1100]], 'rgba(40,34,30,.2)', 4, 1);
      // cửa sổ có nan chớp, nhìn ra các tòa nhà
      const wn = blob(rectPts(190, 150, 640, 560, 3), 10, 3), sk = sky(tod);
      x.save(); x.clip(wn);
      const g = x.createLinearGradient(0, 150, 0, 560); g.addColorStop(0, sk[0]); g.addColorStop(1, sk[1]); x.fillStyle = g; x.fillRect(190, 150, 450, 410);
      const night = tod === 'night';
      [[200, 300, 90, '#9fb0c0'], [310, 250, 110, '#8ea1b4'], [440, 330, 80, '#a8b8c4'], [530, 280, 120, '#8499ad']].forEach(([bx, by, bw, c], i) => { x.fillStyle = night ? '#2c3650' : c; x.fillRect(bx, by, bw, 300); x.fillStyle = night ? 'rgba(255,214,120,.8)' : 'rgba(255,255,255,.35)'; for (let r = 0; r < 6; r++) for (let q = 0; q < 3; q++) if ((r * 3 + q + i) % 3) x.fillRect(bx + 10 + q * (bw / 3.2), by + 16 + r * 36, 12, 16); });
      x.restore();
      x.save(); x.strokeStyle = '#7a6a56'; x.lineWidth = 18; x.stroke(wn); x.restore();
      for (let i = 0; i < 9; i++) line([[196, 190 + i * 40], [634, 190 + i * 40 + 2]], 'rgba(240,232,214,.55)', 9, 1);
      // đồng hồ
      const cx = 900, cy = 240;
      wash(blob(ellPts(cx, cy, 60, 60, 12), 20, 1), '#f6f0e0', { edge: 6 });
      for (let i = 0; i < 12; i++) { const a = i / 12 * 6.283; line([[cx + Math.cos(a) * 46, cy + Math.sin(a) * 46], [cx + Math.cos(a) * 53, cy + Math.sin(a) * 53]], '#4a3e36', 3, 1); }
      const m = (t / 60 + 0.18) * 6.283, h = (t / 720 + 0.4) * 6.283;
      line([[cx, cy], [cx + Math.sin(m) * 42, cy - Math.cos(m) * 42]], '#3b312c', 4, 1); line([[cx, cy], [cx + Math.sin(h) * 28, cy - Math.cos(h) * 28]], '#3b312c', 6, 1);
      // bảng ghim
      wash(blob(rectPts(1040, 190, 1500, 470, 3), 30, 2), '#b58a5e', { edge: 10 });
      [[1070, 215, 90, 70, '#f3e48a'], [1190, 225, 100, 80, '#bfe0c8'], [1320, 210, 80, 90, '#f0b8b0'], [1090, 320, 110, 90, '#f6f0e2'], [1250, 340, 120, 90, '#cdd9ee'], [1400, 330, 70, 100, '#f3e48a']].forEach(([px, py, pw, ph, c], i) => { wash(blob(rectPts(px, py, px + pw, py + ph, 1.5), 31 + i, 1), c, { edge: 4, lw: 1.8 }); for (let k = 0; k < 3; k++) line([[px + 10, py + 20 + k * 16], [px + pw - 14, py + 21 + k * 16]], 'rgba(60,50,44,.4)', 2.5, 1); });
      // chậu cây + tủ hồ sơ
      wash(blob(rectPts(1740, 340, 1880, 900, 3), 40, 2), '#8a98a4', { edge: 10 }); for (let i = 0; i < 4; i++) { line([[1750, 400 + i * 130], [1870, 400 + i * 130]], 'rgba(40,50,60,.45)', 3, 1); wash(blob(rectPts(1790, 360 + i * 130, 1830, 378 + i * 130, 1), 41 + i, 1), '#d8dde0', { edge: 3, lw: 1.5 }); }
      wash(blob(rectPts(1500, 800, 1600, 930, 3), 50, 2), '#a6684a', { edge: 8 });
      for (let i = 0; i < 5; i++) wash(blob([[1550, 800], [1500 + i * 25 - 20, 700 - (i % 2) * 40], [1560 + i * 12, 760]], 51 + i, 1), i % 2 ? '#5f9a5a' : '#79ad63', { edge: 5, lw: 2 });
    }
    // bàn làm việc ở phía trước người ngồi (che chân)
    function fg(t, tod) {
      wash(blob(rectPts(520, 790, 1360, 836, 3), 60, 2), '#a6784f', { edge: 10, a: 1 });
      wash(blob(rectPts(540, 836, 1340, 962, 3), 61, 3), '#7d5a3b', { edge: 14, a: 1 });
      line([[940, 842], [940, 958]], 'rgba(30,20,12,.4)', 3, 1);
      wash(blob(rectPts(1230, 590, 1400, 760, 3), 62, 2), '#3b4650', { edge: 8 }); wash(blob(rectPts(1244, 604, 1386, 746, 2), 63, 1), tod === 'night' ? '#9fd0e8' : '#bfe0f0', { edge: 4, lw: 1.5 });
      wash(blob(rectPts(1290, 760, 1340, 792, 2), 64, 1), '#3b4650', { edge: 5 });
      wash(blob([[560, 790], [640, 784], [650, 770], [570, 764]], 65, 1), '#f6f0e2', { edge: 4, lw: 1.8 }); wash(blob([[580, 770], [660, 764], [668, 750], [590, 744]], 66, 1), '#ece4cf', { edge: 4, lw: 1.8 });
      wash(blob(rectPts(1100, 750, 1150, 792, 2), 67, 1), '#c9564a', { edge: 5 }); x.save(); x.globalAlpha = .35; x.strokeStyle = '#fff'; x.lineWidth = 3; x.beginPath(); x.moveTo(1118, 740); x.quadraticCurveTo(1112, 722, 1124, 708); x.stroke(); x.restore();
    }
    return { bg, fg, slots, hipSit: 846, tableY: 790, sway: false };
  });

  // ------------------------------------------------------------------ phòng triển lãm / thư viện
  lifeDraw.registerPlace('museum', G => {
    const { x, W, wash, blob, rectPts, ellPts, line, shade } = G;
    const slots = { seat1: { x: 560, seat: 1 }, seat2: { x: 840, seat: 1 }, stand1: { x: 1130 }, stand2: { x: 1360 }, stand3: { x: 1590 }, stand4: { x: 1800 }, stand5: { x: 250 }, door: { x: 110 } };
    const night = tod => tod === 'night';
    function bg(t, tod) {
      wash(blob(rectPts(-300, -40, W + 300, 970, 3), 1, 4), night(tod) ? '#a89d8c' : '#d9d0bd', { ink: false, edge: 0 });
      wash(blob(rectPts(-300, 700, W + 300, 970, 3), 2, 4), '#a9b5a6', { ink: false, edge: 0, a: .7 });
      wash(blob(rectPts(-300, 692, W + 300, 712, 3), 3, 2), '#f2ead8', { ink: false, edge: 0 });
      wash(blob(rectPts(-300, 962, W + 300, 1120, 3), 4, 4), '#a47d55', { ink: false, edge: 0 });
      for (let i = 0; i < 12; i++) line([[i * 180 - 20, 975], [i * 200 - 160, 1100]], 'rgba(60,36,20,.24)', 3, 1);
      for (let i = 0; i < 4; i++) line([[-20, 1000 + i * 28], [W + 20, 1000 + i * 28]], 'rgba(60,36,20,.12)', 2, 1);
      // ba bức tranh lớn
      const frames = [[260, 190, 330, 360, '#6d5236'], [770, 210, 280, 300, '#8a6a3c'], [1190, 170, 430, 330, '#5a4630']];
      frames.forEach(([fx, fy, fw, fh, fc], i) => {
        wash(blob(rectPts(fx, fy, fx + fw, fy + fh, 3), 10 + i, 2), fc, { edge: 14 });
        const inner = blob(rectPts(fx + 20, fy + 20, fx + fw - 20, fy + fh - 20, 2), 20 + i, 1);
        x.save(); x.clip(inner);
        if (i === 0) { const g = x.createLinearGradient(0, fy, 0, fy + fh); g.addColorStop(0, '#e8c28e'); g.addColorStop(1, '#a35d4a'); x.fillStyle = g; x.fillRect(fx, fy, fw, fh); x.fillStyle = '#5b7a6a'; x.beginPath(); x.moveTo(fx, fy + fh * .7); x.quadraticCurveTo(fx + fw * .4, fy + fh * .45, fx + fw, fy + fh * .65); x.lineTo(fx + fw, fy + fh); x.lineTo(fx, fy + fh); x.fill(); x.fillStyle = '#f3dba0'; x.beginPath(); x.arc(fx + fw * .72, fy + fh * .3, 36, 0, 6.283); x.fill(); }
        if (i === 1) { x.fillStyle = '#d6dfe6'; x.fillRect(fx, fy, fw, fh); x.fillStyle = '#7d8fa0'; x.beginPath(); x.ellipse(fx + fw / 2, fy + fh * .46, 70, 88, 0, 0, 6.283); x.fill(); x.fillStyle = '#3f4a58'; x.beginPath(); x.ellipse(fx + fw / 2, fy + fh * .34, 80, 56, 0, Math.PI, 6.283); x.fill(); x.fillStyle = '#c9564a'; x.fillRect(fx + fw / 2 - 90, fy + fh * .74, 180, 70); }
        if (i === 2) { x.fillStyle = '#e6d4a8'; x.fillRect(fx, fy, fw, fh); [['#6f93b5', .1, .12, .5, .55], ['#d98a4a', .45, .3, .45, .5], ['#8aa66e', .2, .6, .6, .3]].forEach(([c, a, b, w, h]) => { x.fillStyle = c; x.globalAlpha = .85; x.fillRect(fx + fw * a, fy + fh * b, fw * w * .6, fh * h * .6); }); x.globalAlpha = 1; }
        x.restore();
        x.save(); x.globalAlpha = tod === 'night' ? .22 : .14; x.fillStyle = '#fff3c4'; x.beginPath(); x.moveTo(fx + fw / 2 - 20, 40); x.lineTo(fx + fw / 2 + 20, 40); x.lineTo(fx + fw + 40, fy + fh + 90); x.lineTo(fx - 40, fy + fh + 90); x.fill(); x.restore();
        wash(blob(rectPts(fx + fw / 2 - 18, 30, fx + fw / 2 + 18, 46, 1), 30 + i, 1), '#4a423c', { edge: 3, lw: 1.5 });
      });
      // ghế dài ở giữa
      wash(blob(rectPts(430, 830, 970, 876, 3), 40, 3), '#7a4b34', { edge: 12 });
      wash(blob(rectPts(430, 800, 970, 836, 3), 41, 3), '#9a6144', { edge: 10 });
      for (const lx of [470, 930]) wash(blob(rectPts(lx - 12, 876, lx + 12, 960, 2), 42 + lx, 1), '#4a3326', { edge: 6 });
      // bệ tượng bên phải
      wash(blob(rectPts(1700, 720, 1840, 940, 3), 50, 2), '#e8e2d2', { edge: 10 });
      wash(blob([[1730, 720], [1720, 650], [1750, 600], [1770, 560], [1790, 600], [1820, 650], [1810, 720]], 51, 2), '#cfc9ba', { edge: 8 }); wash(blob(ellPts(1770, 540, 30, 36, 9), 52, 1), '#cfc9ba', { edge: 6 });
      
    }
    return { bg, slots, hipSit: 850, sway: false };
  });

  // ------------------------------------------------------------------ vỉa hè phố
  lifeDraw.registerPlace('street', G => {
    const { x, W, wash, blob, rectPts, ellPts, line, shade } = G;
    const slots = { seat1: { x: 520, seat: 1 }, seat2: { x: 760, seat: 1 }, stand1: { x: 980 }, stand2: { x: 1200 }, stand3: { x: 1400 }, stand4: { x: 1780 }, stand5: { x: 280 }, door: { x: 1620 } };
    function bg(t, tod) {
      const sk = sky(tod), night = tod === 'night', eve = tod === 'evening';
      const g = x.createLinearGradient(0, 0, 0, 700); g.addColorStop(0, sk[0]); g.addColorStop(1, sk[1]); x.fillStyle = g; x.fillRect(-300, -40, W + 600, 760);
      // dãy nhà phía sau
      const blocks = [[-40, 260, 330, '#c9a58a'], [300, 180, 300, '#a9b8c2'], [620, 300, 280, '#d5be96'], [920, 150, 340, '#b8a39a'], [1280, 240, 310, '#9fb3a2'], [1600, 190, 420, '#d2b6a0']];
      blocks.forEach(([bx, by, bw, c], i) => {
        wash(blob(rectPts(bx, by, bx + bw, 800, 3), 10 + i, 2), night ? shade(c, .55) : c, { edge: 14 });
        for (let r = 0; r < 4; r++) for (let q = 0; q < Math.floor(bw / 90); q++) {
          const wx = bx + 24 + q * 88, wy = by + 40 + r * 110; if (wy > 640) continue;
          const lit = (night || eve) && ((r + q + i) % 3 !== 1);
          wash(blob(rectPts(wx, wy, wx + 50, wy + 70, 1.5), 20 + i * 9 + r * 3 + q, 1), lit ? '#ffd98a' : (night ? '#38445f' : '#cfe0e8'), { edge: 4, lw: 1.8 });
        }
      });
      // cửa tiệm bên phải (có mái hiên) + cửa
      wash(blob(rectPts(1500, 470, 1840, 880, 3), 40, 2), night ? '#5a4a42' : '#e0cfae', { edge: 12 });
      wash(blob([[1480, 470], [1860, 470], [1890, 560], [1450, 560]], 41, 2), '#b5464b', { edge: 12 });
      for (let i = 0; i < 6; i++) line([[1480 + i * 76, 474], [1470 + i * 78, 556]], 'rgba(255,255,255,.55)', 14, 1);
      wash(blob(rectPts(1570, 600, 1670, 900, 3), 42, 1.5), '#6a4a32', { edge: 8 }); wash(blob(ellPts(1650, 760, 7, 7, 6), 43, 1), '#e0c070', { edge: 3, lw: 1.5 });
      wash(blob(rectPts(1700, 610, 1820, 800, 3), 44, 1.5), tod === 'night' ? '#ffd98a' : '#c5dbe2', { edge: 6 });
      // vỉa hè, lề đường, đường
      wash(blob(rectPts(-300, 880, W + 300, 1010, 3), 50, 3), '#cfc6b4', { ink: false, edge: 0 });
      for (let i = 0; i < 14; i++) line([[i * 150, 884], [i * 150 - 10, 1008]], 'rgba(90,80,66,.2)', 3, 1);
      wash(blob(rectPts(-300, 1000, W + 300, 1030, 3), 51, 2), '#a39a8a', { ink: false, edge: 0 });
      wash(blob(rectPts(-300, 1026, W + 300, 1130, 3), 52, 3), night ? '#3c4048' : '#6f7378', { ink: false, edge: 0 });
      for (let i = 0; i < 6; i++) wash(blob(rectPts(i * 380 + 60, 1068, i * 380 + 230, 1082, 1), 53 + i, 1), '#efe8d2', { ink: false, edge: 0, a: .85 });
      // trạm xe buýt: mái + ghế dài
      wash(blob(rectPts(330, 380, 960, 410, 3), 60, 2), '#5d7f8a', { edge: 12 });
      for (const px of [350, 940]) wash(blob(rectPts(px - 8, 410, px + 8, 880, 2), 61 + px, 1), '#7a8f96', { edge: 5 });
      wash(blob(rectPts(360, 420, 930, 700, 3), 62, 2), tod === 'night' ? 'rgba(180,210,230,.28)' : 'rgba(210,235,245,.4)', { edge: 4, a: .6 });
      wash(blob(rectPts(400, 826, 880, 868, 3), 63, 3), '#6b4a32', { edge: 10 }); wash(blob(rectPts(400, 770, 880, 820, 3), 64, 3), '#8a6244', { edge: 8 });
      for (const px of [440, 840]) wash(blob(rectPts(px - 8, 868, px + 8, 930, 2), 65 + px, 1), '#3f2f24', { edge: 4 });
      // cột đèn + cây
      for (const lx of [1100]) { wash(blob(rectPts(lx - 7, 330, lx + 7, 900, 2), 70, 1), '#3f4a50', { edge: 5 }); wash(blob(ellPts(lx, 322, 30, 22, 8), 71, 1), night || eve ? '#ffe9a8' : '#e8e2cf', { edge: 5 }); }
      wash(blob(rectPts(1316, 700, 1346, 900, 2), 80, 1), '#6a4a32', { edge: 6 });
      [[1330, 600, 80], [1280, 650, 56], [1380, 650, 60]].forEach(([cx, cy, r], i) => wash(blob(ellPts(cx, cy, r, r * .85, 9), 81 + i, 2), night ? '#35523f' : (i ? '#6a9b5a' : '#5c8c52'), { edge: 10 }));
    }
    return { bg, slots, hipSit: 850, sway: false };
  });

  // ------------------------------------------------------------------ công viên
  lifeDraw.registerPlace('park', G => {
    const { x, W, wash, blob, rectPts, ellPts, line, shade } = G;
    const slots = { seat1: { x: 560, seat: 1 }, seat2: { x: 800, seat: 1 }, seat3: { x: 1040, seat: 1 }, stand1: { x: 240 }, stand2: { x: 1260 }, stand3: { x: 1460 }, stand4: { x: 1660 }, stand5: { x: 1830 } };
    function bg(t, tod) {
      const sk = sky(tod), night = tod === 'night';
      const g = x.createLinearGradient(0, 0, 0, 720); g.addColorStop(0, sk[0]); g.addColorStop(.7, sk[1]); g.addColorStop(1, sk[1]); x.fillStyle = g; x.fillRect(-300, -40, W + 600, 780);
      x.globalAlpha = .5; x.fillStyle = sk[2]; x.beginPath(); x.arc(1480, 250, 80, 0, 6.283); x.fill(); x.globalAlpha = 1;
      // mây
      for (let i = 0; i < 4; i++) { const cx = ((i * 520 + t * 9) % 2300) - 200, cy = 130 + (i % 2) * 70; x.fillStyle = night ? 'rgba(90,100,140,.55)' : 'rgba(255,255,255,.7)'; for (const [dx, dy, r] of [[0, 0, 40], [44, -12, 52], [96, 0, 40], [48, 14, 44]]) { x.beginPath(); x.arc(cx + dx, cy + dy, r, 0, 6.283); x.fill(); } }
      // đồi + hàng cây xa
      for (const [col, base, amp, per, sd] of [[night ? '#4a5878' : '#b8cba6', 600, 30, 560, 3], [night ? '#3b4a68' : '#98b585', 650, 36, 420, 8]]) {
        x.beginPath(); x.moveTo(-300, 760); for (let px = -300; px <= W + 300; px += 10) x.lineTo(px, base + Math.sin(px / per * 6.283 + sd) * amp); x.lineTo(W + 300, 760); x.closePath(); x.fillStyle = col; x.fill();
      }
      for (let i = 0; i < 12; i++) { const px = i * 170 - 40, py = 640 + Math.sin(i * 1.7) * 22; wash(blob(ellPts(px, py, 50 + (i % 3) * 8, 58, 8), 10 + i, 2), night ? '#2f4a3a' : (i % 2 ? '#6f9a5c' : '#5d8d56'), { edge: 10, ink: false }); }
      // bãi cỏ + lối đi
      wash(blob(rectPts(-300, 720, W + 300, 1130, 3), 20, 4), night ? '#3f6a48' : '#8fbf6c', { ink: false, edge: 0 });
      x.fillStyle = night ? '#6a6a64' : '#e3d3ae'; x.beginPath(); x.moveTo(-300, 930); x.quadraticCurveTo(500, 880, 1100, 905); x.quadraticCurveTo(1700, 930, W + 300, 880); x.lineTo(W + 300, 1010); x.quadraticCurveTo(1500, 1040, 900, 1000); x.quadraticCurveTo(300, 990, -300, 1040); x.closePath(); x.fill();
      for (let i = 0; i < 26; i++) { const px = (i * 97) % W, py = 780 + (i * 53) % 150; line([[px, py], [px - 6, py - 18]], night ? '#4f8458' : '#6ea04e', 4, .7); line([[px + 8, py], [px + 14, py - 16]], night ? '#4f8458' : '#7db55a', 4, .7); }
      // cây lớn bên trái
      wash(blob([[160, 920], [190, 600], [170, 400], [260, 400], [250, 600], [290, 920]], 30, 3), '#6d4f3a', { edge: 14 });
      [[230, 300, 170], [90, 380, 130], [380, 360, 140], [230, 190, 120]].forEach(([cx, cy, r], i) => wash(blob(ellPts(cx, cy, r, r * .85, 10), 31 + i, 3), night ? '#35523f' : (i % 2 ? '#5c8c52' : '#6a9b5a'), { edge: 16 }));
      // ghế đá có lưng tựa
      wash(blob(rectPts(440, 730, 1170, 830, 3), 40, 3), '#8a6244', { edge: 12 });
      for (const ly of [750, 790]) line([[450, ly], [1160, ly + 1]], 'rgba(40,24,12,.35)', 3, 1);
      wash(blob(rectPts(430, 826, 1180, 872, 3), 41, 3), '#7a5238', { edge: 12 });
      for (const lx of [470, 1140]) { wash(blob(rectPts(lx - 12, 872, lx + 12, 960, 2), 42 + lx, 1), '#3f4a50', { edge: 5 }); wash(blob(rectPts(lx - 14, 700, lx + 14, 830, 2), 45 + lx, 1), '#3f4a50', { edge: 5 }); }
      // cột đèn bên phải
      wash(blob(rectPts(1346, 360, 1362, 930, 2), 50, 1), '#3f4a50', { edge: 5 }); wash(blob(ellPts(1354, 352, 28, 22, 8), 51, 1), night || tod === 'evening' ? '#ffe9a8' : '#e8e2cf', { edge: 5 });
      // hoa
      [[1560, 960, '#e0705a'], [1610, 975, '#f0d060'], [1700, 960, '#e0705a'], [90, 990, '#f0d060'], [780, 1010, '#fff'], [1480, 1000, '#f0d060']].forEach(([fx, fy, c], i) => { line([[fx, fy], [fx, fy - 26]], '#4f8458', 4, 1); wash(blob(ellPts(fx, fy - 30, 10, 10, 6), 60 + i, 1), c, { edge: 3, lw: 1.5 }); });
      // lá rơi
      for (let i = 0; i < 5; i++) { const lx = ((i * 380 - t * 40) % 2100 + 2100) % 2100 - 100, ly = ((i * 211 + t * 55) % 900) + 80; x.save(); x.translate(lx, ly + Math.sin(t * 1.6 + i) * 18); x.rotate(t * 1.2 + i); x.fillStyle = i % 2 ? '#d98a3a' : '#b8742f'; x.beginPath(); x.ellipse(0, 0, 11, 6, 0, 0, 6.283); x.fill(); x.restore(); }
    }
    return { bg, slots, hipSit: 846, sway: false };
  });
  // Bối cảnh riêng cho truyện 60+: cùng một nơi giữ nội thất nhất quán trong truyện,
  // nhưng thay màu vật liệu/trang trí có kiểm soát giữa các truyện.
  const everyday = {
    kitchen: ['#f3e7ce', '#a1a583', '#a18570'], bedroom: ['#ebdfd0', '#a992aa', '#937d71'],
    porch: ['#eddfbf', '#a18c72', '#80956e'], clinic: ['#eaeee7', '#88aeb5', '#a2adb0'],
    market: ['#efe0bc', '#ba775e', '#887f64'], classroom: ['#eddfba', '#56796b', '#967958'],
    library: ['#efe1c9', '#886a55', '#827461'], lakeside: ['#dce6cc', '#80a8b1', '#a69273'],
    workshop: ['#dfd5be', '#856d52', '#9b8e7b'], garden: ['#e6ebcb', '#769153', '#a58c68']
  };
  const palettes = [
    ['#edc9a3','#9ba984','#ca906e'], ['#efe1c6','#819c9b','#b28e70'], ['#e6d4dd','#a99cb6','#bd837e'],
    ['#ede5d0','#9aa69c','#a99a68'], ['#e9d9c5','#7490a4','#b28372'], ['#ece2c4','#a6a475','#ae927a']
  ];
  const slot = (x, seat) => seat ? { x, seat: 1 } : { x };
  for (const [name, fixed] of Object.entries(everyday)) lifeDraw.registerPlace(name, (G, seed = 0) => {
    const { x, W, wash, blob, rectPts, ellPts, line } = G;
    const variant = palettes[((seed ^ (name.charCodeAt(0) * 21)) >>> 0) % palettes.length];
    const seats = {
      kitchen:[790,1170], bedroom:[1230,1540], porch:[1010,1370], clinic:[530,880], market:[500,1500],
      classroom:[510,1050], library:[840,1210], lakeside:[625,925], workshop:[540,1390], garden:[810,1130]
    }[name];
    const slots = { seat1:slot(seats[0],true), seat2:slot(seats[1],true),
      stand1:slot(330), stand2:slot(740), stand3:slot(1160), stand4:slot(1530), door:slot(1770) };
    const V = (a,b,c,d,k,col,edge=3) => wash(blob(rectPts(a,b,c,d,2), k, 2),col,{edge});
    const O = (a,b,c,d,k,col) => wash(blob(ellPts(a,b,c,d,12), k, 2),col,{edge:3});
    const Q = (pts,k,col) => wash(blob(pts,k,2),col,{edge:4});
    const L = (a,b,c,d,col,w=5) => line([[a,b],[c,d]],col,w,1);
    const flat = (a,b,c,d,col) => {x.fillStyle=col; x.fillRect(a,b,c,d);};
    const sign = (text,px,py,col='#473e39',size=25) => {x.save(); x.textAlign='center'; x.font='bold '+size+'px sans-serif'; x.fillStyle=col; x.fillText(text,px,py); x.restore();};
    const leaf = (px,py,k,col='#678e54') => O(px,py,23+(k%3)*8,15,k,col);
    function plant(px, py, k, sized=1) {
      x.save(); x.translate(px,py); x.scale(sized,sized);
      V(-35,-78,36,0,k,'#ad765c'); L(0,-66,0,-184,'#627c4e',8);
      for (let i=0;i<5;i++) leaf((i%2?1:-1)*(21+i*2),-96-i*20,k+i+1,i%2?'#7d9b61':'#567b51');
      x.restore();
    }
    function windowAt(px,py,w,h,tod) {
      const sk=sky(tod);
      V(px-18,py-18,px+w+18,py+h+18,80,'#775d4c');
      flat(px,py,w,h*.68,sk[0]); flat(px,py+h*.68,w,h*.32,sk[1]);
      O(px+w*.77,py+h*.27,30,30,82,sk[2]);
      L(px+w/2,py,px+w/2,py+h,'#a38a72',12);
      L(px,py+h*.56,px+w,py+h*.56,'#a38a72',10);
    }
    const outdoor = ['porch','market','lakeside','garden'].includes(name);
    const tableY = ['kitchen','library'].includes(name) ? 805 : name==='classroom' ? 813 : 0;
    function world(t,tod) {
      const sk=sky(tod);
      const g=x.createLinearGradient(0,0,0,740);
      g.addColorStop(0,sk[0]); g.addColorStop(1,sk[1]);
      flat(-350,-80,W+700,960,g);
      if (tod !== 'night') O(1440+(seed%4)*75,190,49,49,33,sk[2]);
      Q([[-350,653],[200,480],[500,511],[810,658],[1300,458],[1700,545],[W+360,475],[W+360,870],[-350,870]],61,'#a3af89');
      Q([[-350,768],[240,622],[545,668],[909,733],[1310,635],[1660,596],[W+360,620],[W+360,1130],[-350,1130]],62,'#86986e');
      flat(-350,954,W+700,210,fixed[2]);
    }
    function room(tod) {
      flat(-350,-100,W+700,1080, name==='clinic' ? fixed[0] : variant[0]);
      V(-320,645,W+320,962,12,fixed[0],0); L(-310,944,W+305,944,'#b3a087',11);
      flat(-350,951,W+700,204,fixed[2]);
      if (name==='kitchen' || name==='clinic') {
        for (let i=0;i<11;i++) L(i*247-270,957,i*309-385,1140,'#c9bba5',3);
        L(-340,1019,W+340,1019,'#c9bba5',3);
      } else {
        for (let i=0;i<9;i++) L(i*285-300,958,i*317-410,1140,'#795d49',3);
      }
      if (name!=='classroom' && name!=='workshop') windowAt(name==='bedroom'?185:1300,138,455,360,tod);
    }
    function simpleSeat(cx,col,at=846) {
      L(cx-75,at+5,cx-83,969,'#5e554c',12); L(cx+75,at+5,cx+87,969,'#5e554c',12);
      V(cx-90,at-115,cx+90,at+1,cx,col); V(cx-99,at-16,cx+98,at+22,cx+7,col);
    }
    function bg(t,tod) {
      outdoor ? world(t,tod) : room(tod);
      if (name==='kitchen') {
        V(116,534,840,759,50,variant[1]); V(107,519,855,550,51,'#eee5d2');
        for(let i=0;i<4;i++){const z=125+i*176;V(z,558,z+151,713,52+i,'#b4bc9d'); L(z+96,624,z+132,624,'#675e57',5);}
        V(156,140,751,345,65,variant[1]); L(450,151,450,333,'#6e8167',5);
        O(580,523,78,15,67,'#647a7d'); L(577,521,577,448,'#77878a',12); L(577,449,619,449,'#77878a',11);
        V(840,190,1080,744,68,'#dadee0'); L(850,470,1070,470,'#8e989d',6); L(868,507,868,588,'#818a90',8);
        for(const [i,cx] of seats.entries())simpleSeat(cx,i?variant[2]:fixed[1]);
        plant(1622,738,94,.78);
      } else if(name==='bedroom') {
        V(1055,426,1751,844,71,variant[2]); V(1019,723,1790,897,72,'#e5d3c9');
        V(1110,664,1350,746,73,'#fcf5e9'); V(1460,670,1685,740,74,'#f9f2e7');
        V(1021,784,1794,896,75,variant[1]); L(1040,821,1750,821,'#e7d9d7',5);
        V(720,766,915,930,76,'#8b624d'); L(735,845,899,845,'#b48360',5);
        L(813,748,813,552,'#76584d',9);
        Q([[748,573],[775,485],[849,485],[882,573]],77,'#e8c48e'); O(815,753,56,14,78,'#9b7d5d');
        V(177,588,548,889,79,'#ac886e'); for(let i=0;i<3;i++)L(206,680+i*68,528,680+i*68,'#6f574c',5);
      } else if(name==='porch') {
        flat(-280,731,W+560,250,'#c9aa8b'); for(let i=0;i<8;i++)L(-350,756+i*27,W+350,756+i*27,'#9c8169',3);
        for(const px of [-120,250,1670,2070]) V(px-22,40,px+24,947,px+700,'#ebdac0');
        Q([[-330,75],[W+330,75],[W+330,169],[-330,202]],48,'#9b725d');
        for(let i=0;i<20;i++)V(i*112-140,554,i*112-121,729,300+i,'#d7c3a1');
        L(-150,631,W+100,631,'#c6a987',12);
        seats.forEach(cx=>simpleSeat(cx,variant[1])); plant(475,914,91,1.3); plant(1780,903,95,1.6);
      } else if(name==='clinic') {
        V(240,193,602,410,71,'#f5f5ec'); const c=421;
        V(c-18,237,c+18,363,72,'#71a196'); V(c-63,281,c+63,316,73,'#71a196');
        V(1110,594,1780,838,74,fixed[1]); V(1100,581,1788,625,75,'#dce9e6');
        sign('RECEPTION',1444,703,'#435e63',30); O(960,248,64,64,76,'#f3eee2');
        L(960,249,960,207,'#657374',5); L(960,249,990,270,'#657374',5);
        seats.forEach(cx=>simpleSeat(cx,'#81a7b2')); plant(205,900,95,.84);
      } else if(name==='market') {
        const fruit=['#c76857','#dd9d54','#8ca45d','#d0bd59'];
        for (let k=0;k<3;k++) {
          const px=385+k*570, col=k===1?variant[1] : k===2?variant[2]:fixed[1];
          V(px-220,346,px-206,847,80+k,'#78634e'); V(px+208,345,px+223,847,84+k,'#78634e');
          Q([[px-189,245],[px+183,245],[px+255,374],[px-257,374]],91+k,col);
          for(let i=0;i<5;i++) Q([[px-187+i*75,250],[px-152+i*75,250],[px-184+i*101,374],[px-232+i*101,374]],110+k*10+i,'#f0e1bd');
          V(px-228,642,px+230,853,121+k,'#ac8861'); V(px-242,614,px+247,658,125+k,'#d4b089');
          for(let i=0;i<18;i++)O(px-193+(i%9)*47,596-Math.floor(i/9)*39,24,22,160+k*30+i,fruit[(i+k+seed%4)%4]);
        }
        sign('FRESH PRODUCE',955,690,'#fff2d0');
      } else if(name==='classroom') {
        V(246,154,1490,535,71,'#8d5e43'); V(273,181,1463,507,72,fixed[1]);
        const chalk='#ced7c5';
        sign('Monday',430,258,chalk,32); L(333,292,729,292,chalk,4); L(333,341,628,341,chalk,4);
        Q([[949,273],[1046,273],[1046,364],[949,364]],73,'#648779');
        L(950,272,1046,365,chalk,4); L(1046,272,950,365,chalk,4);
        for(const [i,px] of seats.entries()) simpleSeat(px,i?variant[1]:variant[2]);
        V(1533,228,1742,522,77,'#e8d3a0'); sign('A B C',1638,332,'#875750',28);
      } else if(name==='library') {
        for(let k=0;k<3;k++) {
          const px=60+k*415; V(px,133,px+375,757,81+k,fixed[1]);
          for(let row=0;row<4;row++) {
            const y=282+row*151;
            V(px+14,y-135,px+359,y,114+k*5+row,'#5c5247',0);
            for(let i=0;i<7;i++){
              const bh=55+(i*19+k*17+seed%31)%57, c=palettes[(i+row+k+seed)%6][(i+k)%3];
              V(px+23+i*46,y-bh,px+58+i*46,y,190+k*80+row*8+i,c,1);
            }
            L(px+7,y,px+369,y,'#bc9676',9);
          }
        }
        seats.forEach(cx=>simpleSeat(cx,variant[1])); plant(1700,887,87,1.03);
      } else if(name==='lakeside') {
        Q([[-320,675],[164,658],[586,700],[1154,630],[1649,666],[W+360,618],[W+360,920],[-320,920]],76,fixed[1]);
        for(let i=0;i<16;i++){
          const z=(i*171+seed%283)%2190-100, y=692+i%5*45;
          L(z+Math.sin(t*.56+i)*16,y,z+84+17*(i%4),y,'#b4d0c9',4);
        }
        Q([[1190,745],[1610,745],[1940,1010],[779,1010]],79,'#af8f73');
        for(let i=0;i<6;i++) L(1160-i*60,778+i*37,1665+i*47,778+i*37,'#7e6654',5);
        for(const px of [95,250,1840,1960]) for(let k=0;k<5;k++) L(px+k*14,982,px+k*29-48,703+(k%2)*38,'#697a4e',10);
        L(480,864,1070,864,'#6d523e',19); L(516,864,508,974,'#6d523e',14); L(1040,864,1061,972,'#6d523e',14);
        V(477,745,1067,847,83,'#b69778');
      } else if(name==='workshop') {
        V(128,185,1503,644,71,'#b4a181');
        for(let i=0;i<16;i++) for(let j=0;j<6;j++)O(168+i*83,224+j*68,4,4,210+i*9+j,'#6d6253');
        for(let i=0;i<6;i++){const px=295+177*i; L(px,300,px+37,468,i%2?'#645d59':'#94604e',15); O(px,296,28,18,140+i,'#8a8881');}
        V(190,752,1671,885,72,'#987356'); V(170,728,1691,760,73,'#c49369');
        for(const px of [253,1534]) L(px,871,px-12,981,'#654e43',28);
        for(let i=0;i<4;i++)V(1110+i*98,661,1192+i*98,727,75+i, i%2 ? '#74948c':'#a78265');
        seats.forEach(cx=>simpleSeat(cx,variant[1]));
      } else {
        for(let i=0;i<15;i++) V(-264+i*175,404,-224+i*175,770,119+i,'#cabb95');
        L(-260,510,W+260,510,'#b09b77',19); L(-260,690,W+260,690,'#b09b77',19);
        for(const [i,px] of [400,1370].entries()) {
          Q([[px-270,737],[px+250,737],[px+340,951],[px-350,951]],70+i,'#a07e5f');
          Q([[px-221,752],[px+223,752],[px+288,907],[px-296,907]],75+i,'#766d4e');
          for(let j=0;j<14;j++) leaf(px-222+(j%7)*71,787+Math.floor(j/7)*65,102+j+i*17,j%4===0?'#c09758':'#779157');
        }
        seats.forEach(cx=>simpleSeat(cx,variant[1]));
        plant(1766,890,83,1.4); plant(123,895,87,1.15);
      }
    }
    function fg() {
      const center = name==='classroom' ? 777 : 960, w = name==='classroom' ? 450 : 437;
      V(center-w,tableY,center+w,tableY+43,44, variant[2]);
      for(const side of [-1,1]) L(center+side*(w-55),tableY+39,center+side*(w-22),978,'#725440',19);
      if(name==='classroom') V(center-109,tableY-11,center+53,tableY+6,47,'#e3d5bb',1);
      if(name==='library') { V(center-102,tableY-10,center+75,tableY+8,48,'#a98072',1); V(center+88,tableY-8,center+193,tableY+7,49,'#e8d4a9',1); }
      if(name==='kitchen') O(center,tableY+5,80,19,52,'#f6eee0');
    }
    return { bg, ...(tableY ? { fg,tableY } : {}), slots, hipSit:850,sway:false };
  });

});
