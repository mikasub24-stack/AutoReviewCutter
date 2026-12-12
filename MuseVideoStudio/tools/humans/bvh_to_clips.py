"""Chuyển chuyển động thật (BVH của CMU Graphics Lab Motion Capture Database) sang clip của Muse (assets/humans/clips.json).

Không cần Blender. Mỗi khung lưu độ xoay thế giới của từng xương Mixamo so với tư thế T (giống bake_clips.py) và độ dịch chiều cao hông
theo tỉ lệ chiều cao hông. Cách làm: tính độ xoay thế giới của từng khớp BVH (FK), đổi trục (BVH: Y lên, mặt hướng +Z; Muse: Z lên,
mặt hướng -Y), rồi xoay bù để hướng xương lúc nghỉ của BVH khớp với hướng xương tư thế T của Mixamo (tpose_dirs.json).

python -I bvh_to_clips.py <thư mục data của CMU> <clips.json> <recipes.json>
recipes.json: {"tên clip": {"src": "077/77_10.bvh", "from": 120, "to": 260, "loop": true, "yaw": "first"}, ...}
from / to tính theo khung gốc 120 khung/giây; clip ra 30 khung/giây (lấy 1 trong 4).
Dữ liệu CMU dùng được cho dự án thương mại (READMEFIRST.txt của bản BVH; mocap.cs.cmu.edu).
"""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DIRS = json.load(open(os.path.join(HERE, 'tpose_dirs.json')))
C = np.array([[1., 0, 0], [0, 0, -1], [0, 1, 0]])          # BVH (x, y, z) -> Muse (x, -z, y)
MAP = {'Hips': 'Hips', 'Spine': 'LowerBack', 'Spine1': 'Spine', 'Spine2': 'Spine1', 'Neck': 'Neck1', 'Head': 'Head'}
for s in ('Left', 'Right'):
    for b in ('Shoulder', 'Arm', 'ForeArm', 'Hand', 'UpLeg', 'Leg', 'Foot', 'ToeBase'):
        MAP[s + b] = s + b
# khớp con định nghĩa hướng xương lúc nghỉ của BVH
DIR_CHILD = {}
for s in ('Left', 'Right'):
    DIR_CHILD.update({s + 'Shoulder': s + 'Arm', s + 'Arm': s + 'ForeArm', s + 'ForeArm': s + 'Hand', s + 'Hand': s + 'FingerBase',
                      s + 'UpLeg': s + 'Leg', s + 'Leg': s + 'Foot', s + 'Foot': s + 'ToeBase'})


def rot(axis, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return {'X': np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), 'Y': np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]), 'Z': np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis]


def parse(path):
    tok = open(path).read().split()
    i, joints, stack = 0, [], []
    while tok[i] != 'MOTION':
        t = tok[i]
        if t in ('ROOT', 'JOINT'):
            joints.append({'name': tok[i + 1], 'parent': stack[-1] if stack else None, 'offset': None, 'ch': [], 'kids': []})
            if stack: joints[stack[-1]]['kids'].append(len(joints) - 1)
            stack.append(len(joints) - 1); i += 2
        elif t == 'End':
            depth = 0; i += 2
            while True:
                if tok[i] == '{': depth += 1
                elif tok[i] == '}':
                    depth -= 1
                    if depth == 0: i += 1; break
                i += 1
        elif t == 'OFFSET':
            joints[stack[-1]]['offset'] = np.array([float(x) for x in tok[i + 1:i + 4]]); i += 4
        elif t == 'CHANNELS':
            n = int(tok[i + 1]); joints[stack[-1]]['ch'] = tok[i + 2:i + 2 + n]; i += 2 + n
        elif t == '}':
            stack.pop(); i += 1
        else:
            i += 1
    nf = int(tok[i + 2]); ft = float(tok[i + 5]); vals = np.array([float(x) for x in tok[i + 6:]])
    width = sum(len(j['ch']) for j in joints)
    return joints, vals.reshape(nf, width), ft


def fk(joints, row):
    G, P, k = [None] * len(joints), [None] * len(joints), 0
    for j, J in enumerate(joints):
        R, pos = np.eye(3), np.zeros(3)
        for c in J['ch']:
            v = row[k]; k += 1
            if c.endswith('rotation'): R = R @ rot(c[0], v)
            else: pos['XYZ'.index(c[0])] = v
        if J['parent'] is None:
            G[j], P[j] = R, J['offset'] + pos
        else:
            p = J['parent']; G[j] = G[p] @ R; P[j] = P[p] + G[p] @ J['offset']
    return G, P


