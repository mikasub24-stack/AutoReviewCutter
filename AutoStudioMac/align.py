# -*- coding: utf-8 -*-
"""TU CAN CHINH AUDIO: sau khi da chen giong TTS vao project CapCut, tool tim cac cau TTS doc DAI HON khung thoai goc (se de len cau sau),
cat doan video tuong ung roi LAM CHAM video cho vua do dai audio, doi cac phan phia sau (video + phu de + audio TTS) cho khop.

Diem cat KHOP SONG AM cua video: quanh moc SRT (+-0.35s) tool nhin vao nang luong tieng noi (300-3400 Hz) cua chinh video, chuan hoa theo muc tieng noi
TRONG cau do, va chi cat o cho YEN (ngat giua cac tu / giua hai cau). Nhac nen lien tuc (khong co cho yen) hoac tieng dong lon (no, va cham) khong tao
duoc diem cat gia: khong thay cho yen ro rang thi giu dung moc SRT.
Chi sua file project (sao luu truoc). Khong dong vao video goc.
KHONG BAO GIO sua noi dung / toc do / do dai cua audio TTS: chi doi VI TRI cac cau; video moi bi cat va lam cham (xem devtools/test_align_audio.py)."""
import bisect, copy, json, os, re, shutil, subprocess, time, uuid
import numpy as np

import appinfo, audio

US = 1_000_000
SR, WIN, HOP, NFFT, FPS = 16000, 400, 160, 512, 100          # moi khung 25ms, buoc 10ms
LO_BIN, HI_BIN = int(300 * NFFT / SR + 0.5), int(3400 * NFFT / SR)
SNAP = 0.35            # tim diem cat trong +-0.35s quanh moc SRT
GAP = 0.05             # khoang ho toi thieu giua hai cau audio
TOL = 0.04             # sai so cho phep truoc khi coi la "de len nhau"
MIN_SPEED = 0.1        # video cham nhat 0.1x = san cua CapCut (binh thuong khong cham toi muc nay)
MIN_SPAN = 0.15        # doan thoai ngan hon nay thi khong cat
LATE = 0.0             # giong doc duoc phep bat dau tre toi da so voi khung hinh cua cau (giay). Mac dinh 0 = KHOP DUNG: moi cau bi lan duoc cat tu dau cau den dau cau ke va lam cham vua bang giong
FLAT_KEEP = 3.0        # hai cho lan cach nhau xa hon (giay) thi doan video o giua giu nguyen 1.0x, khong keo noi
MIN_KNOT = 0.12        # hai diem cat gan nhau hon nay thi chi cat mot diem
RUN_EPS = 0.02         # cau chi tinh la "bi lan" khi giong doc lan sang cau sau hon ngan nay (giay)
AIM = 0.35             # moi doan ket thuc o vi tri cach muc ly tuong AIM*late (tre it hon la tot)
WAVE_BUDGET = 60.0     # chi la DAY AN TOAN (o mang cham / file hong): binh thuong doc song am DAY DU, khong bo qua; qua han nay moi lay moc SRT cho phan con lai
WAVE_PAD = 1.3         # chi doc song am QUANH cac cau can cat (cau lan + cau ke), moi cau them bay nhieu giay hai dau (SNAP 0.35 + ngu canh 0.8 + du)
WAVE_MERGE = 4.0       # hai vung doc cach nhau khong qua bay nhieu giay thi doc lien 1 lan (re hon mo them 1 ffmpeg)
WAVE_CHUNK = 120.0     # moi lan ffmpeg doc toi da bay nhieu giay am thanh -> chia cho nhieu luong chay song song
WAVE_WORKERS = 32      # so ffmpeg doc song am cung luc (toi da; thuc te = so nhan CPU) - dung HET nhan CPU de doc nhanh
MARK = "_aligned"      # hau to ten track TTS sau khi can chinh (chong can chinh 2 lan)
GOP_PREFIX = "TTS_gop_"  # ten file giong da GOP thanh 1 clip (gop.py) - khong can chinh duoc nua
TRACKS_MAP = ("text", "sticker", "effect", "filter", "adjust")


class AlignError(RuntimeError):
    pass


# ------------------------------------------------------------------ song am video
def _frames_db(x, win=np.hanning(WIN).astype(np.float32)):
    n = (len(x) - WIN) // HOP + 1
    if n <= 0:
        return np.zeros(0, np.float32), 0
    idx = np.arange(WIN)[None, :] + HOP * np.arange(n)[:, None]
    sp = np.abs(np.fft.rfft(x[idx] * win, NFFT, axis=1)) ** 2
    return (10.0 * np.log10(sp[:, LO_BIN:HI_BIN].sum(axis=1) + 1.0)).astype(np.float32), n


