# -*- coding: utf-8 -*-
"""Doan NAM / NU cua tung dong SRT tu GIONG GOC trong video: lay tieng bang ffmpeg, do CAO DO giong (F0) o dung doan thoi gian cua dong, gan the cho Long tieng hai nguoi.

Cach do (chi dung numpy): khung 40 ms, buoc 10 ms, tu tuong quan chuan hoa trong 70-400 Hz; khung co tieng (du to + tu tuong quan cao) lay F0, trung vi cua dong quyet dinh:
  F0 < 160 Hz -> Nam, >= 160 Hz -> Nu; trong vung 140-185 Hz (giong nam cao / nu tram) hoac it khung co tieng (nhac nen, tieng on, dong qua ngan) -> danh dau 'khong chac' de nguoi dung duyet.
GIOI HAN (noi that): dua tren cao do nen sai o giong tre em, nu rat tram / nam rat cao, nguoi long tieng doi giong, nhac nen to, hai nguoi noi chong nhau."""
import os, re
import numpy as np

SR = 8000                                   # 8 kHz du de do F0 70-400 Hz, nhe RAM (2 gio ~ 115 MB)
FRAME, HOP = int(0.040 * SR), int(0.010 * SR)
FMIN, FMAX = 70.0, 400.0
SPLIT_HZ = 160.0                            # duoi = nam, tren = nu
UNSURE_LO, UNSURE_HI = 140.0, 185.0        # F0 trung vi trong vung nay -> khong chac
MIN_VOICED = 8                              # it nhat 8 khung co tieng (80 ms)
MIN_VOICED_FRAC = 0.12                      # ... va >= 12% so khung co nang luong
VOICED_R = 0.55                             # tu tuong quan chuan hoa toi thieu de coi la co tieng
VIDEO_EXT = (".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".ts", ".m4v", ".wmv", ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg")
NAM, NU = "nam", "nu"


def frame_f0(x, sr=SR):
    """x: float32 mono. -> (f0[hz, 0 neu khong co tieng], energy[rms moi khung]). Tu tuong quan FFT, chon dinh nho nhat gan cao nhat de tranh nham tran am (octave)."""
    if len(x) < FRAME:
        return np.zeros(0), np.zeros(0)
    n = 1 + (len(x) - FRAME) // HOP
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(n)[:, None]
    fr = x[idx].astype(np.float32)
    fr -= fr.mean(axis=1, keepdims=True)
    fr *= np.hanning(FRAME).astype(np.float32)[None, :]
    energy = np.sqrt((fr ** 2).mean(axis=1) + 1e-12)
    nfft = 1024
    spec = np.fft.rfft(fr, nfft, axis=1)
    ac = np.fft.irfft(spec * np.conj(spec), nfft, axis=1)[:, : int(sr / FMIN) + 2]
    r0 = np.maximum(ac[:, 0], 1e-9)
    ac = ac / r0[:, None]
    lmin, lmax = int(sr / FMAX), int(sr / FMIN)
    seg = ac[:, lmin: lmax + 1]
    best = seg.max(axis=1)
    thr = np.maximum(0.85 * best, VOICED_R * 0.9)[:, None]
    ok = seg >= thr
    ok[:, 1:-1] &= (seg[:, 1:-1] >= seg[:, :-2]) & (seg[:, 1:-1] >= seg[:, 2:])        # cuc dai cuc bo
    ok[:, 0] = False
    first = np.where(ok.any(axis=1), ok.argmax(axis=1), 0)
    lag = lmin + first
    l = np.clip(lag, 1, ac.shape[1] - 2)                                                  # noi suy parabol cho lag chinh xac hon
    rows = np.arange(n)
    y0, y1, y2 = ac[rows, l - 1], ac[rows, l], ac[rows, l + 1]
    den = (y0 - 2 * y1 + y2)
    ok_den = np.abs(den) > 1e-9
    shift = np.where(ok_den, 0.5 * (y0 - y2) / np.where(ok_den, den, 1.0), 0.0)
    f0 = sr / (l + np.clip(shift, -1, 1))
    voiced = (best >= VOICED_R) & ok.any(axis=1)
    return np.where(voiced, f0, 0.0), energy


