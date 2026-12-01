/* Tab «Truyện đời thường»: các bối cảnh (tàu điện, quán ăn, nhà). Mỗi bối cảnh trả về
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
});
