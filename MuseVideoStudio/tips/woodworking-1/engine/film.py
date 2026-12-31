"""Shared scene dressing: materials, pieces, title graphics for every tip."""
import math
import os

from look import LOOK
from PIL import Image

import numpy as np

from scene import (lathe, Camera, Light, Mesh, merge, material, mat, prism, box, ribbon, rot_x, rot_y, rot_z, srgb,
                   WOOD, PLASTER, PAINT, METAL, MATTE, CLEAR, texture)
import props
from common import seg, pulse, clamp01

_ready = False

BRASS = (0.93, 0.70, 0.34)


_grain = None


def grain_map():
    """Grain detail from a photograph of real wood (ambientCG Wood026, CC0, via MatSynth)."""
    global _grain
    if _grain is None:
        _grain = texture(Image.open(os.path.join(os.environ.get("SCAN_ASSETS", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "scan")),
                                                 "wood_grain.png")))
    return _grain


def wood(name, light, dark, seed=0.0, spacing=0.55, inlay=None, top=1.2, **kw):
    opts = dict(spacing=spacing, warp=1.1, fiber=0.62, pore=0.16, rough=0.36, seed=seed, detail=grain_map(),
                detail_k=1.6)
    opts.update(kw)
    if inlay:
        offs, hw, depth, col = inlay
        opts["inlay"] = (offs, hw, depth, top, col)
    return material(name, WOOD, srgb(*light), srgb(*dark), **opts)


