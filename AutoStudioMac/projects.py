# -*- coding: utf-8 -*-
"""Danh sach project CapCut (kem anh bia) + chen track audio TTS vao project co san (hoac tao project moi)."""
import copy, glob, hashlib, json, math, os, re, shutil, subprocess, sys, threading, time
import appinfo
import textfx
import voicefx

FROZEN = appinfo.FROZEN
NOWIN = 0x08000000 if os.name == "nt" else 0


def default_drafts_dirs():
    out = []
    la = os.environ.get("LOCALAPPDATA", "")
    if la:
        out.append(os.path.join(la, "CapCut", "User Data", "Projects", "com.lveditor.draft"))
    home = os.path.expanduser("~")
    out += [os.path.join(home, "Movies", "CapCut", "User Data", "Projects", "com.lveditor.draft"),
            os.path.join(home, "AppData", "Local", "CapCut", "User Data", "Projects", "com.lveditor.draft")]
    return out


def default_drafts_dir():
    for p in default_drafts_dirs():
        if os.path.isdir(p):
            return p
    return default_drafts_dirs()[0]


def _readjson(p):
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _looks_json(p):
    try:
        with open(p, "rb") as f:
            h = f.read(64).lstrip(b"\xef\xbb\xbf \r\n\t")
        return h[:1] == b"{"
    except Exception:
        return False


def content_files(folder, deep=False, keep=None):
    """Cac file noi dung project co the doc duoc (JSON thuong). Ma hoa/khong doc duoc thi khong co trong danh sach.
    deep=False: chi nhin vai byte dau (nhanh, de liet ke); deep=True: doc het va kiem tra du khoa (luc chen).
    keep: dict -> luu noi dung da doc {duong_dan: du_lieu} de nguoi goi khong phai doc + parse lai file (project dai: vai chuc MB moi file)."""
    cands = [os.path.join(folder, "draft_content.json"), os.path.join(folder, "draft_info.json")]
    cands += glob.glob(os.path.join(folder, "Timelines", "*", "draft_info.json")) + glob.glob(os.path.join(folder, "Timelines", "*", "draft_content.json"))
    ok = []
    for p in cands:
        if not os.path.isfile(p):
            continue
        if deep:
            d = _readjson(p)
            if isinstance(d, dict) and "tracks" in d and "materials" in d:
                ok.append(p)
                if keep is not None:
                    keep[p] = d
        elif _looks_json(p):
            ok.append(p)
    return ok


def cover_path(folder):
    for n in ("draft_cover.jpg", "draft_cover.jpeg", "draft_cover.png", "cover.jpg", "cover.png"):
        p = os.path.join(folder, n)
        if os.path.isfile(p):
            return p
    g = glob.glob(os.path.join(folder, "Timelines", "*", "*cover*"))
    return g[0] if g else ""


def list_projects(root):
    """-> [{name, folder, path, cover, mtime, dur, state}] moi nhat truoc. state: ok | khoa (khong doc duoc/ma hoa)."""
    out = []
    if not os.path.isdir(root):
        return out
    for d in os.listdir(root):
        p = os.path.join(root, d)
        if d.startswith(".") or not os.path.isdir(p):
            continue
        meta = _readjson(os.path.join(p, "draft_meta_info.json")) or {}
        has_any = os.path.isfile(os.path.join(p, "draft_content.json")) or os.path.isfile(os.path.join(p, "draft_info.json")) or bool(meta) or os.path.isdir(os.path.join(p, "Timelines"))
        if not has_any:
            continue
        mt = 0.0
        for n in ("draft_content.json", "draft_info.json", "draft_meta_info.json"):
            f = os.path.join(p, n)
            if os.path.isfile(f):
                mt = max(mt, os.path.getmtime(f))
        tm = meta.get("tm_draft_modified")
        if isinstance(tm, (int, float)) and tm > 1e12:
            mt = max(mt, tm / 1e6)
        dur = meta.get("tm_duration") or 0
        files = content_files(p)
        out.append(dict(name=(meta.get("draft_name") or d), folder=d, path=p, cover=cover_path(p), mtime=mt, dur=(dur / 1e6 if dur and dur > 1e4 else 0.0),
                        state="ok" if files else "khoa"))
    out.sort(key=lambda x: -x["mtime"])
    return out


def canvas_of(project):
    """Kich thuoc khung hinh (rong, cao) cua project, hoac None neu khong doc duoc. Chi doc 1 lan khi mo hop thoai chon vi tri."""
    try:
        for f in content_files(project["path"]):
            cc = (_readjson(f) or {}).get("canvas_config") or {}
            w, h = int(cc.get("width") or 0), int(cc.get("height") or 0)
            if w > 0 and h > 0:
                return w, h
    except Exception:
        pass
    return None


# ------------------------------------------------------------------ anh bia
def load_cover(path, w, h, cache_dir, ffmpeg_exe="ffmpeg"):
    """Tra ve PhotoImage (Tk) co kich thuoc <= w x h, hoac None. Dung Pillow neu co, khong thi ffmpeg doi sang PNG."""
    import tkinter as tk
    if not path or not os.path.isfile(path):
        return None
    try:
        from PIL import Image, ImageTk
        im = Image.open(path)
        im.thumbnail((w, h))
        return ImageTk.PhotoImage(im.convert("RGB"))
    except ImportError:
        pass
    except Exception:
        return None
    try:
        os.makedirs(cache_dir, exist_ok=True)
        key = re.sub(r"\W+", "_", path)[-80:] + "_%d_%d_%d.png" % (w, h, int(os.path.getmtime(path)))
        dst = os.path.join(cache_dir, key)
        if not os.path.isfile(dst):
            subprocess.run([ffmpeg_exe, "-y", "-v", "error", "-i", path, "-vf", "scale=%d:%d:force_original_aspect_ratio=decrease" % (w, h), "-frames:v", "1", dst],
                           capture_output=True, creationflags=NOWIN, timeout=30)
        return tk.PhotoImage(file=dst) if os.path.isfile(dst) else None
    except Exception:
        return None


def capcut_running():
    """CapCut dang mo? (chen audio khi CapCut mo thi CapCut co the ghi de len thay doi)."""
    if sys.platform == "darwin":
        import osx
        return osx.capcut_running()
    if os.name != "nt":
        return False
    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq CapCut.exe", "/NH"], capture_output=True, creationflags=NOWIN, timeout=10)
        return b"CapCut.exe" in (r.stdout or b"")
    except Exception:
        return False


# ------------------------------------------------------------------ khoa project: nhieu tac vu cung chay, khong ghi de len nhau
class ProjectBusy(RuntimeError):
    pass


_PTL, _PTK = threading.Lock(), {}


