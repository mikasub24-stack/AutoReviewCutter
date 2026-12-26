# -*- coding: utf-8 -*-
"""Phu de tu dong cho cac canh SmartCut: noi tieng cua cac canh da chon theo dung thu tu tren dong thoi gian -> nghe -> cac dong chu cho Edit.
Cac ham thuan (khong dung Tk, khong tu goi mo hinh): `transcribe` duoc truyen vao nen kiem thu duoc ma khong can Whisper."""
import math
import os
import re
import tempfile
import wave
from pathlib import Path

import edit_render as R

RATE = 16000


def _part(ff, clip, dest):
    dur = R.amount(clip)
    if clip.get("audio"):
        args = ["-y", "-v", "error", "-ss", "%.4f" % clip.get("in", 0), "-t", "%.4f" % dur, "-i", os.fspath(clip["path"]), "-vn", "-sn",
                "-af", "aresample=%d,apad=whole_dur=%.4f" % (RATE, dur), "-ac", "1", "-ar", str(RATE), "-t", "%.4f" % dur, "-c:a", "pcm_s16le", os.fspath(dest)]
    else:
        args = ["-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=%d:cl=mono" % RATE, "-t", "%.4f" % dur, "-c:a", "pcm_s16le", os.fspath(dest)]
    p = R.shell(ff, args, timeout=max(60, int(dur) + 30))
    if p.returncode:
        raise RuntimeError("Không tách được tiếng của cảnh %s: %s" % (Path(clip["path"]).name, p.stderr.decode("utf-8", "replace").strip()[-300:]))