def setup():
    global _ready
    if _ready:
        return
    _ready = True
    props.setup_materials()
    props.setup_tool_materials()
    material("wall", PLASTER, srgb(227, 225, 219), fiber=0.05, pore=0.045, rough=0.95, f0=0.0)
    material("wall_warm", PLASTER, srgb(222, 214, 201), fiber=0.05, pore=0.045, rough=0.95, f0=0.0)
    material("wall_cool", PLASTER, srgb(206, 214, 220), fiber=0.05, pore=0.045, rough=0.95, f0=0.0)
    material("floor_grey", PLASTER, srgb(174, 167, 156), fiber=0.07, pore=0.11, rough=0.9, f0=0.0)
    material("wall_paint", PLASTER, srgb(238, 233, 222), fiber=0.025, pore=0.05, rough=0.95, f0=0.0)
    material("boxing", PLASTER, srgb(196, 188, 172), fiber=0.03, pore=0.05, rough=0.9, f0=0.0)     # painted pipe boxing
    # mặt bàn thợ: thảm xanh đậm, KHÔNG dùng vân gỗ (miếng gỗ đặt lên phải nổi hẳn)
    material("bench", PLASTER, srgb(*LOOK["bench"]), fiber=0.04, pore=0.06, rough=0.95, f0=0.0)
    material("mat_green", PLASTER, srgb(*LOOK["mat"]), fiber=0.04, pore=0.06, rough=0.95, f0=0.0)
    material("box_paint", PAINT, srgb(150, 163, 156), rough=0.62, f0=0.035)
    material("line_faint", MATTE, srgb(150, 146, 138), rough=0.8, f0=0.0)
    wood("cherry", (188, 112, 70), (128, 68, 40), seed=1.0, inlay=([-2.2, 2.2], 0.28, 0.35, BRASS))
    wood("floor_oak", (196, 158, 112), (150, 112, 74), seed=5.0)          # sàn phòng (mẹo mộc kiểu clip mẫu)
    wood("floor_dark", (92, 74, 62), (62, 48, 40), seed=7.0)
    wood("oak", (212, 166, 108), (152, 100, 56), seed=2.0)
    wood("oak_brass", (212, 166, 108), (152, 100, 56), seed=2.0, inlay=([-2.2, 2.2], 0.28, 0.35, (0.10, 0.09, 0.09)))
    wood("walnut", (122, 78, 50), (62, 38, 24), seed=3.0, pore=0.16, detail_k=1.8)
    wood("maple", (226, 192, 142), (184, 140, 92), seed=5.0, spacing=0.7, fiber=0.45, pore=0.10, detail_k=1.2)
    wood("pine", (232, 196, 138), (168, 100, 46), seed=6.0, spacing=0.8, fiber=0.6, pore=0.08)
    wood("teak", (170, 110, 60), (100, 60, 30), seed=7.0, detail_k=1.7)
    for k, (name, light, dark) in enumerate((("walnut", (122, 80, 54), (80, 52, 36)), ("cherry", (188, 116, 74), (146, 82, 50)),
                                             ("teak", (170, 112, 64), (126, 80, 44)))):
        wood("sawn_" + name, light, dark, seed=2.0 + k, spacing=0.42, warp=2.1, fiber=0.38, pore=0.08, detail_k=0.55)
    wood("bed_wood", (188, 146, 104), (158, 116, 78), seed=8.0, spacing=1.7, fiber=0.3, pore=0.08, detail_k=1.3)   # khung luống đất
    # ống nước: nhựa PVC trắng ngà, lòng ống tối hơn, cút nối xám
    material("pvc", PAINT, srgb(232, 232, 226), rough=0.38, f0=0.045)
    material("pvc_in", PAINT, srgb(150, 152, 150), rough=0.7, f0=0.02)
    material("pvc_grey", PAINT, srgb(150, 158, 166), rough=0.42, f0=0.045)
    material("pvc_blue", PAINT, srgb(70, 120, 190), rough=0.36, f0=0.045)
    material("pvc_primer", PAINT, srgb(128, 52, 168), rough=0.25, f0=0.06)     # lớp lót tím trước khi bôi keo
    # dây điện: vỏ nhựa các màu, lõi đồng, cút nối
    material("copper", METAL, srgb(214, 128, 80), rough=0.22)
    material("wire_red", PAINT, srgb(196, 36, 32), rough=0.32, f0=0.05)
    material("wire_blue", PAINT, srgb(36, 84, 176), rough=0.32, f0=0.05)
    material("wire_black", PAINT, srgb(30, 30, 32), rough=0.36, f0=0.05)
    material("wire_brown", PAINT, srgb(110, 66, 38), rough=0.34, f0=0.05)
    material("wire_green", PAINT, srgb(70, 150, 60), rough=0.32, f0=0.05)
    material("wire_grey", PAINT, srgb(170, 172, 176), rough=0.36, f0=0.05)
    material("connector_orange", PAINT, srgb(238, 122, 30), rough=0.3, f0=0.05)
    material("connector_clear", PAINT, srgb(226, 230, 232), rough=0.2, f0=0.06)
    # xe máy: thảm cao su, xích, đĩa phanh, bugi, dầu
    material("shop_mat", PLASTER, srgb(46, 48, 52), fiber=0.02, pore=0.6, rough=0.85, f0=0.02)
    material("chain_steel", METAL, (0.52, 0.53, 0.55), rough=0.3)
    material("chain_dark", METAL, (0.30, 0.30, 0.31), rough=0.4)
    material("disc_steel", METAL, (0.72, 0.73, 0.75), rough=0.18)
    material("bolt_black", METAL, (0.22, 0.22, 0.23), rough=0.35)
    material("plug_ceramic", PAINT, srgb(240, 238, 230), rough=0.15, f0=0.06)
    material("oil", PAINT, srgb(140, 96, 30), rough=0.05, f0=0.1)
    material("torque_mark", PAINT, srgb(250, 210, 40), rough=0.4, f0=0.04)
    # làm vườn: đất, lá, hoa, quả, vỏ bào phủ gốc
    material("soil", PLASTER, srgb(92, 66, 44), fiber=0.02, pore=0.95, rough=0.95, f0=0.0)
    material("soil_dark", PLASTER, srgb(48, 34, 24), fiber=0.02, pore=0.95, rough=0.95, f0=0.0)
    material("soil_wet", PLASTER, srgb(58, 40, 28), fiber=0.02, pore=0.9, rough=0.6, f0=0.03)
    material("leaf", PAINT, srgb(70, 140, 56), rough=0.45, f0=0.04)
    material("leaf_dark", PAINT, srgb(42, 104, 44), rough=0.45, f0=0.04)
    material("stem", PAINT, srgb(96, 150, 70), rough=0.5, f0=0.03)
    material("tomato_red", PAINT, srgb(214, 46, 32), rough=0.2, f0=0.06)
    material("petal_pink", PAINT, srgb(236, 120, 160), rough=0.4, f0=0.04)
    material("petal_yellow", PAINT, srgb(246, 200, 50), rough=0.4, f0=0.04)
    material("seed", PAINT, srgb(214, 190, 140), rough=0.5, f0=0.03)
    material("mulch", PLASTER, srgb(122, 82, 46), fiber=0.3, pore=0.5, rough=0.9, f0=0.0)
    material("can_green", PAINT, srgb(46, 120, 90), rough=0.3, f0=0.06)
    material("water_stream", CLEAR, srgb(170, 200, 230), alpha=0.35)
    material("water_blue", PAINT, srgb(120, 170, 220), rough=0.05, f0=0.1)
    # kìm điện: cán bọc nhựa đỏ / xanh
    material("grip_red", PAINT, srgb(200, 40, 36), rough=0.5, f0=0.04)
    material("grip_blue", PAINT, srgb(40, 90, 190), rough=0.5, f0=0.04)
    # dọn dẹp: mặt bếp, vết bẩn, bọt, nước, bột
    material("counter_white", PAINT, srgb(236, 234, 228), rough=0.25, f0=0.05)
    material("stove_glass", PAINT, srgb(22, 22, 24), rough=0.07, f0=0.08)
    material("stainless", METAL, (0.66, 0.67, 0.69), rough=0.22)
    material("tile_white", PAINT, srgb(240, 240, 236), rough=0.12, f0=0.06)
    material("granite_grey", PLASTER, srgb(120, 118, 114), fiber=0.02, pore=0.55, rough=0.35, f0=0.05)
    material("stain_grease", PAINT, srgb(92, 60, 24), rough=0.14, f0=0.07)
    material("stain_coffee", PAINT, srgb(92, 54, 30), rough=0.3, f0=0.05)
    material("stain_rust", PLASTER, srgb(168, 82, 36), fiber=0.02, pore=0.6, rough=0.8, f0=0.0)
    material("stain_lime", PLASTER, srgb(214, 214, 204), fiber=0.02, pore=0.7, rough=0.9, f0=0.0)
    material("stain_dirt", PLASTER, srgb(98, 84, 66), fiber=0.02, pore=0.6, rough=0.85, f0=0.0)
    material("water_drop", PAINT, srgb(200, 214, 226), rough=0.03, f0=0.12)
    material("foam", PLASTER, srgb(250, 250, 248), fiber=0.02, pore=0.7, rough=0.9, f0=0.0)
    material("powder", PLASTER, srgb(246, 244, 238), fiber=0.02, pore=0.8, rough=0.95, f0=0.0)
    material("sponge_yellow", PLASTER, srgb(240, 200, 60), fiber=0.05, pore=0.9, rough=0.9, f0=0.0)
    material("sponge_green", PLASTER, srgb(40, 120, 70), fiber=0.3, pore=0.6, rough=0.95, f0=0.0)
    material("cloth_blue", PLASTER, srgb(60, 130, 200), fiber=0.2, pore=0.8, rough=0.95, f0=0.0)
    material("bottle_clear", PAINT, srgb(214, 232, 240), rough=0.08, f0=0.08)
    material("bottle_head", PAINT, srgb(230, 70, 60), rough=0.35, f0=0.05)
    material("box_orange", PAINT, srgb(236, 120, 40), rough=0.5, f0=0.03)
    # sơn: băng dính giấy xanh, các màu sơn, tấm MDF
    material("tape_blue", PLASTER, srgb(64, 132, 214), fiber=0.04, pore=0.4, rough=0.85, f0=0.0)
    material("paint_white", PAINT, srgb(244, 242, 236), rough=0.3, f0=0.05)
    material("paint_navy", PAINT, srgb(36, 52, 92), rough=0.3, f0=0.05)
    material("paint_sage", PAINT, srgb(132, 158, 124), rough=0.3, f0=0.05)
    material("paint_terracotta", PAINT, srgb(196, 104, 70), rough=0.3, f0=0.05)
    material("paint_yellow", PAINT, srgb(240, 196, 60), rough=0.3, f0=0.05)
    material("paint_black", PAINT, srgb(28, 28, 30), rough=0.3, f0=0.05)
    material("mdf", PLASTER, srgb(196, 160, 118), fiber=0.08, pore=0.45, rough=0.8, f0=0.02)


