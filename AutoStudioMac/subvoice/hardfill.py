# -*- coding: utf-8 -*-
"""BU CAU THIEU TU SUB CUNG: co san 1 SRT (vd lay bang giong noi cua Jianying / CapCut / Bilibili) va video co chu in san tren hinh -> chi OCR nhung cho tren hinh CO CHU
ma SRT KHONG co cau tuong ung, roi them cau do vao 1 SRT MOI. SRT goc khong bi sua (giu nguyen tung chu, tung moc gio, ke ca dong moc goc); tool khong ghi de, khong doi moc.

Cach lam:
 1. Quet vung chu tren hinh nhu OCR thuong (giai ma + mat na chu, chia thanh cac DOAN chu khong doi) nhung o che do nhay hon (bat duoc chu doi giua mot cau dai).
 2. Moi doan chu: neu mot cau SRT che gan tron doan do (>= COVER_SKIP) VA doan do chiem phan lon cau SRT (>= SPAN_SKIP) thi KHONG OCR (da co cau). Phu chong may
    moc (vd cau SRT 10-12 s, tren hinh chu doi o 11.8 s keo den 13 s) hay doan chi la 1 phan cua cau SRT dai thi VAN OCR de kiem tra.
 3. Doan da OCR: chu nam trong cau SRT ben canh -> khong bu (neu cho hinh co chu ma SRT khong phu >= LAG giay thi ghi «lech moc»).
    Chu khac + SRT khong phu (hoac phu it) -> BU vao khoang SRT con trong. Chu khac nhung SRT da phu gan het -> chi DANH DAU «chu khac» de nguoi dung kiem tra.
 4. Bo loc nhieu cua OCR thuong (gate) tat o day vi chi OCR cho ma SRT chua co: cau mot chu (it diem anh hon cau dai) khong bi bo vi qua it diem; nguong diem toi thieu cung thap hon.
Khong import tkinter."""
import bisect, os, re, time

from . import hardsub as H, srtio, slowvideo as SV
from .store import Cancelled, Fatal
from .videoinfo import probe

COVER_SKIP = 0.85            # >= ty le nay cua doan chu tren hinh nam trong 1 cau SRT (da tinh le PAD) thi co the bo qua OCR
SPAN_SKIP = 0.60             # ... va doan chu phai dai it nhat ty le nay so voi cau SRT (neu ngan hon: cau SRT dai chua nhieu doan chu -> van kiem tra)
PAD = 0.15                   # giay: le quanh moi cau SRT coi nhu van phu (moc giong noi lech vai khung)
MIN_FILL = 0.35              # giay: cau bu ngan hon thi khong them
BIG_UNCOVERED = 0.5          # chu khac + phan SRT khong phu >= ty le nay cua doan -> bu; it hon -> chi danh dau
LAG = 0.8                    # giay: chu giong cau SRT nhung SRT thieu >= nhieu nay o cho do -> ghi «lech moc»
SAME = 0.5                   # ty le bigram cua chu OCR nam trong chu cau SRT de coi la «cung noi dung»
FILL_IOU_PREV, FILL_IOU_REF = 0.93, 0.85       # nhay hon quet thuong (0.85 / 0.70): chu doi 1 ky tu van tach doan
FILL_MINFRAC = 0.0006        # nguong diem toi thieu thap hon quet thuong (0.0015): cau mot chu

REPORT_SUFFIX = ".kiểm tra sub.txt"   # bao cao cua buoc lay sub bang giong noi (canh SRT): liet ke «DOAN CO TIENG MA KHONG CO CHU»
REPORT_DIR = "Báo cáo bù phụ đề"


def report_location(path, writing=False):
    """Route only generated OCR/ASR reports into a sibling folder; never move existing files."""
    parent, name = os.path.split(os.path.abspath(path))
    folder = os.path.join(parent, REPORT_DIR)
    dst = os.path.join(folder, name)
    if writing:
        os.makedirs(folder, exist_ok=True)
        return dst
    return dst if os.path.isfile(dst) else path

