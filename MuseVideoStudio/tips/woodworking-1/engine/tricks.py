"""Muse: the trick itself, shown on the pipe.

A pipe tip's actions (measure, cut, glue, fitting…) are the same in every video; what makes a tip worth
watching is the one thing it teaches. These are picked from the words of the step, so the picture shows
what the voice is saying: the paper wrapped round the pipe, the depth that goes into the socket, the
line carried across onto the fitting, sanding inside the bore, primer inside the socket, the quarter
turn and the hold.

Bench coordinates: x along the pipe, y away from the viewer, z up.
"""
import math
import re

import numpy as np

import props
from common import clamp01, seg, pulse
from scene import Mesh, mat, material, srgb, lathe, rod, merge, CLEAR, PAINT

_ready = False


def _materials():
    global _ready
    if _ready:
        return
    _ready = True
    material("kraft_paper", PAINT, srgb(255, 226, 150), rough=0.75, f0=0.02)
    material("paper_edge", PAINT, srgb(128, 84, 40), rough=0.75, f0=0.02)
    material("clear_fit", CLEAR, srgb(150, 195, 240), alpha=0.34)
    material("depth_ink", PAINT, srgb(200, 38, 30), rough=0.5, f0=0.02)


def words(step):
    return " ".join(list(step.get("say") or []) + [str(step.get("label") or ""), str(step.get("extra") or "")]).lower()


def _smooth(k):
    k = clamp01(k)
    return k * k * (3 - 2 * k)


