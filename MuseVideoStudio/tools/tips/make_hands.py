"""Cuts posed hands (grips for tools) out of the MakeHuman model that ships with Muse (CC0) and writes one GLB per pose.

Frame of every exported hand (Blender axes): wrist at the origin, +X toward the fingers, +Z out of the back of the hand.
Usage: python3 make_hands.py <h01.blend> <skin.jpg> <out_dir>
"""
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from scipy.optimize import least_squares

BLEND, SKIN, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
FINGERS = ['Index', 'Middle', 'Ring', 'Pinky']


def open_model():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    return bpy.data.objects['Human'], bpy.data.objects['Human.rig']


class Hand:
    """Forward kinematics of one hand in numpy, so that the solver can try thousands of poses quickly."""

    def __init__(self, rig, side):
        self.side = side
        self.sign = 1 if side == 'Right' else -1      # curl is +Z on the right hand, -Z on the left
        bones = rig.data.bones
        self.name = lambda f, i: f'mixamorig:{side}Hand{f}{i}'
        root = bones[f'mixamorig:{side}Hand']
        self.wrist = np.array(root.head_local)
        x = np.array(bones[self.name('Middle', 1)].head_local) - self.wrist
        x /= np.linalg.norm(x)
        z = np.array([0.0, 0.0, 1.0])
        z -= x * z.dot(x)
        z /= np.linalg.norm(z)
        y = np.cross(z, x)
        self.R = np.stack([x, y, z], axis=1)           # hand frame -> armature
        self.thumb = self.sign                          # thumb side along the hand frame's Y
        self.chain = {}
        for f in FINGERS + ['Thumb']:
            parent = np.array(root.matrix_local)
            rest = []
            for i in (1, 2, 3):
                b = bones[self.name(f, i)]
                m = np.array(b.matrix_local)
                rest.append((np.linalg.inv(parent) @ m, b.length))
                parent = m
            self.chain[f] = (np.array(root.matrix_local), rest)

    def local(self, p):
        return self.R.T @ (p - self.wrist)

    def joints(self, finger, angles):
        """angles: three Euler triples. Returns [head1, head2, head3, tip] in the hand frame."""
        base, rest = self.chain[finger]
        m = base.copy()
        pts = []
        for (rel, length), a in zip(rest, angles):
            r = np.eye(4)
            r[:3, :3] = np.array(Euler(a, 'XYZ').to_matrix())
            m = m @ rel @ r
            pts.append(self.local(m[:3, 3]))
        pts.append(self.local((m @ np.array([0, length, 0, 1.0]))[:3]))
        return pts


def rad(*deg):
    return [math.radians(d) for d in deg]


def finger_angles(h, p):
    """p = (spread, curl1, curl2, curl3) in degrees."""
    s = h.sign
    return [rad(p[0], 0, s * p[1]), rad(0, 0, s * p[2]), rad(0, 0, s * p[3])]


def thumb_angles(h, p):
    """p = (x1, y1, z1, x2, z2, x3, z3) in degrees, mirrored for the left hand."""
    s = h.sign
    return [rad(p[0], s * p[1], s * p[2]), rad(p[3], 0, s * p[4]), rad(p[5], 0, s * p[6])]


F_LO, F_HI = [-12, -10, 0, 0], [12, 95, 105, 75]
T_LO, T_HI = [-70, -50, -70, -55, -55, -65, -55], [35, 50, 35, 8, 8, 8, 8]


def solve(h, finger, targets, rest_pose, keep=0.00035, extra=None):
    """targets: list of (joint index 0..3, kind, value, weight). Small pull toward rest_pose keeps it natural."""
    thumb = finger == 'Thumb'
    lo, hi = np.array(T_LO if thumb else F_LO, float), np.array(T_HI if thumb else F_HI, float)
    rest_pose = np.clip(np.array(rest_pose, float), lo + 0.01, hi - 0.01)
    make = thumb_angles if thumb else finger_angles

    def cost(p):
        pts = h.joints(finger, make(h, p))
        out = []
        for j, kind, value, w in targets:
            if kind == 'point':
                out += list((pts[j] - value) * w)
            elif kind == 'axis':                         # distance to a line (handle) must equal the radius
                c, d, radius = value
                v = pts[j] - c
                out.append((np.linalg.norm(v - d * v.dot(d)) - radius) * w)
        out += list((p - rest_pose) * keep * 0.1)
        return np.array(out)

    best = None
    for start in (rest_pose, (lo + hi) / 2):
        r = least_squares(cost, np.clip(start, lo + 0.01, hi - 0.01), bounds=(lo, hi))
        if best is None or r.cost < best.cost:
            best = r
    return best.x


