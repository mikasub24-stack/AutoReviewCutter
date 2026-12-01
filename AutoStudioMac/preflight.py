# -*- coding: utf-8 -*-
"""Kiem tra TRUOC KHI build (build.bat tu goi):  python preflight.py [--free-cv2] [--fix-opencv] [--nuitka]
 - Dam bao dung Python, du file can chep, du thu vien (so voi requirements.txt), CHI CO 1 ban OpenCV 4.x (rapidocr hay keo them opencv-python 5.x de len nhau -> thieu DLL -> Nuitka loi).
 - Bao loi ro rang NGAY (vai giay) thay vi sau 30 phut bien dich.
 - --free-cv2: tim chuong trinh Python dang GIU file cv2.pyd (pip se bao "Access is denied ... cv2.pyd" khi cai / go OpenCV) va hoi de dong chung.
Thoat 0 = san sang build. Chi dung ASCII de cmd.exe hien thi dung."""
import os, sys, shutil, subprocess, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
ok_all = True


def say(s):
    print(s, flush=True)


def fail(s):
    global ok_all
    ok_all = False
    say("[LOI] " + s)


def pip(*args):
    return subprocess.call([sys.executable, "-m", "pip"] + list(args))


def site_dirs():
    import site, sysconfig
    out = []
    for k in ("purelib", "platlib"):
        try:
            out.append(sysconfig.get_paths()[k])
        except Exception:
            pass
    try:
        out += site.getsitepackages()
    except Exception:
        pass
    try:
        out.append(site.getusersitepackages())
    except Exception:
        pass
    seen, res = set(), []
    for d in out:
        if d and d not in seen and os.path.isdir(d):
            seen.add(d)
            res.append(d)
    return res


PS_LOCKS = r"""
$dir = $env:CV2_DIR
foreach ($p in Get-Process) {
  try { $mods = $p.Modules } catch { continue }
  foreach ($m in $mods) {
    if ($m.FileName -and $m.FileName.StartsWith($dir, [System.StringComparison]::OrdinalIgnoreCase)) {
      $cmd = ''
      try { $cmd = (Get-CimInstance Win32_Process -Filter ("ProcessId=" + $p.Id)).CommandLine } catch {}
      Write-Output ('{0}|{1}|{2}' -f $p.Id, $p.ProcessName, $cmd)
      break
    }
  }
}
"""


def cv2_dir():
    """Thu muc cv2 cua Python dang dung. KHONG import cv2 (de chinh tien trinh nay khong giu file)."""
    try:
        import importlib.util
        sp = importlib.util.find_spec("cv2")
        if sp is not None and sp.submodule_search_locations:
            return list(sp.submodule_search_locations)[0]
    except Exception:
        pass
    for d in site_dirs():
        p = os.path.join(d, "cv2")
        if os.path.isdir(p):
            return p
    return None


def parse_locks(text, skip=()):
    """Dong 'pid|ten|dong lenh' -> [(pid, ten, dong lenh)], bo cac pid trong 'skip'."""
    res = []
    for ln in (text or "").splitlines():
        parts = ln.strip().split("|", 2)
        if len(parts) >= 2 and parts[0].strip().isdigit() and int(parts[0]) not in skip:
            res.append((int(parts[0]), parts[1].strip(), (parts[2] if len(parts) > 2 else "").strip()))
    return res


def cv2_lockers(d=None):
    """Windows: cac tien trinh DANG NAP file trong thu muc cv2 -> [(pid, ten, dong lenh)]. Loi / khong phai Windows -> []."""
    if os.name != "nt":
        return []
    d = d or cv2_dir()
    if not d:
        return []
    try:
        fd, ps = tempfile.mkstemp(suffix=".ps1")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(PS_LOCKS)
        env = dict(os.environ, CV2_DIR=d)
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", ps], capture_output=True, text=True, env=env, timeout=90)
        try:
            os.remove(ps)
        except OSError:
            pass
        return parse_locks(r.stdout, skip={os.getpid(), os.getppid()})
    except Exception:
        return []


