// Cảnh mới hoàn toàn: ngọn hải đăng trên vách đá, biển lúc hoàng hôn, thuyền, người gác
export default async function (D) {
  const T = D.THREE; D.duration = 8;
  D.sky('evening'); D.fog('#c99a7a', 80, 700); D.sun(250, 6, 3.0, '#ff9a52', 60); D.ambient('#9aa6c8', .5);
  D.water(900, 0, '#1f4c5e', { wave: .5 });
  // vách đá: bề mặt địa hình có nhiễu
  const H = (x, z) => { const d = Math.hypot(x * .9, z); const base = Math.max(-1.5, 9 - d * .28); return base + D.noise(x * .08, 0, z * .08) * 2.4 - (z > 12 ? (z - 12) * .35 : 0); };
  const cliff = D.terrain(90, 70, H, D.mat({ tex: 'rock_boulder_cracked', repeat: 14, color: '#9a8f82', rough: .95 }), 200);
  D.add(cliff); D.shoreFoam(90, 70, H, 0, { band: 1.1 });
  for (let i = 0; i < 26; i++) { const a = D.rand() * 6.28, r = 6 + D.rand() * 22; const m = D.rock(i + 3); { const x = Math.cos(a) * r, z = Math.sin(a) * r * .8; m.position.set(x, H(x, z) - .2, z); }; m.scale.setScalar(.6 + D.rand() * 1.8); m.rotation.y = D.rand() * 6; D.add(m); }
  for (const [x, z] of [[-9, 4], [-12, 8], [11, 6], [14, 1]]) { const t = D.tree('pine', x * 3 + z); t.position.set(x, H(x, z) - .1, z); t.scale.setScalar(.55); D.add(t); }
  // hải đăng: thân thon sơn sọc, ban công, đèn
  const lh = D.group(); lh.position.set(0, H(0, -2) - .3, -2);
  const white = D.mat({ color: '#e9e2d6', rough: .75 }), red = D.mat({ color: '#a8322b', rough: .7 }), stone = D.mat({ tex: 'stone_wall_03', repeat: 3, color: '#a59d90' });
  lh.add(D.lathe([[3.2, 0], [3.0, .6], [2.55, 1.0], [2.5, 1.0]], stone));
  const prof = (y0, y1, r0, r1, m) => { const o = D.lathe([[r0, y0], [r1, y1]], m); lh.add(o); return o; };
  const band = [[1, 4.2, white], [4.2, 7.4, red], [7.4, 10.6, white], [10.6, 13.8, red], [13.8, 17, white]];
  band.forEach(([a, b, m], i) => { const rr = x => 2.5 - (x - 1) * .088; prof(a, b, rr(a), rr(b), m); });
  lh.add(D.lathe([[1.6, 17], [2.8, 17], [3.0, 17.3], [3.0, 17.5], [1.55, 17.5]], D.metal('#2c2f33', .5)));
  const rail = D.torus(2.9, .05, D.metal('#2c2f33', .4)); rail.rotation.x = Math.PI / 2; rail.position.y = 18.4; lh.add(rail);
  for (let i = 0; i < 24; i++) { const a = i / 24 * 6.283; const p = D.cylinder(.04, .04, 1, D.metal('#2c2f33', .4)); p.position.set(Math.cos(a) * 2.9, 17.9, Math.sin(a) * 2.9); lh.add(p); }
  lh.add(D.lathe([[1.5, 17.5], [1.5, 20], [1.45, 20]], D.glass('#ffe9a8', .35)));
  const lamp = D.sphere(.7, D.mat({ color: '#fff2c0', emissive: '#ffcf70', emissiveIntensity: 4, rough: .3 })); lamp.position.y = 18.8; lh.add(lamp);
  lh.add(D.lathe([[1.9, 20], [.4, 21.8], [.1, 22.4], [0, 22.5]], D.mat({ color: '#7d2a24', rough: .6 })));
  D.add(lh);
  D.light(0, H(0, -2) + 19, -2, '#ffcf70', 40, 40);
  D.spot([0, H(0, -2) + 19, -2], [60, 22, 20], '#ffe2a0', 6000, 8, .6);
  // nhà gác nhỏ: tường đá, mái, cửa
  const house = D.group(); house.position.set(6.5, H(6.5, 2.5) - .1, 2.5); house.rotation.y = -.3;
  const walls = D.box(4, 2.4, 3, stone, .05); walls.position.y = 1.2; house.add(walls);
  const roof = D.gableRoof(4, 3, 1.5, { over: .35, color: '#6a3d2f' }); roof.position.y = 2.4; house.add(roof);
  const ch = D.chimney(.5, 1.5); ch.position.set(1.0, 2.9, -.6); house.add(ch);
  const door = D.box(.8, 1.7, .12, D.mat({ color: '#4a3020', rough: .7 })); door.position.set(0, .85, 1.5); house.add(door);
  const win = D.box(.7, .7, .08, D.mat({ color: '#ffe2a0', emissive: '#ffb347', emissiveIntensity: 2.5 })); win.position.set(1.3, 1.4, 1.52); house.add(win);
  D.add(house);
  D.light(7.6, H(6.5, 2.5) + 1.8, 4.6, '#ffb347', 40, 12);
  // thuyền buồm xa
  const boat = D.group(); boat.position.set(-28, 0, 24);
  boat.add(D.lathe([[0, -.4], [.9, -.2], [1.3, .3], [1.2, .6], [0, .6]], D.mat({ color: '#d8d0c2', rough: .6 })).rotateZ(Math.PI / 2));
  const mast = D.cylinder(.05, .06, 7, D.mat({ color: '#6b4a2a' })); mast.position.y = 3.6; boat.add(mast);
  const sail = D.extrude([[0, 0], [0, 6], [2.6, .4]], .03, D.mat({ color: '#efe6d4', rough: .9, double: true }), .0); sail.position.set(-.05, .9, 0); sail.rotation.y = Math.PI / 2; boat.add(sail);
  D.add(boat); D.animate((t) => { boat.position.x = -28 + t * .35; boat.position.y = Math.sin(t * 1.3) * .12; boat.rotation.z = Math.sin(t * 1.1) * .03; });
  D.animate((t) => { lh.rotation.y = t * .6; });
  // người gác đứng gần nhà
  D.person({ role: 'civilian', nation: 'us', x: 2.2, y: H(2.2, 5.5), z: 5.5, ry: 200, pose: 'stand' });
  D.camera.path([{ t: 0, pos: [-30, 14, 62], look: [0, 15, -2] }, { t: 8, pos: [26, 14, 52], look: [0, 15, -2] }]);
}