def timeline_audio(ff, clips, dest, cancel=lambda: False):
    """clips (dang Edit: path/in/out/audio) -> mot file wav 16 kHz mono noi cac canh lien tiep. Canh khong co tieng hoac ngan hon thi chen im lang cho du do dai,
    nen moc thoi gian trong file KHOP moc tren dong thoi gian Edit. Tra ve tong so giay."""
    total = 0.
    with tempfile.TemporaryDirectory(prefix="autostudio-part-") as d, wave.open(os.fspath(dest), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        for i, c in enumerate(clips):
            if cancel():
                raise RuntimeError("Đã dừng")
            part = Path(d) / ("p%04d.wav" % i)
            _part(ff, c, part)
            with wave.open(str(part), "rb") as w:
                want = int(round(R.amount(c) * RATE))
                left = want                                           # doc tung phut mot: video dai 4-5 gio khong nap ca file vao RAM
                while left > 0:
                    data = w.readframes(min(left, RATE * 60))
                    if not data:
                        break
                    out.writeframes(data)
                    left -= len(data) // 2
                while left > 0:                                       # thieu mau: bu im lang de khong lech cac canh sau
                    n = min(left, RATE * 60)
                    out.writeframes(b"\0\0" * n)
                    left -= n
                total += want / RATE
            part.unlink()
    return total


def split_text(text, a, b, max_chars=42, max_sec=6.0):
    """Mot doan nghe duoc (a, b, text) -> cac dong ngan: moi dong <= max_chars ky tu va <= max_sec giay, thoi gian chia theo so ky tu."""
    text = re.sub(r"\s+", " ", str(text)).strip()
    if not text:
        return []
    n = max(1, math.ceil(len(text) / max_chars), math.ceil(max(0., b - a) / max_sec))
    words, chunks, cur, size = text.split(), [], [], 0
    target = len(text) / n
    for w in words:
        if cur and size + len(w) + 1 > target * 1.15 and len(chunks) < n - 1:
            chunks.append(" ".join(cur))
            cur, size = [], 0
        cur.append(w)
        size += len(w) + 1
    chunks.append(" ".join(cur))
    total_chars = sum(len(c) for c in chunks) or 1
    out, t = [], a
    for c in chunks:
        e = t + (b - a) * len(c) / total_chars
        out.append(dict(text=c, start=t, end=e))
        t = e
    return out


def cues_from_segments(segs, total, max_chars=42, max_sec=6.0, min_len=.35):
    """[(t0, t1, text)] -> [{text, start, end}] nam trong [0, total], khong chong nhau, bo dong rong. Dong qua ngan duoc keo dai neu con cho trong."""
    out = []
    for a, b, text in sorted(segs, key=lambda s: s[0]):
        a, b = max(0., float(a)), min(float(total), float(b))
        if b <= a:
            continue
        out.extend(split_text(text, a, b, max_chars, max_sec))
    for i, c in enumerate(out):
        nxt = out[i + 1]["start"] if i + 1 < len(out) else float(total)
        if c["end"] - c["start"] < min_len:
            c["end"] = min(nxt, c["start"] + min_len, float(total))
        c["end"] = min(c["end"], nxt)                               # khong de dong sau bi de len
    return [dict(text=c["text"], start=round(c["start"], 3), end=round(c["end"], 3)) for c in out if c["end"] - c["start"] >= .05]


HOP = 0.01                                      # 10 ms moi o song am


def envelope(wav_path, hop=HOP):
    """Do lon (RMS) tung o 10 ms cua wav 16 kHz mono 16-bit. Doc tung phut (video dai khong nap ca file)."""
    import array
    out = []
    with wave.open(os.fspath(wav_path), "rb") as w:
        rate, n = w.getframerate(), max(1, int(round(w.getframerate() * hop)))
        if w.getsampwidth() != 2 or w.getnchannels() != 1:
            return out
        while True:
            data = w.readframes(rate * 60)
            if not data:
                break
            a = array.array("h")
            a.frombytes(data[:len(data) // 2 * 2])
            for i in range(0, len(a), n):
                blk = a[i:i + n]
                out.append(math.sqrt(sum(x * x for x in blk) / len(blk)) if blk else 0.)
    return out


def snap_cues(cues, env, hop=HOP, reach=.35, total=None):
    """Can sat moc vao / ra cua tung dong theo song am: dau dong lui / tien toi cho tieng bat dau to len (trong +-reach giay),
    cuoi dong toi cho tieng tat han. Khong lam dong chong nhau, khong ngan hon 0,3 s. Khong co song am -> giu nguyen."""
    if not env or not cues:
        return [dict(c) for c in cues]
    srt = sorted(env)
    floor = srt[int(len(srt) * .2)] if srt else 0.
    peak = srt[int(len(srt) * .98)] if srt else 0.
    if peak <= 0:
        return [dict(c) for c in cues]
    th = floor + (peak - floor) * .12                 # nguong "co tieng": cao hon nen 12% khoang dong
    loud = [v > th for v in env]
    n = len(loud)
    k = max(1, int(round(reach / hop)))

    def onset(t):
        i = int(round(t / hop))
        best = None
        for j in range(max(1, i - k), min(n, i + k + 1)):
            if loud[j] and not loud[j - 1] and (best is None or abs(j - i) < abs(best - i)):
                best = j
        if best is None and 0 <= i < n and loud[i]:   # dang giua tieng: lui ve cho bat dau
            j = i
            while j > max(0, i - k) and loud[j - 1]:
                j -= 1
            best = j if j > i - k else None
        return None if best is None else best * hop

    def offset(t):
        i = int(round(t / hop))
        best = None
        for j in range(max(1, i - k), min(n, i + k + 1)):
            if loud[j - 1] and not loud[j] and (best is None or abs(j - i) < abs(best - i)):
                best = j
        return None if best is None else best * hop + .05     # de mot chut duoi tieng tat

    out = []
    for c in cues:
        a, b = float(c["start"]), float(c["end"])
        na, nb = onset(a), offset(b)
        if na is not None and na < b - .3 and abs(na - a) >= .04:       # lech duoi 40 ms: giu nguyen (nhieu cua song am, khong phai cho bat dau that)
            a = na
        if nb is not None and nb > a + .3 and abs(nb - b) >= .04:
            b = nb
        out.append(dict(c, start=a, end=b))
    top = float(total) if total else None
    for i, c in enumerate(out):
        if i:
            c["start"] = max(c["start"], out[i - 1]["end"])
        if top is not None:
            c["end"] = min(c["end"], top)
        if c["end"] - c["start"] < .3:
            c["end"] = c["start"] + .3 if top is None else min(top, c["start"] + .3)
        c["start"], c["end"] = round(c["start"], 3), round(c["end"], 3)
    return [c for c in out if c["end"] - c["start"] >= .05]


def stack_y(existing, cues, y, size, gap=2.4, lo=.08):
    """Phu de moi trung thoi gian voi phu de cu: dat len RANH TREN (y nho hon) thay vi de / xoa phu de cu. Tra ve y cho lop moi."""
    if not cues:
        return y
    a, b = min(c["start"] for c in cues), max(c["end"] for c in cues)
    over = [o for o in existing if o.get("kind") == "text" and float(o.get("start", 0)) < b and float(o.get("end", 0)) > a]
    if not over:
        return y
    top = min(float(o.get("y", y)) - float(o.get("size", size)) * gap for o in over)
    return round(max(lo, min(y, top)), 4)


def auto_cues(ff, clips, transcribe, cancel=lambda: False, snap=True):
    """Nghe tieng cac canh (da noi lien tiep) -> (cac dong chu, tong giay). `transcribe(duong_dan_wav)` tra ve dict co 'segs' = [(t0, t1, text)].
    snap: can sat moc vao / ra theo song am cua chinh file da nghe."""
    with tempfile.TemporaryDirectory(prefix="autostudio-sub-") as d:
        wav = Path(d) / "timeline.wav"
        total = timeline_audio(ff, clips, wav, cancel)
        res = transcribe(os.fspath(wav)) or {}
        cues = cues_from_segments(res.get("segs") or [], total)
        if snap and cues:
            try:
                cues = snap_cues(cues, envelope(wav), total=total)
            except Exception:
                pass
    return cues, total


def story_cues(sents, total=None):
    """Che do theo loi review: cac cau da nghe (co moc t0/t1 trong giong review, bat dau tu 0 cung dong thoi gian Edit) -> dong chu, chia ngan neu qua dai."""
    segs = [(s["t0"], s["t1"], s["text"]) for s in sents if str(s.get("text", "")).strip()]
    top = total if total else (max((b for _, b, _ in segs), default=0.) + .01)
    return cues_from_segments(segs, top)


def layer_cues(ff, layer, transcribe, cancel=lambda: False, snap=True):
    """Mot lop audio trong Edit (path, start, speed, raw) -> dong chu dat dung vi tri tren dong thoi gian (da tinh toc do va diem bat dau cua lop)."""
    clip = dict(path=layer["path"], audio=True, max=float(layer["raw"]), **{"in": 0., "out": float(layer["raw"])})
    cues, _ = auto_cues(ff, [clip], transcribe, cancel, snap)
    sp = max(.01, float(layer.get("speed", 1.) or 1.))
    t0 = float(layer.get("start", 0.))
    return [dict(text=c["text"], start=round(t0 + c["start"] / sp, 3), end=round(t0 + c["end"] / sp, 3)) for c in cues]


MODEL_ORDER = ("medium", "small", "base", "tiny")


def gpu_model(asr):
    """May nghe duoc bang GPU (card NVIDIA + thu vien CUDA) -> large-v3 (chinh xac, GPU van nhanh); khong thi medium (CPU)."""
    try:
        return "large-v3" if asr.on_gpu() else "medium"
    except Exception:
        return "medium"


def pick_model(asr, want="medium"):
    """(ten mo hinh, da tai san chua): uu tien `want` neu da co; khong thi mo hinh nho hon da tai; khong co gi thi `want` (se tai luc nghe, can internet)."""
    order = [want] + [m for m in MODEL_ORDER if m != want]
    for m in order:
        if asr.model_ready(m):
            return m, True
    return want, False


# ngon ngu nguoi noi cho hop "Phu de tu dong": '' = de Whisper tu nhan dien
LANGS = (("", "Tự nhận diện"), ("vi", "Tiếng Việt"), ("en", "Tiếng Anh"), ("zh", "Tiếng Trung"), ("ja", "Tiếng Nhật"), ("ko", "Tiếng Hàn"),
         ("th", "Tiếng Thái"), ("id", "Tiếng Indonesia"), ("ms", "Tiếng Mã Lai"), ("km", "Tiếng Khmer"), ("lo", "Tiếng Lào"), ("fr", "Tiếng Pháp"),
         ("de", "Tiếng Đức"), ("es", "Tiếng Tây Ban Nha"), ("pt", "Tiếng Bồ Đào Nha"), ("it", "Tiếng Ý"), ("ru", "Tiếng Nga"), ("hi", "Tiếng Hindi"),
         ("ar", "Tiếng Ả Rập"))


def lang_label(code):
    """'vi' -> 'Tiếng Việt'; ma la (Whisper nhan ra tieng khac) thi giu nguyen ma."""
    return dict(LANGS).get(code or "", code)


def lang_code(label):
    return next((c for c, n in LANGS if n == label), "")


def make_transcriber(asr, model, progress=lambda f: None, cancel=lambda: False, lang=None, heard=None):
    """Ham nghe cho auto_cues: wav -> dict(segs=[(t0, t1, text)]). Loi nghe duoc nem len de giao dien bao ro.
    lang '' / None = tu nhan dien; `heard` (list) nhan ma ngon ngu da nghe ra de bao cho nguoi dung."""
    def run(wav):
        res = asr.transcribe(wav, model=model, lang=lang or None, words=False, progress=progress, cancel=cancel)
        if heard is not None and res and res.get("lang"):
            heard.append(res["lang"])
        return res
    return run
