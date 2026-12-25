"""Tự cắt khoảng lặng và tiếng «ờ, à, ừm» trên hàng Video (như CapCut «Remove pauses / filler words»).
Phần tính toán ở đây không đụng giao diện: dò khoảng lặng theo độ lớn từng 10 ms, tìm từ đệm theo mốc từng chữ, rồi cắt clip."""
import os
import tempfile
import unicodedata
from pathlib import Path

import edit_autosub
import edit_render as core

HOP = edit_autosub.HOP
ALWAYS = {"ừm", "ưm", "ờm", "um", "uhm", "uh", "erm", "hmm", "hm", "ờ", "ừhm", "hừm", "ậm"}     # tieng dem: cat du dung o dau
ALONE = {"à", "ừ", "ơ", "a", "ớ"}                                                                 # co the la chu that: chi cat khi dung rieng giua hai quang nghi
MIN_PIECE = .05


def quiet_spans(env, hop=HOP, min_len=.6, pad=.12):
    """env: do lon tung o `hop` giay. Tra ve [(dau, cuoi)] (giay) cac quang lang dai hon min_len, da chua lai `pad` giay moi ben.
    None = doan nay gan nhu khong co tieng (khong biet dau la lang)."""
    if not env:
        return None
    srt = sorted(env)
    floor = srt[int((len(srt) - 1) * .1)]
    peak = srt[int((len(srt) - 1) * .95)]
    if peak < 150:
        return None
    th = min(max(floor * 1.8, floor + (peak - floor) * .08, 60.), peak * .3)
    loud = [v > th for v in env]
    burst = max(1, int(round(.06 / hop)))                    # tieng tach ngan hon 60 ms (bam chuot, cham mic) khong pha quang lang
    i, n = 0, len(loud)
    while i < n:
        if loud[i]:
            j = i
            while j < n and loud[j]:
                j += 1
            if j - i < burst:
                loud[i:j] = [False] * (j - i)
            i = j
        else:
            i += 1
    out, i = [], 0
    total = n * hop
    while i < n:
        if not loud[i]:
            j = i
            while j < n and not loud[j]:
                j += 1
            a, b = i * hop, j * hop
            if b - a >= min_len:
                a = a + pad if i > 0 else 0.
                b = b - pad if j < n else total
                if b - a >= MIN_PIECE:
                    out.append((round(a, 3), round(b, 3)))
            i = j
        else:
            i += 1
    return out


def clean_word(w):
    return "".join(c for c in unicodedata.normalize("NFC", str(w)).lower() if c.isalpha())


def filler_spans(words):
    """words: [dict(w=, s=, e=)] (moc tung tu cua may nghe). Tra ve [(dau, cuoi)] cac tieng dem nen cat."""
    out = []
    for k, w in enumerate(words):
        t = clean_word(w.get("w", ""))
        if t not in ALWAYS and t not in ALONE:
            continue
        s, e = float(w["s"]), float(w["e"])
        before = s - float(words[k - 1]["e"]) if k else 1.
        after = float(words[k + 1]["s"]) - e if k + 1 < len(words) else 1.
        if t in ALONE and (before < .2 or after < .2):
            continue
        if e - s >= MIN_PIECE:
            out.append((round(max(0., s - min(.03, max(0., before))), 3), round(e + min(.03, max(0., after)), 3)))
    return out


def merge(spans, gap=.06):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1] + gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def analyse(ff, clip, min_len, pad, transcribe=None, cancel=lambda: False):
    """Mot clip hang Video -> (cac quang nen bo, tinh bang giay TREN TIMELINE ke tu dau clip; so tu dem tim thay) hoac (None, 0) neu clip khong co tieng.
    transcribe(wav) -> dict(words=[...]) khi can cat tu dem."""
    if clip.get("gap") or not clip.get("audio"):
        return None, 0
    with tempfile.TemporaryDirectory(prefix="autostudio-cut-") as d:
        wav = Path(d) / "clip.wav"
        edit_autosub._part(ff, clip, wav)
        if cancel():
            raise RuntimeError("Đã dừng")
        quiet = quiet_spans(edit_autosub.envelope(wav), HOP, min_len, pad)
        if quiet is None:
            return None, 0
        fillers = []
        if transcribe is not None:
            fillers = filler_spans((transcribe(os.fspath(wav)) or {}).get("words") or [])
    speed = core.clip_speed(clip)
    length = core.amount(clip)
    spans = [(max(0., a / speed), min(length, b / speed)) for a, b in merge(quiet + fillers)]
    return [(a, b) for a, b in spans if b - a >= MIN_PIECE], len(fillers)


def apply(clips, found, fps=30):
    """found: {chi so clip: [(a, b) giay tinh tu dau clip]}. Tra ve (hang Video moi, [(dau, cuoi) da bo tren timeline cu], so cho da cat).
    Clip bi bo tron (lang tu dau toi cuoi) duoc giu nguyen de khong mat canh."""
    clips = list(clips)
    starts, at = [], 0.
    for c in clips:
        starts.append(at)
        at += core.amount(c)
    removed, count = [], 0
    edge = max(MIN_PIECE, 1.5 / max(1., float(fps)))
    for i in sorted(found, reverse=True):
        start = starts[i]
        for a, b in sorted(found[i], reverse=True):
            end = start + core.amount(clips[i])                  # phan ben trai con lai cua clip goc
            t0, t1 = start + a, min(start + b, end)
            head, tail = t0 - start < edge, end - t1 < edge
            if head and tail:
                continue
            try:
                before = core.amount(clips[i])
                if head:
                    clips = core.cut_clip(clips, i, t1, "head", fps)[0]
                    gone = before - core.amount(clips[i])
                    removed.append((start, start + gone))
                elif tail:
                    clips = core.cut_clip(clips, i, t0, "tail", fps)[0]
                    removed.append((start + core.amount(clips[i]), start + before))
                else:
                    clips = core.cut_clip(clips, i, t1, "split", fps)[0]
                    left = core.amount(clips[i])
                    clips = core.cut_clip(clips, i, t0, "tail", fps)[0]
                    removed.append((start + core.amount(clips[i]), start + left))
                count += 1
            except ValueError:
                continue
    return clips, sorted(removed), count