def poses(h):
    t = h.thumb
    v = lambda x, y, z: np.array([x, y * t, z], float)     # y is measured toward the thumb
    out, meta = {}, {}

    # power grip: a handle lying across the palm, fingers wrapped around it
    c, d, r = v(0.082, 0.0, -0.030), v(0.06, 1.0, 0.0), 0.0165
    d = d / np.linalg.norm(d)
    fr = {'Index': 0.0095, 'Middle': 0.0095, 'Ring': 0.009, 'Pinky': 0.008}
    g = {}
    for f in FINGERS:
        axis = (c, d, r + fr[f])
        g[f] = solve(h, f, [(2, 'axis', axis, 1.0), (3, 'axis', axis, 1.2),
                            (3, 'point', v(0.060, {'Index': 0.022, 'Middle': 0.002, 'Ring': -0.018, 'Pinky': -0.034}[f], -0.040), 0.45)],
                     [0, 65, 80, 45])
    g['Thumb'] = solve(h, 'Thumb', [(3, 'point', v(0.078, 0.022, -0.056), 1.0), (2, 'point', v(0.062, 0.042, -0.046), 0.6)], [-25, 0, -25, -15, -15, -20, -10])
    out['grip'], meta['grip'] = g, {'axisPoint': list(c), 'axisDir': list(d), 'radius': r}

    # tripod grip on a pencil: the pencil runs from its point back over the web of the thumb
    tip, web = v(0.152, 0.030, -0.078), v(0.058, 0.040, 0.008)
    axis_dir = (web - tip) / np.linalg.norm(web - tip)
    grip_at = tip + axis_dir * 0.042

    def around(direction, dist):
        n = direction - axis_dir * direction.dot(axis_dir)
        return grip_at + n / np.linalg.norm(n) * dist

    p = {}
    p['Index'] = solve(h, 'Index', [(3, 'point', around(v(0.0, -0.1, 1.0), 0.012), 1.0)], [0, 25, 35, 15])
    p['Middle'] = solve(h, 'Middle', [(3, 'point', around(v(0.4, -1.0, -0.5), 0.012) + axis_dir * 0.004, 1.0)], [0, 45, 45, 25])
    p['Ring'] = np.array([0, 55, 70, 40.0])
    p['Pinky'] = np.array([3, 60, 75, 45.0])
    p['Thumb'] = solve(h, 'Thumb', [(3, 'point', around(v(0.0, 1.0, -0.2), 0.012), 1.0)], [-25, 0, -20, -10, -10, -10, -5])
    out['pencil'], meta['pencil'] = p, {'tip': list(tip), 'dir': list(axis_dir), 'grip': list(grip_at)}

    # pinch: thumb and index meet around something small (a nail, a pin, a string)
    pt = v(0.128, 0.036, -0.058)
    q = {}
    q['Index'] = solve(h, 'Index', [(3, 'point', pt + v(0, -0.006, 0.004), 1.0)], [0, 35, 45, 20])
    q['Thumb'] = solve(h, 'Thumb', [(3, 'point', pt + v(0, 0.006, -0.004), 1.0)], [-25, 0, -20, -10, -10, -10, -5])
    q['Middle'] = np.array([0, 30, 45, 25.0])
    q['Ring'] = np.array([0, 40, 55, 30.0])
    q['Pinky'] = np.array([3, 48, 60, 35.0])
    out['pinch'], meta['pinch'] = q, {'point': list(pt)}

    # open hand resting on the wood to hold it
    s = {f: np.array(a, float) for f, a in zip(FINGERS, ([-3, 8, 14, 8], [0, 10, 16, 10], [2, 12, 18, 12], [6, 14, 20, 12]))}
    s['Thumb'] = np.array([-8, 0, 8, -6, 0, -10, 0.0])
    out['press'] = s
    pads = [h.joints(f, finger_angles(h, s[f]))[3] for f in FINGERS]
    meta['press'] = {'pads': [list(x) for x in pads], 'low': float(min(x[2] for x in pads))}
    return out, meta


