// Cảnh mới hoàn toàn (chưa có sẵn): cầu thép vòm bắc qua sông trong thung lũng núi, xe tăng đang qua cầu, bộ binh trên bờ, sương sớm
export default async function (D) {
  const T = D.THREE; D.duration = 10;
  D.sky('morning'); D.fog('#b9c9d2', 40, 900); D.sun(70, 34, 3.0, '#ffe6c4', 70); D.ambient('#b9c8d8', .5);
  const ss = (x, a, b) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  // thung lũng: sông chạy dọc trục x, hai bên dựng thành núi
  const H = (x, z) => { const a = Math.abs(z); let h = -5 + ss(a, 8, 22) * 5.5 + Math.pow(Math.max(0, a - 22), 1.35) * .2; const rg = Math.pow(1 - Math.abs(2 * (D.noise(x * .004 + 2, 5, z * .004 + 1) * .5 + .5) - 1), 2); h += ss(a, 60, 260) * (rg * 170 + 14); h += D.noise(x * .035, 3, z * .035) * 6 * ss(a, 10, 50); h += D.noise(x * .12, 9, z * .12) * 1.2 * ss(a, 6, 30); return h; };
  const grass = D.mat({ tex: 'forest_ground_04', repeat: 90, color: '#a8c07c', rough: 1 });
  D.add(D.terrain(760, 560, H, grass, 380));
  D.water(420, -3.6, '#16343e', { wave: .12, scale: 18 });
  // cầu: mố đá, mặt cầu, vòm thép, thanh treo, lan can
  const steel = D.mat({ color: '#5a6168', metal: .8, rough: .45 }), conc = D.mat({ tex: 'stone_wall_03', repeat: 2, color: '#8e8a80', rough: .95 }), wood = D.mat({ color: '#6b5238', rough: .9 });
  const br = D.group(); br.position.set(0, 0, 0);
  for (const s of [-1, 1]) { const ab = D.box(7, 5.5, 4, conc, .05); ab.position.set(0, -1.1, s * 17.5); br.add(ab); }
  const deck = D.box(5.4, .5, 30, D.mat({ color: '#4d4a44', rough: .95 })); deck.position.set(0, 1.5, 0); br.add(deck);
  for (let i = -14; i <= 14; i++) { const pl = D.box(4.6, .06, .5, wood, 0); pl.position.set(0, 1.78, i + .0); br.add(pl); }
  for (const x of [-2.9, 2.9]) { const pts = []; for (let k = 0; k <= 24; k++) { const z = -15 + k * 30 / 24, u = z / 15, y = 1.8 + 8.4 * (1 - u * u); pts.push([x, y, z]); } br.add(D.tube(pts, .22, steel, 140));
    for (let z = -13; z <= 13; z += 2) { const u = z / 15, y = 1.8 + 8.4 * (1 - u * u), h = y - 1.8; if (h < .6) continue; const hg = D.cylinder(.04, .04, h, steel, 10); hg.position.set(x, 1.8 + h / 2, z); br.add(hg); }
    const rail = D.box(.08, .08, 30, steel, 0); rail.position.set(x * .93, 2.5, 0); br.add(rail);
    for (let z = -14; z <= 14; z += 2) { const pst = D.cylinder(.04, .04, .8, steel, 8); pst.position.set(x * .93, 2.15, z); br.add(pst); } }
  for (let z = -10; z <= 10; z += 4) { const u = z / 15, y = 1.8 + 8.4 * (1 - u * u); if (y < 6) continue; const cb = D.box(5.8, .18, .18, steel, 0); cb.position.set(0, y, z); br.add(cb); }
  D.add(br);
  // xe tăng đang qua cầu (mẫu xe có sẵn), chạy từ bờ này sang bờ kia
  const tank = D.tank('us'); tank.rotation.y = Math.PI; D.add(tank); D.animate(t => { const z = -22 + t * 3.0; tank.position.set(0, z > -15 && z < 15 ? 1.75 : H(0, z) + .02, z); tank.userData.update(t * 3.0); tank.userData.turret.rotation.y = Math.PI * 0 + Math.sin(t * .6) * .12; });
  // đường đất hai đầu cầu
  for (const s of [-1, 1]) { const cz = s * 36; const road = D.surface(4.6, 40, (x, z) => H(0, z + cz) + .1, D.mat({ color: '#7d6a4c', rough: 1 }), 80); road.position.set(0, 0, cz); D.add(road); }
  // cây thông, cọ phủ hai sườn núi
  for (let i = 0; i < 150; i++) { const x = (D.rand() - .5) * 240, z = (D.rand() < .5 ? -1 : 1) * (22 + D.rand() * 110); if ((Math.abs(z) < 24 && Math.abs(x) < 8) || (z < 0 && z > -50 && Math.abs(x) < 20)) continue; const t2 = D.tree(i % 5 ? 'pine' : 'broad', i + 5); t2.position.set(x, H(x, z) - .1, z); t2.scale.setScalar(.9 + D.rand() * 1.2); D.add(t2); }
  for (let i = 0; i < 24; i++) { const m = D.rock(i + 2); const x = (D.rand() - .5) * 120, z = (D.rand() < .5 ? -1 : 1) * (10 + D.rand() * 40); m.position.set(x, H(x, z) - .1, z); m.scale.setScalar(.7 + D.rand() * 2.4); m.rotation.y = D.rand() * 6; D.add(m); }
  // bộ binh đi theo đường bên bờ, một người đứng gác ở mố cầu
  for (let i = 0; i < 6; i++) D.person({ role: 'soldier', nation: 'us', x: 3.4 + (i % 2) * .9, y: H(3.4, -24 - i * 1.7) + .1, z: -24 - i * 1.7, ry: 0, pose: i % 3 ? 'walk_rifle' : 'hold_rifle' });
  D.person({ role: 'soldier', nation: 'us', x: -3.9, y: H(-3.9, 20) + .1, z: 20, ry: 200, pose: 'hold_rifle' });
  const cy = (x, z, d) => H(x, z) + d; D.camera.path([{ t: 0, pos: [-14, cy(-14, -32, 2.6), -32], look: [0, 3.5, 0] }, { t: 10, pos: [12, cy(12, -30, 2.2), -30], look: [0, 3.5, 4] }]);
}