class project_lock:
    """with project_lock(project, wait=0, who='…'): ... Chi MOT tac vu ghi vao 1 project tai 1 thoi diem (ke ca giua 2 cua so chuong trinh).
    wait=0: bao ban ngay (ProjectBusy); wait=N: cho toi N giay (dung cho buoc chen TTS - da doc xong, khong de mat cong)."""

    def __init__(self, project, wait=0, who=""):
        self.key = os.path.abspath(project["path"])
        self.name, self.wait, self.who = project.get("name", ""), wait, who
        d = os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR, "locks")
        os.makedirs(d, exist_ok=True)
        self.file = os.path.join(d, hashlib.md5(self.key.lower().encode("utf-8")).hexdigest() + ".lock")
        self.tl, self.have_file = None, False

    def _busy(self):
        return ProjectBusy("Project '%s' đang được tác vụ khác ghi (chèn TTS / căn chỉnh / xóa). Đợi tác vụ đó xong rồi thử lại." % self.name)

    def __enter__(self):
        with _PTL:
            self.tl = _PTK.setdefault(self.key, threading.Lock())
        t0 = time.time()
        while not self.tl.acquire(False):
            if time.time() - t0 >= self.wait:
                raise self._busy()
            time.sleep(0.2)
        try:
            while True:
                try:
                    fd = os.open(self.file, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                    os.write(fd, ("%d %s" % (os.getpid(), self.who)).encode("utf-8"))
                    os.close(fd)
                    self.have_file = True
                    return self
                except FileExistsError:
                    try:
                        if time.time() - os.path.getmtime(self.file) > 1800:      # khoa bo quen (chuong trinh bi tat giua chung)
                            os.remove(self.file)
                            continue
                    except OSError:
                        pass
                    if time.time() - t0 >= self.wait:
                        raise self._busy()
                    time.sleep(0.2)
        except BaseException:
            self.tl.release()
            raise

    def __exit__(self, *a):
        if self.have_file:
            try:
                os.remove(self.file)
            except OSError:
                pass
        self.tl.release()


def project_busy(project):
    """True neu project dang bi tac vu khac ghi."""
    try:
        with project_lock(project, wait=0):
            return False
    except ProjectBusy:
        return True


# ------------------------------------------------------------------ chen audio
def _fix_mediainfo():
    """pycapcut ban PyPI nhan thang `track.duration * 1e3`; pymediainfo moi co the tra ve CHUOI/danh sach -> loi. Chuan hoa thanh SO."""
    try:
        import pymediainfo
    except Exception:
        return
    MI = pymediainfo.MediaInfo
    if getattr(MI, "_ct_fixed", False):
        return
    orig = MI.parse
    try:
        import osx as _osx
    except Exception:
        _osx = None

    def num(v):
        if isinstance(v, (list, tuple)):
            for x in v:
                r = num(x)
                if r is not None:
                    return r
            return None
        if isinstance(v, str):
            try:
                return float(v.strip())
            except ValueError:
                m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*[A-Za-z]*\s*$", v)
                return float(m.group(1)) if m else None
        return v

    def parse(filename, *a, **k):
        info = _osx.mediainfo_parse(orig, filename, *a, **k) if _osx else orig(filename, *a, **k)
        try:
            groups = [list(getattr(info, g, None) or []) for g in ("video_tracks", "audio_tracks", "image_tracks", "general_tracks")]
            for grp in groups:
                for t in grp:
                    for at in ("duration", "width", "height"):
                        v = getattr(t, at, None)
                        if isinstance(v, (str, list, tuple)):
                            r = num(v)
                            setattr(t, at, int(round(r)) if (at != "duration" and r is not None) else r)
            gen = groups[3][0] if groups[3] else None
            for grp in groups[:2]:
                for t in grp[:1]:
                    if getattr(t, "duration", None) is None:
                        d = getattr(gen, "duration", None) if gen is not None else None
                        if d is None:
                            try:
                                import audio
                                d = audio.probe_duration(filename) * 1000.0 or None
                            except Exception:
                                d = None
                        if d is not None:
                            t.duration = d
        except Exception:
            pass
        return info
    MI.parse = staticmethod(parse)
    MI._ct_fixed = True


def list_blur_effects():
    """Hieu ung lam mo co trong pycapcut dang cai -> [(khoa, nhan, ghi chu)] (rong neu khong co pycapcut)."""
    try:
        _fix_mediainfo()
        import pycapcut as cc
        import blurfx
        return blurfx.available(cc)
    except Exception:
        return []


def list_voice_effects():
    """Hieu ung giong cua CapCut (bo loc giong + nhan vat giong) quet tu pycapcut dang cai -> [dict] (xem voicefx.scan). Rong neu ban pycapcut khong co."""
    try:
        import pycapcut as cc
        return voicefx.scan(cc)
    except Exception:
        return []


def list_fonts(include_vip=False):
    """Phong chu CAPCUT (danh sach co san trong pycapcut.FontType; CapCut tu tai phong khi mo project): [(ten hien thi, ten thanh vien)], sap theo ten.
    Phong VIP (can CapCut Pro) bi an tru khi include_vip. Rong neu thu vien khong co danh sach."""
    try:
        import pycapcut as cc
        members = list(cc.FontType)
    except Exception:
        return []
    out = []
    for m in members:
        try:
            v = m.value
            if getattr(v, "is_vip", False) and not include_vip:
                continue
            out.append((str(v.name), str(m.name)))
        except Exception:                                    # ban pycapcut la / hong 1 muc: bo muc do, giu cac muc con lai
            continue
    out.sort(key=lambda x: x[0].lower())
    return out


def sub_style_of(cc, sub, log=lambda s: None):
    """sub = dict(font=<ten thanh vien FontType>|None, size=<co chu CapCut>) -> (TextStyle, FontType|None). (giu lai cho tuong thich; ban moi dung font_and_size)"""
    size, font = font_and_size(cc, sub, log)
    return cc.TextStyle(size=size, align=1, auto_wrapping=True), font


def font_and_size(cc, sub, log=lambda s: None):
    """sub = dict(font=<ten thanh vien FontType>|None, size=<co chu CapCut>, ...) -> (co chu, FontType|None)."""
    sub = sub or {}
    try:
        size = float(sub.get("size") or 5.0)
    except (TypeError, ValueError):
        size = 5.0
    size = max(1.0, min(60.0, size))
    font = None
    nm = sub.get("font")
    if nm:
        try:
            font = cc.FontType[nm]
        except Exception:
            log("Không thấy phông '%s' trong danh sách CapCut — dùng phông mặc định." % nm)
    return size, font


def covers_dir():
    return os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR, "covers")


def _subtitle_fragment(cc, srt_path, name, size, sub, log):
    """Track phu de tu SRT: kieu chu (mau / vien / nen bo goc / bong) + vi tri theo `sub` (xem textfx.import_subs)."""
    sub = sub or {}
    px, font = font_and_size(cc, sub, log)
    use, tmpf = srt_path, None
    try:                                                         # 1 track phu de khong cho 2 dong chong gio (pycapcut bao SegmentOverlap -> mat ca phu de): cat bot cuoi dong lan sang dong ke
        import srtio, tempfile
        ents = srtio.load_srt(srt_path)
        fit, n = srtio.no_overlap(ents)
        if not fit:
            raise ValueError("file SRT không có dòng phụ đề nào")
        fd, tmpf = tempfile.mkstemp(suffix=".srt", prefix="phude_fit_")      # LUON viet lai SRT sach (dau ',' , dong trong, so thu tu...) vi pycapcut doc SRT rat nghiem: 1 dong la = mat ca track phu de
        os.close(fd)
        srtio.write_srt(fit, tmpf)
        use = tmpf
        if n:
            log("Phụ đề: %d dòng sát/chồng giờ dòng kế nên đã chỉnh nhẹ phần cuối (giữ nguyên giờ bắt đầu)." % n)
        rep = srtio.audit_srt(srtio.read_text(srt_path))
        if srtio.audit_needs_look(rep):                                    # dong trong chen giua chu / 2 cau dinh nhau / cau trong: ghi ro SO DONG de nguoi dung kiem tra (khong tu y bo chu)
            log("⚠ Phụ đề: tệp SRT có chỗ bất thường (%d câu trong tệp, chèn %d câu; chữ được giữ lại, không bỏ):" % (rep["cues"], len(fit)))
            for ln in srtio.audit_lines(rep):
                log("   • " + ln)
    except Exception as e:                                       # noqa
        log("Không chuẩn hóa được giờ phụ đề (%s) — dùng nguyên file SRT." % str(e)[:100])
    try:
        return textfx.import_subs(cc, lambda: cc.ScriptFile(size[0], size[1]), use, name, sub.get("look"), font, px, sub.get("pos"), log)
    finally:
        if tmpf:
            try:
                os.remove(tmpf)
            except OSError:
                pass


MAX_VOL = 6.3          # CapCut cho tang toi da ~ +16 dB (6.3 lan)


