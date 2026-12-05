# -*- coding: utf-8 -*-
"""GOP SAU KHI CAN CHINH: thay hang tram clip giong TTS (va cac manh video da bi cat / lam cham) bang MOT clip -> CapCut xuat video nhe hon nhieu.
Phai chay SAU 🎯 Tu Can Chinh (luc do vi tri / toc do tung manh da co dinh nen gop moi khong lech); gop truoc thi khong can chinh duoc nua.

 - GOP GIONG (nhanh): moi nhom track TTS (TTS_…, _L2, _L3 … cung 1 lan chen) -> mix het clip (dung vi tri, toc do, cao do, am luong tung cau) thanh MOT file WAV (PCM),
   ghi tung khoi (khong nap ca file vao RAM). WAV chu KHONG phai mp3: mp3 VBR dai co nhieu doan im lang bi CapCut tua lech (tieng chay som / tre hang giay so voi song am va phu de), WAV thi thoi gian = so mau / tan so, chinh xac tuyet doi -> thay bang 1 clip tren track chinh cua nhom. Ten track giu nguyen nen «Xoa TTS» van nhan ra.
   Hieu ung giong CapCut (voice effect) / mo dan gan tren tung clip KHONG nuong vao file duoc -> se mat (hoi truoc khi gop).
 - GOP VIDEO (cham, ton dia): cac manh video chinh sau khi cat -> render lai thanh 1 file mp4 (moi manh 1 ffmpeg x264 -> noi -> them tieng) -> thay bang 1 clip.
   Khung hinh / tieng tinh theo DUNG khung (khong troi), cho trong giua cac manh lap bang hinh den + im lang. Toc do + am luong tung manh da nuong vao file.
 - An toan: lam tren ban doc vao RAM, ghi project MOT lan o cuoi (huy giua chung khong dong vao project), sao luu + hoan tac (undo() khoi phuc ban truoc khi gop), khoa project.
Khong import tkinter."""
import copy, json, math, os, re, shutil, subprocess, tempfile, threading, time, uuid, wave
from concurrent.futures import ThreadPoolExecutor, wait
from fractions import Fraction

import numpy as np

import appinfo
import audio
import align
import projects

US = 1_000_000
MARK = align.MARK
PREFIX = align.GOP_PREFIX                             # ten file giong da gop (nhan ra «da gop roi»)
VPREFIX = "gop_"                                      # hau to ten file video da gop
DROP_KINDS = ("audio_effects", "audio_fades")         # hieu ung giong / mo dan tren clip: khong nuong duoc -> mat
DROP_VKINDS = ("transitions",)                        # chuyen canh giua cac manh video: khong con (chi con 1 manh)
SR = audio.SR
VSR = 48000                                           # tan so tieng cua video gop (stereo, AAC)
BATCH = 96                                            # so clip giong giai ma + tron moi dot
GAP_FRAME = 0.5                                       # khoang trong < nua khung hinh thi bo qua


class GopError(RuntimeError):
    pass


class GopCancelled(RuntimeError):
    pass


def _chk(cancel):
    if cancel():
        raise GopCancelled("Đã dừng")


def _stoppable(fn):
    """ffmpeg bi tat vi nguoi dung bam Dung (audio.FFError «Đã dừng») -> GopCancelled, cho giong nhau o moi noi."""
    def w(*a, **k):
        try:
            return fn(*a, **k)
        except audio.FFError as e:
            if "Đã dừng" in str(e):
                raise GopCancelled("Đã dừng")
            raise
    w.__name__, w.__doc__ = fn.__name__, fn.__doc__
    return w


# ================================================================== doc project
_BASE = re.compile(r"(?:_L\d+)?(?:_aligned)?$")


def _base(name):
    """TTS_CapCut_L2_aligned -> TTS_CapCut (cac track cung 1 lan chen)."""
    return _BASE.sub("", name or "")


def find_groups(data):
    """Cac nhom track audio TTS (khong tinh track phu de): [{base, tracks, segs (xep theo gio), aligned, merged}]."""
    idx = align._index(data)
    groups, order = {}, []
    for t in data.get("tracks", []):
        n = t.get("name") or ""
        if t.get("type") != "audio" or not projects.is_tts_track(t) or n.endswith("_phude") or n.endswith("_che") or not t.get("segments"):
            continue
        b = _base(n)
        if b not in groups:
            groups[b] = dict(base=b, tracks=[])
            order.append(b)
        groups[b]["tracks"].append(t)
    out = []
    for b in order:
        g = groups[b]
        g["segs"] = sorted((s for t in g["tracks"] for s in t["segments"]), key=lambda s: s["target_timerange"]["start"])
        g["aligned"] = all(MARK in (t.get("name") or "") for t in g["tracks"])
        m0 = idx.get(g["segs"][0].get("material_id"), (None, {}))[1]
        g["merged"] = len(g["segs"]) == 1 and os.path.basename(m0.get("path") or "").startswith(PREFIX)
        out.append(g)
    return out


def audio_clips(group, idx):
    """[{seg, path, pos, dur, ss, sd, speed, vol, tone, fx, fade, kf}] (micro giay) cua nhom."""
    out = []
    for s in group["segs"]:
        if s.get("visible") is False:
            continue
        m = idx.get(s.get("material_id"), (None, {}))[1]
        tr, st = s["target_timerange"], s.get("source_timerange") or {}
        kinds = {idx.get(r, (None, None))[0] for r in (s.get("extra_material_refs") or [])}
        speed = float(s.get("speed") or 1.0)
        sd = int(st.get("duration") or 0) or int(round(tr["duration"] * speed))
        v = s.get("volume")
        out.append(dict(seg=s, path=m.get("path") or "", pos=int(tr["start"]), dur=int(tr["duration"]), ss=int(st.get("start") or 0), sd=sd, speed=speed,
                        vol=1.0 if v is None else max(0.0, float(v)), tone=bool(s.get("is_tone_modify")),
                        fx="audio_effects" in kinds, fade="audio_fades" in kinds, kf=bool(s.get("common_keyframes") or s.get("keyframe_refs"))))
    return out