WIN_PAD = 2.5                         # giay: nong moi moc nghi sot ra hai ben de bat tron cau chu tren hinh (chu hien lau hon doan tieng bi sot)
WIN_JOIN = 2.0                        # giay: hai cua so cach nhau it hon nay thi gop lam mot (do khoi dong lai ffmpeg)
WIN_GAP = 3.0                         # giay: khoang SRT trong tu bay nhieu giay tro len cung duoc quet (du khong co trong bao cao)


def _bigrams(t):
    a = H._norm(t)
    return a, [a[i:i + 2] for i in range(len(a) - 1)]


def match(tx, ref):
    """Ty le noi dung cua `tx` (chu OCR) co mat trong `ref` (chu cau SRT ke ca nhieu cau noi nhau): 1.0 = nam tron. Chu mot ky tu: co / khong."""
    a, ga = _bigrams(tx)
    b, gb = _bigrams(ref)
    if not a or not b:
        return 0.0
    if len(a) == 1:
        return 1.0 if a in b else 0.0
    pool = {}
    for g in gb:
        pool[g] = pool.get(g, 0) + 1
    hit = 0
    for g in ga:
        if pool.get(g, 0) > 0:
            pool[g] -= 1
            hit += 1
    return hit / float(len(ga))


class Lines:
    """Cac cau cua SRT co san, tra cau nao chong len 1 khoang thoi gian."""

    def __init__(self, entries, pad=PAD):
        self.pad = pad
        self.L = sorted((float(e["start"]), float(e["end"]), str(e.get("text") or "")) for e in entries if float(e["end"]) > float(e["start"]))
        self.starts = [x[0] for x in self.L]
        self.maxlen = max((e - s for s, e, _ in self.L), default=0.0)

    def overlapping(self, a, b, pad=None):
        pad = self.pad if pad is None else pad
        out = []
        hi = bisect.bisect_right(self.starts, b + pad)
        for i in range(hi - 1, -1, -1):
            s, e, t = self.L[i]
            if s < a - self.maxlen - pad:
                break
            if min(b, e + pad) - max(a, s - pad) > 0:
                out.append((s, e, t))
        out.reverse()
        return out

    def skip(self, a, b):
        """True = doan chu tren hinh [a, b] da co cau SRT tuong ung (che gan tron VA chiem phan lon cau) -> khong can OCR."""
        dur = max(1e-6, b - a)
        for s, e, _ in self.overlapping(a, b):
            ov = min(b, e + self.pad) - max(a, s - self.pad)
            if ov >= COVER_SKIP * dur and dur >= SPAN_SKIP * (e - s):
                return True
        return False

    def gaps(self, a, b):
        """Cac khoang con trong cua [a, b] KHONG nam trong cau SRT nao (khong tinh le) -> [(x, y)]."""
        cur, out = a, []
        for s, e, _ in self.overlapping(a, b, pad=0.0):
            if s > cur:
                out.append((cur, min(s, b)))
            cur = max(cur, e)
            if cur >= b:
                break
        if cur < b:
            out.append((cur, b))
        return [(x, y) for x, y in out if y - x > 1e-6]


