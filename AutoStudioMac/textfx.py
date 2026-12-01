# -*- coding: utf-8 -*-
"""Ap KIEU CHU / VI TRI phu de va VUNG CHE SUB CU vao ban nhap CapCut qua pycapcut.
Nguyen tac: pycapcut doi ten tham so theo ban, nen moi doi tuong deu duoc tao bang  _new()  - chi truyen tham so ma ban pycapcut dang cai CO NHAN, phan nao khong co thi bo qua va
BAO (log) chu khong lam hong ca viec: phu de van duoc chen, chi thieu phan trang tri do. Khong import pycapcut o day (nhan `cc` tu ben goi) de kiem thu duoc.
"""
import inspect, os, json
import looks as L


class FxError(RuntimeError):
    pass


def _accepts(fn, kw):
    """Giu lai cac tham so ma ham/lop `fn` nhan (neu fn nhan **kwargs thi giu het)."""
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return dict(kw), []
    if any(p.kind == p.VAR_KEYWORD for p in params.values()):
        return dict(kw), []
    use = {k: v for k, v in kw.items() if k in params}
    return use, sorted(set(kw) - set(use))


def _new(cc, names, what, log, *args, **kw):
    """Tao doi tuong pycapcut theo lop dau tien co trong `names`. Raise FxError neu khong co lop / tao loi. Tham so thua bi bo va ghi log."""
    cls = next((getattr(cc, n) for n in names if getattr(cc, n, None) is not None), None)
    if cls is None:
        raise FxError("bản pycapcut này không có %s" % what)
    use, dropped = _accepts(cls, kw)
    try:
        obj = cls(*args, **use)
    except Exception as e:                                    # noqa
        raise FxError("không tạo được %s: %s: %s" % (what, type(e).__name__, str(e)[:140]))
    if dropped:
        log("%s: bản pycapcut này không nhận tham số %s — bỏ qua phần đó." % (what, ", ".join(dropped)))
    return obj


def _try(cc, names, what, log, *args, **kw):
    """Giong _new nhung loi chi ghi log va tra None (phan trang tri phu)."""
    try:
        return _new(cc, names, what, log, *args, **kw)
    except FxError as e:
        log("Bỏ qua %s — %s." % (what, e))
        return None


# ------------------------------------------------------------------ kieu chu + vi tri cho phu de
def build_kit(cc, look, size, font, log):
    """-> dict(style, border, background, shadow, font). `style` luon co (neu khong tao duoc thi raise)."""
    k = L.norm_look(look)
    st = dict(size=float(size), bold=k["bold"], italic=k["italic"], underline=k["underline"], color=L.rgb01(k["color"]), alpha=k["alpha"] / 100.0, align=1, auto_wrapping=True)
    style = _new(cc, ("TextStyle", "Text_style"), "kiểu chữ", log, **st)
    kit = dict(style=style, font=font, border=None, background=None, shadow=None)
    b = k["border"]
    if b["on"] and b["width"] > 0:
        kit["border"] = _try(cc, ("TextBorder", "Text_border"), "viền chữ", log, alpha=b["alpha"] / 100.0, color=L.rgb01(b["color"]), width=float(b["width"]))
    g = k["bg"]
    if g["on"]:
        kit["background"] = _try(cc, ("TextBackground", "Text_background"), "nền chữ", log, color=g["color"], style=1, alpha=g["alpha"] / 100.0, round_radius=g["radius"] / 100.0,
                                 height=g["pady"] / 100.0, width=g["padx"] / 100.0, horizontal_offset=0.5, vertical_offset=0.5)
    s = k["shadow"]
    if s["on"]:
        kit["shadow"] = _try(cc, ("TextShadow", "Text_shadow"), "bóng chữ", log, alpha=s["alpha"] / 100.0, color=L.rgb01(s["color"]), diffuse=float(s["blur"]),
                             distance=float(s["distance"]), angle=float(s["angle"]))
    return kit


