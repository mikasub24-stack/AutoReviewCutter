# -*- coding: utf-8 -*-
"""Tao project (ban nhap) CapCut: moi doan tro thang vao video goc + moc cat, khong ma hoa lai."""
import os
import re
import time


def default_drafts_dir():
    import sys
    if sys.platform == "darwin":
        import osx
        return osx.capcut_drafts_dir()
    la = os.environ.get("LOCALAPPDATA", "")
    return os.path.join(la, "CapCut", "User Data", "Projects", "com.lveditor.draft") if la else ""


def _fix_mediainfo():
    """pycapcut ban PyPI nhan thang `track.duration * 1e3`, nhung pymediainfo/MediaInfo moi tra ve CHUOI ('12345.000000') hoac danh sach
    -> 'can't multiply sequence by non-int of type float'. Chuan hoa duration/width/height thanh SO; thieu thi do bang ffmpeg."""
    try:
        import pymediainfo
    except Exception:
        return
    MI = pymediainfo.MediaInfo
    if getattr(MI, "_sc_fixed", False):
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
                                from . import core
                                d = (core.duration(filename) or 0) * 1000.0 or None
                            except Exception:
                                d = None
                        if d is not None:
                            t.duration = d
        except Exception:
            pass
        return info
    MI.parse = staticmethod(parse)
    MI._sc_fixed = True


def register(path, log=lambda s: None):
    """Ghi project vua tao vao danh sach cua CapCut (root_meta_info.json) -> CapCut dang mo co the hien ma khong phai thoat vao lai. Khong bao gio nem loi."""
    try:
        import projects
        return projects.register_draft(path, log)
    except Exception as e:
        log("Không ghi được vào danh sách CapCut: %s" % e)
        return dict(ok=False, added=False, why="%s: %s" % (type(e).__name__, e))


def _compat(path, log):
    """Ha phien ban du lieu cho CapCut 4.8 tro len mo duoc (pycapcut mac dinh ghi 140.0.0 = CapCut 6.7, CapCut cu bao 'project ban moi hon')."""
    try:
        import json, projects
        f = os.path.join(path, "draft_content.json")
        with open(f, "r", encoding="utf-8") as fh:
            base = json.load(fh)
        projects.compat_draft(base, log)
        with open(f, "w", encoding="utf-8") as fh:
            json.dump(base, fh, ensure_ascii=False)
    except Exception as e:
        log("Không hạ được phiên bản dữ liệu project: %s" % e)


def finish(path, log=lambda s: None):
    """Hoan tat project pycapcut da nam san trong thu muc project cua CapCut: (1) ha phien ban du lieu, (2) ghi vao danh sach cua CapCut."""
    _compat(path, log)
    return register(path, log)


def stage_root(drafts_dir):
    """Thu muc TAM de dung project (cung o dia voi thu muc project CapCut de doi ten tuc thi): thu muc cha cua thu muc project (CapCut khong quet o do), khong duoc thi
    ngay trong thu muc project nhung ten bat dau bang dau cham. Khong tao duoc ca hai -> '' (dung truc tiep nhu truoc)."""
    drafts_dir = os.path.abspath(drafts_dir)
    tag = ".autostudio_tmp_%d_%d" % (os.getpid(), int(time.time() * 1000) % 100000000)
    for base in (os.path.dirname(drafts_dir), drafts_dir):
        d = os.path.join(base, tag)
        try:
            os.makedirs(d)
            return d
        except OSError:
            continue
    return ""


def _new_script(cc, drafts_dir, name, w, h):
    """Mo project moi de dung. Dung o thu muc tam (CapCut dang mo khong thay project dang ghi do voi draft_id mau cua pycapcut — nhieu project cung id mau
    la chuyen CapCut bo qua project sau). -> (script, thu muc tam | '')."""
    st = stage_root(drafts_dir)
    if st:
        return cc.DraftFolder(st).create_draft(name, w, h, allow_replace=True), st
    return cc.DraftFolder(drafts_dir).create_draft(name, w, h, allow_replace=True), ""


def _drop(st):
    """Bo thu muc tam khi dung project bi loi/dung giua chung."""
    if st:
        try:
            import shutil
            shutil.rmtree(st, ignore_errors=True)
        except Exception:
            pass


