"""Hand, pen, saws and other tools."""
import json
import math
import os
import numpy as np

from scene import (HERE, Mesh, merge, material, mat, lathe, rod, disc, prism, box, rot_x, rot_y, rot_z, srgb,
                   PAINT, METAL, MATTE, SKIN, PLASTER, WOOD, SMOOTH, NO_SHADOW)
from look import LOOK
from scanhand import ScanHand, skin_texture
from scene import texture, VERT

_hand = None
_cache = {}


_skin_size = 2048
GLOVES = os.environ.get("TIPS_HANDS", "glove") != "skin"      # work gloves and a shirt sleeve


def grain_photo():
    from film import grain_map
    return grain_map()


def setup_materials():
    material("skin", SKIN, (1.0, 1.0, 1.0), tex=texture(skin_texture(_skin_size)))
    material("sleeve", PLASTER, srgb(*LOOK["sleeve"]), fiber=0.05, pore=0.50, rough=0.9, f0=0.0)      # woven work shirt
    material("cuff", PLASTER, srgb(*LOOK["cuff"]), fiber=0.04, pore=0.50, rough=0.9, f0=0.0)
    material("glove", PLASTER, srgb(*LOOK["glove"]), fiber=0.02, pore=0.22, rough=0.75, f0=0.01)
    material("glove_grip", PAINT, srgb(62, 66, 74), rough=0.6, f0=0.03)
    material("glove_band", PAINT, srgb(46, 48, 54), rough=0.75, f0=0.02)
    material("pen_body", PAINT, srgb(74, 80, 90), rough=0.30, f0=0.05)
    material("pen_grip", PAINT, srgb(38, 40, 45), rough=0.55, f0=0.04)
    material("pen_cap", PAINT, srgb(20, 36, 70), rough=0.25, f0=0.05)
    material("pen_band", PAINT, srgb(232, 232, 228), rough=0.35, f0=0.04)
    material("steel", METAL, (0.62, 0.63, 0.65), rough=0.28)
    material("steel_dark", METAL, (0.30, 0.31, 0.33), rough=0.38)
    material("brass", METAL, (0.93, 0.70, 0.34), rough=0.26)
    material("graphite", MATTE, srgb(34, 33, 36), rough=0.55, f0=0.03)
    material("red_ink", MATTE, srgb(196, 44, 38), rough=0.6, f0=0.02)
    material("tool_handle", WOOD, srgb(150, 92, 46), srgb(100, 56, 26), spacing=0.7, warp=0.8, fiber=0.6, pore=0.15,
             rough=0.28, f0=0.05, pith_v=9.0, pith_w=-14.0, seed=11.0, detail=grain_photo(), detail_k=1.8)
    material("tool_red", PAINT, srgb(170, 44, 36), rough=0.3, f0=0.05)
    material("tool_black", PAINT, srgb(30, 30, 32), rough=0.42, f0=0.045)
    material("nail_steel", METAL, srgb(128, 130, 136), rough=0.34)
    material("tool_yellow", PAINT, srgb(236, 176, 30), rough=0.32, f0=0.05)


def hand():
    global _hand
    if _hand is None:
        _hand = ScanHand()
    return _hand


def poses():
    return json.load(open(os.path.join(HERE, "poses_scan.json")))


def _smooth_normals(P, tris):
    fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
    vn = np.zeros_like(P)
    for k in range(3):
        np.add.at(vn, tris[:, k], fn)
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12
    return vn


def _sleeve(P, x_cut=-7.6, length=34.0, seg=40):
    """Rolled shirt sleeve that hides the end of the forearm."""
    near = P[(P[:, 0] > x_cut - 1.2) & (P[:, 0] < x_cut + 0.6)]
    cy = (near[:, 1].max() + near[:, 1].min()) / 2
    cz = (near[:, 2].max() + near[:, 2].min()) / 2
    ry = (near[:, 1].max() - near[:, 1].min()) / 2
    rz = (near[:, 2].max() - near[:, 2].min()) / 2
    ang = np.linspace(0, 2 * math.pi, seg + 1)
    meshes = []

    def band(profile, matid, wrinkle):
        Pl, Ll, Nl = [], [], []
        rings = []
        for s, grow in profile:
            w = wrinkle * (np.sin(ang * 5 + s * 1.7) * 0.5 + np.sin(ang * 3 - s * 2.9) * 0.5)
            y = cy + (ry + grow + w) * np.cos(ang)
            z = cz + (rz + grow + w) * np.sin(ang)
            rings.append(np.stack([np.full(seg + 1, x_cut - s), y, z], axis=1))
        for k in range(len(rings) - 1):
            a, b = rings[k], rings[k + 1]
            for i in range(seg):
                q = [a[i], a[i + 1], b[i + 1], b[i]]
                nn = []
                for j, pt in zip((i, i + 1, i + 1, i), q):
                    n = np.array([0.0, math.cos(ang[j]) / (ry + 0.5), math.sin(ang[j]) / (rz + 0.5)])
                    nn.append(n / np.linalg.norm(n))
                for t in ((0, 2, 1), (0, 3, 2)):
                    Pl.append([q[t[0]], q[t[1]], q[t[2]]])
                    Nl.append([nn[t[0]], nn[t[1]], nn[t[2]]])
        return Mesh(Pl, N=Nl, mat=matid, flags=SMOOTH)

    meshes.append(band([(-0.1, 0.02), (0.0, 0.55), (0.5, 0.75), (2.2, 0.8), (2.6, 0.55)], mat("cuff"), 0.04))
    prof = [(2.5, 0.45)] + [(2.6 + i * 2.2, 0.55 + 0.085 * i) for i in range(1, 15)] + [(length, 1.9)]
    meshes.append(band(prof, mat("sleeve"), 0.13))
    return merge(meshes)


ARM_RISE = 0.35


def _raise_arm(m, canon):
    """A forearm comes down to the work from the elbow: lift it, more the farther from the wrist."""
    d = np.clip(-canon[..., 0] - 4.0, 0.0, None)
    m.P[: len(d), :, 2] += ARM_RISE * d
    return m


def pen_mesh(tip, direction, length=13.0):
    prof = [(0.0, 0.001), (0.02, 0.055), (0.55, 0.085), (0.62, 0.17), (1.55, 0.40), (1.75, 0.50), (3.7, 0.50),
            (3.8, 0.55), (6.0, 0.55), (6.05, 0.56), (8.6, 0.56), (8.65, 0.55), (10.6, 0.55), (10.7, 0.60),
            (length - 0.15, 0.60), (length, 0.45), (length + 0.02, 0.001)]
    m = ["graphite", "graphite", "steel", "steel", "steel", "pen_grip", "pen_body", "pen_body", "pen_band", "pen_band",
         "pen_body", "pen_body", "pen_body", "pen_cap", "pen_cap", "pen_cap"]
    return lathe(prof, tip, direction, [mat(x) for x in m], seg=24)


def posed_hand(name):
    """Hand mesh (canonical frame) for a named pose, cached."""
    if name not in _cache:
        h = hand()
        entry = poses()[name]
        bones = {k: tuple(v) for k, v in entry["bones"].items()}
        P = h.positions(bones)
        tris = h.subdiv()[1]
        vn = _smooth_normals(P, tris)
        L = np.zeros((len(tris), 3, 3), np.float32)          # texel coordinates in the skin photograph
        L[..., 0] = h.uv_fine[..., 0] * _skin_size
        L[..., 1] = (1 - h.uv_fine[..., 1]) * _skin_size
        C = np.ones((len(P), 4), np.float32)
        C[:, :3] = h.shades()[:, None]
        C[:, 3] = h.nails()
        m = Mesh(P[tris], L=L, N=vn[tris], mat=mat("skin"), flags=SMOOTH, C=C[tris])
        if GLOVES:
            _dress(m, h, P, vn, tris)
        parts = [m]
        _cache[name] = (merge(parts), entry)
    return _cache[name]


def _dress(m, h, P, vn, tris):
    """A leather work glove, its ribbed cuff, then a shirt sleeve up the arm (chosen by place on the resting hand)."""
    rest = h.rest()
    rn = _smooth_normals(rest, tris)
    x = rest[:, 0]
    band = (x <= -0.6) & (x > -3.0)
    arm = x <= -3.0
    thick = np.where(arm, np.minimum(0.45 + 0.012 * (-3.0 - x), 0.9), np.where(band, 0.34, 0.10))
    cloth = P + vn * thick[:, None]                          # cloth sits proud of the skin, with a step at each hem
    m.P = cloth[tris].astype(np.float32)
    m.L = rest[tris].astype(np.float32)                      # weave fixed to the hand
    m.C[..., :] = 1.0
    cx = x[tris].mean(axis=1)
    palm = (rn[tris][..., 2].mean(axis=1) < -0.35) & (cx > -0.6)
    m.M[:] = mat("glove")
    m.M[palm] = mat("glove_grip")
    m.M[cx <= -0.6] = mat("glove_band")
    m.M[cx <= -3.0] = mat("sleeve")