def import_subs(cc, new_script, srt_path, track_name, look, font, size, pos, log):
    """Nhap SRT thanh track phu de co kieu + vi tri. new_script() tra ve ScriptFile moi (moi lan thu 1 ban nhap sach de khong bi trung dong neu lan truoc loi giua chung).
    -> noi dung ban nhap (dict). Thu tu cac cach: day du (kieu + vi tri) -> chi kieu co ban -> chi chu thuong; cach nao chay duoc thi dung."""
    from pycapcut import trange
    kit = build_kit(cc, look, size, font, log)
    pos = L.norm_pos(pos)
    clip = _try(cc, ("ClipSettings", "Clip_settings"), "vị trí phụ đề", log, transform_x=pos["x"], transform_y=pos["y"])
    ref = None
    if kit["font"] is not None or kit["border"] is not None or kit["background"] is not None or kit["shadow"] is not None:
        extra = {k: v for k, v in (("font", kit["font"]), ("border", kit["border"]), ("background", kit["background"]), ("shadow", kit["shadow"])) if v is not None}
        ref = _try(cc, ("TextSegment", "Text_segment"), "mẫu kiểu chữ", log, "x", trange(0, 1000000), style=kit["style"], **extra)
    attempts = []
    if ref is not None:
        attempts.append(("kiểu chữ đầy đủ", dict(style_reference=ref)))
    attempts.append(("kiểu chữ cơ bản", dict(text_style=kit["style"])))
    last = None
    for label, kw in attempts:
        if clip is not None:
            kw["clip_settings"] = clip
        script = new_script()
        try:
            script.import_srt(srt_path, track_name=track_name, **kw)
            if label != attempts[0][0]:
                log("Phụ đề chèn bằng %s (cách đầy đủ không chạy được: %s)." % (label, last))
            return json.loads(script.dumps())
        except Exception as e:                                # noqa
            last = "%s: %s" % (type(e).__name__, str(e)[:120])
            log("Chèn phụ đề bằng %s lỗi — %s" % (label, last))
            if clip is not None:
                kw.pop("clip_settings", None)
    # cuoi cung: bo ca vi tri
    script = new_script()
    script.import_srt(srt_path, track_name=track_name, text_style=kit["style"])
    log("Phụ đề chèn ở kiểu chữ + vị trí MẶC ĐỊNH (các cách có kiểu riêng đều lỗi: %s)." % last)
    return json.loads(script.dumps())


# ------------------------------------------------------------------ che sub cu
BLUR_EXACT = ("模糊", "blur", "gaussianblur", "高斯模糊", "基础模糊")


def _norm_name(n):
    return str(n or "").lower().replace(" ", "").replace("_", "")


def _enum_members(E):
    try:
        return list(E)
    except TypeError:
        return []


def find_enum(cc, enum_names, exact, contains):
    """Tim thanh vien enum theo ten: uu tien khop CHINH XAC (exact), roi den ten co chua (contains). -> member | None."""
    best, score = None, 99
    for en in enum_names:
        E = getattr(cc, en, None)
        if E is None:
            continue
        for key in exact:
            fn = getattr(E, "from_name", None)
            if fn is not None:
                try:
                    m = fn(key)
                    if m is not None:
                        return m
                except Exception:                              # noqa
                    pass
        for m in _enum_members(E):
            n = _norm_name(getattr(m, "name", ""))
            sc = 0 if n in exact else (1 if any(c in n for c in contains) else 99)
            if sc < score:
                best, score = m, sc
    return best


def find_blur(cc):
    return find_enum(cc, ("VideoSceneEffectType", "VideoCharacterEffectType"), BLUR_EXACT, ("模糊", "blur"))


def find_rect_mask(cc):
    return find_enum(cc, ("MaskType",), ("矩形", "rectangle", "rect"), ("矩形", "rect"))