def align(a, b):
    """Ma trận xoay ngắn nhất đưa hướng a về hướng b."""
    if np.linalg.norm(a) < 1e-9 or np.linalg.norm(b) < 1e-9: return np.eye(3)
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    v, c = np.cross(a, b), float(np.dot(a, b))
    if c > 1 - 1e-9: return np.eye(3)
    if c < -1 + 1e-9:
        ax = np.cross(a, [1, 0, 0]); ax = ax if np.linalg.norm(ax) > 1e-6 else np.cross(a, [0, 1, 0])
        ax /= np.linalg.norm(ax); return 2 * np.outer(ax, ax) - np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def to_quat(R):
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1) * 2; w = .25 * s; x = (R[2, 1] - R[1, 2]) / s; y = (R[0, 2] - R[2, 0]) / s; z = (R[1, 0] - R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1 + R[0, 0] - R[1, 1] - R[2, 2]) * 2; w = (R[2, 1] - R[1, 2]) / s; x = .25 * s; y = (R[0, 1] + R[1, 0]) / s; z = (R[0, 2] + R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1 + R[1, 1] - R[0, 0] - R[2, 2]) * 2; w = (R[0, 2] - R[2, 0]) / s; x = (R[0, 1] + R[1, 0]) / s; y = .25 * s; z = (R[1, 2] + R[2, 1]) / s
    else:
        s = math.sqrt(1 + R[2, 2] - R[0, 0] - R[1, 1]) * 2; w = (R[1, 0] - R[0, 1]) / s; x = (R[0, 2] + R[2, 0]) / s; y = (R[1, 2] + R[2, 1]) / s; z = .25 * s
    q = np.array([w, x, y, z]); q /= np.linalg.norm(q)
    return q if q[0] >= 0 else -q


def qmul(a, b):
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return np.array([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2])


def qinv(q):
    return np.array([q[0], -q[1], -q[2], -q[3]])


def slerp(a, b, t):
    d = float(np.dot(a, b))
    if d < 0: b, d = -b, -d
    if d > .9995: q = a + t * (b - a); return q / np.linalg.norm(q)
    th = math.acos(d); return (math.sin((1 - t) * th) * a + math.sin(t * th) * b) / math.sin(th)


def yaw_of(R):
    """Hướng quay của hông quanh trục đứng, đo bằng trục trái - phải của hông (vẫn đúng khi nằm sấp / bò). 0 = mặt hướng -Y."""
    l = R @ np.array([1., 0, 0])
    return math.atan2(l[1], l[0])


