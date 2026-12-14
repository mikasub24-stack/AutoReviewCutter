// Thử xe tăng cận cảnh
export default async function (D) {
  const T = D.THREE; D.duration = 6;
  D.sky('day'); D.fog('#c8d0d4', 60, 600); D.sun(60, 40, 3.2, '#ffeccc', 50); D.ambient('#c0ccd8', .5);
  const H = (x, z) => 0;
  D.add(D.terrain(200, 200, H, D.mat({ tex: 'forest_ground_04', repeat: 40, color: '#b0a07c', rough: 1 }), 60));
  const nat = (location.search.match(/nat=(\w+)/) || [, 'us'])[1];
  const tk = D.tank(nat); tk.position.set(0, .0, 0); tk.rotation.y = .6; D.add(tk);
  D.animate(t => { tk.userData.update(t * 3); tk.userData.turret.rotation.y = Math.sin(t) * .15; });
  const cam = (location.search.match(/cam=([-\d.,]+)/) || [, '7,2.6,-8.5,0,1.3,0'])[1].split(',').map(Number);
  D.camera.path([{ t: 0, pos: cam.slice(0, 3), look: cam.slice(3, 6) }, { t: 6, pos: cam.slice(0, 3), look: cam.slice(3, 6) }]);
}