def export(side, name, angles):
    human, rig = open_model()
    h = Hand(rig, side)
    for pb in rig.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
    for f, p in angles.items():
        make = thumb_angles if f == 'Thumb' else finger_angles
        for i, a in enumerate(make(h, p), 1):
            rig.pose.bones[h.name(f, i)].rotation_euler = a

    # which vertices belong to this hand and forearm, judged in the rest shape
    groups = {g.index: g.name for g in human.vertex_groups}
    wanted = {g for g, n in groups.items() if n.startswith(f'mixamorig:{side}Hand') or n == f'mixamorig:{side}ForeArm'}
    body = next(g for g, n in groups.items() if n == 'body')
    deform = {g for g, n in groups.items() if n.startswith('mixamorig:')}
    keep = []
    for vert in human.data.vertices:
        weights = {g.group: g.weight for g in vert.groups}
        x = h.local(np.array(vert.co))[0]
        # the armature normalises the bone weights (palm vertices carry only 0.2), so compare shares, not sums
        total = sum(w for g, w in weights.items() if g in deform)
        keep.append(body in weights and total > 0 and sum(weights.get(g, 0) for g in wanted) / total > 0.5 and x > -0.215)
    flag = human.vertex_groups.new(name='tipkeep')
    flag.add([i for i, k in enumerate(keep) if k], 1.0, 'REPLACE')

    for m in list(human.modifiers):
        if m.type != 'ARMATURE':
            human.modifiers.remove(m)
    mask = human.modifiers.new('keep', 'MASK')
    mask.vertex_group = 'tipkeep'
    sub = human.modifiers.new('smooth', 'SUBSURF')
    sub.levels = sub.render_levels = 2

    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(human.evaluated_get(depsgraph), depsgraph=depsgraph)

    # armature space -> hand frame
    R = Matrix(h.R.T.tolist()).to_4x4()
    mesh.transform(R @ Matrix.Translation(-Vector(h.wrist)))
    nails = [i for i, m in enumerate(mesh.materials) if m and 'fingernails' in m.name]
    skin = bpy.data.materials.new('skin')
    skin.use_nodes = True
    bsdf = skin.node_tree.nodes['Principled BSDF']
    tex = skin.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(SKIN)
    skin.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.55
    nail = skin.copy()
    nail.name = 'nail'
    nail.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.28
    index = [1 if p.material_index in nails else 0 for p in mesh.polygons]
    mesh.materials.clear()
    mesh.materials.append(skin)
    mesh.materials.append(nail)
    for p, i in zip(mesh.polygons, index):
        p.material_index = i
        p.use_smooth = True

    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    obj = bpy.data.objects.new(f'{name}-{side.lower()}', mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/{name}-{side.lower()}.glb', export_format='GLB', export_image_format='NONE',
                              export_skins=False, export_animations=False, export_apply=True)
    return len(mesh.vertices)


def main():
    info = {}
    for side in ('Right', 'Left'):
        _, rig = open_model()
        h = Hand(rig, side)
        all_poses, meta = poses(h)
        for name, angles in all_poses.items():
            n = export(side, name, angles)
            print(side, name, n, 'vertices', flush=True)
        # positions are written in glTF axes (Y up): (x, y, z) Blender -> (x, z, -y)
        def conv(x):
            if isinstance(x, list) and len(x) == 3 and all(isinstance(a, (int, float)) for a in x):
                return [round(float(x[0]), 4), round(float(x[2]), 4), round(float(-x[1]), 4)]
            if isinstance(x, list):
                return [conv(a) for a in x]
            if isinstance(x, dict):
                return {k: conv(v) for k, v in x.items()}
            return round(float(x), 4)
        plain = json.loads(json.dumps(meta, default=float))
        info[side.lower()] = conv(plain)
    with open(f'{OUT}/hands.json', 'w') as fh:
        json.dump(info, fh)


main()
