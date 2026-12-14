export default async function (D) {
  D.duration = 4; D.sky('day'); D.fog('#cfd8de', 200, 2000); D.sun(50, 45, 3.0, '#fff0d8', 60); D.ambient('#c0ccd8', .6);
  const which = (location.search.match(/set=(\w+)/) || [, 'f'])[1];
  const list = which === 'f' ? [['fighter', 'us', -9], ['fighter', 'gb', -3], ['fighter', 'de', 3], ['fighter', 'jp', 9], ['fighter', 'su', 15]]
    : which === 'b' ? [['bomber', 'us', -22], ['bomber', 'de', 12], ['bomber', 'su', 34]] : [['helicopter', 'us', -8], ['jet', 'us', 6], ['jet', 'su', 24]];
  for (const [k, n, x] of list) { const a = D.aircraft(k, n); a.position.set(x, 0, 0); a.rotation.y = .5; a.rotation.z = .08; D.add(a); D.animate(t => a.userData.update(t)); }
  const cam = (location.search.match(/cam=([-\d.,]+)/) || [, '-16,4,-20,2,0,0'])[1].split(',').map(Number);
  D.camera.path([{ t: 0, pos: cam.slice(0, 3), look: cam.slice(3, 6) }, { t: 4, pos: cam.slice(0, 3), look: cam.slice(3, 6) }]);
}