def ground(matname="wall", z=0.0):
    return box(-260, -200, 260, 330, z - 2.0, z, mat=mat(matname), bevel=0, obj=1, bottom=False, flags=1 | 32)


class Piece:
    """A flat workpiece cut from stock: its wood pattern travels with it."""

    def __init__(self, poly, z0, z1, matname, obj, bevel=0.09, centre=None):
        self.poly = np.array(poly, float)
        self.z0, self.z1 = z0, z1
        self.mesh = prism(self.poly, z0, z1, mat=mat(matname), bevel=bevel, obj=obj)
        if centre is None:
            centre = (self.poly[:, 0].min() + self.poly[:, 0].max()) / 2, (self.poly[:, 1].min() + self.poly[:, 1].max()) / 2
        self.c = np.array([centre[0], centre[1], (z0 + z1) / 2.0])
        self.obj = obj
        self.extra = []  # meshes glued to the piece, in stock coordinates

    def matrix(self, st):
        """Pose st = (x, y, z, rz, rx): the piece centre goes to (x, y), lifted by z."""
        x, y, z, rz, rx = st
        R = rot_z(rz) @ rot_x(rx)
        t = np.array([x, y, z + self.c[2]]) - R @ self.c
        return R, t

    def at(self, st, extra=True):
        R, t = self.matrix(st)
        m = self.mesh.xform(R, t)
        if extra and self.extra:
            m = merge([m] + [e.xform(R, t) for e in self.extra])
        return m

    def outline(self, st, z=None):
        R, t = self.matrix(st)
        z = self.z1 if z is None else z
        pts = np.concatenate([self.poly, np.full((len(self.poly), 1), z)], axis=1)
        return pts @ R.T + t


