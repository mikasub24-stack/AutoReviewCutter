// Cửa sổ ẩn dựng video «Mẹo vặt»: bàn thợ 3D, tấm gỗ, dụng cụ, bàn tay; mỗi khung là hàm thuần của thời gian.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { createWoods, benchTop, blockGeometry, rng } from './wood.js';
import * as Tools from './tools.js';
import { loadHands } from './hands.js';
import { drawOverlay } from './overlay.js';

const P = window.TipsPlan;
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const UP = V(0, 1, 0);
const sat = k => Math.max(0, Math.min(1, k));
const ease = k => { const x = sat(k); return x * x * (3 - 2 * x); };
const lerp = (a, b, k) => a + (b - a) * k;
const dirOf = (...parts) => { const v = V(); for (const [d, k] of parts) v.addScaledVector(d, k); return v.normalize(); };
const bytes = b64 => { const s = atob(b64), out = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i); return out.buffer; };
const image = src => new Promise((resolve, reject) => { const i = new Image(); i.onload = () => resolve(i); i.onerror = () => reject(Error('Không đọc được ảnh.')); i.src = src; });

let cfg, tl, script, out, octx, renderer, scene, camera, key, fill, woods, hands, states, stage, current = '', keys = [], roomBench = null;
const compassCache = new Map();

// ---------- bối cảnh cố định: bàn thợ, tường gỗ, giá dụng cụ ----------
async function buildRoom() {
  roomBench = new THREE.Group(); scene.add(roomBench);
  const aniso = renderer.capabilities.getMaxAnisotropy();
  const bench = benchTop(aniso);
  bench.map.repeat.set(2.2, 1.5); bench.normalMap.repeat.set(2.2, 1.5);
  for (const map of [bench.map, bench.normalMap]) map.wrapS = map.wrapT = THREE.MirroredRepeatWrapping;
  const top = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 2.3), bench);
  top.rotation.x = -Math.PI / 2; top.position.set(0, 0, 0.55); top.receiveShadow = true;
  roomBench.add(top);
  const edge = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.09, 0.07), new THREE.MeshStandardMaterial({ color: 0x6d4527, roughness: 0.7 }));
  edge.position.set(0, -0.045, -0.635); roomBench.add(edge);

  let wallMaterial = new THREE.MeshStandardMaterial({ color: 0x8a6a50, roughness: 0.85 });
  if (cfg.assets.wall) {
    const img = await image('data:image/jpeg;base64,' + cfg.assets.wall);
    const map = new THREE.Texture(img); map.wrapS = map.wrapT = THREE.RepeatWrapping; map.repeat.set(2.4, 1.1); map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = aniso; map.needsUpdate = true;
    wallMaterial = new THREE.MeshStandardMaterial({ map, color: 0xd9c6b2, roughness: 0.85 });
    if (cfg.assets.wallNormal) {
      const n = new THREE.Texture(await image('data:image/jpeg;base64,' + cfg.assets.wallNormal)); n.wrapS = n.wrapT = THREE.RepeatWrapping; n.repeat.copy(map.repeat); n.needsUpdate = true;
      wallMaterial.normalMap = n;
    }
  }
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 1.5), wallMaterial);
  wall.position.set(0, 0.62, -0.78); wall.receiveShadow = true; roomBench.add(wall);

  const shelfMat = new THREE.MeshStandardMaterial({ color: 0x7a5030, roughness: 0.62 });
  for (const [x, y, w] of [[-0.72, 0.2, 0.62], [0.7, 0.26, 0.66]]) {
    const shelf = new THREE.Mesh(new THREE.BoxGeometry(w, 0.028, 0.14), shelfMat);
    shelf.position.set(x, y, -0.71); shelf.castShadow = shelf.receiveShadow = true; roomBench.add(shelf);
  }
  const jarMat = c => new THREE.MeshStandardMaterial({ color: c, roughness: 0.32, metalness: 0.15 });
  [[-0.95, 0x4f6d7a, 0.11], [-0.84, 0xa5563b, 0.085], [-0.74, 0xd9c9a3, 0.13], [0.86, 0x5d7052, 0.1], [0.96, 0xb98b4b, 0.075]].forEach(([x, c, h]) => {
    const jar = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.04, h, 28), jarMat(c));
    const y = x < 0 ? 0.214 : 0.274;
    jar.position.set(x, y + h / 2, -0.71); jar.castShadow = true; roomBench.add(jar);
  });
  const hang = (obj, x, y, rz) => { const g = new THREE.Group(); obj.rotation.z = rz; g.add(obj); g.position.set(x, y, -0.755); roomBench.add(g); };
  hang(Tools.backSaw(), -0.44, 0.42, -0.12);
  hang(Tools.hammer(), -0.1, 0.4, -Math.PI / 2);
  for (let i = 0; i < 4; i++) hang(Tools.chisel(0.01 + i * 0.005), 0.08 + i * 0.075, 0.2, 0);
  hang(Tools.setSquare(0.2), 0.42, 0.34, 0);
  const rail = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.022, 0.026), shelfMat); rail.position.set(0.19, 0.31, -0.74); rail.castShadow = true; roomBench.add(rail);
}