def classify(items, lines):
    """items: [(a, b, text, conf)] da OCR (chua gop). -> (fills, review). fills = [dict(start, end, text, conf)]; review = [dict(start, end, kind, hard, srt)]."""
    items = sorted([list(i) for i in items if str(i[2]).strip()], key=lambda x: x[0])
    merged = []
    for it in items:                                                 # gop cac manh lien nhau cung chu (che do nhay hon nen 1 cau co the tach nhieu manh)
        if merged and it[0] - merged[-1][1] <= 0.3 and H.sim(it[2], merged[-1][2]) >= 0.88:
            merged[-1][1] = max(merged[-1][1], it[1])
            if it[3] > merged[-1][3]:
                merged[-1][2], merged[-1][3] = it[2], it[3]
        else:
            merged.append(it)
    fills, review = [], []
    for a, b, tx, cf in merged:
        ov = lines.overlapping(a, b)
        ref = " ".join(t for _, _, t in ov)
        gaps = lines.gaps(a, b)
        big = max(gaps, key=lambda g: g[1] - g[0], default=(a, a))
        biglen = big[1] - big[0]
        if ov and match(tx, ref) >= SAME:                            # chu giong cau SRT ke ben: khong phai cau thieu
            if biglen >= LAG:
                review.append(dict(start=a, end=b, kind="lệch mốc", hard=tx, srt=ref))
            continue
        if not ov or biglen >= max(MIN_FILL, BIG_UNCOVERED * (b - a)):
            if biglen >= MIN_FILL:
                fills.append(dict(start=big[0], end=big[1], text=tx, conf=cf))
            else:
                review.append(dict(start=a, end=b, kind="chữ khác", hard=tx, srt=ref))
        else:                                                        # SRT da phu gan het nhung chu khac: khong ghi de, chi bao
            review.append(dict(start=a, end=b, kind="chữ khác", hard=tx, srt=ref))
    return fills, review


_TS = re.compile(r"(\d+):(\d\d):(\d\d)[.,](\d+)\s*(?:→|->|-->)\s*(\d+):(\d\d):(\d\d)[.,](\d+)")


def _sec(h, m, s, f):
    return int(h) * 3600 + int(m) * 60 + int(s) + float("0." + f)


