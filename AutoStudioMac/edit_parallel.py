"""Xuat video SONG SONG: chia ban dung thanh vai khoang thoi gian, moi khoang mot lenh ffmpeg rieng (chay cung luc tren card do hoa NVENC / Quick Sync / AMF),
tron giong + lam tieng chay CUNG LUC o mot nhanh khac, roi ghep lai bang -c copy (khong nen lai hinh).

Vi sao nhanh hon: mot lenh ffmpeg duy nhat chi dung duoc 1-2 nhan CPU cho giai ma + che mo + chen chu (burn sub) + dua len card, nen card NVENC phai cho.
Chia 3 khoang thi 3 lenh chay cung luc; cac khoang doc lap nhau nen khong lech hinh: thoi gian cac lop (che mo, anh, phu de) giu nguyen tuyet doi,
dong hinh cua khoang duoc doi +a truoc khi chong lop roi ve 0 truoc khi ma hoa (xem edit_render.build, window=(a, b)).

Chi dung khi AN TOAN: card do hoa, ban dung dai, cac lop chi la chu / che mo / anh (ke ca nhan dan hieu ung va GIF / APNG dong: chung co dong ho rieng nen moi khoang tua
thang toi dung nhip, xem edit_render.anim_image), ca video chong khi khong lay tieng cua no; khong co doan duoi keo dai qua video, du o dia cho tep tam. Loi o bat ky buoc nao -> edit_render.render tu quay ve cach cu (mot lenh).
Khong import tkinter."""
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import wave
from pathlib import Path

import sys
import edit_render as R

HW = ("nvenc", "qsv", "amf")
MIN_DURATION = 60.                    # ngan hon thi khong dang chia (chi phi ghep + khoi dong)
SEG_MIN = 20.                         # moi khoang it nhat bay nhieu giay (video tu 1 phut tro len co du 3 khoang)
SIMPLE = {"text", "blur", "image", "video"}    # cac loai lop chia khoang duoc (anh dong / GIF / video chong: moi khoang tua toi dung vi tri, xem edit_render.build); video chong CO TIENG thi khong (xem layers_ok)
CHUNK_AT = 100                        # nhieu hon bay nhieu clip hinh thi MOT lenh ffmpeg khong chiu noi (mo het cung luc, dong lenh Windows <= ~32k ky tu) -> chia theo cum clip
CHUNK_CLIPS = 30                      # moi cum toi da bay nhieu clip


class ParallelFailed(RuntimeError):
    """Xuat song song khong thanh -> quay ve cach cu (mot lenh)."""


def layers_ok(p):
    """Cac lop chi la chu / che mo / anh (ke ca nhan dan co hieu ung va GIF / APNG dong: dong ho rieng cua chung chay lien tuc qua ranh gioi khoang, xem edit_render.anim_image) va khong co doan duoi keo dai qua video: cat o bat ky moc nao cung khong lech.
    Video chong (hinh trong hinh) chia duoc khi khong lay tieng cua no (mac dinh tat); bat tieng thi tieng cua no tron rieng -> xuat 2 buoc."""
    if R.length(p) - R.base_length(p) > .02:                     # co doan duoi keo dai qua video (tpad)
        return False
    for o in p.get("layers", []):
        if o.get("kind") not in SIMPLE:
            return False
        if o.get("kind") == "video" and o.get("audio") and (R.clamp(o.get("gain", 0), 0, 2) > .001 or R.KF.keyed(o, "gain")):
            return False
    return True


def eligible(p, opts):
    return bool(opts) and layers_ok(p)


def need_chunks(p, opts=None, ff=None):
    """Ban dung co nhieu clip hinh hon gioi han mot lenh -> bat buoc xuat theo cum clip. Co `ff`: gioi han con tuy RAM con trong + loai nguon
    (mot lenh mo het clip cung luc: 60 clip AV1 4K can hang chuc GB), nguoi dung tu dat chunk_at thi giu nguyen."""
    n = len(p.get("clips", []))
    cap = int((opts or {}).get("chunk_at") or 0)
    if cap:
        return n > cap
    if ff is not None and n > MIN_PER * 2:
        ram = ram_gb()
        if ram:
            try:
                cost = source_cost_mb(ff, p)
                cap = int(min(ram[1], ram[0] * .75) * 1024 * RAM_SHARE / cost)
            except Exception:
                cap = 0
    return n > (min(CHUNK_AT, max(MIN_PER * 2, cap)) if cap else CHUNK_AT)


def clip_windows(p, per=CHUNK_CLIPS):
    """Cac khoang [a, b) cat DUNG tai ranh gioi clip, moi khoang toi da `per` clip. Thoi gian cong don y het edit_render.slice_clips nen khong clip nao bi cat doi."""
    out, pos, first, count = [], 0., 0., 0
    for c in p.get("clips", []):
        if count == 0:
            first = pos
        pos = pos + R.amount(c)
        count += 1
        if count >= per:
            out.append((first, pos))
            count = 0
    if count:
        out.append((first, pos))
    return out


def auto_jobs(enc, cores=None):
    """«Tu dong theo may»: so lenh chay CUNG LUC, THAP NHAT 3, CAO NHAT 6 (card do hoa). Card NVIDIA thi them lenh theo so luong CPU (moi lenh van giai ma hinh + chen chu bang CPU nen may nhieu
    nhan chay nhieu lenh hon moi no card): duoi 16 luong -> 3, 16 -> 4, 24 -> 5, 32 tro len -> 6. Intel Quick Sync / AMD AMF chi mot bo ma hoa tren chip nen giu 3. CPU thuan: 1.
    Con bi han che boi: so phien ma hoa that cua card (edit_parallel.safe_jobs thu that), do dai video (moi khoang >= SEG_MIN giay) va o dia."""
    if enc not in HW:
        return 1
    cores = cores or os.cpu_count() or 2
    if enc == "nvenc":
        return 6 if cores >= 32 else 5 if cores >= 24 else 4 if cores >= 16 else 3
    return 3


