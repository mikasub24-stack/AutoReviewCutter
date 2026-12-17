"""Nhân vật người thật cho cảnh «Chiến tranh»: MakeHuman (CC0) + chuyển động đã bake từ clip cầm súng.

File này được life-blender.py nạp (exec) trong cùng không gian tên (dùng S, ERA, side_col, glow, point_light, stable,
fire_clock logic, aim_dir, R, V...). Thiếu assets/humans hoặc lỗi nạp thì life-blender.py tự dùng người khối cũ.
"""
import bmesh
from mathutils import Matrix, Quaternion

HUM = ASSETS / 'humans'
HAVE_HUM = (HUM / 'clips.json').exists() and (HUM / 'h01.blend').exists()
_HC = {}
HAVE_CMU = False   # clip chạy, trườn, lăn... (CMU) có trong clips.json: đặt lại khi nạp clip
HUM_IDS = ['h%02d' % i for i in range(1, 11)]
FINGERS = ('Index', 'Middle', 'Ring', 'Pinky')


def _n3(m):
    m = m.to_3x3().copy()
    for i in range(3):
        m.col[i].normalize()
    return m


def hclips():
    if 'd' not in _HC:
        _HC['d'] = json.loads((HUM / 'clips.json').read_text(encoding='utf-8'))
        _HC['idx'] = {n: i for i, n in enumerate(_HC['d']['bones'])}
        globals()['HAVE_CMU'] = all(c in _HC['d']['clips'] for c in ('run', 'run_shoot', 'run_crouch', 'creep', 'crawl_low', 'crawl_high', 'roll_side', 'prone_aim', 'prone_down', 'prone_up', 'duck', 'throw', 'crouch_aim'))
    return _HC['d'], _HC['idx']


if HAVE_HUM:
    try:
        hclips()      # đặt HAVE_CMU ngay khi nạp, trước khi dựng cảnh (lính ở nền cần biết có clip chạy, trườn hay không)
    except Exception as _e:
        print('CLIPS_FAIL', _e, flush=True)


def clip_delta(clip, fr, bi):
    """Độ xoay thế giới của xương so với tư thế T gốc ở khung hình fr (nội suy)."""
    c = hclips()[0]['clips'][clip]
    n = c['n']
    f = fr % n if c.get('loop', True) else max(0., min(n - 1., fr))
    i0 = int(f)
    i1 = (i0 + 1) % n if c.get('loop', True) else min(n - 1, i0 + 1)
    t = f - i0
    a, b = c['q'][i0], c['q'][i1]
    k = bi * 4
    q0 = Quaternion((a[k], a[k + 1], a[k + 2], a[k + 3]))
    q1 = Quaternion((b[k], b[k + 1], b[k + 2], b[k + 3]))
    return q0.slerp(q1, t) if t > 1e-4 else q0


def clip_dz(clip, fr):
    c = hclips()[0]['clips'][clip]
    n = c['n']
    loop = c.get('loop', True)
    f = fr % n if loop else max(0., min(n - 1., fr))
    i0 = int(f)
    i1 = (i0 + 1) % n if loop else min(n - 1, i0 + 1)
    t = f - i0
    return c['dz'][i0] * (1 - t) + c['dz'][i1] * t


# ---------------------------------------------------------------------------------------------------------- khung xương
class HRig:
    def __init__(self, rig):
        self.rig = rig
        bones = rig.data.bones
        self.trest = {b.name: _n3(b.matrix_local) for b in bones}
        self.hrest = {b.name: b.head_local.copy() for b in bones}
        self.par = {b.name: (b.parent.name if b.parent else None) for b in bones}
        self.order = []

        def walk(b):
            self.order.append(b.name)
            for c in b.children:
                walk(c)
        for b in bones:
            if b.parent is None:
                walk(b)
        self.hip = bones['mixamorig:Hips'].head_local.z
        self.eye = bones['mixamorig:Head'].head_local.z + .10
        self.finger = {}
        for b in bones:
            if 'Hand' in b.name and any(k in b.name for k in ('Thumb',) + FINGERS):
                M = _n3(b.matrix_local)
                y = M @ Vector((0, 1, 0))
                best = None
                for e in ((1, 0, 0), (0, 0, 1)):
                    ax = M @ Vector(e)
                    v = ax.cross(y).dot(Vector((0, 0, -1)))
                    if best is None or abs(v) > abs(best[0]):
                        best = (v, e)
                v, e = best
                self.finger[b.name] = Vector(e) * (1 if v > 0 else -1)
        self.clipbone = {n: hclips()[1].get(self.cn(n)) for n in self.trest}
        self.rig.rotation_mode = 'XYZ'
        for pb in rig.pose.bones:
            pb.rotation_mode = 'QUATERNION'

    @staticmethod
    def cn(n):
        for k in ('Middle', 'Ring', 'Pinky'):
            if 'Hand' + k in n:
                return n.replace('Hand' + k, 'HandIndex')
        return n

    def ydir(self, n):
        return self.trest[n] @ Vector((0, 1, 0))

    def solve(self, spec):
        """Từ đặc tả tư thế -> (độ xoay cơ sở từng xương, độ dịch hông, vị trí khớp trong hệ khung xương)."""
        clip, fr = spec['clip'], spec['fr']
        arm = spec.get('arms', (None, None))
        curl = spec.get('curl', (30., 30.))
        legs = spec.get('legs')
        look = spec.get('look', (0., 0.))
        W = {}
        chest = Matrix.Identity(3)
        for n in self.order:
            p = self.par[n]
            bi = self.clipbone.get(n)
            side = 'Right' if 'Right' in n else 'Left' if 'Left' in n else None
            if n in self.finger:
                k = curl[0 if side == 'Right' else 1] * (.7 if 'Thumb' in n else 1.) * (.35 if n.endswith('1') else 1.)
                pm = W[p] @ (self.trest[p].inverted() @ self.trest[n])
                W[n] = pm @ Quaternion(self.finger[n], math.radians(k)).to_matrix()
                continue
            if bi is None:
                W[n] = (W[p] @ (self.trest[p].inverted() @ self.trest[n])) if p else self.trest[n]
            else:
                W[n] = clip_delta(clip, fr, bi).to_matrix() @ self.trest[n]
            if n == 'mixamorig:Spine2':
                chest = W[n] @ self.trest[n].inverted()
            # ghi đè cánh tay / chân bằng hướng đích (trong khung ngực)
            if side and n.endswith(('Arm', 'ForeArm')) and 'Hand' not in n and 'Shoulder' not in n:
                sp = arm[0 if side == 'Right' else 1]
                if sp is not None:
                    t = chest @ sp[0 if n.endswith('Arm') and not n.endswith('ForeArm') else 1]
                    W[n] = self._aim(n, t)
            if side and n.endswith('Hand') and arm[0 if side == 'Right' else 1] is not None:
                t = chest @ arm[0 if side == 'Right' else 1][1]
                W[n] = self._aim(n, t)
            if legs is not None and side and (n.endswith('UpLeg') or n.endswith('Leg') and 'Up' not in n):
                sp = legs[0 if side == 'Right' else 1]
                if sp is not None:
                    W[n] = self._aim(n, sp[0 if n.endswith('UpLeg') else 1])
            if n in ('mixamorig:Neck', 'mixamorig:Head') and (look[0] or look[1]):
                share = .45 if n.endswith('Neck') else .55
                ex = Matrix.Rotation(look[1] * share, 3, 'Z') @ Matrix.Rotation(look[0] * share, 3, 'X')
                W[n] = ex @ W[n]
        dz = spec.get('dz', 0.) + clip_dz(clip, fr) * self.hip
        # độ xoay cơ sở
        basis = {}
        for n in self.order:
            p = self.par[n]
            if p:
                Rrel = self.trest[p].inverted() @ self.trest[n]
                Bm = (W[p] @ Rrel).inverted() @ W[n]
            else:
                Bm = self.trest[n].inverted() @ W[n]
            basis[n] = Bm.to_quaternion()
        hips = self.trest['mixamorig:Hips'].inverted() @ Vector((0, 0, dz))
        # vị trí khớp (FK)
        H = {}
        for n in self.order:
            p = self.par[n]
            if p is None:
                H[n] = self.hrest[n] + Vector((0, 0, dz))
            else:
                H[n] = H[p] + (W[p] @ self.trest[p].inverted()) @ (self.hrest[n] - self.hrest[p])
        return basis, hips, H, W, chest

    def fk(self, basis, hips):
        """Vị trí khớp từ độ xoay cơ sở đã trộn (để súng, mắt bám đúng tay khi đang chuyển động tác / giật mình)."""
        W = {}
        chest = Matrix.Identity(3)
        for n in self.order:
            p = self.par[n]
            B = basis[n].to_matrix() if n in basis else Matrix.Identity(3)
            W[n] = (W[p] @ (self.trest[p].inverted() @ self.trest[n]) @ B) if p else (self.trest[n] @ B)
            if n == 'mixamorig:Spine2':
                chest = W[n] @ self.trest[n].inverted()
        dz = (self.trest['mixamorig:Hips'] @ hips).z
        H = {}
        for n in self.order:
            p = self.par[n]
            if p is None:
                H[n] = self.hrest[n] + Vector((0, 0, dz))
            else:
                H[n] = H[p] + (W[p] @ self.trest[p].inverted()) @ (self.hrest[n] - self.hrest[p])
        return H, W, chest

    def _aim(self, n, t):
        t = Vector(t).normalized()
        q = self.ydir(n).rotation_difference(t)
        return q.to_matrix() @ self.trest[n]

    def apply(self, basis, hips):
        pb = self.rig.pose.bones
        for n, q in basis.items():
            pb[n].rotation_quaternion = q
        pb['mixamorig:Hips'].location = hips