def main_video(data, skip=lambda t: False):
    """Doan video cua track hinh chinh (track video dai nhat, khong tinh track do tool tao): [dict(path, kind, ts, dur, ss, sd, speed, clip)] don vi micro giay."""
    mats = {}
    for lst in ((data.get("materials") or {}).get("videos") or [],):
        for m in lst if isinstance(lst, list) else []:
            if isinstance(m, dict) and m.get("id"):
                mats[m["id"]] = m
    best, bd = None, -1
    for t in data.get("tracks", []):
        if t.get("type") != "video" or skip(t):
            continue
        d = sum(int((s.get("target_timerange") or {}).get("duration") or 0) for s in t.get("segments") or [])
        if d > bd:
            best, bd = t, d
    out = []
    for s in (best or {}).get("segments") or []:
        m = mats.get(s.get("material_id")) or {}
        tr, sr = s.get("target_timerange") or {}, s.get("source_timerange") or {}
        out.append(dict(path=m.get("path") or "", kind=m.get("type") or "video", ts=int(tr.get("start") or 0), dur=int(tr.get("duration") or 0),
                        ss=int(sr.get("start") or 0), sd=int(sr.get("duration") or 0), speed=float(s.get("speed") or 1.0), clip=s.get("clip") or {}))
    return out


def _video_track(cc, script, name, rel, log):
    kw, _ = _accepts(script.add_track, dict(relative_index=rel))
    script.add_track(cc.TrackType.video, name, **kw)


def _clip_from(cc, clip, log):
    """Chep vi tri / ty le cua doan video goc sang ban sao (de vung blur dung cho)."""
    try:
        sc, tf = clip.get("scale") or {}, clip.get("transform") or {}
        return _try(cc, ("ClipSettings", "Clip_settings"), "vị trí bản sao video", log, scale_x=float(sc.get("x", 1.0)), scale_y=float(sc.get("y", 1.0)),
                    transform_x=float(tf.get("x", 0.0)), transform_y=float(tf.get("y", 0.0)), rotation=float(clip.get("rotation", 0.0)))
    except Exception:                                          # noqa
        return None


def solid_runs(segs):
    """Gom cac doan video chinh LIEN NHAU (cung file, nguon + timeline noi tiep nhau) thanh tung chang: moi chang = 1 THANH MO LIEN (khong cat theo tung doan video).
    -> [dict(path, ts, dur, ss, sd, speed, clip)]; speed = (do dai nguon) / (do dai tren timeline) -> thanh chay tron tu dau chang den cuoi chang."""
    runs, TOL = [], 50_000
    for s in sorted(segs, key=lambda x: x["ts"]):
        r = runs[-1] if runs else None
        if r and r["path"] == s["path"] and abs(s["ts"] - (r["ts"] + r["dur"])) <= TOL and abs(s["ss"] - (r["ss"] + r["sd"])) <= TOL and r["clip"] == s["clip"]:
            r["dur"] = s["ts"] + s["dur"] - r["ts"]
            r["sd"] = s["ss"] + s["sd"] - r["ss"]
        else:
            runs.append(dict(path=s["path"], kind=s.get("kind"), ts=s["ts"], dur=s["dur"], ss=s["ss"], sd=s["sd"], clip=s["clip"]))
    for r in runs:
        r["speed"] = max(0.1, min(100.0, r["sd"] / float(max(1, r["dur"]))))
    return runs