def pen_hand(tip, yaw=2.35, lift=0.0, tilt=0.0, obj=900, name="pen"):
    """Right hand writing with a pen whose tip is at `tip` (world)."""
    if VERT:
        yaw += math.pi / 2                      # the arm still comes in from the lower right
    mesh, entry = posed_hand(name)
    t0 = np.array(entry["tip"], float)
    u = np.array(entry["dir"], float)
    pen = pen_mesh(t0, u)
    m = merge([mesh, pen.set(obj=1)])
    m.O[:] = np.where(m.O == 1, obj + 1, obj)
    R = rot_z(yaw) @ rot_y(tilt)
    target = np.array(tip, float) + np.array([0, 0, lift])
    return _raise_arm(m.xform(R, target - R @ t0), mesh.P)


def placed_hand(name, anchor, yaw=2.35, pitch=0.0, roll=0.0, obj=900):
    """Any other pose: `anchor` (world) receives the pose's contact point."""
    mesh, entry = posed_hand(name)
    a = np.array(entry["anchor"], float)
    R = rot_z(yaw) @ rot_y(pitch) @ rot_x(roll)
    m = mesh.copy()
    m.O[:] = obj
    return _raise_arm(m.xform(R, np.array(anchor, float) - R @ a), mesh.P)


# ====================================================================== tools
from PIL import Image, ImageDraw, ImageFont
from scene import texture, CLEAR, TEXTURED, UNLIT, ccw

FONT_DIR = os.environ.get("FONT_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts"))


def font(size, weight="Bold"):
    return ImageFont.truetype(os.path.join(FONT_DIR, "Inter-%s.otf" % weight), size)


_square_tex = None
_tape_tex = None
SQ = 18.0  # set square leg length, cm


