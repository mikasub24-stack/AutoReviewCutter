// Mã GLSL vẽ video «Zoom khoa học»: tám tầng thang đo, mỗi tầng một hàm vẽ bằng toán (không ảnh, không mô hình 3D, không AI).
// Mỗi khung chỉ vẽ hai tầng liền kề rồi hòa vào nhau theo trọng số (xem zoom-plan.js: blend).
(function (root) {
  'use strict';
  const FRAGMENT = `
precision highp float;
uniform vec2 uRes;
uniform float uT, uW0, uW1, uS0, uS1, uRot, uFade;
uniform vec2 uDrift;
uniform int uK0, uK1;
const float PI = 3.14159265;

float hash11(float p){ p = fract(p * .1031); p *= p + 33.33; p *= p + p; return fract(p); }
float hash21(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 hash22(vec2 p){ vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
float vnoise(vec2 p){
  vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(hash21(i), hash21(i + vec2(1., 0.)), f.x), mix(hash21(i + vec2(0., 1.)), hash21(i + vec2(1., 1.)), f.x), f.y);
}
float fbm(vec2 p){
  float a = .5, s = 0.;
  for (int i = 0; i < 5; i++) { s += a * vnoise(p); p = p * 2.03 + vec2(17.1, 9.2); a *= .5; }
  return s;
}
mat2 rot(float a){ float c = cos(a), s = sin(a); return mat2(c, -s, s, c); }

// Voronoi: x = khoảng cách tới điểm gần nhất, y = tới điểm thứ hai, zw = mã ô; gV = vectơ từ điểm gần nhất tới điểm đang vẽ.
vec2 gV;
vec4 vor(vec2 p, float jit){
  vec2 ip = floor(p), fp = fract(p);
  float f1 = 9., f2 = 9.; vec2 id = vec2(0.), best = vec2(0.);
  for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
    vec2 g = vec2(float(i), float(j));
    vec2 o = .5 + jit * (hash22(ip + g) - .5);
    vec2 r = g + o - fp;
    float d = dot(r, r);
    if (d < f1) { f2 = f1; f1 = d; id = ip + g; best = r; }
    else if (d < f2) { f2 = d; }
  }
  gV = -best;
  return vec4(sqrt(f1), sqrt(f2), id);
}

// ---------- Tầng 0: khu rừng thông nhìn từ trên cao, giữa rừng có khoảng trống đầy nắng ----------
vec3 lvForest(vec2 p){
  vec2 q = p * 1.15;
  vec2 pw = q + .35 * vec2(fbm(q * .35 + 4.), fbm(q * .35 + 11.)) - .17;
  float riv = abs(fbm(q * .22 + vec2(3.1, 7.7)) - .5);
  vec4 v = vor(pw, .9);
  vec2 d = gV;
  float r = length(d), a = atan(d.y, d.x), hs = hash21(v.zw);
  float cr = .40 + .16 * hs;
  float cone = clamp(1. - r / cr, 0., 1.);
  float spokes = .5 + .5 * sin(a * 10. + hs * 40. + r * 9.);
  vec3 g1 = mix(vec3(.05, .17, .08), vec3(.15, .36, .13), hs);
  vec3 col = g1 * (.75 + 1.25 * cone);
  col *= .78 + .45 * spokes * (.35 + cone);
  float lit = clamp(.5 + .9 * dot(d / (r + 1e-3), normalize(vec2(-.6, .8))), 0., 1.);
  col += vec3(.13, .16, .03) * lit * pow(cone, .6);
  col = mix(vec3(.008, .03, .018), col, smoothstep(cr * 1.08, cr * .62, r));
  col *= .75 + .5 * fbm(p * .22 + 5.);
  // dòng suối uốn lượn, mặt nước phản chiếu bầu trời
  float water = smoothstep(.034, .018, riv);
  vec3 wcol = mix(vec3(.02, .10, .14), vec3(.20, .42, .46), fbm(p * 1.6 + uT * .15));
  col = mix(col, wcol, water * .96);
  float bank = smoothstep(.06, .034, riv) * (1. - water);
  col = mix(col, vec3(.16, .13, .07), bank * .55);
  // khoảng trống ở tâm: đồng cỏ đầy nắng
  float cl = smoothstep(1.7, .65, length(p + vec2(.2, -.1)));
  vec3 meadow = mix(vec3(.30, .50, .12), vec3(.62, .72, .22), fbm(p * 3.2 + 1.7));
  meadow *= .85 + .3 * vnoise(p * 17.);
  col = mix(col, meadow, cl);
  return col;
}

// ---------- Tầng 1: sát mặt đất, dương xỉ trong nắng lốm đốm ----------
vec3 lvFloor(vec2 p){
  vec2 q = p * .74;
  vec4 v = vor(q, .7);
  vec2 d = gV;
  float r = length(d), a = atan(d.y, d.x), hs = hash21(v.zw);
  vec3 soil = mix(vec3(.05, .035, .02), vec3(.16, .11, .06), fbm(p * 3.5));
  soil *= .8 + .4 * vnoise(p * 30.);
  float N = 15.;
  float sector = 2. * PI / N;
  float aa = a + hs * 6.28 + r * (1.5 * (hs - .5));
  float ai = floor(aa / sector);
  float da = fract(aa / sector) - .5;
  float lateral = r * abs(sin(da * sector));
  float len = .31 + .1 * hash21(v.zw + ai);
  float u = clamp(r / len, 0., 1.);
  float half_ = (.008 + .030 * sin(u * PI) * (1. - u * .3)) * (.8 + .5 * hash21(vec2(ai, hs)));
  float tooth = .5 + .5 * sin(r * 95. + abs(da) * 40.);
  float blade = smoothstep(half_ * (1.25 + .6 * tooth), half_ * (.3 + .3 * tooth), lateral) * step(r, len);
  vec3 fern = mix(vec3(.04, .22, .06), vec3(.36, .64, .14), u);
  fern *= .8 + .3 * tooth;
  fern = mix(fern, vec3(.45, .62, .2), smoothstep(.02, .0, lateral) * .8);
  vec3 col = mix(soil, fern, blade);
  // nắng lọt qua tán lá thành các mảng sáng
  float sun = smoothstep(.46, .66, fbm(p * .55 + vec2(uT * .05, 0.)));
  col *= .38 + 1.35 * sun;
  col += vec3(.16, .13, .02) * sun * blade;
  return col;
}

// ---------- Tầng 2: một chiếc lá nhìn xuyên sáng, gân lá phân nhánh ----------
vec3 lvLeaf(vec2 p){
  float mid = .12 * sin(p.y * .6);
  float x = p.x - mid;
  float u = abs(x);
  vec3 base = mix(vec3(.10, .38, .05), vec3(.30, .62, .10), fbm(p * 1.1 + 2.));
  float vein1 = abs(fract((p.y - u * 1.25) * .78) - .5);
  float lateral = smoothstep(.055, .012, vein1) * smoothstep(.0, .35, u);
  vec4 v = vor(p * 3.2, .95);
  float net = smoothstep(.10, .0, v.y - v.x);
  float midrib = smoothstep(.20, .035, u);
  float sub = smoothstep(.014, .0, abs(fract(vnoise(p * 2.) + p.y * .0) - .5) - .47);
  vec3 col = base;
  col = mix(col, vec3(.55, .78, .20), net * .38);
  col = mix(col, vec3(.74, .88, .28), lateral * .75);
  col = mix(col, vec3(.88, .94, .45), midrib);
  col *= .84 + .3 * vnoise(p * 26.) * (1. - midrib);
  float back = .75 + .35 * smoothstep(1.4, 0., length(p));
  col *= back;
  col += vec3(.05, .08, 0.) * sub;
  return col;
}

// ---------- Tầng 3: lớp biểu bì, tế bào xếp mảnh ghép và khí khổng đóng mở ----------
float stomaMask(vec2 s, out float slit){
  s.x *= .78;
  float r = length(s);
  float outer = smoothstep(.40, .34, r);
  float inner = smoothstep(.12, .05, length(vec2(s.x * .45, s.y)) );
  slit = smoothstep(.07, .0, abs(s.x) * 3. + abs(s.y) * .22 - .035) * step(abs(s.y), .24);
  return outer;
}
vec3 lvEpidermis(vec2 p){
  vec2 pw = p * 1.1 + .26 * vec2(vnoise(p * 3.3), vnoise(p * 3.3 + 7.)) - .13;
  vec4 v = vor(pw, .9);
  vec2 d = gV;
  float hs = hash21(v.zw);
  float edge = smoothstep(.0, .075, v.y - v.x);
  vec3 cell = mix(vec3(.30, .58, .22), vec3(.52, .76, .30), hs);
  cell *= .86 + .28 * (1. - v.x) + .1 * vnoise(p * 12.);
  vec2 dd = gV * 2.2;
  float blob = smoothstep(.55, .12, length(vec2(dd.x * .9, dd.y)) + .2 * vnoise(dd * 5. + hs * 9.));
  cell = mix(cell, vec3(.11, .38, .10), blob * .38);
  vec3 wall = vec3(.82, .93, .62);
  vec3 col = mix(wall, cell, edge);
  float s1;
  float m1 = stomaMask(gV * 1.7, s1) * step(.78, hs);
  col = mix(col, vec3(.66, .84, .36) * (.9 + .2 * smoothstep(.0, .35, length(gV * 1.7))), m1);
  col = mix(col, vec3(.02, .07, .03), s1 * m1 * .94);
  float s2; float m2 = stomaMask(p / 1.55, s2);
  col = mix(col, vec3(.72, .88, .42) * (.88 + .2 * smoothstep(.0, .6, length(p / 1.55))), m2);
  col = mix(col, vec3(.015, .05, .025), s2 * m2 * .96);
  return col;
}

// ---------- Tầng 4: mô giậu, mỗi tế bào chứa vòng lục lạp quanh không bào ----------
vec3 lvMesophyll(vec2 p){
  vec2 q = p * .78;
  vec4 v = vor(q, .7);
  vec2 d = gV;
  float r = length(d), a = atan(d.y, d.x), hs = hash21(v.zw);
  float edge = v.y - v.x;
  float wall = smoothstep(.16, .045, edge);
  vec3 cyto = mix(vec3(.58, .80, .40), vec3(.40, .66, .30), smoothstep(.0, .45, r));
  float vac = smoothstep(.20, .165, r + .03 * vnoise(d * 12.));
  vec3 col = mix(cyto, vec3(.72, .90, .86), vac * .9);
  col = mix(col, vec3(.45, .70, .50), smoothstep(.215, .185, r) * (1. - vac) * .5);
  float NS = 13., sec = 2. * PI / NS;
  float best = 9.; float shade = 0.;
  for (int k = -1; k <= 1; k++) {
    float ai = floor(a / sec) + float(k);
    float h2 = hash21(vec2(ai, hs * 91.7));
    float ac = (ai + .5) * sec + (h2 - .5) * sec * .6;
    vec2 cdir = vec2(cos(ac), sin(ac));
    vec2 cpos = (.31 + .07 * h2) * cdir;
    vec2 e = d - cpos;
    float et = dot(e, vec2(-cdir.y, cdir.x)), er = dot(e, cdir);
    float dc = length(vec2(et / (.075 + .02 * h2), er / (.05 + .012 * h2)));
    if (dc < best) { best = dc; shade = h2; }
  }
  float chl = smoothstep(1.06, .86, best);
  vec3 ccol = mix(vec3(.04, .30, .07), vec3(.20, .60, .14), clamp(1. - best, 0., 1.) + .15 * shade);
  ccol += vec3(.0, .05, .0) * smoothstep(.5, .0, abs(best - .55));
  col = mix(col, vec3(.02, .16, .05), smoothstep(1.3, .9, best) * .35 * (1. - chl));
  col = mix(col, ccol, chl);
  if (hs > .82) {
    vec2 np = d - vec2(.0, .0);
    float nuc = smoothstep(.095, .07, length(np));
    col = mix(col, vec3(.28, .30, .55), nuc * (1. - vac));
  }
  col = mix(col, vec3(.88, .94, .62), wall * .95);
  col *= .88 + .2 * vnoise(p * 20.);
  return col;
}

// ---------- Tầng 5: bên trong lục lạp, chồng grana như chồng đồng xu trong chất nền ----------
vec3 lvChloroplast(vec2 p){
  vec3 bg = mix(vec3(.05, .13, .10), vec3(.13, .26, .14), fbm(p * 1.4));
  bg += .05 * vnoise(p * 55.) * vec3(.9, 1., .6);
  vec2 q = p * .78;
  vec4 v = vor(q, .75);
  float hs = hash21(v.zw);
  vec2 d = rot(hs * 6.28) * gV;
  vec3 col = bg;
  // thylakoid nối giữa các grana
  float lam = smoothstep(.028, .0, abs(v.y - v.x - .06 - .03 * sin(gV.x * 18.)) ) * .0;
  float rim = smoothstep(.08, .0, abs((v.y - v.x) - .28));
  col = mix(col, vec3(.14, .38, .16), rim * .35);
  // hạt tinh bột sáng
  if (hs > .88) {
    float st = smoothstep(.36, .30, length(vec2(d.x * .8, d.y)));
    col = mix(col, vec3(.78, .84, .66) * (.9 + .2 * vnoise(p * 9.)), st);
    return col * (.95 + .05 * hs);
  }
  // chồng đồng xu: hình chữ nhật bo, vằn ngang
  vec2 g = vec2(abs(d.x) - .23 * (.8 + .5 * hs), abs(d.y) - .26 * (.8 + .6 * (1. - hs)));
  float box = length(max(g, 0.)) + min(max(g.x, g.y), 0.) - .05;
  float in_ = smoothstep(.0, -.02, box);
  float layers = .5 + .5 * sin(d.y * 52. + hs * 9.);
  vec3 gcol = mix(vec3(.03, .26, .06), vec3(.16, .58, .13), layers);
  gcol = mix(gcol, vec3(.45, .85, .30), smoothstep(.0, -.03, box) * (1. - smoothstep(-.03, -.06, box)) * .55);
  gcol *= .85 + .3 * (1. - smoothstep(.0, .35, length(d)));
  col = mix(col, gcol, in_);
  col = mix(col, vec3(.01, .06, .03), smoothstep(.10, .0, box) * (1. - in_) * .4);
  return col;
}

// ---------- Tầng 6: màng thylakoid, hai lớp lipid và các phức hợp protein bắt ánh sáng ----------
float ball(vec2 d, float R, out vec3 n){
  float rr = dot(d, d);
  if (rr >= R * R) { n = vec3(0., 0., 1.); return 0.; }
  float z = sqrt(R * R - rr);
  n = vec3(d / R, z / R);
  return z;
}
vec3 shade3(vec3 base, vec3 n, float spec){
  vec3 L = normalize(vec3(-.45, .65, .6));
  float df = max(dot(n, L), 0.);
  vec3 H = normalize(L + vec3(0., 0., 1.));
  return base * (.22 + .95 * df) + spec * pow(max(dot(n, H), 0.), 40.) * vec3(1., .96, .85);
}
vec3 lvThylakoid(vec2 p){
  vec3 col = mix(vec3(.02, .05, .12), vec3(.06, .16, .22), fbm(p * .5 + 2.));
  float band = floor(p.y / 2.8 + .5);
  float yl = p.y - band * 2.8;
  float wav = .22 * sin(p.x * .55 + band * 2.3) + .08 * sin(p.x * 1.3 + band);
  float ym = yl - wav;
  // lumen sáng ở giữa hai lớp
  col += vec3(.02, .09, .12) * smoothstep(.55, .0, abs(ym)) * .8;
  // hai hàng đầu lipid (cầu nhỏ) và đuôi mờ
  for (int s = 0; s < 2; s++) {
    float sy = s == 0 ? -.42 : .42;
    float cx = floor(p.x / .24 + .5);
    for (int k = -1; k <= 1; k++) {
      float xi = cx + float(k);
      float jx = hash21(vec2(xi, band * 3. + float(s))) - .5;
      vec2 c = vec2(xi * .24 + jx * .07, sy + .04 * (hash21(vec2(xi, float(s) + 9.)) - .5));
      vec3 n;
      float z = ball(vec2(p.x, ym) - c, .105, n);
      if (z > 0.) col = shade3(vec3(.95, .72, .35), n, .5);
    }
    float tail = smoothstep(.3, .0, abs(ym - sy * .55)) * .0;
  }
  col += vec3(.10, .07, .03) * smoothstep(.34, .0, abs(abs(ym) - .12)) * .35;
  // phức hợp protein: các khối tròn lớn xen kẽ
  vec2 gp = vec2(p.x / 1.9 + band * .37, 0.);
  float gx = floor(gp.x);
  for (int k = -1; k <= 1; k++) {
    float xi = gx + float(k);
    float h = hash21(vec2(xi, band + 31.));
    if (h < .22) continue;
    vec2 c = vec2((xi + .5 + (h - .5) * .5) * 1.9 - band * .37 * 1.9, wav + (h - .5) * .12);
    float typ = fract(h * 7.31);
    vec3 base = typ < .34 ? vec3(.12, .62, .52) : typ < .67 ? vec3(.92, .45, .16) : vec3(.40, .38, .88);
    float R = .62 + .22 * fract(h * 3.7);
    vec3 n;
    vec2 e = vec2(p.x, yl) - c;
    e.y *= .78;
    float z = ball(e, R, n);
    float z2 = ball(e - vec2(.52 * (h - .5) * 2., .0), R * .72, n);
    if (z > 0. || z2 > 0.) {
      vec3 n1; float zz1 = ball(e, R, n1);
      vec3 n2; float zz2 = ball(e - vec2(.52 * (h - .5) * 2., .0), R * .72, n2);
      vec3 nn = zz2 + .12 > zz1 ? n2 : n1;
      float ao = .75 + .25 * smoothstep(.0, .6, nn.z);
      col = shade3(base * ao, nn, .6);
    }
  }
  // các hạt ánh sáng đi xuống từ phía trên
  for (int i = 0; i < 7; i++) {
    float fi = float(i);
    float ph = fract(uT * .32 + hash11(fi * 4.7));
    vec2 start = vec2((hash11(fi * 9.3) - .5) * 9., 6.5);
    vec2 dir = normalize(vec2(.28, -1.));
    vec2 pos = start + dir * ph * 13.5;
    vec2 e = p - pos;
    float al = dot(e, dir), pe = length(e - al * dir);
    float streak = smoothstep(.07, .0, pe) * smoothstep(1.6, .0, -al) * step(al, .05);
    float glow = .05 / (dot(e, e) + .04);
    col += vec3(1., .86, .45) * (streak * .9 + glow * .5);
  }
  return col;
}

// ---------- Tầng 7: phân tử diệp lục, nguyên tử magiê ở tâm hấp thụ năng lượng ánh sáng ----------
vec2 r90(vec2 v, int i){
  for (int k = 0; k < 4; k++) { if (k >= i) break; v = vec2(-v.y, v.x); }
  return v;
}
// Kết quả hợp nhất: gH = độ cao lớn nhất, gN = pháp tuyến, gC = màu gốc, gE = phát sáng.
float gH; vec3 gN, gC; float gE;
void atom(vec2 q, vec2 c, float R, vec3 col, float em){
  vec3 n;
  float z = ball(q - c, R, n);
  if (z > 0. && z > gH) { gH = z; gN = n; gC = col; gE = em; }
}
void stick(vec2 q, vec2 a, vec2 b, float rad){
  vec2 ab = b - a; float t = clamp(dot(q - a, ab) / dot(ab, ab), 0., 1.);
  float dd = length(q - (a + ab * t));
  if (dd < rad) {
    float z = sqrt(rad * rad - dd * dd) * .9;
    if (z > gH) {
      vec2 perp = normalize(vec2(-ab.y, ab.x));
      float side = dot(q - (a + ab * t), perp) / rad;
      gH = z; gN = normalize(vec3(perp * side, sqrt(max(1. - side * side, .02)))); gC = vec3(.62, .66, .72); gE = 0.;
    }
  }
}
vec3 lvMolecule(vec2 p){
  // nền: các phân tử khác mờ xa (bokeh) trong bóng tối xanh thẫm
  vec3 col = mix(vec3(.01, .03, .06), vec3(.03, .11, .13), fbm(p * .35 + 3.));
  for (int l = 0; l < 2; l++) {
    float sc = l == 0 ? .42 : .75;
    vec2 g = p * sc + vec2(float(l) * 13., 0.) + vec2(uT * .02, 0.);
    vec2 ig = floor(g), fg = fract(g);
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
      vec2 o = hash22(ig + vec2(float(i), float(j)) + float(l) * 7.);
      vec2 cc = vec2(float(i), float(j)) + o - fg;
      float rad = .16 + .2 * hash21(ig + vec2(float(i), float(j)) + 3.);
      float m = smoothstep(rad, rad * .55, length(cc)) * (.12 + .16 * float(l));
      vec3 bc = mix(vec3(.10, .45, .38), vec3(.25, .55, .90), hash21(ig + vec2(float(i), float(j)) + 9.));
      col += bc * m * .8;
    }
  }
  vec2 q = p * 1.35;
  gH = -1.; gN = vec3(0., 0., 1.); gC = vec3(0.); gE = 0.;
  vec3 cC = vec3(.52, .58, .66), cN = vec3(.25, .38, .98), cMg = vec3(.50, 1., .45);
  // que nối
  for (int i = 0; i < 4; i++) {
    vec2 qq = r90(q, i);
    vec2 N = vec2(2.05, 0.), A = vec2(2.85, 1.05), B = vec2(2.85, -1.05), Cb1 = vec2(4.1, .7), Cb2 = vec2(4.1, -.7), Ms = vec2(2.45, 2.45);
    stick(qq, vec2(0.), N, .2);
    stick(qq, N, A, .2); stick(qq, N, B, .2);
    stick(qq, A, Cb1, .2); stick(qq, B, Cb2, .2);
    stick(qq, Cb1, Cb2, .2);
    stick(qq, A, Ms, .2);
    stick(qq, Ms, vec2(1.05, 2.85), .2);
  }
  // đuôi phytol
  vec2 t0 = vec2(.7, -4.1);
  for (int i = 0; i < 7; i++) {
    float fi = float(i);
    vec2 a = i == 0 ? t0 : vec2(mod(fi, 2.) < .5 ? .7 : 1.5, -4.1 - fi * 1.15);
    vec2 b = vec2(mod(fi + 1., 2.) < .5 ? .7 : 1.5, -4.1 - (fi + 1.) * 1.15);
    stick(q, i == 0 ? t0 : a, b, .17);
  }
  // nguyên tử
  for (int i = 0; i < 4; i++) {
    vec2 qq = r90(q, i);
    atom(qq, vec2(2.05, 0.), .62, cN, 0.);
    atom(qq, vec2(2.85, 1.05), .50, cC, 0.); atom(qq, vec2(2.85, -1.05), .50, cC, 0.);
    atom(qq, vec2(4.1, .7), .48, cC, 0.); atom(qq, vec2(4.1, -.7), .48, cC, 0.);
    atom(qq, vec2(2.45, 2.45), .46, cC, 0.);
  }
  for (int i = 0; i < 8; i++) {
    float fi = float(i);
    atom(q, vec2(mod(fi + 1., 2.) < .5 ? .7 : 1.5, -4.1 - (fi + 1.) * 1.15), .38, cC, 0.);
  }
  float pulse = .5 + .5 * sin(uT * 2.6);
  atom(q, vec2(0.), 1.05, cMg, .35 + .35 * pulse);
  if (gH > 0.) {
    vec3 c = shade3(gC, gN, .85);
    c += gC * gE * .9;
    col = c;
  }
  // quầng sáng quanh magiê: năng lượng ánh sáng được hấp thụ
  float rm = length(q);
  col += vec3(.35, .95, .35) * (.07 / (rm * rm * .7 + .1)) * (.55 + .6 * pulse);
  col += vec3(.9, .8, .4) * smoothstep(.12, .0, abs(rm - (1.5 + 1.6 * fract(uT * .5)))) * (1. - fract(uT * .5)) * .6;
  return col;
}

vec3 level(int k, vec2 p){
  if (k == 0) return lvForest(p);
  if (k == 1) return lvFloor(p);
  if (k == 2) return lvLeaf(p);
  if (k == 3) return lvEpidermis(p);
  if (k == 4) return lvMesophyll(p);
  if (k == 5) return lvChloroplast(p);
  if (k == 6) return lvThylakoid(p);
  return lvMolecule(p);
}

void main(){
  vec2 uv = (gl_FragCoord.xy - .5 * uRes) / uRes.x;
  vec2 u2 = rot(uRot) * uv + uDrift;
  vec3 col = vec3(0.);
  if (uW0 > .002) col += level(uK0, u2 * uS0) * uW0;
  if (uW1 > .002) col += level(uK1, u2 * uS1) * uW1;
  vec2 vv = gl_FragCoord.xy / uRes - .5;
  col *= 1. - .62 * dot(vv, vv) * 1.9;
  col = pow(max(col, 0.), vec3(.92));
  col += (hash21(gl_FragCoord.xy + fract(uT) * 91.7) - .5) * .018;
  gl_FragColor = vec4(col * uFade, 1.);
}
`;
  const VERTEX = 'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}';
  root.zoomShader = { FRAGMENT, VERTEX };
  if (typeof module === 'object' && module.exports) module.exports = root.zoomShader;
})(typeof self !== 'undefined' ? self : this);