def _blend(a, b, t):
    ba, ha = a[0], a[1]
    bb, hb = b[0], b[1]
    out = {n: ba[n].slerp(bb[n], t) for n in bb}
    return out, ha.lerp(hb, t)


# ---------------------------------------------------------------------------------------------------------- hướng tay chân
def _dr(side, r, f, u):
    """r: ra phía ngoài thân, f: ra phía trước mặt, u: lên trên. side=+1 tay phải của nhân vật (phía -X)."""
    return Vector((-r if side > 0 else r, -f, u)).normalized()


def _arm(side, up, fo):
    return (_dr(side, *up), _dr(side, *fo))


RELAX = ((0.10, 0.04, -0.99), (0.06, 0.30, -0.95))
POSES_ARM = {
    'salute': {'R': ((0.80, 0.15, 0.55), (-0.55, 0.55, 0.55))},
    'signal': {'R': ((0.55, 0.05, 0.83), (0.25, 0.20, 0.95))},
    'point': {'R': ((0.30, 0.45, -0.20), (0.05, 0.98, 0.10))},
    'offer': {'R': ((0.30, 0.40, -0.55), (0.00, 0.95, 0.10))},
    'chest': {'R': ((0.25, 0.15, -0.95), (-0.80, 0.55, 0.20))},
    'shrug': {'R': ((0.45, 0.10, -0.85), (0.20, 0.70, 0.40)), 'L': ((0.45, 0.10, -0.85), (0.20, 0.70, 0.40))},
    'hug_self': {'R': ((0.15, 0.10, -0.95), (-0.90, 0.40, 0.0)), 'L': ((0.15, 0.10, -0.95), (-0.90, 0.40, 0.0))},
    'letter': {'R': ((0.18, 0.12, -0.97), (-0.35, 0.88, 0.30)), 'L': ((0.18, 0.12, -0.97), (-0.35, 0.88, 0.30))},
    'pole': {'R': ((0.22, 0.12, -0.96), (-0.04, 0.88, 0.48)), 'L': ((0.30, 0.10, -0.95), (-0.55, 0.50, -0.70))},
    'sit': {'R': ((0.18, 0.12, -0.97), (-0.10, 0.78, -0.55)), 'L': ((0.18, 0.12, -0.97), (-0.10, 0.78, -0.55))},
    'knee': {'R': ((0.30, 0.05, -0.95), (-0.15, 0.75, -0.65)), 'L': ((0.30, 0.05, -0.95), (-0.15, 0.75, -0.65))},
}


# ---------------------------------------------------------------------------------------------------------- chuyển động thật (CMU)
# Mỗi tư thế: clip, số khung clip / giây khi chạy (nhân với nhịp riêng từng người), clip khi đã tới nơi.
# Clip một lần (đổ người, đứng dậy, cúi né, ném) chạy theo thời gian từ lúc bắt đầu tư thế, xong thì chuyển sang clip sau.
MOTION = {
    'run_rifle': ('run', 30., 'rifle_idle'), 'run_fire': ('run_shoot', 27., 'aim'), 'crouch_run': ('run_crouch', 28., 'crouch_idle'),
    'creep': ('creep', 26., 'crouch_idle'), 'crawl': ('crawl_low', 22., 'prone_aim'), 'crawl_high': ('crawl_high', 28., 'prone_aim'),
    'roll': ('roll_side', 26., 'prone_aim'),
}
ONCE = {   # tư thế: (clip một lần, tốc độ, clip sau đó)
    'hit_dirt': ('prone_down', 38., 'prone_aim'), 'get_up': ('prone_up', 36., 'rifle_idle'),
    'duck': ('duck', 34., 'rifle_idle'), 'throw_grenade': ('throw', 30., 'rifle_idle'),
    'reload': ('reload', 30., 'crouch_aim'), 'plant_charge': ('plant', 30., 'crouch_idle'),
}
STILL = {'kneel_fire': ('crouch_aim', .35), 'prone_aim': ('prone_aim', .5), 'prone_fire': ('prone_aim', .5)}
PRONE_CLIPS = ('prone_aim', 'crawl_low', 'prone_idle')
BACK_CLIPS = ('throw', 'crawl_high', 'plant', 'fall_back')      # súng đeo chéo sau lưng (hai tay bận)
THROW_RELEASE = .60                       # lựu đạn rời tay ở 60% clip ném (đo từ tốc độ bàn tay phải)


def _prone_arms(sw=0.):
    """Tay khi nằm sấp ngắm: khuỷu chống đất trước vai, cẳng tay nâng súng lên trước mặt (hướng trong khung ngực: u = về phía trước khi nằm, f = xuống đất)."""
    r_up = (.34, .42 + .10 * sw, .80 - .08 * sw)
    l_up = (.30, .34 - .10 * sw, .88 + .08 * sw)
    return (_arm(1, r_up, (-.45, -.42, .78)), _arm(-1, l_up, (-.30, -.30, .90)))


def clip_len(clip):
    return hclips()[0]['clips'][clip]['n']


def motion_spec(pose, moving, local, elapsed, tempo=1.):
    """Đặc tả cho các tư thế chuyển động thật; None nếu không phải."""
    fps = hclips()[0]['fps']
    if not HAVE_CMU:
        return None
    spec = {'arms': (None, None), 'curl': (85., 85.), 'dz': 0.}
    clip = None
    if pose in MOTION:
        c, rate, rest = MOTION[pose]
        clip, fr = (c, local * rate * tempo) if moving else (rest, local * fps * .35)
    elif pose in ONCE:
        c, rate, rest = ONCE[pose]
        fr = elapsed * rate * tempo
        clip = c if fr < clip_len(c) - 1 else rest
        if clip == rest:
            fr = local * fps * .35
    elif pose in STILL:
        clip, k = STILL[pose]
        fr = local * fps * k * tempo
    if clip is None:
        return None
    spec.update(clip=clip, fr=fr)
    if clip in PRONE_CLIPS:
        spec['arms'] = _prone_arms(math.sin(fr / clip_len(clip) * math.tau) if clip == 'crawl_low' else 0.)
    return spec


