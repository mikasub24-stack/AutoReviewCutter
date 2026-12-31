# -*- coding: utf-8 -*-
"""✨ Tự dựng trong Edit (2.6.30): giọng TTS + video gốc -> bản dựng hoàn chỉnh, sửa tiếp được bằng tay.

Phần KHÔNG có giao diện (kiểm thử được không cần Tk):
- find_inputs(p): lấy giọng (các lớp audio không phải nhạc nền) và video gốc (hàng Video) đang có trong Edit.
- voice_file(...): nhiều đoạn giọng -> một file giọng liền theo đúng vị trí trên timeline (để SmartCut nghe một lần).
- analyze(...): chạy SmartCut «Cắt theo lời review» (nghe giọng, hiểu từng đoạn video, chọn cảnh khớp lời).
- build(...): từ kết quả SmartCut -> hàng Video (cảnh nối liền, lấp đầy khung, phóng chậm / giật zoom đầu cảnh),
  giọng gốc giữ nguyên, tắt tiếng video gốc, phụ đề ngắn kiểu Shorts (không tràn mép khung dọc), nhạc nền miễn bản quyền.
Không có tiếng chuyển cảnh (Tâm, 23/12: «bỏ phần tiếng chuyển cảnh»).
Nút và hiệu ứng con trỏ kéo clip lên timeline: edit_autoedit_ui.py."""
import math
import os, re, copy, time, hashlib
from pathlib import Path

import edit_render as core
import edit_timeline as TLm

FRAMES = (("Ngang 16:9 (YouTube)", "1920 × 1080"), ("Dọc 9:16 (Shorts / TikTok / Reels)", "1080 × 1920"),
          ("Vuông 1:1", "1080 × 1080"), ("Giữ khung đang chọn", None))
PACES = (("Nhanh (cảnh ~2,3 giây)", "fast"), ("Vừa (cảnh ~2,9 giây)", "mid"), ("Chậm (cảnh ~3,6 giây)", "slow"))
MOTIONS = (("Không zoom", "off"), ("Chỉ ở câu nhấn mạnh (nhẹ)", "accent"), ("Vừa (phóng chậm + giật zoom xen kẽ)", "mid"), ("Mạnh (giật zoom mỗi cảnh)", "strong"))
ACCENT_GAP = 6.        # «Chỉ ở câu nhấn mạnh»: hai lần giật zoom cách nhau ít nhất 6 giây, mỗi cảnh tối đa một lần
ACCENT_KICK = .07      # và nhẹ hơn (7 % thay vì 12 %)
FITS = (("Lấp đầy khung (cắt hai bên, canh theo người)", "fill"), ("Giữ nguyên hình trên nền mờ", "blur"))
TRANS = (("Có (chớp trắng / chớp đen ở chỗ đổi đoạn)", "on"), ("Không", "off"))
SPEEDS = (("Có (chậm lại cảnh hành động đẹp, nhanh lên cảnh đứng yên)", "on"), ("Không", "off"))
CAPTION_FONT = "Montserrat ExtraBold"
DATA = os.path.join(os.path.expanduser("~"), "SmartCutData")
END_PUNCT = re.compile(r"[.!?…;:,]$")
EMPH = re.compile(r"\d|!")


# ------------------------------------------------------------------ ghi vết
_LOG = {"f": None}


def log_path():
    import appinfo
    return os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR, "tu_dung_log.txt")


def trace(text):
    """Ghi từng bước của Tự dựng vào ~/AutoStudioData/tu_dung_log.txt (giữ ~300 KB cuối): app văng ra thì biết đang ở bước nào."""
    try:
        path = log_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.isfile(path) and os.path.getsize(path) > 600_000:
            tail = open(path, "rb").read()[-300_000:]
            open(path, "wb").write(tail)
        with open(path, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + str(text).replace("\n", " | ")[:2000] + "\n")
    except Exception:
        pass


def crash_guard():
    """Lỗi tầng dưới (thư viện AI / OpenCV / ffmpeg làm sập cả app) cũng ghi được vết vào tu_dung_log.txt."""
    if _LOG["f"] is not None:
        return
    try:
        import faulthandler
        _LOG["f"] = open(log_path(), "a", encoding="utf-8")
        faulthandler.enable(_LOG["f"], all_threads=True)
    except Exception:
        _LOG["f"] = None


# ------------------------------------------------------------------ đầu vào
def is_video(path):
    return Path(str(path)).suffix.lower() not in core.PICTURE


def find_inputs(p):
    """(các lớp giọng, các video gốc). Giọng = lớp audio không phải nhạc nền; video = tệp trên hàng Video (mỗi tệp một lần, theo thứ tự xuất hiện)."""
    voices = [a for a in p.get("audio", []) if TLm.audio_role(a) != "bgm"]
    vids = []
    for c in p.get("clips", []):
        if c.get("gap") or not c.get("path") or not is_video(c["path"]):
            continue
        if c["path"] not in vids:
            vids.append(c["path"])
    return voices, vids


