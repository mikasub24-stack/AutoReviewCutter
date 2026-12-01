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
  lifeDraw.registerPlace('home', G => {
    const { x, W, wash, blob, rectPts, ellPts, line, shade } = G;
    const slots = { stand1: { x: 300 }, stand2: { x: 700 }, stand3: { x: 1000 }, stand4: { x: 1300 }, stand5: { x: 1560 }, sofa1: { x: 1280, seat: 1 }, sofa2: { x: 1500, seat: 1 }, sofa3: { x: 1720, seat: 1 }, door: { x: 130 } };
    function bg(t, tod) {
      wash(blob(rectPts(-300, -40, W + 300, 970, 3), 1, 4), '#eadcc2', { ink: false, edge: 0 });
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
      wash(blob(rectPts(1130, 640, 1860, 860, 3), 40, 4), '#b5646b', { edge: 14 });
      wash(blob(rectPts(1110, 800, 1880, 905, 3), 41, 3), '#c97b82', { edge: 12 });
      for (const dx of [1390, 1610]) line([[dx, 650], [dx, 880]], shade('#b5646b', 0.3), 3, 0.6);
      wash(blob(rectPts(1100, 700, 1160, 900, 3), 42, 2), '#9d4f56', { edge: 8 }); wash(blob(rectPts(1850, 700, 1910, 900, 3), 43, 2), '#9d4f56', { edge: 8 });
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
});