def audio_key(clips):
    return ("a", tuple((c["path"], c["pos"], c["ss"], c["sd"], round(c["speed"], 4), c["tone"], round(c["vol"], 4)) for c in clips))


def main_video_track(data):
    best, bestd = None, -1
    for t in data.get("tracks", []):
        if t.get("type") != "video" or (t.get("name") or "").startswith("TTS_"):
            continue
        d = sum(s["target_timerange"]["duration"] for s in t.get("segments", []))
        if d > bestd:
            best, bestd = t, d
    return best


def video_plan(data):
    """Doc track video chinh. -> dict(track, idx, items, notes, blockers). items = cac manh (micro giay) xep theo gio; blockers = ly do KHONG gop duoc."""
    idx = align._index(data)
    tr = main_video_track(data)
    plan = dict(track=tr, idx=idx, items=[], notes=[], blockers=[])
    if tr is None or not tr.get("segments"):
        plan["blockers"].append("Project không có track video chính.")
        return plan
    segs = sorted(tr["segments"], key=lambda s: s["target_timerange"]["start"])
    clipsets, kf, trans = set(), 0, 0
    for s in segs:
        m = idx.get(s.get("material_id"), (None, {}))[1]
        st = s.get("source_timerange")
        if not st or m.get("type") not in (None, "video") or not m.get("path"):
            plan["blockers"].append("Track video chính có đoạn không phải video (ảnh / hiệu ứng / chữ) — không gộp được.")
            return plan
        if s.get("reverse"):
            plan["blockers"].append("Có đoạn video đang tua ngược — không gộp được.")
            return plan
        for r in s.get("extra_material_refs") or []:
            name, mm = idx.get(r, (None, None))
            if name == "speeds" and (mm or {}).get("mode") not in (None, 0):
                plan["blockers"].append("Có đoạn video dùng tốc độ đường cong (curve) — không gộp được.")
                return plan
            if name in DROP_VKINDS:
                trans += 1
        kf += 1 if (s.get("common_keyframes") or s.get("keyframe_refs")) else 0
        clipsets.add(json.dumps(s.get("clip"), sort_keys=True))
        v = s.get("volume")
        plan["items"].append(dict(seg=s, path=m["path"], ts=int(s["target_timerange"]["start"]), te=int(s["target_timerange"]["start"] + s["target_timerange"]["duration"]),
                                  ss=int(st["start"]), sd=int(st["duration"]), speed=float(s.get("speed") or 1.0), vol=1.0 if v is None else max(0.0, float(v)),
                                  tone=bool(s.get("is_tone_modify"))))
    if len(clipsets) > 1:
        plan["notes"].append("các đoạn video có vị trí / kích thước (scale, xoay…) khác nhau — chỉ giữ của đoạn đầu")
    if kf:
        plan["notes"].append("%d đoạn video có keyframe — keyframe sẽ mất" % kf)
    if trans:
        plan["notes"].append("%d chuyển cảnh giữa các đoạn sẽ mất" % trans)
    return plan


def fuse(items):
    """Gop cac manh LIEN TIEP cung file + cung toc do + noi nhau ca tren nguon lan timeline thanh 1 manh (it ffmpeg hon)."""
    out = []
    for it in items:
        p = out[-1] if out else None
        if (p and p["path"] == it["path"] and abs(p["speed"] - it["speed"]) < 1e-6 and p["tone"] == it["tone"] and abs(p["vol"] - it["vol"]) < 1e-6
                and abs(p["ss"] + p["sd"] - it["ss"]) <= 2000 and abs(p["te"] - it["ts"]) <= 2000):
            p["sd"] += it["sd"]
            p["te"] = it["te"]
            p["merged_n"] = p.get("merged_n", 1) + 1
            continue
        out.append(dict(it))
    return out


def video_key(items, fps, size):
    return ("v", tuple((i["path"], i["ts"], i["te"], i["ss"], i["sd"], round(i["speed"], 5), i["tone"], round(i["vol"], 4)) for i in items), round(fps, 4), size)


# ================================================================== loc am thanh
def atempo_chain(speed):
    """Doi toc do GIU cao do (CapCut: tat «Thay doi cao do»). atempo chi an toan 0.5..2 -> xich nhieu bo loc."""
    parts, s = [], float(speed)
    while s < 0.5 - 1e-9:
        parts.append("atempo=0.5")
        s /= 0.5
    while s > 2.0 + 1e-9:
        parts.append("atempo=2.0")
        s /= 2.0
    parts.append("atempo=%.6f" % s)
    return ",".join(parts)


def rate_chain(speed, sr):
    """Doi toc do KEO THEO cao do (CapCut: bat «Thay doi cao do»): lay mau lai, cung xich cho toc do ngoai 0.5..2."""
    parts, s = [], float(speed)
    while abs(s - 1.0) > 0.005 or not parts:
        f = max(0.5, min(2.0, s))
        parts.append("asetrate=%d,aresample=%d" % (int(round(sr * f)), sr))
        s /= f
        if abs(s - 1.0) <= 0.005:
            break
    return ",".join(parts)


def speed_filter(speed, tone, sr):
    """Bo loc ffmpeg tuong ung toc do clip (None neu ~1.0)."""
    if abs(float(speed) - 1.0) < 0.005:
        return None
    return rate_chain(speed, sr) if tone else atempo_chain(speed)