def plain_voice(voices):
    """Một đoạn giọng nguyên file, bắt đầu từ 0, không đổi tốc độ / hiệu ứng: SmartCut nghe thẳng file gốc (dùng lại bộ nhớ đệm)."""
    if len(voices) != 1:
        return None
    a = voices[0]
    if abs(float(a.get("start", 0))) > .01 or abs(float(a.get("speed", 1) or 1) - 1) > .001:
        return None
    if a.get("voice_fx") not in (None, "", "Không") or a.get("semitones") or a.get("fade_in") or a.get("fade_out"):
        return None
    if float(a.get("in", 0) or 0) > .01 or abs(float(a["end"]) - float(a.get("raw", a["end"]))) > .05:
        return None
    return a["path"]


def voice_file(ff, voices, folder=DATA, run=None):
    """Các đoạn giọng -> MỘT file giọng (wav) đặt đúng vị trí trên timeline, bắt đầu từ giây 0 của bản dựng."""
    if not voices:
        raise ValueError("Chưa có giọng: thêm file giọng TTS vào Edit (＋ Lớp → Thêm âm thanh) rồi bấm lại ✨ Tự dựng.")
    direct = plain_voice(voices)
    if direct:
        return direct
    os.makedirs(folder, exist_ok=True)
    sig = hashlib.md5(repr([(a["path"], a.get("start"), a.get("end"), a.get("speed"), a.get("in"), a.get("voice_fx"), a.get("semitones"),
                             os.path.getmtime(a["path"]) if os.path.exists(a["path"]) else 0) for a in voices]).encode()).hexdigest()[:12]
    dst = os.path.join(folder, "tudung_giong_%s.wav" % sig)
    if os.path.isfile(dst) and os.path.getsize(dst) > 1000:
        return dst
    cmd = [ff, "-hide_banner", "-nostdin", "-y", "-loglevel", "error"]
    f, tags = [], []
    for j, a in enumerate(voices):
        st = max(0., float(a.get("start", 0)))
        te = max(.01, float(a["end"]) - st)
        cmd += ["-i", a["path"]]
        f.append(f"[{j}:a]{core.voice_filters(a)},atrim=duration={te:.6f},asetpts=PTS-STARTPTS,adelay={round(st * 1000)}:all=1[v{j}]")
        tags.append(f"[v{j}]")
    f.append("".join(tags) + (f"amix=inputs={len(tags)}:normalize=0:duration=longest[out]" if len(tags) > 1 else "anull[out]"))
    cmd += ["-filter_complex", ";".join(f), "-map", "[out]", "-ac", "2", "-ar", "44100", dst]
    r = run(cmd) if run else core.shell(cmd[0], cmd[1:])
    if getattr(r, "returncode", 0) != 0 or not os.path.isfile(dst):
        err = getattr(r, "stderr", b"") or b""
        raise RuntimeError("Không ghép được các đoạn giọng: " + (err.decode("utf-8", "ignore") if isinstance(err, bytes) else str(err))[-300:])
    return dst


# ------------------------------------------------------------------ SmartCut
def pick_voice_model(safe=False, log=lambda t: None):
    """Mô hình nghe giọng TTS để cắt khớp lời (mốc thời gian từng từ): large-v3 trên GPU (đường chạy chính).
    CPU chỉ là dự phòng (GPU lỗi / chế độ an toàn sau khi bị sập): dùng medium cho nhanh và ghi rõ lý do."""
    from smartcut import asr
    import edit_autosub
    gpu, why = False, ""
    if safe:
        why = "chế độ an toàn sau khi phần GPU bị sập"
    else:
        try:
            st, txt = asr.gpu_info()
            gpu, why = st == "gpu", txt
        except Exception as e:
            why = str(e)[:120]
    if gpu:
        log("Nghe giọng bằng 'large-v3' trên GPU%s." % ("" if asr.model_ready("large-v3") else " (lần đầu tải mô hình ~3 GB)"))
        return "large-v3"
    m, _ = edit_autosub.pick_model(asr, "medium")
    log("Nghe giọng bằng CPU vì %s: dùng '%s' thay cho large-v3 cho nhanh." % (why, m))
    return m


def session_for(voice, videos, pace="fast", model="medium", lang="vi"):
    from smartcut import pipeline
    S = pipeline.Session()
    S.files, S.audios = list(videos), [voice]
    c = S.cfg
    c.update(rhythm="phrase", pace=pace, model=model, lang=lang, trim=False,           # giọng TTS: giữ nguyên thời gian (không cắt khoảng lặng) để khớp đúng timeline
             use_src=True, neural=True,       # nghe tiếng gốc: ghép cảnh theo nghĩa giữa lời TTS và lời gốc (kèm hình); có bộ nhớ đệm, lần sau không nghe lại
             vis_on=True, avoid_head=True, fill=True, floor=3.0, gap=15.0, Lmax=4.0,
             ppl_on=True, ppl_strict=False, main_on=False, keep_order=False,
             cameo=True, cameo_every=70.0, cameo_any=True)   # đầu video và cứ ~70 giây một cảnh rõ mặt nhân vật chính; còn lại chọn cảnh đẹp khớp lời
    return S