def suspect_windows(report_path):
    """Bao cao «kiem tra sub» -> [(t0, t1)] cac doan CO TIENG MA KHONG CO CHU (muc 1). Khong co tep / khong doc duoc -> None. Co tep nhung khong co doan nao -> []."""
    try:
        with open(report_path, encoding="utf-8-sig", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    out, on = [], False
    for ln in lines:
        if re.match(r"\s*\d+\)", ln):
            on = "TIẾNG MÀ KHÔNG CÓ CHỮ" in ln.upper()
            continue
        if on:
            m = _TS.search(ln)
            if m:
                a, b = _sec(*m.group(1, 2, 3, 4)), _sec(*m.group(5, 6, 7, 8))
                if b > a:
                    out.append((a, b))
    return out


def scan_windows(suspects, entries, dur, pad=WIN_PAD, join=WIN_JOIN, min_gap=WIN_GAP):
    """Cac mon nghi sot (+ khoang trong lon cua SRT) -> [(a, b)] cua so can OCR: nong pad giay moi ben, gop cua so gan nhau, cat trong [0, dur]."""
    raw = [(a, b) for a, b in suspects]
    if min_gap and min_gap > 0:
        prev = 0.0
        for e in sorted(entries, key=lambda x: x["start"]):
            if e["start"] - prev >= min_gap:
                raw.append((prev, e["start"]))
            prev = max(prev, e["end"])
        if dur - prev >= min_gap:
            raw.append((prev, dur))
    ws = sorted((max(0.0, a - pad), min(dur, b + pad)) for a, b in raw if b > a)
    out = []
    for a, b in ws:
        if b <= a:
            continue
        if out and a - out[-1][1] <= join:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out



def _t(sec):
    return srtio.fmt_ts(max(0.0, sec))[:8]


def report_text(name, srt_name, fills, review, stats_line, secs):
    L = ["BÙ CÂU THIẾU TỪ SUB CỨNG — %s" % name, "SRT gốc: %s (không bị sửa). SRT mới = SRT gốc + %d câu bù. Mất %d giây." % (srt_name, len(fills), int(secs)), "", stats_line, ""]
    L.append("ĐÃ BÙ VÀO SRT MỚI (%d câu) — chữ lấy từ hình, mốc là khoảng SRT gốc còn trống:" % len(fills))
    for f in fills:
        L.append("  [%s → %s] %s" % (_t(f["start"]), _t(f["end"]), " / ".join(f["text"].split("\n"))))
    L.append("")
    L.append("CẦN KIỂM TRA (%d chỗ) — KHÔNG tự sửa:" % len(review))
    for r in review:
        L.append("  [%s → %s] %s" % (_t(r["start"]), _t(r["end"]), r["kind"]))
        L.append("      hình: %s" % " / ".join(r["hard"].split("\n")))
        L.append("      SRT : %s" % (" / ".join(r["srt"].split("\n")) if r["srt"] else "(không có câu nào ở đây)"))
    return "\n".join(L) + "\n"


def _covers_window(a, b, windows, starts):
    i=bisect.bisect_left(starts,a-.25)
    return i<len(windows) and windows[i][1]-windows[i][0]>=3 and b>=windows[i][1]-.25


def repeated_static_text(items, windows):
    """Reject only exact text pinned across several separate OCR windows.

    A one-off title is ambiguous; leave it alone. A true short cue, including
    one character or the same word spoken again later, is not static across
    both padded edges of three separate windows.
    """
    appearances = {}
    starts = [a for a, _ in windows]
    for a, b, tx, _ in items:
        key = H._norm(tx)
        if len(key) < 2 or b - a < 2.5:
            continue
        if _covers_window(a,b,windows,starts):
            appearances.setdefault(key,set()).add(starts[bisect.bisect_left(starts,a-.25)])
    return {key for key, times in appearances.items() if len(times) >= 3 and max(times) - min(times) >= 60}


def fill_missing(video, srt_path, opts=None, log=lambda s: None, progress=lambda pct, text: None, cancel=lambda: False, out_dir=None):
    """-> dict(srt, report, filled, review, entries, seconds, stats, summary). srt = '<ten srt> (đã bù).srt', report = '<ten srt> - câu bù.txt' (canh SRT goc, hoac out_dir)."""
    t00 = time.time()
    if not os.path.isfile(srt_path):
        raise Fatal("Không thấy tệp SRT: %s" % srt_path)
    originals = list(srtio.load_srt(srt_path))
    if not originals:
        raise Fatal("SRT này không có câu nào để đối chiếu.")
    p = dict(H.DEFAULTS)
    p.update({k: v for k, v in (opts or {}).items() if v is not None})
    targets=p.get("suspect_gaps")
    rate=SV.clamp_speed(p.get("subtitle_rate",1.0)) if targets is not None else 1.0
    # ASR writes SRT times for the chosen playback rate. OCR always reads original
    # frames. Only convert values used for matching, not the original SRT rows.
    entries=[dict(e,start=e["start"]*rate,end=e["end"]*rate) for e in originals] if rate!=1 else originals
    info = probe(video, cancel)
    try:
        p["fps"] = max(3.0, min(30.0, float(p["fps"])))
    except Exception:                                                # noqa
        p["fps"] = 10.0
    vfps = float(info.get("fps") or 0)
    if 5.0 <= vfps < p["fps"] - 0.5:
        p["fps"] = vfps
    dur = float(info["duration"])
    bk = H.get_backend()
    note = getattr(bk, "NOTE", "")
    if note:
        log(note)
    lines = Lines(entries)
    log("Video: %s — %.1f phút. SRT có %d câu. Chỉ OCR chỗ trên hình có chữ mà SRT chưa có câu tương ứng." % (os.path.basename(video), dur / 60.0, len(entries)))

    cov_seen = []                                                  # doan chu tren hinh da co cau SRT phu (bo qua OCR): van la «hinh co chu» khi phan loai doan nghi sot

    def decide(seg):
        t1 = max(seg.t1, seg.t0 + 1.0 / p["fps"])
        if not p.get("strict_suspect_gaps") and lines.skip(seg.t0, t1):
            cov_seen.append(dict(start=seg.t0, end=t1, text=""))
            return False
        return True
    p["decide"] = decide
    p["iou_prev"], p["iou_ref"], p["minfrac"], p["gate"] = FILL_IOU_PREV, FILL_IOU_REF, FILL_MINFRAC, False
    wins = None
    if targets is not None:
        suspect=[(float(a)*rate,float(b)*rate) for a,b in targets]
        if p.get("strict_suspect_gaps"):
            # Decode only where an identified suspect interval has no SRT cue.
            # No padded edges or bridges into already-covered footage.
            suspect=[gap for a,b in suspect if b>a for gap in lines.gaps(a,b)]
            wins=scan_windows(suspect,entries,dur,pad=0,join=0,min_gap=0)
        else:
            wins=scan_windows(suspect,entries,dur,pad=float(p.get("win_pad",WIN_PAD)),join=WIN_JOIN,min_gap=0)
        log("Bù sub: chỉ quét %d cửa sổ có nghi thiếu, tổng %.1f phút trên video %.1f phút." %
            (len(wins),sum(b-a for a,b in wins)/60,dur/60))
    elif p.get("win_list") is not None:                              # goi tu buoc lay sub bang giong noi: cac doan nghi sot da co san trong bo nho (khong doc lai bao cao)
        wins = [(max(0.0, float(a)), min(dur, float(b))) for a, b in p["win_list"] if float(b) > float(a)]
        log("Chỉ quét %d cửa sổ quanh các đoạn có tiếng mà chưa có chữ: tổng %.1f phút (video dài %.1f phút)." % (len(wins), sum(b - a for a, b in wins) / 60.0, dur / 60.0))
    elif p.get("fill_win"):                                        # chi quet quanh cac moc nghi sot trong bao cao + khoang trong lon cua SRT, thay vi ca video
        rpt = os.path.splitext(srt_path)[0] + REPORT_SUFFIX
        sus = suspect_windows(report_location(rpt))
        if sus is None:
            log("Không thấy báo cáo «%s» cạnh SRT → quét cả video." % os.path.basename(rpt))
        else:
            wins = scan_windows(sus, entries, dur, float(p.get("win_pad", WIN_PAD)), WIN_JOIN, float(p.get("win_gap", WIN_GAP)))
            log("Chỉ quét quanh %d mốc nghi sót trong báo cáo + khoảng trống SRT từ %g giây: %d cửa sổ, tổng %.1f phút (video dài %.1f phút)." % (
                len(sus), float(p.get("win_gap", WIN_GAP)), len(wins), sum(b - a for a, b in wins) / 60.0, dur / 60.0))
    total = sum(b - a for a, b in wins) if wins is not None else dur
    eta, last_p = H.Eta(total), [0.0]

    def on_time(t, base=0.0):
        if total <= 0:
            return
        eta.update(base + t if wins is not None else t)
        now = time.time()
        if now - last_p[0] < 0.3:
            return
        last_p[0] = now
        left = eta.left()
        shown = base + t if wins is not None else t
        progress(min(95.0, 95.0 * shown / total), "Dò chữ trên hình %s / %s%s" % (H.fmt_t(shown)[:8], H.fmt_t(total)[:8], ("  ·  còn %s" % H.fmt_eta(left)) if left is not None else ""))
    stats = {}
    t_scan = time.time()
    log("Quét vùng chữ %s ở %g khung/giây (bỏ OCR chỗ SRT đã có câu)…" % (tuple(round(x, 2) for x in p["region"]), p["fps"]))
    if wins is None:
        segs = H.scan_all(video, info, p, on_time=on_time, cancel=cancel, stats=stats, skip_noise=False)
    else:
        segs, done = [], 0.0
        for a, b in wins:
            segs += H.scan(video, info, p, start=a, dur=b - a, on_time=lambda t, a=a, d=done: on_time(max(0.0, t - a), d), cancel=cancel, stats=stats, skip_noise=bool(p.get("skip_noise", False)))
            done += b - a
    stats_line = H.scan_stats_line(stats, time.time() - t_scan)
    log(stats_line)
    items = [(s.t0, max(s.t1, s.t0 + 1.0 / p["fps"]), s.text, s.conf) for s in segs]
    static = repeated_static_text(items, wins) if p.get("skip_static_ocr") and wins else set()
    if static:
        log("Bù sub: bỏ %d mẫu chữ tĩnh lặp xuyên nhiều cửa sổ (nghi logo)." % len(static))
        # Do not suppress a brief instance of the same text.
        starts = [a for a, _ in wins]
        items = [it for it in items if not (
            H._norm(it[2]) in static and _covers_window(it[0],it[1],wins,starts)
        )]
    fills, review = classify(items, lines)

    seen = [dict(start=sg.t0, end=max(sg.t1, sg.t0 + 1.0 / p["fps"]), text=sg.text) for sg in segs if sg.text.strip()] + cov_seen       # cho nao tren hinh CO chu (de biet cho nao hinh KHONG co chu)
    if rate!=1.0:
        for row in fills+review+seen:
            row["start"]/=rate
            row["end"]/=rate
    if p.get("write") is False and not fills and not review:                                                              # goi tu buoc lay sub: khong co gi can them thi khong tao tep moi
        secs = time.time() - t00
        progress(100, "Xong")
        log("Không có câu nào cần bù.")
        return dict(srt="", report="", filled=0, review=0, entries=len(entries), seconds=secs, stats=stats_line, summary="Không có câu nào cần bù.", fills=[], review_items=[],
                    windows=wins, scanned_sec=total, seen=seen)
    out = [dict(start=e["start"], end=e["end"], text=e["text"], ts=e.get("ts"), keep_lines=True) for e in originals]        # SRT goc: giu nguyen chu + dong moc goc
    out += [dict(start=f["start"], end=f["end"], text=f["text"], ts="", keep_lines=True) for f in fills]
    out.sort(key=lambda x: x["start"])
    base = os.path.splitext(srt_path)[0]
    dst, rp = base + " (đã bù).srt", base + " - câu bù.txt"
    if out_dir:
        dst, rp = os.path.join(out_dir, os.path.basename(dst)), os.path.join(out_dir, os.path.basename(rp))
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    srtio.write_srt(out, dst)
    secs = time.time() - t00
    try:
        rp = report_location(rp, writing=True)
        with open(rp, "w", encoding="utf-8-sig", newline="") as f:
            f.write(report_text(os.path.basename(video), os.path.basename(srt_path), fills, review, stats_line, secs).replace("\n", "\r\n"))
    except OSError:
        rp = ""
    progress(100, "Xong")
    summary = "Đã bù %d câu vào %s; %d chỗ cần kiểm tra. SRT gốc giữ nguyên." % (len(fills), dst, len(review))
    log(summary)
    return dict(srt=dst, report=rp, filled=len(fills), review=len(review), entries=len(out), seconds=secs, stats=stats_line, summary=summary, fills=fills, review_items=review,
                windows=wins, scanned_sec=total, seen=seen)


def _overlap(a0, a1, b0, b1):
    return min(a1, b1) - max(a0, b0) > 0.05


def check_gaps(video, srt_path, gaps, opts=None, log=lambda s: None, progress=lambda pct, text: None, cancel=lambda: False, out_dir=None):
    """Sau khi lay sub bang giong noi: OCR dung cac doan «co tieng ma chua co chu» (gaps = [(t0, t1)]) de PHAN LOAI tung doan:
    hinh KHONG co chu -> tieng dong / hieu ung (bo qua, khong bao thieu) | hinh co chu SRT chua co -> bu vao «... (da bu).srt» | hinh co chu ma SRT da co (chi lech moc) -> khong thieu |
    hinh co chu KHAC voi SRT -> van bao de nguoi dung xem.
    -> dict(effects, filled, covered, remaining, res, notes). Khong sua SRT goc."""
    gaps = [(float(a), float(b)) for a, b in gaps if float(b) > float(a)]
    if not gaps:
        return dict(effects=[], filled=[], covered=[], remaining=[], res=None, notes=[])
    p = dict(H.DEFAULTS)
    p.update({k: v for k, v in (opts or {}).items() if v is not None})
    entries = list(srtio.load_srt(srt_path))
    info = probe(video, cancel)
    dur = float(info["duration"])
    region = (opts or {}).get("region")                            # vung nguoi dung da luu / chon (neu co)
    trusted = False                                                # chi khi chac chan OCR doc duoc chu in san cua video nay thi «hinh khong co chu» moi dang tin la tieng dong
    if region and p.get("region_given"):
        trusted = True
        log("Dùng vùng chữ đã chọn: %s." % (tuple(round(x, 2) for x in region),))
    else:                                  # tu do vung chu cua rieng video nay (nguoi dung khong phai keo chon)
        try:
            det, hits = H.autodetect_region(video, info, samples=int(p.get("detect_samples", 24)), cancel=cancel, progress=lambda pc, t: progress(pc, t))
        except (Fatal, Cancelled):
            raise
        except Exception:                                          # noqa — khong do duoc thi dung vung luu / mac dinh
            det, hits = None, 0
        if det:
            region, trusted = det, hits >= 3
            log("Tự dò vùng chữ trên hình: %s (%d chỗ có chữ)." % (tuple(round(x, 2) for x in det), hits))
        elif region:
            log("Không tự dò được vùng chữ → dùng vùng đã lưu %s." % (tuple(round(x, 2) for x in region),))
        else:
            region = H.DEFAULTS["region"]
            log("Không tự dò được vùng chữ → dùng vùng mặc định (32% dưới cùng).")
    wins = scan_windows(gaps, entries, dur, float(p.get("win_pad", WIN_PAD)), WIN_JOIN, 0)
    p.update(region=tuple(region), win_list=wins, write=False, skip_noise=bool(p.get("skip_noise", True)))
    err0 = H.OCR_ERR[0]
    res = fill_missing(video, srt_path, opts=p, log=log, progress=progress, cancel=cancel, out_dir=out_dir)
    ocr_err = H.OCR_ERR[0] - err0
    seen, fills, rev = res.get("seen") or [], res.get("fills") or [], [r for r in (res.get("review_items") or []) if r.get("kind") == "chữ khác"]
    effects, filled, covered, remaining = [], [], [], []
    for a, b in gaps:
        if any(_overlap(a, b, r["start"], r["end"]) for r in rev):
            remaining.append((a, b))
        elif any(_overlap(a, b, f["start"], f["end"]) for f in fills):
            filled.append((a, b))
        elif any(_overlap(a, b, s["start"], s["end"]) for s in seen):
            covered.append((a, b))
        elif trusted and ocr_err == 0:
            effects.append((a, b))
        else:
            remaining.append((a, b))                               # khong chac OCR doc duoc chu cua video nay: KHONG ket luan day la tieng dong
    notes = ["Quét OCR chữ trên hình ở %d đoạn nghi sót: %d đoạn hình KHÔNG có chữ (tiếng động / hiệu ứng, bỏ qua), %d đoạn đã bù, %d đoạn chữ trên hình đã có trong SRT (chỉ lệch mốc), %d đoạn cần kiểm tra." % (
        len(gaps), len(effects), len(filled), len(covered), len(remaining))]
    if ocr_err:
        notes.append("OCR báo lỗi %d khung hình nên không loại đoạn nào là tiếng động — các đoạn không thấy chữ vẫn nằm trong danh sách nghi sót." % ocr_err)
    elif not trusted:
        notes.append("Không thấy chữ in sẵn trên hình của video này (hoặc không dò được vùng chữ) nên không phân biệt được tiếng động — các đoạn không thấy chữ vẫn nằm trong danh sách nghi sót.")
    if res.get("srt"):
        notes.append("Đã bù %d câu vào tệp mới «%s» (SRT gốc giữ nguyên); danh sách ở «%s»." % (res["filled"], os.path.basename(res["srt"]), os.path.basename(res["report"] or "")))
    log(notes[0])
    return dict(effects=effects, filled=filled, covered=covered, remaining=remaining, res=res, notes=notes)
