export default async function (D) {
  D.duration = 4; D.sky('day'); D.fog('#cfd8de', 300, 2500); D.sun(50, 42, 3.0, '#fff0d8', 80); D.ambient('#c0ccd8', .6);
  D.water(1400, 0, '#1b4553', { wave: .14, scale: 30 });
  const put = (m, x, z, ry) => { m.position.set(x, 0, z); m.rotation.y = ry; D.add(m); D.animate(t => { m.userData.update(t); m.position.y = Math.sin(t * 1.4 + x) * .1; }); return m; };
  put(D.boat('destroyer', 'us'), 0, 0, .5);
  put(D.boat('patrol_boat', 'us'), -42, 36, -.4); put(D.boat('landing_craft', 'us'), -28, 52, .6); put(D.boat('sampan', 'vn'), -58, 56, 1.0);
  const cam = (location.search.match(/cam=([-\d.,]+)/) || [, '70,22,90,0,6,5'])[1].split(',').map(Number);
  D.camera.path([{ t: 0, pos: cam.slice(0, 3), look: cam.slice(3, 6) }, { t: 4, pos: cam.slice(0, 3), look: cam.slice(3, 6) }]);
}
