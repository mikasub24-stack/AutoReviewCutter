# -*- coding: utf-8 -*-
"""Cat theo loi review: ghep tung cau voi video/canh phu hop, moi canh <= Lmax giay, cach nhau >= gap giay trong cung video."""
import os, re, math, zlib, subprocess
from functools import lru_cache
import numpy as np
from . import core
from .embed import unaccent

ROLE_WORDS = [
    ("outro", ["dang ky", "theo doi", "like", "binh luan", "chia se", "cam on", "tam biet", "hen gap lai", "kinh chao", "subscribe", "nhan nut"]),
    ("emotion", ["choang", "soc ", "bat ngo", "khong the tin", "wow", "tuyet voi", "hoanh trang", "kinh ngac", "an tuong", "dinh cao", "tuyet dep", "ngo ngang", "dia chan", "ky quan"]),
    ("transition", ["hay cung", "bay gio", "tiep theo", "khoa chat", "bat dau", "tiep tuc", "chung ta", "hanh trinh", "hanh trinh", "buoc sang", "quay lai", "truoc het", "sau do"]),
    ("person", ["du khach", "anh chang", "co gai", "chang trai", "gia dinh", "cap doi", "ban tre", "nguoi dan", "nam du", "nu du", "ban than", "toi "]),
]


def role_of(text, i, n):
    t = " " + unaccent(text) + " "
    for r, ws in ROLE_WORDS:
        if any(w in t for w in ws):
            return r
    if i == 0 or (i < max(2, n * 0.04) and "?" in text):
        return "hook"
    if "?" in text and i > n * 0.9:
        return "outro"
    return "info"


_GENERIC = {"video", "clip", "vid", "part", "tap", "phan", "doan", "mp4", "mov", "final", "copy"}


def name_phrase(path):
    s = unaccent(os.path.splitext(os.path.basename(path))[0])
    s = re.sub(r"[_\-\.]+", " ", s)
    w = [x for x in s.split() if not x.isdigit() and not re.fullmatch(r"s\d+|p\d+|v\d+", x) and x not in _GENERIC]
    return " ".join(w).strip()


# ------------------------------------------------------------------ cau
def build_sentences(segs, total, min_len=1.5):
    """segs [(t0,t1,text)] -> cau lien tiep phu kin 0..total (cau qua ngan gop vao cau ke)."""
    segs = [s for s in segs if s[2].strip()]
    if not segs:
        return []
    items = [[a, b, t] for a, b, t in segs]
    # moi cau keo dai den het khoang lang truoc cau ke tiep
    for i, it in enumerate(items):
        it[1] = items[i + 1][0] if i + 1 < len(items) else total
    items[0][0] = 0.0
    k = 0
    while k < len(items):
        if items[k][1] - items[k][0] < min_len and len(items) > 1:
            j = k + 1 if k + 1 < len(items) else k - 1
            a, b = (k, j) if j > k else (j, k)
            items[a] = [items[a][0], items[b][1], items[a][2] + " " + items[b][2]]
            del items[b]
            k = max(0, k - 1)
        else:
            k += 1
    return [dict(t0=a, t1=b, text=t.strip()) for a, b, t in items]


# ------------------------------------------------------------------ nghe + chuan bi video
STILL = core.STILL
frame_flags = core.frame_flags
BIG_REF = 0.08          # dien tich "nguoi" (uoc luong, ti le khung) duoc coi la to/ro hoan toan
BIG_MIN = 0.02          # nho hon muc nay = nguoi o xa / nen: khong tinh la "co nguoi" khi chon canh nghiem ngat
# CANH MAT TO / NGUOI NOI TRUOC CAMERA (kieu selfie, vlog, phong van): khong dep, lai hay trung nhat khi khop loi (vi nguoi do dang noi).
HEAD_LO, HEAD_HI = 0.012, 0.04     # dien tich khuon mat (ti le ca khung): tu LO bat dau tinh la mat to, tu HI la mat to hoan toan (0.026 ~ ban than tro len)
HEAD_BAN = 0.5                     # head >= muc nay = canh mat to / nguoi noi: LOAI (chi dung lai khi het canh khac)
TALK_FACE, TALK_COV = 0.010, 0.35  # co khuon mat >= 0.8% khung VA tieng goc dang noi >= 35% canh = nguoi dang noi (hoi thoai / noi voi may quay)
W_HEAD = 1.6                       # tru diem canh mat to (lon hon moi diem cong khop loi + nhan vat chinh cong lai)
BODY_TALK = 0.06                   # khong thay mat nhung co khung nguoi >= 6% khung + tieng goc dang noi = nguoi dang noi truoc may
# CHONG TRUNG CANH (tranh bi quet ban quyen: 2 canh lien tiep cung 1 canh goc = ~8s lien tuc cua video goc)
HARD_FLOOR = 3.0                   # khoang cach nho nhat (giay) giua 2 doan cung video, KHONG BAO GIO ha xuong thap hon (va luon khac canh goc)
SCENE_LONG, SCENE_LONG_GAP = 30.0, 12.0   # canh goc ngan: moi canh chi lay TOI DA 1 doan; canh goc dai (>= 30s): lay duoc them nhung cach nhau >= 12s
NB_GAP, NB_HARD = 20.0, 10.0       # 2 canh LIEN TIEP tren dong thoi gian ma cung video: uu tien cach >= 20s trong video goc, KHONG BAO GIO < 10s
WIN_Q_MIN = 0.30                   # diem hinh trung binh toi thieu cua mot cua so ung vien (nang tu 0.20: bo canh mo / toi / chay sang, uu tien canh dep)
W_SCENIC = 0.30                    # cong diem canh khong co nguoi to / khong mat to (phong canh, canh dep)


def _ramp(x, lo, hi):
    return float(min(1.0, max(0.0, (x - lo) / max(hi - lo, 1e-9))))


def prep_video(path, d, segs, emb, Lmax, step=0.5, pp=None, min_len=None):
    """Tao cac cua so ung vien (dai <= Lmax) kem diem hinh + vec y nghia loi noi quanh cua so.
    BO cac cua so: nen den / do hoa-chu (vd man hinh 'like, share, subscribe'), canh tinh khong chuyen dong.
    pp = ket qua core.detect_people (hoac None): danh dau cua so co nguoi + chuyen dong (tier 0)."""
    q = core.quality(d)
    base = core.candidates(d, Lmax, 0.35, step, 1.0, min_len=(min_len if min_len else min(2.0, Lmax)), gap=1.0)
    med = float(np.median(d["diff"])) + 1e-3
    segv = emb.encode([s[2] for s in segs]) if segs else np.zeros((0, emb.encode(["a"]).shape[1]), np.float32)
    ends = np.array([s[1] for s in segs]) if segs else np.zeros(0)
    black, gfx = frame_flags(d)
    have_m = "mfrac" in d and len(d["mfrac"]) == len(d["mean"])
    have_s = "sat" in d and len(d["sat"]) == len(d["mean"])
    n_all = n_gfx = 0
    cand = []
    for c in base:
        i0, i1 = int(round(c["start"] * core.FPS)), max(int(round(c["start"] * core.FPS)) + 1, int(round(c["end"] * core.FPS)))
        n_all += 1
        if (black[i0:i1] | gfx[i0:i1]).any():
            n_gfx += 1                                   # co khung nen den / chu / do hoa
            continue
        seg = q[i0:i1]
        if len(seg) == 0 or seg.mean() < WIN_Q_MIN or seg.min() == 0:
            n_all -= 1
            continue
        mot = float(d["mfrac"][i0 + 1:i1].mean()) if have_m and i1 - i0 > 1 else 0.05
        m = float(d["diff"][i0:i1].mean()) / med
        vec = None
        if len(segs):
            a, b = c["start"] - 1.5, c["end"] + 1.5
            lo = int(np.searchsorted(ends, a))
            idx = [k for k in range(lo, len(segs)) if segs[k][0] <= b]
            idx = [k for k in idx if segs[k][1] >= a]
            if idx:
                v = segv[idx].mean(axis=0)
                n = np.linalg.norm(v)
                vec = v / n if n > 0 else None
        qq = float(seg.mean())
        if have_s:
            qq = 0.85 * qq + 0.15 * min(float(d["sat"][i0:i1].mean()) / 0.30, 1.0)          # mau sac tuoi = dep hon
        ppl = None
        big = 0.0
        fa = 0.0                                         # khuon mat to nhat trong canh (ti le khung)
        if pp is not None and len(pp["p"]):
            st_ = float(pp.get("step", 1.0)) or 1.0
            j0, j1 = int(math.floor(c["start"] / st_)), int(math.floor(c["end"] / st_)) + 1
            sg = pp["p"][j0:j1]
            ppl = float(sg.mean()) if len(sg) else 0.0
            if "a" in pp and len(pp["a"]):
                ag = pp["a"][j0:j1]
                big = float(ag.max()) if len(ag) else 0.0           # nguoi to/ro (nhan vat chinh thuong o gan may) khac nguoi di duong o xa
            ff = pp.get("f")
            if ff is not None and len(ff):
                fg = ff[j0:j1]
                fa = float(fg.max()) if len(fg) else 0.0
            else:
                fa = big / 3.0                                     # cache cu khong co dien tich mat: uoc luong tu khung nguoi
        prom = min(1.0, big / BIG_REF)
        talk = 0.0                                       # ti le canh ma tieng goc cua video dang co NGUOI NOI
        if len(segs):
            for k in range(int(np.searchsorted(ends, c["start"])), len(segs)):
                if segs[k][0] >= c["end"]:
                    break
                ov = min(segs[k][1], c["end"]) - max(segs[k][0], c["start"])
                if ov > 0:
                    talk += ov
            talk = min(1.0, talk / max(c["end"] - c["start"], 0.1))
        head, scn = _head_of(fa, talk, big, prom)
        pm = (ppl or 0.0) * min(1.0, mot / 0.03) * (0.5 + 0.5 * prom)
        has_a = pp is not None and "a" in pp and len(pp["a"]) > 0
        ptier = 0 if (ppl is not None and ppl >= 0.5 and mot >= 0.01 and (big >= BIG_MIN or not has_a)) else 1
        cand.append(dict(start=c["start"], end=c["end"], q=qq, m=m, c=float(np.clip(d["std"][i0:i1].mean() / 45.0, 0, 1)),
                         tf=c["start"] / max(d["dur"], 1.0), sc0=round(float(c["scene"][0]), 2), sc1=round(float(c["scene"][1]), 2), vec=vec, face=ppl, ppl=ppl, mot=mot, pm=pm, big=big, main=0.0, fa=fa, talk=talk, head=head, scn=scn,
                         ptier=ptier, tier=1 + ptier))                # tier: 0 = co nhan vat chinh, 1 = co nguoi cu dong, 2 = con lai
    # Gate was applied before ranking. Never restore stills to fill missing slots.
    n_still=0
    wins=cand
    # ma tran de tinh nhanh
    dim = segv.shape[1]
    M = np.zeros((len(wins), dim), np.float32)
    for i, w in enumerate(wins):
        if w["vec"] is not None:
            M[i] = w["vec"]
    return dict(path=path, dur=d["dur"], wins=wins, allowed=core.make_window_filter(d), M=M, segs=segs, segv=segv, has_ppl=pp is not None,
                stats=dict(total=n_all, gfx=n_gfx, still=n_still, screen_seconds=float(core.screen_mask(d).sum())/core.FPS, kept=len(wins), tier0=sum(1 for w in wins if w["tier"] == 0), head=sum(1 for w in wins if w["head"] >= HEAD_BAN)))