def _add_blur_clip(cc, tmp, track, rel, segs, cover, size, log):
    """[place = clip] Lop blur = MOT THANH LIEN (ban sao doan video chinh chay tron suot) + hieu ung lam mo + mat na chu nhat. Khong cat theo tung doan video: can chinh chi keo dai thanh.
    Hieu ung: cover["fx"] trong pycapcut (neu co cover["learned"] thi sau do duoc thay bang hieu ung hoc tu project that cua nguoi dung, xem blurfx.apply_learned).
    Mot doan loi chi bo rieng doan do (ghi log), khong lam mat ca lop. Do dai file trong project co the lech vai ms so voi do dai pymediainfo doc duoc -> nang do dai vat lieu."""
    from pycapcut import trange
    import blurfx
    c = L.norm_cover(cover)
    eff = blurfx.member(cc, c["fx"]) or find_blur(cc)
    mt = find_rect_mask(cc)
    if eff is None:
        raise FxError("bản pycapcut này không có hiệu ứng làm mờ (blur)")
    if mt is None:
        raise FxError("bản pycapcut này không có mặt nạ hình chữ nhật")
    params = blurfx.level_params(eff, c["level"])
    W, H = size
    _video_track(cc, tmp, track, rel, log)
    mats, n, missing, bad, why = {}, 0, 0, 0, ""
    runs = solid_runs(segs)
    for s in runs:
        if not s["path"] or not os.path.isfile(s["path"]):
            missing += 1
            why = why or "không thấy file video gốc: %s" % (s["path"] or "?")
            continue
        try:
            mat = mats.get(s["path"])
            if mat is None:
                mat = mats[s["path"]] = _new(cc, ("VideoMaterial",), "bản sao video", log, s["path"])       # 1 vat lieu / file (khong doc lai file cho tung doan)
            need = int(s["ss"]) + max(1, int(s["sd"]))
            if getattr(mat, "duration", 0) < need:
                mat.duration = need
            mw, mh = float(getattr(mat, "width", 0) or 0), float(getattr(mat, "height", 0) or 0)
            fit = min(W / mw, H / mh) if mw > 0 and mh > 0 else 1.0       # CapCut co hinh vao khung (contain)
            kw = dict(source_timerange=trange(s["ss"], max(1, s["sd"])), speed=s["speed"], volume=0.0)
            clip = _clip_from(cc, s["clip"], log)
            if clip is not None:
                kw["clip_settings"] = clip
            seg = _new(cc, ("VideoSegment", "Video_segment"), "bản sao video", log, mat, trange(s["ts"], max(1, s["dur"])), **kw)
            if mw > 0 and mh > 0:                                          # tam + kich thuoc vung theo PIXEL cua video goc
                cx, cy = c["x"] * W / 2.0 / fit, c["y"] * H / 2.0 / fit
                mk = dict(center_x=cx, center_y=cy, size=min(1.0, c["h"] * H / fit / mh), rect_width=min(1.0, c["w"] * W / fit / mw), feather=10.0, round_corner=0.0)
            else:
                mk = dict(size=c["h"], rect_width=c["w"])
            use, dropped = _accepts(seg.add_mask, mk)
            seg.add_mask(mt, **use)
            try:
                seg.add_effect(eff, params)
            except TypeError:
                seg.add_effect(eff)
            tmp.add_segment(seg, track)
            n += 1
        except Exception as e:                                             # noqa
            bad += 1
            why = why or "%s: %s" % (type(e).__name__, str(e)[:140])
    if not n:
        raise FxError(why or "project không có đoạn video nào để làm mờ")
    if missing or bad:
        log("Blur: bỏ qua %d đoạn video (%s)." % (missing + bad, why))
    return "blur liền %d thanh, hiệu ứng %s, độ mờ %d" % (n, (c["learned"] or {}).get("name") or blurfx.label_of(c["fx"]), c["level"])


def _add_blur_fx(cc, tmp, track, segs, cover, log):
    """[place = fx, mac dinh] Blur la CLIP HIEU UNG that tren TRACK HIEU UNG cua CapCut (khong co ban sao video, khong co mat na): keo dai / ngan, doi do mo, doi hieu ung ngay trong CapCut.
    Moi chang video lien nhau = MOT clip hieu ung (khong cat theo tung doan video). Hieu ung cua CapCut tren track hieu ung lam mo ca khung hinh - muon gioi han vung thi chinh trong CapCut."""
    from pycapcut import trange
    import blurfx
    c = L.norm_cover(cover)
    eff = blurfx.member(cc, c["fx"]) or find_blur(cc)
    if eff is None:
        raise FxError("bản pycapcut này không có hiệu ứng làm mờ (blur)")
    params = blurfx.level_params(eff, c["level"])
    kw, _ = _accepts(tmp.add_track, dict(relative_index=1))
    tmp.add_track(cc.TrackType.effect, track, **kw)
    n = 0
    for s in solid_runs(segs):
        if s["dur"] <= 0:
            continue
        try:
            tmp.add_effect(eff, trange(s["ts"], max(1, s["dur"])), track, params=params)
        except TypeError:
            tmp.add_effect(eff, trange(s["ts"], max(1, s["dur"])), track)
        n += 1
    if not n:
        raise FxError("project không có đoạn video nào để làm mờ")
    return "blur trên TRACK HIỆU ỨNG, %d clip liền, hiệu ứng %s, độ mờ %d" % (n, (c["learned"] or {}).get("name") or blurfx.label_of(c["fx"]), c["level"])