def convert(path, bones, start, end, loop=False, yaw='first', step=4, mirror=False, yaw_offset=0., autoloop=None, reverse=False):
    joints, frames, ft = parse(path)
    name = {J['name']: j for j, J in enumerate(joints)}
    end = min(end, len(frames) - 1)
    # chiều cao hông lúc nghỉ: hông tới điểm thấp nhất của chân (tư thế nghỉ của BVH)
    G0, P0 = fk(joints, np.zeros(frames.shape[1]))
    hip0 = P0[name['Hips']][1] - min(P0[name[n]][1] for n in ('LeftToeBase', 'RightToeBase', 'LeftFoot', 'RightFoot'))
    A = {}
    for mb, src in MAP.items():
        full = 'mixamorig:' + mb
        if full in DIRS and mb in DIR_CHILD and DIR_CHILD[mb] in name:
            A[mb] = align(np.array(DIRS[full]), C @ joints[name[DIR_CHILD[mb]]]['offset'])
        else:
            A[mb] = np.eye(3)
    poses = [fk(joints, frames[f]) for f in range(start, end + 1, step)]
    yaws = [yaw_of(C @ G[name['Hips']] @ C.T) for G, P in poses]
    yaws = list(np.unwrap(yaws))
    if yaw == 'track':     # bỏ phần rẽ / đổi hướng (chạy tại chỗ), giữ lắc hông nhỏ: trừ hướng đã làm mượt
        k = 6
        yaws = [float(np.mean(yaws[max(0, i - k):i + k + 1])) for i in range(len(yaws))]
    else:
        yaws = [yaws[0]] * len(yaws)
    toes = [min(P[name[n]][1] for n in ('LeftToeBase', 'RightToeBase', 'LeftFoot', 'RightFoot', 'LeftHand', 'RightHand', 'Head')) for G, P in poses]
    floor = float(np.percentile(toes, 3))
    rows, dz = [], []
    for (G, P), y in zip(poses, yaws):
        Y = rot('Z', -math.degrees(y) + yaw_offset) if yaw != 'keep' else np.eye(3)
        delta = {mb: Y @ (C @ G[name[src]] @ C.T) @ A[mb] for mb, src in MAP.items()}
        row = []
        for b in bones:
            mb = b.replace('mixamorig:', '')
            R = delta.get(mb)
            if R is None:      # xương không có trong BVH (ngón tay, mắt, đầu mút): đi theo xương cha gần nhất có dữ liệu
                key = next((k for k in ('Hand', 'Head', 'ToeBase', 'Foot') if k in mb), None)
                side = 'Left' if mb.startswith('Left') else 'Right' if mb.startswith('Right') else ''
                R = delta.get('Head' if key == 'Head' else side + key, np.eye(3)) if key else np.eye(3)
            row.extend(to_quat(R))
        rows.append(np.array(row))
        dz.append((P[name['Hips']][1] - floor - hip0) / hip0)
    nxt = None        # khung sẽ đến ngay sau khung cuối nếu bản ghi chạy tiếp (để nối vòng lặp)
    if autoloop:      # chọn khung cuối giống khung đầu nhất trong khoảng [ít nhất, nhiều nhất] khung -> một chu kỳ trọn
        lo, hi = autoloop
        dist = lambda a, b: float(np.sum(1 - np.abs(np.sum((a.reshape(-1, 4) * b.reshape(-1, 4)), axis=1))))
        best = min(range(lo, min(hi, len(rows) - 1) + 1), key=lambda j: dist(rows[0], rows[j]))
        nxt = (rows[best], dz[best])
        rows, dz = rows[:best], dz[:best]
    if reverse:
        rows, dz = rows[::-1], dz[::-1]
    if mirror:
        rows = mirror_rows(rows, bones)
        if nxt is not None:
            nxt = (mirror_rows([nxt[0]], bones)[0], nxt[1])
    if loop and len(rows) > 12:
        # nối vòng: khung đến sau khung cuối lẽ ra là nxt, nhưng vòng lặp quay về khung đầu -> chênh lệch D = đầu · nxt⁻¹.
        # Đưa dần chênh lệch đó vào k khung cuối (0 -> gần trọn) để khung cuối chảy thẳng vào khung đầu, không giật.
        nq, ndz = nxt if nxt is not None else (rows[-1], dz[-1])
        k = min(10, len(rows) // 3)
        first = rows[0]
        for i in range(k):
            t = (i + 1) / (k + 1)
            idx = len(rows) - k + i
            r = rows[idx].copy()
            for j in range(0, len(r), 4):
                D = qmul(first[j:j + 4], qinv(nq[j:j + 4]))
                if D[0] < 0:
                    D = -D
                r[j:j + 4] = qmul(slerp(np.array([1., 0, 0, 0]), D, t), r[j:j + 4])
            rows[idx] = r
            dz[idx] = dz[idx] + t * (dz[0] - ndz)
    return {'n': len(rows), 'loop': bool(loop), 'dz': [round(float(v), 4) for v in dz], 'q': [[round(float(v), 4) for v in r] for r in rows]}


def mirror_rows(rows, bones):
    """Đổi trái - phải (soi gương qua mặt phẳng X = 0)."""
    M = np.diag([-1., 1, 1])
    idx = {b: i for i, b in enumerate(bones)}
    out = []
    for r in rows:
        nr = np.zeros_like(r)
        for b, i in idx.items():
            o = b.replace('Left', '#').replace('Right', 'Left').replace('#', 'Right')
            q = r[idx.get(o, i) * 4: idx.get(o, i) * 4 + 4]
            w, x, y, z = q
            R = M @ np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) @ M
            nr[i * 4:i * 4 + 4] = to_quat(R)
        out.append(nr)
    return out