def _head_of(fa, talk, big, prom):
    """fa: khuon mat to nhat (ti le khung), talk: ti le canh co nguoi noi (tieng goc), big: khung nguoi to nhat, prom: do 'to' cua nguoi. -> (head 0..1, scn 0..1)"""
    head = _ramp(fa, HEAD_LO, HEAD_HI)
    if fa >= TALK_FACE and talk >= TALK_COV:
        head = max(head, 0.7)                            # thay mat + nghe noi = nguoi dang noi truoc may
    elif talk >= TALK_COV and big >= BODY_TALK:
        head = max(head, 0.6)                            # bo nhan dien mat bo sot nhung thay nguoi to + nghe noi
    scn = (1.0 - head) * (1.0 - prom)                    # 1 = khong co nguoi to nao: canh phong canh
    return head, scn


def apply_faces(vids, trk):
    """trk: moi video mot dict(step, a) (faces.face_track) hoac None. Cap nhat lai do 'mat to' bang khuon mat do bo nhan dien YuNet tim thay
    (lay max voi ket qua bo co ban). Tra ve so cua so mat to."""
    n = 0
    for v, tr in zip(vids, trk):
        if tr is None:
            continue
        v.pop("A", None)
        v["has_faces"] = True
        st_ = float(tr["step"]) or 1.0
        for w in v["wins"]:
            j0, j1 = int(math.floor(w["start"] / st_)), int(math.floor(w["end"] / st_)) + 1
            sg = tr["a"][j0:j1]
            fa = max(float(w.get("fa", 0.0)), float(sg.max()) if len(sg) else 0.0)
            w["fa"] = fa
            big = float(w.get("big", 0.0))
            prom = min(1.0, big / BIG_REF)
            w["head"], w["scn"] = _head_of(fa, float(w.get("talk", 0.0)), big, prom)
            n += w["head"] >= HEAD_BAN
    return int(n)


def apply_main(vids, pres, thr=0.5):
    """pres: moi video mot dict(step, m) (do ro cua nhan vat chinh o tung khung lay mau) hoac None. Gan w['main'] va tier lai cho moi cua so:
    0 = co nhan vat chinh + chuyen dong, 1 = co nguoi cu dong, 2 = con lai. Tra ve so cua so tier 0."""
    n0 = 0
    for v, pr in zip(vids, pres):
        v.pop("A", None)
        v["has_main"] = pr is not None
        for w in v["wins"]:
            m = 0.0
            if pr is not None:
                st_ = float(pr["step"]) or 1.0
                j0, j1 = int(math.floor(w["start"] / st_)), int(math.floor(w["end"] / st_)) + 1
                sg = pr["m"][j0:j1]
                m = float(sg.mean()) if len(sg) else 0.0
            w["main"] = m
            if pr is not None and m >= thr and w["mot"] >= 0.01:
                w["tier"] = 0
                n0 += 1
            else:
                w["tier"] = 1 + w.get("ptier", 1)
    return n0


def face_score(path, t):
    """0..1: co khuon mat trong khung ngay tai t (can opencv; khong co thi 0)."""
    try:
        import cv2
        tmp = os.path.join(os.path.expanduser("~"), "SmartCutData", "face_tmp.jpg")
        os.makedirs(os.path.dirname(tmp), exist_ok=True)
        core.run([core.ffmpeg(), "-y", "-v", "error", "-ss", "%.2f" % t, "-i", path, "-frames:v", "1", "-vf", "scale=480:-2", tmp])
        im = cv2.imread(tmp, 0)
        if im is None:
            return 0.0
        cc = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))
        f = cc.detectMultiScale(im, 1.2, 5, minSize=(40, 40))
        return float(min(1.0, len(f) * 0.6)) if len(f) else 0.0
    except Exception:
        return 0.0


# ------------------------------------------------------------------ hieu hinh anh (CLIP)
W_VIS = 0.9             # diem cong cho canh co HINH khop cau (cau khong co loi khop trong tieng goc)
W_VIS_ANCHOR = 0.9      # nhu tren nhung o luot "cau diem nhan" (cong them voi diem khop loi thoai)
W_VIS_ASSIGN = 0.6      # trong ghep cau -> video
VIS_SPAN = 0.06         # do chenh cosine (so voi trung vi cua cau) duoc tinh la khop hoan toan (=1.0)
VIS_GATE = 0.40         # duoi muc nay coi nhu khong khop (tranh nhieu)
VIS_OK = 0.50           # tu muc nay moi ghi "khop hinh anh" tren canh
VIS_ANCHOR = 0.80       # cau co it nhat 1 canh khop >= muc nay trong video duoc gan => cau diem nhan bang hinh
VIS_ABS = 0.20          # va cosine tuyet doi cua canh do >= muc nay (tranh cau chung chung ma may vo tinh co 1 canh "cao")