def _add_blur(cc, tmp, track, rel, segs, cover, size, log):
    """Chon cach dung blur theo cover["place"]: fx (clip hieu ung tren track hieu ung) | clip (ban sao video + mat na)."""
    if L.norm_cover(cover)["place"] == "clip":
        return _add_blur_clip(cc, tmp, track, rel, segs, cover, size, log)
    return _add_blur_fx(cc, tmp, track, segs, cover, log)


def add_cover(cc, data, cover, size, track, cache_dir, log, skip=lambda t: False):
    """Them lop che sub cu bang BLUR vao ban nhap tam: mac dinh la clip HIEU UNG tren TRACK HIEU UNG (place=fx); place=clip: ban sao video + mat na chu nhat tren track video. MOT THANH LIEN. -> noi dung ban nhap (dict) | None (da bao ly do).
    Khong co thanh nen den: blur loi (thieu hieu ung/mat na/file video) thi bao ro ly do, khong them lop che."""
    import blurfx
    c = L.norm_cover(cover)
    if c["mode"] == "off":
        return None
    segs = [s for s in main_video(data, skip) if s["dur"] > 0]
    if not segs:
        log("Không che sub được: project chưa có video.")
        return None
    rel = 1
    for t in data.get("tracks", []):                                   # xep tren moi track video co san
        if t.get("type") == "video":
            for s in t.get("segments") or []:
                rel = max(rel, int(s.get("render_index") or 0) + 1)
    rel = min(rel, 9000)
    tmp = cc.ScriptFile(size[0], size[1])
    try:
        done = (tmp, _add_blur(cc, tmp, track, rel, segs, c, size, log))
    except Exception as e:                                             # noqa
        why = "%s: %s" % (type(e).__name__, str(e)[:160])
        log("⚠ Blur KHÔNG làm được (%s) — không thêm vùng che." % why)
        return {"_cover": dict(kind="none", mode="blur", why=why)}
    out = json.loads(done[0].dumps())
    nl = blurfx.apply_learned(out, c["learned"], c["level"]) if c["learned"] else 0
    log("Đã thêm vùng che sub cũ: %s%s." % (done[1], (" (dùng hiệu ứng «%s» học từ project của bạn)" % c["learned"]["name"]) if nl else ""))
    out["_cover"] = dict(kind="blur", mode="blur", why="")
    return out


def support_report(cc):
    """Cac tinh nang kieu chu / che sub ma ban pycapcut dang cai CO (dung cho selftest, khong coi la loi)."""
    out = []
    for what, names in (("viền chữ", ("TextBorder", "Text_border")), ("nền chữ", ("TextBackground", "Text_background")), ("bóng chữ", ("TextShadow", "Text_shadow")),
                        ("vị trí (ClipSettings)", ("ClipSettings", "Clip_settings")), ("mẫu kiểu (TextSegment)", ("TextSegment", "Text_segment"))):
        cls = next((getattr(cc, n) for n in names if getattr(cc, n, None) is not None), None)
        out.append("%s: %s" % (what, "có" if cls is not None else "KHÔNG CÓ"))
    b, m = find_blur(cc), find_rect_mask(cc)
    out.append("blur: %s" % (getattr(b, "name", b) if b is not None else "không tìm thấy hiệu ứng blur"))
    out.append("mặt nạ chữ nhật: %s" % (getattr(m, "name", m) if m is not None else "không tìm thấy"))
    return out
