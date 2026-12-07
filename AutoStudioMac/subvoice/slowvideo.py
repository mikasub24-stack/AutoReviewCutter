# -*- coding: utf-8 -*-
"""DOI TOC DO CA VIDEO — GIAM hoac TANG (giam khi video goc noi qua nhanh de doc TTS cho vua; tang khi video qua cham).
 - Toc do GO SO TUY Y (vd 0.9, 0.85, 0.8, 0.33, 0.2, 0.1, 0.05 = cham; 1.1, 1.25, 1.5, 2, 3 = nhanh), kep trong khoang SPEED_MIN..SPEED_MAX (0.1-100, nhu CapCut).
 - GIAM toc, cach nhanh (mac dinh): KHONG nen lai hinh — chi keo gian moc thoi gian cua luong hinh (bo loc 'setts'), tieng thi doi toc do giu nguyen cao do (atempo). Video 2 gio xong trong vai phut.
   Neu cach nhanh khong cho ket qua dung do dai (nguon la tep la / thieu moc thoi gian) thi tu chuyen sang nen lai bang x264.
 - TANG toc: nen lai bang x264 (bo bot khung de giu so khung/giay cu, nhieu trinh phat moi chay tron) — cham hon giam toc.
 - Moc thoi gian cua SRT cung nhan 1/toc do de khop video da giam (scale_entries / scale_t).
Khong import tkinter."""
import os, re, shutil, subprocess, sys, tempfile, threading, time

from . import ffmpeg_dl as fd
from .store import Cancelled, Fatal
from .videoinfo import ffmpeg, probe

SPEED_MIN, SPEED_MAX = 0.1, 100.0                    # dung khoang toc do cua CapCut (0.1x - 100x)
NOWIN = fd.NOWIN
VIDEO_EXT_KEEP = (".mp4", ".mov", ".m4v")           # giu duoi cu neu la mp4/mov, con lai xuat .mp4 (CapCut mo duoc)


def parse_speed(text, default=None):
    """'0.8×  (chậm 20%)' / '0,75' / 'x0.5' -> 0.8 / 0.75 / 0.5 (da kep SPEED_MIN..SPEED_MAX); khong co so -> default."""
    m = re.search(r"\d+(?:[.,]\d+)?", str(text or ""))
    if not m:
        return default
    return clamp_speed(float(m.group(0).replace(",", ".")))


def clamp_speed(v):
    try:
        return round(min(SPEED_MAX, max(SPEED_MIN, float(v))), 3)
    except Exception:
        return 1.0


FPS_KEEP = "Giữ nguyên fps gốc (nén lại hình)"
FPS_FAST = "Nhanh — không nén lại (fps giảm theo tốc độ)"
FPS_NUMS = (24, 25, 30, 50, 60)
FPS_CHOICES = [FPS_KEEP, FPS_FAST] + ["%d fps (nén lại hình)" % n for n in FPS_NUMS]


def parse_fps(text):
    """Lua chon khung/giay (chuoi trong FPS_CHOICES) -> "orig" (giu fps goc, nen lai) | "fast" (khong nen lai) | so khung/giay (nen lai). Khong nhan ra -> "orig"."""
    t = (text or "").strip().lower()
    if t.startswith("nhanh") or t.startswith("fast"):
        return "fast"
    m = re.match(r"(\d+(?:[.,]\d+)?)\s*fps", t)
    if m:
        return min(240.0, max(1.0, float(m.group(1).replace(",", "."))))
    return "orig"


def fps_choice(spec):
    """Nguoc lai cua parse_fps: gia tri luu trong cai dat -> chuoi hien trong danh sach chon."""
    if spec == "fast":
        return FPS_FAST
    try:
        n = float(spec)
        for c in FPS_CHOICES[2:]:
            if abs(parse_fps(c) - n) < 0.01:
                return c
    except (TypeError, ValueError):
        pass
    return FPS_KEEP


def tag(speed):
    """0.8 -> '0.8x', 0.75 -> '0.75x', 0.1 -> '0.1x'."""
    return ("%.3f" % speed).rstrip("0").rstrip(".") + "x"