def free_cv2(ask=True):
    """Co chuong trinh nao dang giu file OpenCV (cv2.pyd) khong? Co thi liet ke + hoi dong chung (pip khong ghi de / go duoc file dang bi giu: 'Access is denied ... cv2.pyd').
    True = san sang (khong ai giu, hoac da dong); False = van dang bi giu / ban khong dong."""
    d = cv2_dir()
    if not d:
        return True
    lk = cv2_lockers(d)
    if not lk:
        say("[OK] Khong co chuong trinh nao dang giu file OpenCV (cv2.pyd).")
        return True
    say("[CANH BAO] Cac chuong trinh sau dang GIU file OpenCV (cv2.pyd) nen pip khong cai / go duoc (loi 'Access is denied ... cv2.pyd'):")
    for pid, name, cmd in lk:
        say("    PID %-7d %-14s %s" % (pid, name, cmd[:100]))
    ans = ""
    if ask:
        try:
            ans = input("Dong cac chuong trinh tren de build tiep? (luu cong viec dang lam truoc) [Y = dong / N = tu dong] : ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            ans = ""
    if ans not in ("y", "yes", "c", "co"):
        say("Hay tu dong cac chuong trinh tren (vd Auto Studio dang mo bang run_dev.bat, cua so python / pythonw trong Task Manager) roi chay lai build.bat.")
        return False
    for pid, name, cmd in lk:
        subprocess.call(["taskkill", "/f", "/pid", str(pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    if cv2_lockers(d):
        say("[LOI] Van con chuong trinh giu file OpenCV. Dong thu cong trong Task Manager roi chay lai build.bat.")
        return False
    say("[OK] Da dong cac chuong trinh giu OpenCV - tiep tuc.")
    return True


def fix_opencv():
    """Go MOI ban OpenCV, xoa thu muc cv2 con sot, cai lai DUNG 1 ban opencv-python-headless 4.x."""
    if not free_cv2():
        fail("OpenCV dang bi chuong trinh khac giu - khong go / cai lai duoc.")
        sys.exit(1)
    say("Dang chuan hoa OpenCV (chi giu 1 ban 4.x headless)...")
    pip("uninstall", "-y", "opencv-python", "opencv-contrib-python", "opencv-python-headless", "opencv-contrib-python-headless")
    for d in site_dirs():
        p = os.path.join(d, "cv2")
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
            say("  da xoa thu muc con sot: " + p)
    rc = pip("install", "--force-reinstall", "--no-deps", "opencv-python-headless<5")
    if rc != 0:
        fail("Khong cai duoc opencv-python-headless 4.x (kiem tra mang / pip).")
    try:
        import importlib
        importlib.invalidate_caches()
    except Exception:
        pass


if "--free-cv2" in sys.argv:
    sys.exit(0 if free_cv2() else 1)

if "--fix-opencv" in sys.argv:
    fix_opencv()

say("== KIEM TRA TRUOC KHI BUILD ==")
v = sys.version_info
say("Python %d.%d.%d (%s)" % (v[0], v[1], v[2], sys.executable))
if v < (3, 10):
    fail("Python qua cu. Dung Python 3.12 (hoac 3.11).")
elif v >= (3, 13):
    fail("Python 3.13 chua dung duoc voi rapidocr-onnxruntime. Hay cai Python 3.12.")

for f in ("app.py", "appinfo.py", "capcut_local.py", "tabs.py", "looks.py", "textfx.py", "substyle.py", "donate.py", "ed25519.py", "licensing.py", "licensepage.py", "themepage.py", "voicefx.py", "voicefx_vi.py", "copy_cuda.py", "autostudio.ico", "Voice.json", "device.json.example", "NOTICE.txt", "README.txt"):
    if not os.path.isfile(os.path.join(HERE, f)):
        fail("Thieu file %s trong thu muc build (giai nen DU ca thu muc roi chay lai)." % f)
for d in ("capcut_tts_api", "subvoice", "smartcut", "ninhdon", "datahub", "selfupdate", "ytdl"):
    if not os.path.isfile(os.path.join(HERE, d, "__init__.py")):
        fail("Thieu thu muc %s\\ (giai nen DU ca thu muc)." % d)
for f in ("smartcut/tab.py", "smartcut/evenui.py", "smartcut/storyui.py", "smartcut/core.py", "ninhdon/tab.py", "ninhdon/engine.py", "ninhdon/plan.py", "ninhdon/online.py", "ninhdon/edgeupdate.py", "ninhdon/ref/ninh_don_ref.wav", "datahub/tab.py", "datahub/packs.py", "datahub/worker.py", "datahub/installall.py", "installer.iss", "selfupdate/tab.py", "selfupdate/core.py", "ytdl/tab.py", "ytdl/hub.py", "ytdl/scantab.py", "ytdl/bridge.py", "ytdl/browsers.py", "ytdl/peer.py", "ytdl/core.py", "make_update.py", "make_zip.py"):
    if not os.path.isfile(os.path.join(HERE, *f.split("/"))):
        fail("Thieu file %s (giai nen DU ca thu muc)." % f)


def warn(s):
    say("[CANH BAO] " + s)


try:
    if any(ord(ch) > 127 for ch in HERE):
        warn("Duong dan thu muc co ky tu co dau/ngoai ASCII (%s): trinh bien dich C cua Nuitka de loi. Nen dat thu muc o vi du E:\\AutoStudio." % HERE)
    if len(HERE) > 120:
        warn("Duong dan thu muc qua dai (%d ky tu): de loi 'path too long' khi build. Chuyen ra thu muc ngan hon." % len(HERE))
    free = shutil.disk_usage(HERE).free / 1e9
    if free < 4:
        warn("O dia con trong chi %.1f GB: build can ~3-6 GB (Nuitka) / ~2 GB (PyInstaller)." % free)
except Exception:
    pass


def check(name, fn):
    try:
        r = fn()
        say("  OK  %-22s %s" % (name, "" if r is None else r))
    except Exception as e:
        fail("%s: %s: %s" % (name, type(e).__name__, str(e)[:200]))


def _tk():
    import tkinter
    r = tkinter.Tk()
    r.withdraw()
    p = r.tk.call("info", "patchlevel")
    r.destroy()
    return "Tk %s" % p


def _ver(mod, attr="__version__"):
    def f():
        m = __import__(mod, fromlist=["x"])
        return getattr(m, attr, "?")
    return f


def _pil():
    from PIL import Image, ImageTk  # noqa
    import PIL
    return PIL.__version__


def _cv():
    import cv2
    ver = cv2.__version__
    if not ver.startswith("4."):
        raise RuntimeError("OpenCV %s - can ban 4.x (chay: python preflight.py --fix-opencv)" % ver)
    for need in ("imdecode", "dilate", "getStructuringElement"):
        if not hasattr(cv2, need):
            raise RuntimeError("cv2 thieu ham " + need)
    return ver


def _one_opencv():
    try:
        from importlib import metadata as md
    except Exception:
        return "bo qua"
    names = sorted({(d.metadata["Name"] or "").lower() for d in md.distributions() if (d.metadata["Name"] or "").lower().startswith("opencv")})
    if len(names) != 1:
        raise RuntimeError("dang co %d goi OpenCV (%s) de len nhau - chay: python preflight.py --fix-opencv" % (len(names), ", ".join(names) or "khong co"))
    return names[0]


def _mi():
    import pymediainfo
    d = os.path.dirname(pymediainfo.__file__)
    dlls = [f for f in os.listdir(d) if f.lower().endswith(".dll")]
    if os.name == "nt" and not dlls:
        raise RuntimeError("khong thay MediaInfo.dll trong " + d)
    if not pymediainfo.MediaInfo.can_parse():
        raise RuntimeError("khong nap duoc thu vien MediaInfo")
    return "%s %s" % (getattr(pymediainfo, "__version__", "?"), ",".join(dlls))


def _ocr():
    import rapidocr_onnxruntime as r
    d = os.path.dirname(r.__file__)
    onnx = []
    for root, _, fs in os.walk(d):
        onnx += [f for f in fs if f.lower().endswith(".onnx")]
    if not onnx:
        raise RuntimeError("rapidocr-onnxruntime khong co mo hinh .onnx (cai lai: pip install --force-reinstall rapidocr-onnxruntime)")
    return "%d mo hinh" % len(onnx)


def _pw():
    import playwright
    from playwright._impl._driver import compute_driver_executable
    d = compute_driver_executable()
    node = d[0] if isinstance(d, (tuple, list)) else d
    if not os.path.exists(str(node)):
        raise RuntimeError("khong thay driver playwright: %s" % (node,))
    return "driver OK"


def _ytdlp():
    import yt_dlp
    from yt_dlp.version import __version__ as v
    from yt_dlp.extractor import gen_extractor_classes
    n = len(gen_extractor_classes())
    if n < 500:
        raise RuntimeError("yt-dlp chi nap duoc %d trang (cai lai: pip install -U \"yt-dlp[default]\")" % n)
    return "%s, %d trang" % (v, n)


def _ejs():
    import yt_dlp_ejs.yt.solver as sv
    if len(sv.core()) < 1000:
        raise RuntimeError("yt-dlp-ejs thieu tep JavaScript (cai lai: pip install -U yt-dlp-ejs)")
    return "ok"


def _local():
    sys.path.insert(0, HERE)
    import appinfo
    return "%s %s" % (appinfo.NAME, appinfo.VERSION)


check("tkinter", _tk)
check("numpy", _ver("numpy"))
check("Pillow + ImageTk", _pil)
check("requests", _ver("requests"))
check("pycapcut", lambda: getattr(__import__("pycapcut"), "__version__", "ok"))
check("pymediainfo + DLL", _mi)
check("playwright + driver", _pw)
check("onnxruntime", _ver("onnxruntime"))
check("rapidocr + mo hinh", _ocr)
check("PyYAML / shapely / pyclipper", lambda: [__import__(m) for m in ("yaml", "shapely", "pyclipper")] and "ok")
check("OpenCV 4.x", _cv)
check("chi 1 goi OpenCV", _one_opencv)
check("yt-dlp (tab Tai video)", _ytdlp)
try:
    say("  OK  %-22s %s" % ("yt-dlp-ejs (YouTube)", _ejs()))
except Exception as e:
    warn("yt-dlp-ejs: %s (%s) - tab Tai video van chay nhung YouTube co the khong tai duoc. Cai: pip install -U yt-dlp-ejs" % (type(e).__name__, str(e)[:120]))
check("ma nguon (appinfo)", _local)

def soft(name, fn):
    """Thu vien TUY CHON (SmartCut AI): thieu chi canh bao, khong dung build."""
    try:
        r = fn()
        say("  OK  %-22s %s" % (name, "" if r is None else r))
    except Exception as e:
        warn("%s: chua co (%s) - tab SmartCut van chay, chi mat che do 'cat theo loi review'. Cai: pip install -r requirements-ai.txt" % (name, type(e).__name__))


try:
    say("  OK  %-22s %s" % ("edge-tts (Microsoft)", _ver("edge_tts")()))
except Exception as e:
    warn("edge-tts: chua co (%s) - nguon giong Microsoft online cua tab Trinh doc van ban se bao thieu thu vien (cac nguon khac van chay). Cai: pip install -U edge-tts" % type(e).__name__)
soft("faster-whisper (SmartCut)", _ver("faster_whisper"))
soft("fastembed (SmartCut)", _ver("fastembed"))

if "--nuitka" in sys.argv:
    check("nuitka", lambda: __import__("nuitka") and "ok")

say("")
if ok_all:
    say("== SAN SANG BUILD ==")
    sys.exit(0)
say("== CHUA SAN SANG: sua cac dong [LOI] o tren roi chay lai build.bat ==")
sys.exit(1)