def db_to_vol(db):
    """dB (nhu o CapCut) -> he so am luong trong project. 0 dB = 1.0; <= -60 dB = tat tieng (0); toi da +16 dB."""
    try:
        db = float(db)
    except (TypeError, ValueError):
        return 1.0
    if db <= -60.0:
        return 0.0
    return min(MAX_VOL, 10.0 ** (db / 20.0))


def vol_to_db(vol):
    """He so am luong -> dB (lam tron 0.1); 0 -> -60."""
    try:
        v = float(vol)
    except (TypeError, ValueError):
        return 0.0
    return -60.0 if v <= 0.001 else round(20.0 * math.log10(v), 1)


def _audio_segment(cc, am, tr, vol=1.0, speed=1.0, pitch=False, src=None):
    """AudioSegment co am luong `vol` (1.0 = giu nguyen), toc do `speed` (1.0 = giu nguyen; CapCut hien 'Toc do' tren clip) va `pitch` (tick 'Thay doi cao do am thanh'
    khi doi toc do). `tr` = khoang tren timeline SAU khi doi toc do, `src` = khoang nguon (0, do dai file that) khi speed != 1.
    Ban pycapcut khong nhan tham so nao thi gan thuoc tinh sau khi tao."""
    vol = 1.0 if vol is None else max(0.0, min(MAX_VOL, float(vol)))
    kw = {}
    if abs(vol - 1.0) >= 0.005:
        kw["volume"] = vol
    fast = speed is not None and abs(float(speed) - 1.0) >= 0.005 and src is not None
    if fast:
        kw["speed"], kw["source_timerange"] = float(speed), src
        if pitch:
            kw["change_pitch"] = True
    try:
        return cc.AudioSegment(am, tr, **kw)
    except TypeError:
        extra = {k: kw.pop(k) for k in ("change_pitch",) if k in kw}
        try:
            seg = cc.AudioSegment(am, tr, **kw)
        except TypeError:
            seg = cc.AudioSegment(am, tr)
            for k, v in kw.items():
                if k != "source_timerange":
                    setattr(seg, k, v)
        for k, v in extra.items():
            setattr(seg, k, v)
        return seg


def scale_video_volume(data, vol):
    """Dat am luong `vol` (0..6.3, 1.0 = goc) cho cac doan video CHINH cua project (bo qua track do tool tao: TTS_...). -> so doan da dat."""
    vol = max(0.0, min(MAX_VOL, float(vol)))
    n = 0
    for t in data.get("tracks", []):
        if t.get("type") != "video" or (t.get("name") or "").startswith("TTS_"):
            continue
        for sg in t.get("segments", []):
            sg["volume"] = vol
            n += 1
    return n


def set_tone_modify(frag, ids):
    """Bat 'Thay doi cao do am thanh' cua CapCut (truong is_tone_modify cua doan audio) cho cac doan co id trong `ids`, ghi THANG vao JSON — khong phu thuoc ban pycapcut
    co nhan tham so change_pitch hay khong. -> so doan da bat."""
    n = 0
    for t in frag.get("tracks", []):
        if t.get("type") != "audio":
            continue
        for sg in t.get("segments") or []:
            if sg.get("id") in ids:
                sg["is_tone_modify"] = True
                n += 1
    return n


def _build_base(pieces, track, srt_path, subs, size, log, sub, vfx, tvol, issues):
    """Phan khong phu thuoc project: track audio (+ track phu) va track phu de. -> (frag, fsub|None)."""
    _fix_mediainfo()
    import pycapcut as cc
    from pycapcut import trange
    tmp = cc.ScriptFile(size[0], size[1])
    tmp.add_track(cc.TrackType.audio, track)
    vlog = voicefx.once(log)
    nfx = 0
    built = []                                                          # (start_us, end_us, segment)
    pitch_ids = set()                                                   # clip co toc do != 1 va nguoi dung tick 'Doi cao do' -> ghi thang is_tone_modify vao JSON (ban pycapcut cu khong nhan change_pitch)
    for k, p in enumerate(pieces, 1):
        am = cc.AudioMaterial(p["file"])
        spd = float(p.get("speed") or 1.0)                              # toc do dat tren clip trong CapCut (1.0 = clip chay dung toc do file)
        if abs(spd - 1.0) < 0.005:
            spd = 1.0
        mat = int(am.duration) if getattr(am, "duration", 0) else 0
        d = min(int(round(p["dur"] * 1e6)), mat) if mat else int(round(p["dur"] * 1e6))      # spd == 1: do dai tren timeline = do dai file
        src = None
        if spd != 1.0:
            sd = int(round(p["dur"] * spd * 1e6))                       # p["dur"] = do dai tren timeline sau khi doi toc do -> do dai file that = dur * toc do
            sd = min(sd, mat) if mat else sd
            src, d = trange(0, sd), int(round(sd / spd))
        if d <= 0:
            continue
        t0 = int(round(p["pos"] * 1e6))
        seg = _audio_segment(cc, am, trange(t0, d), tvol, spd, bool(p.get("pitch")), src)
        if spd != 1.0 and p.get("pitch"):
            pitch_ids.add(getattr(seg, "segment_id", None))
        if vfx:
            nfx += voicefx.apply(cc, seg, vfx, vlog)
        built.append((t0, t0 + d, seg))
    # moi cau dung DUNG moc SRT; cau chong len nhau (giong doc dai hon khung) -> sang track phu TTS_CapCut_L2, _L3... (CapCut khong cho 2 doan chong len nhau trong 1 track)
    lane_end = []
    for t0, t1, seg in sorted(built, key=lambda x: (x[0], x[1])):
        ln = next((i for i, e in enumerate(lane_end) if e <= t0), None)
        if ln is None:
            ln = len(lane_end)
            lane_end.append(0)
            if ln:
                tmp.add_track(cc.TrackType.audio, "%s_L%d" % (track, ln + 1))
        lane_end[ln] = t1
        tmp.add_segment(seg, track if ln == 0 else "%s_L%d" % (track, ln + 1))
    if len(lane_end) > 1:
        log("Có câu giọng đọc dài hơn khung SRT nên chồng lên câu sau: xếp thành %d track audio (%s…) — các câu vẫn đúng mốc SRT, không bị đẩy lùi." % (len(lane_end), track))
    if vfx and pieces:
        log("Hiệu ứng giọng CapCut: đã gắn %d lượt vào %d đoạn audio. CapCut sẽ tự tải hiệu ứng khi mở project (cần mạng lần đầu)." % (nfx, len(pieces)) if nfx else
            "Hiệu ứng giọng CapCut: không gắn được hiệu ứng nào (giọng vẫn được chèn bình thường).")
    frag = json.loads(tmp.dumps())
    pitch_ids.discard(None)
    if pitch_ids:
        n = set_tone_modify(frag, pitch_ids)
        log("Đã bật «Thay đổi cao độ âm thanh» (is_tone_modify) cho %d/%d clip giọng đổi tốc độ." % (n, len(pitch_ids)))
    fsub = None
    if subs and srt_path:
        try:
            fsub = _subtitle_fragment(cc, srt_path, track + "_phude", size, sub, log)
        except Exception as e:
            log("Không thêm được phụ đề: %s: %s" % (type(e).__name__, str(e)[:150]))
            issues.append("Phụ đề KHÔNG được thêm (%s: %s)." % (type(e).__name__, str(e)[:120]))
    return frag, fsub


def _note(issues, msg):
    if msg not in issues:
        issues.append(msg)