# ================================================================== render giong
def _s16(a):
    return np.clip(np.rint(a), -32768, 32767).astype("<i2").tobytes()


class _Mixer:
    """Cong dan cac clip da xep theo gio bat dau; day (flush) phan da xong xuong ffmpeg -> bo nho chi la vai giay thay vi ca video."""

    def __init__(self, write):
        self.write, self.buf, self.base = write, np.zeros(0, np.float32), 0

    def add(self, start, x):
        if start < self.base:
            x = x[self.base - start:]
            start = self.base
        if not len(x):
            return
        need = start - self.base + len(x)
        if need > len(self.buf):
            self.buf = np.concatenate([self.buf, np.zeros(need - len(self.buf), np.float32)])
        self.buf[start - self.base:need] += x

    def flush(self, upto):
        n = upto - self.base
        if n <= 0:
            return
        take = min(n, len(self.buf))
        if take:
            self.write(_s16(self.buf[:take]))
        if n > take:
            self.write(np.zeros(n - take, "<i2").tobytes())
        self.buf = self.buf[take:]
        self.base = upto

    def finish(self):
        self.flush(self.base + len(self.buf))
        return self.base


class _Sink:
    """ffmpeg nhan du lieu tho tu stdin, ghi ra file."""

    def __init__(self, cmd):
        self.p = audio._popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.err = []
        self.t = threading.Thread(target=lambda: self.err.append(self.p.stderr.read()), daemon=True)
        self.t.start()

    def write(self, b):
        try:
            self.p.stdin.write(b)
        except (BrokenPipeError, OSError, ValueError):
            self.t.join(2)
            raise GopError("ffmpeg dừng giữa chừng: %s" % (b"".join(self.err).decode("utf-8", "ignore")[-300:] or "không rõ lý do"))

    def close(self):
        try:
            self.p.stdin.close()
        except Exception:
            pass
        self.p.wait()
        self.t.join(5)
        if self.p.returncode != 0:
            raise GopError("ffmpeg lỗi khi ghi file: %s" % (b"".join(self.err).decode("utf-8", "ignore")[-300:] or "không rõ"))

    def abort(self):
        try:
            self.p.kill()
        except Exception:
            pass
        try:
            self.p.wait(5)
        except Exception:
            pass


class _WavSink:
    """Ghi PCM s16le mono truc tiep vao file WAV (khong qua ffmpeg): thoi gian = so mau / SR nen moi trinh phat deu tua / phat DUNG cho (khac mp3 VBR)."""

    def __init__(self, path):
        self.f = wave.open(path, "wb")
        self.f.setnchannels(1)
        self.f.setsampwidth(2)
        self.f.setframerate(SR)

    def write(self, b):
        try:
            self.f.writeframesraw(b)
        except (OSError, ValueError) as e:
            raise GopError("Không ghi được file giọng gộp (hết chỗ trống ổ đĩa?): %s" % e)

    def close(self):
        try:
            self.f.close()                                              # ghi lai do dai that vao dau file
        except (OSError, wave.Error) as e:
            raise GopError("Không ghi được file giọng gộp (hết chỗ trống ổ đĩa?): %s" % e)

    def abort(self):
        try:
            self.f.close()
        except Exception:
            pass


def _remove(p):
    try:
        os.remove(p)
    except OSError:
        pass


@_stoppable
def render_audio(clips, out_path, progress=lambda p: None, cancel=lambda: False):
    """Tron cac clip giong (da xep gio) thanh MOT file WAV. -> (bat_dau_us, do_dai_us). Dung vi tri / toc do / cao do / am luong tung clip."""
    clips = sorted((c for c in clips if c["vol"] > 0.0001 and c["sd"] > 0), key=lambda c: c["pos"])
    if not clips:
        raise GopError("Không có đoạn giọng nào để gộp.")
    t0 = clips[0]["pos"]
    part = out_path + appinfo.TMP_TAG
    est = int(max(c["pos"] + c["dur"] for c in clips) - t0) / float(US) * SR * 2 + 4096              # dung luong WAV du kien (byte)
    try:
        free = shutil.disk_usage(os.path.dirname(os.path.abspath(out_path))).free
    except OSError:
        free = None
    if free is not None and free < est * 1.05 + 50 * 1048576:
        raise GopError("Không đủ chỗ trống ổ đĩa để ghi file giọng gộp (WAV): cần khoảng %s, còn %s." % (_human(est), _human(free)))
    sink = _WavSink(part)
    mix = _Mixer(sink.write)
    pool = ThreadPoolExecutor(max_workers=max(1, audio.CPU))
    try:
        for b in range(0, len(clips), BATCH):
            _chk(cancel)
            chunk = clips[b:b + BATCH]
            arrs = audio.decode_many([c["path"] for c in chunk], trim=False, cancel=cancel)
            futs = []
            for c, a in zip(chunk, arrs):
                if isinstance(a, Exception):
                    raise GopError("Không đọc được file giọng: %s (%s)" % (c["path"], str(a)[:120]))
                a0 = int(round(c["ss"] * SR / float(US)))
                x = a[a0:a0 + int(round(c["sd"] * SR / float(US)))]
                af = speed_filter(c["speed"], c["tone"], SR)
                futs.append(pool.submit(audio.filter_pcm, x, af, cancel) if (af and len(x)) else None)
            for c, a, f in zip(chunk, arrs, futs):
                a0 = int(round(c["ss"] * SR / float(US)))
                x = f.result() if f is not None else a[a0:a0 + int(round(c["sd"] * SR / float(US)))]
                mix.add(int(round((c["pos"] - t0) * SR / float(US))), x.astype(np.float32) * float(c["vol"]))
            nxt = clips[b + BATCH]["pos"] if b + BATCH < len(clips) else None
            if nxt is not None:
                mix.flush(int(round((nxt - t0) * SR / float(US))))
            progress(100.0 * min(len(clips), b + BATCH) / len(clips))
        total = mix.finish()
        sink.close()
        os.replace(part, out_path)
    except BaseException:
        sink.abort()
        pool.shutdown(wait=False, cancel_futures=True)
        _remove(part)
        raise
    pool.shutdown(wait=True)
    return t0, int(round(total * US / float(SR)))