def chunk_jobs(enc, cores=None):
    """So lenh chay cung luc khi xuat theo cum clip (xem auto_jobs)."""
    return auto_jobs(enc, cores)


MIN_PER = 3                            # moi cum it nhat bay nhieu clip (it hon thi mat nhieu thoi gian khoi dong lenh)
RAM_SHARE = .6                         # chi dung toi ngan nay RAM con trong cho cac lenh xuat (phan con lai cho he thong va app khac, vd. SmartCut dang chay)
_costs = {}                            # duong dan -> (mtime, size, RAM MB uoc tinh cho mot dau vao)
DECODE_TROUBLE = ("cannot allocate memory", "error submitting packet to decoder", "error while decoding", "invalid data found when processing input")


def ram_gb():
    """(tong, con trong) GB cua may; None neu khong doc duoc."""
    try:
        if os.name == "nt":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return None
            return m.ullTotalPhys / 2.0 ** 30, m.ullAvailPhys / 2.0 ** 30
        if sys.platform == "darwin":
            import osx
            v = osx.mem_gb()
            return (float(v[0]), float(v[1])) if v else None
        vals = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, _, v = line.partition(":")
                vals[k] = int(v.split()[0])
        return vals["MemTotal"] / 2.0 ** 20, vals["MemAvailable"] / 2.0 ** 20
    except Exception:
        return None


def input_cost_mb(info):
    """RAM uoc tinh (MB) cho MOT dau vao dang mo: bo giai ma giu nhieu khung + bo loc. AV1 / VP9 giu nhieu khung nhat; 10 bit va 4K gap bay lan.
    Do that bang ffmpeg + dav1d: 4K 10 bit ~210 MB moi dau vao, 1080p 8 bit ~35 MB (1 luong giai ma) den ~70 MB (nhieu luong)."""
    w, h = (info or {}).get("size") or (1920, 1080)
    frame = w * h * (3. if (info or {}).get("deep") else 1.5) / 2 ** 20
    held = 10 if str((info or {}).get("vcodec") or "") in ("av1", "vp9") else 7
    return frame * held + 30.


def source_cost_mb(ff, p, limit=8):
    """Chi phi RAM cao nhat trong cac tep nguon cua cac clip hinh (do toi da `limit` tep khac nhau; khong do duoc thi coi nhu 1080p)."""
    seen, worst = set(), input_cost_mb(None)
    for c in p.get("clips", []):
        path = c.get("path")
        if c.get("gap") or not path or path in seen or Path(path).suffix.lower() in R.PICTURE:
            continue
        seen.add(path)
        if len(seen) > limit:
            break
        try:
            st = os.stat(path)
            key = (st.st_mtime, st.st_size)
            hit = _costs.get(path)
            if hit and hit[:2] == key:
                cost = hit[2]
            else:
                cost = input_cost_mb(R.probe(ff, path))
                _costs[path] = (*key, cost)
        except Exception:
            continue
        worst = max(worst, cost)
    return worst


def memory_plan(ff, p, jobs, ram=None, cost=None):
    """(so clip moi cum, so lenh chay cung luc) vua RAM con trong. Moi lenh mo `per` dau vao cung luc nen RAM ~ jobs * per * chi phi moi dau vao:
    truoc het giam cum (xuong MIN_PER), roi moi giam so lenh. Khong doc duoc RAM: giu mac dinh."""
    ram = ram if ram is not None else ram_gb()
    jobs = max(1, int(jobs))
    if not ram:
        return CHUNK_CLIPS, jobs
    cost = cost if cost is not None else source_cost_mb(ff, p)
    total, avail = ram
    budget = min(avail, total * .75) * 1024 * RAM_SHARE
    per = int(budget / jobs / cost)
    if per < MIN_PER:
        jobs = max(1, min(jobs, int(budget / (MIN_PER * cost))))
        per = int(budget / jobs / cost)
    return max(MIN_PER if budget >= MIN_PER * cost else 2, min(CHUNK_CLIPS, per)), jobs


def decode_trouble(text):
    """Loi giai ma / het RAM cua nguon (khong phai bo ma hoa tu choi): giam cum clip roi thu lai CHINH bo ma hoa nay co ich hon bo sang bo ma hoa khac."""
    low = str(text).lower()
    return any(k in low for k in DECODE_TROUBLE)


SAFE_JOBS = 3                          # xua nay card nao cung chay duoc 3 lenh NVENC cung luc: chi can thu khi muon nhieu hon
SESSION_CACHE_SEC = 600                # ket qua thu phien NVENC nho 10 phut (card / driver / app khac dang dung NVENC doi rat cham)
_sessions = {}                         # (ffmpeg, bo ma hoa) -> (luc thu, so phien chay duoc cung luc)
REFUSED = ("openencodesessionex", "out of memory", "no capable devices", "cannot init cuda", "initializeencoder failed", "incompatible client key",
           "nv_enc_err", "hardware is lacking required capabilities", "device is busy", "resource temporarily unavailable", "failed locking bitstream",
           "could not open encoder")