class PipePiece(Piece):
    """A length of round pipe lying along x. The footprint (poly) is the rectangle under it, so cuts and marks
    work like on a board; the mesh is a tube with a wall, its inside visible at the cut ends."""

    def __init__(self, poly, z0, z1, matname, obj, bevel=0.0, centre=None, wall=0.12):
        self.poly = np.array(poly, float)
        self.z0, self.z1 = z0, z1
        x0, x1 = float(self.poly[:, 0].min()), float(self.poly[:, 0].max())
        y0, y1 = float(self.poly[:, 1].min()), float(self.poly[:, 1].max())
        r = (z1 - z0) / 2.0
        ri = max(0.05, r * (1.0 - wall))
        L = max(0.05, x1 - x0)
        prof = [(0, ri), (0, r), (L, r), (L, ri), (0, ri)]
        mats = [mat(matname), mat(matname), mat(matname), mat("pvc_in")]
        self.mesh = lathe(prof, (x0, (y0 + y1) / 2.0, z0 + r), (1.0, 0.0, 0.0), mats, seg=36, obj=obj)
        if centre is None:
            centre = (x0 + x1) / 2, (y0 + y1) / 2
        self.c = np.array([centre[0], centre[1], (z0 + z1) / 2.0])
        self.obj = obj
        self.extra = []


class CablePiece(Piece):
    """A length of insulated wire lying along x: solid, the copper core shows at a cut end."""

    def __init__(self, poly, z0, z1, matname, obj, bevel=0.0, centre=None, core=0.42):
        self.poly = np.array(poly, float)
        self.z0, self.z1 = z0, z1
        x0, x1 = float(self.poly[:, 0].min()), float(self.poly[:, 0].max())
        y0, y1 = float(self.poly[:, 1].min()), float(self.poly[:, 1].max())
        r = (z1 - z0) / 2.0
        rc = r * core
        L = max(0.05, x1 - x0)
        prof = [(0, 0.001), (0, rc), (0, r), (L, r), (L, rc), (L, 0.001)]
        mats = [mat("copper"), mat(matname), mat(matname), mat(matname), mat("copper")]
        self.mesh = lathe(prof, (x0, (y0 + y1) / 2.0, z0 + r), (1.0, 0.0, 0.0), mats, seg=28, obj=obj)
        if centre is None:
            centre = (x0 + x1) / 2, (y0 + y1) / 2
        self.c = np.array([centre[0], centre[1], (z0 + z1) / 2.0])
        self.obj = obj
        self.extra = []


def chrome(S, t, n, title, tools):
    """Title card, tool list and step chips, common to every tip."""
    out = []                                   # no progress bar (the viewer asked for it gone)
    intro = S["intro"]
    big = 1.0 - seg(t, 2.3, 2.9)
    if big > 0:
        out.append(("card", n, title, min(seg(t, 0.15, 0.55), big), "big"))
    small = seg(t, 2.7, 3.3)
    if small > 0:
        out.append(("card", n, title, small * (1 - seg(t, S.total - 0.6, S.total - 0.3)), "small"))
    a = pulse(t, max(3.0, intro.t0 + 2.6), intro.t1 - 0.05, 0.35)
    if a > 0:
        out.append(("tools", tools, a))
    for b in S.beats.values():
        if b.label:
            a = pulse(t, b.t0 + 0.05, b.t1 - 0.05, 0.3)
            if a > 0:
                out.append(("chip", b.step, b.label, a))
        extra = _extra(n, b.key)
        if extra:                                  # lời mách thêm Muse viết cho bước này: hiện ở góc dưới
            a = pulse(t, b.t0 + (b.t1 - b.t0) * 0.45, b.t1 - 0.1, 0.35)
            if a > 0:
                out.append(("tip", extra, a))
    return out


def _extra(n, key):
    import script
    from scene import VERT
    if VERT or not getattr(script, "GEN", None):
        return None
    text = str(script.EXTRA.get((n, key)) or "").strip()
    return text if 0 < len(text) <= 130 else None


class Scene:
    """One tip: its clock, its frames, its sounds."""

    def __init__(self, S, frame, sfx, light=None):
        self.S = S
        self.frame = frame
        self.sfx = sfx
        self.light = light or Light()
        self.total = S.total


def path_length(pts):
    return float(np.sum(np.linalg.norm(np.diff(np.array(pts, float), axis=0), axis=1)))