# ================================================================== render video
def fps_ratio(fps):
    """Khung/giay dang phan so (29.97 -> 30000/1001...) de ffmpeg dung DUNG nhip."""
    f = float(fps or 25.0)
    for n in (24, 30, 60, 120):
        if abs(f - n * 1000.0 / 1001.0) < 0.02:
            return Fraction(n * 1000, 1001)
    if abs(f - round(f)) < 0.01:
        return Fraction(max(1, int(round(f))))
    return Fraction(f).limit_denominator(1000)


def frame_plan(items, fps):
    """Chia timeline thanh cac doan lien tiep (video / cho trong den) tinh theo KHUNG HINH tuyen tinh -> khong troi giua hinh va tieng.
    -> (T0_us, [{kind, n, item|None}], tong_khung)."""
    F = float(fps)
    T0 = items[0]["ts"]

    def B(t):
        return int(round((t - T0) / float(US) * F))
    out, cur = [], 0
    for it in items:
        bs, be = B(it["ts"]), B(it["te"])
        if bs - cur >= 1:
            out.append(dict(kind="gap", n=bs - cur, item=None))
            cur = bs
        n = be - cur
        if n >= 1:
            out.append(dict(kind="v", n=n, item=it))
            cur = be
    return T0, out, cur


def _piece_cmd(item, n, W, H, FR, out, fast):
    ss, sd = item["ss"] / float(US), item["sd"] / float(US)
    vf = ("setpts=(PTS-STARTPTS)/%.9f,fps=%s,scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,setsar=1,tpad=stop=-1:stop_mode=clone,format=yuv420p"
          % (item["eff"], FR, W, H, W, H))
    return [audio.ffmpeg(), "-y", "-v", "error", "-nostdin", "-ss", "%.6f" % ss, "-t", "%.6f" % sd, "-i", item["path"], "-an", "-sn", "-dn", "-vf", vf, "-frames:v", str(n),
            "-c:v", "libx264", "-preset", "ultrafast" if fast else "veryfast", "-crf", "22" if fast else "18", "-bf", "0", "-pix_fmt", "yuv420p", "-f", "h264", out]


def _gap_cmd(n, W, H, FR, out):
    return [audio.ffmpeg(), "-y", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "color=c=black:s=%dx%d:r=%s" % (W, H, FR), "-vf", "format=yuv420p", "-frames:v", str(n),
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "22", "-bf", "0", "-pix_fmt", "yuv420p", "-f", "h264", out]


PCM_MEM = 8 << 20                                     # manh tieng <= 8 MB (~40 giay) giai ma song song vao RAM; manh dai hon van ghi thang tung khoi nhu cu