def _build_fragment(pieces, mode, srt_path, track, subs, size, log, sub=None, data=None, vfx=None, tvol=1.0, issues=None, cache=None):
    """Dung phan 'tracks + materials' cua track audio (va phu de, vung che sub) bang pycapcut tren ban nhap tam. -> dict (noi dung draft tam).
    pieces rong + subs = CHI CHU (khong co giong). data = noi dung project dang chen (de biet video ma che sub); None = project moi (chua co video).
    vfx = danh sach hieu ung giong ('scene:..', 'tone:..' - xem voicefx.py) gan vao MOI doan audio; None / rong = khong co.
    tvol = am luong cac doan giong (1.0 = giu nguyen)."""
    issues = issues if issues is not None else []
    key = (track, tuple(size), srt_path, bool(subs), len(pieces))
    hit = (cache or {}).get(key)
    if hit is None:
        sub_issues = []
        frag, fsub = _build_base(pieces, track, srt_path, subs, size, log, sub, vfx, tvol, sub_issues)
        hit = (frag, fsub, sub_issues)
        if cache is not None:
            cache[key] = hit
    else:
        log("Dùng lại phần giọng + phụ đề đã dựng cho file nội dung trước (không dựng lại).")
    frag, fsub, sub_issues = (copy.deepcopy(hit[0]), copy.deepcopy(hit[1]), hit[2]) if cache is not None else hit
    for m in sub_issues:
        _note(issues, m)
    cover = (sub or {}).get("cover")
    if cover and cover.get("mode") not in (None, "off"):
        if data is None:
            log("Project mới chưa có video nên không che sub cũ được (chỉ có khi chèn vào project đã có video).")
        else:
            try:
                _fix_mediainfo()
                import pycapcut as cc
                f3 = textfx.add_cover(cc, data, cover, size, track + "_che", covers_dir(), log, skip=is_tts_track)
                info = (f3 or {}).get("_cover") or {}
                if f3 is None:
                    _note(issues, "Không che được sub cũ: project không có đoạn video chính.")
                elif info.get("kind") == "none":
                    _note(issues, "Blur KHÔNG làm được (%s) — chưa thêm lớp che mờ; chữ vẫn thêm bình thường." % (info.get("why") or "lỗi không rõ"))
                if f3:
                    _merge(frag, f3)                           # che sub TRUOC, chu SAU: CapCut xep lop theo thu tu track (track sau nam tren) -> chu luon nam tren lop che
            except Exception as e:
                log("Không che được sub cũ: %s: %s" % (type(e).__name__, str(e)[:150]))
                _note(issues, "Không che được sub cũ (%s: %s)." % (type(e).__name__, str(e)[:120]))
    if fsub:
        _merge(frag, fsub)
    return frag


def _merge(target, frag):
    """Noi track + vat lieu moi vao noi dung project co san (khong dong vao cai cu)."""
    tm = target.setdefault("materials", {})
    for k, lst in (frag.get("materials") or {}).items():
        if isinstance(lst, list) and lst:
            tm.setdefault(k, [])
            if isinstance(tm[k], list):
                tm[k].extend(lst)
    ids = {t.get("id") for t in target.get("tracks", [])}
    for t in frag.get("tracks", []):
        if t.get("segments") and t.get("id") not in ids:
            target.setdefault("tracks", []).append(t)
    target["duration"] = max(int(target.get("duration") or 0), int(frag.get("duration") or 0))


def backup_file(f, stamp):
    """Sao luu f -> f.bak_autostudio_<stamp> (them _2, _3… neu trung ten de khong bao gio de len ban sao luu truoc do)."""
    b, k = f + appinfo.BAK_TAG + stamp, 2
    while os.path.exists(b):
        b = "%s%s%s_%d" % (f, appinfo.BAK_TAG, stamp, k)
        k += 1
    shutil.copy2(f, b)
    return b


def insert_audio(project, pieces, track=appinfo.TRACK, srt_path=None, subs=False, log=lambda s: None, sub=None, vfx=None, tvol=1.0, svol=None, issues=None, replace=True, stats=None, vspeed=None):
    """Chen cac doan audio (pieces: [{file,pos,dur}], giay) thanh MOT track moi vao project co san. Sao luu truoc. -> danh sach file da sua.
    vfx: danh sach hieu ung giong gan vao moi doan (xem voicefx.py). tvol: am luong giong doc (1.0 = giu nguyen).
    svol: am luong video goc (None = khong dong vao video; so 0..2 = dat am luong cho cac doan video chinh).
    vspeed: toc do video goc (None = khong dong vao; so khac = DAT toc do nay cho cac doan video chinh nhu o «Toc do» cua CapCut). pieces / SRT giu nguyen moc (SRT lay sau khi da chinh toc do video thi da theo timeline moi)."""
    with project_lock(project, wait=600, who="chen TTS"):
        return _insert_audio(project, pieces, track, srt_path, subs, log, sub, vfx, tvol, svol, issues, replace, stats, vspeed)


KEEP_OLD_TTS = os.environ.get("AUTOSTUDIO_KEEP_OLD_TTS") == "1"                  # =1: chen lan nua thi GIU track TTS cu (ban <= 2.5.60: moi lan chen them mot lop _2, _3...)


def _replace_old_tts(data, pieces, srt_path, subs, sub, log, issues, stats):
    """Chay lai 'Tao giong cho tep SRT' vao CUNG project: bo track giong / phu de / lop che sub do lan truoc chen de lan nay thay vao, khong ghi 2 lop chong nhau."""
    kinds = set()
    if pieces:
        kinds.add("audio")
    if subs and srt_path:
        kinds.add("text")
    cv = (sub or {}).get("cover")
    if cv and cv.get("mode") not in (None, "off"):
        kinds.add("video")
    old = [t for t in data.get("tracks", []) if is_tts_track(t) and t.get("type") in kinds]
    if not old:
        return
    if any(is_tts_track(t) and t.get("type") == "audio" and "_aligned" in (t.get("name") or "") for t in data.get("tracks", [])):
        _note(issues, "Project này đã «Tự Căn Chỉnh Audio» nên KHÔNG tự thay track TTS cũ (xóa sẽ làm lệch video). Muốn tạo lại giọng: đóng CapCut, bấm 🗑 «Xóa text & audio TTS khỏi project» (mục 4) trước, rồi chạy lại — nếu không sẽ có thêm 1 lớp giọng/phụ đề nữa.")
        return
    st = strip_tts(data, kinds)
    if stats is not None:
        stats["tracks"] = stats.get("tracks", 0) + st["tracks"]
        stats["segments"] = stats.get("segments", 0) + st["segments"]
    log("Đã thay thế bản chèn cũ: bỏ %d track TTS (%d đoạn) lần trước rồi chèn bản mới — không bị ghi 2 lần." % (st["tracks"], st["segments"]))