// ---------- tấm gỗ ----------
function pieceView(piece, seed) {
  const root = new THREE.Group(), roll = new THREE.Group(), inner = new THREE.Group(), body = new THREE.Group(), items = new THREE.Group();
  root.add(roll); roll.add(inner); inner.add(body, items);
  const px = Math.min(4, 2048 / Math.max(piece.L, piece.W));
  const canvas = document.createElement('canvas'); canvas.width = Math.round(piece.L * px); canvas.height = Math.round(piece.W * px);
  const tex = new THREE.CanvasTexture(canvas); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const decalMat = new THREE.MeshStandardMaterial({ map: tex, transparent: true, depthWrite: false, roughness: 0.55, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  const wood = woods(piece.wood), face = wood.face.clone();
  const mats = [face, wood.end];

  const blockMeshes = (blocks, into) => {
    for (const block of blocks) {
      if (block.axis) { into.add(flipped(block, blocks)); continue; }
      const mesh = new THREE.Mesh(blockGeometry(piece, block, blocks, P.inside, seed), mats);
      mesh.castShadow = mesh.receiveShadow = true;
      const shape = block.poly.map(q => new THREE.Vector2(q[0], q[1]));
      const tris = THREE.ShapeUtils.triangulateShape(shape, []);
      // tấm đã lật: mặt đang ngửa là đáy, hình vẽ lật theo để đúng chiều người xem
      const pos = [], uv = [], index = [], down = piece.flipped;
      for (const q of block.poly) { pos.push((q[0] - piece.L / 2) / 1000, down ? -0.00025 : block.top / 1000 + 0.00025, -(q[1] - piece.W / 2) / 1000); uv.push(q[0] / piece.L, down ? 1 - q[1] / piece.W : q[1] / piece.W); }
      for (const [a, b, c] of tris) {
        const A = block.poly[a], B = block.poly[b], C = block.poly[c];
        const ccw = (B[0] - A[0]) * (C[1] - A[1]) - (B[1] - A[1]) * (C[0] - A[0]) > 0;
        index.push(a, ccw !== down ? b : c, ccw !== down ? c : b);
      }
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); geo.setIndex(index); geo.computeVertexNormals();
      const skin = new THREE.Mesh(geo, decalMat); skin.receiveShadow = true;
      into.add(mesh, skin);
    }
  };
  const drop = group => { for (const child of [...group.children]) { group.remove(child); child.traverse(o => o.geometry && o.geometry.dispose()); } };
  const local = (u, v, h) => V((u - piece.L / 2) / 1000, h / 1000, -(v - piece.W / 2) / 1000);
  // nửa đã lật thành góc vuông: dựng từ hình trước khi lật rồi quay 180° quanh đường cắt
  const flipped = (block, blocks) => {
    const source = { poly: block.src, top: block.top }, others = blocks.filter(b => b.axis && b !== block).map(b => ({ poly: b.src, top: b.top }));
    const mesh = new THREE.Mesh(blockGeometry(piece, source, [source, ...others], P.inside, seed), mats);
    mesh.castShadow = mesh.receiveShadow = true;
    const [p, q] = block.axis, from = local(p[0], p[1], piece.t / 2), axis = local(q[0], q[1], piece.t / 2).sub(from).normalize();
    mesh.geometry.translate(-from.x, -from.y, -from.z);
    mesh.geometry.applyQuaternion(new THREE.Quaternion().setFromAxisAngle(axis, Math.PI));
    mesh.geometry.translate(from.x, from.y, from.z);
    return mesh;
  };

  const view = {
    piece, root, roll, inner, items, face, local, offGroups: [],
    pose(p) {
      root.position.set(p.cx / 1000, p.y / 1000, p.cz / 1000); root.rotation.y = p.angle;
      roll.position.y = p.t / 2000; roll.rotation.x = p.roll; inner.position.y = -p.t / 2000;
    },
    blocks(list) { drop(body); blockMeshes(list, body); },
    part(list) { const g = new THREE.Group(); blockMeshes(list, g); inner.add(g); return g; },
    bend(spec, k = 1) {   // uốn tấm đã cưa rãnh: dời từng đỉnh của khối gỗ và lớp hình vẽ
      body.traverse(o => {
        const g = o.geometry; if (!g) return;
        const pos = g.attributes.position, base = g.userData.base || (g.userData.base = pos.array.slice());
        for (let i = 0; i < pos.count; i++) {
          const [u, h] = P.bent(spec, base[i * 3] * 1000 + piece.L / 2, base[i * 3 + 1] * 1000, k);
          pos.setXY(i, (u - piece.L / 2) / 1000, h / 1000);
        }
        pos.needsUpdate = true; g.computeVertexNormals(); g.computeBoundingSphere();
      });
    },
    off(list) {
      for (const g of view.offGroups) { inner.remove(g); drop(g); }
      view.offGroups = list.map(part => {
        const centre = V(); let n = 0;
        for (const b of part.blocks) for (const q of b.poly) { centre.add(local(q[0], q[1], 0)); n++; }
        centre.multiplyScalar(1 / Math.max(1, n));
        const pivot = new THREE.Group(), shift = new THREE.Group();
        shift.position.copy(centre).negate(); pivot.position.copy(centre); pivot.add(shift);
        blockMeshes(part.blocks, shift);
        pivot.userData = { centre, part };
        inner.add(pivot);
        return pivot;
      });
      view.slide(1);
    },
    slide(k) {   // phần cắt bỏ trượt ra khỏi tấm gỗ
      for (const g of view.offGroups) {
        const { centre, part } = g.userData;
        g.position.set(centre.x + part.du / 1000 * k, centre.y + Math.sin(sat(k) * Math.PI) * 0.012, centre.z - part.dv / 1000 * k);
        g.rotation.y = part.turn * k;
      }
    },
    decals(list, kerf) {
      const ctx = canvas.getContext('2d'), X = u => u * px, Y = v => (piece.W - v) * px;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const stroke = (a, b, k, width, color) => {
        if (k <= 0) return;
        ctx.strokeStyle = color; ctx.lineWidth = width * px; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.moveTo(X(a[0]), Y(a[1])); ctx.lineTo(X(lerp(a[0], b[0], k)), Y(lerp(a[1], b[1], k))); ctx.stroke();
      };
      const lead = 'rgba(34,32,38,.93)';
      for (const d of list) {
        const k = d.p == null ? 1 : d.p;
        if (k <= 0) continue;
        ctx.globalAlpha = d.alpha == null ? 1 : sat(d.alpha);
        if (d.k === 'crack') {
          const n = 16, pts = Array.from({ length: n + 1 }, (_, i) => { const f = i / n; return [lerp(d.u, d.end, f), d.v + (i ? Math.sin(i * 12.9898) * 4.5 + Math.sin(i * 4.1) * 2.5 : 0)]; });
          const upto = Math.max(1, Math.round(n * k));
          for (let i = 0; i < upto; i++) { const w = 3.4 * (1 - i / (n + 2)); stroke([pts[i][0], pts[i][1] - 1.6], [pts[i + 1][0], pts[i + 1][1] - 1.6], 1, w * 0.6, 'rgba(255,230,190,.85)'); stroke(pts[i], pts[i + 1], 1, w, 'rgba(38,16,4,.96)'); }
        } else if (d.k === 'tape') {
          ctx.lineCap = 'butt';
          for (const [width, color] of [[26, 'rgba(36,112,190,.95)'], [17, 'rgba(58,136,212,.95)']]) {
            ctx.strokeStyle = color; ctx.lineWidth = width * px; ctx.beginPath(); ctx.moveTo(X(d.a[0]), Y(d.a[1])); ctx.lineTo(X(lerp(d.a[0], d.b[0], k)), Y(lerp(d.a[1], d.b[1], k))); ctx.stroke();
          }
        } else if (d.k === 'salt') {
          const [u1, v1, u2, v2] = d.area, frac = x => x - Math.floor(x);
          for (let i = 0; i < 160 * k; i++) {
            const u = u1 + (u2 - u1) * frac(i * 0.618034), v = v1 + (v2 - v1) * frac(i * 0.381966 + i * i * 0.0137), r = (0.7 + frac(i * 0.27)) * px;
            ctx.fillStyle = i % 3 ? 'rgba(255,255,255,.97)' : 'rgba(214,226,235,.95)'; ctx.fillRect(X(u), Y(v), r * 1.5, r * 1.5);
          }
        } else if (d.k === 'plug') {
          for (const [du, dv] of [[-1.7, -1], [1.7, -0.6], [0, 1.8]]) { ctx.beginPath(); ctx.arc(X(d.u + du), Y(d.v + dv), 2 * px, 0, 7); ctx.fillStyle = '#efdcab'; ctx.fill(); ctx.strokeStyle = 'rgba(90,58,24,.9)'; ctx.lineWidth = 0.7 * px; ctx.stroke(); }
        } else if (d.k === 'text') {   // số viết tay bằng bút chì
          ctx.save(); ctx.translate(X(d.u), Y(d.v)); ctx.globalAlpha = sat(k * 1.6);
          ctx.font = `700 ${26 * px}px TipsFont, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillStyle = lead; ctx.fillText(d.text, 0, 0); ctx.restore();
        } else if (d.k === 'oval') { ctx.strokeStyle = lead; ctx.lineWidth = 1.5 * px; ctx.beginPath(); ctx.ellipse(X(d.u), Y(d.v), d.a * px, d.b * px, 0, 0, -Math.PI * 2 * k, true); ctx.stroke(); }
        else if (d.k === 'inlay') { stroke(d.a, d.b, 1, 3.2, 'rgba(60,30,10,.5)'); stroke(d.a, d.b, 1, 2.2, 'rgba(240,206,120,.98)'); }
        else if (d.k === 'mark') { stroke([d.u - 9, d.v - 13], [d.u, d.v], sat(k * 2), 2.3, lead); stroke([d.u, d.v], [d.u + 9, d.v - 13], sat(k * 2 - 1), 2.3, lead); }   // dấu chân chim (chữ V nhọn chỉ đúng điểm), không lẫn với dấu X phần bỏ
        else if (d.k === 'line') stroke(d.a, d.b, k, 1.4, lead);
        else if (d.k === 'measure') {
          stroke(d.a, d.b, k, 0.9, lead);
          const len = Math.hypot(d.b[0] - d.a[0], d.b[1] - d.a[1]) || 1, n = [-(d.b[1] - d.a[1]) / len * 8, (d.b[0] - d.a[0]) / len * 8];
          stroke([d.a[0] - n[0], d.a[1] - n[1]], [d.a[0] + n[0], d.a[1] + n[1]], sat(k * 6), 1.3, lead);
          if (k >= 0.99) stroke([d.b[0] - n[0], d.b[1] - n[1]], [d.b[0] + n[0], d.b[1] + n[1]], 1, 1.3, lead);
          if (k >= 0.99) {   // mũi tên kích thước ở hai đầu
            const t = [(d.b[0] - d.a[0]) / len * 9, (d.b[1] - d.a[1]) / len * 9], h = [n[0] * 0.55, n[1] * 0.55];
            for (const [p, s] of [[d.a, 1], [d.b, -1]]) { stroke(p, [p[0] + t[0] * s + h[0], p[1] + t[1] * s + h[1]], 1, 1.3, lead); stroke(p, [p[0] + t[0] * s - h[0], p[1] + t[1] * s - h[1]], 1, 1.3, lead); }
          }
        } else if (d.k === 'x') {
          const [u1, v1, u2, v2] = d.area, iu = (u2 - u1) * 0.12, iv = (v2 - v1) * 0.12;
          stroke([u1 + iu, v1 + iv], [u2 - iu, v2 - iv], sat(k / 0.45), 2.8, lead);
          stroke([u1 + iu, v2 - iv], [u2 - iu, v1 + iv], sat((k - 0.55) / 0.45), 2.8, lead);
        } else if (d.k === 'circle') {
          ctx.strokeStyle = lead; ctx.lineWidth = 1.4 * px; ctx.beginPath(); ctx.arc(X(d.u), Y(d.v), d.r * px, 0, -Math.PI * 2 * k, true); ctx.stroke();
        } else if (d.k === 'hole') {
          const r = d.d / 2 * px * Math.min(1, 0.45 + k);
          const g = ctx.createRadialGradient(X(d.u), Y(d.v), 0, X(d.u), Y(d.v), r * 1.35);
          if (piece.wood === 'tile') { g.addColorStop(0, 'rgba(24,22,22,.98)'); g.addColorStop(0.7, 'rgba(46,40,38,.98)'); g.addColorStop(0.73, 'rgba(168,86,52,1)'); g.addColorStop(0.83, 'rgba(168,86,52,.95)'); g.addColorStop(0.86, 'rgba(168,86,52,0)'); g.addColorStop(1, 'rgba(168,86,52,0)'); }
          else { g.addColorStop(0, 'rgba(16,8,3,.98)'); g.addColorStop(0.68, 'rgba(40,22,10,.95)'); g.addColorStop(0.82, 'rgba(120,78,44,.8)'); g.addColorStop(1, 'rgba(120,78,44,0)'); }
          ctx.fillStyle = g; ctx.beginPath(); ctx.arc(X(d.u), Y(d.v), r * 1.35, 0, 7); ctx.fill();
        } else if (d.k === 'glue') {
          const path = zigzag(d.area, 40);
          for (const [width, color, dy] of [[9, 'rgba(226,214,180,.55)', 0], [5.4, 'rgba(250,244,224,.96)', 0], [1.6, 'rgba(255,255,255,.95)', 1.2]]) {
            ctx.strokeStyle = color; ctx.lineWidth = width * px; ctx.lineCap = ctx.lineJoin = 'round'; ctx.beginPath();
            const n = Math.max(1, Math.round(path.length * k));
            for (let i = 0; i < n; i++) { const q = path[i]; i ? ctx.lineTo(X(q[0]), Y(q[1] + dy)) : ctx.moveTo(X(q[0]), Y(q[1] + dy)); }
            ctx.stroke();
          }
        } else if (d.k === 'kerf') {
          stroke(d.a, d.b, 1, 1 + 1.8 * k, 'rgba(58,30,12,' + (0.55 + 0.4 * k) + ')');
        }
      }
      ctx.globalAlpha = 1;
      tex.needsUpdate = true;
    },
    dispose() { drop(body); for (const g of view.offGroups) drop(g); drop(items); tex.dispose(); decalMat.dispose(); face.dispose(); }
  };
  return view;
}

function zigzag(area, count) {
  const [u1, v1, u2, v2] = area, w = u2 - u1, h = v2 - v1, along = w >= h, long = along ? w : h, short = along ? h : w;
  const waves = Math.max(2, Math.min(7, Math.round(long / Math.max(18, short * 0.55)))), pts = [];
  const n = waves * count / 2;
  for (let i = 0; i <= n; i++) {
    const k = i / n, a = 0.06 + 0.88 * k, b = 0.5 + 0.34 * Math.asin(Math.sin(k * waves * Math.PI)) / (Math.PI / 2);
    pts.push(along ? [u1 + w * a, v1 + h * b] : [u1 + w * b, v1 + h * a]);
  }
  return pts;
}

// Đinh, vít, cảo, ghim, dây đã nằm trên tấm gỗ từ các bước trước.
// Đinh được giữ bằng kẹp quần áo: trả nhóm gồm đinh và kẹp (kẹp quay theo hướng heading).
function pegged(view, d, heading) {
  const g = new THREE.Group(), top = P.heightAt(view.piece, [d.u, d.v]);
  const nail = Tools.nail(), pin = Tools.clothespin();
  nail.position.copy(view.local(d.u, d.v, top)).y += 0.036;
  pin.position.copy(view.local(d.u, d.v, top)).y += 0.024; pin.rotation.y = heading;
  g.add(nail, pin); g.userData = { nail, pin };
  return g;
}
function fixtures(view, list, skip = () => false) {   // cảo đứng theo bàn (không theo tấm gỗ) nên dựng riêng
  const piece = view.piece;
  for (const d of list) {
    if (skip(d)) continue;
    if (d.k === 'band') { const band = Tools.rubberBand(); band.position.copy(view.local(d.u, d.v, P.heightAt(piece, [d.u, d.v]))).y += 0.0022; view.items.add(band); continue; }
    if (d.k === 'peg') { view.items.add(pegged(view, d, Math.PI)); continue; }
    if (d.k === 'nail' || d.k === 'screw') {
      const obj = d.k === 'nail' ? Tools.nail() : Tools.screw(), lift = d.k === 'nail' ? 0.0017 : 0.0008;
      if (piece.flipped) { obj.position.copy(view.local(d.u, piece.W - d.v, 0)).y -= lift; obj.rotation.x = Math.PI; }
      else obj.position.copy(view.local(d.u, d.v, P.heightAt(piece, [d.u, d.v]))).y += lift;
      view.items.add(obj);
    } else if (d.k === 'string') {
      const h = piece.t + 14, a = view.local(d.a[0], d.a[1], h), b = view.local(d.b[0], d.b[1], h);
      for (const q of [d.a, d.b]) { const pin = Tools.pin(); pin.position.copy(view.local(q[0], q[1], piece.t)); view.items.add(pin); }
      view.items.add(cord(a, b, 1));
    }
  }
}
function cord(a, b, k) {
  const d = b.clone().sub(a), len = Math.max(0.001, d.length() * sat(k));
  const m = new THREE.Mesh(new THREE.CylinderGeometry(0.0009, 0.0009, len, 8), Tools.MAT.string);
  d.normalize(); m.position.copy(a).addScaledVector(d, len / 2); m.quaternion.setFromUnitVectors(UP, d); m.castShadow = true;
  return m;
}

// Tại điểm (X, Z) của bàn (mm): mặt trên cao nhất của chồng gỗ và mép xa nhất (Z nhỏ nhất) của các tấm đi qua đó.
function stackAt(state, X, Z) {
  let top = 0, back = Z;
  for (const p of state.pieces) {
    const c = Math.cos(p.angle), s = Math.sin(p.angle), dx = X - p.cx, dz = Z - p.cz;
    const u = dx * c - dz * s + p.L / 2, v = p.W / 2 - (dx * s + dz * c);
    let hit = false;
    for (const b of p.blocks) if (P.inside(b.poly, [u, v])) { top = Math.max(top, p.y + b.top); hit = true; }
    if (hit) for (const [cu, cv] of [[0, 0], [p.L, 0], [0, p.W], [p.L, p.W]]) back = Math.min(back, P.world(p, cu, cv, 0)[2]);
  }
  return { top, back };
}
function clampAt(state, piece, u, v) {
  const w = P.world(piece, u, v, 0), at = stackAt(state, w[0], w[2]);
  const obj = Tools.clampTool((w[2] - at.back) / 1000 + 0.022);
  obj.position.set(w[0] / 1000, (at.top || piece.y + piece.t) / 1000, w[2] / 1000);
  return obj;
}

// ---------- hạt mùn cưa, phoi ----------
function particles(count, color, size) {
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(size, size * 0.28, size * 0.7), new THREE.MeshStandardMaterial({ color, roughness: 0.9 }), count);
  mesh.castShadow = true; mesh.receiveShadow = true; mesh.frustumCulled = false;
  const rand = rng(4111 + count), seeds = Array.from({ length: count }, () => [rand(), rand(), rand(), rand(), rand()]);
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), s = V(), p = V();
  return {
    mesh,
    // emit(seed) -> { from, vel, floor }; hạt thứ i sinh ở thời điểm birth(i)
    update(t, from, to, emit) {
      for (let i = 0; i < count; i++) {
        const born = lerp(from, to, i / count), age = t - born, r = seeds[i];
        if (age < 0) { m.makeScale(0, 0, 0); mesh.setMatrixAt(i, m); continue; }
        const o = emit(r), g = 3.2, v = o.vel;
        const land = (v.y + Math.sqrt(Math.max(0, v.y * v.y + 2 * g * Math.max(0, o.from.y - o.floor)))) / g;
        const a = Math.min(age, land);
        p.set(o.from.x + v.x * a, Math.max(o.floor, o.from.y + v.y * a - g * a * a / 2), o.from.z + v.z * a);
        e.set(age < land ? r[0] * 9 + age * 14 : 0, r[1] * 6.3, age < land ? r[2] * 9 + age * 9 : 0);
        q.setFromEuler(e); s.setScalar(0.45 + r[3] * 0.9);
        m.compose(p, q, s); mesh.setMatrixAt(i, m);
      }
      mesh.instanceMatrix.needsUpdate = true;
    }
  };
}

// ---------- hướng nhìn ----------
const vertical = () => tl.H > tl.W;
function axes(azim) {
  const f = V(Math.sin(azim), 0, Math.cos(azim)), r = V(Math.cos(azim), 0, -Math.sin(azim));
  return { f, r, armR: dirOf([r, 0.8], [f, 0.7], [UP, 0.42]), armL: dirOf([r, -0.85], [f, 0.65], [UP, 0.4]) };
}
const W3 = (piece, u, v, h) => { const p = P.world(piece, u, v, h); return V(p[0] / 1000, p[1] / 1000, p[2] / 1000); };

// ---------- máy quay ----------
function frameFor(points, { elev, azim, pad = 0.11, min, max }) {
  const lo = V(Infinity, Infinity, Infinity), hi = V(-Infinity, -Infinity, -Infinity);
  for (const p of points) { lo.min(p); hi.max(p); }
  const target = lo.clone().add(hi).multiplyScalar(0.5);
  const { f, r } = axes(azim), size = hi.clone().sub(lo);
  const across = Math.abs(size.x * r.x) + Math.abs(size.z * r.z), deep = Math.abs(size.x * f.x) + Math.abs(size.z * f.z);
  const aspect = tl.W / tl.H;
  const hw = Math.max(min, Math.min(max, Math.max(across / 2 + pad, ((deep * Math.sin(elev) + size.y * Math.cos(elev)) / 2 + pad) * aspect)));
  return { target, dist: hw / (Math.tan(15 * Math.PI / 180) * aspect), elev, azim };
}

function cameraKeys() {
  const rad = Math.PI / 180, v = vertical(), list = [];
  const base = v ? 58 * rad : -9 * rad;
  const lim = v ? { min: 0.165, max: 0.33, pad: 0.075 } : { min: 0.27, max: 0.52, pad: 0.12 };
  for (const seg of tl.segments) {
    const tip = script.tips[seg.tip], st = states[seg.tip];
    const all = state => state.pieces.flatMap(p => P.outline(p).map(q => V(q[0] / 1000, q[1] / 1000, q[2] / 1000)));
    let k;
    const flatSet = tip.set && ['wall', 'mat', 'floor'].includes(tip.set.kind);
    if (flatSet && seg.kind !== 'intro' && seg.kind !== 'outro') {   // nhìn gần như thẳng xuống như clip mẫu
      const wall = tip.set.kind === 'wall', top = (wall ? 72 : tip.set.kind === 'floor' ? 68 : 66) * rad, ang = v ? 0 : 0;
      let pts = all(seg.kind === 'step' ? st[seg.step] : seg.kind === 'card' ? st[0] : st[st.length - 1]);
      if (seg.kind === 'step') {
        const step = tip.steps[seg.step], focus = P.focusPoints(st[seg.step], step).map(p => V(p[0] / 1000, p[1] / 1000, p[2] / 1000));
        pts = ['arrange', 'check', 'measure'].includes(step.do) ? pts.concat(all(st[seg.step + 1])) : focus;
        const near = false;
        const close = wall && ['mark', 'line', 'write', 'measure', 'split', 'nail'].includes(step.do);
        if (close) { const c = focus.reduce((m, p) => m.add(p), V()).multiplyScalar(1 / focus.length); pts = focus.concat([c.clone().add(V(-0.17, 0, -0.08)), c.clone().add(V(0.17, 0, 0.08))]); }
        else if (!['arrange', 'check', 'measure'].includes(step.do)) pts = pts.concat(P.outline(P.pieceOf(st[seg.step], step.on)).map(p => V(p[0] / 1000, p[1] / 1000, p[2] / 1000)));
        if (close) k = frameFor(pts, { ...lim, elev: top - (step.do === 'split' || step.do === 'nail' ? 14 : 4) * rad, azim: ang + (seg.step % 2 ? 2 : -2) * rad, min: 0.2, max: 0.36 });
        else k = frameFor(pts, { ...lim, elev: step.do === 'split' || step.do === 'nail' || step.do === 'drill' ? top - 16 * rad : top, azim: ang + (seg.step % 2 ? 2 : -2) * rad, min: near ? lim.min * 0.9 : lim.min, max: lim.max * (near ? 0.85 : 1.25) });
      } else k = frameFor(pts, { ...lim, elev: top - (seg.kind === 'why' ? 14 : 0) * rad, azim: ang + (seg.kind === 'why' ? 8 : 0) * rad, pad: 0.08, max: lim.max * 1.35 });
      if (tip.set.kind === 'floor' && seg.kind === 'step' && ['arrange', 'check'].includes(tip.steps[seg.step].do)) {   // thấy cả chân tường khi gạch vào chỗ
        const z = tip.set.wallZ / 1000; k = frameFor(pts.concat([V(-0.25, 0.3, z - 0.02), V(0.25, 0.3, z - 0.02)]), { ...lim, elev: top, azim: ang, max: lim.max * 1.35 });
      }
      list.push(k); continue;
    }
    if (seg.kind === 'step') {
      const before = st[seg.step], step = tip.steps[seg.step];
      const pts = P.focusPoints(before, step).map(p => V(p[0] / 1000, p[1] / 1000, p[2] / 1000));
      const swing = (seg.step % 2 ? 7 : -3) * rad;
      if (step.do === 'check') k = frameFor(all(st[seg.step + 1]), { ...lim, elev: 40 * rad, azim: base + swing + 6 * rad, max: lim.max * 1.1 });
      else {
        let azim = base + swing, elev = 50 * rad;
        if (step.do === 'saw') {
          // nhìn chếch vào má lưỡi cưa, không nhìn dọc sống cưa; khung chừa chỗ cho tay cầm
          const piece = P.pieceOf(before, step.on), line = sawLine(piece, P.sawParts(piece, step));
          azim = Math.atan2(line.d.x, line.d.z) - (v ? 66 : 46) * rad; elev = 40 * rad;
          pts.push(line.near.clone().addScaledVector(line.d, v ? 0.07 : 0.13).setY(line.near.y + 0.07));
        }
        if (step.do === 'drill' || step.do === 'screw') { elev = 36 * rad; pts.push(pts[0].clone().setY(pts[0].y + 0.19)); }
        if (step.do === 'nail' || step.do === 'chisel' || step.do === 'blunt') { elev = 36 * rad; pts.push(pts[0].clone().setY(pts[0].y + 0.15)); }
        if (step.do === 'toothpick' || step.do === 'unscrew' || step.do === 'rubberband' || step.do === 'peg' || step.do === 'salt') { elev = 38 * rad; pts.push(pts[0].clone().setY(pts[0].y + 0.11)); }
        if (step.do === 'bend') elev = 26 * rad;
        if (step.do === 'corner' || step.do === 'kerf') elev = 52 * rad;
        k = frameFor(pts, { ...lim, elev, azim });
      }
    } else if (seg.kind === 'card') {
      const pts = all(st[0]); pts.push(V(pts[0].x, 0, pts[0].z + 0.26));
      k = frameFor(pts, { elev: 47 * rad, azim: base + 4 * rad, pad: 0.1, min: v ? 0.22 : 0.4, max: v ? 0.36 : 0.62 });
    } else if (seg.kind === 'why') {
      k = frameFor(all(st[st.length - 1]), { elev: 33 * rad, azim: base + 16 * rad, pad: 0.1, min: v ? 0.2 : 0.3, max: v ? 0.34 : 0.56 });
    } else {
      const pts = all(seg.kind === 'intro' ? st[0] : st[st.length - 1]);
      k = frameFor(pts, { elev: (v ? 38 : 31) * rad, azim: v ? base : 6 * rad, pad: 0.24, min: v ? 0.3 : 0.56, max: v ? 0.42 : 0.66 });
      k.target.y += v ? 0.03 : 0.09;
    }
    list.push(k);
  }
  return list;
}

function aim(index, t) {
  const seg = tl.segments[index], next = keys[index], prev = index ? keys[index - 1] : { ...next, dist: next.dist * 1.3, azim: next.azim + 0.18 };
  const same = index && tl.segments[index - 1].tip === seg.tip;
  const k = ease((t - seg.start) / (same ? 1.15 : 0.7)), local = sat((t - seg.start) / seg.dur);
  const from = same || !index ? prev : { ...next, dist: next.dist * 1.18 };
  const target = from.target.clone().lerp(next.target, k);
  const drift = seg.kind === 'step' && seg.op !== 'check' ? 0.035 : seg.kind === 'why' || seg.kind === 'outro' ? 0.16 : 0.09;
  const dist = lerp(from.dist, next.dist, k) * (1.02 - drift * ease(local));
  const elev = lerp(from.elev, next.elev, k), azim = lerp(from.azim, next.azim, k) + (local - 0.5) * (seg.kind === 'step' && seg.op !== 'check' ? 0.05 : seg.kind === 'why' || seg.kind === 'outro' ? 0.75 : 0.2);   // phần giải thích và kết: máy quay vòng chậm quanh thành phẩm
  camera.position.set(target.x + dist * Math.cos(elev) * Math.sin(azim), target.y + dist * Math.sin(elev), target.z + dist * Math.cos(elev) * Math.cos(azim));
  camera.lookAt(target);
  camera.updateMatrixWorld();
  key.position.copy(target).add(V(-0.7, 1.35, 0.55)); key.target.position.copy(target);
  return axes(next.azim);
}

// Đường cưa trong không gian: đầu xa, đầu gần người xem (phía tay cầm cưa) và hướng từ xa tới gần.
function sawLine(piece, cut) {
  let far = W3(piece, cut.p[0], cut.p[1], piece.t), near = W3(piece, cut.q[0], cut.q[1], piece.t), fa = cut.p, na = cut.q;
  const score = p => p.z + p.x * 0.6;
  if (score(far) > score(near)) { [far, near] = [near, far]; [fa, na] = [na, fa]; }
  const d = near.clone().sub(far); d.y = 0;
  const width = d.length(); d.normalize();
  return { far, near, fa, na, d, width };
}

// ---------- một đoạn: dựng cảnh một lần, cập nhật theo thời gian ----------
// Bối cảnh riêng của mẹo dựng theo bộ cảnh: mặt tường trắng có sàn gỗ (nẹp, hộp ống) hoặc tấm thảm cắt xanh trên bàn.
const setCache = new Map();
function setProps(set) {
  const kind = set && set.kind || 'bench';
  roomBench.visible = kind !== 'wall' && kind !== 'floor';
  scene.background.set(kind === 'wall' || kind === 'floor' ? 0xd9d4cc : 0x2a1d14);
  const g = new THREE.Group();
  if (kind === 'floor') {   // sàn đang lát: nền vữa xám, các hàng gạch đã lát, tường phía trên màn hình, có thể có ống nước
    const key = JSON.stringify(set);
    if (!setCache.has(key)) {
      const S = set.tile || 300, gap = 3, Zw = set.wallZ, rowZ = set.rowZ, X0 = -900, Z0 = Zw, w = 1800, h = 1300, px = 1;
      const c = document.createElement('canvas'); c.width = w * px; c.height = h * px; const x = c.getContext('2d');
      x.fillStyle = '#a7a298'; x.fillRect(0, 0, w, h);
      for (let i = 0; i < 30000; i++) { x.fillStyle = `rgba(${Math.random() < 0.5 ? '60,58,54' : '200,196,188'},${Math.random() * 0.25})`; x.fillRect(Math.random() * w, Math.random() * h, 2, 2); }
      const tile = (tx, tz) => {
        const g2 = x.createLinearGradient(tx, tz, tx + S, tz + S); g2.addColorStop(0, '#6d7781'); g2.addColorStop(1, '#5f6973');
        x.fillStyle = '#cfcac0'; x.fillRect(tx - gap / 2, tz - gap / 2, S + gap, S + gap);
        x.fillStyle = g2; x.fillRect(tx, tz, S, S);
        x.fillStyle = 'rgba(255,255,255,.12)'; x.fillRect(tx + 6, tz + 6, S * 0.5, 3); for (let i = 0; i < 900; i++) { x.fillStyle = `rgba(${Math.random() < 0.5 ? '40,46,54' : '190,198,206'},${Math.random() * 0.25})`; x.fillRect(tx + Math.random() * S, tz + Math.random() * S, 2, 2); }
      };
      for (let col = -4; col <= 4; col++) {
        const tx = col * (S + gap) - S / 2 - X0;
        for (let tz = rowZ - Z0; tz < h; tz += S + gap) tile(tx, tz);
        if (set.fillRow && col !== 0) tile(tx, rowZ - Z0 - S - gap);
      }
      const map = new THREE.CanvasTexture(c); map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 8;
      setCache.set(key, new THREE.MeshStandardMaterial({ map, roughness: 0.35 }));
    }
    const fz = set.wallZ / 1000;
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(1.8, 1.3), setCache.get(key));
    floor.rotation.x = -Math.PI / 2; floor.position.set(0, -0.0003, fz + 0.65); floor.receiveShadow = true;
    if (!setCache.has('wall')) setProps({ kind: 'wall', floorZ: 0 });
    if (!setCache.has('paint')) setCache.set('paint', new THREE.MeshStandardMaterial({ color: 0xcfc9bf, roughness: 0.9 }));
    const wall = new THREE.Mesh(new THREE.BoxGeometry(1.8, 0.3, 0.12), setCache.get('paint'));
    wall.position.set(0, 0.15, fz - 0.06); wall.castShadow = wall.receiveShadow = true;
    g.add(floor, wall);
    for (const x of set.sides || []) { const sw = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.3, 1.3), setCache.get('paint')); sw.position.set(x / 1000 + (x < 0 ? -0.06 : 0.06), 0.15, fz + 0.65); sw.castShadow = sw.receiveShadow = true; g.add(sw); }
    if (set.pillar) { const pl = new THREE.Mesh(new THREE.BoxGeometry(set.pillar.w / 1000, 0.3, set.pillar.d / 1000 + 0.12), setCache.get('paint')); pl.position.set((set.pillar.x + set.pillar.w / 2) / 1000, 0.15, fz + (set.pillar.d / 1000 - 0.12) / 2); pl.castShadow = pl.receiveShadow = true; g.add(pl); }
    if (set.pipe) { const pp = Tools.pipe(set.pipe.r / 1000, 0.14); pp.position.set(set.pipe.x / 1000, 0, set.pipe.z / 1000); g.add(pp); }
    roomBench.visible = false; scene.background.set(0xd9d4cc);
    return g;
  }
  if (kind === 'wall') {
    if (!setCache.has('wall')) {
      const c = document.createElement('canvas'); c.width = c.height = 1024; const x = c.getContext('2d');
      x.fillStyle = '#ecebe6'; x.fillRect(0, 0, 1024, 1024);
      for (let i = 0; i < 26000; i++) { x.fillStyle = `rgba(${Math.random() < 0.5 ? '255,255,255' : '160,150,140'},${Math.random() * 0.09})`; x.fillRect(Math.random() * 1024, Math.random() * 1024, 2, 2); }
      const map = new THREE.CanvasTexture(c); map.colorSpace = THREE.SRGBColorSpace; map.wrapS = map.wrapT = THREE.RepeatWrapping; map.repeat.set(3, 3);
      setCache.set('wall', new THREE.MeshStandardMaterial({ map, roughness: 0.92 }));
      const fc = document.createElement('canvas'); fc.width = 2048; fc.height = 1024; const fx = fc.getContext('2d');
      fx.fillStyle = '#e9e4da'; fx.fillRect(0, 0, 2048, 1024);
      for (let y = 0; y < 1024; y += 128) { fx.fillStyle = 'rgba(120,110,95,.28)'; fx.fillRect(0, y, 2048, 3); for (let x = (y / 128 % 2) * 300; x < 2048; x += 600) fx.fillRect(x, y, 3, 128); }
      for (let i = 0; i < 20000; i++) { fx.fillStyle = `rgba(${Math.random() < 0.5 ? '150,138,120' : '255,255,255'},${Math.random() * 0.12})`; fx.fillRect(Math.random() * 2048, Math.random() * 1024, 2, 2); }
      const fm = new THREE.CanvasTexture(fc); fm.colorSpace = THREE.SRGBColorSpace; fm.anisotropy = 8;
      setCache.set('floor', new THREE.MeshStandardMaterial({ map: fm, roughness: 0.7 }));
    }
    const fz = (set.floorZ || 0) / 1000;
    const wall = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 2.4), setCache.get('wall'));
    wall.rotation.x = -Math.PI / 2; wall.position.set(0, -0.0004, fz - 1.2); wall.receiveShadow = true;
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 1.2), setCache.get('floor'));
    floor.rotation.x = -Math.PI / 2; floor.position.set(0, -0.0012, fz + 0.6); floor.receiveShadow = true;
    const line = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 0.006), new THREE.MeshBasicMaterial({ color: 0x9c9284, transparent: true, opacity: 0.55 }));
    line.rotation.x = -Math.PI / 2; line.position.set(0, -0.0002, fz + 0.003);
    g.add(wall, floor, line);
    for (const pp of set.pipes || []) {   // ống nước nằm dọc tường, chui vào hộp
      const len = Math.hypot(pp.x2 - pp.x1, pp.z2 - pp.z1) / 1000, m = new THREE.Mesh(new THREE.CylinderGeometry(pp.r / 1000, pp.r / 1000, len, 32), new THREE.MeshStandardMaterial({ color: 0xd9dcdf, roughness: 0.35, metalness: 0.2 }));
      m.rotation.z = Math.PI / 2; m.rotation.y = -Math.atan2(pp.z2 - pp.z1, pp.x2 - pp.x1);
      m.position.set((pp.x1 + pp.x2) / 2000, pp.r / 1000, (pp.z1 + pp.z2) / 2000); m.castShadow = m.receiveShadow = true; g.add(m);
      for (const f of [0.25, 0.7]) { const clip = new THREE.Mesh(new THREE.TorusGeometry(pp.r / 1000 + 0.002, 0.0025, 8, 24, Math.PI), new THREE.MeshStandardMaterial({ color: 0x9aa0a6, roughness: 0.5, metalness: 0.4 })); clip.position.set(lerp(pp.x1, pp.x2, f) / 1000, 0, lerp(pp.z1, pp.z2, f) / 1000); clip.rotation.y = Math.atan2(pp.x2 - pp.x1, pp.z2 - pp.z1); g.add(clip); }
    }
    for (const b of set.blocks || []) {   // khối nổi trên tường (thành cầu thang …)
      const m = new THREE.Mesh(new THREE.BoxGeometry(b.w / 1000, b.h / 1000, b.d / 1000), new THREE.MeshStandardMaterial({ color: b.color || 0xc4ccd3, roughness: 0.75 }));
      m.position.set(b.x / 1000, b.h / 2000, b.z / 1000); m.rotation.y = b.angle || 0; m.castShadow = m.receiveShadow = true; g.add(m);
    }
  }
  if (kind === 'mat') {
    if (!setCache.has('mat')) {
      const c = document.createElement('canvas'); c.width = c.height = 2048; const x = c.getContext('2d');
      x.fillStyle = '#1f7a55'; x.fillRect(0, 0, 2048, 2048);
      for (let i = 0; i <= 80; i++) { const p = i * 2048 / 80; x.strokeStyle = i % 10 ? 'rgba(220,245,230,.28)' : 'rgba(235,250,240,.62)'; x.lineWidth = i % 10 ? 1.4 : 2.6; x.beginPath(); x.moveTo(p, 0); x.lineTo(p, 2048); x.moveTo(0, p); x.lineTo(2048, p); x.stroke(); }
      for (let i = 0; i < 9000; i++) { x.fillStyle = `rgba(0,0,0,${Math.random() * 0.05})`; x.fillRect(Math.random() * 2048, Math.random() * 2048, 3, 3); }
      const map = new THREE.CanvasTexture(c); map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 8;
      setCache.set('mat', new THREE.MeshStandardMaterial({ map, roughness: 0.78 }));
    }
    const mat = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.9), setCache.get('mat'));
    mat.rotation.x = -Math.PI / 2; mat.position.set(0, 0.0004, 0); mat.receiveShadow = true;
    g.add(mat);
  }
  return g;
}

function buildStage(seg) {
  const tip = script.tips[seg.tip], list = states[seg.tip];
  const group = new THREE.Group(); scene.add(group);
  const opening = (seg.kind === 'intro' || seg.kind === 'outro') && tip.genre !== 'tile', flat = tip.set && tip.set.kind !== 'bench';
  group.add(setProps(opening ? null : tip.set));
  const index = seg.kind === 'step' ? seg.step : seg.kind === 'card' || seg.kind === 'intro' ? 0 : list.length - 1;
  const state = list[index], views = new Map();
  state.pieces.forEach((source, i) => {
    if (opening && flat) return;   // mở / kết bài: chỉ bàn thợ và dụng cụ, không bê nẹp, hộp ống lên bàn
    const piece = { ...source }, view = pieceView(piece, seg.tip * 37 + i * 11 + 5);
    const step = seg.kind === 'step' ? tip.steps[seg.step] : null;
    // đồ mà bước này tự diễn (đinh đang kẹp, vít đang gỡ) thì không dựng sẵn
    const mine = d => step && step.on === piece.id && ((step.do === 'nail' && d.k === 'peg') || (step.do === 'unscrew' && (d.k === 'screw' || d.k === 'band')));
    view.pose(piece); view.blocks(piece.blocks); view.off(piece.off); view.decals(piece.decals); fixtures(view, piece.decals, mine); view.bend(piece.bend);
    views.set(piece.id, view); group.add(view.root);
  });
  // cảo còn kẹp ở các bước giữa; bước kiểm tra và cảnh giải thích thì tháo ra để thấy thành phẩm
  if (seg.kind === 'step' && seg.op !== 'check') for (const piece of state.pieces) for (const d of piece.decals) if (d.k === 'clamp') group.add(clampAt(state, piece, d.u, d.v));
  const st = { group, views, state, updates: [], dispose() { for (const v of views.values()) v.dispose(); scene.remove(group); } };

  if (opening) {
    const layout = Tools.spread();
    if (vertical()) layout.rotation.y = Math.PI / 2;
    const front = opening && flat ? 0.06 : Math.max(...state.pieces.map(p => p.W)) / 2000;
    layout.position.set(0, 0, front * 0.3);
    layout.children.forEach(c => { const z = c.position.z; c.position.z = z < 0 ? z - front - 0.02 : z + front + 0.01; });
    group.add(layout);
  }
  if (seg.kind === 'card') {
    const ops = [...new Set(tip.steps.map(s => s.do))];
    const lay = [];
    const flat = (obj, rx, y, ry) => { const w = new THREE.Group(); obj.rotation.x = rx; w.add(obj); w.rotation.y = ry; w.position.y = y; lay.push(w); };
    if (ops.some(o => ['mark', 'line', 'measure', 'xwaste'].includes(o))) flat(Tools.pencil(), Math.PI / 2, 0.005, 1.2);
    if (ops.includes('line')) flat(Tools.setSquare(0.13), 0, 0.001, 0);
    if (ops.includes('measure') && lay.length < 4) flat(Tools.ruler(0.2), 0, 0.001, 0.2);
    const tiled = tip.genre === 'tile';
    if (ops.includes('saw') && !tiled) flat(Tools.backSaw(), -Math.PI / 2, 0.009, 0.15);
    if (tiled && (ops.includes('saw') || ops.includes('split'))) flat(Tools.tileScorer(), Math.PI / 2, 0.008, 0.9);
    if (ops.includes('chisel')) flat(Tools.chisel(), Math.PI / 2, 0.012, -0.8);
    if (ops.includes('nail') || ops.includes('chisel')) flat(Tools.hammer(), Math.PI / 2, 0.014, -0.2);
    if (ops.includes('drill') || ops.includes('screw')) flat(Tools.drill(), -Math.PI / 2, 0.03, 2.3);
    if (ops.includes('glue') || ops.includes('toothpick')) flat(Tools.glueBottle(), 0, 0, 0);
    if (ops.includes('sand')) flat(Tools.sander(), 0, 0, 0.4);
    if (ops.includes('tape')) flat(Tools.tapeRoll(), -Math.PI / 2, 0.012, 0);
    if (ops.includes('toothpick')) flat(Tools.toothpick(), Math.PI / 2, 0.002, 0.5);
    if (ops.includes('rubberband')) flat(Tools.rubberBand(), 0, 0.002, 0);
    if (ops.includes('peg')) flat(Tools.clothespin(), 0, 0.006, 0.6);
    if (ops.includes('soap')) flat(Tools.soapBar(), 0, 0, 0.3);
    if ((ops.includes('kerf') || ops.includes('corner')) && !ops.includes('saw')) flat(Tools.backSaw(), -Math.PI / 2, 0.009, 0.15);
    const first = state.pieces[0], z = first.W / 2000 + 0.13, gap = vertical() ? 0.11 : 0.2;
    lay.slice(0, vertical() ? 4 : 5).forEach((w, i, a) => {
      const holder = new THREE.Group(); holder.add(w);
      const boxed = new THREE.Box3().setFromObject(holder), mid = boxed.getCenter(V());
      w.position.x -= mid.x; w.position.z -= mid.z;
      holder.position.set((i - (a.length - 1) / 2) * gap, 0, z + (i % 2) * 0.03);
      group.add(holder);
    });
  }
  if (seg.kind === 'step') setupStep(st, seg, tip, list);
  return st;
}

function setupStep(st, seg, tip, list) {
  const step = tip.steps[seg.step], before = list[seg.step], after = list[seg.step + 1];
  const [a, b] = P.actWindow(seg), span = b - a;
  const piece = P.pieceOf(before, step.on), view = st.views.get(piece.id);
  const top = q => P.heightAt(piece, q);
  const uv = f => [f[0] * piece.L, f[1] * piece.W];
  const at = (u, v, lift = 0) => W3(piece, u, v, top([u, v]) + lift);
  const hold = (obj) => { st.group.add(obj); return obj; };
  // Tay đưa vào đầu bước, rút ra cuối bước.
  const away = (t, arm) => arm.clone().multiplyScalar(0.34 * (1 - ease((t - seg.start) / 0.8)) + 0.4 * ease((t - b - 0.05) / 0.85));
  const present = t => t > seg.start + 0.02;
  // Tay trái luôn giữ đầu bên trái màn hình (không vắt ngang qua tay phải); thao tác sát đầu đó thì khỏi giữ.
  const rest = (t, ax, u) => {
    const end = k => W3(piece, k * piece.L, piece.W * 0.3, top([k * piece.L, piece.W * 0.3]));
    const hold = end(0.14).dot(ax.r) < end(0.86).dot(ax.r) ? end(0.14) : end(0.86);
    if (W3(piece, u, piece.W * 0.5, piece.t).dot(ax.r) - hold.dot(ax.r) < 0.085) return;
    const fingers = dirOf([ax.r, 0.78], [ax.f, -0.6], [UP, -0.2]);
    hands.press('left', hold.add(away(t, ax.armL)), fingers);
  };
  const busy = t => sat((t - a) / span);
  const update = fn => st.updates.push(fn);
  const addDecal = (extra) => (k, kerf) => view.decals([...piece.decals, { ...extra, p: k }]);
  const pill = (point, text, k, bad) => ({ point, text, k, bad });

  if (step.note) { const np = at(...uv(step.noteAt || [0.5, 0.5])); update(t => st.pills.push(pill(np, step.note, t - (seg.start + 0.5), true))); }
  if (step.prop && step.prop.k === 'square') {   // êke lớn nằm sẵn, góc vuông đặt lên mép (bộ cảnh tìm tâm)
    const C = at(...uv(step.prop.corner)), dA = at(...uv(step.prop.a)).sub(C), dB = at(...uv(step.prop.b)).sub(C);
    const len = Math.max(dA.length(), dB.length() / 0.82) + 0.03;
    const sq = hold(Tools.setSquare(len)); dA.y = 0; dA.normalize();
    sq.rotation.y = Math.atan2(-dA.z, dA.x);
    if (V(Math.sin(sq.rotation.y), 0, Math.cos(sq.rotation.y)).dot(dB) < 0) sq.scale.z = -1;
    const prev = seg.step > 0 && tip.steps[seg.step - 1].prop, next = tip.steps[seg.step + 1] && tip.steps[seg.step + 1].prop;
    update(t => {
      const slide = prev ? 0 : 1 - ease((t - seg.start) / 0.7), gone = next ? 0 : ease((t - b - 0.1) / 0.7);
      sq.position.copy(C).add(V(0, 0.0006, 0)).addScaledVector(V(0.4, 0, 0.3), slide + gone); sq.visible = present(t);
    });
  }
  const op = piece.wood === 'tile' && (step.do === 'saw' || step.do === 'split') ? 'tile-' + step.do : step.do;
  switch (op) {
    case 'tile-saw': case 'tile-split': {   // gạch: rạch một đường bằng dao rạch dọc thước, rồi bẻ
      const isSplit = op === 'tile-split', cut = isSplit ? P.splitParts(piece, step) : P.sawParts(piece, step);
      const { far, near, fa, na, d } = sawLine(piece, cut), len = far.distanceTo(near);
      const tool = hold(Tools.tileScorer()), rule = hold(Tools.ruler(Math.max(0.3, Math.round((len + 0.1) * 100) / 100)));
      const perp = V(-d.z, 0, d.x);
      rule.rotation.y = Math.atan2(-d.z, d.x);
      const home = far.clone().addScaledVector(d, -0.03).addScaledVector(perp, 0.0045);
      let made = null, mv = null, gap = null, keep = null;
      const after2 = P.pieceOf(after, piece.id);
      if (isSplit) {
        made = P.pieceOf(after, step.into); mv = pieceView({ ...made }, seg.tip * 37 + seg.step * 7 + 91);
        mv.pose(made); mv.blocks(made.blocks); mv.decals(made.decals); mv.root.visible = false; st.group.add(mv.root); st.views.set(step.into, mv);
        gap = W3(piece, cut.p[0] + cut.n[0], cut.p[1] + cut.n[1], 0).sub(W3(piece, cut.p[0], cut.p[1], 0)).normalize().multiplyScalar(P.SPLIT_GAP);
        keep = after2.blocks;
      }
      let snapped = false;
      update((t, ax) => {
        const k = busy(t), s = ease((k - 0.08) / 0.56), snap = k >= 0.8;
        if (snap !== snapped) {
          snapped = snap;
          if (isSplit) { view.blocks(snap ? keep : piece.blocks); mv.root.visible = snap; }
          else { const now = snap ? after2 : piece; view.blocks(now.blocks); view.off(now.off); }
        }
        if (snap && !isSplit) { view.decals(after2.decals); view.slide(ease((t - (a + span * 0.82)) / 0.6) * 0.55); }
        else if (!snap) view.decals([...piece.decals, { k: 'kerf', a: fa, b: na, p: s * 0.35 }]);
        if (snap && isSplit) { const g2 = 1 - ease((t - (a + span * 0.8)) / 0.4); mv.pose({ ...made, cx: made.cx - gap.x * g2, cz: made.cz - gap.z * g2 }); }
        const slide = 1 - ease((t - seg.start - 0.1) / 0.7), gone = ease((t - (a + span * 0.7)) / 0.6);
        rule.position.copy(home).addScaledVector(perp, 0.3 * slide + 0.34 * gone); rule.position.y = piece.y / 1000 + piece.t / 1000 + 0.0004; rule.visible = present(t);
        const tipPos = far.clone().lerp(near, s); tipPos.y = piece.y / 1000 + piece.t / 1000 + (s <= 0 || s >= 1 ? 0.014 : 0.0002);
        tipPos.add(away(t, ax.armR)).addScaledVector(UP, 0.12 * gone);
        const pd = dirOf([d, 0.4], [ax.r, 0.55], [UP, 0.75]);
        tool.position.copy(tipPos); tool.quaternion.setFromUnitVectors(UP, pd); tool.visible = present(t) && k < 0.9;
        if (k < 0.9) hands.pencil('right', tipPos, pd, ax.armR);
        const holdAt = far.clone().lerp(near, 0.35).addScaledVector(perp, 0.03); holdAt.y = rule.position.y + 0.004;
        if (k < 0.75) hands.press('left', holdAt.addScaledVector(perp, 0.3 * slide), dirOf([ax.r, 0.75], [ax.f, -0.6], [UP, -0.28]));
      });
      break;
    }
    case 'notch': {   // rạch hai cạnh trong của góc chữ L rồi bẻ miếng góc ra
      const [u1, v1, u2, v2] = [step.area[0] * piece.L, step.area[1] * piece.W, step.area[2] * piece.L, step.area[3] * piece.W];
      const cu = u1 > 1 ? u1 : u2, cv = v1 > 1 ? v1 : v2, eu = u1 > 1 ? u2 : u1, ev = v1 > 1 ? v2 : v1;
      const legs = [[[cu, ev], [cu, cv]], [[eu, cv], [cu, cv]]];
      const tool = hold(Tools.tileScorer()), after2 = P.pieceOf(after, piece.id);
      let done = false;
      update((t, ax) => {
        const k = busy(t), snap = k >= 0.8;
        if (snap !== done) { done = snap; const now = snap ? after2 : piece; view.blocks(now.blocks); view.off(now.off); view.decals(now.decals); }
        if (snap) view.slide(ease((t - (a + span * 0.8)) / 0.6) * 0.7);
        const j = sat((k - 0.06) / 0.6) * 2, leg = legs[Math.min(1, Math.floor(j))], s = ease(j - Math.floor(Math.min(j, 1.999)));
        const q = [lerp(leg[0][0], leg[1][0], s), lerp(leg[0][1], leg[1][1], s)];
        if (!snap) view.decals([...piece.decals, { k: 'kerf', a: legs[0][0], b: legs[0][1], p: sat(j) * 0.35 }, { k: 'kerf', a: legs[1][0], b: legs[1][1], p: sat(j - 1) * 0.35 }]);
        const tipPos = at(q[0], q[1], k > 0.68 ? 14 : 0.2).add(away(t, ax.armR));
        const pd = dirOf([ax.r, 0.35], [ax.f, 0.2], [UP, 0.88]);
        tool.position.copy(tipPos); tool.quaternion.setFromUnitVectors(UP, pd); tool.visible = present(t) && k < 0.9;
        if (k < 0.9) hands.pencil('right', tipPos, pd, ax.armR);
        rest(t, ax, cu);
      });
      break;
    }
    case 'write': {
      const [u, v] = uv(step.at), draw = addDecal({ k: 'text', u, v, text: step.text }), pen = hold(Tools.pencil());
      update((t, ax) => {
        const k = sat((busy(t) - 0.15) / 0.55); draw(k);
        const w = k > 0 && k < 1 ? [Math.sin(k * 19) * 5, Math.cos(k * 13) * 6] : [0, 0];
        const tipPos = at(u + w[0], v + w[1], k > 0 && k < 1 ? 0.3 : 14).add(away(t, ax.armR));
        const d = dirOf([ax.r, 0.5], [ax.f, 0.28], [UP, 0.82]);
        pen.position.copy(tipPos); pen.quaternion.setFromUnitVectors(UP, d); pen.visible = present(t);
        hands.pencil('right', tipPos, d, ax.armR);
      });
      break;
    }
    case 'mark': {
      const [u, v] = uv(step.at), draw = addDecal({ k: 'mark', u, v }), pen = hold(Tools.pencil());
      update((t, ax) => {
        const k = sat((busy(t) - 0.25) / 0.45); draw(k);
        const wig = k < 0.5 ? [-9 + k * 18, -13 + k * 26] : [(k - 0.5) * 18, -(k - 0.5) * 26];
        const tipPos = (k > 0 && k < 1 ? at(u + wig[0], v + wig[1]) : at(u, v, k >= 1 ? 16 : 14)).add(away(t, ax.armR));
        const d = dirOf([ax.r, 0.5], [ax.f, 0.28], [UP, 0.82]);
        pen.position.copy(tipPos); pen.quaternion.setFromUnitVectors(UP, d); pen.visible = present(t);
        hands.pencil('right', tipPos, d, ax.armR); rest(t, ax, u);
      });
      break;
    }
    case 'line': case 'measure': {
      const A = uv(step.from), B = uv(step.to), draw = addDecal({ k: step.do, a: A, b: B, text: step.text });
      const pa = at(...A), pb = at(...B), len = pa.distanceTo(pb);
      const d = pb.clone().sub(pa); d.y = 0; d.normalize();
      // thân thước / êke nằm phía bên kia so với tay cầm bút
      let start = pa.clone(), dir = d.clone();
      const side = V(-dir.z, 0, dir.x);
      const useSquare = step.do === 'line' && len <= 0.2;
      if (side.x > 0.3 || (Math.abs(side.x) <= 0.3 && side.z > 0)) { start = pb.clone(); dir.negate(); }
      const flat = hold(useSquare ? Tools.setSquare(Math.max(0.16, len + 0.05)) : Tools.ruler(Math.max(0.3, Math.round((len + 0.07) * 100) / 100), step.do === 'measure'));
      const perp = V(-dir.z, 0, dir.x);
      const home = start.clone().addScaledVector(dir, -0.025).addScaledVector(perp, 0.0022);
      flat.rotation.y = Math.atan2(-dir.z, dir.x);
      const pen = hold(Tools.pencil());
      const mid = pa.clone().lerp(pb, 0.5);
      update((t, ax) => {
        const q = ease((busy(t) - 0.14) / 0.72); draw(q);
        const slide = 1 - ease((t - seg.start - 0.1) / 0.75), gone = ease((t - b - 0.1) / 0.7);
        flat.position.copy(home).addScaledVector(perp, 0.3 * slide + 0.34 * gone); flat.visible = present(t);
        const tipPos = pa.clone().lerp(pb, q).add(V(0, 0.0004 + (q <= 0 || q >= 1 ? 0.014 : 0), 0)).add(away(t, ax.armR));
        const pd = dirOf([ax.r, 0.55], [ax.f, 0.22], [UP, 0.8]);
        pen.position.copy(tipPos); pen.quaternion.setFromUnitVectors(UP, pd); pen.visible = present(t);
        hands.pencil('right', tipPos, pd, ax.armR);
        const holdAt = start.clone().addScaledVector(dir, len * 0.3).addScaledVector(perp, useSquare ? 0.045 : 0.022);
        holdAt.y += 0.004;
        hands.press('left', holdAt.addScaledVector(perp, 0.3 * slide + 0.34 * gone), dirOf([ax.r, 0.75], [ax.f, -0.6], [UP, -0.28]));
        if (step.do === 'measure' && step.text) st.pills.push(pill(mid, step.text, t - (a + span * 0.8)));
      });
      break;
    }
    case 'xwaste': {
      const area = [step.area[0] * piece.L, step.area[1] * piece.W, step.area[2] * piece.L, step.area[3] * piece.W];
      const [u1, v1, u2, v2] = area, iu = (u2 - u1) * 0.12, iv = (v2 - v1) * 0.12;
      const draw = addDecal({ k: 'x', area }), pen = hold(Tools.pencil());
      update((t, ax) => {
        const k = sat((busy(t) - 0.1) / 0.72); draw(k);
        const first = [[u1 + iu, v1 + iv], [u2 - iu, v2 - iv]], second = [[u1 + iu, v2 - iv], [u2 - iu, v1 + iv]];
        let q, lift = 0;
        const along = (s, j) => [lerp(s[0][0], s[1][0], j), lerp(s[0][1], s[1][1], j)];
        if (k <= 0.45) q = along(first, k / 0.45);
        else if (k < 0.55) { const j = (k - 0.45) / 0.1; q = [lerp(first[1][0], second[0][0], j), lerp(first[1][1], second[0][1], j)]; lift = Math.sin(j * Math.PI) * 16; }
        else q = along(second, (k - 0.55) / 0.45);
        if (k <= 0 || k >= 1) lift = 14;
        const tipPos = at(q[0], q[1], lift + 0.3).add(away(t, ax.armR));
        const pd = dirOf([ax.r, 0.55], [ax.f, 0.25], [UP, 0.8]);
        pen.position.copy(tipPos); pen.quaternion.setFromUnitVectors(UP, pd); pen.visible = present(t);
        hands.pencil('right', tipPos, pd, ax.armR); rest(t, ax, (u1 + u2) / 2);
        st.pills.push(pill(at((u1 + u2) / 2, (v1 + v2) / 2), 'WASTE', t - (a + span * 0.82), true));
      });
      break;
    }
    case 'circle': {
      const [u, v] = uv(step.at), draw = addDecal({ k: 'circle', u, v, r: step.r });
      const id = Math.round(step.r);
      if (!compassCache.has(id)) compassCache.set(id, Tools.compass(step.r / 1000));
      const comp = hold(compassCache.get(id).clone()), knob = compassCache.get(id).userData.knob;
      const centre = at(u, v);
      update((t, ax) => {
        const k = ease((busy(t) - 0.12) / 0.74); draw(k);
        comp.position.copy(centre).add(away(t, ax.armR)); comp.rotation.y = Math.PI * 2 * k; comp.visible = present(t);
        const top3 = knob.clone().applyAxisAngle(UP, comp.rotation.y).add(comp.position);
        hands.pinch('right', top3, dirOf([ax.r, -0.35], [ax.f, -0.4], [UP, -0.85]), dirOf([ax.r, 0.6], [UP, 0.5], [ax.f, 0.3]));
        rest(t, ax, u);
      });
      break;
    }
    case 'saw': {
      const cut = P.sawParts(piece, step);
      const { far, near, fa, na, d, width } = sawLine(piece, cut);
      const centre = far.clone().lerp(near, 0.5);
      const saw = hold(Tools.backSaw()), grip = saw.userData.grip, length = saw.userData.length;
      saw.rotation.y = Math.atan2(-d.z, d.x);
      const dust = particles(420, piece.wood === 'walnut' ? 0x8a6242 : 0xe2bd86, 0.0026); hold(dust.mesh);
      const after2 = P.pieceOf(after, piece.id);
      let split = false;
      const stroke = Math.max(0.03, Math.min(0.075, (length - width) / 2));
      update((t, ax) => {
        const k = sat((busy(t) - 0.04) / 0.8), depth = piece.t / 1000 * Math.min(1, k * 1.04);
        if (k >= 1 !== split) {
          split = k >= 1;
          const now = split ? after2 : piece;
          view.blocks(now.blocks); view.off(now.off);
        }
        if (split) { view.decals(after2.decals); view.slide(ease((t - (a + span * 0.84)) / 0.7)); }
        else view.decals([...piece.decals, { k: 'kerf', a: fa, b: na, p: k }]);
        const moving = t > a + 0.1 && k < 1;
        const s = moving ? Math.sin((t - a) * Math.PI * 2 * 1.25) * stroke : 0;
        const lift = split ? 0.07 * ease((t - (a + span * 0.84)) / 0.4) + piece.t / 1000 : 0;
        const origin = centre.clone().addScaledVector(d, -length / 2 + s);
        origin.y = piece.y / 1000 + piece.t / 1000 - depth + lift;
        saw.position.copy(origin).add(away(t, ax.armR)); saw.visible = present(t);
        const gp = grip.point.clone().applyQuaternion(saw.quaternion).add(saw.position);
        const axis = grip.dir.clone().applyQuaternion(saw.quaternion);
        hands.grip('right', gp, axis, dirOf([d, 1], [UP, 0.1], [ax.r, 0.15]), 0.0155);
        rest(t, ax, (fa[0] + na[0]) / 2);
        dust.update(t, a + 0.15, a + span * 0.84, r => {
          const along = far.clone().lerp(near, r[0] < 0.65 ? 1 : r[1]);
          along.y = piece.y / 1000 + piece.t / 1000 + 0.001;
          return { from: along, vel: dirOf([d, 0.4 + r[2]], [UP, 0.3 + r[3]], [ax.r, (r[4] - 0.5) * 1.5]).multiplyScalar(0.08 + r[1] * 0.16), floor: 0.001 };
        });
      });
      break;
    }
    case 'split': {   // cưa đứt, giữ cả hai phần (bộ cảnh): phần sau thành tấm mới nằm nguyên chỗ
      const cut = P.splitParts(piece, step);
      const { far, near, fa, na, d, width } = sawLine(piece, cut);
      const centre = far.clone().lerp(near, 0.5);
      const saw = hold(Tools.backSaw()), grip = saw.userData.grip, length = saw.userData.length;
      saw.rotation.y = Math.atan2(-d.z, d.x);
      const dust = particles(300, piece.wood === 'walnut' ? 0x8a6242 : 0xe2bd86, 0.0024); hold(dust.mesh);
      const made = P.pieceOf(after, step.into), mv = pieceView({ ...made }, seg.tip * 37 + seg.step * 7 + 91);
      mv.pose(made); mv.blocks(made.blocks); mv.decals(made.decals); mv.root.visible = false; st.group.add(mv.root); st.views.set(step.into, mv);
      const gap = W3(piece, cut.p[0] + cut.n[0], cut.p[1] + cut.n[1], 0).sub(W3(piece, cut.p[0], cut.p[1], 0)).normalize().multiplyScalar(P.SPLIT_GAP);
      const keep = P.pieceOf(after, piece.id).blocks;
      let split = false;
      const stroke = Math.max(0.03, Math.min(0.075, (length - width) / 2));
      update((t, ax) => {
        const k = sat((busy(t) - 0.04) / 0.8), depth = piece.t / 1000 * Math.min(1, k * 1.04);
        if (k >= 1 !== split) { split = k >= 1; view.blocks(split ? keep : piece.blocks); mv.root.visible = split; }
        view.decals(split ? piece.decals : [...piece.decals, { k: 'kerf', a: fa, b: na, p: k }]);
        if (split) { const g = 1 - ease((t - (a + span * 0.82)) / 0.5); mv.pose({ ...made, cx: made.cx - gap.x * g, cz: made.cz - gap.z * g }); }
        const moving = t > a + 0.1 && k < 1;
        const s = moving ? Math.sin((t - a) * Math.PI * 2 * 1.25) * stroke : 0;
        const lift = split ? 0.07 * ease((t - (a + span * 0.84)) / 0.4) + piece.t / 1000 : 0;
        const origin = centre.clone().addScaledVector(d, -length / 2 + s);
        origin.y = piece.y / 1000 + piece.t / 1000 - depth + lift;
        saw.position.copy(origin).add(away(t, ax.armR)); saw.visible = present(t);
        const gp = grip.point.clone().applyQuaternion(saw.quaternion).add(saw.position);
        const axis = grip.dir.clone().applyQuaternion(saw.quaternion);
        hands.grip('right', gp, axis, dirOf([d, 1], [UP, 0.1], [ax.r, 0.15]), 0.0155);
        dust.update(t, a + 0.15, a + span * 0.84, r => {
          const along = far.clone().lerp(near, r[0] < 0.65 ? 1 : r[1]);
          along.y = piece.y / 1000 + piece.t / 1000 + 0.001;
          return { from: along, vel: dirOf([d, 0.4 + r[2]], [UP, 0.3 + r[3]], [ax.r, (r[4] - 0.5) * 1.5]).multiplyScalar(0.06 + r[1] * 0.12), floor: 0.001 };
        });
      });
      break;
    }
    case 'arrange': {   // bộ cảnh: đưa lần lượt từng tấm về chỗ ráp
      const parts = step.moves.map(m => ({ from: P.pieceOf(before, m.piece), to: P.pieceOf(after, m.piece), view: st.views.get(m.piece) }));
      const n = parts.length;
      update((t, ax) => {
        const q = busy(t) * n;
        let hand = null, both = null;
        parts.forEach((p, i) => {
          const k = ease(sat((q - i) / 0.9)), arc = Math.sin(k * Math.PI);
          let da = p.to.angle - p.from.angle;
          while (da > Math.PI) da -= Math.PI * 2;
          while (da < -Math.PI) da += Math.PI * 2;
          const pose = { ...p.from, cx: lerp(p.from.cx, p.to.cx, k), cz: lerp(p.from.cz, p.to.cz, k), y: lerp(p.from.y, p.to.y, k) + arc * (step.lift || 38), angle: p.from.angle + da * k };
          p.view.pose(pose);
          if (q >= i - 0.15 && q < i + 1.05) {
            const c = P.centroid(p.from.blocks[0].poly);
            const lift = p.from.t + (q < i || q > i + 0.9 ? 14 : 0);
            hand = W3(pose, c[0], c[1], lift);
            both = null;
            if (p.from.wood === 'tile') {
              let wr = 0, wf = 0;
              for (const v of p.from.blocks[0].poly) { const d = W3(pose, v[0], v[1], lift).sub(hand); wr = Math.max(wr, Math.abs(d.dot(ax.r))); wf = Math.max(wf, Math.abs(d.dot(ax.f))); }
              if (wr > 0.1) both = [-1, 1].map(s => hand.clone().addScaledVector(ax.r, s * (wr - 0.012)).addScaledVector(ax.f, wf * 0.3));
            }
          }
        });
        if (both) {
          hands.pinch('left', both[0].add(away(t, ax.armL)), dirOf([ax.r, 0.7], [ax.f, -0.62], [UP, -0.35]), dirOf([ax.r, -0.35], [UP, 0.9]));
          hands.pinch('right', both[1].add(away(t, ax.armR)), dirOf([ax.r, -0.7], [ax.f, -0.62], [UP, -0.35]), dirOf([ax.r, 0.35], [UP, 0.9]));
        } else if (hand) hands.pinch('right', hand.add(away(t, ax.armR)), dirOf([ax.r, -0.55], [ax.f, -0.45], [UP, -0.6]));
      });
      break;
    }
    case 'chisel': {
      const area = [step.area[0] * piece.L, step.area[1] * piece.W, step.area[2] * piece.L, step.area[3] * piece.W];
      const [u1, v1, u2, v2] = area, after2 = P.pieceOf(after, piece.id);
      const hits = P.strikes(step, seg), chi = hold(Tools.chisel(Math.max(0.01, Math.min(0.022, Math.min(u2 - u1, v2 - v1) / 2200)))), ham = hold(Tools.hammer());
      const chips = particles(150, piece.wood === 'walnut' ? 0x7a5236 : 0xddb47c, 0.0065); hold(chips.mesh);
      const spot = j => {
        const k = (j + 0.5) / hits.length, along = u2 - u1 >= v2 - v1;
        return along ? [lerp(u1 + 5, u2 - 5, k), (v1 + v2) / 2] : [(u1 + u2) / 2, lerp(v1 + 5, v2 - 5, k)];
      };
      let shown = -1;
      update((t, ax) => {
        const done = hits.filter(h => t >= h).length, k = done / hits.length;
        if (done !== shown) {
          shown = done;
          const blocks = after2.blocks.map(blk => {
            const c = P.centroid(blk.poly), old = P.heightAt(piece, c);
            return { poly: blk.poly, top: lerp(old, blk.top, k) };
          });
          view.blocks(done ? blocks : piece.blocks);
          view.decals(done >= hits.length * 0.5 ? after2.decals : piece.decals);
        }
        const j = Math.min(hits.length - 1, done), q = spot(j), prev = spot(Math.max(0, j - 1));
        const move = ease((t - (done ? hits[done - 1] : a) - 0.08) / 0.3);
        const u = lerp(prev[0], q[0], move), v = lerp(prev[1], q[1], move);
        const height = lerp(P.heightAt(piece, [u, v]), P.heightAt(after2, [u, v]), k);
        const edge = W3(piece, u, v, height);
        const lean = dirOf([UP, 1], [ax.r, -0.16], [ax.f, 0.12]);
        chi.position.copy(edge).add(away(t, ax.armL)); chi.quaternion.setFromUnitVectors(UP, lean); chi.visible = present(t);
        const gp = chi.userData.grip.point.clone().setY(0.15).applyQuaternion(chi.quaternion).add(chi.position);
        hands.grip('left', gp, lean, ax.armL, 0.0145);
        swingHammer(ham, chi.position.clone().addScaledVector(lean, chi.userData.strike), t, hits, a, ax, away(t, ax.armR), present(t));
        chips.update(t, hits[0], hits[hits.length - 1] + 0.05, r => {
          const h = Math.min(hits.length - 1, Math.floor(r[0] * hits.length)), s = spot(h), from = W3(piece, s[0], s[1], P.heightAt(piece, s) + 2);
          return { from, vel: dirOf([ax.r, r[1] - 0.5], [ax.f, r[2] - 0.3], [UP, 0.7 + r[3]]).multiplyScalar(0.14 + r[4] * 0.2), floor: 0.001 };
        });
      });
      break;
    }
    case 'drill': case 'screw': {
      const [u, v] = uv(step.at), surface = at(u, v), isScrew = step.do === 'screw';
      const tool = hold(Tools.drill(isScrew ? 0.0024 : Math.min(0.011, step.d / 2000), isScrew));
      const screw = isScrew ? hold(Tools.screw()) : null;
      const draw = isScrew ? null : addDecal({ k: 'hole', u, v, d: step.d });
      const chips = particles(isScrew ? 1 : 240, piece.wood === 'walnut' ? 0x7a5236 : piece.wood === 'tile' ? 0xd9b694 : 0xe6c592, 0.0032); hold(chips.mesh);
      update((t, ax) => {
        const k = busy(t), sink = ease((k - 0.22) / 0.5), lift = ease((k - 0.82) / 0.18);
        let y;
        if (isScrew) {
          const proud = 0.031 * (1 - sink);
          screw.position.copy(surface).add(V(0, proud + 0.0008, 0)); screw.rotation.y = -(t - a) * 26 * (sink > 0 && sink < 1 ? 1 : 0); screw.visible = k < 0.82 || sink >= 1;
          y = proud + 0.0012 + lift * 0.07;
          view.decals(piece.decals);
        } else {
          draw(sat(sink * 1.6));
          y = lerp(0.022, -Math.min(0.018, piece.t / 1400), sink) + lift * (0.05 + Math.min(0.018, piece.t / 1400));
        }
        tool.position.copy(surface).add(V(0, y, 0)).add(away(t, ax.armR)); tool.visible = present(t);
        const handle = dirOf([ax.r, 0.72], [ax.f, 0.68]);
        tool.rotation.y = Math.atan2(-handle.z, handle.x);
        tool.userData.spin.rotation.y = k > 0.15 && k < 0.9 ? (t - a) * 41 : 0;
        const gp = tool.userData.grip.point.clone().applyQuaternion(tool.quaternion).add(tool.position);
        const axis = tool.userData.grip.dir.clone().applyQuaternion(tool.quaternion);
        hands.grip('right', gp, axis, dirOf([ax.r, 0.9], [ax.f, 0.05], [UP, 0.45]), 0.0165);
        rest(t, ax, u);
        if (!isScrew) chips.update(t, a + span * 0.22, a + span * 0.72, r => {
          const angle = r[0] * 6.283, from = surface.clone().add(V(Math.cos(angle) * step.d / 2000, 0.002, Math.sin(angle) * step.d / 2000));
          return { from, vel: V(Math.cos(angle) * (0.04 + r[1] * 0.1), 0.06 + r[2] * 0.14, Math.sin(angle) * (0.04 + r[1] * 0.1)), floor: surface.y + 0.0004 };
        });
        else chips.mesh.visible = false;
      });
      break;
    }
    case 'nail': {
      const [u, v] = uv(step.at), surface = at(u, v), hits = P.strikes(step, seg);
      const nail = hold(Tools.nail()), ham = hold(Tools.hammer());
      const proud = n => 0.034 * (1 - Math.min(1, n / hits.length));
      const held = piece.decals.some(d => d.k === 'peg' && Math.hypot(d.u - u, d.v - v) < 14) ? hold(Tools.clothespin()) : null;
      update((t, ax) => {
        view.decals(piece.decals);
        const done = hits.filter(h => t >= h).length;
        nail.position.copy(surface).add(V(0, proud(done) + 0.0018, 0)); nail.visible = present(t);
        const strikeAt = surface.clone().add(V(0, proud(done) + 0.0018, 0));
        swingHammer(ham, strikeAt, t, hits, a, ax, away(t, ax.armR), present(t));
        const let_go = ease((t - hits[0] - 0.12) / 0.45);
        if (held) {
          held.position.copy(surface).add(V(0, 0.024, 0)).addScaledVector(ax.r, -0.3 * let_go); held.rotation.y = Math.atan2(ax.r.z, -ax.r.x); held.visible = let_go < 1 && present(t);
          if (let_go < 1) hands.pinch('left', surface.clone().add(V(0, 0.026, 0)).addScaledVector(ax.r, -0.062 - 0.3 * let_go).add(away(t, ax.armL)), dirOf([ax.r, 0.8], [ax.f, -0.35], [UP, -0.4]));
          else rest(t, ax, u);
        } else if (let_go < 1) {
          const grab = surface.clone().add(V(0, 0.02, 0)).addScaledVector(ax.armL, 0.3 * let_go);
          hands.pinch('left', grab.add(away(t, ax.armL)), dirOf([ax.r, 0.75], [ax.f, -0.45], [UP, -0.35]));
        } else rest(t, ax, u);
      });
      break;
    }
    case 'glue': {
      const area = [step.area[0] * piece.L, step.area[1] * piece.W, step.area[2] * piece.L, step.area[3] * piece.W];
      const draw = addDecal({ k: 'glue', area }), bottle = hold(Tools.glueBottle()), path = zigzag(area, 40);
      update((t, ax) => {
        const k = sat((busy(t) - 0.1) / 0.76); draw(k);
        const i = Math.min(path.length - 1, Math.max(0, Math.round(path.length * k) - 1)), q = path[i];
        const nozzle = at(q[0], q[1], k > 0 && k < 1 ? 5 : 28).add(away(t, ax.armR));
        const d = dirOf([ax.r, 0.62], [ax.f, 0.2], [UP, 0.72]);
        bottle.position.copy(nozzle); bottle.quaternion.setFromUnitVectors(UP, d); bottle.visible = present(t);
        const gp = nozzle.clone().addScaledVector(d, 0.12);
        hands.grip('right', gp, d, dirOf([ax.r, 0.75], [ax.f, 0.55], [UP, 0.08]), 0.029);
        rest(t, ax, (area[0] + area[2]) / 2);
      });
      break;
    }
    case 'sand': {
      const block = hold(Tools.sander()), dust = particles(260, 0xead2a8, 0.0017); hold(dust.mesh);
      const base = view.face.color.clone(), rough = view.face.roughness;
      update((t, ax) => {
        const k = busy(t), moving = k > 0.06 && k < 0.92;
        const sweep = ease(k / 0.92), u = lerp(piece.L * 0.18, piece.L * 0.82, sweep) + (moving ? Math.sin((t - a) * 9.5) * piece.L * 0.1 : 0);
        const v = piece.W * 0.5 + (moving ? Math.cos((t - a) * 9.5) * piece.W * 0.08 : 0);
        const under = at(u, v, 0.6).add(away(t, ax.armR));
        block.position.copy(under); block.rotation.y = piece.angle + 0.08 * Math.sin(t * 3); block.visible = present(t);
        hands.press('right', under.clone().add(V(0, 0.034, 0)).addScaledVector(ax.f, -0.012), dirOf([ax.r, -0.55], [ax.f, -0.8], [UP, -0.12]));
        view.face.color.copy(base).multiplyScalar(1 + 0.13 * sweep); view.face.roughness = rough - 0.16 * sweep;
        view.decals(piece.decals.map(d => ['mark', 'line', 'measure', 'x', 'circle'].includes(d.k) ? { ...d, alpha: 1 - sweep * 1.25 } : d));
        rest(t, ax, u);
        dust.update(t, a + 0.2, a + span * 0.9, r => {
          const uu = lerp(piece.L * 0.1, piece.L * 0.9, r[0]), from = at(uu, piece.W * r[1], 2);
          return { from, vel: dirOf([ax.r, r[2] - 0.5], [ax.f, r[3] - 0.5], [UP, 0.35]).multiplyScalar(0.05 + r[4] * 0.08), floor: r[1] > 0.2 && r[1] < 0.8 ? from.y - 0.0018 : 0.001 };
        });
      });
      break;
    }
    case 'clamp': {
      const [u, v] = uv(step.at);
      const tool = hold(clampAt(before, piece, u, v)), screwPart = tool.userData.screw, surface = tool.position.clone();
      update((t, ax) => {
        view.decals(piece.decals);
        const k = busy(t), inK = ease(k / 0.3), turn = ease((k - 0.35) / 0.5);
        tool.position.copy(surface).add(V(0, 0, -0.2 * (1 - inK))); tool.visible = present(t);
        screwPart.position.y = 0.016 * (1 - turn); screwPart.rotation.y = turn * 9;
        const gp = V(0, 0.08 + screwPart.position.y, 0).add(tool.position);
        hands.grip('right', gp.add(away(t, ax.armR)), UP, ax.armR, 0.0125);
        rest(t, ax, u);
      });
      break;
    }
    case 'place': case 'flip': {
      const id = step.piece, moving = P.pieceOf(before, id), goal = P.pieceOf(after, id), mv = st.views.get(id);
      const flipping = step.do === 'flip';
      const riders = flipping ? P.attachedTo(before, moving) : [];
      st.group.updateMatrixWorld(true);
      for (const q of riders) mv.inner.attach(st.views.get(q.id).root);
      let settled = false;
      update((t, ax) => {
        const k = ease((busy(t) - 0.14) / 0.72), arc = Math.sin(k * Math.PI);
        const pose = {
          ...moving, cx: lerp(moving.cx, goal.cx, k), cz: lerp(moving.cz, goal.cz, k),
          y: lerp(moving.y, goal.y, ease((k - 0.55) / 0.45)) + arc * (flipping ? Math.max(70, moving.W * 0.75) : 90) + (moving.y < goal.y ? Math.sin(sat(k / 0.6) * Math.PI / 2) * (goal.y - moving.y) * (1 - ease((k - 0.55) / 0.45)) : 0),
          angle: lerp(moving.angle, goal.angle, k), roll: lerp(moving.roll, goal.roll, ease((busy(t) - 0.28) / 0.46))
        };
        mv.pose(pose);
        if (flipping) {
          // lật xong thì dựng lại theo trạng thái sau (mặt ngửa mới, nhận hình vẽ của bước này)
          if (k >= 1 && !settled) { settled = true; mv.piece.flipped = goal.flipped; mv.blocks(goal.blocks); }
          else if (k < 1 && settled) { settled = false; mv.piece.flipped = moving.flipped; mv.blocks(moving.blocks); }
          mv.decals(k >= 1 ? goal.decals : moving.decals);
        } else view.decals(k >= 1 ? P.pieceOf(after, step.on).decals : piece.decals);
        const end = s => W3(pose, s < 0 ? moving.L * 0.07 : moving.L * 0.93, moving.W * 0.34, moving.t);
        const [lo, hi] = [end(-1), end(1)].sort((p, q) => p.dot(ax.r) - q.dot(ax.r));
        hands.pinch('left', lo.add(away(t, ax.armL)), dirOf([ax.r, 0.55], [ax.f, -0.45], [UP, -0.6]));
        hands.pinch('right', hi.add(away(t, ax.armR)), dirOf([ax.r, -0.55], [ax.f, -0.45], [UP, -0.6]));
      });
      break;
    }
    case 'oval': {   // hai đinh ở hai tiêu điểm, vòng dây, bút căng dây đi một vòng
      const [u, v] = uv(step.at), A = step.a, B = step.b, c = Math.sqrt(Math.max(0, A * A - B * B)), h = piece.t + 6;
      const draw = addDecal({ k: 'oval', u, v, a: A, b: B }), pen = hold(Tools.pencil());
      const f1 = W3(piece, u - c, v, h), f2 = W3(piece, u + c, v, h);
      const p1 = hold(Tools.pin()), p2 = hold(Tools.pin());
      p1.position.copy(W3(piece, u - c, v, piece.t)); p2.position.copy(W3(piece, u + c, v, piece.t));
      let lines = [];
      update((t, ax) => {
        const k = ease((busy(t) - 0.08) / 0.84); draw(k);
        const th = -Math.PI * 2 * k, q = [u + A * Math.cos(th), v + B * Math.sin(th)];
        for (const l of lines) { st.group.remove(l); l.geometry.dispose(); }
        const tipPos = at(q[0], q[1], k <= 0 || k >= 1 ? 12 : 0.3), knot = tipPos.clone(); knot.y = f1.y;
        lines = present(t) ? [cord(f1, knot, 1), cord(knot, f2, 1), cord(f1, f2, 1)] : [];
        for (const l of lines) st.group.add(l);
        tipPos.add(away(t, ax.armR));
        const pd = dirOf([ax.r, 0.5], [ax.f, 0.25], [UP, 0.83]);
        pen.position.copy(tipPos); pen.quaternion.setFromUnitVectors(UP, pd); pen.visible = present(t);
        hands.pencil('right', tipPos, pd, ax.armR);
      });
      break;
    }
    case 'string': {
      const A = uv(step.from), B = uv(step.to), h = piece.t + 14;
      const pa = W3(piece, A[0], A[1], h), pb = W3(piece, B[0], B[1], h);
      const p1 = hold(Tools.pin()), p2 = hold(Tools.pin());
      p1.position.copy(W3(piece, A[0], A[1], piece.t)); p2.position.copy(W3(piece, B[0], B[1], piece.t));
      let line = null;
      update((t, ax) => {
        view.decals(piece.decals);
        const k = ease((busy(t) - 0.16) / 0.68);
        p1.visible = t > a; p2.visible = k >= 1;
        if (line) { st.group.remove(line); line.geometry.dispose(); line = null; }
        if (k > 0) { line = cord(pa, pb, k); st.group.add(line); }
        hands.pinch('right', pa.clone().lerp(pb, k).add(away(t, ax.armR)), dirOf([ax.r, -0.5], [ax.f, -0.45], [UP, -0.65]));
        rest(t, ax, A[0]);
      });
      break;
    }
    case 'crack': {
      const [u, v] = uv(step.at), draw = addDecal({ k: 'crack', u, v, end: u < piece.L / 2 ? 0 : piece.L });
      update((t, ax) => { draw(ease((busy(t) - 0.12) / 0.45)); rest(t, ax, u); });
      break;
    }
    case 'tape': {
      const A = uv(step.from), B = uv(step.to), draw = addDecal({ k: 'tape', a: A, b: B });
      const pa = at(...A), pb = at(...B), len = pa.distanceTo(pb), d = pb.clone().sub(pa); d.y = 0; d.normalize();
      const roll = hold(new THREE.Group()), wheel = Tools.tapeRoll(); roll.add(wheel); roll.rotation.y = Math.atan2(-d.z, d.x);
      update((t, ax) => {
        const q = ease((busy(t) - 0.14) / 0.68); draw(q);
        const lift = 0.09 * ease((t - (a + span * 0.86)) / 0.5);
        roll.position.copy(pa).lerp(pb, q).add(V(0, 0.036 + lift, 0)).add(away(t, ax.armR)); roll.visible = present(t);
        wheel.rotation.z = -q * len / 0.036;
        hands.pinch('right', roll.position.clone().add(V(0, 0.028, 0)), dirOf([ax.r, -0.5], [ax.f, -0.35], [UP, -0.8]), dirOf([ax.r, 0.6], [UP, 0.5], [ax.f, 0.3]));
        rest(t, ax, Math.min(A[0], B[0]));
      });
      break;
    }
    case 'peel': {
      const tape = [...piece.decals].reverse().find(d => d.k === 'tape');
      if (!tape) break;
      const others = piece.decals.filter(d => d.k !== 'tape');
      const pa = at(...tape.a), pb = at(...tape.b);
      const ribbon = hold(new THREE.Mesh(new THREE.BoxGeometry(1, 0.0006, 0.026), new THREE.MeshStandardMaterial({ color: 0x3a88d4, roughness: 0.75 })));
      ribbon.castShadow = true;
      update((t, ax) => {
        const q = ease((busy(t) - 0.18) / 0.66);
        view.decals(q < 1 ? [...others, { ...tape, a: [lerp(tape.a[0], tape.b[0], q), lerp(tape.a[1], tape.b[1], q)] }] : others);
        const point = pa.clone().lerp(pb, q), d = pb.clone().sub(pa).normalize();
        const hand = point.clone().addScaledVector(d, -0.02).add(V(0, 0.035 + 0.06 * Math.min(1, q * 2), 0)).add(away(t, ax.armR));
        const x = hand.clone().sub(point), length = Math.max(0.01, x.length()); x.normalize();
        const z = x.clone().cross(UP).lengthSq() > 1e-6 ? x.clone().cross(UP).normalize() : V(0, 0, 1);
        ribbon.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, z.clone().cross(x), z));
        ribbon.scale.x = length; ribbon.position.copy(point).addScaledVector(x, length / 2);
        ribbon.visible = q > 0 && present(t);
        hands.pinch('right', hand, dirOf([ax.r, -0.55], [ax.f, -0.4], [UP, -0.7]));
        rest(t, ax, tape.b[0]);
      });
      break;
    }
    case 'toothpick': {
      const [u, v] = uv(step.at), surface = at(u, v);
      const picks = [[-1.8, -1], [1.8, -0.6], [0, 1.9]].map(([du, dv]) => hold(Tools.toothpick()));
      const bits = particles(24, 0xe8cf9a, 0.004); hold(bits.mesh);
      const draw = addDecal({ k: 'plug', u, v });
      update((t, ax) => {
        const k = busy(t), snap = k > 0.8;
        let lead = null;
        picks.forEach((pick, i) => {
          const q = ease((k - 0.08 - i * 0.2) / 0.18), off = [[-0.0017, 0.001], [0.0017, 0.0006], [0, -0.0018]][i];
          const lean = dirOf([UP, 1], [ax.r, (i - 1) * 0.12 + 0.1]);
          pick.position.copy(surface).add(V(off[0], lerp(0.09, -0.014, q), off[1])); pick.quaternion.setFromUnitVectors(UP, lean);
          pick.visible = present(t) && k > 0.04 + i * 0.2 && !snap;
          if (k > 0.04 + i * 0.2 && q < 1 && !lead) lead = pick.position.clone().addScaledVector(lean, 0.05);
        });
        draw(snap ? 1 : 0);
        if (!snap) { if (lead) hands.pinch('right', lead.add(away(t, ax.armR)), dirOf([ax.r, -0.5], [ax.f, -0.4], [UP, -0.75])); else hands.pinch('right', surface.clone().add(V(0.004, 0.05, 0)).add(away(t, ax.armR)), dirOf([ax.r, -0.5], [ax.f, -0.4], [UP, -0.75])); }
        else hands.pinch('right', surface.clone().add(V(0, 0.022, 0)).addScaledVector(ax.r, 0.05 * ease((k - 0.8) / 0.15)).add(away(t, ax.armR)), dirOf([ax.r, -0.6], [ax.f, -0.4], [UP, -0.6]));
        rest(t, ax, u);
        bits.update(t, a + span * 0.8, a + span * 0.83, r => ({ from: surface.clone().add(V(0, 0.004 + r[0] * 0.03, 0)), vel: dirOf([ax.r, r[1] - 0.3], [ax.f, r[2] - 0.5], [UP, 0.6]).multiplyScalar(0.08 + r[3] * 0.1), floor: 0.001 }));
      });
      break;
    }
    case 'rubberband': {
      const [u, v] = uv(step.at), surface = at(u, v), band = hold(Tools.rubberBand());
      update((t, ax) => {
        view.decals(piece.decals);
        const q = ease((busy(t) - 0.12) / 0.62);
        band.position.copy(surface).add(V(0, lerp(0.075, 0.0024, q), 0)); band.visible = present(t);
        band.scale.x = 1 + 0.35 * Math.sin(q * Math.PI);
        const side = s => band.position.clone().add(V(s * 0.029 * band.scale.x, 0.001, 0));
        const lift = V(0, 0.05 * ease((busy(t) - 0.82) / 0.18), 0);
        hands.pinch('left', side(-1).add(lift).add(away(t, ax.armL)), dirOf([ax.r, 0.6], [ax.f, -0.4], [UP, -0.65]));
        hands.pinch('right', side(1).add(lift).add(away(t, ax.armR)), dirOf([ax.r, -0.6], [ax.f, -0.4], [UP, -0.65]));
      });
      break;
    }
    case 'unscrew': {
      const [u, v] = uv(step.at), surface = at(u, v);
      const tool = hold(Tools.drill(0.0024, true)), screw = hold(Tools.screw());
      const band = piece.decals.some(d => d.k === 'band') ? hold(Tools.rubberBand()) : null;
      update((t, ax) => {
        view.decals(piece.decals);
        const k = busy(t), rise = ease((k - 0.26) / 0.44), lift = ease((k - 0.74) / 0.22);
        const y = 0.0008 + 0.031 * rise + lift * 0.075;
        // vít đã rút ra đi theo mũi vít khi tay rút máy đi, không treo lại giữa không khí
        const base = surface.clone().add(V(0, y, 0)), off = away(t, ax.armR);
        screw.position.copy(base).add(off); screw.rotation.y = (t - a) * 26 * (rise > 0 && rise < 1 ? 1 : 0); screw.visible = true;
        const drop = 0.09 * (1 - ease((k - 0.04) / 0.2));
        tool.position.copy(base).add(V(0, 0.0006 + drop, 0)).add(off); tool.visible = present(t);
        // dây thun ở trên mũ vít khi vít lên, rồi tuột sang một bên và rơi xuống mặt gỗ (không lơ lửng giữa không khí)
        if (band) { band.position.copy(base).add(V(0, 0.0016, 0)); band.position.y = lerp(band.position.y, surface.y + 0.0024, lift); band.position.addScaledVector(ax.r, -0.06 * lift); band.visible = true; }
        const handle = dirOf([ax.r, 0.72], [ax.f, 0.68]);
        tool.rotation.y = Math.atan2(-handle.z, handle.x);
        tool.userData.spin.rotation.y = k > 0.22 && k < 0.75 ? -(t - a) * 41 : 0;
        const gp = tool.userData.grip.point.clone().applyQuaternion(tool.quaternion).add(tool.position);
        const axis = tool.userData.grip.dir.clone().applyQuaternion(tool.quaternion);
        hands.grip('right', gp, axis, dirOf([ax.r, 0.9], [ax.f, 0.05], [UP, 0.45]), 0.0165);
        rest(t, ax, u);
      });
      break;
    }
    case 'salt': {
      const area = [step.area[0] * piece.L, step.area[1] * piece.W, step.area[2] * piece.L, step.area[3] * piece.W];
      const draw = addDecal({ k: 'salt', area }), grains = particles(200, 0xffffff, 0.0022); hold(grains.mesh);
      const spot = k => at(lerp(area[0], area[2], 0.12 + 0.76 * sat(k)), (area[1] + area[3]) / 2 + Math.sin(k * 12) * (area[3] - area[1]) * 0.2);
      update((t, ax) => {
        const k = sat((busy(t) - 0.14) / 0.68); draw(sat(k * 1.1 - 0.08));
        const hand = spot(k).add(V(0, 0.055 + Math.sin(t * 17) * 0.004, 0));
        hands.pinch('right', hand.clone().add(away(t, ax.armR)), dirOf([ax.r, -0.45], [ax.f, -0.3], [UP, -0.82]));
        grains.update(t, a + span * 0.16, a + span * 0.8, r => {
          const kk = sat((r[0] * 0.999)), from = spot(kk).add(V((r[1] - 0.5) * 0.012, 0.05, (r[2] - 0.5) * 0.012));
          return { from, vel: V((r[3] - 0.5) * 0.04, -0.02, (r[4] - 0.5) * 0.04), floor: spot(kk).y + 0.0006 };
        });
        rest(t, ax, area[0]);
      });
      break;
    }
    case 'peg': {
      const [u, v] = uv(step.at), set = hold(pegged(view, { u, v }, 0));
      view.items.add(set);
      const { pin } = set.userData, home = view.local(u, v, P.heightAt(piece, [u, v])), pinHome = pin.position.clone();
      update((t, ax) => {
        view.decals(piece.decals);
        const q = ease((busy(t) - 0.14) / 0.6), off = V(0, 0.07 * (1 - q), 0);
        set.position.copy(off);
        pin.rotation.y = Math.atan2(ax.r.z, -ax.r.x) - piece.angle;
        set.visible = present(t);
        const tail = W3(piece, u, v, top([u, v])).add(V(0, 0.026, 0)).addScaledVector(ax.r, -0.062).add(off);
        hands.pinch('left', tail.add(away(t, ax.armL)), dirOf([ax.r, 0.8], [ax.f, -0.35], [UP, -0.4]));
      });
      break;
    }
    case 'soap': {   // chà ren vít lên bánh xà phòng
      const [u, v] = uv(step.at), surface = at(u, v);
      const screw = hold(Tools.screw()), soap = hold(Tools.soapBar()), flakes = particles(70, 0xf2fff4, 0.0022); hold(flakes.mesh);
      screw.scale.setScalar(1.6);
      update((t, ax) => {
        view.decals(piece.decals);
        const k = busy(t), moving = k > 0.18 && k < 0.84, s = moving ? Math.sin((t - a) * 9) * 0.013 : 0;
        const axis = dirOf([ax.r, 1], [ax.f, 0.2]);
        const down = ease((k - 0.04) / 0.16), up = ease((k - 0.84) / 0.16);
        soap.position.copy(surface).add(V(0, 0.0005, 0)).add(away(t, ax.armL)); soap.rotation.y = Math.atan2(-axis.z, axis.x); soap.visible = present(t);
        const rub = surface.clone().add(V(0, 0.0265 + 0.06 * (1 - down) + 0.05 * up, 0)).addScaledVector(axis, 0.028 + s);
        screw.position.copy(rub).add(away(t, ax.armR)); screw.quaternion.setFromUnitVectors(UP, axis); screw.visible = present(t);
        hands.pinch('right', screw.position.clone().addScaledVector(axis, 0.004), dirOf([ax.r, -0.85], [ax.f, -0.15], [UP, -0.5]));
        hands.pinch('left', soap.position.clone().addScaledVector(axis, -0.031).add(V(0, 0.013, 0)), dirOf([ax.r, 0.75], [ax.f, -0.45], [UP, -0.45]));
        flakes.update(t, a + span * 0.22, a + span * 0.8, r => ({ from: surface.clone().add(V((r[0] - 0.5) * 0.045, 0.024, (r[1] - 0.5) * 0.02)), vel: V((r[2] - 0.5) * 0.08, 0.02 + r[3] * 0.05, 0.02 + r[4] * 0.06), floor: surface.y + 0.0005 }));
      });
      break;
    }
    case 'blunt': {
      const [u, v] = uv(step.at), surface = at(u, v), nail = hold(Tools.upNail()), ham = hold(Tools.hammer());
      const hits = [a + span * 0.35, a + span * 0.6];
      update((t, ax) => {
        view.decals(piece.decals);
        const done = hits.filter(h => t >= h).length, { tip, flat, length } = nail.userData;
        tip.visible = done === 0; flat.visible = done >= 2;
        if (done === 1) { tip.visible = true; tip.scale.y = 0.4; tip.position.y = length + 0.0016; }
        nail.position.copy(surface); nail.visible = present(t);
        swingHammer(ham, surface.clone().add(V(0, length + 0.006 - done * 0.002, 0)), t, hits, a, ax, away(t, ax.armR), present(t));
        hands.pinch('left', surface.clone().add(V(0, length * 0.45, 0)).add(away(t, ax.armL)), dirOf([ax.r, 0.75], [ax.f, -0.45], [UP, -0.3]));
      });
      break;
    }
    case 'kerf': {
      const after2 = P.pieceOf(after, piece.id), [u1, , u2] = [step.area[0] * piece.L, 0, step.area[2] * piece.L], slots = P.kerfSlots(u1, u2);
      const saw = hold(Tools.backSaw()), grip = saw.userData.grip, length = saw.userData.length;
      const dust = particles(420, piece.wood === 'walnut' ? 0x8a6242 : 0xe2bd86, 0.0022); hold(dust.mesh);
      let shown = -1;
      update((t, ax) => {
        const k = sat((busy(t) - 0.04) / 0.9), at1 = k * slots.length, i = Math.min(slots.length - 1, Math.floor(at1)), done = k >= 1 ? slots.length : i;
        if (done !== shown) { shown = done; view.blocks(done === slots.length ? after2.blocks : done ? P.kerfBlocks(piece.blocks, slots.slice(0, done), piece.t) : piece.blocks); }
        view.decals(k > 0.5 ? after2.decals : piece.decals);
        const line = sawLine(piece, { p: [slots[i], 0], q: [slots[i], piece.W] }), centre = line.far.clone().lerp(line.near, 0.5);
        const s = k > 0 && k < 1 ? Math.sin((t - a) * Math.PI * 2 * 3) * 0.035 : 0;
        const origin = centre.clone().addScaledVector(line.d, -length / 2 + s);
        origin.y = piece.y / 1000 + piece.t / 1000 * (1 - 0.84 * sat((at1 - i) * 1.5));
        saw.rotation.y = Math.atan2(-line.d.z, line.d.x);
        saw.position.copy(origin).add(away(t, ax.armR)); saw.visible = present(t);
        const gp = grip.point.clone().applyQuaternion(saw.quaternion).add(saw.position), axis = grip.dir.clone().applyQuaternion(saw.quaternion);
        hands.grip('right', gp, axis, dirOf([line.d, 1], [UP, 0.1], [ax.r, 0.15]), 0.0155);
        rest(t, ax, slots[i]);
        dust.update(t, a + 0.15, a + span * 0.92, r => {
          const q = slots[Math.min(slots.length - 1, Math.floor(r[2] * slots.length))], along = W3(piece, q, piece.W * r[1], piece.t + 1);
          return { from: along, vel: dirOf([ax.r, r[3] - 0.5], [ax.f, r[4] - 0.3], [UP, 0.5]).multiplyScalar(0.05 + r[0] * 0.09), floor: 0.001 };
        });
      });
      break;
    }
    case 'bend': {
      const after2 = P.pieceOf(after, piece.id), spec = after2.bend;
      if (!spec) break;
      const pos = (u, v, h, k) => { const [bu, bh] = P.bent(spec, u, h, k); return W3(piece, bu, v, bh); };
      update((t, ax) => {
        const k = ease((busy(t) - 0.12) / 0.72);
        view.decals(piece.decals); view.bend(spec, k);
        hands.press('left', pos(Math.max(18, spec.u1 * 0.5), piece.W * 0.45, piece.t + 2, k).add(away(t, ax.armL)), dirOf([ax.r, 0.75], [ax.f, -0.6], [UP, -0.25]));
        hands.pinch('right', pos(piece.L - 14, piece.W * 0.34, piece.t * 0.6, k).add(away(t, ax.armR)), dirOf([ax.r, -0.55], [ax.f, -0.5], [UP, -0.5]));
      });
      break;
    }
    case 'corner': {
      const cut = P.cornerParts(piece, step), after2 = P.pieceOf(after, piece.id);
      const { far, near, fa, na, d, width } = sawLine(piece, cut);
      const centre = far.clone().lerp(near, 0.5), saw = hold(Tools.backSaw()), grip = saw.userData.grip, length = saw.userData.length;
      saw.rotation.y = Math.atan2(-d.z, d.x);
      const dust = particles(300, piece.wood === 'walnut' ? 0x8a6242 : 0xe2bd86, 0.0026); hold(dust.mesh);
      const stroke = Math.max(0.03, Math.min(0.075, (length - width) / 2));
      const pivot = new THREE.Group(), shift = new THREE.Group(); pivot.add(shift); view.inner.add(pivot);
      const P0 = view.local(cut.axis[0][0], cut.axis[0][1], piece.t / 2), along = view.local(cut.axis[1][0], cut.axis[1][1], piece.t / 2).sub(P0).normalize();
      const clear = (piece.W * 0.71 + 14) / 1000;   // nhấc đủ cao để mép dưới không quệt bàn khi lật
      const out = view.local(cut.axis[1][0], cut.axis[0][1], 0).sub(view.local(cut.axis[0][0], cut.axis[1][1], 0)); out.y = 0; out.normalize();
      if (out.dot(view.local(piece.L, piece.W / 2, 0).sub(view.local(0, piece.W / 2, 0))) < 0) out.negate();
      pivot.position.copy(P0); shift.position.copy(P0).negate();
      let mid = [0, 0], count = 0;
      for (const blk of cut.move) for (const q of blk.poly) { mid[0] += q[0]; mid[1] += q[1]; count++; }
      mid = [mid[0] / count, mid[1] / count];
      const probe = view.local(mid[0], mid[1], piece.t / 2).sub(P0).applyAxisAngle(along, Math.PI / 2);
      const turn = probe.y >= 0 ? 1 : -1;   // lật phần cắt lên trên, không xuyên xuống bàn
      let moving = null, state = '';
      const world = local => view.inner.localToWorld(local.clone());
      update((t, ax) => {
        const k = sat((busy(t) - 0.02) / 0.46), flip = ease((busy(t) - 0.58) / 0.36), done = flip >= 1;
        const next = done ? 'done' : k >= 1 ? 'split' : 'whole';
        if (next !== state) {
          state = next;
          if (moving) { shift.remove(moving); moving.traverse(o => o.geometry && o.geometry.dispose()); moving = null; }
          if (state === 'whole') view.blocks(piece.blocks);
          else if (state === 'done') view.blocks(after2.blocks);
          else { view.blocks(cut.keep); moving = view.part(cut.move); shift.add(moving); }
        }
        view.decals(done ? after2.decals : k < 1 ? [...piece.decals, { k: 'kerf', a: fa, b: na, p: k }] : after2.decals);
        const angle = turn * Math.PI * flip;
        pivot.quaternion.setFromAxisAngle(along, angle);
        pivot.position.copy(P0).add(V(0, Math.sin(flip * Math.PI) * clear, 0)).addScaledVector(out, Math.sin(flip * Math.PI) * 0.03);
        const sawing = k < 1, s = t > a + 0.1 && sawing ? Math.sin((t - a) * Math.PI * 2 * 1.4) * stroke : 0;
        const gone = ease((busy(t) - 0.49) / 0.09);
        const origin = centre.clone().addScaledVector(d, -length / 2 + s);
        origin.y = piece.y / 1000 + piece.t / 1000 * (1 - Math.min(1, k * 1.04)) + 0.12 * gone;
        saw.position.copy(origin).add(away(t, ax.armR)).addScaledVector(ax.r, 0.25 * gone); saw.visible = present(t) && gone < 1;
        if (busy(t) < 0.53) {
          const gp = grip.point.clone().applyQuaternion(saw.quaternion).add(saw.position), axis = grip.dir.clone().applyQuaternion(saw.quaternion);
          hands.grip('right', gp, axis, dirOf([d, 1], [UP, 0.1], [ax.r, 0.15]), 0.0155);
        } else {
          view.inner.updateMatrixWorld(true);
          const end = view.local(mid[0], mid[1], piece.t).sub(P0).applyAxisAngle(along, angle).add(pivot.position);
          hands.pinch('right', world(end).add(away(t, ax.armR)), dirOf([ax.r, -0.55], [ax.f, -0.45], [UP, -0.6]));
        }
        rest(t, ax, (fa[0] + na[0]) / 2);
        dust.update(t, a + 0.15, a + span * 0.5, r => {
          const from = far.clone().lerp(near, r[0] < 0.65 ? 1 : r[1]); from.y = piece.y / 1000 + piece.t / 1000 + 0.001;
          return { from, vel: dirOf([d, 0.4 + r[2]], [UP, 0.3 + r[3]], [ax.r, (r[4] - 0.5) * 1.5]).multiplyScalar(0.08 + r[1] * 0.16), floor: 0.001 };
        });
      });
      break;
    }
    case 'check':
      update(() => {});
      break;
  }
}

// Búa vung quanh cổ tay: hits là các thời điểm chạm, head chạm đúng điểm target.
function swingHammer(ham, target, t, hits, a, ax, offset, visible) {
  const handle = dirOf([ax.r, 0.92], [ax.f, 0.42]);
  const next = hits.find(h => h >= t), prev = [...hits].reverse().find(h => h < t);
  let lift = 0.7 * ease((t - (prev == null ? a - 0.35 : prev)) / 0.32);
  if (next != null && next - t < 0.12) lift = Math.min(lift, 0.7 * Math.pow((next - t) / 0.12, 1.6));
  if (next == null && prev != null) lift = 0.34 * ease((t - prev) / 0.3);
  const pivot = target.clone().addScaledVector(handle, 0.205).addScaledVector(UP, 0.043);
  const spin = new THREE.Quaternion().setFromAxisAngle(UP.clone().cross(handle).normalize(), lift);
  ham.quaternion.copy(spin).multiply(new THREE.Quaternion().setFromAxisAngle(UP, Math.atan2(-handle.z, handle.x)));
  ham.position.copy(target).sub(pivot).applyQuaternion(spin).add(pivot).add(offset);
  ham.visible = visible;
  const gp = ham.userData.grip.point.clone().applyQuaternion(ham.quaternion).add(ham.position);
  const axis = ham.userData.grip.dir.clone().applyQuaternion(ham.quaternion);
  hands.grip('right', gp, axis, dirOf([ax.r, 0.72], [ax.f, 0.55], [UP, 0.25]), 0.0115);
}

// ---------- vẽ một khung ----------

function segmentAt(t) {
  const list = tl.segments;
  let i = list.findIndex(s => t < s.start + s.dur);
  return i < 0 ? list.length - 1 : i;
}

function draw(t) {
  const i = segmentAt(t), seg = tl.segments[i], name = String(i);
  if (name !== current) {
    stage?.dispose(); stage = buildStage(seg); current = name;
  }
  const ax = aim(i, t);
  hands.hide();
  stage.pills = [];
  for (const update of stage.updates) update(t, ax);
  renderer.render(scene, camera);
  octx.drawImage(renderer.domElement, 0, 0, tl.W, tl.H);

  const tip = script.tips[seg.tip], step = seg.kind === 'step' ? tip.steps[seg.step] : null;
  const pills = stage.pills.filter(p => p.k > 0).map(p => { const q = p.point.clone().project(camera); return { x: (q.x + 1) / 2 * tl.W, y: (1 - q.y) / 2 * tl.H, text: p.text, k: p.k, bad: p.bad }; });
  const short = tl.only != null;
  drawOverlay(octx, tl.W, tl.H, {
    kind: seg.kind, local: t - seg.start, title: script.title, outroTitle: short ? 'Would you try this one?' : 'Which one will you try first?',
    number: seg.kind === 'intro' || seg.kind === 'outro' ? 0 : short ? '★' : seg.tip + 1, of: short ? 1 : script.tips.length,
    tipTitle: tip.title, need: tip.need, label: step ? step.label : '', step: step ? (step.num || seg.step + 1) : 0, op: step ? step.do : '', ok: step ? step.ok !== false : true, pills
  });
  // chớp nhẹ khi sang mẹo mới
  const since = t - seg.start;
  if (seg.kind === 'card' && i > 0 && since < 0.3) { octx.fillStyle = 'rgba(255,248,232,' + 0.75 * (1 - since / 0.3) + ')'; octx.fillRect(0, 0, tl.W, tl.H); }
  const fade = Math.min(sat(t / 0.45), sat((tl.total - t) / 0.6));
  if (fade < 1) { octx.fillStyle = 'rgba(10,6,3,' + (1 - fade) + ')'; octx.fillRect(0, 0, tl.W, tl.H); }
}

// Dùng toDataURL, không dùng toBlob: trong cửa sổ ẩn, Chromium đợi lúc rảnh mới nén toBlob (đo được khoảng 1 giây mỗi khung, toDataURL khoảng 0,03 giây).
function toJpeg(quality) {
  const url = out.toDataURL('image/jpeg', quality);
  if (!url.startsWith('data:image/jpeg;base64,')) throw Error('Không mã hóa được khung hình.');
  const text = atob(url.slice(23)), bytes = new Uint8Array(text.length);
  for (let i = 0; i < text.length; i++) bytes[i] = text.charCodeAt(i);
  return bytes;
}

window.TipsRender = {
  async init(config) {
    cfg = config; tl = config.timeline; script = config.script;
    states = script.tips.map(tip => P.statesOf(tip));
    if (config.assets.font) { const face = new FontFace('TipsFont', bytes(config.assets.font), { weight: '100 900' }); await face.load(); document.fonts.add(face); }
    out = document.getElementById('g'); out.width = tl.W; out.height = tl.H; octx = out.getContext('2d', { alpha: false });
    renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    renderer.setSize(tl.W, tl.H, false); renderer.setPixelRatio(1);
    renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.02;
    renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.domElement.addEventListener('webglcontextlost', () => { window.__tipsGlLost = true; });
    scene = new THREE.Scene(); scene.background = new THREE.Color(0x2a1d14);
    camera = new THREE.PerspectiveCamera(30, tl.W / tl.H, 0.05, 12);
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.42;
    scene.add(new THREE.HemisphereLight(0xe6eeff, 0x7a5434, 0.55));
    key = new THREE.DirectionalLight(0xfff0d8, 2.35);
    key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.00018; key.shadow.normalBias = 0.0025; key.shadow.radius = 4;
    Object.assign(key.shadow.camera, { left: -0.85, right: 0.85, top: 0.85, bottom: -0.85, near: 0.2, far: 4 });
    scene.add(key, key.target);
    fill = new THREE.DirectionalLight(0xbcd2ff, 0.45); fill.position.set(1.2, 0.6, 0.3); scene.add(fill);
    woods = createWoods(renderer.capabilities.getMaxAnisotropy());
    hands = await loadHands(config.assets.hands);
    for (const hand of hands.all) scene.add(hand);
    await buildRoom();
    keys = cameraKeys();
    stage = null; current = '';
    return { frames: Math.ceil(tl.total * tl.fps) };
  },
  still(t, quality = 0.92) { draw(t); return out.toDataURL('image/jpeg', quality).split(',')[1]; },
  framesOf(N, worker = 0, workers = 1, chunk = 24, from = 0) {
    const list = [], c0 = Math.max(0, Math.floor(from / chunk));
    for (let c = worker + (c0 > worker ? Math.ceil((c0 - worker) / workers) * workers : 0); c * chunk < N; c += workers) for (let i = Math.max(c * chunk, from); i < Math.min(N, (c + 1) * chunk); i++) list.push(i);
    return list;
  },
  async run({ fps = tl.fps, quality = .92, worker = 0, workers = 1, chunk = 24, from = 0 } = {}) {
    const bridge = window.tipsBridge, list = this.framesOf(Math.ceil(tl.total * fps), worker, workers, chunk, from);
    let inflight = null;
    for (let k = 0; k < list.length; k++) {
      draw(list[k] / fps);
      if (window.__tipsGlLost) throw Error('TOON_GL_LOST: card đồ họa mất ngữ cảnh vẽ.');
      const buf = toJpeg(quality);
      if (inflight) { const r = await inflight; if (r?.error) throw r.error; if (r?.stop) return { frames: k, stopped: true }; }
      inflight = Promise.resolve(bridge.frame(list[k], buf)).catch(error => ({ error }));
    }
    if (inflight) { const r = await inflight; if (r?.error) throw r.error; if (r?.stop) return { frames: list.length, stopped: true }; }
    return { frames: list.length, stopped: false };
  }
};
window.__tipsRenderReady = true;