def plan_workers(cpu=None):
    """-> (so ffmpeg hinh chay cung luc, so ffmpeg tieng chay cung luc). May <= 4 nhan: (1|2, 1) nhu truoc; nhieu nhan hon thi tang theo nhan.
    AUTOSTUDIO_GOP_WORKERS=so de ep (kiem thu / may yeu)."""
    env = os.environ.get("AUTOSTUDIO_GOP_WORKERS")
    if env and env.isdigit() and int(env) >= 1:
        v = int(env)
        return v, max(1, min(4, v - 1))
    c = cpu if cpu is not None else (os.cpu_count() or 2)
    v = 1 if c < 4 else min(8, max(2, c // 2))
    return v, max(1, min(4, v - 1))


def _audio_piece(it, want, has_audio, write, cancel):
    """Tieng cua 1 manh -> write(buf) dung `want` byte (PCM stereo s16): giai ma + doi toc do / am luong, thieu thi chen im lang."""
    got = 0
    if it is not None and has_audio.get(it["path"]):
        af = ["aresample=%d" % VSR]
        f = speed_filter(it["eff"], it["tone"], VSR)
        if f:
            af.append(f)
        cmd = [audio.ffmpeg(), "-v", "error", "-nostdin", "-ss", "%.6f" % (it["ss"] / float(US)), "-t", "%.6f" % (it["sd"] / float(US)), "-i", it["path"], "-map", "0:a:0", "-vn",
               "-af", ",".join(af), "-ac", "2", "-ar", str(VSR), "-f", "s16le", "-"]
        p = audio._popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        try:
            while got < want:
                _chk(cancel)
                buf = p.stdout.read(min(1 << 20, want - got))
                if not buf:
                    break
                buf = buf[:len(buf) // 4 * 4]
                if abs(it["vol"] - 1.0) > 0.003:
                    buf = _s16(np.frombuffer(buf, "<i2").astype(np.float32) * float(it["vol"]))
                write(buf)
                got += len(buf)
        finally:
            try:
                p.kill()
            except Exception:
                pass
            p.wait()
    while got < want:                                                         # thieu (manh het tieng / ngan hon) -> im lang cho du
        k = min(1 << 20, want - got)
        write(bytes(k))
        got += k


def _audio_bytes(it, want, has_audio, cancel):
    parts = []
    _audio_piece(it, want, has_audio, parts.append, cancel)
    return b"".join(parts)


def _render_video_audio(pieces, F, out_path, has_audio, cancel, workers=1):
    """Tieng cua video: tung manh (toc do, am luong da nuong) -> PCM stereo 48 kHz dai DUNG so mau cua so khung hinh cua manh do -> AAC.
    workers > 1: cac manh ngan (<= PCM_MEM) duoc giai ma song song nhung van GHI THEO DUNG THU TU -> ket qua giong het chay tuan tu."""
    part = out_path + appinfo.TMP_TAG
    sink = _Sink([audio.ffmpeg(), "-y", "-v", "error", "-f", "s16le", "-ar", str(VSR), "-ac", "2", "-i", "-", "-c:a", "aac", "-b:a", "192k", "-f", "mp4", part])
    pool = ThreadPoolExecutor(max_workers=workers) if workers > 1 else None
    try:
        wants, done = [], 0
        for pc in pieces:
            a0 = int(round(done * VSR / F))
            done += pc["n"]
            wants.append((int(round(done * VSR / F)) - a0) * 4)               # byte stereo s16
        futs, nxt = {}, 0
        for k, pc in enumerate(pieces):
            _chk(cancel)
            it = pc["item"]
            while pool and nxt < len(pieces) and nxt < k + workers + 2:        # giai ma truoc vai manh (RAM <= (workers + 2) x PCM_MEM)
                if pieces[nxt]["item"] is not None and has_audio.get(pieces[nxt]["item"]["path"]) and wants[nxt] <= PCM_MEM:
                    futs[nxt] = pool.submit(_audio_bytes, pieces[nxt]["item"], wants[nxt], has_audio, cancel)
                nxt += 1
            if k in futs:
                sink.write(_wait(futs.pop(k), cancel))
            else:
                _audio_piece(it, wants[k], has_audio, sink.write, cancel)
        sink.close()
        os.replace(part, out_path)
    except BaseException:
        sink.abort()
        _remove(part)
        raise
    finally:
        if pool:
            pool.shutdown(wait=True, cancel_futures=True)


def _wait(fut, cancel):
    """Cho 1 future nhung van bat duoc nut Dung."""
    while True:
        _chk(cancel)
        if wait([fut], timeout=0.3)[0]:
            return fut.result()


@_stoppable
def render_video(items, out_path, W, H, fps, has_audio, progress=lambda p: None, cancel=lambda: False, fast=False):
    """Cac manh (da fuse, co 'eff' = toc do thuc) -> 1 file mp4. -> dict(dur_us, frames, audio).
    Moi manh 1 ffmpeg x264 (khong B-frame de noi tho .h264 khong mat khung) -> noi theo thu tu -> them tieng AAC da canh DUNG khung -> mp4."""
    FRa = fps_ratio(fps)
    FR, F = "%d/%d" % (FRa.numerator, FRa.denominator), float(FRa)
    T0, pieces, total = frame_plan(items, F)
    if total < 1:
        raise GopError("Video quá ngắn để gộp.")
    td = tempfile.mkdtemp(prefix="gop_", dir=os.path.dirname(out_path))
    stop = threading.Event()

    def cx():
        return stop.is_set() or cancel()
    lock, st = threading.Lock(), dict(frames=0)
    any_audio = any(has_audio.get(i["path"]) for i in items)
    apath, all_h264, part = os.path.join(td, "audio.m4a"), os.path.join(td, "all.h264"), out_path + appinfo.TMP_TAG

    def one(k, pc):
        o = os.path.join(td, "p%05d.h264" % k)
        audio._run(_piece_cmd(pc["item"], pc["n"], W, H, FR, o, fast) if pc["kind"] == "v" else _gap_cmd(pc["n"], W, H, FR, o), cancel=cx)
        if not os.path.isfile(o) or os.path.getsize(o) == 0:
            raise GopError("ffmpeg không tạo được đoạn hình thứ %d." % (k + 1))
        with lock:
            st["frames"] += pc["n"]
            progress(min(98.0, 98.0 * st["frames"] / float(total)))
        return o
    workers, aworkers = plan_workers()
    vpool, apool = ThreadPoolExecutor(max_workers=workers), ThreadPoolExecutor(max_workers=1)
    try:
        afut = apool.submit(_render_video_audio, pieces, F, apath, has_audio, cx, aworkers) if any_audio else None
        futs, nxt = {}, 0
        with open(all_h264, "wb") as dst:
            for k in range(len(pieces)):
                while nxt < len(pieces) and nxt < k + workers + 3:                    # ma hoa truoc vai manh, khong de day dia
                    futs[nxt] = vpool.submit(one, nxt, pieces[nxt])
                    nxt += 1
                o = _wait(futs.pop(k), cancel)
                with open(o, "rb") as src:
                    shutil.copyfileobj(src, dst, 1 << 22)
                _remove(o)
        if afut is not None:
            _wait(afut, cancel)
        cmd = [audio.ffmpeg(), "-y", "-v", "error", "-nostdin", "-framerate", FR, "-f", "h264", "-i", all_h264]
        cmd += (["-i", apath, "-map", "0:v:0", "-map", "1:a:0", "-c", "copy"] if afut is not None else ["-c", "copy"])
        cmd += ["-movflags", "+faststart", "-f", "mp4", part]
        audio._run(cmd, cancel=cancel)
        os.replace(part, out_path)
        progress(100.0)
    except BaseException:
        stop.set()
        _remove(part)
        raise
    finally:
        vpool.shutdown(wait=True, cancel_futures=True)
        apool.shutdown(wait=True, cancel_futures=True)
        shutil.rmtree(td, ignore_errors=True)
    return dict(dur_us=int(round(total / F * US)), frames=total, audio=any_audio, t0=T0)


# ================================================================== ghi vao project
def _new_id():
    return uuid.uuid4().hex


def _drop_unused(data, old_segs):
    """Bo vat lieu chi con doan CU dung (doan moi da nam trong track roi). -> so vat lieu da bo."""
    drop = set()
    for s in old_segs:
        drop.add(s.get("material_id"))
        drop.update(s.get("extra_material_refs") or [])
        drop.update(s.get("keyframe_refs") or [])
    used = set()
    for t in data.get("tracks", []):
        for s in t.get("segments") or []:
            used.add(s.get("material_id"))
            used.update(s.get("extra_material_refs") or [])
            used.update(s.get("keyframe_refs") or [])
    drop.discard(None)
    drop -= used
    n = 0
    for name, lst in (data.get("materials") or {}).items():
        if isinstance(lst, list):
            keep = [m for m in lst if not (isinstance(m, dict) and m.get("id") in drop)]
            n += len(lst) - len(keep)
            data["materials"][name] = keep
    return n


def _clone_refs(data, idx, seg, skip):
    """Ban sao cac vat lieu phu cua doan (toc do, kenh am, canvas…) tru loai trong `skip`. Toc do dat lai 1.0."""
    refs = []
    for rid in seg.get("extra_material_refs") or []:
        name, m = idx.get(rid, (None, None))
        if m is None or name in skip:
            continue
        nm = copy.deepcopy(m)
        nm["id"] = _new_id()
        if name == "speeds":
            nm["speed"], nm["mode"], nm["curve_speed"] = 1.0, 0, None
        data["materials"][name].append(nm)
        idx[nm["id"]] = (name, nm)
        refs.append(nm["id"])
    if not any(idx.get(r, (None,))[0] == "speeds" for r in refs):
        nm = {"curve_speed": None, "id": _new_id(), "mode": 0, "speed": 1.0, "type": "speed"}
        data["materials"].setdefault("speeds", []).append(nm)
        idx[nm["id"]] = ("speeds", nm)
        refs.append(nm["id"])
    return refs


def _clone_material(m0, new_path, dur_us, **extra):
    nm = copy.deepcopy(m0)
    old = nm.get("id")
    nid = _new_id()
    nm["id"] = nid
    for k in ("local_material_id", "music_id", "material_id"):
        if nm.get(k) == old:
            nm[k] = nid
    nm["path"] = new_path
    for k in ("name", "material_name"):
        if k in nm:
            nm[k] = os.path.basename(new_path)
    nm["duration"] = int(dur_us)
    if "wave_points" in nm:
        nm["wave_points"] = []
    nm.pop("md5", None)
    nm.update(extra)
    return nm


def _new_segment(data, idx, first, mid, start_us, dur_us, skip):
    ns = copy.deepcopy(first)
    ns["id"] = _new_id()
    ns["material_id"] = mid
    ns["target_timerange"] = {"start": int(start_us), "duration": int(dur_us)}
    ns["source_timerange"] = {"start": 0, "duration": int(dur_us)}
    ns["speed"] = 1.0
    ns["volume"] = 1.0
    ns["common_keyframes"], ns["keyframe_refs"] = [], []
    for k in ("is_tone_modify", "reverse"):
        if k in ns:
            ns[k] = False
    ns["extra_material_refs"] = _clone_refs(data, idx, first, skip)
    return ns


def patch_audio(data, group, path, t0_us, dur_us):
    """Thay MOI clip cua nhom bang 1 clip tren track chinh cua nhom (cac track phu _L2… bi bo). -> so vat lieu da don."""
    idx = align._index(data)
    first = group["segs"][0]
    name, m0 = idx.get(first.get("material_id"), (None, None))
    if m0 is None:
        raise GopError("Không thấy vật liệu audio của đoạn giọng đầu tiên trong project.")
    nm = _clone_material(m0, path, dur_us)
    data["materials"][name].append(nm)
    idx[nm["id"]] = (name, nm)
    ns = _new_segment(data, idx, first, nm["id"], t0_us, dur_us, DROP_KINDS)
    primary = group["tracks"][0]
    old = list(group["segs"])
    gone = {id(t) for t in group["tracks"][1:]}
    data["tracks"] = [t for t in data["tracks"] if id(t) not in gone]
    primary["segments"] = [ns]
    return _drop_unused(data, old)


def patch_video(data, plan, path, dur_us, w, h, has_audio):
    idx = plan["idx"]
    items, tr = plan["items"], plan["track"]
    first = items[0]["seg"]
    name, m0 = idx[first["material_id"]]
    extra = {"width": int(w), "height": int(h)}
    if "has_audio" in m0:
        extra["has_audio"] = bool(has_audio)
    nm = _clone_material(m0, path, dur_us, **extra)
    data["materials"][name].append(nm)
    idx[nm["id"]] = (name, nm)
    ns = _new_segment(data, idx, first, nm["id"], items[0]["ts"], dur_us, DROP_VKINDS)
    old = [i["seg"] for i in items]
    tr["segments"] = [ns]
    return _drop_unused(data, old)


# ================================================================== chay tren project that
def _out_dir_for(clips):
    """Thu muc ghi file giong gop: «gop» trong thu muc dau ra cua tool (cung noi chua mp3 tung cau) -> «Xoa TTS» don luon."""
    p = clips[0]["path"]
    root = projects._out_root(p) if p else ""
    d = os.path.join(root or os.path.dirname(p) or ".", "gop")
    os.makedirs(d, exist_ok=True)
    return d


def _human(n):
    n = float(n)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return "%.0f %s" % (n, u) if u == "B" else "%.1f %s" % (n, u)
        n /= 1024.0


def _probe(path, cache):
    if path not in cache:
        from subvoice import videoinfo
        cache[path] = videoinfo.probe(path)
    return cache[path]


def _video_out_path(first_path, stamp):
    d, b = os.path.dirname(first_path), os.path.splitext(os.path.basename(first_path))[0]
    p, k = os.path.join(d, "%s_%s.mp4" % (b, VPREFIX.rstrip("_"))), 2
    while os.path.exists(p):
        p = os.path.join(d, "%s_%s_%d.mp4" % (b, VPREFIX.rstrip("_"), k))
        k += 1
    return p


def run(project, do_audio=True, do_video=False, log=lambda s: None, progress=lambda p, t: None, cancel=lambda: False, confirm=None, fast=False):
    """Gop clip trong project CapCut da chen TTS (nen chay SAU can chinh). confirm(text) -> bool (hoi 1 lan truoc khi lam). -> dict(msg, changed[, cancelled])."""
    with projects.project_lock(project, wait=0, who="gộp clip"):
        return _run(project, do_audio, do_video, log, progress, cancel, confirm, fast)


def _run(project, do_audio, do_video, log, progress, cancel, confirm, fast):
    t_start = time.time()
    loaded = {}
    files = projects.content_files(project["path"], deep=True, keep=loaded)
    if not files:
        raise GopError("Không đọc được file nội dung của project này (CapCut có thể đã mã hóa).")
    if not (do_audio or do_video):
        raise GopError("Chưa chọn gộp giọng hay gộp video.")
    stamp = time.strftime("%Y%m%d_%H%M%S")
    run_id = uuid.uuid4().hex                                                      # nhan dien MOT lan gop (2 lan gop trong cung 1 giay van tach rieng khi hoan tac)
    work, info, warns = [], [], []
    ref = None
    for f in files:
        data = loaded.pop(f, None) or align._readjson(f)
        idx = align._index(data)
        w = dict(f=f, data=data, groups=[], vplan=None)
        if do_audio:
            for g in find_groups(data):
                if g["merged"] or len(g["segs"]) < 2:
                    continue
                w["groups"].append((g, audio_clips(g, idx)))
        if do_video:
            w["vplan"] = video_plan(data)
        work.append(w)
        if ref is None:
            ref = w
    # ---- tom tat + canh bao (theo file dau tien; cac file con lai giong nhau)
    todo_a = ref["groups"]
    if do_audio:
        if todo_a:
            n = sum(len(c) for _, c in todo_a)
            info.append("Giọng TTS: gộp %d đoạn (%d nhóm track) thành %d clip." % (n, len(todo_a), len(todo_a)))
            if any(not g["aligned"] for g, _ in todo_a):
                warns.append("Giọng TTS CHƯA được căn chỉnh: gộp xong sẽ KHÔNG căn chỉnh theo lời đọc được nữa (muốn căn chỉnh thì bấm 🎯 Tự Căn Chỉnh Audio TRƯỚC).")
            nfx = sum(1 for _, cs in todo_a for c in cs if c["fx"])
            nfade = sum(1 for _, cs in todo_a for c in cs if c["fade"])
            nkf = sum(1 for _, cs in todo_a for c in cs if c["kf"])
            if nfx:
                warns.append("%d đoạn giọng đang có HIỆU ỨNG GIỌNG của CapCut — hiệu ứng không nướng vào file được nên sẽ MẤT sau khi gộp (nghe sẽ khác)." % nfx)
            if nfade:
                warns.append("%d đoạn giọng có mờ dần vào/ra sẽ mất mờ dần." % nfade)
            if nkf:
                warns.append("%d đoạn giọng có keyframe (âm lượng…) sẽ mất keyframe." % nkf)
        else:
            info.append("Giọng TTS: không có gì để gộp (đã gộp rồi, hoặc mỗi track chỉ có 1 đoạn).")
    vp = ref["vplan"]
    vitems = []
    if do_video:
        if vp["blockers"]:
            info.append("Video: " + vp["blockers"][0])
        elif len(vp["items"]) < 2:
            info.append("Video: track chính chỉ có %d đoạn — không cần gộp." % len(vp["items"]))
        else:
            vitems = fuse(vp["items"])
            info.append("Video: gộp %d đoạn (còn %d sau khi nối đoạn liền nhau) thành 1 clip bằng cách RENDER LẠI toàn bộ video chính — rất lâu và tốn ổ đĩa." % (len(vp["items"]), len(vitems)))
            warns.extend(vp["notes"])
    if not todo_a and not vitems:
        return dict(msg="\n".join(info) if info else "Không có gì để gộp.", changed=False)
    if confirm is not None:
        body = "\n".join(info) + ("\n\n⚠ " + "\n⚠ ".join(warns) if warns else "")
        if not confirm(body + "\n\nProject sẽ được ghi đè (có sao lưu %s*, hoàn tác được bằng nút «Hoàn tác gộp»). Hãy đóng CapCut trước.\nTiếp tục gộp?" % appinfo.BAK_TAG):
            return dict(msg="Đã hủy — project không bị thay đổi.", changed=False, cancelled=True)
    for x in info + warns:
        log(x)
    # ---- render (chua dong vao project)
    a_span = (2.0, 35.0 if vitems else 90.0)
    v_span = (35.0 if todo_a else 2.0, 95.0)
    cache, results = {}, []
    ai = 0
    if todo_a:
        for w in work:
            for g, clips in w["groups"]:
                key = audio_key(clips)
                if key in cache:
                    continue
                ai += 1
                out = os.path.join(_out_dir_for(clips), "%s%s_%d.wav" % (PREFIX, stamp, ai))
                progress(a_span[0], "Đang gộp giọng (nhóm %d)…" % ai)
                lo, hi = a_span[0], a_span[1]
                t0, dur = render_audio(clips, out, lambda p, lo=lo, hi=hi: progress(lo + (hi - lo) * p / 100.0, "Đang gộp giọng…"), cancel)
                cache[key] = (out, t0, dur)
                log("Đã gộp %d đoạn giọng thành %s (%.1f giây, %s)." % (len(clips), os.path.basename(out), dur / float(US), _human(os.path.getsize(out))))
    vres = None
    if vitems:
        probes = {}
        p0 = _probe(vitems[0]["path"], probes)
        m0 = vp["idx"][vp["items"][0]["seg"]["material_id"]][1]
        W = int(m0.get("width") or p0["w"]) // 2 * 2
        H = int(m0.get("height") or p0["h"]) // 2 * 2
        fps = p0["fps"]
        has_audio = {}
        for it in vitems:
            has_audio[it["path"]] = bool(_probe(it["path"], probes)["has_audio"])
            it["eff"] = it["sd"] / float(max(1, it["te"] - it["ts"]))
        out = _video_out_path(vitems[0]["path"], stamp)
        est = 0.0
        for it in vitems:
            pr = _probe(it["path"], probes)
            try:
                est += (it["sd"] / float(US)) * (os.path.getsize(it["path"]) / max(1.0, pr["duration"])) * 1.2
            except OSError:
                pass
        free = shutil.disk_usage(os.path.dirname(out)).free
        if est and free < est * 2.3 + 200 * 1048576:
            raise GopError("Không đủ chỗ trống ổ đĩa để gộp video: cần khoảng %s, còn %s tại %s." % (_human(est * 2.3), _human(free), os.path.dirname(out)))
        log("Gộp video: %dx%d, %.3f fps, %s, dự kiến ~%s. Việc này chạy lâu — có thể bấm Dừng bất cứ lúc nào (project chưa bị đụng tới)." %
            (W, H, fps, "có tiếng" if any(has_audio.values()) else "không tiếng", _human(est)))
        progress(v_span[0], "Đang render video gộp…")
        lo, hi = v_span
        r = render_video(vitems, out, W, H, fps, has_audio, lambda p: progress(lo + (hi - lo) * p / 100.0, "Đang render video gộp… %d%%" % int(p)), cancel, fast)
        vres = dict(out=out, W=W, H=H, fps=fps, key=video_key(vitems, fps, (W, H)), **r)
        log("Đã render video gộp: %s (%.1f giây, %s)." % (os.path.basename(out), r["dur_us"] / float(US), _human(os.path.getsize(out))))
    # ---- ghi project (MOT lan / file, co sao luu)
    progress(96, "Đang ghi project…")
    for w in work:
        data, f = w["data"], w["f"]
        did = []
        for g, clips in w["groups"]:
            out, t0, dur = cache[audio_key(clips)]
            patch_audio(data, g, out, t0, dur)
            did.append("giọng %d → 1 clip" % len(clips))
        vsame = bool(vitems and w["vplan"] and not w["vplan"]["blockers"] and len(w["vplan"]["items"]) >= 2)
        if vsame and video_key(fuse(w["vplan"]["items"]), vres["fps"], (vres["W"], vres["H"])) != vres["key"]:
            vsame = False
            log("Bỏ qua phần video của %s: nội dung track video khác với file đầu tiên." % os.path.relpath(f, project["path"]))
        if vsame:
            patch_video(data, w["vplan"], vres["out"], vres["dur_us"], vres["W"], vres["H"], vres["audio"])
            did.append("video %d đoạn → 1 clip" % len(w["vplan"]["items"]))
        if not did:
            continue
        bak = projects.backup_file(f, stamp)
        end = 0
        for t in data.get("tracks", []):
            for s in t.get("segments", []):
                end = max(end, s["target_timerange"]["start"] + s["target_timerange"]["duration"])
        data["duration"] = max(end, 0)
        tmpf = f + appinfo.TMP_TAG
        with open(tmpf, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, ensure_ascii=False))
        os.replace(tmpf, f)
        try:
            projects.add_undo(project, f, bak, kind="gop", stamp=run_id)
        except Exception as e:
            log("Không ghi được thông tin hoàn tác gộp: %s" % e)
        results.append("Đã ghi %s: %s. Sao lưu: %s" % (os.path.relpath(f, project["path"]), ", ".join(did), os.path.basename(bak)))
    progress(100, "Xong")
    results.extend(warns)
    results.append("Xong trong %.0f giây. Mở CapCut kiểm tra; muốn quay lại từng clip riêng: bấm «Hoàn tác gộp»." % (time.time() - t_start))
    return dict(msg="\n".join(info + results), changed=any(r.startswith("Đã ghi") for r in results))


# ================================================================== hoan tac
def undo(project, log=lambda s: None):
    """Khoi phuc project ve truoc lan gop gan nhat (file giong / video da gop van con tren dia, khong bi xoa). -> dict(msg, restored)."""
    with projects.project_lock(project, wait=0, who="hoàn tác gộp"):
        stamp, ents = projects.gop_undo_entries(project)
        if not ents:
            return dict(msg="Không có lần gộp nào để hoàn tác (hoặc bản sao lưu không còn).", restored=0)
        now = time.strftime("%Y%m%d_%H%M%S")
        n = 0
        for f, b in ents:
            projects.backup_file(f, now + "_truoc_hoantac")
            tmp = f + appinfo.TMP_TAG
            shutil.copyfile(b, tmp)
            os.replace(tmp, f)
            n += 1
            log("Đã khôi phục %s từ %s." % (os.path.relpath(f, project["path"]), os.path.basename(b)))
        projects.drop_gop_undo(project, stamp)
        return dict(msg="Đã hoàn tác lần gộp (%d file project khôi phục). Các file đã gộp vẫn còn trên đĩa (thư mục «gop» cạnh file giọng, hoặc «…_gop.mp4» cạnh video) — xóa tay nếu không cần." % n, restored=n)