def plain(speed):
    """So hien trong o nhap kieu CapCut: 1.00 / 0.80 / 12.50 (khong kem chu)."""
    return "%.2f" % speed


def pitch_af(speed, sr=48000):
    """Bo loc am thanh khi BAT 'Doi cao do' (giong CapCut 'Thay doi cao do am thanh'): tieng nhanh len / cham di CUNG cao do (kieu bang tu), khong giu cao do."""
    return "aresample=%d,asetrate=%d,aresample=%d" % (sr, int(round(sr * float(speed))), sr)


def label(speed):
    n = ("%.3f" % speed).rstrip("0").rstrip(".")
    if speed < 0.999:
        return "%s×  (chậm %d%%)" % (n, int(round((1.0 - speed) * 100)))
    if speed > 1.001:
        return "%s×  (nhanh %d%%)" % (n, int(round((speed - 1.0) * 100)))
    return "1.0×  (giữ nguyên tốc độ)"


FAST_PRESETS = (1.1, 1.25, 1.5, 2.0, 3.0, 4.0, 10.0)


def preset_labels():
    """Danh sach goi y trong o chon (o van go duoc so bat ky): 1.0 (giu nguyen), GIAM 0.9 ... 0.1 (moi buoc 0.1), roi TANG 1.1 ... 10."""
    return [label(1.0)] + [label(round(1.0 - 0.1 * k, 1)) for k in range(1, 10)] + [label(v) for v in FAST_PRESETS]


def active(speed):
    return speed is not None and abs(speed - 1.0) > 0.001


def scale_t(t, speed):
    """Moc thoi gian video goc -> moc tren video da doi toc do."""
    return t / speed if active(speed) else t


def scale_entries(entries, speed):
    """Nhan moc thoi gian (start/end) cua cac dong sub voi 1/speed (tai cho, tra ve chinh danh sach)."""
    if active(speed):
        for e in entries:
            e["start"], e["end"] = e["start"] / speed, e["end"] / speed
    return entries


def out_paths(video, speed):
    """-> (video_da_doi_toc, srt_cho_video_do): <ten video>_<toc do>x.mp4 / .srt, nam canh video goc."""
    base, ext = os.path.splitext(video)
    stem = "%s_%s" % (base, tag(speed))
    return stem + (ext if ext.lower() in VIDEO_EXT_KEEP else ".mp4"), stem + ".srt"


def atempo_chain(speed):
    """Moi bo loc atempo chi an toan trong 0.5..2 -> xich nhieu bo loc cho toc do ngoai khoang do. Vd 0.2 -> 'atempo=0.5,atempo=0.5,atempo=0.8'."""
    parts, s = [], float(speed)
    while s < 0.5 - 1e-9:
        parts.append("atempo=0.5")
        s /= 0.5
    while s > 2.0 + 1e-9:
        parts.append("atempo=2.0")
        s /= 2.0
    parts.append("atempo=%.6f" % s)
    return ",".join(parts)