def band(origin, axis, r, s0, s1, a0, a1, name, obj, inward=False, n=48):
    """Part of a tube wall: angles a0..a1 round `axis` (0 = up, or away from the viewer for an upright axis)."""
    d = np.array(axis, float)
    d /= np.linalg.norm(d)
    up = np.array([0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = up - d * float(up @ d)
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    k = max(2, int(n * abs(a1 - a0) / (2 * math.pi)))
    P, N = [], []
    o = np.array(origin, float)
    for i in range(k):
        q0, q1 = a0 + (a1 - a0) * i / k, a0 + (a1 - a0) * (i + 1) / k
        e0, e1 = u * math.cos(q0) + v * math.sin(q0), u * math.cos(q1) + v * math.sin(q1)
        c = [o + d * s0 + e0 * r, o + d * s0 + e1 * r, o + d * s1 + e1 * r, o + d * s1 + e0 * r]
        nn = [e0, e1, e1, e0]
        for tri in ((0, 1, 2), (0, 2, 3)):
            P.append([c[j] for j in tri])
            N.append([-nn[j] if inward else nn[j] for j in tri])
    return Mesh(P, N=N, mat=mat(name), obj=obj, flags=16)


def paper_wrap(x, y, z, r, k, width=5.6, obj=930):
    """A sheet going round the pipe, its right edge at x. k 0..1: from lying over the back to edges meeting."""
    _materials()
    total = 2 * math.pi * 1.04
    a0 = 1.25                                    # starts at the back, comes over the top toward the viewer
    a = a0 - total * _smooth(k)
    ms = [band((x - width, y, z), (1, 0, 0), r + 0.09, 0.0, width, a, a0, "kraft_paper", obj),
          band((x - 0.3, y, z), (1, 0, 0), r + 0.12, 0.0, 0.3, a, a0, "paper_edge", obj),
          band((x - width, y, z), (1, 0, 0), r + 0.12, 0.0, 0.3, a, a0, "paper_edge", obj)]
    for k_ in range(1, 4):                                       # ruled lines, so it reads as a sheet of paper
        ms.append(band((x - width + width * k_ / 4.0, y, z), (1, 0, 0), r + 0.11, 0.0, 0.09, a, a0, "paper_edge", obj))
    rest = total * (r + 0.09) * (1.0 - _smooth(k))          # what is still flat, hanging off along the tangent
    if rest > 0.15:
        d = np.array([1.0, 0.0, 0.0])
        u = np.array([0.0, 0.0, 1.0])
        v = np.cross(d, u)
        e = u * math.cos(a) + v * math.sin(a)
        tang = -(-u * math.sin(a) + v * math.cos(a))         # the way the loose end points
        p = np.array([x - width, y, z]) + e * (r + 0.09)
        q = [p, p + d * width, p + d * width + tang * rest, p + tang * rest]
        ms.append(Mesh([[q[0], q[1], q[2]], [q[0], q[2], q[3]]], mat=mat("kraft_paper"), obj=obj, flags=16))
    return merge(ms)


def ring(x, y, z, r, width=0.32, name="depth_ink", obj=935):
    _materials()
    return band((x - width / 2, y, z), (1, 0, 0), r + 0.05, 0.0, width, 0.0, 2 * math.pi, name, obj)


def see_through_socket(x0, x1, y, z, r, obj=940):
    """A coupling you can look into: the pipe inside shows how far it goes."""
    _materials()
    a, b = sorted((x0, x1))
    body = band((a, y, z), (1, 0, 0), r * 1.24, 0.0, b - a, 0.0, 2 * math.pi, "clear_fit", obj)
    rims = [lathe([(0, r * 1.05), (0, r * 1.34), (0.35, r * 1.34), (0.35, r * 1.05)], (s, y, z), (1, 0, 0),
                  [mat("pvc_grey")] * 3, seg=36, obj=obj + 1) for s in (a, b - 0.35)]
    return merge([body] + rims)


def roll(tip, d, t, obj=945):
    """Sandpaper rolled into a tube, going into the bore. `d`: from the tip back toward the hand."""
    _materials()
    d = np.array(d, float)
    d /= np.linalg.norm(d)
    tip = np.array(tip, float)
    ms = [rod(tuple(tip), tuple(tip + d * 12.0), 1.05, mat("sandpaper"), seg=20, obj=obj)]
    up = np.array([0.0, 0.0, 1.0])
    u = up - d * float(up @ d)
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    for k in range(3):                                   # the rolled edges, so it can be seen turning
        a = t * 9.0 + k * 2.1
        e = (u * math.cos(a) + v * math.sin(a)) * 1.07
        ms.append(rod(tuple(tip + e), tuple(tip + e + d * 11.6), 0.13, mat("paper_edge"), seg=6, obj=obj + 1))
    return merge(ms)


def socket_standing(base, d, r, shape, coat, obj=950):
    """A fitting stood on the mat with a socket facing `d`; coat 0..1 = how far round the primer has gone."""
    _materials()
    d = np.array(d, float)
    d /= np.linalg.norm(d)
    base = np.array(base, float)
    R, ri, L = r * 1.5, r * 1.06, r * 3.2
    ms = [lathe([(0, 0.01), (0, R), (L, R), (L, ri), (L - 2.6, ri), (L - 2.6, 0.01)], tuple(base), tuple(d),
                [mat("pvc_grey")] * 3 + [mat("pvc_in")] * 2, seg=40, obj=obj)]
    if shape in ("elbow", "tee"):
        side = np.cross(d, (0.0, 0.0, 1.0))
        side /= np.linalg.norm(side)
        for sg in ((1,) if shape == "elbow" else (1, -1)):
            ms.append(rod(tuple(base + d * r * 0.9), tuple(base + d * r * 0.9 + side * sg * r * 2.6), R * 0.96, mat("pvc_grey"), seg=28, obj=obj))
    if coat > 0.02:
        ms.append(band(tuple(base), tuple(d), ri - 0.04, L - 2.2, L - 0.04, 0.0, 2 * math.pi * clamp01(coat), "pvc_primer", obj + 1, inward=True))
        ms.append(band(tuple(base + d * (L + 0.03)), tuple(d), ri + 0.12, 0.0, 0.16, 0.0, 2 * math.pi * clamp01(coat), "pvc_primer", obj + 1))
    return merge(ms), tuple(base + d * L), ri


# ------------------------------------------------------------------ which trick is this step about
def wants_paper(step):
    return bool(re.search(r"\bpaper\b(?!s)", words(step))) and "sandpaper" not in str(step.get("label") or "").lower()


def wants_depth(step):
    w = words(step)
    return "socket" in w and bool(re.search(r"\b(deep|depth|slides? in|how far)\b", w))


def wants_across(step):
    return bool(re.search(r"\b(across|onto)\b", words(step))) and "line" in words(step)


def wants_inside(step):
    """'only' = the step is about the bore; 'both' = inside and out; None."""
    w = words(step)
    if re.search(r"inside and out|outside and in", w):
        return "both"
    if re.search(r"inside (lip|edge|of the pipe|too)|inner (lip|edge|burr)|smooth the inside|inside the (pipe|bore|end)", w):
        return "only"
    return None


def wants_socket_coat(step):
    """'only' / 'both' when the step brushes the inside of the fitting's socket."""
    w = words(step)
    if not re.search(r"(inside|into)[^.]{0,30}\bsocket|socket[^.]{0,20}\binside|inside the (tee|elbow|coupling|fitting)", w):
        return None
    if not re.search(r"primer|cement|glue|brush|coat", w):
        return None
    return "both" if re.search(r"pipe end and|pipe and|both the pipe", w) else "only"


def wants_twist(step):
    return bool(re.search(r"quarter turn|quarter-turn|\btwist", words(step)))


def wants_hold(step):
    return bool(re.search(r"\bhold\b[^.]{0,40}\bseconds|hold it (still|perfectly)", words(step)))