def hu_spec(pose, hold, moving, local, phase, talk, speaks, bend_prior=None, elapsed=0., tempo=1.):
    """Tư thế -> đặc tả (clip, khung hình, tay, chân, độ cong ngón). Tay súng dùng nguyên chuyển động clip."""
    fps = hclips()[0]['fps']
    gun = hold == 'rifle' or pose in ('aim_rifle', 'fire_rifle', 'hold_rifle', 'walk_rifle')
    ms = motion_spec(pose, moving, local, elapsed, tempo)
    if ms is not None:
        return ms
    spec = {'arms': (None, None), 'curl': (24., 24.), 'dz': 0.}
    walking = pose.startswith('walk') and moving
    if pose in ('aim_rifle', 'fire_rifle'):
        spec.update(clip='aim', fr=local * fps * .35)
        spec['curl'] = (85., 85.)
        return spec
    if pose in ('crouch', 'kneel'):
        spec.update(clip='crouch_idle', fr=local * fps * .35)
        if gun:
            spec['curl'] = (85., 85.)
        else:
            a = POSES_ARM['knee']
            spec['arms'] = (_arm(1, *a['R']), _arm(-1, *a['L']))
        if pose == 'kneel':
            spec['dz'] = -.10
        return spec
    if walking:
        spec.update(clip='walk_rifle', fr=phase)
        if gun:
            spec['curl'] = (85., 85.)
            return spec
        sw = math.sin(phase / 31. * math.tau)
        base = POSES_ARM['pole'] if hold in ('spear', 'flag') or 'spear' in pose else None
        right = (_arm(1, *base['R']) if base else _arm(1, (0.10, 0.60 * -sw, -0.80), (0.06, 0.45 - 0.25 * sw, -0.88)))
        left = (_arm(-1, *base['L']) if base else _arm(-1, (0.10, 0.60 * sw, -0.80), (0.06, 0.45 + 0.25 * sw, -0.88)))
        spec['arms'] = (right, left)
        if base:
            spec['curl'] = (85., 40.)
        return spec
    spec.update(clip='rifle_idle', fr=local * fps * .30)
    if gun:
        spec['curl'] = (85., 85.)
        return spec
    R_, L_ = RELAX, RELAX
    key = None
    if pose.startswith('sit') or pose in ('offer_seated', 'hold_menu'):
        key = 'sit'
    elif 'salute' in pose:
        key = 'salute'
    elif 'signal' in pose:
        key = 'signal'
    elif pose in ('point',):
        key = 'point'
    elif pose in ('offer',):
        key = 'offer'
    elif pose in ('chest', 'shrug', 'hug_self'):
        key = pose
    elif hold in ('letter', 'photo', 'phone', 'menu') or 'letter' in pose:
        key = 'letter'
    elif hold in ('spear', 'flag') or 'spear' in pose or 'flag' in pose:
        key = 'pole'
        spec['curl'] = (85., 40.)
    if key:
        a = POSES_ARM[key]
        R_ = a.get('R', RELAX)
        L_ = a.get('L', RELAX)
    elif speaks and pose in ('stand', 'hold_rifle', 'default'):
        ph = local * 2.1
        amp = 1.
        R_ = ((0.35 + .1 * math.sin(ph * .7), 0.20, -0.85), (-0.15 + .15 * math.sin(ph), 0.65 + .2 * math.sin(ph + .5), 0.25 + .35 * (.5 + .5 * math.sin(ph + .6))))
        L_ = ((0.20, 0.10, -0.97), (0.0, 0.40, -0.90))
    if 'wave' in pose:
        R_ = ((0.55, 0.10, 0.80), (0.20 + .35 * math.sin(local * 11), 0.10, 0.95))
    spec['arms'] = (_arm(1, *R_), _arm(-1, *L_))
    if key == 'sit':
        spec['dz'] = -.31
        spec['legs'] = ((Vector((0, -1, -.06)).normalized(), Vector((0, -.06, -1)).normalized()),
                        (Vector((0, -1, -.06)).normalized(), Vector((0, -.06, -1)).normalized()))
    return spec