def analyze(S, log, progress, cancel, transcribe=None):
    """Nghe + hiểu video (0..85 %) rồi chọn cảnh (85..100 %)."""
    kw = {"transcribe": transcribe} if transcribe else {}
    S.analyze(log, lambda f: progress(.85 * f), cancel, **kw)
    if cancel():
        raise InterruptedError("Đã dừng.")
    log("Đang chọn cảnh khớp từng câu…")
    info = S.select(lambda f: progress(.85 + .15 * f), cancel)
    return info


# ------------------------------------------------------------------ xem kỹ cảnh (mục 1, 4, 7)
def _overlap(a, b):
    return max(0., min(a["start"] + a["l"], b["start"] + b["l"]) - max(a["start"], b["start"]))


def repeats(clips, near=5):
    """Chỉ số các cảnh trùng (cùng video, chồng lên nhau > 25 %) với một trong `near` cảnh ngay trước."""
    bad = []
    for i, c in enumerate(clips):
        for d in clips[max(0, i - near):i]:
            if d["v"] == c["v"] and _overlap(c, d) > .25 * min(c["l"], d["l"]):
                bad.append(i)
                break
    return bad


def make_judge(log=lambda t: None):
    """Hàm chấm «đẹp» bằng CLIP của SmartCut nếu máy đã tải mô hình (không tự tải): rgb -> 0..1. None nếu chưa có."""
    try:
        from smartcut import vision
        if not (vision.lib_ok() and vision.model_ready()):
            return None
        clip = vision.make_clip(log)
        if clip is None:
            return None
        import numpy as np
        good = clip.texts(["a beautiful cinematic well composed sharp shot", "a stunning dramatic photo with a clear subject"]).mean(axis=0)
        bad = clip.texts(["a blurry shaky badly framed ugly shot", "an empty boring frame with nothing in it"]).mean(axis=0)

        def judge(rgb):
            v = clip.images([rgb])[0]
            return float(1. / (1. + np.exp(-40. * (float(v @ good) - float(v @ bad)))))
        return judge
    except Exception:
        return None


def look_frame(ff, path, t, run=None):
    """Một khung màu (RGB) giữa cảnh, rộng 336, cho CLIP chấm."""
    import subprocess, numpy as np
    from PIL import Image
    import io
    try:
        r = (run or subprocess.run)([ff, "-v", "error", "-ss", "%.3f" % t, "-i", str(path), "-frames:v", "1", "-vf", "scale=336:-2", "-f", "image2pipe", "-c:v", "png", "-"],
                                    capture_output=True, stdin=subprocess.DEVNULL, timeout=30, **AF.NOWIN)
        return np.asarray(Image.open(io.BytesIO(r.stdout)).convert("RGB"))
    except Exception:
        return None


def inspect_clip(ff, S, c, frac, judge=None, decode=None):
    """Xem một cảnh: tâm chủ thể, độ rung, mức chuyển động, điểm đẹp. Ghi vào c (khóa bắt đầu bằng _ hoặc cx)."""
    import edit_autoframe as AF
    path = S.files[c["v"]]
    fr = (decode or AF.decode)(ff, path, c["start"], c["start"] + c["l"])
    fd = (S.faces[c["v"]] if getattr(S, "faces", None) and c["v"] < len(S.faces) else None)
    vi = (S.vinfo[c["v"]] if getattr(S, "vinfo", None) and c["v"] < len(S.vinfo) else None)
    try:
        fx = AF.faces_x(fd, vi, c["start"], c["start"] + c["l"])
    except Exception:
        fx = None
    c["cx"], c["_src"] = AF.subject_x(fr, frac, fx)
    c["_shake"] = AF.shake(fr)
    c["_mot"] = float(abs(fr[1:].astype("float32") - fr[:-1].astype("float32")).mean()) if len(fr) > 2 else 0.
    c["_luma"] = float(fr.mean()) / 255. if len(fr) else None
    if judge is not None:
        rgb = look_frame(ff, path, c["start"] + c["l"] / 2)
        c["_look"] = judge(rgb) if rgb is not None else None
    return c


