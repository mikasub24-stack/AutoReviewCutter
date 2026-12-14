// Con cáo: vẽ hoàn toàn bằng khối mềm (SDF), không có trong thư viện Muse
export default async function (D) {
  const S = D.S, T = D.THREE; D.duration = 6;
  D.sky('day'); D.fog('#b9c8d6', 40, 400); D.sun(50, 36, 3.2, '#fff0d6', 20); D.ambient('#cfe0f5', .5);
  D.ground('dry_ground_01', 200, 60, '#9a9a6a').position.y = 0;
  const z2 = (f) => (x, y, z) => Math.min(f(x, y, Math.abs(z)), 1e9);
  const L = (A, B, r1, r2) => S.cone(A, B, r1, r2);
  const side = (fn) => (x, y, z) => fn(x, y, Math.abs(z));          // đối xứng trái phải
  const body = S.smooth(.07,
    S.ellipsoid([0, .39, 0], [.4, .19, .17]), S.ellipsoid([.24, .4, 0], [.2, .21, .16]), S.ellipsoid([-.26, .39, 0], [.22, .2, .17]),
    L([.36, .48, 0], [.54, .62, 0], .11, .08), S.ellipsoid([.6, .63, 0], [.14, .105, .095]), L([.64, .61, 0], [.82, .56, 0], .068, .026),
    side((x, y, z) => L([.56, .7, .065], [.5, .93, .1], .05, .008)(x, y, z)),
    side((x, y, z) => L([.3, .32, .1], [.33, .03, .1], .06, .032)(x, y, z)),
    side((x, y, z) => S.smooth(.04, L([-.3, .42, .11], [-.2, .2, .11], .1, .06), L([-.2, .2, .11], [-.3, .03, .1], .055, .03))(x, y, z)),
    S.smooth(.05, L([-.52, .42, 0], [-.78, .38, 0], .06, .12), L([-.78, .38, 0], [-1.05, .3, 0], .12, .09), L([-1.05, .3, 0], [-1.25, .27, 0], .09, .02)));
  const fur = S.noise(body, .008, 38, 3, 4);
  const col = (x, y, z, nx, ny, nz) => {
    const c = new T.Color('#c4601d'); const w = new T.Color('#f1e6d2'), d = new T.Color('#2a1d17'), n = D.noise(x * 9, y * 9, z * 9);
    if (y < .2 && x > -.4) c.copy(d); if (y < .09 && x < -.2) c.copy(d);
    if (x < -.95) c.copy(w);
    if (ny < -.2 && y > .2 && x > -.1 && x < .6) c.copy(w);
    if (x > .52 && y < .62 && Math.abs(z) < .09 && ny < .15) c.lerp(w, .85);
    if (x > .78) c.copy(d);
    if (x > .5 && y > .76) c.copy(d);
    return c.multiplyScalar(.82 + n * .36);
  };
  const fox = D.sdf(fur, { min: [-1.4, -.03, -.36], max: [.95, 1.02, .36], res: 150, color: col, rough: .85 });
  fox.scale.setScalar(1.6); fox.position.set(0, 0, 0); fox.rotation.y = .5; D.add(fox);
  for (const zz of [-1, 1]) { const e = D.sphere(.02 * 1.6, D.mat({ color: '#0a0806', rough: .15 })); e.position.set(.66 * 1.6, .66 * 1.6, zz * .075 * 1.6); const g = D.group(); g.rotation.y = .5; g.add(e); D.add(g); }
  const nose = D.sphere(.03 * 1.6, D.mat({ color: '#050403', rough: .2 })); nose.position.set(.83 * 1.6, .56 * 1.6, 0); const g2 = D.group(); g2.rotation.y = .5; g2.add(nose); D.add(g2);
  for (let i = 0; i < 60; i++) { const a = D.rand() * 6.28, r = 3 + D.rand() * 22; const gr = D.sdf(S.noise(S.cone([0, 0, 0], [0, .35, 0], .018, .004), .004, 30), { min: [-.05, -.02, -.05], max: [.05, .4, .05], res: 14, color: () => '#6f8a3a' }); }
  for (let i = 0; i < 12; i++) { const a = D.rand() * 6.28, r = 3 + D.rand() * 16; const m = D.rock(i + 20); m.position.set(Math.cos(a) * r, 0, Math.sin(a) * r); m.scale.setScalar(.4 + D.rand() * 1.2); D.add(m); }
  for (const [x, z] of [[-6, -6], [7, -9], [-10, -2], [12, 3]]) { const t = D.tree('pine', x * 3 + z); t.position.set(x, 0, z); t.scale.setScalar(.9); D.add(t); }
  D.camera.path([{ t: 0, pos: [3.2, 1.0, 3.4], look: [0, .6, 0] }, { t: 6, pos: [-2.6, 1.2, 3.6], look: [0, .6, 0] }]);
}