# ---------------------------------------------------------------------------------------------------------- đạo cụ
def _hmat(name, col, rough, metal=0., bump=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if bump:
        nt = m.node_tree
        tx = nt.nodes.new('ShaderNodeTexCoord')
        no = nt.nodes.new('ShaderNodeTexNoise')
        no.inputs['Scale'].default_value = bump[0]
        no.inputs['Detail'].default_value = 8
        bm = nt.nodes.new('ShaderNodeBump')
        bm.inputs['Strength'].default_value = bump[1]
        nt.links.new(tx.outputs['Object'], no.inputs['Vector'])
        nt.links.new(no.outputs['Fac'], bm.inputs['Height'])
        nt.links.new(bm.outputs['Normal'], b.inputs['Normal'])
    return m


def _wood_mat():
    m = bpy.data.materials.new('rifle_wood')
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tx = nt.nodes.new('ShaderNodeTexCoord')
    wv = nt.nodes.new('ShaderNodeTexWave')
    wv.wave_type = 'BANDS'
    wv.bands_direction = 'Y'
    wv.inputs['Scale'].default_value = 18
    wv.inputs['Distortion'].default_value = 6
    wv.inputs['Detail'].default_value = 3
    cr = nt.nodes.new('ShaderNodeValToRGB')
    cr.color_ramp.elements[0].color = (.13, .06, .025, 1)
    cr.color_ramp.elements[1].color = (.34, .17, .07, 1)
    nt.links.new(tx.outputs['Object'], wv.inputs['Vector'])
    nt.links.new(wv.outputs['Fac'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .5
    return m


def _hbox(bm, cx, cy, cz, sx, sy, sz):
    vs = [bm.verts.new((cx + dx * sx, cy + dy * sy, cz + dz * sz)) for dx in (-1, 1) for dy in (-1, 1) for dz in (-1, 1)]
    for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([vs[i] for i in f])


def _hlimb(bm, p0, p1, r, seg=12):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    rot = d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length, matrix=Matrix.Translation((p0 + p1) / 2) @ rot)


def _hextrude(bm, pts, hw):
    n = len(pts)
    Lf = [bm.verts.new((-hw, y, z)) for y, z in pts]
    Rr = [bm.verts.new((hw, y, z)) for y, z in pts]
    bm.faces.new(Lf[::-1])
    bm.faces.new(Rr)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((Lf[i], Lf[j], Rr[j], Rr[i]))


GRIP_R = Vector((0, -.031, -.069))
GRIP_L = Vector((0, .33, -.019))


def build_rifle():
    """Súng trường bolt-action: báng liền khối có cổ cầm; gốc tại tâm cổ cầm, +Y = nòng."""
    wood = bpy.data.meshes.new('rifle_wood')
    metal = bpy.data.meshes.new('rifle_metal')
    bw, bm_ = bmesh.new(), bmesh.new()
    prof = [(-.300, -.014), (-.200, -.012), (-.100, -.008), (-.040, -.004), (.0, -.004), (.14, -.004), (.54, -.004), (.54, -.034), (.14, -.034),
            (.04, -.036), (.012, -.045), (.008, -.085), (.0, -.115), (-.030, -.130), (-.056, -.118), (-.054, -.080), (-.075, -.076), (-.120, -.083),
            (-.200, -.098), (-.285, -.130), (-.300, -.130)]
    _hextrude(bw, prof, .0185)
    bmesh.ops.bevel(bw, geom=list(bw.edges), offset=.0035, segments=2, affect='EDGES')
    _hlimb(bm_, (0, .02, .004), (0, .86, .004), .0072, 12)
    _hlimb(bm_, (0, .50, .004), (0, .53, .004), .0105, 12)
    _hbox(bm_, 0, .090, .014, .0165, .095, .017)
    _hbox(bm_, 0, .165, -.044, .0105, .040, .010)
    _hlimb(bm_, (.012, .030, .024), (.058, .046, .016), .0042, 8)
    bmesh.ops.create_uvsphere(bm_, u_segments=10, v_segments=8, radius=.0085, matrix=Matrix.Translation((.060, .047, .016)))
    _hlimb(bm_, (0, .010, -.046), (0, .050, -.046), .0030, 8)
    _hbox(bm_, 0, .86, .016, .0028, .005, .010)
    _hbox(bm_, 0, .175, .032, .003, .012, .007)
    bw.to_mesh(wood)
    bm_.to_mesh(metal)
    bw.free()
    bm_.free()
    ow = bpy.data.objects.new('Rifle', wood)
    om = bpy.data.objects.new('Rifle.metal', metal)
    ow.data.materials.append(_wood_mat())
    om.data.materials.append(_hmat('rifle_metal', (.07, .075, .08), .35, .9, (120, .05)))
    om.parent = ow
    for o in (ow, om):
        S.collection.objects.link(o)
        for p in o.data.polygons:
            p.use_smooth = True
    return ow


def rifle_matrix(rwrap, lwrap):
    """Ma trận đặt súng: tâm cổ cầm trùng tâm cuộn ngón phải, ốp lót tay trùng tâm cuộn ngón trái."""
    u = lwrap - rwrap
    vz = GRIP_L.z - GRIP_R.z
    yL = math.sqrt(max(1e-6, u.length ** 2 - vz ** 2))
    th = math.atan2(vz, yL)
    ey0 = u.normalized()
    ex0 = ey0.cross(Vector((0, 0, 1)))
    if ex0.length < 1e-4:
        ex0 = Vector((1, 0, 0))
    ex0.normalize()
    ez0 = ex0.cross(ey0)
    ey = math.cos(th) * ey0 - math.sin(th) * ez0
    ez = math.sin(th) * ey0 + math.cos(th) * ez0
    O = rwrap - (ex0 * GRIP_R.x + ey * GRIP_R.y + ez * GRIP_R.z)
    return Matrix(((ex0.x, ey.x, ez.x, O.x), (ex0.y, ey.y, ez.y, O.y), (ex0.z, ey.z, ez.z, O.z), (0, 0, 0, 1)))


def rifle_on_back(H, chest):
    """Súng đeo chéo sau lưng: báng ở hông phải, nòng chĩa lên qua vai trái (trong hệ khung xương)."""
    up = chest @ Vector((0, 0, 1))
    back = chest @ Vector((0, 1, 0))
    left = chest @ Vector((1, 0, 0))
    ey = (up * .80 + left * .55).normalized()        # trục dọc súng (báng -> nòng)
    ez = back.normalized()
    ex = ey.cross(ez).normalized()
    ez = ex.cross(ey)
    O = H['mixamorig:Spine1'] + back * .17 - ey * .32
    return Matrix(((ex.x, ey.x, ez.x, O.x), (ex.y, ey.y, ez.y, O.y), (ex.z, ey.z, ez.z, O.z), (0, 0, 0, 1)))


def _duck_low():
    """Khung thấp nhất của clip cúi né (dùng cho giật mình)."""
    if 'duck_low' not in _HC:
        dz = hclips()[0]['clips']['duck']['dz']
        _HC['duck_low'] = float(min(range(len(dz)), key=lambda i: dz[i]))
    return _HC['duck_low']


def build_spear():
    ow = bpy.data.objects.new('Spear', bpy.data.meshes.new('spear'))
    bm = bmesh.new()
    _hlimb(bm, (0, 0, -.90), (0, 0, 1.05), .014, 10)
    bm.to_mesh(ow.data)
    bm.free()
    ow.data.materials.append(_hmat('spear_wood', (.30, .19, .10), .6, 0., (40, .08)))
    tip = bpy.data.objects.new('Spear.tip', bpy.data.meshes.new('spear_tip'))
    bt = bmesh.new()
    bmesh.ops.create_cone(bt, cap_ends=True, segments=4, radius1=.034, radius2=.002, depth=.30, matrix=Matrix.Translation((0, 0, 1.20)))
    bt.to_mesh(tip.data)
    bt.free()
    tip.data.materials.append(_hmat('spear_iron', (.55, .56, .58), .35, .9))
    tip.parent = ow
    for o in (ow, tip):
        S.collection.objects.link(o)
    return ow


def build_flag(col, side=None):
    ow = bpy.data.objects.new('Flagpole', bpy.data.meshes.new('flagpole'))
    bm = bmesh.new()
    _hlimb(bm, (0, 0, -.90), (0, 0, 1.15), .014, 10)
    bm.to_mesh(ow.data)
    bm.free()
    ow.data.materials.append(_hmat('flag_wood', (.26, .17, .10), .6))
    fm = flag_mat(side)
    if fm:   # cờ thật của nước đó (flag_mat / flag_cloth ở life-blender.py): ngang 4:3 treo từ đỉnh cột
        cl = flag_cloth(fm, .02, 0, 1.08, .34, .255, amp=.016)
        cl.parent = ow
        S.collection.objects.link(ow)
        return ow
    cl = bpy.data.objects.new('Flag.cloth', bpy.data.meshes.new('flagcloth'))
    bc = bmesh.new()
    _hbox(bc, .27, 0, .78, .25, .006, .17)
    bc.to_mesh(cl.data)
    bc.free()
    c = tuple(int(col[i:i + 2], 16) / 255 for i in (0, 2, 4))
    cl.data.materials.append(_hmat('flag_cloth', tuple(x ** 2.2 for x in c), .9))
    cl.parent = ow
    for o in (ow, cl):
        S.collection.objects.link(o)
    return ow


def build_letter():
    o = bpy.data.objects.new('Letter', bpy.data.meshes.new('letter'))
    bm = bmesh.new()
    _hbox(bm, 0, 0, 0, .075, .004, .10)
    bm.to_mesh(o.data)
    bm.free()
    o.data.materials.append(_hmat('paper', (.80, .74, .60), .9))
    S.collection.objects.link(o)
    return o


# ---------------------------------------------------------------------------------------------------------- nhân vật
def _tint_node(mat, tint, boots=False):
    nt = mat.node_tree
    n = nt.nodes.get('MUSE_TINT')
    if not n:
        return
    col = tuple(int(tint[i:i + 2], 16) / 255 for i in (0, 2, 4))
    lin = tuple(c ** 2.2 for c in col)
    n.inputs['Color2'].default_value = (*lin, 1)


_CLOTH_AVG = {}


def _norm_cloth(nt, n):
    """Vân vải gốc của bộ áo có khi rất sẫm (com-lê xanh đen): nhân với màu quân phục sẽ thành khối đen.
    Chuẩn hoá độ sáng trung bình của vân về khoảng giữa trước khi nhân màu, để giữ nếp vải mà vẫn đúng màu áo."""
    try:
        img = next((x.image for x in nt.nodes if x.type == 'TEX_IMAGE' and x.image and 'diffuse' in x.image.name.lower()), None)
        lk = next((l for l in nt.links if l.to_node == n and l.to_socket.name == 'Color1'), None)
        if img is None or lk is None:
            return
        if img.name not in _CLOTH_AVG:
            import numpy as _np
            px = _np.empty(len(img.pixels), dtype=_np.float32)
            img.pixels.foreach_get(px)
            px = px.reshape(-1, 4)[::37]
            a = px[:, 3] > .5
            v = px[a, :3] if a.any() else px[:, :3]
            _CLOTH_AVG[img.name] = float((v * _np.array([.2126, .7152, .0722], dtype=_np.float32)).sum(1).mean())
        avg = _CLOTH_AVG[img.name]
        gain = max(1., min(5., .85 / max(avg, .02)))   # vân trung bình ~1 -> màu áo chính là màu quân phục
        if gain <= 1.05:
            return
        sc = nt.nodes.new('ShaderNodeVectorMath')
        sc.operation = 'SCALE'
        sc.inputs['Scale'].default_value = gain
        nt.links.new(lk.from_socket, sc.inputs[0])
        nt.links.new(sc.outputs['Vector'], n.inputs['Color1'])
    except Exception as _e:
        print('CLOTH_NORM_SKIP', _e, flush=True)


def _tint_suit(mat, top, pants, dirt=0.):
    nt = mat.node_tree
    n = nt.nodes.get('MUSE_TINT')
    if not n:
        return
    lt = tuple((int(top[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
    lp = tuple((int(pants[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sp = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sp.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = .80
    mr.inputs['From Max'].default_value = .90
    nt.links.new(sp.outputs['Z'], mr.inputs['Value'])
    mx = nt.nodes.new('ShaderNodeMixRGB')
    mx.inputs['Color1'].default_value = (*lp, 1)
    mx.inputs['Color2'].default_value = (*lt, 1)
    nt.links.new(mr.outputs['Result'], mx.inputs['Fac'])
    for l in list(nt.links):
        if l.to_node == n and l.to_socket.name == 'Color2':
            nt.links.remove(l)
    _norm_cloth(nt, n)
    out = mx.outputs['Color']
    if dirt > .02:                  # bùn bụi bám: nhiều ở ống quần / gấu áo, loang theo nhiễu, mỗi người một mức
        nz = nt.nodes.new('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = 9.
        nz.inputs['Detail'].default_value = 5.
        nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
        lo = nt.nodes.new('ShaderNodeMapRange')       # càng thấp càng bẩn
        lo.inputs['From Min'].default_value = .05
        lo.inputs['From Max'].default_value = 1.05
        lo.inputs['To Min'].default_value = 1.
        lo.inputs['To Max'].default_value = .30
        lo.clamp = True
        nt.links.new(sp.outputs['Z'], lo.inputs['Value'])
        nm = nt.nodes.new('ShaderNodeMapRange')
        nm.inputs['From Min'].default_value = .38
        nm.inputs['From Max'].default_value = .66
        nm.clamp = True
        nt.links.new(nz.outputs['Fac'], nm.inputs['Value'])
        km = nt.nodes.new('ShaderNodeMath')
        km.operation = 'MULTIPLY'
        km.inputs[2].default_value = 0.
        nt.links.new(nm.outputs['Result'], km.inputs[0])
        nt.links.new(lo.outputs['Result'], km.inputs[1])
        ks = nt.nodes.new('ShaderNodeMath')
        ks.operation = 'MULTIPLY'
        ks.inputs[1].default_value = min(1., dirt)
        nt.links.new(km.outputs[0], ks.inputs[0])
        dm = nt.nodes.new('ShaderNodeMixRGB')
        dm.inputs['Color2'].default_value = (.17, .125, .085, 1.)
        nt.links.new(ks.outputs[0], dm.inputs['Fac'])
        dm.inputs['Color1'].default_value = (1., 1., 1., 1.)
        mu = nt.nodes.new('ShaderNodeMixRGB')
        mu.blend_type = 'MULTIPLY'
        mu.inputs['Fac'].default_value = 1.
        nt.links.new(mx.outputs['Color'], mu.inputs['Color1'])
        nt.links.new(dm.outputs['Color'], mu.inputs['Color2'])
        out = mu.outputs['Color']
    nt.links.new(out, n.inputs['Color2'])


_USED = {}


def _civ_col(h, rng, amt=.10):
    """Màu áo quần dân thường lệch nhẹ mỗi người, và không quá tối (vân vải ảnh đã sẫm sẵn)."""
    c = [min(255, max(0, int(int(h[i:i + 2], 16) * (1 + rng.uniform(-amt, amt))))) for i in (0, 2, 4)]
    y = (.299 * c[0] + .587 * c[1] + .114 * c[2]) / 255
    if y < .30:
        t = min(.6, (.30 - y) / .5)
        c = [int(v * (1 - t) + 200 * t) for v in c]
    return '%02X%02X%02X' % tuple(c)


def hum_reset():
    _USED.clear()
    if globals().get('GEAR_OK'):
        gear_reset()


def _open_face(o, eyes):
    """Mũ hiệp sĩ có sẵn có thanh che mũi chạy dọc giữa mặt: dồn các đỉnh của thanh lên sát vành mũ (ngang trên lông mày)
    để mặt lộ rõ mà không thủng lỗ trên mũ. Tính ở tư thế nghỉ, mặt nhìn về -Y."""
    if o.get('muse_open'):
        return 0
    ev = [eyes.matrix_world @ v.co for v in eyes.data.vertices]
    if not ev or not o.data.vertices:
        return 0
    zn = max(v.z for v in ev) + .02
    yf = min(v.y for v in ev) + .06
    mw = o.matrix_world
    imw = mw.inverted()
    n = 0
    for v in o.data.vertices:
        w = mw @ v.co
        if w.z < zn and w.y < yf and abs(w.x) < .02:
            w.z = zn
            v.co = imw @ w
            n += 1
    o.data.update()
    o['muse_open'] = 1
    return n


class HumanActor:
    def __init__(self, data, seed):
        seed = stable(seed, data['id'], data['role'])
        rng = random.Random(seed)
        self.seed = seed
        self.role = data['role']
        self.keys = data['keys']
        self.fire_shift = data.get('fireShift')
        self.id = data['id']
        self.war = True
        self.side = 'b' if data.get('side') == 'b' else 'a'
        self.sz = 1.
        self.wd = 1.   # độ to ngang: người gầy, người vạm vỡ (chiều cao đã khác nhau theo mười thân người)
        used = _USED.setdefault(id(S), [])
        order = [c for c in HUM_IDS if c not in used] or HUM_IDS
        cid = order[seed % len(order)]
        used.append(cid)
        self.cid = cid
        with bpy.data.libraries.load(str(HUM / (cid + '.blend'))) as (a_, b_):
            b_.objects = list(a_.objects)
        objs = [o for o in b_.objects if o is not None]
        for o in objs:
            S.collection.objects.link(o)
        rig = next(o for o in objs if o.type == 'ARMATURE')
        base = bpy.data.objects.new(self.id, None)
        S.collection.objects.link(base)
        rig.parent = base
        rig.matrix_parent_inverse = Matrix.Identity(4)
        self.o = base
        self.rig = rig
        era = ERA or 'fiction'
        # mũ cổ / trung đại dùng mẫu mũ hiệp sĩ đã bỏ thanh che mũi (_open_face); mũ Corinth có sẵn che kín mặt nên không dùng nữa
        helmet = 'helmet_medieval' if era in ('ancient', 'medieval') else 'helmet_ww2'
        self.civ = self.role not in WAR_ROLES     # dân thường: áo thường, không mũ, không súng
        self.hs = {'child': .70, 'young_woman': .95, 'woman': .95, 'elder_woman': .93, 'elder_man': .97}.get(self.role, 1.) if self.civ else 1.   # trẻ con, phụ nữ, người già thấp hơn
        if era in ('ancient', 'fiction') and self.side == 'b':
            helmet = 'helmet_medieval'
        # trang bị theo nước / thời kỳ / vai (life-gear.py): mũ, thắt lưng, ba lô, súng riêng từng người, màu áo lệch nhẹ, màu da, dáng người
        kit = None
        g_rng = random.Random(seed ^ 0x5EED5)
        civ = self.civ   # dân thường (thư lại, người đưa tin, nông dân...): áo quần thường, không mũ sắt, không trang bị lính
        nat = SIDES[0 if self.side == 'a' else 1].get('id') if (len(SIDES) == 2 and ERA in ('ww2', 'vietnam')) else None
        if civ:
            helmet = 'none'
        elif GEAR_OK and ERA in ('ww2', 'vietnam'):
            try:
                kit = make_kit(nat, ERA, self.role, g_rng, str(T.get('weather') or ''))
            except Exception as _e:
                print('KIT_FAIL', _e, flush=True)
                kit = None
        elif GEAR_OK and ERA in ('ancient', 'fiction'):
            try:
                _sd = SIDES[0 if self.side == 'a' else 1] if len(SIDES) == 2 else {}
                kit = make_kit_ancient(_sd.get('name') or _sd.get('id') or '', 0 if self.side == 'a' else 1, self.role, g_rng, int(T.get('visualSeed') or 0) & 0xFFFF)
            except Exception as _e:
                print('KIT_FAIL', _e, flush=True)
                kit = None
        self.kit = kit
        if kit:
            self.wd = {'officer': .98, 'medic': .95}.get(self.role, 1.) * g_rng.uniform(.92, 1.10)
        if self.civ:
            helmet = 'none'
        if kit:
            if kit.get('ancient'):
                helmet = 'none'
            elif kit['head'] == 'm1':      # mũ M1 dùng mẫu có sẵn (có lưới ngụy trang thật); các mũ khác dựng riêng
                kit['head'] = 'm1_asset'
                helmet = 'helmet_ww2'
            else:
                helmet = 'none'
        c0, c1, c2 = (side_col(self.side, i_) for i_ in (0, 1, 2))
        if kit:     # cùng một phe nhưng không cùng một bộ: áo nhiều sắc (mới, bạc nắng, sẫm), quần khác áo, mức bẩn mỗi người một khác
            def _mixh(a, b, t):
                return '%02X%02X%02X' % tuple(int(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t) for i in (0, 2, 4))
            _r = g_rng.random()
            _top = c0 if _r < .40 else c2 if _r < .66 else _mixh(c0, 'D2D0C0', .34) if _r < .88 else _mixh(c0, '1E1E1E', .30)
            _pn = c1 if g_rng.random() < .55 else _mixh(c1, 'D2D0C0', .22) if g_rng.random() < .6 else _mixh(c0, c1, .5)
            top, pants = jitter(_top, g_rng, .24), jitter(_pn, g_rng, .22)

            def _lift(h, lo):           # vải nhân với vân ảnh vốn đã sẫm: màu quá tối thành khối đen dưới trời râm -> nâng lên tối thiểu
                y = (.299 * int(h[0:2], 16) + .587 * int(h[2:4], 16) + .114 * int(h[4:6], 16)) / 255
                return _mixh(h, 'C8C6B6', min(.7, (lo - y) / max(.05, .78 - y))) if y < lo else h
            hero = not str(data.get('id', '')).startswith('crowd')
            top, pants = _lift(top, .40 if hero else .33), _lift(pants, .36 if hero else .30)
            self.dirt = g_rng.uniform(.05, .95) * (.6 if hero else 1.)
        elif civ:
            old_era = era in ('ancient', 'medieval', 'fiction')
            tops = ('7A5A3A', '8C7B5A', '5E4B3A', '6B3A2E', '4E5A3A', '8A6E4A', 'A08A6A', '3F4A5A') if old_era else ('C8C2B0', '8A9AA8', '6E7A5A', 'A88E6A', '5A6A7A', 'D8D0BE', '7A4A3A')
            pns = ('4A3E30', '5A4A38', '3E3A34', '6A5A44') if old_era else ('3E3A34', '4A4A50', '5A4E3E', '2E3440')
            top, pants = _civ_col(g_rng.choice(tops), g_rng), _civ_col(g_rng.choice(pns), g_rng)
            self.dirt = g_rng.uniform(.05, .35)
        else:
            top, pants = c0, c1
            self.dirt = 0.
        bare = bool(not kit and self.role == 'officer' and era in ('ww2', 'vietnam'))
        drop_mats = []
        hairs = []
        capped = False
        body_obj = None
        eyes_o = next((o for o in objs if o.get('muse_part') == 'eyes' and o.type == 'MESH'), None)
        for o in list(objs):
            part = o.get('muse_part', '')
            if part == 'body':
                body_obj = o
            if part.startswith('helmet'):
                if (part != helmet) or bare:   # bỏ hẳn mũ không dùng để đỡ tốn RAM
                    me_ = o.data
                    drop_mats.extend(sl.material for sl in o.material_slots if sl.material)
                    bpy.data.objects.remove(o, do_unlink=True)
                    if me_.users == 0:
                        bpy.data.meshes.remove(me_)
                    continue
                if kit and GEAR_OK and part == 'helmet_ww2':
                    try:
                        helmet_tint(o, jitter(kit['head_col'] or '6A6C47', g_rng, .08))
                    except Exception as _e:
                        print('HELMET_TINT_FAIL', _e, flush=True)
                if part == 'helmet_medieval' and eyes_o is not None:
                    _open_face(o, eyes_o)
                o.hide_render = False   # file .blend để mũ ẩn sẵn: mũ được chọn phải hiện ra
                o.hide_viewport = False
                capped = True
                for md in o.modifiers:
                    if md.type == 'SUBSURF':   # mũ đã đủ mịn (34 nghìn đỉnh): chia thêm thì tốn bộ nhớ gấp nhiều lần
                        md.levels = 0
                        md.render_levels = 0
            if part == 'hair' and not bare:
                hairs.append(o)
            if o.type == 'MESH':
                for sl in o.material_slots:
                    if sl.material and sl.material.use_nodes:
                        if part == 'uniform':
                            _tint_suit(sl.material, top, pants, getattr(self, 'dirt', 0.))
                        elif part == 'boots':
                            _tint_node(sl.material, jitter('4A3A2C', g_rng, .12) if kit else '4A3A2C')
        if capped or (kit and kit['head'] not in ('m1_asset', 'bare')):   # tóc xuyên qua mũ nên giấu đi khi có mũ
            for h_ in hairs:
                h_.hide_render = True
        if GEAR_OK:
            try:
                skin_detail([body_obj])
            except Exception as _e:
                print('SKIN_DETAIL_FAIL', _e, flush=True)
        if GEAR_OK and data.get('skin'):
            try:
                skin_tint([body_obj], str(data.get('skin')))
            except Exception as _e:
                print('SKIN_FAIL', _e, flush=True)
        fit = head_fit(body_obj) if (kit and body_obj is not None) else (0., 0.)
        self.gear = []
        if kit and GEAR_OK:
            try:
                kk = rig.data.bones['mixamorig:Hips'].head_local.z / .941
                if kit.get('ancient'):
                    self.gear = ancient_attach(rig, kit, g_rng, kk, fit, tunic=side_col(self.side, 0), trim=side_col(self.side, 2))
                else:
                    self.gear = gear_attach(rig, kit, g_rng, kk, fit)
            except Exception as _e:
                print('GEAR_FAIL', _e, flush=True)
        drop_imgs = []
        for mt in drop_mats:
            if mt.users == 0:
                if mt.use_nodes:
                    drop_imgs.extend(n.image for n in mt.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image)
                bpy.data.materials.remove(mt)
        for im in set(drop_imgs):
            if im.users == 0:
                bpy.data.images.remove(im)
        self.hr = HRig(rig)
        eye = self.hr.eye
        self.hd = type('HD', (), {'location': Vector((0, 0, eye))})()
        self.props = {}
        self.flash = None
        self.rifle = None
        if kit and GEAR_OK:
            try:
                if kit.get('ancient'):
                    self.rifle = build_arm(kit['arm'], g_rng, side_col(self.side, 0))
                else:
                    self.rifle = build_gun(kit['gun'], g_rng)
            except Exception as _e:
                print('GUN_FAIL', kit.get('gun'), _e, flush=True)
        if self.rifle is None:
            self.rifle = build_rifle()
        mz = float(self.rifle.get('muzzle', .86)) + .04
        self.spear = None
        if kit and kit.get('ancient') and GEAR_OK:
            try:
                self.spear = build_arm(kit['arm'] if kit['arm'] in ('spear', 'pike', 'halberd', 'staff') else 'spear', g_rng, side_col(self.side, 0), pole=True)
            except Exception as _e:
                print('POLE_FAIL', _e, flush=True)
        if self.spear is None:
            self.spear = build_spear()
        self.ancient = bool(kit and kit.get('ancient'))
        self.flag = build_flag(side_col(self.side, 0), self.side)
        self.letter = build_letter()
        for o in (self.rifle, self.spear, self.flag, self.letter):
            o.parent = base
            o.matrix_parent_inverse = Matrix.Identity(4)
            o.hide_render = True
            for c in o.children:
                c.hide_render = True
        rg = self.rifle
        f1 = glow((0, mz, .004), (.05, .15, .05), 'FFC76B', 60.)
        f2 = glow((0, mz + .13, .004), (.02, .24, .02), 'FFF1C4', 90.)
        lamp = point_light('muzzle ' + self.id, (0, mz + .05, .004), 0., (1, .72, .38), .12)
        puffs = [ball((0, mz, .004), (.04, .04, .04), '8C8984') for _ in range(3)]
        for pf in puffs:
            pf.data.materials.clear()
            pf.data.materials.append(smoke_mat('4A4640', 'A7A29A') if 'smoke_mat' in globals() else bpy.data.materials.new('puff'))
            pf.visible_shadow = False
        for o in (f1, f2, lamp, *puffs):
            o.parent = rg
            o.matrix_parent_inverse = Matrix.Identity(4)
        for o in (f1, f2, *puffs):
            o.hide_render = True
        self.flash = (f1, f2, lamp, puffs)
        self.mz = mz
        self.tempo = random.Random(seed ^ 0x7E3).uniform(.88, 1.12)        # nhịp riêng: người chạy nhanh, người chậm
        self.react = random.Random(seed ^ 0x1D2).uniform(.08, .32)        # thời gian phản xạ khi pháo nổ
        self.nerve = random.Random(seed ^ 0x4C1).uniform(.55, 1.)          # mức giật mình
        self.grenade = None
        if any(k_.get('pose') == 'throw_grenade' for k_ in self.keys):
            self.grenade = ball((0, 0, 0), (.035, .035, .045), '3E4A2E' if not self.ancient else '6E6A60')
            self.grenade.parent = base
            self.grenade.matrix_parent_inverse = Matrix.Identity(4)
            self.grenade.hide_render = True
        self.applied = None
        self.from_ = None
        self.key_i = -1

    def fire_clock(self, local):
        shift = self.fire_shift if self.fire_shift is not None else (self.seed % 11) * .17   # fireShift do life-war-sound.cjs tính, để tiếng súng khớp lượt bắn
        t = (local + shift) % 1.9
        kick = 0.
        flash = False
        ages = []
        for sh in (0., .2, .4):
            a = t - sh
            if a >= 0:
                kick = max(kick, math.exp(-a / .06))
                if a < .075:
                    flash = True
                if a < 1.0:
                    ages.append(a)
        return kick, flash, ages

    def pose_frame(self, clip, fr):
        """Đặt người vào khung fr của clip (không theo kịch bản), súng theo hai tay hoặc đeo sau lưng: dùng để nướng lính ở nền."""
        spec = {'clip': clip, 'fr': fr, 'arms': (None, None), 'curl': (85., 85.), 'dz': 0.}
        if clip in PRONE_CLIPS:
            spec['arms'] = _prone_arms(math.sin(fr / clip_len(clip) * math.tau) if clip == 'crawl_low' else 0.)
        basis, hips, H, W, chest = self.hr.solve(spec)
        self.hr.apply(basis, hips)
        self.applied = (basis, hips)
        self.o.location = (0., 0., 0.)
        self.o.rotation_euler.z = 0.
        self.o.scale = (self.wd * self.hs, self.wd * self.hs, self.hs)
        rb = self.rig.matrix_basis
        for ob in (self.spear, self.flag, self.letter):
            ob.hide_render = True
            for c in ob.children:
                c.hide_render = True
        M = rifle_on_back(H, chest) if clip in BACK_CLIPS else rifle_matrix(self.wrap(H, 'Right'), self.wrap(H, 'Left'))
        self.rifle.matrix_basis = rb @ M
        self.rifle.hide_render = False
        for c in self.rifle.children:
            c.hide_render = False
        if self.flash:
            f1, f2, lamp, puffs = self.flash
            for o in (f1, f2, *puffs):
                o.hide_render = True
        return H

    def flinch(self, local, px, py):
        """Độ cúi (0..1) khi có quả nổ gần: chậm self.react giây, mạnh theo khoảng cách và cỡ nổ."""
        bat = globals().get('BAT') or {}
        w = 0.
        for b_ in bat.get('booms') or ():
            age = local - b_.t0 - self.react
            if age < 0 or age > 1.3:
                continue
            d = math.hypot(b_.pos.x - px, b_.pos.y - py)
            reach = 26. * b_.size
            if d > reach:
                continue
            env = math.sin(min(1., age / .22) * math.pi / 2) if age < .22 else max(0., 1. - (age - .22) / 1.08) ** 1.6
            w = max(w, env * self.nerve * (1. - d / reach) ** .5)
        return min(1., w)

    def grenade_update(self, spec, H, rb):
        """Lựu đạn: trong tay phải tới lúc rời tay, rồi bay vòng cung về phía trước (hệ gốc người: phía trước là -Y)."""
        g = self.grenade
        if g is None:
            return
        if spec.get('clip') != 'throw':
            g.hide_render = True
            return
        n = clip_len('throw')
        u = spec['fr'] / n
        hand = rb @ self.wrap(H, 'Right')
        if u < THROW_RELEASE:
            g.hide_render = u < .12
            g.location = hand          # chỉ đổi vị trí: giữ nguyên cỡ quả lựu đạn (matrix_basis sẽ xoá mất tỉ lệ)
            self._gstart = hand.copy()
            return
        p0 = getattr(self, '_gstart', None) or hand
        t = (u - THROW_RELEASE) * n / 30.
        g.location = (p0.x, p0.y - 13. * t, p0.z + 6.5 * t - 4.9 * t * t)
        g.rotation_euler = (t * 14., t * 9., 0.)       # lựu đạn xoay lộn khi bay
        g.hide_render = t > 1.2

    def wrap(self, H, side):
        pts = [H['mixamorig:%sHand%s%d' % (side, f, k)] for f in FINGERS for k in (1, 2, 3)] + [H['mixamorig:%sHandThumb%d' % (side, k)] for k in (1, 2, 3)]
        return sum(pts, Vector()) / len(pts)

    def update(self, local, p, dur, slots, other, env, scene):
        keys = self.keys
        i = max(j for j, k in enumerate(keys) if j == 0 or k['f'] <= p)
        k = keys[i]
        prior = keys[max(0, i - 1)]
        xy = slots[k['at']][:2]
        orig = slots[prior['at']][:2]
        pose = k['pose']
        if not HAVE_CMU and (pose in MOTION or pose in ONCE or pose in STILL):   # clips.json cũ: dùng tư thế gần nhất
            pose = 'walk_rifle' if is_move(pose) else 'aim_rifle' if pose in FIRES else 'crouch' if pose in ('crawl', 'crawl_high', 'roll', 'hit_dirt', 'prone_aim', 'duck') else 'hold_rifle'
        duration = min(3.4 if pose.startswith('walk') else 6., max(.35, math.dist(xy, orig) / move_speed(pose)))
        elapsed = max(0., (p - k['f']) * dur)
        moving = is_move(pose) and i > 0 and xy != orig and elapsed < duration
        if moving:
            u = elapsed / duration
            u = u * u * (3 - 2 * u)
            px, py = [a + (b - a) * u for a, b in zip(orig, xy)]
        else:
            px, py = xy
        sit = (pose.startswith('sit') or pose in ('offer_seated', 'hold_menu')) and slots[k['at']][2]
        self.o.location = (px, py, 0.)
        self.o.scale = (self.wd * self.hs, self.wd * self.hs, self.hs)
        target = other.get(k.get('look'))
        if not target:
            target = (px + .38 * (1 if px < 0 else -1), py - 1.8)
        dx, dy = target[0] - px, target[1] - py
        yaw = math.atan2(dx, -dy)
        if moving:
            yaw = math.atan2(xy[0] - orig[0], orig[1] - xy[1])
            if pose == 'roll':        # lăn ngang: thân nằm vuông góc với hướng lăn
                yaw -= math.pi / 2
        yaw = max(-1.16, min(1.16, yaw)) if not (moving and pose in MOVE_SPEED) else yaw
        u0 = min(1., elapsed / .38)
        bl0 = u0 * u0 * (3 - 2 * u0)
        ay = aim_dir(self.id, self.side, px, py, other)
        now_aim = pose in AIMS
        was_aim = i > 0 and prior['pose'] in AIMS
        if now_aim:
            yaw = ay if was_aim else yaw + (ay - yaw) * bl0
        elif was_aim and bl0 < 1.:
            yaw = ay + (yaw - ay) * bl0
        self.o.rotation_euler.z = yaw
        speaks = any(c['t0'] <= scene['t0'] + local < c['t1'] and (not c.get('says') and self.id == 'me' or c.get('says') == self.id) for c in scene.get('captions', []))
        talk = 0.
        if speaks:
            if env:
                idx = int((scene['t0'] + local - env['t0']) * env['fps'])
                if 0 <= idx < len(env['v']):
                    talk = env['v'][idx]
            else:
                talk = .23 + .17 * math.sin(local * 24)
        hold = k.get('hold') or hold_of(pose)
        phase = (local * 31. / 1.6) % 31.
        if pose in ('crouch', 'kneel') and not hold and ERA in ('ww2', 'vietnam'):
            hold = 'rifle'
        spec = hu_spec(pose, hold, moving, local, phase, talk, speaks, elapsed=elapsed, tempo=self.tempo)
        if pose.startswith('walk') and not moving and not hold:
            pass
        look = (.04 * math.sin(local * 1.3 + self.seed % 5) + (.06 * talk), .10 * math.sin(local * .7 + self.seed % 7) * 0 + .05 * math.sin(local * 2 + self.seed % 3) * talk)
        spec['look'] = (look[0], look[1])
        if pose in FIRES:
            kick, flash_on, ages = self.fire_clock(local)
            spec['dz'] = spec.get('dz', 0.) - .004 * kick
        else:
            kick, flash_on, ages = 0., False, []
        cur = self.hr.solve(spec)
        # giật mình cúi người khi đạn pháo nổ gần (mỗi người phản xạ nhanh chậm khác nhau); người đang nằm thì không
        fl = 0. if spec.get('clip') in PRONE_CLIPS + ('prone_down', 'prone_up', 'roll_side', 'crawl_high', 'duck', 'throw', 'plant', 'fall_back', 'reload') else self.flinch(local, px, py)
        if fl > .02 and HAVE_CMU:
            dk = {'clip': 'duck', 'fr': _duck_low(), 'arms': spec.get('arms', (None, None)), 'curl': spec.get('curl', (85., 85.)), 'dz': spec.get('dz', 0.)}
            low = self.hr.solve(dk)
            b_, h_ = _blend((cur[0], cur[1]), (low[0], low[1]), fl * .8)
            cur = (b_, h_) + tuple(low[2:] if fl > .5 else cur[2:])
        blend = 1.
        if i > 0:
            u = min(1., elapsed / .38)
            blend = u * u * (3 - 2 * u)
        if i != self.key_i:
            self.from_ = self.applied
            self.key_i = i
        if blend < 1. and self.from_ is not None:
            bas, hips = _blend(self.from_, (cur[0], cur[1]), blend)
        else:
            bas, hips = cur[0], cur[1]
        self.hr.apply(bas, hips)
        self.applied = (bas, hips)
        H = cur[2]
        chest = cur[4]
        if fl > .02 or (blend < 1. and self.from_ is not None):
            H, _w, chest = self.hr.fk(bas, hips)
        # vị trí mắt và hướng nhìn thật (cho góc máy qua ống ngắm / qua vai)
        hh = self.rig.matrix_basis @ (H['mixamorig:Head'] + Vector((0, -.085, .095)))
        cy_, sy_ = math.cos(yaw), math.sin(yaw)
        hh = Vector((hh.x * self.wd * self.hs, hh.y * self.wd * self.hs, hh.z * self.hs))
        self.eye_w = Vector((px + cy_ * hh.x - sy_ * hh.y, py + sy_ * hh.x + cy_ * hh.y, hh.z))
        self.face = Vector((math.sin(yaw), -math.cos(yaw), 0.))
        self.pose_now = pose
        # chiều cao khi ngồi
        self.o.location.z = 0.
        rb = self.rig.matrix_basis
        for ob in (self.rifle, self.spear, self.flag, self.letter):
            ob.hide_render = True
            for c in ob.children:
                c.hide_render = True
        show = None
        if hold == 'rifle' or pose in AIMS:
            show = self.rifle
            if spec.get('clip') in BACK_CLIPS:      # ném lựu đạn, bò bằng tay và gối: súng đeo chéo sau lưng
                M = rifle_on_back(H, chest)
            else:
                M = rifle_matrix(self.wrap(H, 'Right'), self.wrap(H, 'Left'))
            if pose in FIRES:
                M = M @ Matrix.Translation((0, -.05 * kick, 0))
            show.matrix_basis = rb @ M
        elif hold in ('spear', 'flag') or 'spear' in pose or 'flag' in pose:
            ob = self.flag if hold == 'flag' or 'flag' in pose else self.spear
            ax = (chest @ Vector((0, -.10, 1))).normalized()
            xa = ax.cross(Vector((0, 1, 0)))
            xa.normalize()
            ya = ax.cross(xa)
            c = self.wrap(H, 'Right')
            ob.matrix_basis = rb @ Matrix(((xa.x, ya.x, ax.x, c.x), (xa.y, ya.y, ax.y, c.y), (xa.z, ya.z, ax.z, c.z), (0, 0, 0, 1)))
            show = ob
        elif hold in ('letter', 'photo') or 'letter' in pose:
            c = (self.wrap(H, 'Right') + self.wrap(H, 'Left')) * .5
            c = c + Vector((0, -.05, .02))
            show = self.letter
            show.matrix_basis = rb @ Matrix.Translation(c) @ Matrix.Rotation(-.25, 4, 'X')
        self.grenade_update(spec, H, rb)
        if show is not None:
            show.hide_render = False
            for c_ in show.children:
                c_.hide_render = False
        if self.flash:
            f1, f2, lamp, puffs = self.flash
            on = pose in FIRES and flash_on and show is self.rifle and not self.ancient and spec.get('clip') not in BACK_CLIPS
            f1.hide_render = f2.hide_render = not on
            lamp.data.energy = 260. if on else 0.
            for n, o in enumerate(puffs):
                a = ages[-1 - n] if pose in FIRES and n < len(ages) else None
                if a is None or show is not self.rifle or self.ancient:
                    o.hide_render = True
                    continue
                r = (.03 + .17 * a) * (1. if a < .7 else max(0., (1. - a) / .3))
                o.hide_render = r < .01
                o.scale = (r, r, r)
                o.location = (0, self.mz + .05 * a, .004 + .75 * a)
        return px, py