def _run_ffmpeg(cmd, total_out, progress, cancel):
    """Chay ffmpeg, doc -progress de bao phan tram theo do dai dau ra (giay). -> (returncode, stderr_cuoi)."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, creationflags=NOWIN, text=True, encoding="utf-8", errors="ignore")
    err = []
    te = threading.Thread(target=lambda: err.append(p.stderr.read()), daemon=True)
    te.start()
    try:
        for line in p.stdout:
            if cancel and cancel():
                raise Cancelled("Đã dừng")
            if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
                try:
                    sec = int(line.split("=", 1)[1]) / 1e6
                except ValueError:
                    continue
                if total_out > 0 and progress:
                    progress(min(99.0, 100.0 * sec / total_out))
        p.wait()
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
        te.join(1.0)
    return p.returncode, (err[0] if err else "")[-400:]


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


SAMPLE_SRC_SEC, SAMPLE_OUT_MAX = 15.0, 30.0           # clip chay thu: toi da 15 giay NGUON va khong qua ~30 giay sau khi doi toc do


def sample_video(video, speed, pitch=False, fps="orig", info=None, cancel=None, start=None):
    """Clip CHAY THU de nghe / xem toc do truoc khi lay sub va xuat that: cat vai chuc giay (mac dinh o ~30% video - thuong da co loi noi), doi toc do giong luc xuat that
    (tieng giu cao do tru khi pitch=True; fps nhu tuy chon), nen nhe cho nhanh (toi da rong 1280) -> (duong dan tep tam .mp4, giay nguon bat dau, giay nguon cat).
    Tep nam trong thu muc tam cua he thong; tep chay thu cu hon 1 ngay bi xoa. Loi -> Fatal."""
    import tempfile
    speed = clamp_speed(speed)
    if not active(speed):
        raise Fatal("Tốc độ 1.0× nghĩa là giữ nguyên — không có gì để chạy thử.")
    info = info or probe(video, cancel)
    dur = float(info.get("duration") or 0.0)
    if dur <= 0:
        raise Fatal("Không đọc được độ dài video.")
    length = min(dur, SAMPLE_SRC_SEC, max(2.0, SAMPLE_OUT_MAX * speed))
    st = max(0.0, min(dur * 0.3, dur - length)) if start is None else max(0.0, min(float(start), dur - length))
    folder = os.path.join(tempfile.gettempdir(), "autostudio_chaythu")
    os.makedirs(folder, exist_ok=True)
    for f in os.listdir(folder):                                  # don tep chay thu cu
        fp = os.path.join(folder, f)
        try:
            if time.time() - os.path.getmtime(fp) > 86400:
                os.remove(fp)
        except OSError:
            pass
    dst = os.path.join(folder, "thu_%s_%d_%d.mp4" % (tag(speed), int(st), int(time.time()) % 100000))
    has_a = bool(info.get("has_audio"))
    tfps = max(1.0, float(info.get("fps") or 25.0)) if fps in ("orig", None) else (None if fps == "fast" else max(1.0, float(fps)))
    vf = "scale='min(1280,iw)':-2,setpts=PTS/%.6f" % speed + (",fps=%g" % tfps if tfps else "")
    audio = (["-af", pitch_af(speed) if pitch else atempo_chain(speed), "-c:a", "aac", "-b:a", "160k"] if has_a else ["-an"])
    cmd = [ffmpeg(), "-y", "-v", "error", "-nostdin", "-ss", "%.3f" % st, "-t", "%.3f" % length, "-i", video, "-map", "0:v:0"] + (["-map", "0:a:0?"] if has_a else []) + \
          ["-sn", "-dn", "-vf", vf, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24", "-pix_fmt", "yuv420p"] + audio + ["-movflags", "+faststart", dst]
    rc, e = _run_ffmpeg(cmd, length / speed, None, cancel)
    if rc != 0 or not os.path.isfile(dst) or os.path.getsize(dst) < 1024:
        _remove(dst)
        raise Fatal("Không tạo được bản chạy thử: %s" % (e.strip().splitlines()[-1] if e.strip() else "ffmpeg lỗi (mã %s)" % rc))
    return dst, st, length


# Bo ma hoa hinh khi PHAI nen lai (tang toc / chon fps). Thu card do hoa truoc roi ve CPU - giong tab Edit: card do hoa nen nhanh gap nhieu lan, loi/khong co card -> x264 nhu cu.
# Chat luong dat gan x264 CRF 20. Mac khong thu NVENC/QSV/AMF (khong co tren Mac) nen di thang CPU.
GPU_ENCODERS = (
    ("NVIDIA NVENC", ["-c:v", "h264_nvenc", "-preset", "p3", "-rc", "vbr", "-cq", "21", "-b:v", "0"]),
    ("Intel Quick Sync", ["-c:v", "h264_qsv", "-preset", "veryfast", "-global_quality", "21"]),
    ("AMD AMF", ["-c:v", "h264_amf", "-quality", "speed", "-rc", "cqp", "-qp_i", "21", "-qp_p", "23"]),
)
CPU_ENCODER = ("CPU (x264)", ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"])


def encoders():
    """Thu tu thu bo ma hoa: card do hoa (neu duoc phep) roi CPU. Dat AUTOSTUDIO_CPU_ONLY=1 de chi dung CPU."""
    if sys.platform == "darwin" or os.environ.get("AUTOSTUDIO_CPU_ONLY"):
        return [CPU_ENCODER]
    return list(GPU_ENCODERS) + [CPU_ENCODER]


HW_KEY = {"NVIDIA NVENC": "nvenc", "Intel Quick Sync": "qsv", "AMD AMF": "amf"}


def parallel_plan(out_dur, key, fps, ff=None, log=lambda s: None, jobs=None, probe=True):
    """[(bat_dau_ra, ket_thuc_ra)] cac khoang chia theo DAU RA (ranh gioi nam dung tren khung hinh), hoac None neu khong dang chia song song.
    So luong theo «Tu dong theo may» cua Edit (edit_parallel.auto_jobs: card NVIDIA 3-6 tuy so luong CPU, Quick Sync / AMD 3, CPU thuan 1),
    giam theo so phien ma hoa card cho phep that (safe_jobs), va moi khoang >= SEG_MIN giay; video ngan hon MIN_DURATION thi chay 1 lenh."""
    try:
        import edit_parallel as EP
    except Exception:                                   # noqa — chay rieng khong co Edit: van chay 1 lenh nhu cu
        return None
    if jobs is None:
        try:
            jobs = int(os.environ.get("AUTOSTUDIO_SLOW_JOBS") or 0) or EP.auto_jobs(key)
        except Exception:                                # noqa
            jobs = EP.auto_jobs(key)
        if jobs > 1 and ff and probe:
            try:
                jobs = EP.safe_jobs(ff, key, jobs, notify=log)
            except Exception:                            # noqa
                jobs = min(jobs, EP.SAFE_JOBS)
    if out_dur < EP.MIN_DURATION:
        return None
    n = min(int(jobs), int(out_dur // EP.SEG_MIN))
    if n < 2:
        return None
    return EP.bounds(out_dur, fps, n)


def parallel_encode(video, speed, tfps, info, enc_name, enc_args, key, pitch, log, progress, cancel, dst_tmp, plan=None):
    """Doi toc do bang NHIEU lenh ffmpeg cung luc (nhu xuat song song cua Edit): hinh chia thanh n khoang theo thoi gian ra, moi lenh nen mot khoang (chi hinh),
    mot lenh rieng lam tieng (atempo) tren CA tep de khong bi vap o cho noi, roi ghep lai bang -c copy. -> (returncode, loi). Khoang thieu khung se nhan them khung cuoi, thua thi bi cat:
    moi khoang dung SO KHUNG da tinh nen cac khoang khong bi lech / hut khung."""
    import edit_parallel as EP
    dur = float(info.get("duration") or 0.0)
    out_dur = dur / speed
    ff = ffmpeg()
    segs = plan or parallel_plan(out_dur, key, tfps, ff, log)
    if not segs:
        return 1, "khong chia song song duoc"
    has_a = bool(info.get("has_audio"))
    folder = tempfile.mkdtemp(prefix=".slow-", dir=os.path.dirname(os.path.abspath(dst_tmp)) or ".")
    s = "%.6f" % speed
    jobs = []
    try:
        for k, (a, b) in enumerate(segs):
            frames = max(1, int(round((b - a) * tfps)))
            cmd = [ff, "-y", "-v", "error", "-nostdin", "-progress", "pipe:1", "-nostats", "-ss", "%.6f" % (a * speed), "-t", "%.6f" % ((b - a) * speed), "-i", video,
                   "-map", "0:v:0", "-an", "-sn", "-dn", "-vf", "setpts=PTS/%s,fps=%g,tpad=stop_mode=clone:stop_duration=2" % (s, tfps), "-frames:v", str(frames)] \
                  + list(enc_args) + ["-pix_fmt", "yuv420p", "seg_%03d.mp4" % k]
            jobs.append(EP.Job(cmd, folder, "seg%03d" % k, b - a))
        if has_a:
            acmd = [ff, "-y", "-v", "error", "-nostdin", "-progress", "pipe:1", "-nostats", "-i", video, "-map", "0:a:0", "-vn", "-sn", "-dn",
                    "-af", pitch_af(speed) if pitch else atempo_chain(speed), "-c:a", "aac", "-b:a", "192k", "audio.m4a"]
            jobs.append(EP.Job(acmd, folder, "audio", out_dur))
        log("Chạy song song %d luồng (%s)…" % (len(segs), enc_name))
        for j in jobs:
            j.start()
        try:
            while True:
                if cancel and cancel():
                    raise Cancelled("Đã dừng")
                rcs = [j.poll() for j in jobs]
                done = sum(min(j.sec, j.total) for j in jobs[:len(segs)])
                if progress and out_dur > 0:
                    progress(min(97.0, 97.0 * done / out_dur))
                bad = next((j for j, rc in zip(jobs, rcs) if rc not in (None, 0)), None)
                if bad is not None:
                    return bad.poll() or 1, ("%s: %s" % (bad.name, bad.tail(300)))[-400:]
                if all(rc == 0 for rc in rcs):
                    break
                time.sleep(0.25)
        finally:
            for j in jobs:
                if j.poll() is None:
                    j.kill()
            for j in jobs:
                j.close()
        with open(os.path.join(folder, "list.txt"), "w", encoding="utf-8") as f:
            for k in range(len(segs)):
                f.write("file 'seg_%03d.mp4'\n" % k)
        mux = [ff, "-y", "-v", "error", "-nostdin", "-f", "concat", "-safe", "0", "-i", "list.txt"] + (["-i", "audio.m4a"] if has_a else []) \
              + ["-map", "0:v:0"] + (["-map", "1:a:0"] if has_a else []) + ["-c", "copy", "-movflags", "+faststart", os.path.abspath(dst_tmp)]
        p = subprocess.run(mux, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN)
        if p.returncode != 0:
            return p.returncode, "ghép các khoảng: " + p.stderr.decode("utf-8", "ignore")[-300:]
        if progress:
            progress(99.0)
        return 0, ""
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _parallel_try(video, speed, tfps, info, name, enc, key, pitch, log, progress, cancel, tmp, want):
    """Thu card that (so phien ma hoa dong thoi) roi moi chay song song; card chi cho 1 phien / that bai -> (1, ly do) de quay ve 1 lenh."""
    plan = parallel_plan(want, key, tfps, ffmpeg(), log)
    if not plan:
        return 1, "máy chỉ chạy được 1 luồng"
    return parallel_encode(video, speed, tfps, info, name, enc, key, pitch, log, progress, cancel, tmp, plan)


def slow_video(video, speed, log=lambda s: None, progress=lambda p: None, cancel=None, info=None, pitch=False, fps="fast"):
    """Xuat video doi toc do (giam / tang) canh video goc. -> duong dan tep. Ghi de neu da co. Loi -> Fatal (SRT van duoc luu o noi goi).
    pitch=False (mac dinh, nhu CapCut): giu nguyen cao do tieng; pitch=True: cao do doi theo toc do.
    fps: "fast" (mac dinh) = giam toc KHONG nen lai hinh, so khung/giay giam theo toc do (nhanh nhat); "orig" = nen lai, GIU fps cua video goc;
         so (vd 30) = nen lai o so khung/giay do. Nen lai = x264 CRF 20, dung do phan giai goc, lap khung de du fps."""
    speed = clamp_speed(speed)
    if not active(speed):
        raise Fatal("Tốc độ 1.0× nghĩa là giữ nguyên — không cần đổi tốc độ.")
    info = info or probe(video, cancel)
    dur = float(info.get("duration") or 0.0)
    dst, _ = out_paths(video, speed)
    if os.path.abspath(dst).lower() == os.path.abspath(video).lower():
        raise Fatal("Tên tệp đầu ra trùng tệp gốc.")
    tmp = dst + ".part" + os.path.splitext(dst)[1]
    want = dur / speed
    has_a = bool(info.get("has_audio"))
    base = [ffmpeg(), "-y", "-v", "error", "-nostdin", "-progress", "pipe:1", "-nostats", "-i", video, "-map", "0:v:0"] + (["-map", "0:a:0?"] if has_a else []) + ["-sn", "-dn"]
    audio = (["-af", pitch_af(speed) if pitch else atempo_chain(speed), "-c:a", "aac", "-b:a", "192k"] if has_a else ["-an"])
    s = "%.6f" % speed
    try:
        tfps = max(1.0, float(fps)) if fps not in ("fast", "orig", None) else max(1.0, float(info.get("fps") or 25.0))
    except (TypeError, ValueError):
        tfps = max(1.0, float(info.get("fps") or 25.0))
    copy_try = [("giữ nguyên hình, chỉ kéo giãn thời gian (rất nhanh)", base + ["-c:v", "copy", "-bsf:v", "setts=ts=TS/%s:duration=DURATION/%s" % (s, s)] + audio + ["-movflags", "+faststart", tmp])]
    vf = ["-vf", "setpts=PTS/%s,fps=%g" % (s, tfps)]
    enc_try = [("nén lại hình bằng %s, %g khung/giây" % (name, tfps), base + vf + enc + ["-pix_fmt", "yuv420p"] + audio + ["-movflags", "+faststart", tmp])
               for name, enc in encoders()]
    attempts = copy_try + enc_try
    if speed > 1.0 or fps != "fast":
        attempts = enc_try                                         # tang toc: chi nen lai (copy se ra luong >25 khung/giay, nhieu trinh phat khong chay tron); chon fps: luon nen lai
        par = []                                                   # nen lai bang card do hoa: chia thanh nhieu lenh cung luc nhu xuat song song cua Edit (nhanh x3-x6); that bai thi quay ve 1 lenh
        for name, enc in encoders():
            key = HW_KEY.get(name)
            plan = parallel_plan(want, key, tfps, probe=False) if key else None       # chua thu card (thu that o luc chay luot nay, de may khong co card khong mat thoi gian)
            if plan:
                par.append(("nén lại hình bằng %s, %g khung/giây, chia %d luồng song song" % (name, tfps, len(plan)),
                            (lambda enc=enc, name=name, key=key: _parallel_try(video, speed, tfps, info, name, enc, key, pitch, log, progress, cancel, tmp, want))))
            par.append(next(x for x in enc_try if x[0].startswith("nén lại hình bằng %s," % name)))
        attempts = par
    last = ""
    for k, (how, cmd) in enumerate(attempts):
        _remove(tmp)
        log("Đổi tốc độ video thành %s: %s…" % (tag(speed), how))
        t0 = time.time()
        rc, e = cmd() if callable(cmd) else _run_ffmpeg(cmd, want, progress, cancel)
        ok = rc == 0 and os.path.isfile(tmp) and os.path.getsize(tmp) > 1024
        if ok and want > 1:
            try:
                got = probe(tmp, cancel)["duration"]
                ok = abs(got - want) <= max(2.0, 0.02 * want)
                if not ok:
                    last = "độ dài ra %.1f giây, cần ~%.1f giây" % (got, want)
            except Cancelled:
                raise
            except Exception as ex:                    # noqa
                ok, last = False, str(ex)[:160]
        elif not ok:
            last = e.strip().splitlines()[-1] if e.strip() else "ffmpeg lỗi (mã %s)" % rc
        if ok:
            os.replace(tmp, dst)
            progress(100.0)
            log("Đã xuất video tốc độ %s (%.0f giây): %s" % (tag(speed), time.time() - t0, dst))
            return dst
        _remove(tmp)
        if k < len(attempts) - 1:
            log("Cách nhanh không dùng được với tệp này (%s) — chuyển sang nén lại hình." % last if how.startswith("giữ nguyên")
                else "Chạy song song không được (%s) — chạy 1 luồng." % last[:80] if how.endswith("song song")
                else "Không dùng được %s (%s) — thử cách khác." % (how.split(" bằng ")[1].split(",")[0], last[:80]))
    raise Fatal("Không đổi được tốc độ video: %s" % last)