def _commit(drafts_dir, name, st, log):
    """Xong project: ha phien ban, cap draft_id rieng + duong dan dich, roi DOI TEN ca thu muc vao thu muc project CapCut (1 buoc nguyen khoi), roi ghi vao danh sach.
    -> (duong dan cuoi, info). info: dict(ok, added, running, why, via)."""
    final = os.path.join(drafts_dir, name)
    if not st:                                       # khong co thu muc tam: project da nam san trong thu muc CapCut
        info = finish(final, log)
        info["via"] = "direct"
        return final, info
    src = os.path.join(st, name)
    try:
        _compat(src, log)
        n2 = unique_name(drafts_dir, name)          # phong luc build lau co project cung ten moi xuat hien
        final = os.path.join(drafts_dir, n2)
        import projects
        projects.fix_meta(src, final)
        try:
            os.replace(src, final)
        except OSError as e:
            log("Đổi tên thư mục không được (%s) — sao chép." % e)
            import shutil
            shutil.copytree(src, final)
            shutil.rmtree(src, ignore_errors=True)
    finally:
        try:
            import shutil
            shutil.rmtree(st, ignore_errors=True)
        except Exception:
            pass
    info = register(final, log)
    info["via"] = "stage"
    return final, info


# ------------------------------------------------------------------ mo lai CapCut de thay project ngay
def _nowin():
    return 0x08000000 if os.name == "nt" else 0


def capcut_exe():
    """Duong dan CapCut.exe dang chay (mo lai dung ban do) -> neu khong lay duoc thi ban cai mac dinh -> '' neu khong thay."""
    import subprocess, sys
    if sys.platform == "darwin":
        import osx
        return osx.capcut_app()
    if os.name != "nt":
        return ""
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                            "(Get-CimInstance Win32_Process -Filter \"Name='CapCut.exe'\" | Where-Object { $_.ExecutablePath } | Select-Object -First 1 -ExpandProperty ExecutablePath)"],
                           capture_output=True, creationflags=_nowin(), timeout=20)
        p = (r.stdout or b"").decode("utf-8", "ignore").strip().splitlines()
        if p and os.path.isfile(p[0].strip()):
            return p[0].strip()
    except Exception:
        pass
    la = os.environ.get("LOCALAPPDATA", "")
    for c in (os.path.join(la, "CapCut", "Apps", "CapCut.exe"), os.path.join(la, "CapCut", "CapCut.exe")):
        if la and os.path.isfile(c):
            return c
    return ""


def _is_running():
    try:
        import projects
        return projects.capcut_running()
    except Exception:
        return False


def _close_capcut(force=False):
    """Yeu cau CapCut dong (nhe nhang: CapCut tu luu ban nhap). force=True: ep tat (mat thay doi chua luu)."""
    import subprocess, sys
    if sys.platform == "darwin":
        import osx
        osx.capcut_quit(force)
        return
    try:
        subprocess.run(["taskkill"] + (["/F"] if force else []) + ["/T", "/IM", "CapCut.exe"], capture_output=True, creationflags=_nowin(), timeout=20)
    except Exception:
        pass


def _launch(exe):
    import subprocess, sys
    if sys.platform == "darwin":
        import osx
        osx.capcut_launch(exe)
        return
    flags = (0x00000008 | 0x00000200) if os.name == "nt" else 0                 # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP: CapCut song tiep khi Auto Studio dong
    subprocess.Popen([exe], cwd=os.path.dirname(exe) or None, close_fds=True, creationflags=flags)


def restart_capcut(path, log=lambda s: None, force=False, wait=15, sleep=time.sleep):
    """Dong CapCut -> (CapCut tu ghi de danh sach khi thoat) ghi lai project vao danh sach -> mo CapCut lai: project hien ngay.
    Khong ep tat tru khi force=True. -> dict(ok, stuck, launched, why). stuck=True: CapCut khong chiu tat trong `wait` giay (chua ep) -> UI co the hoi ep tat."""
    res = dict(ok=False, stuck=False, launched=False, why="")
    try:
        exe = capcut_exe()
        if not exe:
            res["why"] = "không tìm thấy CapCut.exe để mở lại"
            return res
        _close_capcut(force)
        t0 = time.time()
        while _is_running() and time.time() - t0 < wait:
            sleep(0.5)
        if _is_running():
            res.update(stuck=True, why="CapCut chưa tắt (có thể đang hỏi lưu) — chưa ép tắt để khỏi mất việc")
            return res
        sleep(1.0)                                       # de CapCut ghi xong tep danh sach cua no
        import projects
        projects.register_draft(path, log)               # CapCut vua ghi de danh sach luc thoat -> them lai project
        _launch(exe)
        res.update(ok=True, launched=True)
    except Exception as e:
        res["why"] = "%s: %s" % (type(e).__name__, e)
    return res