def judge(f0s, nframes_active):
    """f0s: cac F0 (Hz) cua khung co tieng trong 1 dong. -> dict(gender, f0, conf, sure, voiced)."""
    v = len(f0s)
    if v < MIN_VOICED or (nframes_active and v / nframes_active < MIN_VOICED_FRAC):
        return dict(gender=None, f0=0.0, conf=0.0, sure=False, voiced=v)
    f0 = float(np.median(f0s))
    spread = float(np.percentile(f0s, 75) - np.percentile(f0s, 25)) / max(f0, 1.0)
    gender = NAM if f0 < SPLIT_HZ else NU
    d = abs(f0 - SPLIT_HZ) / SPLIT_HZ
    conf = float(min(1.0, d / 0.35)) * (0.8 if spread > 0.35 else 1.0) * (0.85 if v < 20 else 1.0)
    sure = not (UNSURE_LO <= f0 <= UNSURE_HI) and conf >= 0.5
    return dict(gender=gender, f0=f0, conf=round(conf, 2), sure=sure, voiced=v)


def estimate(cues, pcm, sr=SR):
    """cues: [{n,start,end,...}] (giay); pcm: float32 mono (-1..1) o `sr` Hz -> [{n, gender, f0, conf, sure, voiced}] cung thu tu cues."""
    x = np.asarray(pcm, dtype=np.float32)
    out = []
    for c in cues:
        a, b = int(max(0.0, c["start"]) * sr), int(max(0.0, c["end"]) * sr)
        f0, en = frame_f0(x[a:b], sr)
        if len(f0):
            act = en >= max(0.1 * float(en.max()), 1e-4)          # khung du to (loai khoang lang giua cac tu)
            r = judge(f0[act & (f0 > 0)], int(act.sum()))
        else:
            r = judge(np.zeros(0), 0)
        r["n"] = c.get("n")
        out.append(r)
    return out


def find_video(srt_path):
    """Video / audio cung ten voi SRT nam canh no (bo duoi ngon ngu nhu .vi, _vi, -vi, (vi), .en, .nam-nu). '' neu khong thay."""
    d = os.path.dirname(os.path.abspath(srt_path))
    stem = os.path.splitext(os.path.basename(srt_path))[0]
    cands, cur = [stem], stem
    for _ in range(3):
        nxt = re.sub(r"[\s._-]*[\(\[]?(vi|vie|vn|en|zh|cn|nam-nu|namnu|dich|sub|srt)[\)\]]?$", "", cur, flags=re.I).strip()
        if nxt == cur or not nxt:
            break
        cands.append(nxt)
        cur = nxt
    try:
        files = os.listdir(d)
    except OSError:
        return ""
    low = {f.lower(): f for f in files}
    for st in cands:
        for ext in VIDEO_EXT:
            f = low.get((st + ext).lower())
            if f:
                return os.path.join(d, f)
    return ""


