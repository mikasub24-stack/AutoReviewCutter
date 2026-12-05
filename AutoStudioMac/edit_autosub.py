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


def auto_cues(ff, clips, transcribe, cancel=lambda: False):
    """Nghe tieng cac canh (da noi lien tiep) -> (cac dong chu, tong giay). `transcribe(duong_dan_wav)` tra ve dict co 'segs' = [(t0, t1, text)]."""
    with tempfile.TemporaryDirectory(prefix="autostudio-sub-") as d:
        wav = Path(d) / "timeline.wav"
        total = timeline_audio(ff, clips, wav, cancel)
        res = transcribe(os.fspath(wav)) or {}
    return cues_from_segments(res.get("segs") or [], total), total


def story_cues(sents, total=None):
    """Che do theo loi review: cac cau da nghe (co moc t0/t1 trong giong review, bat dau tu 0 cung dong thoi gian Edit) -> dong chu, chia ngan neu qua dai."""
    segs = [(s["t0"], s["t1"], s["text"]) for s in sents if str(s.get("text", "")).strip()]
    top = total if total else (max((b for _, b, _ in segs), default=0.) + .01)
    return cues_from_segments(segs, top)


def layer_cues(ff, layer, transcribe, cancel=lambda: False):
    """Mot lop audio trong Edit (path, start, speed, raw) -> dong chu dat dung vi tri tren dong thoi gian (da tinh toc do va diem bat dau cua lop)."""
    clip = dict(path=layer["path"], audio=True, max=float(layer["raw"]), **{"in": 0., "out": float(layer["raw"])})
    cues, _ = auto_cues(ff, [clip], transcribe, cancel)
    sp = max(.01, float(layer.get("speed", 1.) or 1.))
    t0 = float(layer.get("start", 0.))
    return [dict(text=c["text"], start=round(t0 + c["start"] / sp, 3), end=round(t0 + c["end"] / sp, 3)) for c in cues]


MODEL_ORDER = ("medium", "small", "base", "tiny")


def pick_model(asr, want="medium"):
    """(ten mo hinh, da tai san chua): uu tien `want` neu da co; khong thi mo hinh nho hon da tai; khong co gi thi `want` (se tai luc nghe, can internet)."""
    order = [want] + [m for m in MODEL_ORDER if m != want]
    for m in order:
        if asr.model_ready(m):
            return m, True
    return want, False


def make_transcriber(asr, model, progress=lambda f: None, cancel=lambda: False, lang=None):
    """Ham nghe cho auto_cues: wav -> dict(segs=[(t0, t1, text)]). Loi nghe duoc nem len de giao dien bao ro."""
    def run(wav):
        return asr.transcribe(wav, model=model, lang=lang, words=False, progress=progress, cancel=cancel)
    return run