def _insert_audio(project, pieces, track, srt_path, subs, log, sub=None, vfx=None, tvol=1.0, svol=None, issues=None, replace=True, stats=None, vspeed=None):
    loaded = {}
    files = content_files(project["path"], deep=True, keep=loaded)
    if not files:
        raise RuntimeError("Không đọc được file nội dung của project này (CapCut có thể đã mã hóa, hoặc project chưa có nội dung).\n"
                           "Hãy dùng chế độ 'Tạo project mới' hoặc kéo file audio đã xuất vào CapCut.")
    done = []
    stamp = time.strftime("%Y%m%d_%H%M%S")
    if issues is None:
        issues = []
    cache = {}                                                              # giong + phu de dung 1 lan cho ca 2-3 file noi dung (draft_content / draft_info / Timelines)
    for f in files:
        data = loaded.pop(f, None) or _readjson(f)
        cc = data.get("canvas_config") or {}
        size = (int(cc.get("width") or 1920), int(cc.get("height") or 1080))
        if replace and not KEEP_OLD_TTS:
            _replace_old_tts(data, pieces, srt_path, subs, sub, log, issues, stats)       # trong bo nho; ban sao luu (backup_file) lay tu file goc tren dia ngay sau do
        if vspeed is not None:                                                  # doi toc do video TRUOC khi them track moi (giong / phu de dat theo moc SRT, SRT da theo timeline moi)
            import align
            r = align.set_main_speed(data, vspeed)
            log(("Đã đặt tốc độ video gốc = %.2fx cho %d đoạn video (timeline %s %.1f giây); chữ / nhãn dán / hiệu ứng đi theo hình." % (vspeed, r["segments"], "dài thêm" if r["added"] >= 0 else "ngắn đi", abs(r["added"])))
                if r["changed"] else ("Video gốc đã ở tốc độ %.2fx — giữ nguyên." % vspeed if any(t.get("type") == "video" for t in data.get("tracks", [])) else "Không thấy đoạn video chính nào để đổi tốc độ."))
        names = {t.get("name") or "" for t in data.get("tracks", [])}
        nm, k = track, 2
        while any(n == nm or n.startswith(nm + "_") for n in names):          # trung ca track phu de (_phude) / che sub (_che) cua lan truoc thi doi ten
            nm = "%s_%d" % (track, k)
            k += 1
        frag = _build_fragment(pieces, "insert", srt_path, nm, subs, size, log, sub, data, vfx, tvol, issues, cache)
        bak = backup_file(f, stamp)
        _merge(data, frag)
        if svol is not None:
            k = scale_video_volume(data, svol)
            log("Đã đặt âm lượng video gốc = %+.1f dB cho %d đoạn video." % (vol_to_db(svol), k) if k else "Không thấy đoạn video chính nào để chỉnh âm lượng video gốc.")
        tmpf = f + appinfo.TMP_TAG
        with open(tmpf, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, ensure_ascii=False))                 # dumps + 1 lan ghi (json.dump ghi tung manh nho, cham hon nhieu voi project dai)
        os.replace(tmpf, f)
        done.append(f)
        log("Đã chèn vào %s: %s (bản sao lưu: %s)" % (os.path.relpath(f, project["path"]), ("track '%s' (%d đoạn audio)" % (nm, len(pieces))) if pieces else "phụ đề (không có audio)", os.path.basename(bak)))
    return done


def unique_name(root, name):
    n, k = name, 2
    while os.path.exists(os.path.join(root, n)):
        n = "%s (%d)" % (name, k)
        k += 1
    return n


# Phien ban du lieu ghi vao project MOI. Thu vien pycapcut mac dinh ghi new_version=140.0.0 / app_version=6.7.0 (theo CapCut 6.7): CapCut 4.8 chi mo duoc project co
# new_version toi 121.0.0 nen se bao "project tao bang ban moi hon" va KHONG mo. Ghi 110.0.0 (cung moc ma thu vien goc pyJianYingDraft da kiem chung): CapCut 4.8 mo duoc, cac ban 5.x-9.x
# mo duoc va tu nang cap len ban cua minh. Chi doi 3 truong nhan phien ban, khong dong vao noi dung track/vat lieu. Project co san (chen vao) KHONG bi doi phien ban.
COMPAT_NEW_VERSION = "110.0.0"
COMPAT_FILE_VERSION = 360000
COMPAT_APP_VERSION = "4.8.0"


def compat_draft(base, log=lambda s: None):
    """Ha nhan phien ban cua noi dung project moi xuong muc CapCut 4.8 tro len deu mo duoc. -> (new_version cu, app_version cu)."""
    old = (base.get("new_version"), (base.get("platform") or {}).get("app_version"))
    base["new_version"] = COMPAT_NEW_VERSION
    base["version"] = COMPAT_FILE_VERSION
    for k in ("platform", "last_modified_platform"):
        d = base.get(k)
        if isinstance(d, dict):
            d["app_version"] = COMPAT_APP_VERSION
    if old[0] != COMPAT_NEW_VERSION:
        log("Project mới ghi phiên bản dữ liệu %s (thay vì %s) để CapCut 4.8 trở lên đều mở được." % (COMPAT_NEW_VERSION, old[0] or "?"))
    return old


def create_project(root, name, pieces, srt_path=None, subs=False, size=(1920, 1080), log=lambda s: None, sub=None, vfx=None, tvol=1.0, issues=None):
    """Tao project (ban nhap) CapCut MOI chi co track audio TTS (+ phu de). -> duong dan thu muc."""
    _fix_mediainfo()
    import pycapcut as cc
    if not os.path.isdir(root):
        raise RuntimeError("Không thấy thư mục project CapCut:\n%s\nHãy chọn đúng thư mục project." % root)
    name = unique_name(root, re.sub(r'[\\/:*?"<>|]+', " ", name).strip() or "CapCut_TTS")
    script = cc.DraftFolder(root).create_draft(name, size[0], size[1], allow_replace=False)
    frag = _build_fragment(pieces, "new", srt_path, appinfo.TRACK, subs, size, log, sub, None, vfx, tvol, issues)
    # chep thang noi dung da dung vao ban nhap moi
    base = json.loads(script.dumps())
    _merge(base, frag)
    base["tracks"] = [t for t in base["tracks"] if t.get("segments")]
    compat_draft(base, log)
    with open(os.path.join(root, name, "draft_content.json"), "w", encoding="utf-8") as fh:
        json.dump(base, fh, ensure_ascii=False)
    log("Đã tạo project mới '%s'" % name)
    register_draft(os.path.join(root, name), log)
    return os.path.join(root, name)


# ------------------------------------------------------------------ ghi project moi vao DANH SACH cua CapCut (khong phai thoat vao lai)
_IDX_KEYS = {                                  # mau 1 muc trong all_draft_store (CapCut 4.8 that); dung khi chua co muc nao de lay mau
    "draft_cloud_last_action_download": False, "draft_cloud_purchase_info": "", "draft_cloud_template_id": "", "draft_cloud_tutorial_info": "",
    "draft_cloud_videocut_purchase_info": "", "draft_cover": "", "draft_fold_path": "", "draft_id": "", "draft_is_ai_shorts": False, "draft_is_invisible": False,
    "draft_json_file": "", "draft_name": "", "draft_new_version": "", "draft_root_path": "", "draft_timeline_materials_size": 0, "draft_type": "",
    "tm_draft_cloud_completed": "", "tm_draft_cloud_modified": 0, "tm_draft_create": 0, "tm_draft_modified": 0, "tm_draft_removed": 0, "tm_duration": 0}


_PYCC_TEMPLATE_ID = "792BD5DA-E961-4821-B10E-F51E4683DEC0"        # draft_id trong mau draft_meta_info.json cua pycapcut (moi project tao ra deu mang id nay)


def _fwd(p):
    return os.path.abspath(p).replace("\\", "/")


def fix_meta(draft_dir, final_dir=None):
    """Dien draft_meta_info.json cua project pycapcut vua tao (ten, duong dan, draft_id MOI, thoi gian, thoi luong). final_dir: thu muc project se nam SAU KHI chuyen vao
    thu muc project cua CapCut (tao o thu muc tam roi doi ten: CapCut khong bao gio thay project dang ghi do voi id mau cua pycapcut). -> thoi luong (micro giay)."""
    final = os.path.abspath(final_dir or draft_dir)
    root, name = os.path.dirname(final), os.path.basename(final)
    fold = _fwd(final)
    now_us = int(time.time() * 1e6)
    dur = 0
    cj = _readjson(os.path.join(draft_dir, "draft_content.json")) or {}
    try:
        dur = int(cj.get("duration") or 0)
    except (TypeError, ValueError):
        dur = 0
    # id project: mau cua pycapcut dung CHUNG 1 draft_id cho moi project -> cap id moi (neu trung id da co trong danh sach / la id mau)
    data0 = _readjson(os.path.join(root, "root_meta_info.json"))
    ids = {str(e.get("draft_id")) for e in ((data0 or {}).get("all_draft_store") or []) if isinstance(e, dict)} if isinstance(data0, dict) else set()
    mp = os.path.join(draft_dir, "draft_meta_info.json")
    meta = _readjson(mp)
    if isinstance(meta, dict):
        ch = dict(draft_name=name, draft_fold_path=fold, draft_root_path=_fwd(root))
        if not meta.get("draft_id") or str(meta.get("draft_id")) in ids or str(meta.get("draft_id")).upper() == _PYCC_TEMPLATE_ID:
            import uuid
            ch["draft_id"] = str(uuid.uuid4()).upper()
        if os.path.isfile(os.path.join(draft_dir, "draft_cover.jpg")):
            ch["draft_cover"] = fold + "\\draft_cover.jpg"
        if not meta.get("tm_draft_create"):
            ch["tm_draft_create"] = now_us
        ch["tm_draft_modified"] = now_us
        if dur:
            ch["tm_duration"] = dur
        if any(meta.get(k) != v for k, v in ch.items()):
            meta.update(ch)
            _write_json(mp, meta)
    return dur