def setup_tool_materials():
    global _square_tex, _tape_tex
    ppc = 80
    n = int(SQ * ppc)
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ink = (20, 30, 44, 255)
    f = font(int(0.62 * ppc), "SemiBold")
    # ticks along both legs (right angle at bottom-left of the drawing)
    for i in range(1, int(SQ * 2) - 1):
        x = i * 0.5 * ppc
        ln = (0.55 if i % 2 == 0 else 0.32) * ppc
        if i * 0.5 < SQ - 1.6:
            d.line([(x, n - 6), (x, n - 6 - ln)], fill=ink, width=5)
            d.line([(6, n - x), (6 + ln, n - x)], fill=ink, width=5)
        if i % 4 == 0 and i * 0.5 < SQ - 3.5:
            d.text((x, n - 6 - ln - 6), str(i // 2), font=f, fill=ink, anchor="mb")
            d.text((10 + ln, n - x), str(i // 2), font=f, fill=ink, anchor="lm")
    red = (190, 40, 36, 255)
    a, b = 2.6 * ppc, n - 2.6 * ppc
    d.line([(a, b), (n - 6.4 * ppc, b)], fill=red, width=7)
    d.line([(a, b), (a, 6.4 * ppc)], fill=red, width=7)
    d.line([(n - 6.4 * ppc, b), (a, 6.4 * ppc)], fill=red, width=7)
    _square_tex = texture(img.transpose(Image.FLIP_TOP_BOTTOM))

    ppc_t = 48
    L = 100
    tw = 2.2
    img = Image.new("RGBA", (L * ppc_t, int(tw * ppc_t)), (244, 196, 40, 255))
    d = ImageDraw.Draw(img)
    h = img.height
    f = font(int(0.82 * ppc_t), "ExtraBold")
    for i in range(0, L * 2 + 1):
        x = i * 0.5 * ppc_t
        ln = 0.78 if i % 10 == 0 else (0.56 if i % 2 == 0 else 0.34)
        d.line([(x, 0), (x, ln * ppc_t)], fill=(20, 18, 14, 255), width=4 if i % 2 == 0 else 3)
    for c in range(5, L, 5):
        d.text((c * ppc_t, h - 4), str(c), font=f, fill=(150, 20, 16, 255) if c % 10 == 0 else (20, 18, 14, 255), anchor="mb")
    _tape_tex = texture(img.transpose(Image.FLIP_TOP_BOTTOM))

    material("acrylic", CLEAR, (0.55, 0.66, 0.74), alpha=0.13, tex=_square_tex, u0=0, v0=0, su=ppc, sv=ppc)
    material("acrylic_edge", CLEAR, (0.75, 0.84, 0.9), alpha=0.45)
    material("tape_face", TEXTURED, srgb(244, 196, 40), tex=_tape_tex, u0=0, v0=-tw / 2, su=ppc_t, sv=ppc_t, rough=0.35, f0=0.04)
    material("tape_case", PAINT, srgb(238, 180, 20), rough=0.3, f0=0.05)
    material("rubber", PAINT, srgb(36, 36, 38), rough=0.7, f0=0.02)
    material("glue_white", PAINT, srgb(238, 236, 228), rough=0.3, f0=0.05)
    material("glue_wet", PAINT, srgb(232, 196, 108), rough=0.3, f0=0.04)
    material("glue_cap", PAINT, srgb(232, 110, 28), rough=0.3, f0=0.05)
    material("jig_body", PAINT, srgb(20, 112, 104), rough=0.28, f0=0.05)
    material("sandpaper", PLASTER, srgb(132, 98, 66), fiber=0.35, pore=0.5, rough=0.9, f0=0.0)
    material("cork", PLASTER, srgb(186, 140, 90), fiber=0.3, pore=0.3, rough=0.9, f0=0.0)
    material("dust", MATTE, srgb(214, 178, 128), rough=0.9, f0=0.0)
    material("string", PAINT, srgb(196, 40, 40), rough=0.6, f0=0.03)
    material("hole", MATTE, srgb(40, 28, 20), rough=0.9, f0=0.0)


def set_square(x=0.0, y=0.0, z=0.0, rz=0.0, flip=False, obj=800):
    """45-degree set square with its right angle at (x, y)."""
    poly = [(0, 0), (SQ, 0), (0, SQ)]
    m = prism(poly, 0.0, 0.28, mat=mat("acrylic"), bevel=0.05, flags=8 | 1, side_mat=mat("acrylic_edge"), bottom=False)
    if flip:
        R = rot_z(rz) @ np.array([[-1.0, 0, 0], [0, 1, 0], [0, 0, 1]])
        m = m.xform(R, (x, y, z))
        m.P = m.P[:, ::-1]
        m.N = m.N[:, ::-1]
        m.L = m.L[:, ::-1]
    else:
        m = m.xform(rot_z(rz), (x, y, z))
    m.O[:] = obj
    return m


def tape(p0, p1, z=None, case=True, obj=820, start=0.0, reach=1.0):
    """Measuring tape from p0 to p1; numbers start at p0."""
    p0 = np.array(p0, float)
    p1 = np.array(p1, float)
    if p0.size == 2:
        p0 = np.array([p0[0], p0[1], z])
        p1 = np.array([p1[0], p1[1], z])
    d = p1 - p0
    L = float(np.linalg.norm(d[:2])) * reach
    if L < 0.05:
        return None
    ang = math.atan2(d[1], d[0])
    run = L + (2.4 if case else 0.0)
    body = prism([(start, -1.1), (start + run, -1.1), (start + run, 1.1), (start, 1.1)], 0, 0.08, mat=mat("tape_face"),
                 bevel=0, side_mat=mat("tape_case"), bottom=False)
    hook = prism([(start - 0.25, -1.2), (start + 0.1, -1.2), (start + 0.1, 1.2), (start - 0.25, 1.2)], 0, 0.14,
                 mat=mat("steel"), bevel=0.02)
    parts = [body, hook]
    if case:
        cx = start + run
        c = prism(_rounded_rect(cx - 0.3, -3.0, cx + 5.4, 3.0, 1.5), 0, 2.6, mat=mat("tape_case"), bevel=0.45)
        c2 = prism(_rounded_rect(cx + 0.7, -2.0, cx + 4.4, 2.0, 1.2), 2.6, 2.9, mat=mat("rubber"), bevel=0.12)
        parts += [c, c2]
    m = merge(parts)
    R = rot_z(ang)
    m = m.xform(R, p0 - R @ np.array([start, 0, 0]))
    m.O[:] = obj
    return m


def _rounded_rect(x0, y0, x1, y1, r, n=6):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


rounded_rect = _rounded_rect


def frame_from(x_axis, y_axis):
    x = np.array(x_axis, float)
    x /= np.linalg.norm(x)
    y = np.array(y_axis, float)
    y -= x * (x @ y)
    y /= np.linalg.norm(y)
    return np.stack([x, y, np.cross(x, y)], axis=1)


def hand_on(pose, anchor, R, obj=900, mirror=False):
    """Place a fitted pose so that its anchor sits at `anchor` with rotation R."""
    mesh, entry = posed_hand(pose)
    a = np.array(entry["anchor"], float)
    m = mesh.copy()
    if mirror:
        for arr in (m.P, m.N):
            arr[..., 1] = 2 * (a[1] if arr is m.P else 0) - arr[..., 1]
        m.P = m.P[:, ::-1]
        m.N = m.N[:, ::-1]
        m.L = m.L[:, ::-1]
        m.C = m.C[:, ::-1]
    canon = posed_hand(pose)[0].P
    if mirror:
        canon = canon[:, ::-1]
    m = _raise_arm(m.xform(R, np.array(anchor, float) - R @ a), canon)
    m.O[:] = obj
    return m


def saw(pos, direction, z, stroke=0.0, obj=700, hand=True, stop=None):
    """Back saw: cutting edge through `pos` along `direction`, teeth at height z.
    The handle points along +direction."""
    d = np.array([direction[0], direction[1], 0.0])
    d /= np.linalg.norm(d)
    if VERT and d[1] + 0.6 * d[0] < 0:          # keep the sawing hand inside the tall frame
        d = -d
        stroke = -stroke
    L = 16.0 if VERT else 22.0
    teeth = []
    n = 55
    for i in range(n):
        x0 = -L / 2 + L * i / n
        x1 = -L / 2 + L * (i + 1) / n
        teeth += [(x0, 0.0), ((x0 + x1) / 2, 0.38)]
    outline = teeth + [(L / 2, 0.0), (L / 2, 5.0), (-L / 2 + 1.2, 5.0), (-L / 2, 3.6)]
    blade = prism(outline, -0.06, 0.06, mat=mat("steel"), bevel=0)
    spine = prism([(-L / 2 + 1.4, 4.7), (L / 2 + 0.6, 4.7), (L / 2 + 0.6, 6.0), (-L / 2 + 1.4, 6.0)], -0.32, 0.32,
                  mat=mat("brass"), bevel=0.1)
    # blade is built in (x, height); stand it up
    Rup = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
    parts = [blade.xform(Rup), spine.xform(Rup)]
    # closed pistol grip: an upright rod the fist wraps around, leaning a little toward the blade
    grip = np.array([L / 2 + 5.6, 0, 5.8])              # where the middle of the fist sits
    gdir = np.array([-0.3, 0, 0.954])
    gdir /= np.linalg.norm(gdir)
    parts.append(lathe([(0, 0.01), (0.2, 1.2), (1.2, 1.45), (5.0, 1.36), (8.8, 1.45), (9.8, 1.2), (10.0, 0.01)],
                       grip - gdir * 4.9, gdir, [mat("tool_handle")] * 6, seg=24))
    wood = [box(L / 2 - 0.4, -0.55, L / 2 + 0.9, 0.55, 0.5, 10.4, mat=mat("tool_handle"), bevel=0.3)]
    up = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
    top = grip + gdir * 4.7
    low = grip - gdir * 4.5
    for bar in ([(L / 2 + 0.4, 9.3), (top[0] + 0.9, top[2] - 0.6), (top[0] + 0.4, top[2] + 0.7), (L / 2 - 0.4, 10.8)],
                [(L / 2 - 0.4, 0.4), (low[0] + 0.6, low[2] - 0.8), (low[0] + 1.0, low[2] + 0.5), (L / 2 + 0.4, 1.8)]):
        wood.append(prism(bar, -0.58, 0.58, mat=mat("tool_handle"), bevel=0.3).xform(up))
    parts += wood

    if stop:                                   # depth stop: two battens screwed to the blade
        for side in (-1, 1):
            parts.append(box(-L / 2 + 0.6, min(side * 0.07, side * 0.75), L / 2 - 1.6, max(side * 0.07, side * 0.75),
                             stop, stop + 1.3, mat=mat("tool_red"), bevel=0.18))
            for x in (-L / 2 + 3.0, L / 2 - 4.0):
                parts.append(rod((x, side * 0.7, stop + 0.65), (x, side * 0.88, stop + 0.65), 0.36, mat("brass"), seg=12))
    m = merge(parts)
    if hand:
        # the hand's grip axis lies exactly along the rod; the forearm leaves backward and up
        R = frame_from((-0.954, 0, -0.3), gdir)
        ax = posed_hand("grip")[1]["axis"]
        m = merge([m, hand_on("grip", grip, R @ rot_z(math.atan2(ax[0], ax[1])), obj=obj + 1)])
    ang = math.atan2(d[1], d[0])
    R = rot_z(ang)
    off = np.array([pos[0], pos[1], z]) + d * stroke
    m.O[m.O != obj + 1] = obj
    return m.xform(R, off)


def chisel(tip, direction, width=1.6, obj=710, hand=True, hand_roll=0.0, arm=(0.7, -0.6, 0.5), left=False, thumb=1.0,
           pose="fist"):
    """Chisel with its edge at `tip`, shaft pointing back along `direction`."""
    d = np.array(direction, float)
    d /= np.linalg.norm(d)
    side = np.cross((0, 0, 1.0), d)
    if np.linalg.norm(side) < 1e-3:
        side = np.array([0, 1.0, 0])
    side /= np.linalg.norm(side)
    R = frame_from(d, side)
    blade = prism([(0, -width / 2), (1.0, -width / 2), (7.0, -width / 2), (8.0, -0.45), (8.0, 0.45),
                   (7.0, width / 2), (0, width / 2)], 0.0, 0.42, mat=mat("steel"), bevel=0.14)
    parts = [blade]
    parts.append(rod((7.8, 0, 0.21), (9.2, 0, 0.21), 0.55, mat("brass")))
    parts.append(lathe([(0, 0.6), (0.5, 0.95), (3.0, 1.35), (6.0, 1.15), (7.6, 1.3), (8.0, 0.7), (8.05, 0.01)],
                       (9.1, 0, 0.21), (1, 0, 0), [mat("tool_handle")] * 6, seg=20))
    m = merge(parts).xform(R, tip)
    m.O[:] = obj
    if hand:
        anchor = np.array(tip, float) + d * (11.8 if pose == "fist" else 13.2)   # the butt stands proud of the fist
        a = np.array(arm, float)                     # where the forearm goes (never down into the work)
        fwd = -(a - d * (a @ d))
        Rh = frame_from(fwd, d * thumb)              # thumb up (1) or down (-1) the handle
        m = merge([m, hand_on(pose, anchor, Rh, obj=obj + 1, mirror=left)])
    return m


def mallet(head_center, angle, yaw=2.3, obj=720, hand=True):
    """Wooden mallet striking downward; `angle` lifts it off the strike."""
    R = rot_z(yaw)
    pivot = np.array([-11.0, 0.0, 0.0])
    head = prism(_rounded_rect(-2.4, -3.3, 2.4, 3.3, 0.9), 0.0, 4.6, mat=mat("tool_handle"), bevel=0.5)
    handle = lathe([(0, 0.9), (6, 0.95), (13.5, 1.35), (15.0, 1.2), (15.3, 0.01)], (-2.0, 0, 2.3), (-1, 0, 0),
                   [mat("tool_handle")] * 4, seg=18)
    m = merge([head, handle])
    if hand:
        Rh = frame_from((0, -1.0, 0), (1.0, 0, 0))     # back of the hand up, thumb toward the head
        m = merge([m, hand_on("grip", (-13.0, 0, 2.3), Rh, obj=obj + 1)])
    # swing about the wrist end of the handle
    Ry = rot_y(-angle)
    piv = np.array([-14.0, 0, 2.3])
    m = m.xform(Ry, piv - Ry @ piv)
    m = m.xform(R, np.array(head_center, float))
    m.O[m.O != obj + 1] = obj
    return m


def jigsaw(pos, heading, z, obj=730, hand=True, hand_yaw=None, bob=0.0):
    """D-handle jigsaw with its blade at `pos`, cutting toward `heading`; the arm reaches in from the right."""
    R = rot_z(heading)
    base = prism(_rounded_rect(-13.0, -3.7, 3.0, 3.7, 1.2), 0.0, 0.6, mat=mat("steel_dark"), bevel=0.15)
    body = prism(_rounded_rect(-12.0, -3.0, 1.6, 3.0, 2.4), 0.6, 6.0, mat=mat("jig_body"), bevel=1.2)
    head = prism(_rounded_rect(-2.6, -2.5, 3.2, 2.5, 1.6), 1.6, 8.0, mat=mat("jig_body"), bevel=0.9)
    cap = prism(_rounded_rect(-1.8, -2.1, 2.4, 2.1, 1.4), 8.0, 9.0, mat=mat("tool_black"), bevel=0.4)
    rear = prism(_rounded_rect(-12.2, -1.5, -9.6, 1.5, 0.8), 5.4, 11.6, mat=mat("tool_black"), bevel=0.6)
    front = prism(_rounded_rect(-1.4, -1.4, 0.6, 1.4, 0.7), 8.2, 11.6, mat=mat("tool_black"), bevel=0.5)
    bar = rod((-11.0, 0, 11.4), (-0.2, 0, 11.4), 1.5, mat("tool_black"), seg=24, obj=1)
    trig = box(-3.4, -0.5, -2.2, 0.5, 8.8, 10.2, mat=mat("tool_red"), bevel=0.3)
    vent = [box(-9.0 + 1.3 * k, -3.04, -8.4 + 1.3 * k, 3.04, 2.2, 4.4, mat=mat("tool_black"), bevel=0.1) for k in range(4)]
    blade = box(-0.35, -0.08, 0.35, 0.08, -2.4, 1.8, mat=mat("steel"), bevel=0)
    m = merge([base, body, head, cap, rear, front, bar, trig, blade] + vent)
    off = np.array([pos[0], pos[1], z + bob])
    m = m.xform(R, off)
    m.O[:] = obj
    if hand:
        anchor = off + R @ np.array([-5.6, 0, 11.4])
        Rh = R @ frame_from((0, 1, 0), (-1, 0, 0))
        m = merge([m, hand_on("grip", anchor, Rh, obj=obj + 1)])
    return m


def drill(tip, spin=0.0, obj=740, hand=True):
    """Cordless drill pointing straight down, bit tip at `tip`."""
    x, y, z = tip
    parts = [rod((0, 0, 0), (0, 0, 3.6), 0.28, mat("steel"), seg=10),
             lathe([(0, 0.01), (0.05, 0.9), (2.2, 1.5), (2.3, 0.01)], (0, 0, 3.5), (0, 0, 1),
                   [mat("steel_dark")] * 3),
             lathe([(0, 0.01), (0.1, 2.3), (1.0, 2.7), (7.0, 2.7), (8.4, 2.1), (8.5, 0.01)], (0, 0, 5.8), (0, 0, 1),
                   [mat("tool_black"), mat("tool_black"), mat("tool_yellow"), mat("tool_yellow"), mat("tool_black")]),
             ]
    grip = rod((1.5, -1.0, 12.2), (9.5, -5.6, 12.2), 1.55, mat("tool_black"), seg=18)
    pack = box(8.6, -8.4, 13.2, -4.0, 9.6, 14.4, mat=mat("tool_yellow"), bevel=0.8)
    parts += [grip, pack]
    for k in range(3):
        a = spin + k * 2.094
        parts.append(rod((0, 0, 0.6 + k * 0.7), (0.34 * math.cos(a), 0.34 * math.sin(a), 0.9 + k * 0.7), 0.07,
                         mat("steel_dark"), seg=6))
    m = merge(parts).xform(None, (x, y, z))
    m.O[:] = obj
    if hand:
        axis = np.array([-8.0, 4.6, 0.0])
        axis /= np.linalg.norm(axis)
        fwd = np.array([-0.5, -0.86, -0.25])
        fwd /= np.linalg.norm(fwd)
        Rh = frame_from(fwd, -axis)                  # fist round the pistol grip, knuckles up
        m = merge([m, hand_on("fist", np.array(tip) + (6.0, -3.6, 12.2), Rh, obj=obj + 1)])
    if VERT:                                         # the grip points to the side of the tall frame too
        R = rot_z(math.pi / 2)
        m = m.xform(R, np.array(tip, float) - R @ np.array(tip, float))
    return m


def screw(pos, depth=0.0, turn=0.0, obj=750):
    """Screw standing point down; depth 0 = tip resting on the surface at pos."""
    x, y, z = pos
    zt = z - depth
    parts = [lathe([(0, 0.01), (0.6, 0.22), (2.8, 0.24), (3.0, 0.3), (3.35, 0.72), (3.55, 0.66), (3.58, 0.01)],
                   (x, y, zt), (0, 0, 1), [mat("steel")] * 6, seg=18)]
    for k in range(2):
        a = turn + k * math.pi / 2
        c, s = math.cos(a) * 0.45, math.sin(a) * 0.45
        parts.append(rod((x - c, y - s, zt + 3.58), (x + c, y + s, zt + 3.58), 0.08, mat("steel_dark"), seg=6))
    for k in range(7):
        parts.append(lathe([(0, 0.24), (0.09, 0.36), (0.18, 0.24)], (x, y, zt + 0.55 + k * 0.32), (0, 0, 1),
                           [mat("steel")] * 2, seg=12))
    m = merge(parts)
    m.O[:] = obj
    return m


def washer(pos, obj=760, outer=2.2, inner=0.75, t=0.3):
    x, y, z = pos
    m = lathe([(0, inner), (0, outer - 0.06), (0.06, outer), (t - 0.06, outer), (t, outer - 0.06), (t, inner + 0.05),
               (t - 0.05, inner), (0, inner)], (x, y, z), (0, 0, 1), [mat("steel")] * 7, seg=48, flags=0)
    m.O[:] = obj
    return m


def nail(pos, height=3.2, obj=770):
    x, y, z = pos
    m = lathe([(-0.2, 0.18), (height - 0.35, 0.2), (height - 0.3, 0.55), (height - 0.05, 0.5), (height, 0.01)],
              (x, y, z), (0, 0, 1), [mat("steel")] * 4, seg=14)
    m.O[:] = obj
    return m


def hacksaw(pos, direction, z, stroke=0.0, obj=700, hand=True):
    """Cưa sắt cưa ống: khung đỏ, lưỡi mảnh. Đặt và cầm như saw() để dùng chung nhịp kéo đẩy."""
    d = np.array([direction[0], direction[1], 0.0])
    d /= np.linalg.norm(d)
    if VERT and d[1] + 0.6 * d[0] < 0:
        d = -d
        stroke = -stroke
    L = 15.0 if VERT else 20.0
    n = 80
    teeth = []
    for i in range(n):
        x0 = -L / 2 + L * i / n
        x1 = -L / 2 + L * (i + 1) / n
        teeth += [(x0, 0.0), ((x0 + x1) / 2, 0.22)]
    up = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
    parts = [prism(teeth + [(L / 2, 0.0), (L / 2, 1.0), (-L / 2, 1.0)], -0.05, 0.05, mat=mat("steel"), bevel=0).xform(up)]
    grip = np.array([L / 2 + 5.6, 0, 5.8])
    gdir = np.array([-0.3, 0, 0.954])
    gdir /= np.linalg.norm(gdir)
    top = grip + gdir * 4.7
    low = grip - gdir * 4.5
    frame = [(-L / 2 + 0.3, 0, 0.6), (-L / 2 - 0.5, 0, 2.0), (-L / 2 - 0.5, 0, 7.6), (-L / 2 + 0.9, 0, 9.0),
             (L / 2 - 1.0, 0, 9.0), (L / 2 + 1.2, 0, 10.2), tuple(top)]
    for a, b in zip(frame, frame[1:]):
        parts.append(rod(a, b, 0.55, mat("tool_red"), seg=14))
    for a in frame[1:-1]:
        parts.append(lathe([(0, 0.01), (0.2, 0.5), (0.55, 0.62), (0.9, 0.5), (1.1, 0.01)],
                           np.array(a) - (0, 0, 0.55), (0, 0, 1), [mat("tool_red")] * 4, seg=12))
    parts.append(rod(tuple(low), (L / 2 - 0.2, 0, 0.6), 0.55, mat("tool_red"), seg=14))
    parts.append(lathe([(0, 0.01), (0.2, 1.2), (1.2, 1.45), (5.0, 1.36), (8.8, 1.45), (9.8, 1.2), (10.0, 0.01)],
                       grip - gdir * 4.9, gdir, [mat("tool_black")] * 6, seg=24))
    for x in (-L / 2 + 0.5, L / 2 - 0.5):
        parts.append(rod((x, -0.45, 0.55), (x, 0.45, 0.55), 0.34, mat("brass"), seg=10))
    m = merge(parts)
    if hand:
        R = frame_from((-0.954, 0, -0.3), gdir)
        ax = posed_hand("grip")[1]["axis"]
        m = merge([m, hand_on("grip", grip, R @ rot_z(math.atan2(ax[0], ax[1])), obj=obj + 1)])
    off = np.array([pos[0], pos[1], z]) + d * stroke
    m.O[m.O != obj + 1] = obj
    R = rot_z(math.atan2(d[1], d[0]))
    lean = -0.55 if (R @ (0.0, 1.0, 0.0))[0] > 0 else 0.55      # nghiêng cưa để thấy rõ khung và lưỡi
    if VERT:
        lean = -lean
    return m.xform(R @ rot_x(lean), off)


def cement_tin(pos, obj=782):
    """Lon keo dán ống để mở nắp trên bàn: thân cam, vành thiếc, keo tím trong lòng lon."""
    m = merge([lathe([(0, 0.01), (0, 2.5), (0.4, 2.6), (0.5, 2.5), (1.2, 2.5), (3.8, 2.5), (4.5, 2.5), (4.6, 2.65),
                      (5.0, 2.6), (5.0, 2.2), (4.3, 2.1), (4.3, 0.01)], (pos[0], pos[1], 0.0), (0, 0, 1),
                     [mat("steel")] * 4 + [mat("glue_cap")] * 2 + [mat("steel")] * 4 + [mat("pvc_primer")], seg=32)])
    m.O[:] = obj
    return m


def dauber(tip, tilt_dir=(0.45, -0.3, 0.84), obj=780, hand=True, arm=(0.8, 0.2, 0.8)):
    """Cọ bôi keo ống: cục bông tròn trên cần thép, nắm ở nắp lon."""
    if VERT:
        arm = (-arm[1], arm[0], arm[2])
    d = np.array(tilt_dir, float)
    d /= np.linalg.norm(d)
    tip = np.array(tip, float)
    parts = [lathe([(0, 0.01), (0.15, 0.55), (0.6, 0.8), (1.2, 0.62), (1.5, 0.01)], tip, d, [mat("pvc_primer")] * 4, seg=18),
             rod(tuple(tip + d * 1.3), tuple(tip + d * 6.6), 0.24, mat("steel"), seg=10),
             lathe([(0, 0.01), (0.02, 1.7), (0.5, 1.9), (1.3, 1.5), (4.6, 1.45), (5.0, 1.2), (5.05, 0.01)],
                   tip + d * 6.4, d, [mat("tool_black")] * 3 + [mat("glue_cap")] * 3, seg=26)]
    m = merge(parts)
    m.O[:] = obj
    if hand:
        anchor = tip + d * 9.4
        a = np.array(arm, float)
        fwd = -(a - d * (a @ d))
        m = merge([m, hand_on("grip", anchor, frame_from(fwd, -d), obj=obj + 1)])
    return m


def view(v):
    """Hướng tính theo màn hình ngang (x sang phải, y ra xa) đổi sang khung dọc, nơi máy quay xoay 90 độ."""
    return (-v[1], v[0], v[2]) if VERT else tuple(v)


def glue_bottle(nozzle, tilt_dir=(0.45, -0.45, 0.77), obj=780, hand=True, arm=(0.8, 0.2, 0.8), turn=True):
    if VERT and turn:            # cảnh mẹo mộc đã tính sẵn hướng tay theo tường thì không xoay nữa
        arm = (-arm[1], arm[0], arm[2])
    d = np.array(tilt_dir, float)
    d /= np.linalg.norm(d)
    parts = [lathe([(0, 0.01), (0.02, 0.14), (1.6, 0.45), (2.2, 0.55), (2.25, 1.0), (3.1, 1.05), (3.2, 2.0),
                    (4.4, 2.3), (5.4, 2.32), (10.2, 2.32), (11.5, 2.3), (12.3, 1.8), (12.4, 0.01)], nozzle, d,
                   [mat("glue_cap")] * 5 + [mat("glue_white")] * 3 + [mat("glue_cap")] + [mat("glue_white")] * 3, seg=28)]
    m = merge(parts)
    m.O[:] = obj
    if hand:
        anchor = np.array(nozzle) + d * 9.4
        a = np.array(arm, float)                     # forearm leaves toward the upper right, above the work
        fwd = -(a - d * (a @ d))
        Rh = frame_from(fwd, -d)                     # thumb toward the nozzle
        m = merge([m, hand_on("grip", anchor, Rh, obj=obj + 1)])
    return m


def _finish_nail(base, axis, h, driven, obj=770):
    """A finishing nail standing `h` proud along `axis`; driven flush, only its head shows."""
    base = np.array(base, float)
    if driven:
        if axis[2] > 0.99:
            return [disc(base + (0, 0, 0.018), 0.40, mat("tool_black"), obj=obj + 1),
                    disc(base + (0, 0, 0.034), 0.29, mat("nail_steel"), obj=obj)]
        ring = lathe([(0.0, 0.001), (0.0, 0.40), (0.05, 0.40), (0.051, 0.001)], base, axis, [mat("tool_black")] * 3, seg=18)
        cap = lathe([(0.04, 0.001), (0.04, 0.29), (0.09, 0.27), (0.091, 0.001)], base, axis, [mat("nail_steel")] * 3, seg=18)
        ring.O[:] = obj + 1
        cap.O[:] = obj
        return [ring, cap]
    m = lathe([(-0.15, 0.001), (0.1, 0.15), (h - 0.14, 0.15), (h - 0.13, 0.44), (h, 0.40), (h + 0.03, 0.001)],
              base, axis, [mat("nail_steel")] * 5, seg=18)
    m.O[:] = obj
    return [m]


class Nailing:
    """Nails set down one at a time and driven home with a few clear hammer blows each.

    `pins` are (x, y) on a surface at height `z`, or (x, y, z); `axes` points out of the surface for
    nails that are not upright; `rest` is how far they still stand when done (0: flush)."""

    def __init__(self, sfx, pins, t0, z=0.0, strikes=3, gap=0.36, move=0.45, proud=2.3, yaw=-0.75, rest=0.0,
                 axes=None, grip=None, yaws=None):
        self.pins = [np.array((p[0], p[1], p[2] if len(p) > 2 else z), float) for p in pins]
        self.axes = [np.array(a, float) / np.linalg.norm(a) for a in (axes or [(0, 0, 1)] * len(self.pins))]
        self.proud, self.rest, self.yaw, self.strikes, self.grip = proud, rest, yaw, strikes, grip
        self.yaws = list(yaws) if yaws else [yaw] * len(self.pins)          # where the handle points at each nail
        self.placed, self.hits = [], []
        t = t0
        for k in range(len(self.pins)):
            self.placed.append(t)
            self.hits.append([t + 0.5 + j * gap for j in range(strikes)])
            sfx += [(th, "nail", 0.85 if j + 1 < strikes else 1.0) for j, th in enumerate(self.hits[-1])]
            t = self.hits[-1][-1] + move
        self.end = self.hits[-1][-1] + 0.35

    def height(self, k, t):
        h = self.proud
        for th in self.hits[k]:
            if t >= th:
                h -= (self.proud - self.rest) / self.strikes * min(1.0, (t - th) / 0.04)
        return max(h, 0.0)

    def meshes(self, t, hammer_on=True):
        out = []
        for k, base in enumerate(self.pins):
            t0 = self.placed[k]
            if t < t0 - 0.15:
                continue
            drop = 2.2 * max(0.0, min(1.0, (t0 + 0.1 - t) / 0.25)) ** 2
            flush = self.rest <= 0 and t >= self.hits[k][-1] + 0.05
            out += _finish_nail(base + self.axes[k] * drop, self.axes[k], self.height(k, t), flush)
        if not hammer_on or not (self.placed[0] - 0.45 <= t < self.end):
            return out
        # which nail the hammer is busy with, and how far it has travelled to the next
        k = next((i for i in range(len(self.pins)) if t < self.hits[i][-1] + 0.16), len(self.pins) - 1)
        pos, axis, yaw = self.pins[k], self.axes[k], self.yaws[k]
        if k:
            f = max(0.0, min(1.0, (t - self.hits[k - 1][-1] - 0.16) / 0.26))
            f = f * f * (3 - 2 * f)
            pos = self.pins[k - 1] + (pos - self.pins[k - 1]) * f
            axis = self.axes[k - 1] + (axis - self.axes[k - 1]) * f
            axis = axis / np.linalg.norm(axis)
            turn = (yaw - self.yaws[k - 1] + math.pi) % (2 * math.pi) - math.pi
            yaw = self.yaws[k - 1] + turn * f
        # swing: held back, falls fast on each blow, rebounds
        keys = [(self.placed[0] - 0.45, 0.7)]
        for hs in self.hits:
            for th in hs:
                keys += [(th - 0.17, 0.62), (th, 0.0), (th + 0.05, 0.02)]
            keys.append((hs[-1] + 0.2, 0.62))
        ang = keys[-1][1]
        for (ta, a), (tb, b) in zip(keys, keys[1:]):
            if t <= ta:
                ang = a
                break
            if t < tb:
                u = (t - ta) / max(tb - ta, 1e-6)
                u = u * u if b < a else 1 - (1 - u) ** 2
                ang = a + (b - a) * u
                break
        strike = pos + axis * (self.height(k, t) + 0.03)
        upright = axis[2] > 0.99
        out.append(hammer(strike, ang, yaw=yaw, axis=None if upright else axis, grip=self.grip))
        return out

    def rings(self, t):
        """A quick flash ring round each blow, for the overlay."""
        out = []
        for k, hs in enumerate(self.hits):
            for th in hs:
                u = (t - th) / 0.22
                if 0.0 <= u < 1.0:
                    p = self.pins[k] + self.axes[k] * self.height(k, t)
                    out.append(("ring", tuple(p), int(26 + 34 * u), 0.9 * (1 - u)))
        return out


def clamp(a, b, z, obj=790):
    """F-clamp squeezing from point a to point b (plan view)."""
    a = np.array([a[0], a[1]], float)
    b = np.array([b[0], b[1]], float)
    d = b - a
    L = np.linalg.norm(d)
    ang = math.atan2(d[1], d[0])
    parts = [box(-6.0, -0.45, L + 3.0, 0.45, z, z + 0.7, mat=mat("steel_dark"), bevel=0.12),
             box(-1.4, -1.5, 0.0, 1.5, z - 0.6, z + 1.7, mat=mat("tool_red"), bevel=0.4),
             box(L, -1.5, L + 1.4, 1.5, z - 0.6, z + 1.7, mat=mat("tool_red"), bevel=0.4),
             rod((-1.4, 0, z + 0.5), (-4.0, 0, z + 0.5), 0.35, mat("steel")),
             rod((-4.0, 0, z + 0.5), (-8.6, 0, z + 0.5), 1.15, mat("tool_handle"), seg=18)]
    m = merge(parts).xform(rot_z(ang), (a[0], a[1], 0))
    m.O[:] = obj
    return m


def hammer(strike, angle, yaw=-0.6, obj=795, hand=True, axis=None, grip=None):
    """`axis` points from the nail back toward the hammer head; `grip` is where the handle should go."""
    if VERT:
        yaw += math.pi / 2
    head = merge([rod((0, 0, 0.0), (0, 0, 3.6), 0.85, mat("steel_dark"), seg=18),
                  box(-0.8, -0.8, 0.8, 0.8, 1.6, 3.4, mat=mat("steel_dark"), bevel=0.25),
                  lathe([(0, 0.55), (9.5, 0.62), (11.8, 1.3), (18.4, 1.42), (19.0, 0.01)], (0.6, 0, 2.5), (1, 0, 0),
                        [mat("tool_handle")] * 4, seg=20)])
    if hand:
        ax = posed_hand("grip")[1]["axis"]
        Rh = frame_from((0, 1.0, 0), (-1.0, 0, 0)) @ rot_z(math.atan2(ax[0], ax[1]))
        head = merge([head, hand_on("grip", (15.0, 0, 2.5), Rh, obj=obj + 1)])
    piv = np.array([19.0, 0, 2.5])
    Ry = rot_y(angle)
    head = head.xform(Ry, piv - Ry @ piv)
    R = rot_z(yaw)
    if axis is not None:                                    # a nail driven sideways: swing in that plane
        n = np.array(axis, float) / np.linalg.norm(axis)
        h = np.array(grip if grip is not None else (0.0, 0.0, 1.0), float)
        h = h - n * (h @ n)
        h /= np.linalg.norm(h)
        R = np.stack([h, np.cross(n, h), n], axis=1)
    m = head.xform(R, np.array(strike, float))
    m.O[m.O != obj + 1] = obj
    return m


def sander(pos, rz=0.0, obj=796, hand=True):
    R = rot_z(rz)
    pad = box(-4.5, -2.8, 4.5, 2.8, 0.0, 0.35, mat=mat("sandpaper"), bevel=0.05)
    blk = box(-4.4, -2.7, 4.4, 2.7, 0.35, 2.6, mat=mat("cork"), bevel=0.5)
    m = merge([pad, blk]).xform(R, pos)
    m.O[:] = obj
    if hand:
        m = merge([m, hand_on("flat", np.array(pos) + (1.0, -0.5, 2.7), rot_z(2.2), obj=obj + 1)])
    return m


def brush(tip, direction, paint="paint_white", obj=797, hand=True, width=3.2, arm=(0.7, -0.6, 0.5)):
    """Paint brush with its bristle tip at `tip`, handle back along `direction` (tilted up)."""
    d = np.array(direction, float)
    d /= np.linalg.norm(d)
    side = np.cross((0, 0, 1.0), d)
    if np.linalg.norm(side) < 1e-3:
        side = np.array([0, 1.0, 0])
    side /= np.linalg.norm(side)
    R = frame_from(d, side)
    hw = width / 2
    wet = prism([(0, -hw), (1.4, -hw), (1.4, hw), (0, hw)], -0.32, 0.32, mat=mat(paint), bevel=0.1)
    bristle = prism([(1.4, -hw), (3.6, -hw), (3.6, hw), (1.4, hw)], -0.36, 0.36, mat=mat("tool_black"), bevel=0.1)
    ferrule = prism([(3.6, -hw - 0.1), (5.4, -hw - 0.1), (5.4, hw + 0.1), (3.6, hw + 0.1)], -0.45, 0.45, mat=mat("steel"), bevel=0.12)
    handle = lathe([(0, 0.55), (2.0, 0.75), (8.5, 0.6), (11.6, 0.5), (11.8, 0.01)], (5.4, 0, 0), (1, 0, 0), [mat("tool_handle")] * 4, seg=18)
    m = merge([wet, bristle, ferrule, handle]).xform(R, tip)
    m.O[:] = obj
    if hand:                                     # nắm cán như cầm đục, cẳng tay đi về phía người xem bên phải
        anchor = np.array(tip, float) + d * 13.6        # nắm cao trên cán để còn thấy đầu cọ
        a = np.array(arm, float)
        fwd = -(a - d * (a @ d))
        m = merge([m, hand_on("fist", anchor, frame_from(fwd, d), obj=obj + 1)])
    return m


def sponge(pos, rz=0.0, obj=780, hand=True):
    """Kitchen sponge, green scrub side down, flat hand on top."""
    R = rot_z(rz)
    pad = box(-3.6, -2.2, 3.6, 2.2, 0.0, 0.5, mat=mat("sponge_green"), bevel=0.12)
    foam = box(-3.6, -2.2, 3.6, 2.2, 0.5, 2.2, mat=mat("sponge_yellow"), bevel=0.45)
    m = merge([pad, foam]).xform(R, pos)
    m.O[:] = obj
    if hand:
        m = merge([m, hand_on("flat", np.array(pos) + (1.0, -0.5, 2.3), rot_z(2.2), obj=obj + 1)])
    return m


def cloth(pos, rz=0.0, obj=782, hand=True):
    """Folded microfiber cloth under a flat hand."""
    R = rot_z(rz)
    c = box(-5.0, -3.6, 5.0, 3.6, 0.0, 0.6, mat=mat("cloth_blue"), bevel=0.28)
    m = c.xform(R, pos)
    m.O[:] = obj
    if hand:
        m = merge([m, hand_on("flat", np.array(pos) + (1.0, -0.5, 0.7), rot_z(2.2), obj=obj + 1)])
    return m


def spray_bottle(nozzle, obj=784, hand=True, arm=(0.7, -0.6, 0.5)):
    """Trigger spray bottle standing upright, nozzle at `nozzle` aiming down-left at the work."""
    n = np.array(nozzle, float)
    base = n + np.array((5.0, -3.0, -14.0))
    body = lathe([(0, 3.0), (9.0, 3.0), (10.5, 2.4), (12.0, 1.3), (13.0, 1.3)], tuple(base), (0, 0, 1), [mat("bottle_clear")] * 4, seg=22)
    neck = base + (0, 0, 13.0)
    head = box(-1.6, -1.4, 1.6, 1.4, 0.0, 2.6, mat=mat("bottle_head"), bevel=0.4).xform(np.eye(3), tuple(neck))
    d = n - (neck + (0, 0, 2.0))
    snout = rod(tuple(neck + (0, 0, 2.0)), tuple(n), 0.55, mat("bottle_head"))
    trig = box(-0.4, -0.5, 0.4, 0.5, -2.8, 0.0, mat=mat("bottle_head"), bevel=0.15).xform(np.eye(3), tuple(neck + d * 0.4 + (0, 0, 1.5)))
    m = merge([body, head, snout, trig])
    m.O[:] = obj
    if hand:
        up = np.array((0, 0, 1.0))
        a = np.array(arm, float)
        fwd = -(a - up * (a @ up))
        m = merge([m, hand_on("fist", neck + (0.0, 0.0, -0.6), frame_from(fwd, up), obj=obj + 1)])
    return m


def aerosol(nozzle, obj=785, hand=True, arm=(0.7, -0.6, 0.5)):
    """Bình xịt dầu xích (bình phun sương có ống hút đỏ), đứng nghiêng, vòi ở `nozzle`."""
    n = np.array(nozzle, float)
    base = n + np.array((4.2, -2.6, -13.0))
    can = lathe([(0, 0.01), (0, 2.2), (10.5, 2.2), (11.6, 1.5), (12.0, 0.6), (12.2, 0.01)], tuple(base), (0, 0, 1),
                [mat("tool_black"), mat("tool_yellow"), mat("steel"), mat("steel"), mat("steel")], seg=22)
    cap = box(-0.6, -0.6, 0.6, 0.6, 0.0, 1.0, mat=mat("tool_black"), bevel=0.15).xform(np.eye(3), tuple(base + (0, 0, 12.1)))
    straw = rod(tuple(base + (0, 0, 12.7)), tuple(n), 0.14, mat("bottle_head"))
    m = merge([can, cap, straw])
    m.O[:] = obj
    if hand:
        up = np.array((0, 0, 1.0))
        a = np.array(arm, float)
        fwd = -(a - up * (a @ up))
        m = merge([m, hand_on("fist", base + (0, 0, 8.0), frame_from(fwd, up), obj=obj + 1)])
    return m


def shaker(spout, obj=786, hand=True):
    """Box of baking soda tipped over, spout at `spout`."""
    s = np.array(spout, float)
    R = frame_from((0.55, -0.45, -0.7), (0.6, 0.8, 0.0))
    bx = box(-0.2, -2.4, 9.0, 2.4, -1.6, 1.6, mat=mat("box_orange"), bevel=0.2)
    m = bx.xform(R, tuple(s))
    m.O[:] = obj
    if hand:
        anchor = s + R @ np.array((6.0, 0.0, 1.8))
        m = merge([m, hand_on("grab", anchor, R @ rot_z(3.14), obj=obj + 1)])
    return m


def _leaf(base, yaw, pitch, length, width, m="leaf"):
    """Flat oval leaf from `base`, pointing out along yaw, tipped up by pitch."""
    pts = [(length * q, width * 0.5 * math.sin(math.pi * q) ** 0.8) for q in np.linspace(0, 1, 9)]
    poly = pts + [(x, -y) for x, y in pts[::-1][1:-1]]
    R = rot_z(yaw) @ rot_y(-pitch)
    return prism(poly, -0.04, 0.04, mat=mat(m), bevel=0.02).xform(R, tuple(base))


def plant(base, kind="seedling", scale=1.0, seed=3, obj=770):
    """Small garden plant standing at `base` (on the soil)."""
    rng = np.random.default_rng(seed)
    b = np.array(base, float)
    s = scale
    parts = []
    h = {"seedling": 4.0, "tomato": 10.0, "flower": 7.0, "herb": 4.5, "bulb": 2.0}.get(kind, 4.0) * s
    if kind == "bulb":
        parts.append(lathe([(0, 0.01), (0.4, 1.1), (1.4, 1.2), (2.4, 0.5), (3.2, 0.05)], tuple(b), (0, 0, 1), [mat("seed")] * 4, seg=16))
        parts.append(rod(tuple(b + (0, 0, 3.0)), tuple(b + (0, 0, 4.2)), 0.18, mat("stem")))
    else:
        parts.append(rod(tuple(b), tuple(b + (0, 0, h)), 0.16 * s + 0.08, mat("stem"), seg=10))
        n_leaf = {"seedling": 4, "tomato": 9, "flower": 5, "herb": 12}.get(kind, 4)
        for i in range(n_leaf):
            q = (i + 1) / (n_leaf + 1)
            z = h * (0.25 + 0.7 * q) if kind != "herb" else h * rng.uniform(0.2, 0.95)
            yaw = i * 2.4 + rng.uniform(-0.3, 0.3)
            ln = (2.6 if kind != "herb" else 1.6) * s * (1.2 - 0.5 * q)
            parts.append(_leaf(b + (0, 0, z), yaw, rng.uniform(0.25, 0.6), ln, ln * 0.55, "leaf" if i % 2 else "leaf_dark"))
        if kind == "tomato":
            for i in range(3):
                a_ = i * 2.1 + 0.4
                c = b + (1.6 * s * math.cos(a_), 1.6 * s * math.sin(a_), h * (0.45 + 0.12 * i))
                parts.append(lathe([(-0.9 * s, 0.01), (-0.6 * s, 0.7 * s), (0, 0.95 * s), (0.6 * s, 0.75 * s), (0.85 * s, 0.01)], tuple(c), (0, 0, 1), [mat("tomato_red")] * 4, seg=16))
        if kind == "flower":
            top = b + (0, 0, h)
            for i in range(8):
                parts.append(_leaf(top, i * math.pi / 4, 0.15, 1.8 * s, 1.0 * s, "petal_pink"))
            parts.append(lathe([(-0.2, 0.01), (0, 0.6 * s), (0.3, 0.01)], tuple(top + (0, 0, 0.08)), (0, 0, 1), [mat("petal_yellow")] * 2, seg=14))
    m = merge(parts)
    m.O[:] = obj
    return m


def trowel(tip, obj=772, hand=True):
    """Garden trowel stabbing down into the soil at `tip`."""
    d = np.array((0.45, -0.35, 0.82))
    d /= np.linalg.norm(d)
    side = np.cross((0, 0, 1.0), d)
    side /= np.linalg.norm(side)
    R = frame_from(d, side)
    blade = prism([(0, 0), (1.5, -1.6), (6.0, -1.9), (7.0, -0.6), (7.0, 0.6), (6.0, 1.9), (1.5, 1.6)], -0.12, 0.12, mat=mat("steel"), bevel=0.06)
    shank = rod((7.0, 0, 0), (8.6, 0, 0), 0.3, mat("steel_dark"))
    handle = lathe([(0, 0.6), (1.0, 0.85), (5.0, 0.8), (6.2, 0.6), (6.3, 0.01)], (8.6, 0, 0), (1, 0, 0), [mat("tool_handle")] * 4, seg=18)
    m = merge([blade, shank, handle]).xform(R, tuple(tip))
    m.O[:] = obj
    if hand:
        anchor = np.array(tip, float) + d * 12.4
        a = np.array((0.7, -0.6, 0.5))
        fwd = -(a - d * (a @ d))
        m = merge([m, hand_on("fist", anchor, frame_from(fwd, d), obj=obj + 1)])
    return m


def watering_can(spout, pour=1.0, obj=774, hand=True, yaw=-0.6, drop=9.0):
    """Watering can whose rose sits at `spout`, tipped forward by pour 0..1, stream falling to the soil."""
    s = np.array(spout, float)
    body = lathe([(0, 0.01), (0, 3.6), (6.4, 3.6), (6.6, 2.7), (6.7, 0.01)], (0, 0, 0), (0, 0, 1), [mat("can_green")] * 4, seg=28)
    sp = rod((-3.2, 0, 1.6), (-7.4, 0, 5.8), 0.6, mat("can_green"))
    rose = lathe([(0, 0.6), (1.1, 1.3), (1.2, 0.01)], (-7.4, 0, 5.8), (-0.72, 0, 0.69), [mat("can_green")] * 2, seg=18)
    hd = merge([rod((-1.6, 0, 6.5), (-0.6, 0, 9.2), 0.38, mat("can_green")), rod((-0.6, 0, 9.2), (2.4, 0, 9.2), 0.38, mat("can_green")),
                rod((2.4, 0, 9.2), (3.0, 0, 5.5), 0.38, mat("can_green"))])
    R = rot_z(yaw + (math.pi / 2 if VERT else 0.0)) @ rot_y(-0.55 * pour)
    tip_local = np.array((-8.3, 0, 6.7))
    off = s - R @ tip_local
    parts = [merge([body, sp, rose, hd]).xform(R, tuple(off))]
    if pour > 0.05:
        for k in range(4):
            o = np.array((0.35 * math.cos(k * 1.57), 0.35 * math.sin(k * 1.57), 0))
            bot = np.array((s[0] + o[0] * 2.2 - 0.8, s[1] + o[1] * 2.2, s[2] - drop * min(1.0, pour * 1.4)))
            parts.append(rod(tuple(s + o * 0.5), tuple(bot), 0.08, mat("water_blue"), seg=6))
    out = merge(parts)
    out.O[:] = obj
    if hand:
        d = R @ np.array((1.0, 0, 0))
        anchor = R @ np.array((0.9, 0, 9.2)) + off
        a = np.array(view((0.5, 0.8, 0.5)))  # cẳng tay đi về phía sau bên phải, không che bình
        fwd = -(a - d * (a @ d))
        out = merge([out, hand_on("fist", anchor, frame_from(fwd, d), obj=obj + 1)])
    return out


CHAIN_PITCH = 1.9


def part_top(kind):
    """Độ cao mặt trên của chi tiết xe máy nằm trên thảm (để vết bẩn, giọt dầu nằm đúng chỗ)."""
    return {"chain": 1.75, "disc": 0.62, "plug": 2.2}.get(kind, 1.0)


def chain_mesh(x0, x1, y, z0=0.0, obj=960):
    """Đoạn xích nằm thẳng dọc x (phóng to cho dễ nhìn)."""
    parts = []
    n = max(2, int((x1 - x0) / CHAIN_PITCH))
    for i in range(n):
        x = x0 + i * CHAIN_PITCH
        outer = i % 2 == 0
        w = 0.95 if outer else 0.72
        plate = _rounded_rect(x - 0.35, -0.7, x + CHAIN_PITCH + 0.35, 0.7, 0.6)
        for sgn in (-1, 1):
            parts.append(prism(plate, -0.12, 0.12, mat=mat("chain_steel" if outer else "chain_dark"), bevel=0.05).xform(rot_x(math.pi / 2), (0, y + sgn * w, z0 + 0.9)))
        parts.append(rod((x, y - 0.9, z0 + 0.9), (x, y + 0.9, z0 + 0.9), 0.48, mat("chain_dark"), seg=12))
        parts.append(rod((x, y - 1.15, z0 + 0.9), (x, y + 1.15, z0 + 0.9), 0.2, mat("chain_steel"), seg=8))
    m = merge(parts)
    m.O[:] = obj
    return m


def disc_mesh(cx, cy, R, z0=0.0, bolts=6, marked=(), obj=960):
    """Đĩa phanh nằm phẳng, lỗ khoan và bulông quanh tâm."""
    parts = [lathe([(0, R * 0.42), (0, R), (0.5, R), (0.5, R * 0.42), (0, R * 0.42)], (cx, cy, z0), (0, 0, 1), [mat("disc_steel")] * 4, seg=48)]
    parts.append(lathe([(0, R * 0.15), (0, R * 0.46), (0.55, R * 0.46), (0.55, R * 0.15), (0, R * 0.15)], (cx, cy, z0), (0, 0, 1), [mat("steel_dark")] * 4, seg=36))
    for k in range(18):
        a = k * 2 * math.pi / 18
        rr = R * (0.62 + 0.18 * (k % 2))
        parts.append(disc((cx + rr * math.cos(a), cy + rr * math.sin(a), z0 + 0.52), R * 0.035, mat("hole"), n=10))
    for i, (bx, by) in enumerate(bolt_points(cx, cy, R, bolts)):
        hexp = [(0.62 * math.cos(j * math.pi / 3), 0.62 * math.sin(j * math.pi / 3)) for j in range(6)]
        parts.append(prism(hexp, z0 + 0.55, z0 + 1.15, mat=mat("bolt_black"), bevel=0.06).xform(np.eye(3), (bx, by, 0)))
        if i in marked:
            parts.append(box(bx - 0.08, by - 0.55, bx + 0.08, by + 1.3, z0 + 0.58, z0 + 1.18, mat=mat("torque_mark"), bevel=0.02))
    m = merge(parts)
    m.O[:] = obj
    return m


def bolt_points(cx, cy, R, n=6):
    return [(cx + R * 0.32 * math.cos(i * 2 * math.pi / n + 0.3), cy + R * 0.32 * math.sin(i * 2 * math.pi / n + 0.3)) for i in range(n)]


def plug_mesh(x0, y, z0=0.0, obj=960):
    """Bugi nằm dọc x, đầu điện cực ở bên phải (phóng to 1.6 lần)."""
    k = 1.6
    prof = [(0, 0.01), (0, 0.45), (0.9, 0.45), (1.0, 0.65), (4.4, 0.62), (4.6, 0.75), (4.7, 0.55)]
    parts = [lathe([(s * k, r * k) for s, r in prof], (x0, y, z0 + 1.35), (1, 0, 0), [mat("plug_ceramic")] * 6, seg=20)]
    hexp = [(0.0, 1.05 * k * math.cos(j * math.pi / 3 + math.pi / 6)) for j in range(6)]
    parts.append(lathe([(0, 0.7 * k), (0, 1.0 * k), (1.1 * k, 1.0 * k), (1.1 * k, 0.7 * k)], (x0 + 4.7 * k, y, z0 + 1.35), (1, 0, 0), [mat("steel")] * 3, seg=6))
    t0 = x0 + 5.8 * k
    for j in range(8):
        parts.append(lathe([(0, 0.48 * k), (0.12 * k, 0.56 * k), (0.25 * k, 0.48 * k)], (t0 + j * 0.25 * k, y, z0 + 1.35), (1, 0, 0), [mat("steel")] * 2, seg=16))
    tip = t0 + 2.0 * k
    parts.append(rod((tip, y, z0 + 1.35), (tip + 0.5 * k, y, z0 + 1.35), 0.12 * k, mat("steel_dark")))
    parts.append(box(tip + 0.45 * k, -0.12 * k + y, tip + 0.62 * k, 0.12 * k + y, z0 + 1.35 - 0.45 * k, z0 + 1.35 + 0.32 * k, mat=mat("steel_dark"), bevel=0.02))
    parts.append(box(tip - 0.1 * k, -0.12 * k + y, tip + 0.62 * k, 0.12 * k + y, z0 + 1.35 - 0.62 * k, z0 + 1.35 - 0.45 * k, mat=mat("steel_dark"), bevel=0.02))
    m = merge(parts)
    m.O[:] = obj
    return m


def plug_gap_point(x0, y, z0=0.0):
    k = 1.6
    return (x0 + 5.8 * k + 2.0 * k + 0.55 * k, y, z0 + 1.35 + 0.18 * k)


def wrench(bolt, turn=0.0, obj=788, hand=True):
    """Cờ lê vòng ôm bulông, xoay quanh bulông theo turn (rad)."""
    R = rot_z(2.4 + turn)
    ring = lathe([(0, 0.75), (0, 1.25), (0.35, 1.25), (0.35, 0.75), (0, 0.75)], (0, 0, 0), (0, 0, 1), [mat("steel")] * 4, seg=20)
    arm = box(1.0, -0.5, 14.0, 0.5, 0.0, 0.35, mat=mat("steel"), bevel=0.12)
    m = merge([ring, arm]).xform(R, tuple(np.array(bolt, float)))
    m.O[:] = obj
    if hand:
        a = np.array(bolt, float) + R @ np.array((11.5, 0, 0.6))
        m = merge([m, hand_on("fist", a, R @ frame_from((0, 1.0, 0), (1.0, 0, 0.0)), obj=obj + 1)])
    return m


def wire_brush(pos, rz=0.0, obj=789, hand=True):
    """Bàn chải cước đang chà."""
    R = rot_z(rz)
    head = box(-3.0, -0.9, 3.0, 0.9, 0.7, 1.5, mat=mat("tool_handle"), bevel=0.2)
    bris = box(-2.8, -0.75, 2.8, 0.75, 0.0, 0.7, mat=mat("steel"), bevel=0.05)
    handle = box(3.0, -0.6, 11.0, 0.6, 0.9, 1.7, mat=mat("tool_handle"), bevel=0.3)
    m = merge([head, bris, handle]).xform(R, tuple(pos))
    m.O[:] = obj
    if hand:
        m = merge([m, hand_on("fist", np.array(pos) + R @ np.array((8.5, 0, 1.3)), R @ frame_from((0, 1.0, 0), (1.0, 0, 0.0)), obj=obj + 1)])
    return m


def feeler(gap, depth=1.0, obj=791, hand=True):
    """Thước lá nhét vào khe điện cực bugi từ phía trước."""
    g = np.array(gap, float)
    blade = box(-0.35, -9.0 * depth, 0.35, 0.6, -0.04, 0.04, mat=mat("steel"), bevel=0.01)
    hold = box(-1.2, -14.0 * depth - 1.0, 1.2, -9.0 * depth, -0.4, 0.4, mat=mat("tool_red"), bevel=0.2)
    m = merge([blade, hold]).xform(np.eye(3), tuple(g + (0, -0.6, 0)))
    m.O[:] = obj
    if hand:
        m = merge([m, hand_on("grab", g + (0.4, -12.5 * depth, 1.2), rot_z(1.6), obj=obj + 1)])
    return m


def pliers(jaw, back=(0.25, -0.75, 0.6), open_=0.0, kind="stripper", obj=792, hand=True, arm=(0.6, -0.7, 0.6)):
    """Kìm điện: mỏ kìm ôm dây tại `jaw`, cán đi ngược theo `back` (lên, về phía người xem).
    kind: stripper (kìm tuốt dây, mỏ có lỗ tuốt) hoặc cutter (kìm cắt). open_ 0 = khép, 1 = mở."""
    d = np.array(back, float)
    d /= np.linalg.norm(d)
    side = np.cross((0, 0, 1.0), d)
    side /= np.linalg.norm(side)
    up = np.cross(d, side)
    R = np.stack([d, side, up], axis=1)               # x: về phía cán, y: dọc dây, z: mặt mở mỏ
    a = 0.06 + 0.3 * open_
    piv = np.array((2.6, 0, 0))
    grip = "grip_red" if kind == "stripper" else "grip_blue"
    parts = []
    for sgn in (1, -1):                              # hai má kìm xoay quanh chốt
        Rj = rot_y(-sgn * a)
        jaw_poly = [(-0.2, -0.55), (2.8, -0.75), (2.8, 0.75), (-0.2, 0.55)]
        j = prism(jaw_poly, -0.28, 0.28, mat=mat("steel_dark"), bevel=0.08)
        j = j.xform(rot_x(math.pi / 2), (0, 0, 0))     # tấm mỏ đứng trong mặt x-z
        j = j.xform(np.eye(3), (0, 0, sgn * 0.32))
        j = j.xform(Rj, tuple(piv - Rj @ piv))
        parts.append(j)
        Rh = rot_y(sgn * (a * 0.9 + 0.08))
        h0 = piv + (0.4, 0, sgn * 0.25)
        h1 = piv + (11.0, 0, sgn * 0.9)
        parts.append(rod(tuple(Rh @ (h0 - piv) + piv), tuple(Rh @ (h1 - piv) + piv), 0.38, mat("steel_dark"), seg=10))
        g0, g1 = piv + (3.5, 0, sgn * 0.45), piv + (11.2, 0, sgn * 0.95)
        parts.append(lathe([(0, 0.55), (0.6, 0.62), (7.2, 0.6), (7.7, 0.4), (7.75, 0.01)], tuple(Rh @ (g0 - piv) + piv),
                           tuple(Rh @ (g1 - g0)), [mat(grip)] * 4, seg=14))
    parts.append(rod((piv[0], -0.5, 0), (piv[0], 0.5, 0), 0.42, mat("steel"), seg=12))   # chốt
    if kind == "stripper":                            # vạch lỗ tuốt trên má
        for k in range(4):
            x = 0.5 + k * 0.5
            parts.append(box(x - 0.06, -0.62, x + 0.06, 0.62, 0.28, 0.34, mat=mat("steel"), bevel=0.01))
    m = merge(parts).xform(R, tuple(np.array(jaw, float)))
    m.O[:] = obj
    if hand:
        anchor = np.array(jaw, float) + d * 10.5
        aa = np.array(arm, float)
        fwd = -(aa - d * (aa @ d))
        m = merge([m, hand_on("fist", anchor, frame_from(fwd, d), obj=obj + 1)])
    return m


def press_hand(pos, rz=2.2, obj=798):
    """Flat hand pressing on the work (smoothing tape)."""
    return hand_on("flat", np.array(pos, float) + (1.0, -0.5, 0.4), rot_z(rz), obj=obj)


def dust(seed, center, spread, z, n=60, age=1.0, obj=850, material="dust"):
    """Sawdust chips scattered around center; age 0..1 grows the pile."""
    rng = np.random.default_rng(seed)
    k = int(n * max(0.0, min(1.0, age)))
    if k <= 0:
        return None
    P = []
    base = np.array([[0.11, 0, 0], [-0.06, 0.1, 0], [-0.06, -0.1, 0], [0, 0, 0.09]])
    faces = [(0, 1, 3), (1, 2, 3), (2, 0, 3)]
    for i in range(n):
        r = rng.normal(0, 1, 2) * spread
        s = 0.5 + rng.random()
        a = rng.random() * 6.28
        if i >= k:
            continue
        pts = base * s @ rot_z(a).T + np.array([center[0] + r[0], center[1] + r[1], z + 0.01])
        for f in faces:
            P.append([pts[f[0]], pts[f[1]], pts[f[2]]])
    return Mesh(P, mat=mat(material), obj=obj, flags=1 | 4)