# ---------------------------------------------------------------------------------------------------------- ghép tay súng, dựng thêm
def qm(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


ARM_KEYS = ('Shoulder', 'Arm', 'Hand')       # gồm cả ForeArm và các ngón tay


def layer_arms(clip, ref, bones, mode='chest', head=0.):
    """Thay tay (vai, cánh tay, cẳng tay, bàn tay, ngón) bằng tay cầm súng của clip ref.
    mode 'chest': tay đi theo ngực (chạy, đi khom). mode 'world': tay giữ nguyên hướng trong thế giới (nằm sấp ngắm: súng vẫn chĩa ngang)."""
    idx = {b: i for i, b in enumerate(bones)}
    sp = idx['mixamorig:Spine2'] * 4
    hd = idx['mixamorig:Head'] * 4
    out = []
    for i, row in enumerate(clip['q']):
        r = np.array(row, dtype=float)
        j = int(round(i / max(1, clip['n']) * ref['n'])) % ref['n'] if ref.get('loop', True) else min(i, ref['n'] - 1)
        rr = np.array(ref['q'][j], dtype=float)
        T = qm(r[sp:sp + 4]) @ qm(rr[sp:sp + 4]).T if mode == 'chest' else np.eye(3)
        for b, k in idx.items():
            if any(key in b for key in ARM_KEYS):
                r[k * 4:k * 4 + 4] = to_quat(T @ qm(rr[k * 4:k * 4 + 4]))
        if head:
            r[hd:hd + 4] = slerp(r[hd:hd + 4], rr[hd:hd + 4], head)
            for b in ('mixamorig:HeadTop_End', 'mixamorig:LeftEye', 'mixamorig:RightEye'):
                if b in idx: r[idx[b] * 4:idx[b] * 4 + 4] = r[hd:hd + 4]
        out.append([round(float(v), 4) for v in r])
    return {**clip, 'q': out}


def _chain(bones, side, part):
    """Các xương của một chi (tay hoặc chân) và mọi xương con của nó."""
    keys = ('Arm', 'ForeArm', 'Hand') if part == 'arm' else ('UpLeg', 'Leg', 'Foot', 'ToeBase', 'Toe_End')
    return [b for b in bones if b.startswith('mixamorig:' + side) and (any(b.endswith(k) for k in keys) or (part == 'arm' and 'Hand' in b))]


def _rot_chain(r, idx, names, R):
    for b in names:
        k = idx[b] * 4
        r[k:k + 4] = to_quat(R @ qm(r[k:k + 4]))


def synth(kind, clips, bones, frame=None):
    """Động tác không có trong CMU, dựng từ tư thế thật: bò thấp (trườn), bò cao (bò bằng tay và gối), lăn ngang."""
    idx = {b: i for i, b in enumerate(bones)}
    n = 36
    out, dz = [], []
    if kind == 'crawl_low':        # trườn: nằm sấp, gối kéo lên sang bên, khuỷu tay đối diện vươn lên trước, rồi đổi bên
        base = clips['prone_aim']
        for i in range(n):
            ph = i / n * math.tau
            r = np.array(base['q'][i % base['n']], dtype=float)
            for side, sg in (('Right', 1), ('Left', -1)):
                s = math.sin(ph + (0 if side == 'Right' else math.pi))
                k = max(0., s)
                up = idx['mixamorig:' + side + 'UpLeg'] * 4
                # đùi xoay quanh trục đứng (gối kéo lên ngang hông), cẳng chân gập thêm
                _rot_chain(r, idx, _chain(bones, side, 'leg'), rot('Z', sg * -55 * k))
                _rot_chain(r, idx, [b for b in _chain(bones, side, 'leg') if not b.endswith('UpLeg')], rot('Z', sg * -35 * k))
                # tay bên kia vươn lên trước rồi kéo về
                other = 'Left' if side == 'Right' else 'Right'
                _rot_chain(r, idx, _chain(bones, other, 'arm'), rot('X', -18 * s))
            hp = idx['mixamorig:Hips'] * 4
            r[hp:hp + 4] = to_quat(rot('Z', 6 * math.sin(ph)) @ qm(r[hp:hp + 4]))
            out.append(r); dz.append(base['dz'][i % base['n']] + .02 * abs(math.sin(ph)))
    elif kind == 'crawl_high':     # bò bằng tay và gối: tay - chân chéo nhau cùng nhịp
        src = clips['prone_up']
        # khung bò tứ chi của clip đứng dậy: lưng ngang, đùi thẳng đứng, cẳng chân nằm sát đất (khung 39 của 77_16)
        f = frame if frame is not None else min(range(src['n']), key=lambda j: abs(src['dz'][j] + .47))
        base = np.array(src['q'][f], dtype=float)
        for i in range(n):
            ph = i / n * math.tau
            r = base.copy()
            for side, off in (('Right', 0.), ('Left', math.pi)):
                s = math.sin(ph + off)
                _rot_chain(r, idx, _chain(bones, side, 'arm'), rot('X', -16 * s))
                other = 'Left' if side == 'Right' else 'Right'
                _rot_chain(r, idx, _chain(bones, other, 'leg'), rot('X', -14 * s))
            hp = idx['mixamorig:Hips'] * 4
            r[hp:hp + 4] = to_quat(rot('Y', 4 * math.sin(ph)) @ qm(r[hp:hp + 4]))
            out.append(r); dz.append(src['dz'][f] + .015 * math.cos(2 * ph))
    elif kind == 'roll_side':      # lăn ngang một vòng quanh trục dọc thân, súng ôm sát người
        base = clips['prone_idle']
        r0 = np.array(base['q'][0], dtype=float)
        n = 30
        for i in range(n):
            a = 360. * i / n
            R = rot('Y', a)
            r = np.concatenate([to_quat(R @ qm(r0[k:k + 4])) for k in range(0, len(r0), 4)])
            out.append(r); dz.append(base['dz'][0] + .12 * abs(math.sin(math.radians(a))))
    elif kind == 'reload':         # thay đạn khi quỳ: hạ súng xuống, tay trái rời ốp lót xuống ổ đạn hai nhịp, đầu cúi nhìn súng, rồi đưa súng lên lại
        base = clips['crouch_idle']
        n = 60
        for i in range(n):
            u = i / (n - 1)
            low = math.sin(math.pi * min(1., max(0., (u - .04) / .92))) ** 2
            r = np.array(base['q'][i % base['n']], dtype=float)
            for side in ('Right', 'Left'):
                _rot_chain(r, idx, _chain(bones, side, 'arm'), rot('X', 34 * low))
            w = math.sin(2 * math.tau * u) * low
            _rot_chain(r, idx, _chain(bones, 'Left', 'arm'), rot('X', 30 * w) @ rot('Z', -18 * max(0., w)))
            for b in ('mixamorig:Neck', 'mixamorig:Head', 'mixamorig:HeadTop_End', 'mixamorig:LeftEye', 'mixamorig:RightEye'):
                if b in idx:
                    k = idx[b] * 4
                    r[k:k + 4] = to_quat(rot('X', 24 * low) @ qm(r[k:k + 4]))
            out.append(r); dz.append(base['dz'][i % base['n']])
    rows = [[round(float(v), 4) for v in r] for r in out]
    return {'n': len(rows), 'loop': kind != 'reload', 'dz': [round(float(v), 4) for v in dz], 'q': rows}


def build_all(data_dir, dst, recipes):
    clips = json.load(open(dst))
    bones = clips['bones']
    for key, r in recipes.items():
        if 'synth' in r:
            c = synth(r['synth'], clips['clips'], bones, r.get('frame'))
        elif 'base' in r:
            c = clips['clips'][r['base']]
        else:
            c = convert(os.path.join(data_dir, r['src']), bones, r['from'], r['to'], r.get('loop', False), r.get('yaw', 'first'), r.get('step', 4), r.get('mirror', False), r.get('yaw_offset', 0.), r.get('autoloop'), r.get('reverse', False))
        if 'arms' in r:
            a = r['arms']
            c = layer_arms(c, clips['clips'][a['clip']], bones, a.get('mode', 'chest'), a.get('head', 0.))
        clips['clips'][key] = c
        print('CLIP', key, c['n'], 'frames', 'dz', min(c['dz']), max(c['dz']))
    json.dump(clips, open(dst, 'w'), separators=(',', ':'))
    print('SAVED', os.path.getsize(dst) // 1024, 'KB')


if __name__ == '__main__':
    build_all(sys.argv[1], sys.argv[2], json.load(open(sys.argv[3])))