def video_envelope(path, start, dur, cancel=lambda: False, deadline=None):
    """Nang luong dB (300-3400 Hz, 100 khung/giay) cua am thanh video tu giay 'start', dai 'dur'. None neu khong doc duoc (khong co tieng / loi ffmpeg).
    deadline (time.time()): den gio thi dung doc, tra phan da doc duoc (co the ngan hon dur)."""
    args = [audio.ffmpeg(), "-v", "error", "-ss", "%.3f" % max(0.0, start), "-t", "%.3f" % max(0.1, dur), "-i", path, "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    try:
        p = audio._popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except Exception:
        return None
    out, tail = [], np.zeros(0, np.float32)
    try:
        while True:
            if cancel():
                p.kill()
                raise audio.FFError("Đã dừng")
            if deadline is not None and time.time() >= deadline:
                p.kill()
                break
            buf = p.stdout.read(SR * 2 * 10)
            if not buf:
                break
            x = np.concatenate([tail, np.frombuffer(buf[:len(buf) // 2 * 2], dtype="<i2").astype(np.float32)])
            db, n = _frames_db(x)
            if n:
                out.append(db)
                tail = x[n * HOP:]
            else:
                tail = x
    finally:
        try:
            p.stdout.close()
            p.wait(timeout=10)
        except Exception:
            pass
    if cancel():
        raise audio.FFError("Đã dừng")
    return np.concatenate(out) if out else None


class TimelineEnv:
    """Nang luong am thanh video theo THOI GIAN TREN TIMELINE (nan = khong co video / khong doc duoc)."""

    def __init__(self, length_s):
        self.v = np.full(int(length_s * FPS) + 20, np.nan, np.float32)

    def put(self, env, t0, speed):
        i0 = int(round(t0 * FPS))
        if i0 >= len(self.v) or env is None or len(env) == 0:
            return
        if abs(speed - 1.0) < 1e-6:
            n = min(len(env), len(self.v) - i0)
            self.v[i0:i0 + n] = env[:n]
        else:
            n = min(int(len(env) / speed), len(self.v) - i0)
            if n > 0:
                self.v[i0:i0 + n] = np.interp(np.arange(n) * speed, np.arange(len(env)), env)


def _med3(x):
    if len(x) < 3:
        return x
    y = x.copy()
    y[1:-1] = np.median(np.stack([x[:-2], x[1:-1], x[2:]]), axis=0)
    return y


def _quiet_runs(q, minlen=3):
    runs, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j + 1 < len(q) and q[j + 1]:
                j += 1
            if j - i + 1 >= minlen:
                runs.append((i, j))
            i = j + 1
        else:
            i += 1
    return runs


def snap_point(x, k0, kmin, kmax):
    """x: muc nang luong chuan hoa (0 = yen, 1 = muc tieng noi). Tim khung YEN gan k0 nhat trong [kmin, kmax]; None neu khong co cho yen ro rang."""
    kmin, kmax = max(0, kmin), min(len(x) - 1, kmax)
    if kmax - kmin < 4:
        return None
    w = _med3(x[kmin:kmax + 1])
    if np.isnan(w).any():
        return None
    best = None
    for a, b in _quiet_runs(w < 0.30):
        m = min(3, (b - a) // 3)                            # chua sat mep cho yen (30ms) de khong cat vao duoi am tiet
        k = min(max(k0 - kmin, a + m), b - m)               # khung gan k0 nhat trong phan giua cua cho yen
        cost = float(w[k]) + 0.8 * abs(k + kmin - k0) / (SNAP * FPS)
        if best is None or cost < best[0]:
            best = (cost, k + kmin)
    return best[1] if best else None


def refine_cue(env, start, end):
    """-> (vs, ve, tin_cay). Dua moc SRT ve cho yen gan nhat trong song am video; khong chac chan thi giu nguyen moc SRT."""
    a, b = int(start * FPS), int(end * FPS)
    if env is None or b - a < 8 or b + 5 >= len(env) or a < 0:
        return start, end, False
    seg = env[a:b]
    if np.isnan(seg).mean() > 0.3:
        return start, end, False
    ctx = env[max(0, a - 80):min(len(env), b + 80)]
    ctx = ctx[~np.isnan(ctx)]
    if len(ctx) < 20:
        return start, end, False
    level, floor = float(np.nanpercentile(seg, 85)), float(np.percentile(ctx, 10))
    if level - floor < 8.0:                                  # tieng noi khong tach khoi nen (nhac nen / on lien tuc): khong dam cat
        return start, end, False
    x = (env - floor) / (level - floor)
    r = int(SNAP * FPS)
    ks = snap_point(x, a, a - r, a + r)
    ke = snap_point(x, b, b - r, b + r)
    vs = ks / FPS if ks is not None else start
    ve = ke / FPS if ke is not None else end
    if ve - vs < MIN_SPAN:
        return start, end, False
    return vs, ve, (ks is not None or ke is not None)


# ------------------------------------------------------------------ doc project
def _readjson(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def _index(data):
    idx = {}
    for name, lst in (data.get("materials") or {}).items():
        if isinstance(lst, list):
            for m in lst:
                if isinstance(m, dict) and m.get("id"):
                    idx[m["id"]] = (name, m)
    return idx


def _sidecar(path, cache=None):
    """placements.json canh file audio (hoac thu muc cha). cache: dict thu muc -> ket qua. TRUOC DAY doc + parse lai file nay cho TUNG cau (vai nghin cau x file vai MB = hang chuc phut)."""
    for d in (os.path.dirname(path), os.path.dirname(os.path.dirname(path))):
        if cache is not None and d in cache:
            r = cache[d]
            if r is not None:
                return r
            continue
        f = os.path.join(d, "placements.json")
        r = None
        if os.path.isfile(f):
            try:
                r = {os.path.basename(p.get("file", "")): p for p in _readjson(f)}
            except Exception:
                r = None
        if cache is not None:
            cache[d] = r
        if r is not None:
            return r
    return None


def find_tts_track(data):
    cands = [t for t in data.get("tracks", []) if t.get("type") == "audio" and (t.get("name") or "").startswith("TTS_") and (t.get("name") or "").find("_phude") < 0
             and t.get("segments")]
    if not cands:
        raise AlignError("Project chưa có track giọng TTS (tên bắt đầu bằng 'TTS_'). Hãy bấm 'Tạo giọng cho tệp SRT' (cách làm: chèn vào project đã chọn) trước.")
    fresh = [t for t in cands if MARK not in (t.get("name") or "")]
    if not fresh:
        raise AlignError("Project này ĐÃ được tự căn chỉnh rồi (track '%s'). Muốn làm lại từ đầu: bấm '🗑 Xóa text & audio TTS khỏi project' (chọn trả video về trước khi căn chỉnh), "
                         "rồi tạo giọng lại." % cands[-1].get("name"))
    last = fresh[-1]
    base = _lane_base(last.get("name"))
    lanes = [t for t in fresh if _lane_base(t.get("name")) == base]
    if len(lanes) <= 1:
        return last
    segs = [sg for t in lanes for sg in t["segments"]]                          # nhieu track (cau chong len nhau nam o track phu _L2, _L3): gop lai thanh 1 danh sach cau
    return dict(id=lanes[0].get("id"), name=lanes[0].get("name"), type="audio", segments=segs, lanes=lanes)


def _lane_base(name):
    return re.sub(r"_L\d+$", "", name or "")


def read_clips(data, idx, track, log=lambda s: None):
    """Cac cau TTS tren track: [{seg, n, pos, dur, cue_start, cue_end, text}] theo thu tu thoi gian."""
    segs = sorted(track["segments"], key=lambda s: s["target_timerange"]["start"])
    clips, side_hits, sc_cache = [], 0, {}
    for s in segs:
        m = idx.get(s.get("material_id"), (None, {}))[1]
        path = m.get("path") or ""
        sc = _sidecar(path, sc_cache) if path else None
        e = (sc or {}).get(os.path.basename(path))
        pos, dur = s["target_timerange"]["start"] / US, s["target_timerange"]["duration"] / US
        if e:
            side_hits += 1
        clips.append(dict(seg=s, pos=pos, dur=dur, n=(e or {}).get("n"), cue_start=(e or {}).get("start"), cue_end=(e or {}).get("end"), text=(e or {}).get("text", "")))
    if len(clips) < 2:
        mp = idx.get(clips[0]["seg"].get("material_id"), (None, {}))[1].get("path") or ""
        if os.path.basename(mp).startswith(GOP_PREFIX):
            raise AlignError("Giọng TTS đã được GỘP thành 1 clip nên không căn chỉnh được nữa. Bấm «↩ Hoàn tác gộp» (hoặc xóa TTS rồi tạo giọng lại); căn chỉnh xong rồi mới gộp.")
        raise AlignError("Track TTS chỉ có 1 đoạn liền. Hãy tạo lại giọng với ô 'Mỗi câu 1 đoạn riêng' được tick để mỗi câu là một đoạn audio.")
    if side_hits < len(clips):
        log("⚠ Không thấy placements.json của lần tạo giọng này — dùng vị trí hiện tại của từng câu làm mốc (kém chính xác hơn nếu có câu từng bị đẩy lùi).")
        for i, c in enumerate(clips):
            c["cue_start"] = c["pos"]
            nxt = clips[i + 1]["pos"] if i + 1 < len(clips) else c["pos"] + c["dur"]
            c["cue_end"] = max(c["pos"] + 0.3, min(c["pos"] + c["dur"], nxt))
    return clips


def video_segments(data, idx):
    """Cac doan video cua track hinh chinh (track video dai nhat): [(seg, material, ts, te, ss, v)] giay."""
    best, bestd = None, -1
    for t in data.get("tracks", []):
        if t.get("type") != "video" or (t.get("name") or "").startswith("TTS_"):         # track che sub do tool tao (TTS_..._che) khong phai hinh chinh
            continue
        d = sum(s["target_timerange"]["duration"] for s in t.get("segments", []))
        if d > bestd:
            best, bestd = t, d
    out = []
    for s in (best or {}).get("segments", []):
        m = idx.get(s.get("material_id"), (None, {}))[1]
        st = s.get("source_timerange")
        if not st or (m.get("type") not in (None, "video")) or not m.get("path"):
            continue
        out.append((s, m, s["target_timerange"]["start"] / US, (s["target_timerange"]["start"] + s["target_timerange"]["duration"]) / US,
                    st["start"] / US, float(s.get("speed") or 1.0)))
    return out


# ------------------------------------------------------------------ ke hoach
def plan_blocks(cues, ms, late, gap=GAP):
    """Chi lam cham video o cho giong TTS doc LAN sang cau sau, va gom cac cho lan gan nhau thanh it doan (moi doan lam cham deu mot toc do)
    thay vi cat tung cau. Cau nao giong vua khung, hoac chi lan it hon `late` giay thi giu nguyen video, khong cat.
    Giong doc KHONG bi sua: chi doi cho (audio cau sau bi day lui neu cau truoc chua doc xong).

    Cach lam: muc tieu = moi cau tu keo vua khung cua no (nhu truoc). Roi tim duong gap khuc DON GIAN nhat (it doan nhat) cua thoi gian video moi
    sao cho tai moi diem cat (dau / cuoi cau) khong lech muc tieu qua `late` giay va khong keo qua muc tieu (nen tong thoi gian them khong vuot
    cach cat tung cau, giong khong tre qua `late`).
    -> ([dict(i, j, A, B, f, ext, clamped)], so cau bi lan): video trong [A, B] cham 1/f (f > 1); i..j la cac cau nam trong doan."""
    n = len(cues)
    if n < 2:
        return [], 0
    s = [c["vs"] for c in cues]
    e = [c["ve"] for c in cues]
    D = [c["dur"] for c in cues]
    cap = 1.0 / ms
    # --- muc tieu: do dai them tich luy G(x) tai cac diem cat (dau cau, cuoi cau)
    pts, over, G = [], [], 0.0
    for k in range(n):
        pts.append((s[k], G))
        if k == n - 1:
            break
        span = e[k] - s[k]
        ex = 0.0
        if span >= MIN_SPAN:
            ex = max(0.0, D[k] + gap - (s[k + 1] - s[k]))
            if ex > 0 and span / (span + ex) < ms:
                ex = span / ms - span
        if ex > RUN_EPS:
            over.append(k)
        if s[k + 1] - e[k] >= MIN_KNOT and span >= MIN_SPAN:
            pts.append((e[k], G + ex))
        G += ex
    xs = [p[0] for p in pts]
    # --- cac "cum lan": cho lan cach nhau <= FLAT_KEEP giay thi coi la mot cum
    runs = []
    for k in over:
        if runs and s[k] - e[runs[-1][1]] <= FLAT_KEEP:
            runs[-1][1] = k
        else:
            runs.append([k, k])
    blocks = []
    xa, ca = s[0], 0.0                                     # diem neo: vi tri x (video goc) va do dai them tich luy cua duong da chon
    gmax = cap - 1.0

    def close(xp, Gp, lo, hi):
        nonlocal xa, ca
        if lo <= 1e-9:
            g = 0.0                                        # toc do 1.0x van khop moi diem: khong cat
        else:
            g = min(max((Gp - AIM * late - ca) / (xp - xa), lo), hi)
        if g > 1e-6:
            blocks.append(dict(A=xa, B=xp, f=1.0 + g, ext=g * (xp - xa), clamped=1.0 + g >= cap - 1e-6))
        ca += g * (xp - xa)
        xa = xp

    for r0, r1 in runs:
        xr = s[r0]
        if xr < xa - 1e-9:
            xr = xa
        xa = xr                                            # giua hai cum: toc do 1.0x (do dai them khong doi)
        x_end = e[r1] if (s[r1 + 1] - e[r1] >= MIN_KNOT and e[r1] - s[r1] >= MIN_SPAN) else s[r1 + 1]
        lo, hi, prev = 0.0, gmax, None
        for x, Gx in pts:
            if x <= xa + 1e-9:
                continue
            if x > x_end + 1e-9:
                break
            while True:
                dx = x - xa
                nlo, nhi = max(lo, (Gx - late - ca) / dx), min(hi, (Gx - ca) / dx)
                if nlo <= nhi + 1e-9:
                    lo, hi, prev = nlo, nhi, (x, Gx)
                    break
                if prev is None:                           # khong the khop (hiem): cho di tiep voi toc do gan nhat
                    g = min(max((Gx - late - ca) / dx, 0.0), gmax)
                    if g > 1e-6:
                        blocks.append(dict(A=xa, B=x, f=1.0 + g, ext=g * dx, clamped=True))
                    ca += g * dx
                    xa = x
                    lo, hi, prev = 0.0, gmax, None
                    break
                close(prev[0], prev[1], lo, hi)
                lo, hi, prev = 0.0, gmax, None
        if prev is not None:
            close(prev[0], prev[1], lo, hi)
    for b in blocks:                                       # cac cau nam trong doan (theo moc bat dau)
        b["i"] = bisect.bisect_left(s, b["A"] - 1e-9)
        b["j"] = max(b["i"], bisect.bisect_left(s, b["B"] - 1e-9) - 1)
        b["i"] = min(b["i"], n - 1)
        b["j"] = min(b["j"], n - 1)
    return blocks, len(over)


def _settle(cues):
    """Gia tri vs / ve da co -> khong cho hai doan chong len nhau (sua tai cho)."""
    prev_end = 0.0
    for c in cues:
        c["vs"] = max(c["vs"], prev_end)
        if c["ve"] - c["vs"] < MIN_SPAN:
            c["vs"], c["ve"], c["snapped"] = c["cue_start"], max(c["cue_end"], c["cue_start"] + MIN_SPAN), False
            c["vs"] = max(c["vs"], prev_end)
        prev_end = c["ve"] if c["ve"] > c["vs"] else prev_end
    for i in range(len(cues) - 1):
        if cues[i]["ve"] > cues[i + 1]["vs"]:
            cues[i]["ve"] = max(cues[i + 1]["vs"], cues[i]["vs"])


def wave_chunks(cues, need, t_lo, t_hi):
    """Cac khoang thoi gian tren timeline can doc song am: quanh cac cau trong `need`, gop khoang gan nhau, cat khoang dai thanh manh <= WAVE_CHUNK (chong nhau 0.2s de khong ho khung)."""
    wins = sorted((max(t_lo, cues[k]["cue_start"] - WAVE_PAD), min(t_hi, cues[k]["cue_end"] + WAVE_PAD)) for k in need)
    merged = []
    for a, b in wins:
        if merged and a - merged[-1][1] <= WAVE_MERGE:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    out = []
    for a, b in merged:
        while b - a > WAVE_CHUNK * 1.25:
            out.append((a, a + WAVE_CHUNK + 0.2))
            a += WAVE_CHUNK
        out.append((a, b))
    return out


def wave_jobs(chunks, vsegs):
    """Moi manh -> cac viec doc (duong dan, giay bat dau trong file, giay doc, vi tri tren timeline, toc do), cat theo tung doan video."""
    vs = sorted(vsegs, key=lambda x: x[2])
    exist, out = {}, []
    for a, b in chunks:
        for (sg, m, ts, te, ss, v) in vs:
            if ts >= b:
                break
            if te <= a:
                continue
            x0, x1 = max(a, ts), min(b, te)
            if x1 - x0 < 0.2:
                continue
            path = m["path"]
            if path not in exist:
                exist[path] = os.path.isfile(path)
            if exist[path]:
                out.append((path, ss + (x0 - ts) * v, (x1 - x0) * v, x0, v))
    return out


def read_waves(jobs, tenv, cache, progress, cancel, budget):
    """Doc song am cho cac viec: nhieu ffmpeg CHAY SONG SONG, han chot `budget` giay. -> (so viec doc duoc, het gio?). Viec nao chua kip thi bo (diem cat o do lay theo moc SRT)."""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    deadline = time.time() + budget
    got, todo = 0, []
    for j in jobs:
        key = (j[0], round(j[1], 2), round(j[2], 2))
        env = cache.get(key)
        if env is not None:
            tenv.put(env, j[3], j[4])
            got += 1
        else:
            todo.append((key, j))
    if not todo:
        return got, False
    workers = max(1, min(WAVE_WORKERS, os.cpu_count() or 2, len(todo)))

    def work(item):
        key, j = item
        if cancel():
            raise audio.FFError("Đã dừng")
        if time.time() >= deadline:
            return key, j, None, False
        env = video_envelope(j[0], j[1], j[2], cancel, deadline)
        return key, j, env, True
    done = 0
    with ThreadPoolExecutor(workers) as ex:
        futs = [ex.submit(work, it) for it in todo]
        try:
            for f in as_completed(futs):
                key, j, env, full = f.result()
                done += 1
                if env is not None:
                    tenv.put(env, j[3], j[4])
                    got += 1
                    cache[key] = env                       # ca doan doc do (het gio): file draft con lai trong cung lan chay dung CHUNG ket qua -> cac file ra cung 1 ke hoach
                progress(5 + 40.0 * done / len(todo), "Đang đọc sóng âm của video… %d/%d" % (done, len(todo)))
        except BaseException:
            for f in futs:
                f.cancel()
            raise
    return got, time.time() >= deadline


def analyze(data, log=lambda s: None, progress=lambda p, t: None, cancel=lambda: False, env_cache=None, min_speed=None, late=None, budget=None, wave=True):
    """Phan tich project (khong ghi gi). -> plan dict. Nem AlignError neu khong lam duoc.
    min_speed: video cham nhat (mac dinh MIN_SPEED). late: giong duoc tre toi da bay nhieu giay so voi khung hinh (mac dinh LATE).
    wave: tim diem cat o cho YEN cua song am video. Chi doc song am QUANH cac cau can cat (khong doc ca video 7-8 gio), nhieu luong song song, toi da `budget` giay
    (mac dinh WAVE_BUDGET); phan chua kip / khong doc duoc thi diem cat = moc SRT."""
    t_start = time.time()
    ms = min(0.95, max(0.1, float(min_speed or MIN_SPEED)))
    late = LATE if late is None else max(0.0, float(late))
    idx = _index(data)
    track = find_tts_track(data)
    clips = read_clips(data, idx, track, log)
    cues = sorted(clips, key=lambda c: (c["cue_start"], c["pos"]))
    t_lo, t_hi = max(0.0, min(c["cue_start"] for c in cues) - 1.0), max(c["cue_end"] for c in cues) + 1.0
    for c in cues:
        c["vs"], c["ve"], c["snapped"] = c["cue_start"], c["cue_end"], False
    # --- so bo THEO MOC SRT (tuc thi): cau nao nam trong cac doan se bi cat thi moi can song am
    need, got, timed_out, nvid = [], 0, False, 0
    if wave and len(cues) >= 2:
        pre = [dict(c) for c in cues]
        _settle(pre)
        pre_blocks, _ = plan_blocks(pre, ms, late)
        sel = set()
        for b in pre_blocks:
            sel.update(range(max(0, b["i"] - 1), min(len(cues), b["j"] + 2)))
        need = sorted(sel)
    vsegs = video_segments(data, idx) if need else []
    tenv = None
    if need and vsegs:
        progress(5, "Đang đọc sóng âm quanh %d câu cần cắt…" % len(need))
        jobs = wave_jobs(wave_chunks(cues, need, t_lo, t_hi), vsegs)
        nvid = len(jobs)
        if jobs:
            tenv = TimelineEnv(t_hi + 2.0)
            got, timed_out = read_waves(jobs, tenv, env_cache if env_cache is not None else {}, progress, cancel, WAVE_BUDGET if budget is None else float(budget))
    if need and not got:
        log("⚠ Không đọc được âm thanh của video (không có tiếng / thiếu file video / thiếu ffmpeg) — dùng đúng mốc SRT làm điểm cắt.")
    if timed_out:
        log("⚠ Quá %.0f giây vẫn chưa đọc hết sóng âm (ổ đĩa / mạng chậm?) — phần chưa đọc được cắt đúng mốc SRT (vẫn khớp, chỉ không dò chỗ yên)." % WAVE_BUDGET)
    # --- diem cat theo song am (chi cac cau can cat)
    progress(50, "Đang tìm điểm cắt theo sóng âm…")
    low = 0
    if got and tenv is not None:
        env = tenv.v
        for k in need:
            c = cues[k]
            vs, ve, ok = refine_cue(env, c["cue_start"], c["cue_end"])
            c["vs"], c["ve"], c["snapped"] = vs, ve, ok
            low += 0 if ok else 1
    else:
        low = len(need)
    _settle(cues)
    blocks, n_over = plan_blocks(cues, ms, late)
    stretches = [(b["A"], b["B"], (b["B"] - b["A"]) * b["f"]) for b in blocks]
    A = [int(round(a * US)) for a, _, _ in stretches]
    B = [int(round(b * US)) for _, b, _ in stretches]
    NL = [int(round(n * US)) for _, _, n in stretches]
    tmap = TimeMap(A, B, NL)
    for bi, b in enumerate(blocks):
        for k in range(b["i"], b["j"] + 1):
            cues[k]["blk"] = bi
    # --- vi tri moi cua tung cau audio (khong bao gio de len nhau; audio KHONG bi sua, chi doi cho)
    prev_end = -1e9
    over, max_late = 0, 0.0
    for c in cues:
        want = tmap(int(round(c["vs"] * US))) / US
        pos = max(want, prev_end + GAP)
        lat = pos - want
        c["late"] = lat
        max_late = max(max_late, lat)
        if lat > late + TOL + 0.05:
            over += 1
        c["new_pos"] = pos
        prev_end = pos + c["dur"]
    added = tmap.total / US
    return dict(track=track, cues=cues, tmap=tmap, stretches=stretches, blocks=blocks, stats=dict(
        cues=len(cues), overlap=n_over, stretched=len(blocks), in_blocks=sum(b["j"] - b["i"] + 1 for b in blocks), slowest=min([1.0 / b["f"] for b in blocks] or [1.0]), added=added,
        clamped=sum(1 for b in blocks if b["clamped"]), min_speed=ms, late=late, pushed=over, max_push=max_late, unsnapped=low, video_audio=bool(got) or not need,
        wave_cues=len(need), wave_ok=len(need) - low, wave_timeout=timed_out, wave_jobs=nvid, secs=time.time() - t_start))


class TimeMap:
    """Ham doi thoi gian cu -> moi (micro giay) sau khi keo dan cac doan [a, b] thanh do dai nl."""

    def __init__(self, A, B, NL):
        self.A, self.B, self.NL = list(A), list(B), list(NL)
        self.D = [n - (b - a) for a, b, n in zip(A, B, NL)]
        self.cum, s = [], 0
        for d in self.D:
            self.cum.append(s)
            s += d
        self.total = s

    def __call__(self, t):
        k = bisect.bisect_right(self.A, t) - 1
        if k < 0:
            return t
        if t >= self.B[k]:
            return t + self.cum[k] + self.D[k]
        return self.A[k] + self.cum[k] + (t - self.A[k]) * self.NL[k] / (self.B[k] - self.A[k])

    def inside(self, p0, p1):
        """Chi so doan keo chua [p0, p1] (hoac -1)."""
        k = bisect.bisect_right(self.A, p0) - 1
        return k if k >= 0 and p0 >= self.A[k] and p1 <= self.B[k] else -1


# ------------------------------------------------------------------ ap dung vao JSON
def _new_id():
    return uuid.uuid4().hex


def _clone_refs(data, idx, seg, first):
    """Ban sao cac vat lieu phu (toc do, canvas, am thanh...) cua doan video cho mot manh moi; tra ve danh sach id moi."""
    refs = []
    for rid in seg.get("extra_material_refs") or []:
        name, m = idx.get(rid, (None, None))
        if m is None:
            continue
        if not first and name in ("material_animations",):                 # hieu ung vao chi o manh dau
            continue
        nm = copy.deepcopy(m)
        nm["id"] = _new_id()
        data["materials"][name].append(nm)
        idx[nm["id"]] = (name, nm)
        refs.append(nm["id"])
    return refs


def _set_speed(data, idx, seg, speed):
    seg["speed"] = speed
    for rid in seg.get("extra_material_refs") or []:
        name, m = idx.get(rid, (None, None))
        if name == "speeds":
            m["speed"] = speed
            m["mode"] = 0
            m["curve_speed"] = None
            return
    nm = {"curve_speed": None, "id": _new_id(), "mode": 0, "speed": speed, "type": "speed"}
    data["materials"].setdefault("speeds", []).append(nm)
    idx[nm["id"]] = ("speeds", nm)
    seg.setdefault("extra_material_refs", []).append(nm["id"])


def _retime_video(data, idx, track, tmap):
    """Cat doan video tai cac diem keo roi dat toc do cho tung manh; cac phan con lai chi doi cho."""
    out, cuts, kfw = [], 0, 0
    for seg in track["segments"]:
        tr = seg["target_timerange"]
        ts, te = tr["start"], tr["start"] + tr["duration"]
        src = seg.get("source_timerange")
        m = idx.get(seg.get("material_id"), (None, {}))[1]
        if not src or m.get("type") not in (None, "video"):
            ns, ne = int(round(tmap(ts))), int(round(tmap(te)))
            tr["start"], tr["duration"] = ns, max(1, ne - ns)
            out.append(seg)
            continue
        v = float(seg.get("speed") or 1.0)
        bps = {ts, te}
        for arr in (tmap.A, tmap.B):                                              # chi cac diem keo nam GIUA doan nay (bisect; truoc day duyet het moi doan x moi diem keo)
            bps.update(arr[bisect.bisect_right(arr, ts):bisect.bisect_left(arr, te)])
        bps = sorted(bps)
        if len(bps) == 2 and tmap.inside(ts, te) < 0 and tmap(ts) == ts and tmap(te) == te:
            out.append(seg)                                                       # khong dinh gi: giu nguyen
            continue
        base_src = src["start"]
        starts = [int(round(tmap(p))) for p in bps]
        pieces = []
        for j, (p0, p1) in enumerate(zip(bps[:-1], bps[1:])):
            n0, n1 = starts[j], starts[j + 1]
            pieces.append((p0, p1, n0, max(1, n1 - n0)))
        for j, (p0, p1, n0, nd) in enumerate(pieces):
            first, last = j == 0, j == len(pieces) - 1
            if first:
                s = seg
            else:
                s = copy.deepcopy(seg)
                s["id"] = _new_id()
                s["extra_material_refs"] = _clone_refs(data, idx, seg, False)
                if s.get("common_keyframes") or s.get("keyframe_refs"):
                    kfw += 1
                s["common_keyframes"], s["keyframe_refs"] = [], []
            s_src_start = int(round(base_src + (p0 - ts) * v))
            s_src_dur = max(1, int(round((p1 - p0) * v)))
            s["target_timerange"] = {"start": n0, "duration": nd}
            s["source_timerange"] = {"start": s_src_start, "duration": s_src_dur}
            stretched = tmap.inside(p0, p1) >= 0
            _set_speed(data, idx, s, (s_src_dur / nd) if stretched else v)
            if not last and not first:
                pass
            out.append(s)
        if len(pieces) > 1:
            cuts += len(pieces) - 1
    track["segments"] = out
    return cuts, kfw


def is_cover_track(tr):
    """Track blur che sub cu do tool tao (TTS_..._che): MOT thanh lien, khong cat theo video."""
    n = tr.get("name") or ""
    return tr.get("type") in ("video", "effect") and n.startswith("TTS_") and n.endswith("_che")


def _stretch_bar(data, idx, track, tmap):
    """Thanh che sub cu: KHONG cat. Chi dat lai diem dau / diem cuoi theo ban do thoi gian roi doi toc do de van chay het nguon -> thanh van la mot khoi lien, keo dai theo video."""
    for seg in track["segments"]:
        tr = seg["target_timerange"]
        ts, te = tr["start"], tr["start"] + tr["duration"]
        ns, ne = int(round(tmap(ts))), int(round(tmap(te)))
        nd = max(1, ne - ns)
        sd = int((seg.get("source_timerange") or {}).get("duration") or 0)
        tr["start"], tr["duration"] = ns, nd
        if sd > 0:
            _set_speed(data, idx, seg, max(0.1, min(100.0, sd / float(nd))))


def _follow_audio(tr, plan, tmap):
    """Phu de do tool chen (track TTS_..._phude): moi dong chu bat dau DUNG luc audio cua cau do bat dau (vi tri moi sau can chinh), khong con chay truoc giong / hinh.
    Truoc day chu chi doi theo ban do thoi gian cua VIDEO (tmap(moc SRT)) nen khi diem cat bi doi sang cho yen cua song am (hoac audio bi day lui) thi chu som hon giong.
    Chu ket thuc luc nao muon hon: cuoi khung cu (da qua tmap) hoac het audio; khong de len dong sau. Dong khong khop cau nao (nguoi dung tu them / sua) thi chi doi theo tmap.
    -> so dong da dua ve theo audio."""
    segs = tr.get("segments") or []
    if not segs:
        return 0
    order = sorted(range(len(segs)), key=lambda i: segs[i]["target_timerange"]["start"])
    starts = [segs[i]["target_timerange"]["start"] for i in order]
    taken, new = set(), {}
    for c in plan["cues"]:
        for key in (c.get("cue_start"), c.get("pos")):
            if key is None:
                continue
            t = int(round(key * US))
            k = bisect.bisect_left(starts, t - 2000)
            hit = None
            while k < len(starts) and starts[k] <= t + 2000:
                if order[k] not in taken:
                    hit = order[k]
                    break
                k += 1
            if hit is not None:
                taken.add(hit)
                new[hit] = c
                break
    out = []
    for i, sg in enumerate(segs):
        t = sg["target_timerange"]
        ts, te = t["start"], t["start"] + t["duration"]
        c = new.get(i)
        if c is not None:
            ns = int(round(c["new_pos"] * US))
            ne = max(int(round(tmap(te))), ns + int(round(c["dur"] * US)))
        else:
            ns, ne = int(round(tmap(ts))), int(round(tmap(te)))
        out.append([ns, ne, sg])
    out.sort(key=lambda x: (x[0], x[1]))
    for a, b in zip(out, out[1:]):                                     # CapCut khong cho 2 dong chu chong len nhau trong 1 track
        if a[1] > b[0]:
            a[1] = max(a[0] + 1, b[0])
    for ns, ne, sg in out:
        sg["target_timerange"] = dict(sg["target_timerange"], start=ns, duration=max(1, ne - ns))
    return len(new)


def apply_plan(data, plan):
    """Sua noi dung project theo ke hoach. Tra ve thong ke."""
    idx = _index(data)
    tmap, track = plan["tmap"], plan["track"]
    cuts = kfw = 0
    new_pos = {id(c["seg"]): c["new_pos"] for c in plan["cues"]}
    sub_name = _lane_base(track.get("name")) + "_phude"                    # track phu de cua chinh dot chen giong nay (lay TRUOC khi them hau to _aligned)
    followed = 0
    lane_ids = {id(t) for t in (track.get("lanes") or [track])} | {track.get("id")}
    for tr in data.get("tracks", []):
        ty = tr.get("type")
        if id(tr) in lane_ids or tr.get("id") == track.get("id"):
            for s in tr["segments"]:
                p = new_pos.get(id(s))
                if p is not None:
                    s["target_timerange"]["start"] = int(round(p * US))
            tr["name"] = (tr.get("name") or "TTS_CapCut") + MARK
        elif is_cover_track(tr):
            _stretch_bar(data, idx, tr, tmap)
        elif ty == "video":
            c, k = _retime_video(data, idx, tr, tmap)
            cuts += c
            kfw += k
        elif ty == "text" and (tr.get("name") or "") == sub_name:
            followed += _follow_audio(tr, plan, tmap)
        elif ty in TRACKS_MAP:
            for s in tr.get("segments", []):
                t = s["target_timerange"]
                ns, ne = int(round(tmap(t["start"]))), int(round(tmap(t["start"] + t["duration"])))
                t["start"], t["duration"] = ns, max(1, ne - ns)
    end = 0
    for tr in data.get("tracks", []):
        for s in tr.get("segments", []):
            end = max(end, s["target_timerange"]["start"] + s["target_timerange"]["duration"])
    data["duration"] = max(end, 0)
    return dict(cuts=cuts, keyframe_warn=kfw, text_followed=followed)


def set_main_speed(data, speed):
    """Dat toc do `speed` (x, TUYET DOI — nhu o «Toc do» cua CapCut: 0.8 = chay 0.8x) cho cac doan video cua track hinh CHINH. Ngay tren JSON, khong dung vao tep video.
    Cac doan doi do dai (do dai tren timeline = do dai nguon / toc do), doan sau doi cho theo (khoang trong giu nguyen); chu / nhan dan / hieu ung / lop che
    / video chong di theo hinh (cung ban do thoi gian voi tu can chinh). Doan da dung toc do nay thi bo qua → chay lai khong nhan doi.
    -> dict(segments=so doan da doi, changed, added=giay timeline dai them (am = ngan lai))."""
    speed = max(0.1, min(100.0, float(speed)))
    idx = _index(data)
    A, B, NL, n = [], [], [], 0
    for seg, m, ts, te, ss, v in sorted(video_segments(data, idx), key=lambda x: x[2]):
        if abs(v - speed) < 0.0005:
            continue
        a, b = int(round(ts * US)), int(round(te * US))
        if b <= a or (A and a < B[-1]):
            continue                                                             # doan chong len nhau tren cung track: bo qua doan sau (khong lam vo project)
        A.append(a)
        B.append(b)
        NL.append(max(1, int(round((b - a) * v / speed))))
        n += 1
    if not n:
        return dict(segments=0, changed=False, added=0.0)
    tmap = TimeMap(A, B, NL)
    for tr in data.get("tracks", []):
        ty = tr.get("type")
        if is_cover_track(tr):
            _stretch_bar(data, idx, tr, tmap)
        elif ty == "video":
            _retime_video(data, idx, tr, tmap)
        elif ty in TRACKS_MAP:
            for s in tr.get("segments", []):
                t = s["target_timerange"]
                ns, ne = int(round(tmap(t["start"]))), int(round(tmap(t["start"] + t["duration"])))
                t["start"], t["duration"] = ns, max(1, ne - ns)
    old = int(data.get("duration") or 0)
    end = 0
    for tr in data.get("tracks", []):
        for s in tr.get("segments", []):
            end = max(end, s["target_timerange"]["start"] + s["target_timerange"]["duration"])
    data["duration"] = max(end, 0)
    return dict(segments=n, changed=True, added=(data["duration"] - old) / float(US))


# ------------------------------------------------------------------ chay tren project that
def _tc(t):
    t = max(0.0, t)
    return "%d:%02d.%d" % (int(t // 60), int(t % 60), int((t * 10) % 10))


def describe(plan, limit=25):
    st = plan["stats"]
    cues = plan["cues"]
    lines = []
    for bi, b in enumerate(plan["blocks"]):
        c0, c1 = cues[b["i"]], cues[b["j"]]
        n0 = c0["n"] if c0["n"] is not None else b["i"] + 1
        n1 = c1["n"] if c1["n"] is not None else b["j"] + 1
        lines.append("Đoạn %d [%s]: %s (%d câu) → làm chậm video còn %.2fx (+%.1fs)" %
                     (bi + 1, _tc(b["A"]), ("câu %s" % n0) if b["i"] == b["j"] else ("câu %s–%s" % (n0, n1)), b["j"] - b["i"] + 1, 1.0 / b["f"], b["ext"]))
    if not plan["blocks"]:
        head = ["Phân tích %d câu: giọng đọc không lấn sang câu sau (quá %.1fs) — không cần cắt video." % (st["cues"], st["late"])]
    else:
        head = ["Phân tích %d câu: %d câu có giọng đọc lấn sang câu sau → làm chậm video ở %d đoạn (gồm %d câu, chậm nhất %.2fx), timeline dài thêm %.1f giây. Phần video còn lại giữ nguyên." %
                (st["cues"], st["overlap"], st["stretched"], st["in_blocks"], st["slowest"], st["added"])]
        head.append("Giọng đọc bắt đầu trễ tối đa %.1fs so với khung hình của câu." % max(st["max_push"], 0.0))
    if st["clamped"]:
        head.append("⚠ %d đoạn cần chậm hơn mức tối đa %.2fx nên video chỉ chậm %.2fx; %d câu bị trễ hơn mức cho phép %.1fs (audio được đẩy lùi để không đè nhau, tối đa %.1fs)." %
                    (st["clamped"], st["min_speed"], st["min_speed"], st["pushed"], st["late"], st["max_push"]))
    if st.get("wave_cues"):
        head.append("Dò điểm cắt theo sóng âm quanh %d câu cần cắt: %d câu cắt đúng chỗ yên, %d câu giữ mốc SRT%s (mất %.1f giây)." %
                    (st["wave_cues"], st["wave_ok"], st["unsnapped"], " (hết giờ đọc sóng âm hoặc nhạc nền / tiếng ồn lấn giọng)" if st["unsnapped"] else "", st.get("secs", 0.0)))
    if not st["video_audio"]:
        head.append("⚠ Không đọc được âm thanh của video: toàn bộ điểm cắt theo mốc SRT.")
    return head, lines[:limit] + (["… và %d đoạn khác" % (len(lines) - limit)] if len(lines) > limit else [])


def run(project, log=lambda s: None, progress=lambda p, t: None, cancel=lambda: False, confirm=None, min_speed=None, late=None):
    """Tu can chinh project CapCut da chen TTS. confirm(text) -> bool (hoi truoc khi ghi). Tra ve dict(msg, changed).
    Giu khoa project: tac vu khac dang ghi project nay thi bao ProjectBusy (cac tac vu tren project KHAC van chay cung luc)."""
    import projects
    with projects.project_lock(project, wait=0, who="tu can chinh"):
        return _run(project, log, progress, cancel, confirm, min_speed, late)


def _run(project, log, progress, cancel, confirm, min_speed=None, late=None):
    import projects
    t0 = time.time()
    loaded = {}
    files = projects.content_files(project["path"], deep=True, keep=loaded)         # doc + parse MOT lan (project dai: vai chuc MB moi file)
    if not files:
        raise AlignError("Không đọc được file nội dung của project này (CapCut có thể đã mã hóa).")
    cache, results, stamp, asked = {}, [], time.strftime("%Y%m%d_%H%M%S"), False
    wave_end = None
    for f in files:
        data = loaded.pop(f, None) or _readjson(f)
        progress(2, "Đang phân tích project…")
        if wave_end is None:
            wave_end = time.time() + WAVE_BUDGET                      # MOT han chot chung cho ca project (3 file draft khong duoc moi file 12s)
        plan = analyze(data, log, progress, cancel, cache, min_speed, late, budget=max(0.0, wave_end - time.time()))
        head, lines = describe(plan)
        for h in head + lines:
            log(h)
        if not plan["stretches"] and all(abs(c["new_pos"] - c["pos"]) < 0.02 for c in plan["cues"]):
            results.append("Không có câu nào đọc lấn sang câu sau — không cần căn chỉnh.")
            continue
        if confirm is not None and not asked:                          # (app khong truyen confirm: bam la lam luon, khong hoi) - neu co thi chi hoi 1 lan cho ca project
            asked = True
            body = "\n".join(head + [""] + lines[:12])
            if not confirm(body + "\n\nNội dung project sẽ được ghi đè (có sao lưu %s*). Hãy đóng CapCut trước.\nTiếp tục căn chỉnh?" % appinfo.BAK_TAG):
                return dict(msg="Đã hủy — project không bị thay đổi.", changed=False, cancelled=True)
        progress(80, "Đang cắt & chỉnh tốc độ video…")
        bak = projects.backup_file(f, stamp)
        info = apply_plan(data, plan)
        tmpf = f + appinfo.TMP_TAG
        with open(tmpf, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, ensure_ascii=False))             # dumps + 1 lan ghi: nhanh hon json.dump (ghi tung manh nho) nhieu lan voi project dai
        os.replace(tmpf, f)
        try:
            projects.add_undo(project, f, bak)                       # de nut 'Xoa text & audio TTS' tra video ve nhu cu
        except Exception as e:
            log("Không ghi được thông tin hoàn tác: %s" % e)
        st = plan["stats"]
        results.append("Đã căn chỉnh %s: làm chậm %d đoạn video (%d câu, chậm nhất %.2fx), cắt %d chỗ, timeline dài thêm %.1fs. Âm lượng video và audio TTS giữ nguyên.%s Sao lưu: %s" %
                       (os.path.relpath(f, project["path"]), st["stretched"], st["in_blocks"], st["slowest"], info["cuts"], st["added"],
                        (" Phụ đề: %d dòng bắt đầu đúng lúc giọng đọc bắt đầu." % info["text_followed"]) if info.get("text_followed") else "", os.path.basename(bak)))
        results.extend(h for h in head if h.startswith("Dò điểm cắt") or h.startswith("⚠ Không đọc được âm thanh") or h.startswith("⚠ %d đoạn cần chậm" % st["clamped"]))       # do chinh xac hien ngay trong thong bao, khong chi o log
        if info["keyframe_warn"]:
            results.append("⚠ %d đoạn video có keyframe: chỉ giữ keyframe ở mảnh đầu của đoạn bị cắt." % info["keyframe_warn"])
    progress(100, "Xong")
    results.append("Xong trong %.1f giây." % (time.time() - t0))
    return dict(msg="\n".join(results), changed=any(r.startswith("Đã căn chỉnh") for r in results))