def attach_visual(vids, T):
    """T: (so cau, dim) vec CLIP cua cau tieng Anh (hang 0 = cau khong co ban dich). vids[v]["VM"]: (so cua so, dim) vec CLIP cua tung cua so (0 = khong co khung).
    Ghi vao tung video: VS (so cau x so cua so, 0..1: do khop da hieu chinh theo tung cau), VSMAX, VRMAX (khop nhat cua moi cau trong video do).
    Hieu chinh: cosine - trung vi cosine cua cau do tren MOI cua so cua MOI video, chia VIS_SPAN. Tra ve so cau co vec."""
    T = np.asarray(T, np.float32)
    has = np.linalg.norm(T, axis=1) > 0 if len(T) else np.zeros(0, bool)
    parts = []
    for v in vids:
        M = v.get("VM")
        if M is None or not len(M) or not has.any():
            v.pop("VS", None), v.pop("VSMAX", None), v.pop("VRMAX", None)
            continue
        valid = np.linalg.norm(M, axis=1) > 0
        C = (T @ M.T).astype(np.float32)
        C[:, ~valid] = -1.0
        v["_C"], v["_valid"] = C, valid
        parts.append((C, valid))
    if not parts:
        return int(has.sum())
    tot = sum(int(vl.sum()) for _, vl in parts)
    stride = max(1, tot // 20000)
    samp = np.concatenate([C[:, vl][:, ::stride] for C, vl in parts], axis=1) if tot else np.zeros((len(T), 1), np.float32)
    med = np.median(samp, axis=1) if samp.shape[1] else np.zeros(len(T), np.float32)
    for v in vids:
        C = v.pop("_C", None)
        valid = v.pop("_valid", None)
        if C is None:
            continue
        VS = np.clip((C - med[:, None]) / VIS_SPAN, 0.0, 1.0).astype(np.float32)
        VS[~has] = 0.0
        VS[:, ~valid] = 0.0
        VS[C < VIS_ABS] = 0.0
        v["VS"] = VS
        v["VSMAX"] = VS.max(axis=1) if VS.shape[1] else np.zeros(len(T), np.float32)
        v["VRMAX"] = np.where(valid.any(), C.max(axis=1), -1.0).astype(np.float32) if C.shape[1] else np.full(len(T), -1.0, np.float32)
    return int(has.sum())


def vis_row(v, si):
    """Hang diem hinh anh (theo cua so) cua cau si trong video v, hoac None."""
    VS = v.get("VS")
    if VS is None or si >= len(VS) or VS.shape[1] != len(v["wins"]):
        return None
    return VS[si]


# ------------------------------------------------------------------ ghep cau -> video
def assign_videos(sents, vids, emb, fixed=None, progress=lambda f: None, use_vis=True):
    """Tra ve list chi so video cho tung cau (khong giam dan). Dung ten file nhac trong loi + y nghia + vi tri."""
    V, n = len(vids), len(sents)
    if V == 1:
        return [0] * n
    sv = emb.encode([s["text"] for s in sents])
    S = np.zeros((n, V), np.float32)
    for j, v in enumerate(vids):
        # hồ sơ video: các khối ~30s lời gốc
        chunks, cur, t0 = [], [], None
        for a, b, t in v["segs"]:
            if t0 is None:
                t0 = a
            cur.append(t)
            if b - t0 >= 30:
                chunks.append(" ".join(cur)); cur, t0 = [], None
        if cur:
            chunks.append(" ".join(cur))
        nm = name_phrase(v["path"])
        if nm:
            chunks.append(nm)
        if chunks:
            cv = emb.encode(chunks)
            sim = sv @ cv.T
            k = min(3, sim.shape[1])
            S[:, j] = np.sort(sim, axis=1)[:, -k:].mean(axis=1)
    # hinh anh khop cau (CLIP): trung binh 3 canh khop nhat cua video
    for j, v in enumerate(vids):
        VS = v.get("VS") if use_vis else None
        if VS is not None and VS.shape[0] == n and VS.shape[1]:
            k = min(3, VS.shape[1])
            top = np.partition(VS, VS.shape[1] - k, axis=1)[:, -k:].mean(axis=1) if VS.shape[1] > k else VS.mean(axis=1)
            S[:, j] += W_VIS_ASSIGN * np.where(top >= VIS_GATE, top, 0.0)
    # ten noi nhac thang trong cau
    for i, s in enumerate(sents):
        t = " " + unaccent(s["text"]) + " "
        for j, v in enumerate(vids):
            nm = name_phrase(v["path"])
            if len(nm) >= 3 and (" " + nm + " ") in t.replace(",", " ").replace(".", " "):
                S[i, j] += 1.5
    # vi tri (uu tien nhe theo ti le do dai)
    durs = np.array([v["dur"] for v in vids], np.float64)
    cum = np.concatenate([[0], np.cumsum(durs)]) / durs.sum()
    mid = (cum[:-1] + cum[1:]) / 2
    T = max(sents[-1]["t1"], 1.0)
    for i, s in enumerate(sents):
        fr = (s["t0"] + s["t1"]) / 2 / T
        S[i] -= 0.3 * np.abs(fr - mid)
    if fixed:
        for i, j in fixed.items():
            S[i] -= 50
            S[i, j] += 100
    dp = np.zeros((n, V))
    bk = np.zeros((n, V), int)
    dp[0] = S[0]
    for i in range(1, n):
        best, arg = -1e9, 0
        for j in range(V):
            if dp[i - 1][j] > best:
                best, arg = dp[i - 1][j], j
            dp[i][j] = S[i][j] + best
            bk[i][j] = arg
    j = int(np.argmax(dp[-1]))
    out = [0] * n
    for i in range(n - 1, -1, -1):
        out[i] = j
        j = bk[i][j]
    return out


# ------------------------------------------------------------------ chon canh
def make_slots(sents, Lmax, total=None):
    """Chia dong thoi gian audio thanh cac canh deu Lmax giay (canh cuoi ngan hon cho vua het audio).
    Moi canh thuoc ve cau dang doc o giua canh do (de khop noi dung)."""
    total = total if total else sents[-1]["t1"]
    slots, t, k = [], 0.0, 0
    si = 0
    while t < total - 0.05:
        l = min(Lmax, total - t)
        mid = t + l / 2
        while si + 1 < len(sents) and sents[si]["t1"] <= mid:
            si += 1
        slots.append(dict(si=si, k=k, t0=t, l=l))
        t += l
        k += 1
    return slots


# ------------------------------------------------------------------ cat theo NHIP LOI (cum tu)
SCENE_MAX = 4.0                         # tran CUNG: khong canh nao toi 5 giay (doan lien tuc dai de bi quet ban quyen), ap cho ca kieu cat theo nhip loi lan kieu deu
SCENE_MIN = 2.0                         # canh khong ngan hon 2 giay (nhip cat theo loi)
PACES = {"fast": (SCENE_MIN, 2.3, SCENE_MAX),       # min, target, max (seconds)
         "mid": (SCENE_MIN, 2.9, SCENE_MAX),
         "slow": (SCENE_MIN, 3.6, SCENE_MAX)}
_US = 1_000_000
_STRONG = re.compile(r"[.?!…]+[\"”')\]]*$")
_WEAK = re.compile(r"[,;:–—]+[\"”')\]]*$")


def words_from_sents(sents):
    """Du phong khi chua co moc tung tu (cache cu): chia deu thoi gian cua cau theo so ky tu cua tung tu."""
    out = []
    for s in sents:
        toks = s["text"].split()
        if not toks:
            continue
        tot = float(sum(len(t) + 1 for t in toks))
        t = s["t0"]
        span = max(0.1, s["t1"] - s["t0"])
        for tk in toks:
            d = span * (len(tk) + 1) / tot
            out.append(dict(w=tk, s=t, e=t + d * 0.9))
            t += d
    return out


def phrase_cuts(words, total, lo, target, hi, hard=()):
    """Tim moc ngat loi, giu GIOI HAN ca canh cuoi; chia theo micro giay cua CapCut."""
    end, low, tgt, high = (round(x * _US) for x in (total, lo, target, hi))
    if end < low:
        raise RuntimeError("Audio review phải dài ít nhất 2 giây để cắt theo nhịp lời.")
    nmin, nmax = (end + high - 1) // high, end // low
    if nmin > nmax:
        raise ValueError("Không thể chia audio theo giới hạn thời lượng đã chọn.")
    n = min(nmax, max(nmin, round(end / tgt)))
    cand = {}

    def add(t, strength):
        if low <= t <= end - low:
            cand[t] = max(cand.get(t, 0.0), strength)

    for w, nxt in zip(words, words[1:]):
        gap = max(0.0, nxt["s"] - w["e"])
        txt = w["w"].strip()
        strength = min(1.0, gap / 0.45)
        if _STRONG.search(txt):
            strength = 1.0
        elif _WEAK.search(txt):
            strength = max(strength, 0.65)
        add(round((w["e"] + gap / 2) * _US), strength)
    for h in hard:
        add(round(h * _US), 1.0)
    # Them mot duong di chac chan hop le; moc nhan tao chi dung khi can.
    for i in range(1, n):
        add((i * end) // n, -0.45)
    pts = [0, *sorted(cand), end]
    best = [0.0] + [math.inf] * (len(pts) - 1)
    back = [-1] * len(pts)
    for j in range(1, len(pts)):
        for i in range(j - 1, -1, -1):
            length = pts[j] - pts[i]
            if length > high:
                break
            if length < low:
                continue
            cost = best[i] + 2.5 * ((length - tgt) / tgt) ** 2
            if j < len(pts) - 1:
                cost += 1.2 * (1.0 - cand[pts[j]])
            if cost < best[j]:
                best[j], back[j] = cost, i
    out, j = [], len(pts) - 1
    while j >= 0:
        out.append(pts[j] / _US)
        j = back[j]
    return out[::-1]


def build_phrases(sents, words, total, pace="fast"):
    """Moi khung canh chi dung cum tu dang duoc doc trong chinh khung do."""
    lo, target, hi = PACES.get(pace, PACES["fast"])
    words = sorted(words or words_from_sents(sents), key=lambda w: w["s"])
    cuts = phrase_cuts(words, total, lo, target, hi, [s["t1"] for s in sents[:-1]])
    mids = sorted(((w["s"] + w["e"]) / 2, i, w["w"].strip()) for i, w in enumerate(words))
    out, wi = [], 0
    for a, b in zip(cuts, cuts[1:]):
        tokens = []
        while wi < len(mids) and (mids[wi][0] < b or b == cuts[-1]):
            tokens.append(mids[wi][2])
            wi += 1
        out.append(dict(t0=a, t1=b, text=" ".join(t for t in tokens if t)))
    return out


def make_slots_phrase(sents, words, total, pace="fast"):
    """Chia dong thoi gian audio thanh cac canh theo cum tu (do dai thay doi). Moi canh thuoc ve cau dang doc o giua canh."""
    lo, target, hi = PACES.get(pace, PACES["fast"])
    cuts = phrase_cuts(words or words_from_sents(sents), total, lo, target, hi, [x["t1"] for x in sents[:-1]])
    slots, si = [], 0
    for k in range(len(cuts) - 1):
        a, b = cuts[k], cuts[k + 1]
        mid = (a + b) / 2
        while si + 1 < len(sents) and sents[si]["t1"] <= mid:
            si += 1
        slots.append(dict(si=si, k=k, t0=a, l=round(b - a, 6)))
    return slots


def _same_scene(w, a, b, others_sc):
    """Cua so w (doan [a,b]) co CUNG CANH GOC voi 1 doan da lay khong? (canh goc dai >= 30s: chi cam khi cach < 12s)"""
    w0 = w.get("sc0")
    if w0 is None or w0 < 0:
        return False
    for s0, e0, sc0, sc1 in others_sc:
        if sc0 == w0:
            if (sc1 - sc0) < SCENE_LONG or not (a >= e0 + SCENE_LONG_GAP or b <= s0 - SCENE_LONG_GAP):
                return True
    return False


def _free(used, a, b, gap):
    for s, e in used:
        if not (a >= e + gap or b <= s - gap):
            return False
    return True


def _block_mask(A, a, b, g, Lmax, sc0=None, sc1=None):
    """Cua so cua 1 video bi CAM vi qua gan doan [a,b] da lay (khoang cach g) hoac CUNG CANH GOC voi doan do (canh ngan: cam han; canh dai: cam trong 12s)."""
    m = (A["st"] < b + g) & (A["st"] + Lmax > a - g)
    if sc0 is not None and sc0 >= 0 and "sc0" in A:
        same = A["sc0"] == sc0
        if sc1 is not None and sc1 - sc0 >= SCENE_LONG:
            m = m | (same & (A["st"] < b + SCENE_LONG_GAP) & (A["st"] + Lmax > a - SCENE_LONG_GAP))
        else:
            m = m | same
    return m


W_MAIN = 0.12           # diem cong RAT NHE cho canh co nhan vat chinh (mac dinh tat); khop loi (0.8*do khop) + canh dep luon uu tien hon
W_MAIN_ANCHOR = 0.04    # nhu tren nhung cho cau da khop noi dung ro: chi de phan dinh giua cac canh khop ngang nhau
W_PM = 0.03             # diem cong rat nho cho "co nguoi dang cu dong"


def _match_level(sim, vis, thr):
    """Strong visual match, then supported speech/visual match, then clean fallback."""
    return np.where(vis >= VIS_ANCHOR, 2, np.where((sim >= thr) | (vis >= VIS_OK), 1, 0))


def _rank_matches(scores, sim, vis, thr):
    tier = _match_level(sim, vis, thr)
    return np.lexsort((-scores, -tier))


def _role_score(role, w, sim, thr, vis=0.0, head_w=W_HEAD, main_w=None):
    q = w["q"]
    if role in ("hook", "emotion"):
        sc = 0.65 * q + 0.35 * w["c"]
    elif role == "transition":
        sc = 0.5 * q + 0.5 * min(w["m"], 1.6) / 1.6
    elif role == "person":
        sc = 0.35 * q + 0.65 * (w["face"] or 0.0)
    elif role == "outro":
        sc = 0.55 * q + 0.25 * (1 - min(w["m"], 1.6) / 1.6) + 0.2 * w["tf"]
    else:
        sc = q
    sc += W_PM * w.get("pm", 0.0)             # co nguoi dang chuyen dong = cong diem rat nho
    hd = w.get("head", 0.0)
    sc += (W_MAIN if main_w is None else main_w) * w.get("main", 0.0) * (1.0 - hd)          # co NHAN VAT CHINH = cong diem (khong tinh khi la canh mat to / nguoi noi truoc may)
    if head_w:
        sc -= head_w * (0.5 if role == "person" else 1.0) * hd                       # mat to / nguoi noi truoc camera: tru manh
        sc += W_SCENIC * w.get("scn", 0.0)                                           # canh khong co nguoi to = canh dep
    if sim > 0:
        sc += 0.8 * sim                     # uu tien khop loi thoai/tieng goc: co y nghia gan dung la cong diem lon
    if vis >= VIS_GATE:
        sc += W_VIS * vis                   # hinh anh khop cau (CLIP)
    return sc


def _arrays(v):
    """Mang numpy cua cac cua so ung vien cua 1 video (tinh 1 lan, de chon canh nhanh)."""
    A = v.get("A")
    if A is None or len(A["st"]) != len(v["wins"]):
        w = v["wins"]
        f = lambda k: np.array([x[k] for x in w], dtype=float)
        A = v["A"] = dict(st=f("start"), en=f("end"), q=f("q"), c=f("c"), m=f("m"), tf=f("tf"), pm=f("pm"), tier=f("tier"), main=np.array([x.get("main", 0.0) for x in w], dtype=float),
                          head=np.array([x.get("head", 0.0) for x in w], dtype=float), scn=np.array([x.get("scn", 0.0) for x in w], dtype=float),
                          face=np.array([x["face"] or 0.0 for x in w], dtype=float), fa=np.array([x.get("fa", 0.0) for x in w], dtype=float),
                          sc0=np.array([x.get("sc0", -1.0 - i) for i, x in enumerate(w)], dtype=float), sc1=np.array([x.get("sc1", -1.0 - i) for i, x in enumerate(w)], dtype=float), key=np.round(f("start"), 1))
    return A


def _score_vec(role, A, idx, simv, thr, visv=None, head_w=W_HEAD, main_w=None):
    q = A["q"][idx]
    if role in ("hook", "emotion"):
        sc = 0.65 * q + 0.35 * A["c"][idx]
    elif role == "transition":
        sc = 0.5 * q + 0.5 * np.minimum(A["m"][idx], 1.6) / 1.6
    elif role == "person":
        sc = 0.35 * q + 0.65 * A["face"][idx]
    elif role == "outro":
        sc = 0.55 * q + 0.25 * (1 - np.minimum(A["m"][idx], 1.6) / 1.6) + 0.2 * A["tf"][idx]
    else:
        sc = q.copy()
    sim = np.where(simv >= thr * 0.6, np.maximum(simv, 0.0), 0.0)
    if visv is not None:
        sc = sc + W_VIS * np.where(visv >= VIS_GATE, visv, 0.0)
    hd = A["head"][idx]
    sc = sc + W_PM * A["pm"][idx] + (W_MAIN if main_w is None else main_w) * A["main"][idx] * (1.0 - hd) + 0.8 * sim      # uu tien khop loi thoai/tieng goc: co y nghia gan dung la cong diem lon; nhan vat chinh o cu ly binh thuong cung vay
    if head_w:
        sc = sc - head_w * (0.5 if role == "person" else 1.0) * hd + W_SCENIC * A["scn"][idx]          # mat to / nguoi noi truoc may: tru manh; canh phong canh: cong
    return sc


# ------------------------------------------------------------------ chen canh NHAN VAT CHINH (lau lau, de nguoi xem biet nhan vat la ai)
CAMEO_MIN = 0.6          # do ro toi thieu cua nhan vat chinh trong canh (w["main"])
W_CLEAR = 0.5            # uu tien canh thay ro mat nhan vat


def _place_cameos(sents, slots, chosen, vids, sim_of, every, gap_used, locked, banned_idx, variant, thr, floor=HARD_FLOOR, phrase=False, any_slot=False):
    """Thay mot so canh bang canh co NHAN VAT CHINH thay ro mat: canh dau gan phut dau, sau do moi `every` giay mot canh.
    Chi thay o cho it quan trong (khong thay canh da khop noi dung neu con cho khac), khong thay canh da khoa. Tra ve so canh da chen."""
    if every <= 0 or not slots:
        return 0
    total = slots[-1]["t0"] + slots[-1]["l"]
    pool = {}
    for v, vd in enumerate(vids):
        A = vd.get("A")
        if A is None:
            continue
        if "fa" not in A:
            A["fa"] = np.array([x.get("fa", 0.0) for x in vd["wins"]], dtype=float)
        ix = np.nonzero(A["main"] >= CAMEO_MIN)[0]
        if len(ix):
            pool[v] = ix
    if not pool or total < 6.0:
        return 0
    first = min(8.0, total * 0.12)
    targets = [first + j * every for j in range(int((total - first) // every) + 1) if first + j * every < total - 2.0]
    spread = max(6.0, every * 0.3)
    taken = set()
    n_done = 0
    gmins = sorted({min(10.0, max(gap_used, floor)), float(floor)}, reverse=True)      # khong bao gio sat canh khac (>= 5s), khong cung canh goc
    for ti, tg in enumerate(targets):
        best = None
        # any_slot: cho nao quanh moc cung da khop noi dung thi van chen (neu khong thi ca video khong co canh mat nao)
        passes = (False, True) if phrase and any_slot else (False,)
        for matched_ok, i, sl in ((m, i, sl) for m in passes for i, sl in enumerate(slots)):
            if matched_ok and best is not None and not best[4]:
                break
            if i in taken or chosen[i] is None or chosen[i].get("cameo") or chosen[i].get("k") in locked:
                continue
            if phrase and not matched_ok and chosen[i]["kind"] in ("noidung", "hinh"):
                continue  # khong ghi de canh da khop noi dung dang doc
            mid = sl["t0"] + sl["l"] / 2.0
            if abs(mid - tg) > spread:
                continue
            si, l = sl["si"], sl["l"]
            role = sents[si]["role"]
            pen = (0.6 if chosen[i]["kind"] == "noidung" else 0.0) + 0.15 * abs(mid - tg) / spread
            for gmin in gmins:
                bi = None
                for v, ix in pool.items():
                    A = vids[v]["A"]
                    ok = (A["en"][ix] - A["st"][ix]) >= l - (1e-6 if phrase else 0.06)
                    if v in banned_idx:
                        ok &= ~np.isin(A["key"][ix], list(banned_idx[v]))
                    st = A["st"][ix]
                    sub = {"st": st, "sc0": A["sc0"][ix]}
                    for j, c in enumerate(chosen):
                        if c is None or j == i or c["v"] != v:
                            continue
                        ok &= ~_block_mask(sub, c["start"], c["end"], gmin, l, c.get("sc0"), c.get("sc1"))
                        if abs(j - i) == 1:
                            ok &= np.maximum(st - c["end"], c["start"] - (st + l)) >= NB_GAP
                    if not ok.any():
                        continue
                    sm = sim_of(si, v)
                    simv = np.where(sm[ix] >= thr * 0.6, np.maximum(sm[ix], 0.0), 0.0) if len(sm) else np.zeros(len(ix))
                    clear = np.clip((A["fa"][ix] - 0.003) / 0.027, 0.0, 1.0)
                    sc = 0.5 * A["q"][ix] + 0.8 * simv + 0.5 * A["main"][ix] + W_CLEAR * clear + (0.25 if role == "person" else 0.0)
                    if variant:
                        sc = sc + 0.3 * np.random.default_rng(variant * 7919 + i).random(len(ix))          # "tao lai": chon canh nhan vat khac
                    sc = np.where(ok, sc, -1e9)
                    o = int(np.argmax(sc))
                    if sc[o] > -1e8 and (bi is None or sc[o] > bi[0]):
                        bi = (float(sc[o]), v, int(ix[o]), float(simv[o]))
                if bi is not None:
                    tot = bi[0] - pen
                    if best is None or tot > best[0]:
                        best = (tot, i, bi, gmin, matched_ok)
                    break
        if best is None:
            continue
        _, i, (sc, v, wi, simv), gmin, _m = best
        w, sl = vids[v]["wins"][wi], slots[i]
        a = w["start"]
        old = chosen[i]
        chosen[i] = dict(v=v, k=sl["k"], tier=int(w.get("tier", 2)), main=float(w.get("main", 0.0)), head=float(w.get("head", 0.0)), ppl=w.get("ppl"), start=a, end=a + sl["l"],
                         t=sl["t0"], l=sl["l"], si=sl["si"], role=old["role"], kind="nhanvat", sim=simv, vsim=0.0, q=w["q"], relaxed=False, gapused=max(gmin, 0.0),
                         borrowed=False, score=sc, cameo=True, sc0=w.get("sc0"), sc1=w.get("sc1"))
        taken.add(i)
        n_done += 1
    return n_done


def select(sents, assign, vids, cfg, emb, banned=(), progress=lambda f: None, cancel=lambda: False):
    """cfg: Lmax, gap (khoang cach mong muon), fill (True: video khong du cho thi tu ha khoang cach de PHU KIN giong), floor (khong ha thap hon).
    Tra ve (clips, info). clip: v,start,end,t,l,si,role,kind,sim,q,relaxed."""
    Lmax, gap0 = min(max(float(cfg.get("Lmax", 4.0)), SCENE_MIN), SCENE_MAX), cfg.get("gap", 15.0)     # kieu deu cung ngam trong 2..4 giay mot canh
    phrase = cfg.get("rhythm") == "phrase"                # cat theo nhip loi: 2–4 giay
    if phrase:
        Lmax = PACES.get(cfg.get("pace"), PACES["fast"])[2]
    # BAM THU TU VIDEO NGUON (chi kieu theo nhip loi): moi cau chi lay canh trong video da gan cho cau do (dau x1 ... cuoi xn). Chi khi video do het
    # cach (kg con doan nao du dai, ke ca da ha khoang cach / dung lai) moi muon canh cua video ke ben. Tat = nhu cu (cham diem moi video).
    keep_order = phrase and bool(cfg.get("keep_order", False))
    home_only = [keep_order]                              # cau lenh 1 phan tu de closure doi duoc: True = chi video da gan
    fill = bool(cfg.get("fill", True))
    floor = max(float(cfg.get("floor", HARD_FLOOR)), HARD_FLOOR)          # khong bao gio ha khoang cach duoi 5s (2 doan sat nhau = ~8s lien tuc cua video goc)
    ppl_strict = bool(cfg.get("ppl_strict", False))
    main_strict = bool(cfg.get("main_strict", False))
    use_vis = bool(cfg.get("vis_on", True))                # false = bo qua diem hinh anh (CLIP) du da quet
    avoid_head = bool(cfg.get("avoid_head", True))        # true = tranh canh mat to / nguoi noi truoc camera (selfie); chi dung khi het canh khac
    head_w = W_HEAD if avoid_head else 0.0
    main_on = bool(cfg.get("main_on", False))             # cong diem nhan vat chinh chi khi bat; cameo (chen canh gioi thieu nhan vat) la co che rieng
    main_w, main_wa = (W_MAIN, W_MAIN_ANCHOR) if main_on else (0.0, 0.0)
    cameo_every = float(cfg.get("cameo_every", 0) or 0)   # >0: lau lau chen 1 canh nhan vat chinh (khuon mat ro) de nguoi xem biet nhan vat la ai
    variant = int(cfg.get("variant", 0))                  # 0 = ket qua chuan; >0 = "tao lai": cung uu tien khop loi nhung lay cac canh KHAC
    locked = dict(cfg.get("locked") or {})                # {so thu tu canh: clip} cac canh da ung -> giu nguyen
    V = len(vids)
    if phrase and cfg.get("phrase_ready"):
        slots = [dict(si=i, k=i, t0=s["t0"], l=round(s["t1"] - s["t0"], 6)) for i, s in enumerate(sents)]
    else:
        slots = make_slots_phrase(sents, cfg.get("words"), sents[-1]["t1"], cfg.get("pace", "fast")) if phrase else make_slots(sents, Lmax, sents[-1]["t1"])
    tol = 1e-6 if phrase else 0.06
    fixed = cfg.get("fixed") or {}
    sv = emb.encode([s["text"] for s in sents])
    for si, s in enumerate(sents):
        s["role"] = role_of(s["text"], si, len(sents))
    sims = {}
    for v in vids:
        _arrays(v)

    @lru_cache(maxsize=256)
    def phrase_sim(si, v):
        M = vids[v]["M"]
        return M @ sv[si] if len(M) else np.zeros(0)

    def sim_of(si, v):
        if phrase:
            return phrase_sim(si, v)
        if (si, v) not in sims:
            M = vids[v]["M"]
            sims[(si, v)] = (M @ sv[si]) if len(M) else np.zeros(0)
        return sims[(si, v)]

    # nhan co "cau diem nhan" (noi dung ro) theo video duoc gan
    for si, s in enumerate(sents):
        a_ = assign[si]
        sm = sim_of(si, a_)
        s["maxsim"] = float(sm.max()) if len(sm) else 0.0
        s["tanchor"] = s["maxsim"] >= emb.thr                         # khop voi loi thoai trong tieng goc
        vm_, vr_ = (vids[a_].get("VSMAX"), vids[a_].get("VRMAX")) if use_vis else (None, None)
        s["vmax"] = float(vm_[si]) if vm_ is not None and si < len(vm_) else 0.0
        s["vanchor"] = bool(s.get("en") and s["vmax"] >= VIS_ANCHOR and vr_ is not None and float(vr_[si]) >= VIS_ABS)       # co canh nhin giong y cau
        s["anchor"] = bool(s["tanchor"] or s["vanchor"])
        s["strength"] = max(s["maxsim"] if s["tanchor"] else 0.0, emb.thr * s["vmax"] if s["vanchor"] else 0.0)
    banned_idx = {}
    for (bv, bs) in banned:
        banned_idx.setdefault(bv, set()).add(bs)

    def jitter(si, k, st, anchor=False):
        amp = 0.03 if variant == 0 else (0.07 if anchor else 0.22)             # cau da khop noi dung it bi xao tron hon
        return (zlib.crc32(("%d|%d|%.1f|%d" % (si, k, st, variant)).encode()) % 1000) / 1000.0 * amp

    def run(gaps, p0, p1, tier=1, allow_head=False, pre=None, scene_on=True, reuse_t=None, nbs=(NB_GAP, NB_HARD), tag=None):
        """Chon canh cho moi slot voi danh sach muc khoang cach `gaps` (thu tu uu tien). Tra ve chosen (None = thieu canh).
        scene_on=False: cho lay them doan cung canh goc; reuse_t (giay): cho DUNG LAI footage da lay neu lan dung truoc cach >= reuse_t giay tren dong thoi gian; tag: nhan cho cac canh bu."""
        used = {v: [] for v in range(V)}
        used_t = {v: [] for v in range(V)}
        blocked = {g: {v: np.zeros(len(vids[v]["A"]["st"]), bool) for v in range(V)} for g in gaps}
        chosen = [None] * len(slots)
        for k_, c_ in {**locked, **(pre or {})}.items():   # canh da khoa / da chon o luot truoc: dat san, tinh la da dung (cac canh khac se tranh xa)
            if 0 <= k_ < len(slots):
                if phrase and (abs(c_["l"] - slots[k_]["l"]) > tol or abs(c_["t"] - slots[k_]["t0"]) > tol):
                    continue
                chosen[k_] = dict(c_)
                used[c_["v"]].append((c_["start"], c_["end"]))
                used_t[c_["v"]].append((c_["start"], c_["end"], c_["t"]))
                A_ = vids[c_["v"]]["A"]
                for g in gaps:
                    blocked[g][c_["v"]] |= _block_mask(A_, c_["start"], c_["end"], g, Lmax, c_.get("sc0") if scene_on else None, c_.get("sc1"))

        def best_for(slot, prev_start=None, anchor_mode=False, nb=NB_GAP):
            si = slot["si"]
            nbr = []
            if nb:                                      # 2 canh lien tiep tren dong thoi gian: khong lay cung video o cho gan nhau (nhin nhu cung 1 canh)
                for j in (slot["k"] - 1, slot["k"] + 1):
                    if 0 <= j < len(slots) and chosen[j] is not None:
                        nbr.append(chosen[j])
            s = sents[si]
            l = slot["l"]
            order = [assign[si]] + [x for d in range(1, V) for x in (assign[si] - d, assign[si] + d) if 0 <= x < V]
            if keep_order and home_only[0]:
                order = order[:1]                       # chi video da gan cho cau nay: het cho thi ha khoang cach (solve) chu khong muon video khac
            for g in gaps:
                best_gap = (None, None)
                for v in order:
                    A = vids[v]["A"]
                    n = len(A["st"])
                    if not n:
                        continue
                    if s["role"] == "person" and v == assign[si]:
                        wins = vids[v]["wins"]
                        for i in np.argsort(-A["q"])[:25]:
                            if wins[i]["face"] is None:
                                wins[i]["face"] = face_score(vids[v]["path"], (wins[i]["start"] + wins[i]["end"]) / 2)
                                A["face"][i] = wins[i]["face"] or 0.0
                    if reuse_t is None:
                        blk = blocked[g][v]
                    else:                               # dung lai footage: chi cam cac doan vua dung GAN tren dong thoi gian (< reuse_t giay)
                        blk = np.zeros(n, bool)
                        for s0, e0, tt in used_t[v]:
                            if abs(tt - slot["t0"]) < reuse_t:
                                blk |= (A["st"] < e0 + g) & (A["st"] + Lmax > s0 - g)
                    ok = (~blk) & ((A["en"] - A["st"]) >= l - tol) & (A["tier"] <= tier)
                    for c_ in nbr:
                        if c_["v"] == v:
                            ok &= np.maximum(A["st"] - c_["end"], c_["start"] - (A["st"] + l)) >= nb
                            if not nb:
                                ok &= np.abs(A["st"] - c_["start"]) >= 2.0          # it nhat khong cung 1 doan voi canh ke ben
                    if v in banned_idx:
                        ok &= ~np.isin(A["key"], list(banned_idx[v]))
                    if avoid_head and not (s["role"] == "person" and v == assign[si]):
                        okh = ok & (A["head"] < HEAD_BAN)          # bo canh mat to / nguoi noi truoc camera
                        ok = okh if (okh.any() or not allow_head) else ok
                    if not ok.any():
                        continue
                    idx = np.nonzero(ok)[0]
                    sm = sim_of(si, v)
                    simv = sm[idx] if len(sm) else np.zeros(len(idx))
                    vrow = vis_row(vids[v], si) if (use_vis and s.get("en")) else None
                    visv = vrow[idx] if vrow is not None else np.zeros(len(idx))
                    st = A["st"][idx]
                    if anchor_mode:
                        sc = (0.6 * np.maximum(simv, 0.0) + 0.4 * A["q"][idx] + W_PM * A["pm"][idx] + main_wa * A["main"][idx] * (1.0 - A["head"][idx])
                              + W_VIS_ANCHOR * np.where(visv >= VIS_GATE, visv, 0.0))
                        if head_w:
                            sc = sc - head_w * (0.5 if s["role"] == "person" else 1.0) * A["head"][idx] + W_SCENIC * A["scn"][idx]
                    else:
                        sc = _score_vec(s["role"], A, idx, simv, emb.thr, visv if vrow is not None else None, head_w, main_w)
                        if prev_start is not None and prev_start[0] == v:
                            sc = sc - 0.15 * (np.abs(prev_start[1] - st) < 60)
                    if phrase:
                        # Diem khop cum loi duoc uu tien hon hinh dep chung chung.
                        sc = sc + 0.9 * np.where(simv >= emb.thr, simv, 0.0)
                        sc = sc + 0.65 * np.where(visv >= VIS_GATE, visv, 0.0)
                        if v == assign[si]:
                            sc = sc + 0.10
                    if used[v]:
                        b_ = st + l
                        dn = np.full(len(idx), 1e9)
                        for s0, e0 in used[v]:
                            dn = np.minimum(dn, np.maximum(np.maximum(st - e0, s0 - b_), 0.0))
                        sc = sc + 0.12 * np.minimum(dn, 45.0) / 45.0                      # rai deu: uu tien cho xa cac canh da lay
                    if vrow is not None:
                        # When there is positive evidence for the picture, don't let an
                        # otherwise sharp but irrelevant frame win the same time slot.
                        strong=visv>=VIS_ANCHOR
                        if strong.any():
                            sc=sc+1.15*strong
                    ranked = _rank_matches(sc, simv, visv, emb.thr)
                    levels = _match_level(simv, visv, emb.thr)
                    ranked = ranked[levels[ranked] == levels[ranked[0]]]
                    if variant == 0:
                        top = ranked[:8]
                    else:                                             # tao lai: chon trong vai khoanh thoi gian khac nhau (khong phai cac cua so sat nhau cua cung 1 canh)
                        top = []
                        for o in ranked[:80]:
                            if all(abs(st[o] - st[p]) >= Lmax + 1.0 for p in top):
                                top.append(o)
                                if len(top) >= 6:
                                    break
                    best = None
                    for o in top:
                        val = float(sc[o]) + jitter(si, slot["k"], st[o], anchor_mode)
                        if best is None or val > best[0]:
                            best = (val, int(idx[o]), float(simv[o]), float(visv[o]))
                    sc_, wi, sv_, vv_ = best
                    res = (sc_, v, vids[v]["wins"][wi], sv_, vv_), dict(gap=g, borrowed=(v != assign[si]))
                    if not phrase or keep_order or fixed.get(si) == v:
                        return res                      # (bam thu tu: video da gan di truoc, co canh la lay luon, khong so diem voi video khac)
                    prev_res = best_gap[0]
                    rank = (int(_match_level(sv_, vv_, emb.thr)), sc_)
                    if prev_res is None or rank > (int(_match_level(prev_res[3], prev_res[4], emb.thr)), prev_res[0]):
                        best_gap = res
                if best_gap[0] is not None:
                    return best_gap
            return None, None

        def place(idx, res, relaxed):
            sc, v, w, simv, visv = res
            slot = slots[idx]
            a, b = w["start"], w["start"] + slot["l"]
            used[v].append((a, b))
            used_t[v].append((a, b, slot["t0"]))
            A = vids[v]["A"]
            for g in gaps:
                blocked[g][v] |= _block_mask(A, a, b, g, Lmax, w.get("sc0") if scene_on else None, w.get("sc1"))
            s = sents[slot["si"]]
            kind = "noidung" if ((phrase or s["tanchor"]) and simv >= emb.thr) else ("hinh" if (s.get("en") and visv >= VIS_OK) else "vaitro")
            chosen[idx] = dict(v=v, k=slot["k"], tier=int(w.get("tier", 2)), main=float(w.get("main", 0.0)), head=float(w.get("head", 0.0)), ppl=w.get("ppl"), start=a, end=b, t=slot["t0"], l=slot["l"], si=slot["si"], role=s["role"], kind=kind, sim=simv, vsim=visv, q=w["q"],
                               relaxed=bool(relaxed and (relaxed["gap"] < gap0 or relaxed["borrowed"])) or bool(tag), gapused=(-1.0 if (tag or "").startswith("reuse") else (relaxed["gap"] if relaxed else gap0)),
                               borrowed=bool(relaxed and relaxed["borrowed"]), score=sc, sc0=w.get("sc0"), sc1=w.get("sc1"), forced=tag)

        # luot 1: cau diem nhan (khop noi dung), cau nao khop manh dung truoc
        anchors = [i for i, sl in enumerate(slots) if sents[sl["si"]]["anchor"] and chosen[i] is None]
        anchors.sort(key=lambda i: -sents[slots[i]["si"]]["strength"])
        for n, i in enumerate(anchors):
            if cancel():
                raise RuntimeError("Đã dừng")
            res = rel = None
            for nbg in nbs:
                res, rel = best_for(slots[i], anchor_mode=True, nb=nbg)
                if res:
                    break
            if res:
                place(i, res, rel)
            progress(p0 + (p1 - p0) * 0.5 * (n + 1) / max(1, len(anchors)))
        # luot 2: con lai theo thu tu thoi gian
        prev = None
        for i, sl in enumerate(slots):
            if chosen[i] is not None:
                prev = (chosen[i]["v"], chosen[i]["start"])
                continue
            if cancel():
                raise RuntimeError("Đã dừng")
            res = rel = None
            for nbg in nbs:
                res, rel = best_for(sl, prev_start=prev, nb=nbg)
                if res:
                    break
            if res:
                place(i, res, rel)
                prev = (chosen[i]["v"], chosen[i]["start"])
            progress(p0 + (p1 - p0) * (0.5 + 0.5 * (i + 1) / len(slots)))
        return chosen

    nmiss = lambda ch: sum(1 for c in ch if c is None)
    strict = [max(gap0, 10.0)] + [g for g in (12.0, 10.0) if g < gap0]

    def solve(tier, emergency, allow_head=True, pre=None):
        """-> (chosen, gap_used). Khoang cach mong muon -> 12s -> 10s; thieu thi (neu fill) ha den muc LON NHAT van phu kin;
        van thieu va emergency thi cho dung lai (chong len nhau) mot phan footage."""
        chosen = run(strict, 0.0, 0.4 if fill else 1.0, tier, allow_head, pre)
        gap_used = strict[-1] if nmiss(chosen) else strict[0]
        if nmiss(chosen) and fill:
            cand = [g for g in (9.0, 8.0, 7.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.0) if g >= floor - 1e-9]
            if floor < 10.0 and (not cand or cand[-1] > floor + 1e-9):
                cand.append(max(floor, 0.0))
            if cand:
                lo_i = len(cand) - 1
                r_lo = run([cand[lo_i]], 0.4, 0.55, tier, allow_head, pre)
                chosen, gap_used = r_lo, cand[lo_i]
                if nmiss(r_lo) == 0:
                    l, r, step = 0, lo_i - 1, 0
                    while l <= r:
                        m = (l + r) // 2
                        step += 1
                        rm = run([cand[m]], 0.55 + 0.4 * min(step, 4) / 5.0, 0.55 + 0.4 * (min(step, 4) + 1) / 5.0, tier, allow_head, pre)
                        if nmiss(rm) == 0:
                            chosen, gap_used = rm, cand[m]
                            r = m - 1
                        else:
                            l = m + 1
        return chosen, gap_used

    have_ppl = any(v.get("has_ppl") for v in vids)
    have_main = any(v.get("has_main") for v in vids)
    n_t0 = sum(int((vids[v]["A"]["tier"] == 0).sum()) for v in range(V))                  # cua so co nhan vat chinh
    n_t1 = sum(int((vids[v]["A"]["tier"] <= 1).sum()) for v in range(V))                  # cua so co nguoi cu dong (ke ca nhan vat chinh)
    chosen, gap_used, tier_used = None, gap0, 2
    # Chi lay canh tot nhat co the: truoc het chi nhan vat chinh, roi chi nguoi cu dong; chi chap nhan neu van phu kin giong va cac doan khong sat nhau (>= 5s)
    for tier_try, want, cnt in ((0, main_strict and have_main, n_t0), (1, ppl_strict and (have_ppl or have_main), n_t1)):
        if want and cnt:
            ch0, g0 = solve(tier_try, False, not avoid_head)
            if nmiss(ch0) == 0 and g0 >= 5.0:
                chosen, gap_used, tier_used = ch0, g0, tier_try
                break
    if chosen is None and avoid_head:
        # 1) chi dung canh KHONG phai mat to (ha khoang cach dan neu can); 2) con thieu moi cho canh mat to vao CHINH cho thieu, giu nguyen cac canh dep da chon
        chosen, gap_used = solve(2, False, False)
        if nmiss(chosen):
            pre = {k: dict(c) for k, c in enumerate(chosen) if c}
            gl = gap_used if fill else strict
            ch2 = run([gl] if fill else gl, 0.9, 0.95, 2, True, pre)
            chosen = ch2
    if chosen is None:
        chosen, gap_used = solve(2, False)
    # THIEU VIDEO: phai PHU KIN giong review. Lan luot noi luat (luc nao cung tranh 2 canh lien tiep giong nhau / sat nhau tren dong thoi gian):
    #   1) lay them doan CUNG CANH GOC (nhung cach >= 3s, khong lien tiep);  2-4) dung lai footage da lay, uu tien cho xa nhat tren dong thoi gian (60s -> 20s -> bat ky)
    forced = {}
    if nmiss(chosen) and fill:
        chain = [("same_scene", dict(reuse_t=None, nbs=(NB_HARD,)))]
        if keep_order:
            chain.append(("borrow", dict(reuse_t=None, nbs=(NB_HARD,))))      # muon canh video KE BEN (khong lap footage) truoc khi phai dung lai
        chain += [("reuse60", dict(reuse_t=60.0, nbs=(NB_HARD,))), ("reuse20", dict(reuse_t=20.0, nbs=(NB_HARD,))), ("reuse0", dict(reuse_t=0.0, nbs=(0,)))]
        for tag, kw in chain:
            if tag == "borrow":
                home_only[0] = False
            pre = {k: dict(c) for k, c in enumerate(chosen) if c}
            chosen = run([floor], 0.95, 1.0, 2, True, pre, scene_on=False, tag=tag, **kw)
            if not nmiss(chosen):
                break
        for c in chosen:
            if c and c.get("forced"):
                forced[c["forced"]] = forced.get(c["forced"], 0) + 1
    n_cameo = 0
    if cameo_every > 0:
        n_cameo = _place_cameos(sents, slots, chosen, vids, sim_of, cameo_every, gap_used, locked, banned_idx, variant, emb.thr, floor, phrase=phrase, any_slot=bool(cfg.get("cameo_any", False)))
    miss = [i for i, c in enumerate(chosen) if c is None]
    clips = [c for c in chosen if c]
    adj_near = same_scene = 0
    for j, c in enumerate(chosen):
        if c is None:
            continue
        if c.get("forced"):
            continue                                                   # canh BU (thieu video): da dem rieng o forced_*
        if j and chosen[j - 1] is not None and chosen[j - 1]["v"] == c["v"] and max(c["start"] - chosen[j - 1]["end"], chosen[j - 1]["start"] - c["end"]) < NB_GAP:
            adj_near += 1                                              # 2 canh lien tiep cung video o cho gan nhau
        for d_ in chosen[:j]:
            if d_ is not None and not d_.get("forced") and d_["v"] == c["v"] and d_.get("sc0") is not None and d_.get("sc0") == c.get("sc0") and (c.get("sc1", 0) - c.get("sc0", 0)) < SCENE_LONG and d_.get("sc0", -1) >= 0:
                same_scene += 1                                        # 2 canh cung 1 canh goc (khong bao gio mong muon)
    if clips:
        gap_used = min(c["gapused"] for c in clips)          # khoang cach thuc te nho nhat da dung
    have = float(sum(v.get("dur", 0.0) for v in vids))
    Lsum = float(sum(sl["l"] for sl in slots)) if phrase else len(slots) * Lmax          # luoi deu: giu cach tinh cu
    st = [v.get("stats") or {} for v in vids]
    info = dict(slots=len(slots), missing=len(miss), anchors=sum(1 for s in sents if s["anchor"]), t_anchors=sum(1 for s in sents if s["tanchor"]),
                v_anchors=sum(1 for s in sents if s["vanchor"]), vis_on=use_vis and any(v.get("VS") is not None for v in vids),
                text_clips=sum(1 for c in clips if c["kind"] == "noidung"), vis_clips=sum(1 for c in clips if c.get("vsim", 0.0) >= VIS_OK and sents[c["si"]].get("en")),
                relaxed=sum(1 for c in clips if c["relaxed"]),
                total=float(sum(c["l"] for c in clips)), gap_req=gap0, gap_used=float(gap_used), reused=bool(gap_used < 0), floor=floor, fill=fill,
                have_s=have, need_req_s=Lsum + len(slots) * gap0, need_used_s=Lsum + len(slots) * max(gap_used, 0.0), need_min_s=Lsum,
                rhythm="phrase" if phrase else "grid", keep_order=keep_order, off_order=sum(1 for c in clips if c["v"] != assign[c["si"]] and not c.get("cameo")),
                pace=cfg.get("pace", "fast") if phrase else "", avg_len=(Lsum / len(slots)) if slots else 0.0,
                ppl_strict=ppl_strict, have_ppl=have_ppl, have_main=have_main, main_strict=main_strict, tier_used=tier_used,
                tier0=sum(1 for c in clips if c["tier"] <= 1), main_clips=sum(1 for c in clips if c.get("main", 0.0) >= 0.5),
                avoid_head=avoid_head, have_head=any(v.get("has_ppl") or v.get("has_faces") for v in vids), head_wins=sum(x.get("head", 0) for x in st),
                head_clips=sum(1 for c in clips if c.get("head", 0.0) >= HEAD_BAN and not c.get("cameo")), adj_near=adj_near, same_scene=same_scene, forced_scene=forced.get("same_scene", 0), forced_reuse=sum(v for k, v in forced.items() if k.startswith("reuse")), forced_any=forced.get("reuse0", 0),
                cameo=n_cameo, cameo_every=cameo_every, cameo_pool=sum(int((v["A"]["main"] >= CAMEO_MIN).sum()) for v in vids if v.get("A") is not None),
                win_total=sum(x.get("total", 0) for x in st), win_gfx=sum(x.get("gfx", 0) for x in st), win_still=sum(x.get("still", 0) for x in st))
    return clips, info


def alternatives(sents, assign, vids, cfg, emb, clips, idx, skip, mode="best"):
    """Doi canh o vi tri idx: chon canh tot nhat KHAC (khong trung, van cach xa cac canh khac). Khop loi van la uu tien so 1.
    Xet moi video (uu tien video da gan cho cau). mode: 'best' = diem cao nhat, 'main' = chi canh co nhan vat chinh, 'person' = chi canh co nguoi cu dong."""
    gap = cfg.get("gap", 15.0)
    use_vis = bool(cfg.get("vis_on", True))
    if clips[idx].get("cameo") and mode == "best":
        mode = "main"                                                   # doi canh gioi thieu nhan vat -> van la canh nhan vat chinh (khac)
    cameo = bool(clips[idx].get("cameo")) and mode == "main"
    main_w = W_MAIN if cfg.get("main_on", False) else 0.0
    avoid_head = bool(cfg.get("avoid_head", True)) and mode == "best"          # chon rieng 'nhan vat chinh' / 'nguoi' thi khong loc mat to
    head_w = W_HEAD if avoid_head else 0.0
    c = clips[idx]
    s = sents[c["si"]]
    sv = emb.encode([s["text"]])[0]
    l = c["l"]
    phrase = cfg.get("rhythm") == "phrase"
    keep_order = phrase and bool(cfg.get("keep_order", False))
    home = assign[c["si"]]
    V = len(vids)
    others = {v: [(x["start"], x["end"]) for j, x in enumerate(clips) if j != idx and x["v"] == v] for v in range(V)}
    others_sc = {v: [(x["start"], x["end"], x.get("sc0"), x.get("sc1")) for j, x in enumerate(clips) if j != idx and x["v"] == v and x.get("sc0") is not None] for v in range(V)}
    nbrs = [clips[j] for j in (idx - 1, idx + 1) if 0 <= j < len(clips)]
    gs = [max(gap, 10.0)] + [x for x in (12.0, 10.0) if x < gap]
    gu = cfg.get("gap_used")
    if gu is not None and gu < min(gs):
        gs.append(max(float(gu), HARD_FLOOR))                    # da phai ha khoang cach de phu kin giong => doi canh cung duoc phep xuong muc do
    if mode != "best" and gs[-1] > HARD_FLOOR:
        gs.append(HARD_FLOOR)                          # nhan vat chinh / nguoi it canh: cho phep gan nhau hon (van >= 5s)
    order = [home] + [x for d in range(1, V) for x in (home - d, home + d) if 0 <= x < V]
    def search(nbg, vorder):
        best = None
        best_head = None                                                   # canh mat to tot nhat: chi dung khi khong con canh nao khac
        for g in gs:
            for v in vorder:
                wins = vids[v]["wins"]
                sm = (vids[v]["M"] @ sv) if len(vids[v]["M"]) else np.zeros(0)
                vrow = vis_row(vids[v], c["si"]) if (use_vis and s.get("en")) else None
                for i, w in enumerate(wins):
                    if w["end"] - w["start"] < l - (1e-6 if phrase else 0.06) or (v, round(w["start"], 1)) in skip:
                        continue
                    if mode == "main" and w.get("main", 0.0) < 0.5:
                        continue
                    if mode == "person" and w.get("tier", 2) > 1:
                        continue
                    a, b = w["start"], w["start"] + l
                    if v == c["v"] and abs(a - c["start"]) < 0.5:
                        continue
                    if not _free(others[v], a, b, g):
                        continue
                    if _same_scene(w, a, b, others_sc[v]):
                        continue                                    # cung canh goc voi 1 canh da co: khong bao gio
                    if nbg and any(x["v"] == v and max(a - x["end"], x["start"] - b) < nbg for x in nbrs):
                        continue                                    # sat canh ke ben tren dong thoi gian (cung video): thu cho khac truoc
                    simv = float(sm[i]) if len(sm) else 0.0
                    visw = float(vrow[i]) if vrow is not None else 0.0
                    sc = _role_score(s["role"], w, simv if simv >= emb.thr * 0.6 else 0.0, emb.thr, visw, head_w, main_w)
                    if cameo:
                        sc += W_CLEAR * min(1.0, max(0.0, (w.get("fa", 0.0) - 0.003) / 0.027))          # canh gioi thieu nhan vat: uu tien thay ro mat
                    if phrase:
                        sc += (0.9 * simv if simv >= emb.thr else 0.0) + (0.65 * visw if visw >= VIS_GATE else 0.0)
                    if v != home:
                        sc -= 0.10 if phrase else 0.35                  # van uu tien video da gan cho cau nay
                    rank = (int(_match_level(simv, visw, emb.thr)), sc)
                    if avoid_head and w.get("head", 0.0) >= HEAD_BAN and s["role"] != "person":
                        if best_head is None or rank > (int(_match_level(best_head[3], best_head[4], emb.thr)), best_head[0]):
                            best_head = (sc, v, w, simv, visw)
                        continue
                    if best is None or rank > (int(_match_level(best[3], best[4], emb.thr)), best[0]):
                        best = (sc, v, w, simv, visw)
            if best:
                break
        return best, best_head

    best = best_head = None
    if keep_order:                                           # bam thu tu video: doi canh khac nhung van TRONG video da gan; het cho moi sang video ke ben
        for nbg in (NB_GAP, NB_HARD):
            b_, h_ = search(nbg, [home])
            best_head = best_head or h_
            if b_:
                best = b_
                break
    if not best:
        best2, head2 = search(NB_GAP, order)
        if not best2 and not head2 and not best_head:
            best2, head2 = search(NB_HARD, order)            # khong con cho nao xa >= 20s thi chap nhan >= 10s (khong bao gio sat nhau / cung canh goc)
        best, best_head = best2, (head2 or best_head)
    if not best:
        best = best_head
    if not best:
        return None
    sc, v, w, simv, visw = best
    n = dict(c)
    n.update(v=v, start=w["start"], end=w["start"] + l, sim=simv, vsim=visw, q=w["q"], score=sc,
             kind="nhanvat" if cameo else ("noidung" if simv >= emb.thr else ("hinh" if (s.get("en") and visw >= VIS_OK) else "vaitro")),
             tier=int(w.get("tier", 2)), main=float(w.get("main", 0.0)), head=float(w.get("head", 0.0)), ppl=w.get("ppl"), borrowed=(v != home), relaxed=c.get("relaxed", False), sc0=w.get("sc0"), sc1=w.get("sc1"))
    return n