def register_draft(draft_dir, log=lambda s: None):
    """Sau khi tao project bang pycapcut: (1) dien thong tin con trong trong draft_meta_info.json (ten, duong dan, thoi gian, thoi luong) nhu CapCut tu ghi,
    (2) them 1 muc vao root_meta_info.json CAI CUNG THU MUC (danh sach ban nhap CapCut nap vao bo nho). CapCut dang mo chi doc lai danh sach khi nao no muon -> co the van phai
    quay ve trang chu / mo lai; CapCut tu ghi de tep nay khi thoat nhung khi mo lai no quet thu muc nen project van con. Tra ve dict(ok, index, added, running, why).
    KHONG bao gio nem loi (tao project da xong, day chi la buoc phu)."""
    res = dict(ok=False, index="", added=False, running=False, why="")
    try:
        draft_dir = os.path.abspath(draft_dir)
        root, name = os.path.dirname(draft_dir), os.path.basename(draft_dir)
        idx = os.path.join(root, "root_meta_info.json")
        res["index"] = idx
        fold = _fwd(draft_dir)
        now_us = int(time.time() * 1e6)
        # (1) draft_meta_info.json
        dur = fix_meta(draft_dir)
        meta = _readjson(os.path.join(draft_dir, "draft_meta_info.json"))
        # (2) root_meta_info.json
        if not os.path.isfile(idx):
            res["why"] = "chưa có root_meta_info.json trong thư mục project (CapCut sẽ quét thư mục khi mở)"
            res["ok"] = True
            return res
        data = _readjson(idx)
        if not isinstance(data, dict) or not isinstance(data.get("all_draft_store"), list):
            res["why"] = "root_meta_info.json không đọc được/khác định dạng — không đụng tới"
            return res
        store = data["all_draft_store"]
        norm = lambda x: os.path.normcase(os.path.abspath(str(x or "").replace("/", os.sep)))
        if any(norm(e.get("draft_fold_path")) == norm(fold) for e in store if isinstance(e, dict)):
            res["ok"], res["why"] = True, "đã có trong danh sách"
            return res
        tmpl = next((e for e in reversed(store) if isinstance(e, dict) and e), None)
        ent = {k: (type(v)() if not isinstance(v, bool) else False) for k, v in (tmpl or _IDX_KEYS).items()}      # cung bo khoa voi muc co san cua CapCut dang cai
        did = (meta or {}).get("draft_id") or ""
        if not did:
            import uuid
            did = str(uuid.uuid4()).upper()
        ent.update({k: v for k, v in dict(
            draft_cover=(fold + "\\draft_cover.jpg") if os.path.isfile(os.path.join(draft_dir, "draft_cover.jpg")) else "", draft_fold_path=fold, draft_id=did,
            draft_json_file=fold + "\\draft_content.json", draft_name=name, draft_root_path=_fwd(root), tm_draft_create=now_us, tm_draft_modified=now_us, tm_duration=dur,
            draft_is_invisible=False, tm_draft_removed=0).items() if k in ent or tmpl is None})
        bak = idx + ".bak_autostudio_" + time.strftime("%Y%m%d")
        if not os.path.exists(bak):
            shutil.copy2(idx, bak)
        store.insert(0, ent)
        if isinstance(data.get("draft_ids"), int):
            data["draft_ids"] += 1
        tmpf = idx + appinfo.TMP_TAG
        with open(tmpf, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))          # gon nhu CapCut tu ghi
        os.replace(tmpf, idx)
        res.update(ok=True, added=True, running=capcut_running())
        log("Đã ghi project '%s' vào danh sách CapCut (root_meta_info.json)." % name)
    except Exception as e:
        res["why"] = "%s: %s" % (type(e).__name__, e)
        log("Ghi vào danh sách CapCut lỗi (không sao, mở lại CapCut vẫn thấy): %s" % res["why"])
    return res


# ------------------------------------------------------------------ du an nho de CapCut TAI cac hieu ung lam mo
PROBE_NAME = "AutoStudio_TaiMo"
PROBE_SEC = 3
PROBE_MARK = "autostudio_probe.json"


def _probe_video(total_sec):
    """Video mau ngan (ffmpeg testsrc) cho du an tai hieu ung -> duong dan | '' (khong tao duoc: du an van co thanh hieu ung)."""
    try:
        import audio
        out_dir = os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR, "probe")
        os.makedirs(out_dir, exist_ok=True)
        f = os.path.join(out_dir, "mau_%ds.mp4" % total_sec)
        if not (os.path.isfile(f) and os.path.getsize(f) > 1000):
            r = subprocess.run([audio.ffmpeg(), "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30", "-t", str(total_sec), "-pix_fmt", "yuv420p", f],
                               capture_output=True, creationflags=NOWIN, timeout=60)
            if r.returncode != 0 or not os.path.isfile(f):
                return ""
        return f
    except Exception:
        return ""


def create_blur_probe(root, keys, log=lambda s: None):
    """Tao project nho «AutoStudio_TaiMo» trong thu muc project CapCut: mot video mau + mot thanh HIEU UNG cho tung hieu ung lam mo trong `keys` (moi thanh PROBE_SEC giay, theo thu tu).
    Mo project nay trong CapCut: CapCut tu tai hieu ung chua co ve may (can mang) — sau do chon dung hieu ung trong tool. -> (duong dan project, [(khoa, nhan) da dua vao], [khoa khong co trong pycapcut])."""
    _fix_mediainfo()
    import pycapcut as cc
    from pycapcut import trange
    import blurfx
    if not os.path.isdir(root):
        raise RuntimeError("Không thấy thư mục project CapCut:\n%s\nHãy chọn đúng thư mục project (mục 4)." % root)
    got, missing = [], []
    for k in dict.fromkeys(keys):
        m = blurfx.member(cc, k)
        (got if m is not None else missing).append((k, m) if m is not None else k)
    if not got:
        raise RuntimeError("Bản pycapcut đang cài không có hiệu ứng nào trong danh sách.")
    old = os.path.join(root, PROBE_NAME)
    if os.path.isfile(os.path.join(old, PROBE_MARK)):           # project tai hieu ung do chinh tool tao lan truoc: lam moi, khong de chong chat nhieu ban
        shutil.rmtree(old, ignore_errors=True)
    name = unique_name(root, PROBE_NAME)
    script = cc.DraftFolder(root).create_draft(name, 1280, 720, allow_replace=False)
    total = PROBE_SEC * len(got)
    vf = _probe_video(total)
    if vf:
        try:
            script.add_track(cc.TrackType.video, "video")
            script.add_segment(cc.VideoSegment(cc.VideoMaterial(vf), trange(0, total * 1_000_000)), "video")
        except Exception as e:
            log("Không thêm được video mẫu (%s: %s) — project chỉ có các thanh hiệu ứng." % (type(e).__name__, str(e)[:100]))
    script.add_track(cc.TrackType.effect, "AS_Mo")
    for i, (k, m) in enumerate(got):
        script.add_effect(m, trange(i * PROBE_SEC * 1_000_000, PROBE_SEC * 1_000_000), "AS_Mo", params=blurfx.level_params(m, blurfx.DEFAULT_LEVEL))
    try:                                                       # nhan so thu tu tren moi thanh (de biet thanh nao la hieu ung nao)
        script.add_track(cc.TrackType.text, "AS_Nhan")
        for i, (k, m) in enumerate(got):
            script.add_segment(cc.TextSegment("%d. %s" % (i + 1, blurfx.label_of(k)), trange(i * PROBE_SEC * 1_000_000, PROBE_SEC * 1_000_000)), "AS_Nhan")
    except Exception as e:
        log("Không thêm được nhãn số thứ tự (%s: %s)." % (type(e).__name__, str(e)[:100]))
    base = json.loads(script.dumps())
    base["tracks"] = [t for t in base["tracks"] if t.get("segments")]
    compat_draft(base)
    with open(os.path.join(root, name, "draft_content.json"), "w", encoding="utf-8") as fh:
        json.dump(base, fh, ensure_ascii=False)
    with open(os.path.join(root, name, PROBE_MARK), "w", encoding="utf-8") as fh:
        json.dump({"by": appinfo.NAME, "effects": [k for k, _ in got]}, fh, ensure_ascii=False)
    log("Đã tạo project tải hiệu ứng '%s' (%d hiệu ứng, mỗi thanh %d giây)." % (name, len(got), PROBE_SEC))
    return os.path.join(root, name), [(k, blurfx.label_of(k)) for k, _ in got], missing