_PROBE_ENCODER = {"nvenc": "h264_nvenc", "qsv": "h264_qsv", "amf": "h264_amf"}
MAX_RETRIES = 5                        # card tu choi mo phien (dang bi chiem tam thoi, vd. tool khac dung GPU): cho roi thu lai CHI doan do, toi da ngan lan
MAX_OTHER_RETRIES = 2                  # loi khac cua bo ma hoa phan cung: thu lai it lan hon (loi that thi sang bo ma hoa ke tiep nhanh)
RETRY_DELAYS = (1.5, 4., 8., 15., 30.) # giay cho truoc moi lan thu lai (tang dan): GPU vua nha ra la chay duoc, khong bo ca lan xuat
_REASONS = (("out of memory", "card hết bộ nhớ"), ("openencodesessionex", "card từ chối mở thêm phiên mã hóa"), ("device is busy", "card đang bận"),
            ("resource temporarily unavailable", "card đang bận"), ("no capable devices", "không thấy card hỗ trợ"), ("cannot init cuda", "không khởi tạo được CUDA"),
            ("incompatible client key", "driver từ chối bộ mã hóa"), ("hardware is lacking required capabilities", "card thiếu tính năng cần thiết"),
            ("failed locking bitstream", "card lỗi giữa chừng"), ("could not open encoder", "không mở được bộ mã hóa"))


def refused_text(text):
    """Noi dung loi co dau hieu card tu choi / het phien ma hoa (xem REFUSED)?"""
    low = str(text).lower()
    return any(k in low for k in REFUSED)


def session_refused(job):
    """Lenh vua loi ngay luc khoi dong (chua ra duoc 1 giay nao) kem thong bao bo ma hoa tu choi mo them phien: card het so phien cung luc."""
    if job.sec >= 1.0:
        return False
    return refused_text(job.tail(2500))


def probe_sessions(ff, enc, want, spawn=None, seconds=2.5, now=time.monotonic, patience=40.):
    """Thu THAT xem card mo duoc bao nhieu phien ma hoa cung luc: mo `want` lenh ffmpeg nho cung luc (moi lenh ma hoa ~`seconds` giay theo thoi gian thuc de chung chay chong len nhau).
    Tra ve so lenh thanh cong (0..want); None neu khong thu duoc (khong biet). Nho ket qua `SESSION_CACHE_SEC` giay."""
    key = (str(ff), enc)
    hit = _sessions.get(key)
    if hit and now() - hit[0] < SESSION_CACHE_SEC and hit[1] is not None:
        return min(want, hit[1])                                  # da thu gan day: it nhat bang ay (muon biet them thi doi het han)
    codec = _PROBE_ENCODER.get(enc)
    if not codec or want < 1:
        return None
    spawn = spawn or (lambda cmd: subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=R.NOWIN))
    cmd = [ff, "-hide_banner", "-nostdin", "-loglevel", "error", "-re", "-f", "lavfi", "-i", "color=c=0x303030:s=1280x720:r=30:d=%g" % seconds, "-c:v", codec, "-f", "null", "-"]
    procs = []
    try:
        for _ in range(want):
            procs.append(spawn(cmd))
        ok = 0
        end = time.monotonic() + patience
        for pr in procs:
            try:
                rc = pr.wait(max(1., end - time.monotonic()))
            except Exception:
                rc = None
            if rc == 0:
                ok += 1
    except OSError:
        return None
    finally:
        for pr in procs:
            try:
                if pr.poll() is None:
                    pr.kill()
                pr.wait(3)
            except Exception:
                pass
            for f in (getattr(pr, "stderr", None),):
                try:
                    if f:
                        f.close()
                except Exception:
                    pass
    res = ok if ok > 0 else None                      # 0 thanh cong: coi nhu khong thu duoc (khong ket luan 'card khong dung duoc' chi vi buoc thu nay)
    _sessions[key] = (now(), res)
    return res


def safe_jobs(ff, enc, want, notify=None, spawn=None):
    """Giam `want` ve so phien ma hoa card cho phep THAT (chi thu khi want > SAFE_JOBS; <= SAFE_JOBS thi giu nguyen nhu truoc). Khong thu duoc -> toi da SAFE_JOBS."""
    if want <= SAFE_JOBS or enc != "nvenc":                    # chi NVENC co han muc phien theo driver; Quick Sync / AMF khong thu
        return want
    if notify:
        notify("Đang thử xem card chạy được mấy lệnh %s cùng lúc…" % enc.upper())
    got = probe_sessions(ff, enc, want, spawn=spawn)
    if got is None:
        return SAFE_JOBS
    return max(1, min(want, got))


def short_reason(text):
    """Ly do NGAN (tieng Viet) tu noi dung loi cua ffmpeg / bo ma hoa; khong nhan ra thi lay dong cuoi cua loi. De ghi log va bao tren thanh trang thai."""
    low = str(text).lower()
    for key, msg in _REASONS:
        if key in low:
            return msg
    lines = [x.strip() for x in str(text).splitlines() if x.strip()]
    return (lines[-1][:160] if lines else "không rõ lý do")


def _restart_refused(vjobs, k, jobs, retries, prog=None, hw=False, now=time.monotonic):
    """Lenh thu k vua loi: dat lai CHI lenh do de chay sau mot luc (cho tang dan RETRY_DELAYS) thay vi bo ca lan xuat.
    - Card tu choi mo phien (xem session_refused): thu lai toi MAX_RETRIES lan, va giam so lenh cung luc xuong so lenh dang chay duoc.
    - Loi khac cua bo ma hoa phan cung (hw=True): thu lai toi MAX_OTHER_RETRIES lan, giu so lenh cung luc.
    Tra ve so lenh cung luc moi, hoac None neu het luot thu lai / khong phai loi dang thu lai (nguoi goi se bo bo ma hoa nay)."""
    j = vjobs[k]
    n = retries.get(j.name, 0)
    refused = session_refused(j)
    if n >= (MAX_RETRIES if refused else MAX_OTHER_RETRIES if hw else 0):
        return None
    alive = sum(1 for x in vjobs if x is not j and x.proc is not None and x.poll() is None)
    new = max(1, alive if alive < jobs else jobs - 1) if (refused and jobs > 1) else max(1, jobs)
    retries[j.name] = n + 1
    j.close()
    nj = Job(j.cmd, j.cwd, j.name, j.total)
    nj.not_before = now() + RETRY_DELAYS[min(n, len(RETRY_DELAYS) - 1)]
    vjobs[k] = nj
    if prog is not None:
        prog.n = new
    return new