def _ask_restart(parent):
    """Hop thoai hoi dong + mo lai CapCut, co o 'lan sau tu lam'. -> (dong y, nho_lua_chon)."""
    import tkinter as tk
    from tkinter import ttk
    res = {"ok": False, "mem": False}
    dlg = tk.Toplevel(parent)
    dlg.title("CapCut đang mở")
    dlg.transient(parent.winfo_toplevel())
    dlg.resizable(False, False)
    tk.Label(dlg, justify="left", wraplength=420, padx=18, pady=14,
             text="Project đã tạo xong nhưng CapCut đang mở nên chưa hiện (CapCut chỉ làm mới danh sách khi khởi động lại, hoặc khi bạn vào rồi thoát một project có sẵn).\n\n"
                  "Đóng CapCut và mở lại ngay để thấy project?\nCapCut tự lưu bản nháp, nhưng hãy chắc bạn không còn việc dở chưa lưu.").pack()
    mem = tk.BooleanVar(value=False)
    tk.Checkbutton(dlg, text="Lần sau tự đóng/mở lại luôn, không hỏi (tắt được ở ô cài đặt SmartCut)", variable=mem, anchor="w", padx=14).pack(fill="x")
    bar = tk.Frame(dlg)
    bar.pack(pady=12)

    def done(ok):
        res["ok"], res["mem"] = ok, bool(mem.get())
        dlg.destroy()
    ttk.Button(bar, text="Đóng và mở lại CapCut", command=lambda: done(True)).pack(side="left", padx=6)
    ttk.Button(bar, text="Để sau", command=lambda: done(False)).pack(side="left", padx=6)
    dlg.protocol("WM_DELETE_WINDOW", lambda: done(False))
    try:
        dlg.update_idletasks()
        top = parent.winfo_toplevel()
        dlg.geometry("+%d+%d" % (top.winfo_rootx() + max(20, (top.winfo_width() - dlg.winfo_width()) // 2), top.winfo_rooty() + max(20, (top.winfo_height() - dlg.winfo_height()) // 3)))
        dlg.grab_set()
    except Exception:
        pass
    dlg.focus_set()
    parent.wait_window(dlg)
    return res["ok"], res["mem"]


def offer_restart(parent, info, path, say=lambda t, p=0: None):
    """Chay o luong giao dien sau khi tao project: CapCut dang mo thi hoi dong + mo lai ngay de thay project (CapCut chi doc danh sach luc khoi dong)."""
    import threading
    from tkinter import messagebox
    try:
        import sys
        if (os.name != "nt" and sys.platform != "darwin") or not _is_running():
            return
        page = getattr(parent, "page", None)
        auto = getattr(page, "v_autocc", None)
        if not (auto is not None and auto.get()):
            ok, mem = _ask_restart(parent)
            if not ok:
                return
            if mem and auto is not None:
                auto.set(True)
                try:
                    page._save()
                except Exception:
                    pass
        box = {}
        say("Đang đóng CapCut để mở lại…", 100)

        def job(force=False):
            box["r"] = restart_capcut(path, force=force)

        def poll(th, force=False):
            if th.is_alive():
                parent.after(300, poll, th, force)
                return
            r = box.get("r") or {}
            if r.get("stuck") and not force:
                if messagebox.askyesno("CapCut chưa tắt", "CapCut chưa chịu tắt (có thể đang hỏi lưu).\n\nÉp tắt CapCut và mở lại? (mất thay đổi chưa lưu trong CapCut)", parent=parent):
                    th2 = threading.Thread(target=job, args=(True,), daemon=True)
                    th2.start()
                    parent.after(300, poll, th2, True)
                else:
                    say("CapCut chưa tắt — hãy tự đóng CapCut rồi mở lại để thấy project.", 100)
                return
            say("Đã mở lại CapCut — project vừa tạo đã nằm trong danh sách." if r.get("ok") else
                "Chưa mở lại được CapCut (%s) — hãy tự đóng và mở lại CapCut để thấy project." % (r.get("why") or "không rõ lý do"), 100)

        th = threading.Thread(target=job, daemon=True)
        th.start()
        parent.after(300, poll, th)
    except Exception:
        pass


def done_note(info):
    """Cau bao ket qua ghi vao danh sach CapCut cho thanh trang thai (noi dung THAT, khong khang dinh khi chua ghi duoc)."""
    info = info or {}
    if info.get("added"):
        if info.get("running"):
            return "Đã ghi vào danh sách CapCut. CapCut đang mở nên chưa hiện — cần đóng và mở lại CapCut (Auto Studio làm giúp)."
        return "Đã ghi vào danh sách CapCut — mở CapCut là thấy project."
    if info.get("ok"):
        return "Project đã nằm trong thư mục CapCut (%s) — mở/mở lại CapCut để thấy." % (info.get("why") or "chưa có danh sách để ghi")
    return "Chưa ghi được vào danh sách CapCut (%s) — project vẫn nằm trong thư mục, mở lại CapCut sẽ thấy." % (info.get("why") or "không rõ lý do")


def make_draft(drafts_dir, name, clips, files, log=lambda s: None):
    """clips: [{v,start,end}], files: list duong dan video. Tra ve duong dan thu muc draft."""
    _fix_mediainfo()
    import pycapcut as cc
    from pycapcut import trange
    if not os.path.isdir(drafts_dir):
        raise RuntimeError("Không thấy thư mục project CapCut:\n%s\nHãy mở CapCut 1 lần, hoặc chọn đúng thư mục." % drafts_dir)
    mats = {}
    for c in clips:
        if c["v"] not in mats:
            mats[c["v"]] = cc.VideoMaterial(files[c["v"]])
    first = mats[clips[0]["v"]]
    name = unique_name(drafts_dir, name)
    script, st = _new_script(cc, drafts_dir, name, first.width, first.height)
    try:
        script.add_track(cc.TrackType.video)
        t = 0.0
        for k, c in enumerate(clips, 1):
            L = c["end"] - c["start"]
            m = mats[c["v"]]
            L = min(L, max(0.1, m.duration / 1e6 - c["start"] - 0.01))
            seg = cc.VideoSegment(m, trange(int(t * 1e6), int(L * 1e6)), source_timerange=trange(int(c["start"] * 1e6), int(L * 1e6)))
            script.add_segment(seg)
            t += L
            log("Thêm đoạn %d/%d" % (k, len(clips)))
        script.save()
        path, info = _commit(drafts_dir, name, st, log)
        return path, t, info
    except BaseException:
        _drop(st)
        raise


def clean_name(name, default=""):
    n = re.sub(r'[\\/:*?"<>|]+', " ", (name or "").strip()).strip(" .")
    return n or default


def unique_name(drafts_dir, name):
    """Tranh ghi de project da co: trung ten thi them (2), (3)..."""
    n, k = name, 2
    while os.path.exists(os.path.join(drafts_dir, n)):
        n = "%s (%d)" % (name, k)
        k += 1
    return n


def stamp():
    return time.strftime("SmartCut_%Y%m%d_%H%M%S")


def fill_holes(clips, total, mats, maxlen=4.0):
    """Cau nao thieu canh: keo dai canh truoc do nhung KHONG qua maxlen giay; con thieu thi de ho (khong keo lech loi)."""
    for i, c in enumerate(clips):
        nxt = clips[i + 1]["t"] if i + 1 < len(clips) else total
        extra = nxt - (c["t"] + c["l"])
        if extra > 0.05:
            room = mats[c["v"]].duration / 1e6 - (c["start"] + c["l"]) - 0.05
            c["l"] += max(0.0, min(extra, room, maxlen - c["l"]))
    if clips and clips[0]["t"] > 0.05:
        clips[0]["t"] = 0.0


def add_bgm(cc, script, bgm_path, total, vol, log=lambda s: None, track="Nhac nen"):
    """Track nhac nen: file lap lien mach phu het `total` giay, am luong `vol` (0-1), vao nhe 1,5 giay, ra dan 3 giay o cuoi."""
    from pycapcut import trange
    from . import bgm as _bgm
    bm = cc.AudioMaterial(bgm_path)
    ln = bm.duration / 1e6
    vol = max(0.0, min(1.0, float(vol)))
    parts = _bgm.tiles(total, ln)
    if not parts:
        return 0
    script.add_track(cc.TrackType.audio, track)
    for k, (t0, L) in enumerate(parts):
        a_us, b_us = int(round(t0 * 1e6)), int(round((t0 + L) * 1e6))
        seg = cc.AudioSegment(bm, trange(a_us, b_us - a_us), source_timerange=trange(0, min(b_us - a_us, bm.duration)), volume=vol)
        fi = min(1.5, L * 0.4) if k == 0 else 0.0
        fo = min(3.0, L * 0.6) if k == len(parts) - 1 else 0.0
        if fi > 0 or fo > 0:
            try:
                seg.add_fade(int(fi * 1e6), int(fo * 1e6))
            except Exception as e:                       # ban pycapcut khac ten ham: bo qua fade, nhac van vao
                log("Bỏ qua mờ vào/ra của nhạc nền: %s" % e)
        script.add_segment(seg, track_name=track)
    log("Nhạc nền: %d đoạn lặp, âm lượng %d %%" % (len(parts), round(vol * 100)))
    return len(parts)


def make_story_draft(drafts_dir, name, clips, files, audio_path, log=lambda s: None, bgm_path=None, bgm_vol=0.12):
    """Project CapCut cho che do 'theo loi review': video tat tieng, 1 track audio review lien mach.
    bgm_path: file nhac nen (WAV tu tong hop, xem bgm.py) -> them 1 track audio rieng, lap lien mach den het audio review, am luong bgm_vol (0.12 = 12 %)."""
    _fix_mediainfo()
    import pycapcut as cc
    from pycapcut import trange
    if not os.path.isdir(drafts_dir):
        raise RuntimeError("Không thấy thư mục project CapCut:\n%s\nHãy mở CapCut 1 lần, hoặc chọn đúng thư mục." % drafts_dir)
    clips = sorted([dict(x) for x in clips], key=lambda c: c["t"])
    mats = {}
    for c in clips:
        if c["v"] not in mats:
            mats[c["v"]] = cc.VideoMaterial(files[c["v"]])
    am = cc.AudioMaterial(audio_path)
    fill_holes(clips, am.duration / 1e6, mats)
    first = mats[clips[0]["v"]]
    name = unique_name(drafts_dir, name)
    script, st = _new_script(cc, drafts_dir, name, first.width, first.height)
    try:
        script.add_track(cc.TrackType.video)
        # co nhac nen thi 2 track audio phai co ten rieng (pycapcut bat buoc khi co tu 2 track cung loai)
        at = dict(track_name="Loi review") if bgm_path else {}
        script.add_track(cc.TrackType.audio, "Loi review") if bgm_path else script.add_track(cc.TrackType.audio)
        cur, prev_us = 0.0, 0
        for k, c in enumerate(clips, 1):
            m = mats[c["v"]]
            L = min(c["l"], max(0.1, m.duration / 1e6 - c["start"] - 0.01))
            # noi sat nhau tren dong thoi gian (khong ho), giu dong bo voi loi o dau moi cau
            t0 = c["t"]
            L = min(L, am.duration / 1e6 - t0)           # canh cuoi: cat ngan cho vua het audio, khong thua
            if L < 0.05:
                continue
            # lam tron o RANH GIOI (khong cat bot tung so): int(a)+int(b) co the hon int(a+b) 1 micro-giay -> pycapcut bao 'SegmentOverlap'
            # khi do dai canh le (che do cat theo nhip loi); canh dung sat nhau thi khong sao
            a_us = max(int(round(t0 * 1e6)), prev_us)
            b_us = int(round((t0 + L) * 1e6))
            if b_us - a_us < 50000:
                continue
            script.add_segment(cc.VideoSegment(m, trange(a_us, b_us - a_us),
                                               source_timerange=trange(int(round(c["start"] * 1e6)), b_us - a_us), volume=0.0))
            prev_us = b_us
            cur = t0 + L
            log("Thêm cảnh %d/%d" % (k, len(clips)))
        script.add_segment(cc.AudioSegment(am, trange(0, am.duration)), **at)
        if bgm_path:
            add_bgm(cc, script, bgm_path, am.duration / 1e6, bgm_vol, log)
        script.save()
        path, info = _commit(drafts_dir, name, st, log)
        return path, cur, info
    except BaseException:
        _drop(st)
        raise