# ------------------------------------------------------------------ doi chieu nut «Thay doi cao do am thanh»
def pitch_report(project):
    """Doc lai project: cac doan audio co doi toc do — bao so doan BAT / TAT «Thay doi cao do am thanh» (is_tone_modify). Neu co ca doan bat lan tat (vd ban bat tay 1 clip
    trong CapCut) thi in cac truong khac nhau giua hai loai de doi chieu. -> van ban."""
    files = content_files(project["path"], deep=True)
    if not files:
        return "Không đọc được nội dung project."
    data = _readjson(files[0]) or {}
    mats = {}
    for lst in (data.get("materials") or {}).values():
        if isinstance(lst, list):
            for m in lst:
                if isinstance(m, dict) and m.get("id"):
                    mats[m["id"]] = m
    on, off, ex_on, ex_off = 0, 0, None, None
    for t in data.get("tracks", []):
        if t.get("type") != "audio":
            continue
        for sg in t.get("segments") or []:
            if abs(float(sg.get("speed") or 1.0) - 1.0) < 0.005:
                continue
            if sg.get("is_tone_modify"):
                on += 1
                ex_on = ex_on or sg
            else:
                off += 1
                ex_off = ex_off or sg
    if not on and not off:
        return "Project chưa có clip audio nào đổi tốc độ (≠ 1.0x)."
    out = ["Clip audio đổi tốc độ: %d. «Thay đổi cao độ âm thanh» BẬT: %d, TẮT: %d." % (on + off, on, off)]
    if ex_on and ex_off:
        def flat(sg):
            d = {k: v for k, v in sg.items() if k not in ("id", "material_id", "target_timerange", "source_timerange", "render_index", "extra_material_refs")}
            for rid in sg.get("extra_material_refs") or []:
                m = mats.get(rid)
                if m and m.get("type") == "speed":
                    d.update({"speed_material." + k: v for k, v in m.items() if k != "id"})
            return d
        a, b = flat(ex_on), flat(ex_off)
        diff = ["%s: bật=%s | tắt=%s" % (k, json.dumps(a.get(k), ensure_ascii=False)[:60], json.dumps(b.get(k), ensure_ascii=False)[:60]) for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
        out.append("Khác nhau giữa clip bật và clip tắt: " + ("; ".join(diff) if diff else "(không khác trường nào)"))
    return "\n".join(out)


# ------------------------------------------------------------------ don dep: xoa giong TTS + phu de da chen
TTS_NAME = re.compile(r"^TTS_(?:CapCut|AutoStudio)(?:_\d+)?(?:_L\d+)?(?:_aligned)?(?:_phude|_che)?$")      # _N = lan chen thu N; _L2, _L3 = track phu chua cau chong len nhau
UNDO_FILE = "autostudio_align_undo.json"


def is_tts_track(t):
    return bool(TTS_NAME.match(t.get("name") or ""))


def _write_json(path, data):
    tmpf = path + appinfo.TMP_TAG
    with open(tmpf, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False)
    os.replace(tmpf, path)


def _undo_list(project):
    d = _readjson(os.path.join(project["path"], UNDO_FILE))
    return d if isinstance(d, list) else []


def add_undo(project, content_file, backup_file, **extra):
    """Tu can chinh ghi lai: ban sao luu TRUOC khi can chinh (de 'Xoa TTS' tra video ve nhu cu).
    extra: kind='gop' (+ stamp) cho ban sao luu truoc khi GOP clip (gop.py) - loai nay KHONG dung de tra video ve truoc luc can chinh, chi de «Hoan tac gop»."""
    lst = _undo_list(project)
    e = dict(file=os.path.relpath(content_file, project["path"]), backup=os.path.basename(backup_file), time=time.strftime("%Y-%m-%d %H:%M:%S"))
    e.update(extra)
    lst.append(e)
    _write_json(os.path.join(project["path"], UNDO_FILE), lst)


def _undo_backup(project, content_file):
    """Ban sao luu TRUOC LAN CAN CHINH gan nhat (bo qua ban sao luu cua lan gop clip)."""
    rel = os.path.relpath(content_file, project["path"])
    for e in reversed(_undo_list(project)):
        if e.get("file") == rel and e.get("kind") != "gop":
            p = os.path.join(os.path.dirname(content_file), e.get("backup", ""))
            if os.path.isfile(p) and content_files_ok(p):
                return p
    return None


def gop_undo_entries(project):
    """Cac muc hoan tac cua lan GOP gan nhat: (stamp, [(file_noi_dung, file_sao_luu)]). Khong co -> (None, [])."""
    lst = [e for e in _undo_list(project) if e.get("kind") == "gop"]
    if not lst:
        return None, []
    stamp = lst[-1].get("stamp")
    out = []
    for e in lst:
        if e.get("stamp") != stamp:
            continue
        f = os.path.join(project["path"], e.get("file", ""))
        b = os.path.join(os.path.dirname(f), e.get("backup", ""))
        if os.path.isfile(b) and content_files_ok(b):
            out.append((f, b))
    return stamp, out


def drop_gop_undo(project, stamp=None):
    """Bo cac muc hoan tac gop (cua lan `stamp`, hoac TAT CA neu stamp None). Xoa tay het project dang co track TTS thi cac ban sao luu nay khong con dung."""
    lst = _undo_list(project)
    keep = [e for e in lst if not (e.get("kind") == "gop" and (stamp is None or e.get("stamp") == stamp))]
    if len(keep) != len(lst):
        p = os.path.join(project["path"], UNDO_FILE)
        if keep:
            _write_json(p, keep)
        else:
            try:
                os.remove(p)
            except OSError:
                pass


def content_files_ok(p):
    d = _readjson(p)
    return isinstance(d, dict) and "tracks" in d and "materials" in d


def _mat_index(data):
    idx = {}
    for lst in (data.get("materials") or {}).values():
        if isinstance(lst, list):
            for m in lst:
                if isinstance(m, dict) and m.get("id"):
                    idx[m["id"]] = m
    return idx


def _out_root(path):
    """Thu muc dau ra cua tool chua file audio nay (nhan ra bang bao_cao.txt / placements.json)."""
    for d in (os.path.dirname(path), os.path.dirname(os.path.dirname(path))):
        if d and (os.path.isfile(os.path.join(d, "bao_cao.txt")) or os.path.isfile(os.path.join(d, "placements.json"))):
            return d
    return ""


def tts_info(project):
    """Dem nhung gi se bi xoa (khong ghi gi). -> dict(files, tracks, audio, text, aligned, can_restore, dirs)."""
    files = content_files(project["path"], deep=True)
    if not files:
        raise RuntimeError("Không đọc được file nội dung của project này (CapCut có thể đã mã hóa).")
    info = dict(files=files, tracks=0, audio=0, text=0, cover=0, aligned=False, can_restore=False, dirs=[])
    dirs = set()
    for f in files:
        d = _readjson(f)
        idx = _mat_index(d)
        for t in d.get("tracks", []):
            if not is_tts_track(t):
                continue
            info["tracks"] += 1
            n = len(t.get("segments") or [])
            if t.get("type") == "audio":
                info["audio"] += n
                if (t.get("name") or "").endswith("_aligned") or "_aligned" in (t.get("name") or ""):
                    info["aligned"] = True
                for s in t.get("segments") or []:
                    p = (idx.get(s.get("material_id")) or {}).get("path") or ""
                    r = _out_root(p) if p else ""
                    if r:
                        dirs.add(r)
            elif t.get("type") == "video":
                info["cover"] += n
            else:
                info["text"] += n
        if _undo_backup(project, f):
            info["can_restore"] = True
    info["dirs"] = sorted(dirs)
    return info


def strip_tts(data, kinds=None):
    """Bo cac track TTS (giong + phu de) khoi noi dung project + don vat lieu khong con ai dung. -> dict thong ke.
    kinds: None = moi track TTS; hoac tap loai track ('audio' = giong, 'text' = phu de, 'video' = lop che sub) - chi bo cac loai do."""
    gone, keep = [], []
    for t in data.get("tracks", []):
        (gone if is_tts_track(t) and (kinds is None or t.get("type") in kinds) else keep).append(t)
    drop = set()
    for t in gone:
        for s in t.get("segments") or []:
            drop.add(s.get("material_id"))
            drop.update(s.get("extra_material_refs") or [])
            drop.update(s.get("keyframe_refs") or [])
    data["tracks"] = keep
    used = set()
    for t in keep:
        for s in t.get("segments") or []:
            used.add(s.get("material_id"))
            used.update(s.get("extra_material_refs") or [])
            used.update(s.get("keyframe_refs") or [])
    drop.discard(None)
    drop -= used
    nm = 0
    for name, lst in (data.get("materials") or {}).items():
        if isinstance(lst, list):
            keepm = [m for m in lst if not (isinstance(m, dict) and m.get("id") in drop)]
            nm += len(lst) - len(keepm)
            data["materials"][name] = keepm
    end = 0
    for t in keep:
        for s in t.get("segments") or []:
            tr = s.get("target_timerange") or {}
            end = max(end, int(tr.get("start") or 0) + int(tr.get("duration") or 0))
    data["duration"] = end
    return dict(tracks=len(gone), segments=sum(len(t.get("segments") or []) for t in gone), materials=nm)


def remove_tts(project, restore_video=False, log=lambda s: None):
    """Xoa track giong TTS + phu de da chen (sao luu truoc). restore_video=True: neu da tu can chinh thi tra video/phu de ve nhu truoc luc can chinh.
    -> dict(msg, tracks, segments, restored)."""
    with project_lock(project, wait=0, who="xoa TTS"):
        return _remove_tts(project, restore_video, log)


def _remove_tts(project, restore_video, log):
    files = content_files(project["path"], deep=True)
    if not files:
        raise RuntimeError("Không đọc được file nội dung của project này (CapCut có thể đã mã hóa).")
    stamp = time.strftime("%Y%m%d_%H%M%S")
    tot = dict(tracks=0, segments=0, materials=0)
    restored = 0
    for f in files:
        cur = _readjson(f)
        data, from_bak = cur, None
        if restore_video:
            b = _undo_backup(project, f)
            if b:
                data, from_bak = _readjson(b), b
        if not any(is_tts_track(t) for t in data.get("tracks", [])):
            log("%s: không có track TTS để xóa." % os.path.relpath(f, project["path"]))
            continue
        st = strip_tts(data)
        bak = backup_file(f, stamp)
        _write_json(f, data)
        for k in tot:
            tot[k] += st[k]
        if from_bak:
            restored += 1
            log("Đã trả video về trạng thái trước khi căn chỉnh (từ %s)." % os.path.basename(from_bak))
        log("Đã xóa %d track (%d đoạn) khỏi %s. Sao lưu bản trước khi xóa: %s" % (st["tracks"], st["segments"], os.path.relpath(f, project["path"]), os.path.basename(bak)))
    if restored:
        try:
            os.remove(os.path.join(project["path"], UNDO_FILE))
        except OSError:
            pass
    elif tot["tracks"]:
        drop_gop_undo(project)                                                    # TTS da bi xoa: ban sao luu «truoc khi gop» khong con khop voi project nua
    msg = ("Đã xóa %d track TTS (%d đoạn audio / phụ đề / lớp che) khỏi project '%s'." % (tot["tracks"], tot["segments"], project["name"])) if tot["tracks"] else "Project không có gì để xóa."
    if restored:
        msg += " Video đã được trả về trước khi căn chỉnh."
    return dict(msg=msg, restored=restored, **tot)


def delete_output_dirs(dirs, log=lambda s: None):
    """Xoa thu muc audio da tao (chi thu muc co dau hieu cua tool). -> so thu muc da xoa."""
    n = 0
    for d in dirs:
        if d and os.path.isdir(d) and (os.path.isfile(os.path.join(d, "bao_cao.txt")) or os.path.isfile(os.path.join(d, "placements.json"))) and len(os.path.abspath(d)) > 12:
            try:
                shutil.rmtree(d)
                n += 1
                log("Đã xóa thư mục audio: %s" % d)
            except OSError as e:
                log("Không xóa được %s: %s" % (d, e))
    return n


def find_empty_output_dirs(folder, tag):
    """Thu muc con cua `folder` co `tag` trong ten (vd '(Auto Studio') va KHONG chua file nao (chi thu muc rong long nhau) -> list duong dan."""
    out = []
    try:
        names = os.listdir(folder) if folder and os.path.isdir(folder) else []
    except OSError:
        return out
    for n in names:
        d = os.path.join(folder, n)
        if tag not in n or not os.path.isdir(d):
            continue
        has_file = False
        for _, _, fs in os.walk(d):
            if fs:
                has_file = True
                break
        if not has_file:
            out.append(d)
    return sorted(out)


def delete_empty_dirs(dirs, log=lambda s: None):
    """Xoa thu muc rong (khong co file nao ben trong). -> so thu muc da xoa. Co file thi bo qua."""
    n = 0
    for d in dirs:
        if not d or not os.path.isdir(d) or len(os.path.abspath(d)) <= 12:
            continue
        if any(fs for _, _, fs in os.walk(d)):
            continue
        try:
            shutil.rmtree(d)
            n += 1
            log("Đã xóa thư mục rỗng: %s" % d)
        except OSError as e:
            log("Không xóa được %s: %s" % (d, e))
    return n


def drop_unfinished_dir(d):
    """Thu muc dau ra do lan tao giong bi huy/loi de lai (chua co bao_cao.txt/placements.json = chua xong, chua project nao tro toi) -> xoa. Da xong thi giu."""
    try:
        if d and os.path.isdir(d) and len(os.path.abspath(d)) > 12 and not (os.path.isfile(os.path.join(d, "bao_cao.txt")) or os.path.isfile(os.path.join(d, "placements.json"))):
            shutil.rmtree(d, ignore_errors=True)
    except OSError:
        pass


def dir_size(d):
    t = 0
    for r, _, fs in os.walk(d):
        for f in fs:
            try:
                t += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return t
