"""Xuat video SONG SONG: chia ban dung thanh vai khoang thoi gian, moi khoang mot lenh ffmpeg rieng (chay cung luc tren card do hoa NVENC / Quick Sync / AMF),
tron giong + lam tieng chay CUNG LUC o mot nhanh khac, roi ghep lai bang -c copy (khong nen lai hinh).

Vi sao nhanh hon: mot lenh ffmpeg duy nhat chi dung duoc 1-2 nhan CPU cho giai ma + che mo + chen chu (burn sub) + dua len card, nen card NVENC phai cho.
Chia 3 khoang thi 3 lenh chay cung luc; cac khoang doc lap nhau nen khong lech hinh: thoi gian cac lop (che mo, anh, phu de) giu nguyen tuyet doi,
dong hinh cua khoang duoc doi +a truoc khi chong lop roi ve 0 truoc khi ma hoa (xem edit_render.build, window=(a, b)).

Chi dung khi AN TOAN: card do hoa, ban dung dai, cac lop chi la chu / che mo / anh tinh (khong hieu ung dong, GIF, video chong — chung co trang thai theo thoi gian
nen cat giua se bi lech nhip), khong co doan duoi keo dai qua video, du o dia cho tep tam. Loi o bat ky buoc nao -> edit_render.render tu quay ve cach cu (mot lenh).
Khong import tkinter."""
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

import edit_render as R

HW = ("nvenc", "qsv", "amf")
MIN_DURATION = 120.                   # ngan hon thi khong dang chia (chi phi ghep + khoi dong)
SEG_MIN = 60.                         # moi khoang it nhat bay nhieu giay
SIMPLE = {"text", "blur", "image"}    # cac loai lop khong co trang thai theo thoi gian


class ParallelFailed(RuntimeError):
    """Xuat song song khong thanh -> quay ve cach cu (mot lenh)."""


def eligible(p, opts):
    if not opts:
        return False
    if R.length(p) - R.base_length(p) > .02:                     # co doan duoi keo dai qua video (tpad)
        return False
    for o in p.get("layers", []):
        k = o.get("kind")
        if k not in SIMPLE:
            return False
        if k == "image" and (R.has_anim(o) or str(o.get("path", "")).lower().endswith((".gif", ".apng"))):
            return False
    return True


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
        cores = cores or os.cpu_count() or 2
        n = 3 if cores >= 8 else 2 if cores >= 4 else 1
        n = min(n, int(dur // SEG_MIN))
    if n <= 1:
        return 1
    if free is not None:                                          # tep tam (cac khoang) + tep ghep = ~2 lan dung luong video
        need = R.est_size_mb(p, opts) * 2.2 * 1024 * 1024
        if free < need + (200 << 20):
            return 1
    return n


def cleanup(folder):
    """Xoa cac tep tam cua lan xuat song song (de nhuong cho cach xuat cu khi phai quay lai)."""
    folder = Path(folder)
    for pat in ("seg*.mp4", "audio.m4a", "segs.txt"):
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

    def start(self):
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
        return None if self.proc is None else self.proc.poll()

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

    def __init__(self, n, dur, audio_on, enc, notify):
        self.n, self.dur, self.audio_on, self.enc, self.notify = n, dur, audio_on, enc, notify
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
        self.notify("Xuất %d%% · %s ×%d%s" % (self.top, self.enc.upper(), self.n, tail))

    def audio_done(self):
        with self.lock:
            self.stage = "done"


def render(ff, p, folder, out, enc, opts, notify, cancel, premixed, n):
    """Xuat `p` thanh `out` bang n lenh song song roi ghep. premixed(note) -> du an da tron san giong (cache). Tra ve None; loi -> ParallelFailed
    (hoac ValueError / OSError cua buoc tron giong: loi do nguoi dung, giu nguyen de bao)."""
    folder = Path(folder)
    dur = R.length(p)
    fps = int(opts.get("fps") or p.get("fps", 30))
    audio_on = opts.get("audio") != "Không âm thanh"
    segs = bounds(dur, fps, n)
    if len(segs) < 2:
        raise ParallelFailed("Ban dung qua ngan de chia.")
    n = len(segs)
    prog = _Progress(n, dur, audio_on, enc, notify)
    stop = threading.Event()
    gate = _Either(cancel, stop)
    vjobs, ajob, errs = [], [None], []
    audio_state = {"done": not audio_on}

    for k, (a, b) in enumerate(segs):
        cmd = R.build(ff, p, folder, enc, folder / ("seg%d.mp4" % k), opts, part="video", window=(a, b), tag="_%d" % k)
        vjobs.append(Job(cmd, folder, "v%d" % k, b - a))

    def audio_branch():
        try:
            pr = premixed(prog.premix_msg, gate)
            if gate.is_set():
                return
            cmd = R.build(ff, pr, folder, enc, folder / "audio.m4a", opts, part="audio", tag="_a")
            j = Job(cmd, folder, "a", dur)
            ajob[0] = j
            j.start()
            while j.poll() is None:
                if gate.is_set():
                    j.kill()
                    return
                time.sleep(.1)
            if j.poll() != 0:
                errs.append(ParallelFailed("Làm tiếng lỗi: " + j.tail()))
                return
            prog.audio_done()
            audio_state["done"] = True
        except BaseException as e:                                # noqa: BLE001 - chuyen sang luong chinh
            errs.append(e)

    th = None
    try:
        for j in vjobs:
            j.start()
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
            for j in vjobs:
                rc = j.poll()
                if rc not in (None, 0):
                    raise ParallelFailed("Khoảng %s lỗi (mã %s): %s" % (j.name, rc, j.tail()))
            prog.flush([j.sec for j in vjobs], ajob[0].sec if ajob[0] is not None else None)
            if all(j.poll() == 0 for j in vjobs) and audio_state["done"]:
                break
            time.sleep(.2)
        prog.top = max(prog.top, 97)
        notify("Xuất %d%% · %s · đang ghép các đoạn…" % (prog.top, enc.upper()))
        lst = folder / "segs.txt"
        lst.write_text("".join("file 'seg%d.mp4'\n" % k for k in range(n)), encoding="ascii")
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