def load_pcm(video, ffmpeg_path="", cancel=lambda: False):
    """Tieng cua video -> mang float32 mono 8 kHz (qua ffmpeg)."""
    import audio
    out = audio._run([ffmpeg_path or audio.ffmpeg(), "-v", "error", "-i", video, "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], cancel=cancel)
    if not out:
        raise RuntimeError("không lấy được tiếng từ tệp này (không có đường tiếng?)")
    return np.frombuffer(out, dtype="<i2").astype(np.float32) / 32768.0


def analyze(video, cues, ffmpeg_path="", cancel=lambda: False):
    return estimate(cues, load_pcm(video, ffmpeg_path, cancel))


def summary(res):
    return dict(nam=sum(1 for r in res if r["gender"] == NAM), nu=sum(1 for r in res if r["gender"] == NU),
                unsure=sum(1 for r in res if r["gender"] and not r["sure"]), none=sum(1 for r in res if not r["gender"]), total=len(res))


def tag_cues(cues, genders):
    """cues + {n: 'nam'|'nu'|None} -> cues moi co the [Nam] / [Nữ] o dau chu (dong da co the thi giu nguyen, dong khong co ket qua thi khong gan)."""
    import speakers
    out = []
    for c in cues:
        d = dict(c)
        g = genders.get(c.get("n"))
        if g in (NAM, NU) and not speakers.parse(c.get("text", ""))[0]:
            d["text"] = "[%s] %s" % (speakers.LABEL[g], str(c.get("text", "")).strip())
        out.append(d)
    return out


def tag_srt_file(srt_path, video, speed=1.0, ffmpeg_path="", cancel=lambda: False, log=lambda s: None):
    """Gan [Nam] / [Nu] vao tung dong cua file SRT theo giong goc cua `video`; ghi de SRT (giu moc gio) va ghi them <ten>.nam-nu.txt liet ke dong khong chac.
    `speed`: toc do da quy moc gio cua SRT (SRT = video goc / speed) -> do tren video GOC o thoi diem start*speed.
    -> dict(path, report, total, nam, nu, unsure, none) hoac None neu khong co dong nao."""
    from subvoice import srtio                    # cung bo doc/ghi SRT voi tab lay sub + dich: giu nguyen dong moc gio goc, so thu tu, CRLF
    cues = srtio.load_srt(srt_path)
    if not cues:
        return None
    k = float(speed) if speed and float(speed) > 0 else 1.0
    probe = [dict(c, start=c["start"] * k, end=c["end"] * k) for c in cues]
    res = estimate(probe, load_pcm(video, ffmpeg_path, cancel))
    genders = {r["n"]: r["gender"] for r in res}
    tagged = tag_cues(cues, genders)
    srtio.write_srt([dict(start=c["start"], end=c["end"], text=c["text"], ts=c.get("ts"), idx=c.get("idx"), keep_lines=True) for c in tagged], srt_path)
    s = summary(res)
    rep = os.path.splitext(srt_path)[0] + ".nam-nu.txt"
    lines = ["KIỂM TRA THẺ NAM / NỮ — %s" % os.path.basename(srt_path), "=" * 60,
             "Tự đo cao độ giọng gốc từng dòng: %d dòng, %d Nam, %d Nữ, %d dòng KHÔNG CHẮC, %d dòng không đo được." % (s["total"], s["nam"], s["nu"], s["unsure"], s["none"]),
             "Cách này đoán theo cao độ giọng nên sai ở giọng trẻ em, nữ rất trầm, nam rất cao, người lồng tiếng đổi giọng, nhạc nền to. Hãy nghe lại các dòng dưới đây và sửa thẻ nếu sai.", ""]
    shown = 0
    for r, c in zip(res, tagged):
        if r["gender"] and r["sure"]:
            continue
        shown += 1
        tag = "chưa đo được" if not r["gender"] else ("đoán %s, cao độ %d Hz" % ("NAM" if r["gender"] == NAM else "NỮ", round(r["f0"])))
        lines.append("Dòng %d  [%s → %s]  (%s) %s" % (r["n"], srtio.fmt_ts(c["start"])[:8], srtio.fmt_ts(c["end"])[:8], tag, str(c["text"]).replace("\n", " ")[:90]))
    if not shown:
        lines.append("Mọi dòng đều đo được rõ ràng.")
    try:
        with open(rep, "w", encoding="utf-8-sig", newline="") as f:
            f.write("\r\n".join(lines) + "\r\n")
    except OSError:
        rep = ""
    log("Gắn thẻ Nam/Nữ theo giọng gốc: %d Nam, %d Nữ, %d dòng không chắc, %d dòng không đo được%s." % (s["nam"], s["nu"], s["unsure"], s["none"], (" — xem " + os.path.basename(rep)) if rep else ""))
    return dict(path=srt_path, report=rep, **s)