LOG_FILE = Path(os.path.expanduser("~")) / "SmartCutData" / "edit_export_log.txt"


def log_fallback(enc, why, path=None):
    """Ghi vao SmartCutData/edit_export_log.txt khi phai BO mot bo ma hoa (vd. NVENC -> CPU) kem ly do, de lan sau khong phai doan vi sao GPU khong chay."""
    path = Path(path or LOG_FILE)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        old = path.read_text(encoding="utf-8") if path.is_file() else ""
        text = old + "[%s] %s bị bỏ: %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), str(enc).upper(), str(why).replace("\n", " ")[:300])
        if len(text) > 120000:
            text = text[-100000:].split("\n", 1)[-1]
        path.write_text(text, encoding="utf-8")
    except OSError:
        pass


def _hms(sec):
    sec = int(round(sec))
    return "%d:%02d:%02d" % (sec // 3600, sec // 60 % 60, sec % 60)


def log_run(enc, jobs, dur, wall, vjobs, retries=None, cores=None, path=None, audio_timing=None):
    """Ghi tom tat lan xuat vao SmartCutData/edit_export_log.txt (de lan sau biet nut that la CPU, card hay o dia): so lenh, thoi gian, toc do tung lenh."""
    path = Path(path or LOG_FILE)
    sp = [x for x in (j.speed() for j in vjobs) if x]
    lines = ["[%s] %s ×%d · %s video · xong sau %s (%.1f× thời gian thật) · máy %d luồng CPU" % (time.strftime("%Y-%m-%d %H:%M:%S"), enc.upper(), jobs, _hms(dur), _hms(wall),
                                                                                            dur / max(.001, wall), cores or os.cpu_count() or 0)]
    if sp:
        lines.append("    tốc độ từng lệnh (×thời gian thật): thấp nhất %.1f · trung bình %.1f · cao nhất %.1f · %d lệnh" % (min(sp), sum(sp) / len(sp), max(sp), len(sp)))
    if retries:
        lines.append("    card từ chối mở thêm phiên: %d lần, đã giảm số lệnh cùng lúc" % sum(retries.values()))
    if audio_timing:
        lines.append("    làm tiếng: WAV %.1fs · chờ AAC sau WAV %.1fs · %s" % (
            audio_timing["pcm_sec"], audio_timing["aac_tail_sec"],
            "AAC chạy cùng WAV" if audio_timing["piped"] else "AAC chạy sau WAV"))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        old = path.read_text(encoding="utf-8") if path.is_file() else ""
        text = (old + "\n".join(lines) + "\n")
        if len(text) > 200000:
            text = text[-120000:]
            text = text[text.index("\n[") + 1:] if "\n[" in text else text
        path.write_text(text, encoding="utf-8")
    except OSError:
        pass
    return lines


def plan(p, opts, enc, cores=None, free=None):
    """So lenh chay song song (1 = khong chia). opts["jobs"] ep so lenh (de thu)."""
    opts = opts or {}
    forced = int(opts.get("jobs") or 0)
    if not eligible(p, opts):
        return 1
    dur = R.length(p)
    if forced:
        n = max(1, min(forced, int(dur // 2) or 1))
    else:
        if enc not in HW or dur < MIN_DURATION:
            return 1
        n = auto_jobs(enc, cores)
        n = min(n, int(dur // SEG_MIN))
    if n <= 1:
        return 1
    if free is not None:                                          # tep tam (cac khoang) + tep ghep = ~2 lan dung luong video
        need = R.est_size_mb(p, opts) * 2.2 * 1024 * 1024
        if free < need + (200 << 20):
            return 1
    return n


STALE_TEMP_SEC = 24 * 3600             # thu muc tam bo lai (app bi tat giua luc xuat) cu hon muc nay thi xoa


def clean_stale_temp(parent, now=time.time, max_age=STALE_TEMP_SEC):
    """Xoa cac thu muc tam `.autoedit-*` do CHINH Auto Studio tao ben canh tep xuat va bi bo lai (tat app / mat dien giua luc xuat: moi cai ngon vai chuc GB).
    Chi xoa thu muc cu hon `max_age` giay tinh tu lan ghi gan nhat o trong (lan xuat dang chay hay vua xong thi khong dung toi). Tra ve so thu muc da xoa; moi loi chi bo qua."""
    gone = 0
    try:
        dirs = [d for d in Path(parent).glob(".autoedit-*") if d.is_dir() and not d.is_symlink()]
    except OSError:
        return 0
    for d in dirs:
        try:
            newest = max([d.stat().st_mtime] + [f.stat().st_mtime for f in d.iterdir()])
            if now() - newest < max_age:
                continue
            shutil.rmtree(d, ignore_errors=True)
            gone += 0 if d.exists() else 1
        except OSError:
            continue
    return gone


def cleanup(folder):
    """Xoa cac tep tam cua lan xuat song song (de nhuong cho cach xuat cu khi phai quay lai)."""
    folder = Path(folder)
    for pat in ("seg*.mp4", "aud*.wav", "audio.m4a", "segs.txt", "auds.txt", "base*.mov", "bases.txt"):
        for f in folder.glob(pat):
            try:
                f.unlink()
            except OSError:
                pass


def bounds(dur, fps, n):
    """n khoang lien tiep [a, b) phu het [0, dur): moi ranh gioi nam dung tren mot khung hinh."""
    frames = int(round(dur * fps))
    cut = [int(round(frames * k / n)) for k in range(n + 1)]
    out = [(cut[k] / fps, cut[k + 1] / fps) for k in range(n)]
    out[-1] = (out[-1][0], dur)
    return [(a, b) for a, b in out if b - a > .001]


class _Either:
    def __init__(self, *events):
        self.events = [e for e in events if e is not None]

    def is_set(self):
        return any(e.is_set() for e in self.events)


class Job:
    """Mot lenh ffmpeg dang chay: doc `-progress pipe:1` de biet da xuat toi giay thu may, loi ghi vao tep log."""

    def __init__(self, cmd, cwd, name, total):
        self.cmd, self.cwd, self.name, self.total = cmd, Path(cwd), name, total
        self.sec = 0.
        self.proc = None
        self.log = None
        self.t = None
        self.t0 = self.t1 = None                                  # luc bat dau / luc thay xong (do toc do tung lenh)
        self.not_before = 0.                                      # lenh dat lai sau loi: khong chay truoc moc nay (cho card nha ra)

    def start(self):
        self.t0 = time.monotonic()
        self.log = open(self.cwd / ("log_%s.txt" % self.name), "w+b")
        self.proc = subprocess.Popen(self.cmd, cwd=self.cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=self.log, creationflags=R.NOWIN, text=True)
        self.t = threading.Thread(target=self._read, daemon=True)
        self.t.start()

    def _read(self):
        try:
            for row in self.proc.stdout:
                if row.startswith("out_time_us="):
                    try:
                        self.sec = max(self.sec, int(row[12:]) / 1e6)
                    except ValueError:
                        pass
        except (OSError, ValueError):
            pass

    def poll(self):
        if self.proc is None:
            return None
        rc = self.proc.poll()
        if rc is not None and self.t1 is None:
            self.t1 = time.monotonic()
        return rc

    def speed(self):
        """Toc do cua lenh nay: giay video lam duoc / giay that (x thoi gian that); None neu chua xong."""
        if self.t0 is None or self.t1 is None or self.t1 - self.t0 < .05:
            return None
        return self.total / (self.t1 - self.t0)

    def kill(self):
        if self.proc is not None and self.proc.poll() is None:
            try:
                self.proc.kill()
            except OSError:
                pass

    def close(self):
        if self.proc is not None:
            try:
                self.proc.wait(10)
            except Exception:
                pass
            if self.t is not None:
                self.t.join(2)
            try:
                self.proc.stdout.close()
            except Exception:
                pass
        if self.log is not None:
            try:
                self.log.close()
            except Exception:
                pass

    def tail(self, n=900):
        try:
            with open(self.cwd / ("log_%s.txt" % self.name), "rb") as f:
                return f.read()[-n:].decode("utf-8", "replace").strip()
        except OSError:
            return ""


class _Progress:
    """Gop tien do cac nhanh thanh MOT dong «Xuat NN% · NVENC ×3 · tron giong 40%» (thanh tien do cua Edit doc so % dau tien)."""

    def __init__(self, n, dur, audio_on, enc, notify, total=None):
        self.n, self.dur, self.audio_on, self.enc, self.notify = n, dur, audio_on, enc, notify
        self.total = total or n                                   # tong so khoang (nhieu hon n khi xuat theo cum clip: n lenh chay cung luc)
        self.fin = 0
        self.pre = 0.                                             # tron giong 0..1
        self.aud = 0.                                             # lam tieng 0..1
        self.stage = "pre"
        self.top = 0
        self.last = 0.
        self.lock = threading.Lock()

    def premix_msg(self, text):
        m = re.search(r"(\d{1,3})\s*%", str(text))
        if m:
            with self.lock:
                self.pre = min(1., int(m.group(1)) / 100)

    def flush(self, vsecs, aud_sec, force=False):
        now = time.monotonic()
        if not force and now - self.last < .4:
            return
        self.last = now
        vf = min(1., sum(vsecs) / max(.001, self.dur))
        with self.lock:
            if self.audio_on:
                if aud_sec is not None:
                    self.stage = "aud";self.aud = min(1., aud_sec / max(.001, self.dur))
                af = (self.pre * .6 + self.aud * .4) if self.stage == "pre" else (.6 + self.aud * .4)
                if self.stage == "done":
                    af = 1.
                pct = .88 * vf + .09 * af
                tail = "" if af >= .999 else (" · trộn giọng %d%%" % int(self.pre * 100) if self.stage == "pre" and self.pre > 0 else " · làm tiếng %d%%" % int(self.aud * 100))
            else:
                pct = .96 * vf
                tail = ""
        self.top = max(self.top, min(97, int(pct * 100)))
        part = " · đoạn %d/%d" % (min(self.total, self.fin + 1), self.total) if self.total > self.n else ""
        self.notify("Xuất %d%% · %s%s%s%s" % (self.top, self.enc.upper(), " ×%d" % self.n if self.n > 1 else "", part, tail))

    def audio_done(self):
        with self.lock:
            self.stage = "done"


def audio_job_limit(cores, video_done, encoder):
    """Limit simultaneous PCM jobs, not the FFmpeg filter thread count."""
    cap=min(5,max(1,cores//2))
    if video_done:return cap
    return min(cap,3) if encoder in HW else 1


# For long exports, begin the single AAC encoder while the independent PCM jobs
# are still running. The same WAVs go in the same timeline order, without
# touching any clip bounds or filters. Retain all WAVs until AAC succeeds so
# an unsupported WAV format or pipe failure can fall back to the old concat.
AUDIO_PIPE_MIN_WINDOWS = 20


class _AudioPipe:
    def __init__(self, ff, folder, kbps, count, gate):
        self.folder, self.count, self.gate = folder, count, gate
        self.ready = queue.Queue()
        self.proc = None
        self.error = None
        self.success = False
        self.log = open(folder/"aac-pipe.log", "wb")
        try:
            self.proc = subprocess.Popen(
                [ff, "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
                 "-f", "s16le", "-ar", "48000", "-ac", "2", "-i", "pipe:0",
                 "-c:a", "aac", "-b:a", f"{kbps}k", "audio-stream.m4a"],
                cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                stderr=self.log, creationflags=R.NOWIN,
            )
            self.thread = threading.Thread(target=self._feed, daemon=True)
            self.thread.start()
        except Exception:
            self.abort()
            raise

    def _feed(self):
        pending = set()
        try:
            for k in range(self.count):
                while k not in pending:
                    if self.gate.is_set() or self.proc.poll() is not None:
                        return
                    try:
                        pending.add(self.ready.get(timeout=.1))
                    except queue.Empty:
                        continue
                pending.remove(k)
                with wave.open(str(self.folder/f"aud{k}.wav"), "rb") as src:
                    if (src.getnchannels(), src.getsampwidth(), src.getframerate(),
                            src.getcomptype()) != (2, 2, 48000, "NONE"):
                        raise ValueError("WAV cần PCM stereo 48 kHz 16-bit.")
                    remaining = src.getnframes()
                    while remaining:
                        if self.gate.is_set():
                            return
                        n = min(remaining, 32768)
                        data = src.readframes(n)
                        if len(data) != n*4:
                            raise ValueError("WAV chưa đủ mẫu tiếng.")
                        self.proc.stdin.write(data)
                        remaining -= n
            self.proc.stdin.close()
            self.success = self.proc.wait() == 0
        except Exception as e:
            self.error = e
        finally:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait()
            if not self.proc.stdin.closed:
                try:self.proc.stdin.close()
                except OSError:pass

    def finish(self):
        while self.thread.is_alive():
            if self.gate.is_set():
                return False
            self.thread.join(.1)
        out = self.folder/"audio-stream.m4a"
        if self.success and out.is_file() and out.stat().st_size:
            os.replace(out, self.folder/"audio.m4a")
            return True
        return False

    def abort(self):
        # Killing the reader first also releases a worker blocked writing stdin.
        if self.proc is not None and self.proc.poll() is None:
            try:self.proc.kill()
            except OSError:pass
        if getattr(self, "thread", None) is not None and self.thread.ident is not None:
            self.thread.join(5)
        elif self.proc is not None:
            self.proc.wait()
            self.proc.stdin.close()
        self.log.close()


def render(ff, p, folder, out, enc, opts, notify, cancel, premixed, n, windows=None):
    """Xuat `p` thanh `out` bang cac lenh ffmpeg theo khoang roi ghep. n = so lenh chay CUNG LUC. windows=None: chia dung n khoang theo thoi gian (video dai);
    windows=[(a, b), ...]: cac khoang cho san (cum clip, xem clip_windows) — nhieu khoang hon n thi chay lan luot, ca phan tieng cung chia khoang (WAV roi ma hoa AAC mot lan).
    premixed(note, gate) -> du an da tron san giong (cache). Tra ve None; loi -> ParallelFailed (hoac ValueError / OSError cua buoc tron giong: loi do nguoi dung, giu nguyen de bao)."""
    folder = Path(folder)
    opts = opts or {}
    dur = R.length(p)
    fps = int(opts.get("fps") or p.get("fps", 30))
    audio_on = opts.get("audio") != "Không âm thanh"
    chunk = windows is not None
    segs = [(float(a), float(b)) for a, b in windows] if chunk else bounds(dur, fps, n)
    if not segs or (not chunk and len(segs) < 2):
        raise ParallelFailed("Ban dung qua ngan de chia.")
    jobs = max(1, min(int(n), len(segs)))
    prog = _Progress(jobs, dur, audio_on, enc, notify, total=len(segs))
    stop = threading.Event()
    gate = _Either(cancel, stop)
    vjobs, ajob, errs = [], [None], []
    retries = {}
    began = time.monotonic()
    apos = [None]                                                  # giay da lam xong cua phan tieng (None: chua bat dau)
    audio_state = {"done": not audio_on}

    for k, (a, b) in enumerate(segs):
        cmd = R.build(ff, p, folder, enc, folder / ("seg%d.mp4" % k), opts, part="video", window=(a, b), tag="_%d" % k)
        vjobs.append(Job(cmd, folder, "v%d" % k, b - a))

    def run_audio(cmd, name, total, base):
        j = Job(cmd, folder, name, total)
        ajob[0] = j
        j.start()
        try:
            while j.poll() is None:
                if gate.is_set():
                    j.kill()
                    return False
                apos[0] = base + j.sec
                time.sleep(.1)
            if j.poll() != 0:
                errs.append(ParallelFailed("Làm tiếng lỗi: " + j.tail()))
                return False
            apos[0] = base + total
            return True
        finally:
            j.close()

    def run_audio_windows(pr, on_ready=lambda k: None):
        # Independent PCM windows use exactly the old filters and timestamps.
        # Keep AAC as ONE continuous encode and concatenate in timeline order
        # regardless of the order in which individual PCM jobs finish.
        audio_jobs={}
        done={};next_job=0
        cores=os.cpu_count() or 2
        try:
            while len(done)<len(segs):
                if gate.is_set():return False
                for k,j in list(audio_jobs.items()):
                    rc=j.poll()
                    if rc is None:continue
                    if rc!=0:raise ParallelFailed("Làm tiếng lỗi: "+j.tail())
                    done[k]=j.total
                    j.close()
                    del audio_jobs[k]
                    on_ready(k)
                limit=audio_job_limit(cores,prog.fin==len(vjobs),enc)
                while next_job<len(segs) and len(audio_jobs)<limit:
                    k=next_job
                    a,b=segs[k]
                    cmd=R.build(ff,pr,folder,enc,folder/("aud%d.wav"%k),opts,part="audio",window=(a,b),tag="_a%d"%k)
                    j=Job(cmd,folder,"a%d"%k,b-a)
                    audio_jobs[k]=j
                    j.start()
                    next_job+=1
                apos[0]=sum(done.values())+sum(min(j.sec,j.total) for j in audio_jobs.values())
                if len(done)<len(segs):time.sleep(.08)
            return True
        finally:
            for j in audio_jobs.values():j.kill()
            for j in audio_jobs.values():j.close()

    def audio_branch():
        try:
            pr = premixed(prog.premix_msg, gate)
            if gate.is_set():
                return
            apos[0] = 0.
            if not chunk:
                if not run_audio(R.build(ff, pr, folder, enc, folder / "audio.m4a", opts, part="audio", tag="_a"), "a", dur, 0.):
                    return
            else:
                kb = re.search(r"(\d+)", opts.get("audio", "AAC 192 kbps"))
                bitrate = kb.group(1) if kb else 192
                stream = None
                encoded = False
                wav_start = time.monotonic()
                if len(segs) >= AUDIO_PIPE_MIN_WINDOWS and (os.cpu_count() or 2) >= 8:
                    try:
                        stream = _AudioPipe(ff, folder, bitrate, len(segs), gate)
                    except (OSError, RuntimeError):
                        pass
                try:
                    if not run_audio_windows(pr, stream.ready.put if stream else lambda _: None):
                        return
                    pcm_sec = time.monotonic() - wav_start
                    aac_start = time.monotonic()
                    if stream:
                        try:
                            encoded = stream.finish()
                        except OSError:
                            encoded = False
                finally:
                    if stream:
                        stream.abort()
                if gate.is_set():
                    return
                if not encoded:
                    (folder / "auds.txt").write_text("".join("file 'aud%d.wav'\n" % k for k in range(len(segs))), encoding="ascii")
                    cmd = [ff, "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "auds.txt",
                           "-c:a", "aac", "-b:a", "%sk" % bitrate, "-progress", "pipe:1", "audio.m4a"]
                    if not run_audio(cmd, "amux", dur, 0.):
                        return
                audio_state.update(pcm_sec=pcm_sec, aac_tail_sec=time.monotonic()-aac_start, piped=encoded)
                for k in range(len(segs)):                          # giai phong o dia: WAV tung khoang khong con can
                    try:
                        (folder / ("aud%d.wav" % k)).unlink()
                    except OSError:
                        pass
            prog.audio_done()
            audio_state["done"] = True
        except BaseException as e:                                # noqa: BLE001 - chuyen sang luong chinh
            errs.append(e)

    th = None
    try:
        if audio_on:
            th = threading.Thread(target=audio_branch, daemon=True)
            th.start()
        while True:
            if cancel and cancel.is_set():
                raise InterruptedError("Đã dừng xuất.")
            if errs:
                e = errs[0]
                if isinstance(e, (InterruptedError, ValueError, OSError, ParallelFailed)):
                    raise e
                raise ParallelFailed("%s: %s" % (type(e).__name__, e))
            running = 0
            jobs0 = jobs                                           # nhieu lenh bi tu choi CUNG LUC la mot su kien: tran = so lenh dang chay, khong tru them tung lenh
            for k, j in enumerate(vjobs):
                if j.proc is None:
                    continue
                rc = j.poll()
                if rc not in (None, 0):
                    cut = _restart_refused(vjobs, k, jobs0, retries, prog, hw=enc in HW)
                    if cut is None:
                        raise ParallelFailed("Khoảng %s lỗi (mã %s): %s" % (j.name, rc, j.tail()))
                    if cut < jobs:
                        jobs = cut
                        notify("Card chỉ cho %d lệnh %s chạy cùng lúc: giảm xuống ×%d rồi chạy tiếp." % (cut, enc.upper(), cut))
                    else:
                        notify("%s báo lỗi ở đoạn %s (%s): chờ vài giây rồi thử lại, lần %d/%d…" % (enc.upper(), j.name, short_reason(j.tail()), retries.get(j.name, 1), MAX_RETRIES))
                    continue
                if rc is None:
                    running += 1
                else:
                    j.sec = j.total
            tnow = time.monotonic()
            for j in vjobs:                                        # chay toi da `jobs` lenh cung luc, xong lenh nao thi mo lenh ke tiep
                if running >= jobs:
                    break
                if j.proc is None and tnow >= j.not_before:        # lenh dat lai sau loi: cho den han (card nha ra) roi moi chay
                    j.start()
                    running += 1
            prog.fin = sum(1 for j in vjobs if j.proc is not None and j.poll() == 0)
            prog.flush([j.sec for j in vjobs], apos[0])
            if prog.fin == len(vjobs) and audio_state["done"]:
                break
            time.sleep(.2)
        prog.top = max(prog.top, 97)
        notify("Xuất %d%% · %s · đang ghép các đoạn…" % (prog.top, enc.upper()))
        lst = folder / "segs.txt"
        lst.write_text("".join("file 'seg%d.mp4'\n" % k for k in range(len(segs))), encoding="ascii")
        mux = [ff, "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "segs.txt"]
        if audio_on:
            mux += ["-i", "audio.m4a"]
        mux += ["-map", "0:v"] + (["-map", "1:a"] if audio_on else []) + ["-c", "copy"]
        if str(opts.get("codec", "")).startswith("HEVC"):
            mux += ["-tag:v", "hvc1"]
        mux += ["-movflags", "+faststart", "-progress", "pipe:1", str(out)]
        mj = Job(mux, folder, "mux", dur)
        mj.start()
        try:
            while mj.poll() is None:
                if cancel and cancel.is_set():
                    raise InterruptedError("Đã dừng xuất.")
                time.sleep(.2)
            if mj.poll() != 0:
                raise ParallelFailed("Ghép đoạn lỗi: " + mj.tail())
        finally:
            mj.kill()
            mj.close()
        if not Path(out).is_file() or Path(out).stat().st_size <= 0:
            raise ParallelFailed("Tệp ghép rỗng.")
        info = R.probe(ff, out)
        if not info.get("size") or abs(info["dur"] - dur) > max(1., dur * .01):
            raise ParallelFailed("Thời lượng sau khi ghép %.1fs lệch dự kiến %.1fs." % (info.get("dur", 0), dur))
        log_run(enc, jobs, dur, time.monotonic() - began, vjobs, retries,
                audio_timing=audio_state if "pcm_sec" in audio_state else None)
    finally:
        stop.set()
        for j in [*vjobs, ajob[0]]:
            if j is not None:
                j.kill()
        for j in [*vjobs, ajob[0]]:
            if j is not None:
                j.close()
        if th is not None:
            th.join(15)


def render_base(ff, p, folder, enc, opts, notify, cancel, jobs, windows, floor_pct=45):
    """Hai buoc cho ban dung CO video chong / anh dong / GIF / doan duoi (khong cat doi duoc theo khoang): buoc 1 ghep CHI cac clip hinh + tieng clip thanh mot
    tep trung gian (H.264 chat luong cao + PCM, chia theo cum clip, `jobs` lenh chay cung luc); buoc 2 do edit_render.render lam nhu cu voi MOT clip duy nhat
    (moi lop, giong, hieu ung ap dung dung nhu mot lenh). Tra ve (duong dan tep, thoi luong that). Tien do 0..floor_pct%."""
    folder = Path(folder)
    p0 = dict(p, layers=[], audio=[])
    o1 = dict(opts or {}, inter=True)
    segs = [(float(a), float(b)) for a, b in windows]
    if not segs:
        raise ParallelFailed("Khong co clip de ghep.")
    total = sum(b - a for a, b in segs)
    vjobs = []
    for k, (a, b) in enumerate(segs):
        cmd = R.build(ff, p0, folder, enc, folder / ("base%d.mov" % k), o1, part="all", window=(a, b), tag="_b%d" % k)
        vjobs.append(Job(cmd, folder, "b%d" % k, b - a))
    jobs = max(1, min(int(jobs), len(segs)))
    retries = {}
    last = 0.
    try:
        while True:
            if cancel and cancel.is_set():
                raise InterruptedError("Đã dừng xuất.")
            running = 0
            jobs0 = jobs
            for k, j in enumerate(vjobs):
                if j.proc is None:
                    continue
                rc = j.poll()
                if rc not in (None, 0):
                    cut = _restart_refused(vjobs, k, jobs0, retries, hw=enc in HW)
                    if cut is None:
                        raise ParallelFailed("Dựng hình đoạn %s lỗi (mã %s): %s" % (j.name, rc, j.tail()))
                    if cut < jobs:
                        jobs = cut
                        notify("Card chỉ cho %d lệnh %s chạy cùng lúc: giảm xuống ×%d rồi chạy tiếp." % (cut, enc.upper(), cut))
                    continue
                if rc is None:
                    running += 1
                else:
                    j.sec = j.total
            tnow = time.monotonic()
            for j in vjobs:
                if running >= jobs:
                    break
                if j.proc is None and tnow >= j.not_before:
                    j.start()
                    running += 1
            fin = sum(1 for j in vjobs if j.proc is not None and j.poll() == 0)
            now = time.monotonic()
            if now - last >= .4:
                last = now
                frac = min(1., sum(j.sec for j in vjobs) / max(.001, total))
                notify("Xuất %d%% · %s · dựng hình đoạn %d/%d" % (int(frac * floor_pct), enc.upper(), min(len(vjobs), fin + 1), len(vjobs)))
            if fin == len(vjobs):
                break
            time.sleep(.2)
        lst = folder / "bases.txt"
        lst.write_text("".join("file 'base%d.mov'\n" % k for k in range(len(segs))), encoding="ascii")
        out = folder / "base.mov"
        mux = [ff, "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "bases.txt", "-c", "copy", "-progress", "pipe:1", str(out)]
        mj = Job(mux, folder, "basemux", total)
        mj.start()
        try:
            while mj.poll() is None:
                if cancel and cancel.is_set():
                    raise InterruptedError("Đã dừng xuất.")
                time.sleep(.2)
            if mj.poll() != 0:
                raise ParallelFailed("Ghép tệp trung gian lỗi: " + mj.tail())
        finally:
            mj.kill()
            mj.close()
        info = R.probe(ff, out)
        if not info.get("size") or abs(info["dur"] - total) > max(1., total * .01):
            raise ParallelFailed("Tệp trung gian dài %.1fs, lệch dự kiến %.1fs." % (info.get("dur", 0), total))
        for k in range(len(segs)):                                   # giai phong o dia: cac doan khong con can
            try:
                (folder / ("base%d.mov" % k)).unlink()
            except OSError:
                pass
        return out, info["dur"]
    finally:
        for j in vjobs:
            j.kill()
        for j in vjobs:
            j.close()