def refine(S, ff, W, H, log=lambda t: None, cancel=lambda: False, judge=None, decode=None, src_wh=None, threads=2):
    """Sau khi SmartCut chọn cảnh: đổi cảnh lặp sát nhau (4), xem từng cảnh (tâm người, rung, đẹp) và đổi cảnh rung / xấu (7). Trả về báo cáo."""
    import edit_autoframe as AF
    from concurrent.futures import ThreadPoolExecutor
    split = cap_long(S)                                        # cảnh thêm cũng được xem (canh người, đo rung) như cảnh khác
    rep = dict(repeats=0, shaky=0, ugly=0, split=split, judged=judge is not None)
    skip = {}

    def frac_of(c):
        wh = (src_wh or {}).get(S.files[c["v"]])
        return min(1., (wh[1] / wh[0]) * (W / H)) if wh and wh[0] and wh[1] else min(1., W / H * 9 / 16)

    def swap(i):
        c = S.clips[i]
        sk = skip.setdefault(i, set())
        sk.add((c["v"], round(c["start"], 1)))
        try:
            return S.swap(i, sk, "best")
        except Exception:
            return None
    for _ in range(3):                                         # (4) không lặp cảnh sát nhau
        bad = repeats(S.clips)
        if not bad:
            break
        for i in bad:
            if swap(i):
                rep["repeats"] += 1
    if cancel():
        raise InterruptedError
    log("Xem kỹ %d cảnh: tìm người, đo rung lắc%s…" % (len(S.clips), ", chấm cảnh đẹp" if judge else ""))
    def safe(c):
        try:
            return inspect_clip(ff, S, c, frac_of(c), judge, decode)
        except Exception as e:                                 # một cảnh không xem được: giữ giữa khung, không dừng cả bản dựng
            c.setdefault("cx", .5)
            log("  (bỏ qua xem kỹ một cảnh: %s)" % str(e)[:120])
            return c
    with ThreadPoolExecutor(max(1, int(threads))) as ex:
        list(ex.map(safe, S.clips))
    looks = [c.get("_look") for c in S.clips if c.get("_look") is not None]
    low = sorted(looks)[max(0, len(looks) // 6 - 1)] if len(looks) >= 6 else -1
    for i, c in enumerate(list(S.clips)):                      # (7) cảnh rung / xấu nhất: thử cảnh khác, giữ cảnh tốt hơn
        if cancel():
            raise InterruptedError
        shaky = c.get("_shake", 0) >= AF.SHAKY_PX
        ugly = c.get("_look") is not None and c["_look"] <= low and c["_look"] < .45
        if not (shaky or ugly):
            continue
        old = dict(c)
        n = swap(i)
        if not n:
            continue
        safe(S.clips[i])
        new = S.clips[i]
        better = (new.get("_shake", 0) < old.get("_shake", 0) - .3) if shaky else ((new.get("_look") or 0) > (old.get("_look") or 0))
        if better and i not in repeats(S.clips):
            rep["shaky" if shaky else "ugly"] += 1
        else:
            S.clips[i] = old
    return rep


# ------------------------------------------------------------------ dựng
def fill_zoom(src_wh, W, H):
    """Hệ số phóng để hình lấp kín khung (không viền đen) — cùng công thức nút «Lấp đầy khung»."""
    if not src_wh or not src_wh[0] or not src_wh[1]:
        return 1.
    asp, fa = src_wh[0] / src_wh[1], W / H
    return max(asp / fa, fa / asp) if abs(asp - fa) > .01 else 1.


def motion_for(n, k, style, changed):
    """(push, punch) cho cảnh thứ n: phóng chậm vào / ra xen kẽ, giật zoom ở cảnh mới (đổi video hoặc theo nhịp)."""
    if style in ("off", "accent"):                       # không zoom / chỉ giật nhẹ ở câu nhấn mạnh (add_beats)
        return 0., 0.
    push = (.085 if n % 2 == 0 else -.07) if style != "soft" else (.05 if n % 2 == 0 else -.04)
    punch = 0.
    if n > 0 and style == "strong":
        punch = .14 if changed or n % 3 == 0 else .09
    elif n > 0 and style == "mid" and (changed or n % 2 == 1):
        punch = .11
    return push, punch


def speed_for(c, mots):
    """(8) Tốc độ cảnh: hành động mạnh + đẹp -> chậm lại 0,8×; cảnh gần như đứng yên -> nhanh lên 1,25× (giữ trong 0,8–1,25× cho nhìn tự nhiên); còn lại 1×."""
    if not mots or c.get("_mot") is None:
        return 1.
    hi = sorted(mots)[int(len(mots) * .8)] if len(mots) >= 5 else max(mots)
    lo = sorted(mots)[int(len(mots) * .2)] if len(mots) >= 5 else min(mots)
    if c["_mot"] >= hi and c["_mot"] > 3. and (c.get("_look") is None or c["_look"] >= .5):
        return .8
    if c["_mot"] <= lo and c["_mot"] < 1.5:
        return 1.25
    return 1.


def clean_source(allowed, a, src, want, mx, start, length):
    """Tự dựng kéo dài cảnh cho kín lời: phần hình lấy thêm vẫn phải qua bộ lọc cảnh (nền chữ, đồ họa, màn hình tĩnh).
    a, src: điểm vào và số giây hình định lấy; start, length: cảnh SmartCut đã chọn. Trả về (điểm vào, số giây hình)."""
    def ok(s, n):
        return s >= 0 and s + n <= mx + 1e-6 and allowed(s, s + n)
    if ok(a, src) or not allowed(start, start + length):
        return a, src
    src, step = min(src, want), .25                            # đang tua nhanh thì về 1×

    def near(lo, hi, n):
        xs = [lo + step * k for k in range(int((hi - lo) / step) + 1)] if hi >= lo else []
        return next((x for x in sorted(xs, key=lambda x: abs(x - a)) if ok(x, n)), None)
    if ok(a, src):
        return a, src
    s = near(max(0., start + length - src), start, src)        # dịch điểm vào, vẫn chứa cảnh đã chọn
    if s is not None:
        return s, src
    lo, hi = start, start + length                             # đoạn sạch dài nhất quanh cảnh đã chọn
    while ok(lo - step, hi - lo + step):
        lo -= step
    while ok(lo, hi - lo + step):
        hi += step
    have = min(src, hi - lo)
    if have >= .8 * want:                                      # thiếu chút: cho chậm lại
        return lo, have
    s = near(0., mx - src, src)                                # lấy chỗ sạch gần nhất đủ dài
    if s is not None:
        return s, src
    return (lo, have) if have >= .5 * want else (a, src)


MAX_SCENE = 4.0        # như story.SCENE_MAX: một cảnh trên màn hình, và đoạn hình lấy ra, không quá 4 giây


def _other_scene(S, idx):
    """Đổi S.clips[idx] sang cảnh KHÁC các cảnh đang có: ưu tiên cảnh khớp lời (S.swap), không có thì lấy đoạn sạch chưa dùng."""
    tpl = dict(S.clips[idx])
    l = float(tpl["l"])
    used = [(x["v"], x["start"], x["start"] + x["l"]) for j, x in enumerate(S.clips) if j != idx]

    def fresh(v, a, margin=.5):
        return all(v != w or a + l <= s - margin or a >= e + margin for w, s, e in used)
    try:
        if S.swap(idx, {(x["v"], round(x["start"], 1)) for x in S.clips}, "best") and fresh(S.clips[idx]["v"], S.clips[idx]["start"]):
            return True
    except Exception:
        pass
    spots = []
    for v, vid in enumerate(getattr(S, "vids", None) or []):
        allowed, dur = vid.get("allowed"), float(vid.get("dur") or 0.)
        if allowed:
            spots += [(v, k * .5) for k in range(int(max(0., dur - l) / .5) + 1) if k * .5 + l <= dur and allowed(k * .5, k * .5 + l)]
    if not spots:
        S.clips[idx] = tpl
        return False
    for margin in (5., .5):
        pick = [p for p in spots if fresh(p[0], p[1], margin)]
        if pick:
            v, a = min(pick, key=lambda p: (p[0] != tpl["v"], abs(p[1] - tpl["start"])))
            break
    else:                                                      # video quá ngắn: dùng lại chỗ xa cảnh đã lấy nhất
        v, a = max(spots, key=lambda p: min([abs(p[1] - s) for w, s, _ in used if w == p[0]] or [1e9]))
    S.clips[idx] = dict(tpl, v=v, start=a, end=a + l)
    return True


def cap_long(S, maxs=MAX_SCENE):
    """Không cảnh nào quá 4 giây: chỗ lời dài hơn (thiếu cảnh, quãng nghỉ) được chia ra, mỗi phần thêm là một cảnh khác.
    Gọi lại nhiều lần cũng không đổi gì thêm. Trả về số cảnh đã chèn."""
    S.clips.sort(key=lambda c: c["t"])
    if not S.clips:
        return 0
    total = float(getattr(S, "total", 0) or (S.clips[-1]["t"] + S.clips[-1]["l"]))
    added, i = 0, 0
    while i < len(S.clips):
        c = S.clips[i]
        t0 = float(c["t"]) if i else 0.
        t1 = float(S.clips[i + 1]["t"]) if i + 1 < len(S.clips) else max(total, float(c["t"]) + float(c["l"]))
        parts = int(math.ceil((t1 - t0 - .05) / maxs))
        if parts < 2:
            i += 1
            continue
        each = (t1 - t0) / parts
        c["t"], c["l"] = t0, min(float(c["l"]), each)
        c["end"] = c["start"] + c["l"]
        for j in range(1, parts):
            S.clips.insert(i + j, dict(c, t=t0 + j * each, l=each, end=c["start"] + each, cameo=False))
            if _other_scene(S, i + j):
                added += 1
            else:                                              # không tìm được chỗ sạch nào: giữ như cũ
                del S.clips[i + j]
        i += parts
    return added


def lay_clips(S, probe, W, H, motion="off", opts=None):
    """Cảnh SmartCut (vị trí t, độ dài l trong giọng) -> clip hàng Video NỐI LIỀN đúng khớp giọng (cảnh sau bắt đầu đúng lúc lời của nó bắt đầu).
    Thêm: canh theo người khi cắt (1), chớp chuyển cảnh (2), nền mờ (5), tăng giảm tốc / lia ngang (8)."""
    opts = dict(opts or {})
    fit = opts.get("fit", "fill")
    cap_long(S)
    cl = sorted(S.clips, key=lambda c: c["t"])
    if not cl:
        raise ValueError("SmartCut chưa chọn được cảnh nào.")
    info, out = {}, []
    total = float(S.total or (cl[-1]["t"] + cl[-1]["l"]))
    prev_v = None
    last_tr, n_tr = -9, 0
    mots = [c["_mot"] for c in cl if c.get("_mot") is not None]
    sent_starts = sorted({round(float(s["t0"]), 2) for s in (getattr(S, "sents", None) or []) if s.get("t0") is not None})
    for n, c in enumerate(cl):
        path = S.files[c["v"]]
        if path not in info:
            info[path] = probe(path)
        mx = float(info[path].get("dur") or 3600.)
        t0 = float(c["t"]) if n else 0.
        t1 = float(cl[n + 1]["t"]) if n + 1 < len(cl) else max(total, float(c["t"]) + float(c["l"]))
        want = max(.1, t1 - t0)                                 # giây trên timeline
        sp = speed_for(c, mots) if opts.get("speed", "on") == "on" and n > 0 else 1.
        a = max(0., float(c["start"]))
        if sp > 1. and (a + want * sp > mx or want * sp > MAX_SCENE + .01):   # không đủ hình / quá 4 giây hình: giữ 1×
            sp = 1.
        src = want * sp
        if a + src > mx:                                       # cảnh sát cuối video: lùi điểm vào để đủ dài (giữ hàng Video liền, khớp giọng)
            a = max(0., mx - src)
        vids = getattr(S, "vids", None) or []
        allowed = vids[c["v"]].get("allowed") if c["v"] < len(vids) else None
        if allowed:                                            # phần kéo thêm không được lấn sang cảnh bị loại
            a, src = clean_source(allowed, a, src, want, mx, float(c["start"]), float(c["l"]))
            sp = round(src / want, 3)
        b = min(mx, a + src)
        rec = dict(path=path, **{"in": round(a, 3), "out": round(b, 3)}, max=mx, audio=bool(info[path].get("audio")))
        if abs(sp - 1.) > .01:
            rec["speed"] = sp
        wh = info[path].get("size")
        z = fill_zoom(wh, W, H)
        cx = float(c.get("cx", .5))
        if z > 1.001 and fit == "blur":
            rec["bg"] = "blur"                                 # nguyên hình trên nền mờ (5)
        elif z > 1.001:
            rec["zoom"] = round(z, 4)
            wide = wh and wh[0] / wh[1] > W / H                # hình rộng hơn khung: cắt hai bên -> giữ người ở giữa (1)
            if wide:
                lim = (z - 1) / 2
                ox = max(-lim, min(lim, -(cx - .5) * z, 1.), -1.)
                if abs(ox) >= .0005:
                    rec["ox"] = round(ox, 4)
        push, punch = motion_for(n, c.get("k", n), motion, prev_v is not None and c["v"] != prev_v)
        if motion != "off" and not rec.get("bg"):
            fx = .5 + rec.get("ox", 0.) + (cx - .5) * (z if rec.get("zoom") else 1.)
            if abs(fx - .5) > .03 and z <= 1.001:
                rec["fx"] = round(max(0., min(1., fx)), 3)      # phóng về phía chủ thể (8)
            if motion in ("mid", "strong") and opts.get("pan", "on") == "on" and n % 4 == 2 and want >= 2.:
                rec["pan"] = .7 if (n // 4) % 2 == 0 else -.7  # lia ngang (8): khung phóng sẵn 12 % rồi trượt
                rec["zb"] = .12
                push = 0.
        if abs(push) > .001:
            rec["push"] = round(push, 3)
        if abs(punch) > .001:
            rec["punch"] = round(punch, 3)
        if opts.get("trans", "on") == "on" and n > 0:          # chớp ở chỗ bắt đầu câu mới (2), không có tiếng; tối đa 1 chỗ mỗi 3 cảnh
            new_sent = any(abs(t0 - s0) < .25 for s0 in sent_starts)
            gap_ok = n - last_tr >= 3
            if new_sent and gap_ok:
                changed = prev_v is not None and c["v"] != prev_v
                rec["tr"] = "flash" if changed or n_tr % 2 == 0 else "black"
                if rec["tr"] == "black":
                    rec.pop("punch", None)
                last_tr, n_tr = n, n_tr + 1
        if opts.get("color", "on") == "on":                    # màu đồng bộ: cùng một «look» cho mọi cảnh + cân sáng từng cảnh về cùng mức
            rec["flt"] = opts.get("look", "Điện ảnh")
            lum = c.get("_luma")
            if lum is not None:
                br = max(-35., min(35., (.46 - lum) / .30 * 100 * .55))
                if abs(br) >= 3:
                    rec["br"] = round(br)
            rec["sa"] = 10
            rec["fxvig"] = 18
        rec["auto"] = True                                     # đánh dấu clip do Tự dựng đặt (không ảnh hưởng xuất)
        out.append(rec)
        prev_v = c["v"]
    return out


def add_beats(clips, cues, gentle=False):
    """(8) Giật zoom đúng lúc đọc tới dòng chữ nhấn mạnh (có số / dấu chấm than).
    gentle (zoom «Chỉ ở câu nhấn mạnh»): nhẹ hơn, mỗi cảnh tối đa một lần, cách nhau ít nhất ACCENT_GAP giây."""
    starts, t = [], 0.
    last = -1e9
    for c in clips:
        starts.append(t)
        t += core.amount(c)
    for cue in cues:
        if not EMPH.search(cue["text"]):
            continue
        for c, s0 in zip(clips, starts):
            if s0 + .35 <= cue["start"] < s0 + core.amount(c) - .2 and not c.get("bg"):
                if gentle and (c.get("beats") or cue["start"] - last < ACCENT_GAP):
                    break
                c.setdefault("beats", []).append([round(cue["start"] - s0, 3), ACCENT_KICK if gentle else .12])
                last = cue["start"]
                break
    return clips


def words_of(S):
    w = [x for x in (S.words or []) if str(x.get("w", "")).strip()]
    if w:
        return sorted(w, key=lambda x: x["s"])
    from smartcut import story
    return sorted(story.words_from_sents(S.sents), key=lambda x: x["s"])


def caption_chunks(words, max_words=4, max_len=1.9, total=None):
    """Mốc từng từ -> dòng phụ đề ngắn kiểu Shorts (2–4 từ, ngắt ở dấu câu / chỗ ngừng), nối liền nhau để chữ không nhấp nháy.
    Mỗi dòng giữ mốc bắt đầu từng từ (kara) để tô sáng chữ đang đọc (3)."""
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        text = str(w["w"]).strip()
        span = float(w["e"]) - float(cur[0]["s"])
        pause = nxt is not None and float(nxt["s"]) - float(w["e"]) > .35
        hard = nxt is None or END_PUNCT.search(text) or pause
        soft = len(cur) >= max_words or span >= max_len
        if soft and not hard and END_PUNCT.search(str(nxt["w"]).strip()) and len(cur) <= max_words and float(nxt["e"]) - float(cur[0]["s"]) < max_len + .8:
            continue                                       # từ sau kết thúc cụm (có dấu câu): gộp vào dòng này, không để một từ đứng lẻ
        if hard or soft:
            out.append(dict(words=[(str(x["w"]).strip(), float(x["s"])) for x in cur if str(x["w"]).strip()], start=float(cur[0]["s"]), end=float(w["e"])))
            cur = []
    for a, b in zip(out, out[1:]):                         # kéo dài tới câu sau nếu cách nhau ít (chữ không chớp tắt giữa hai dòng)
        if b["start"] - a["end"] < .45:
            a["end"] = b["start"]
        else:
            a["end"] = min(b["start"], a["end"] + .25)
    if out:
        out[-1]["end"] = min(float(total), out[-1]["end"] + .4) if total else out[-1]["end"] + .4
    clean = []
    for c in out:
        ws = [(re.sub(r"\s+", "", w), s) for w, s in c["words"]]
        ws = [(w, s) for w, s in ws if w]
        if not ws:
            continue
        ws[-1] = (ws[-1][0].rstrip(",;:"), ws[-1][1])
        ws = [(w, s) for w, s in ws if w]
        t = " ".join(w for w, _ in ws)
        if t and c["end"] - c["start"] >= .12:
            clean.append(dict(text=t, start=round(c["start"], 3), end=round(c["end"], 3), kara=[round(max(0., s - c["start"]), 3) for _, s in ws]))
    return clean


def caption_style(W, H):
    """Cỡ chữ (theo chiều cao khung), độ rộng ngắt dòng (theo chiều ngang), vị trí: khung dọc chữ nằm trên vùng nút của TikTok / Shorts."""
    if H > W * 1.2:
        return dict(size=.05, wrap_width=.86, y=.70, words=3)
    if abs(H - W) <= W * .2:
        return dict(size=.06, wrap_width=.86, y=.80, words=4)
    return dict(size=.07, wrap_width=.80, y=.84, words=4)


def caption_layers(cues, W, H, karaoke=True):
    st = caption_style(W, H)
    out = []
    for c in cues:
        emph = bool(EMPH.search(c["text"]))
        o = dict(kind="text", text=c["text"], start=c["start"], end=c["end"], x=core.SUB_X, y=st["y"], font=CAPTION_FONT, font_file="@" + CAPTION_FONT,
                 look=core.LOOKS[0], size=st["size"], wrap_width=st["wrap_width"], outline_1080=5, sub=True, auto=True,
                 anim_in="Bật nảy", anim_dur_in=.22)
        if karaoke and c.get("kara"):
            o["kara"] = list(c["kara"])
            o["hl"] = "#ff5a3c" if emph else "#ffd752"               # chữ đang đọc: vàng; dòng nhấn mạnh (số / !): đỏ cam
        elif emph:
            o["look"] = "Vàng nổi"
        out.append(o)
    return out


def speech_spans(words, join=.6):
    spans = []
    for w in words:
        s, e = float(w["s"]), float(w["e"])
        if spans and s - spans[-1][1] <= join:
            spans[-1][1] = max(spans[-1][1], e)
        else:
            spans.append([s, e])
    return spans


def duck_bgm(layers, spans, low, high, fade=.3, min_gap=1.0):
    """(6) Nhạc nền nhỏ khi đang đọc, to lên ở khoảng lặng dài (đầu / giữa / cuối): tách các thanh nhạc nền theo khoảng lời, mờ dần ở chỗ nối."""
    quiet = []                                               # các khoảng không có lời >= min_gap
    edges = [0.] + [x for s in spans for x in s] + [1e9]
    for a, b in zip(edges[0::2], edges[1::2]):
        if b - a >= min_gap:
            quiet.append((a, b))
    out = []
    for lay in layers:
        st, en = float(lay["start"]), float(lay["end"])
        cuts = sorted({st, en} | {x for q in quiet for x in q if st < x < en})
        for a, b in zip(cuts, cuts[1:]):
            if b - a < .05:
                continue
            mid = (a + b) / 2
            loud = any(qa <= mid < qb for qa, qb in quiet)
            o = dict(lay)
            o["start"], o["end"] = round(a, 3), round(b, 3)
            o["in"] = round(float(lay.get("in", 0) or 0) + (a - st), 3)
            o["gain"] = round(high if loud else low, 3)
            if a > st + 1e-6:
                o["fade_in"] = round(min(fade, (b - a) / 3), 3)
            if b < en - 1e-6:
                o["fade_out"] = round(min(fade, (b - a) / 3), 3)
            out.append(o)
    return out


def build(S, size_key, probe, voices, opts=None, bgm_path=None, bgm_dur=None):
    """Bản dựng mới (dict giống Edit.p, chỉ các khóa cần thay) + báo cáo."""
    opts = dict(opts or {})
    W, H = core.SIZES[size_key]
    clips = lay_clips(S, probe, W, H, opts.get("motion", "off"), opts)
    total = sum(core.amount(c) for c in clips)
    audio = [copy.deepcopy(a) for a in voices]
    for a in audio:
        a.setdefault("role", "voice")
    ws = words_of(S)
    if bgm_path and bgm_dur:
        vol = opts.get("bgm_vol", .1)
        lay = TLm.bgm_layers(bgm_path, bgm_dur, total, vol)
        if opts.get("duck", True):
            lay = duck_bgm(lay, speech_spans(ws), vol, min(.4, vol * 2.4))
        audio += lay
    layers = []
    cues = []
    if opts.get("subs", True):
        cues = caption_chunks(ws, caption_style(W, H)["words"], total=total)
        layers = caption_layers(cues, W, H, opts.get("karaoke", True))
        if opts.get("motion", "off") != "off":
            add_beats(clips, cues, gentle=opts.get("motion") == "accent")
    rep = dict(clips=len(clips), videos=len({c["path"] for c in clips}), total=total, captions=len(cues), bgm=bool(bgm_path),
               missing=int(getattr(S, "info", {}).get("missing") or 0),
               slow=sum(1 for c in clips if c.get("speed", 1) < 1), fast=sum(1 for c in clips if c.get("speed", 1) > 1),
               trans=sum(1 for c in clips if c.get("tr")), pans=sum(1 for c in clips if c.get("pan")),
               framed=sum(1 for c in clips if c.get("ox")), blurbg=sum(1 for c in clips if c.get("bg")), graded=sum(1 for c in clips if c.get("flt")))
    rep.update(getattr(S, "refine_rep", {}) or {})
    rep["faces"] = sum(1 for c in getattr(S, "clips", []) if c.get("cameo"))           # cảnh rõ mặt nhân vật chính đã chen
    rep["face_note"] = "" if rep["faces"] else str(getattr(S, "face_note", "") or "")[:200]
    return dict(size=size_key, clips=clips, audio=audio, layers=layers, source_gain=0.), rep
