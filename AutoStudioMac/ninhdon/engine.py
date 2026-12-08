# -*- coding: utf-8 -*-
"""Dong co giong cho tab Ninh Don TTS: VieNeu-TTS (thu vien AI rat nang: torch...) KHONG dong goi duoc vao file exe -> chay trong TIEN TRINH RIENG
bang Python cua moi truong .venv (tao 1 lan ngay trong tab). Tien trinh chinh chi trao doi cac dong JSON qua stdin/stdout:
   -> {"cmd":"load","nano":false,"int8":false}                       <- {"ev":"loaded","sr":48000,"presets":[...]}
   -> {"cmd":"speak","id":1,"text":..,"kind":"custom|preset","val":..,"path":<tep WAV mau>,"out":<tep WAV ket qua>}   <- {"ev":"done","id":1,"sr":48000}
   -> {"cmd":"quit"}
Loi -> {"ev":"error","msg":..}. Moi doan van ban la 1 lan goi => Dung / tien do / nghi do tien trinh chinh dieu khien."""
import collections, json, os, queue, re, subprocess, sys, threading

NOWIN = 0x08000000 if os.name == "nt" else 0
PIP_TARGET = "vieneu"

WORKER_SRC = r'''# -*- coding: utf-8 -*-
# Tien trinh dong co giong (tu Auto Studio sinh ra, KHONG sua tay - se bi ghi de). Chay bang python cua .venv.
import os, sys, json, wave, traceback
OUT = sys.stdout
sys.stdout = sys.stderr            # thu vien in gi ra stdout cung khong lam hong giao thuc JSON

tts, sr = None, 48000
enrolled, bad = {}, set()                          # enrolled: ten giong -> (kich thuoc, mtime) cua file mau luc nap; file mau doi (ghi de / them lai cung ten) thi nap lai
pid = {}                           # nhan hien thi (mo ta: "⭐ Adam bựa — Nam · Bắc…") -> TEN/ID that cua giong; thu vien chi tra cuu theo ID


def send(o):
    OUT.write(json.dumps(o, ensure_ascii=False) + "\n")
    OUT.flush()


def load(nano, int8):
    global tts, sr
    from vieneu import Vieneu
    kw = {"mode": "v3nano" if nano else "v3turbo"}
    if int8 and not nano:
        kw["precision"] = "int8"
    tts = Vieneu(**kw)
    sr = int(getattr(tts, "sample_rate", None) or (24000 if nano else 48000))
    enrolled.clear()
    bad.clear()
    presets = []
    pid.clear()
    try:
        for label, _id in tts.list_preset_voices():
            presets.append([label, _id])
            pid[label] = _id
    except Exception as e:
        sys.stderr.write("Khong liet ke duoc giong co san: %s\n" % str(e)[:100])
    return presets


def preset_id(val):
    """Nhan (mo ta) hoac ID that -> ID ma thu vien tra cuu duoc (lua chon cu / ten co ⭐ va mo ta dai van dung duoc)."""
    if val in pid:
        return pid[val]
    ids = [i for i in pid.values() if i]
    if val in ids:
        return val
    best = ""
    for i in ids:
        if str(i) in val and len(str(i)) > len(best):
            best = str(i)
    return best or val


def synth(text, kind, val, path):
    import numpy as np
    if kind == "preset":
        a = tts.infer(text, voice=preset_id(val))
    else:
        a = None
        if val not in bad:
            try:
                try:
                    sig = (os.path.getsize(path), int(os.path.getmtime(path)))
                except OSError:
                    sig = None
                if enrolled.get(val, "-") != sig:
                    tts.add_voice(val, path)
                    enrolled[val] = sig
                    bad.discard(val)
                a = tts.infer(text, voice=val)
            except Exception as e:
                bad.add(val)
                sys.stderr.write("add_voice khong dung duoc (%s), chuyen sang ref_audio.\n" % str(e)[:80])
        if a is None:
            a = tts.infer(text, ref_audio=path)
    return np.asarray(a, dtype=np.float32).reshape(-1)


def write_wav(path, a):
    import numpy as np
    pcm = (np.clip(a, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm)


send({"ev": "hello"})
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        c = json.loads(line)
        cmd = c.get("cmd")
        if cmd == "quit":
            break
        elif cmd == "ping":
            send({"ev": "pong"})
        elif cmd == "load":
            presets = load(bool(c.get("nano")), bool(c.get("int8")))
            send({"ev": "loaded", "sr": sr, "presets": presets})
        elif cmd == "speak":
            if tts is None:
                raise RuntimeError("Model chua duoc tai.")
            write_wav(c["out"], synth(c["text"], c.get("kind", "custom"), c.get("val", ""), c.get("path", "")))
            send({"ev": "done", "id": c.get("id"), "sr": sr})
        else:
            send({"ev": "error", "msg": "Lenh la: %s" % cmd})
    except ModuleNotFoundError as e:
        send({"ev": "error", "code": "nomodule", "msg": "Chua cai thu vien '%s' trong moi truong nay." % getattr(e, "name", "?"), "id": None})
    except Exception as e:
        sys.stderr.write(traceback.format_exc())
        send({"ev": "error", "msg": str(e)[:300] or e.__class__.__name__, "id": None})
'''


class EngineError(RuntimeError):
    pass


def venv_python(venv_dir):
    return os.path.join(venv_dir, "Scripts", "python.exe") if os.name == "nt" else os.path.join(venv_dir, "bin", "python")


def resolve_python(path):
    """Nguoi dung co the chon: python.exe, thu muc .venv, hoac thu muc chua .venv. Tra ve duong dan python hoac ''. """
    if not path:
        return ""
    path = path.strip().strip('"')
    if os.path.isfile(path):
        return path
    for d in (path, os.path.join(path, ".venv"), os.path.join(path, "venv")):
        p = venv_python(d)
        if os.path.isfile(p):
            return p
    return ""


def _run(cmd, timeout=40, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN, **kw)


def has_vieneu(py):
    """True neu python nay import duoc 'vieneu' (chi tim, khong nap)."""
    try:
        r = _run([py, "-c", "import importlib.util,sys;sys.exit(0 if importlib.util.find_spec('vieneu') else 1)"], timeout=60)
        return r.returncode == 0
    except Exception:
        return False


def find_base_python():
    """Python he thong dung de TAO .venv (3.10-3.13, uu tien 3.12 nhu setup.bat cu). -> (lenh, 'x.y') hoac (None, '')."""
    cands = []
    if os.name == "nt":
        cands += [["py", "-" + v] for v in ("3.12", "3.11", "3.13", "3.10")]
    if sys.platform == "darwin":                                       # mo tu Finder: PATH chi co /usr/bin... nen tim san cho python.org / Homebrew cai
        import shutil
        for v in ("3.12", "3.11", "3.13", "3.10"):
            for d in ("/opt/homebrew/bin", "/usr/local/bin", "/Library/Frameworks/Python.framework/Versions/%s/bin" % v):
                q = os.path.join(d, "python" + v)
                if os.path.isfile(q) and [q] not in cands:
                    cands.append([q])
        for name in ("python3", "python"):
            q = shutil.which(name)
            if q and q != "/usr/bin/python3" and [q] not in cands:     # /usr/bin/python3 la ban gia cua Apple (3.9 / hoi cai Command Line Tools): bo qua
                cands.append([q])
        return _first_ok(cands)
    cands += [["python"], ["python3"]]
    return _first_ok(cands)


def _first_ok(cands):
    for c in cands:
        try:
            r = _run(c + ["-c", "import sys,venv;print('%d.%d' % sys.version_info[:2])"], timeout=25)
        except Exception:
            continue
        if r.returncode == 0:
            try:
                ver = r.stdout.strip().split()[-1]
                mj, mn = (int(x) for x in ver.split(".")[:2])
            except Exception:
                continue
            if (mj, mn) >= (3, 10) and (mj, mn) <= (3, 13):
                return c, ver
    return None, ""


def _stream(cmd, log, cancel=None, env=None):
    """Chay lenh, day tung dong in ra vao log(). Tra ve ma thoat (-1 neu bi dung)."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, creationflags=NOWIN)
    killer = []

    def watch():
        while p.poll() is None:
            if cancel and cancel():
                killer.append(1)
                try:
                    p.kill()
                except Exception:
                    pass
                return
            threading.Event().wait(0.3)
    threading.Thread(target=watch, daemon=True).start()
    buf = b""
    while True:
        chunk = p.stdout.read1(4096)
        if not chunk:
            break
        buf += chunk
        parts = re.split(rb"[\r\n]+", buf)
        buf = parts.pop()
        for s in parts:
            s = s.decode("utf-8", "replace").strip()
            if s:
                log(s)
    p.wait()
    return -1 if killer else p.returncode


EMBED_URLS = ["https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip",
              "https://www.python.org/ftp/python/3.12.9/python-3.12.9-embed-amd64.zip",
              "https://www.python.org/ftp/python/3.11.9/python-3.11.9-embed-amd64.zip"]
GETPIP_URL = "https://bootstrap.pypa.io/get-pip.py"


def _no_python_msg():
    if sys.platform == "darwin":
        return ("Chưa có Python 3.10–3.13 trên máy và không tự tải được (cần Internet, tải từ github.com).\nCách làm tay: cài Python 3.12 từ https://www.python.org/downloads/macos/ "
                "(hoặc mở Terminal gõ: brew install python@3.12), tắt hẳn rồi mở lại chương trình và bấm Cài đặt.")
    return ("Chưa có Python 3.10–3.13 trên máy và không tự tải được.\nCài Python 3.12 từ https://www.python.org/downloads/ "
            "(nhớ tick «Add python.exe to PATH»), mở lại chương trình rồi bấm Cài đặt.")


# --- macOS: python-build-standalone (astral-sh): ban Python 3.12 dong goi san ~16 MB, giai nen la chay (khong can cai dat, khong can quyen quan tri)
PBS_API = "https://api.github.com/repos/astral-sh/python-build-standalone/releases/latest"
PBS_DL = "https://github.com/astral-sh/python-build-standalone/releases/download/%s/cpython-%s%%2B%s-%s-install_only.tar.gz"
PBS_PINNED = (("20251014", "3.12.12"),)
# Official release asset SHA-256; skip any downloaded archive without a verified digest.
PBS_PINNED_HASH = {
    "aarch64-apple-darwin": "6ceba34fe78802853a30bde6f303a0a54f71f6ab07a673da34e90c0aa06c786e",
    "x86_64-apple-darwin": "9b8589eefb153cbe7cb652993d0ecc94aeb2fa13c1a2e8bc240f5f74f23bb21b",
}


def mac_triple(machine=None):
    import platform
    m = (machine or platform.machine() or "").lower()
    return "aarch64-apple-darwin" if m in ("arm64", "aarch64") else "x86_64-apple-darwin"


def _standalone_assets(triple, api_json=None):
    """Official package URL + SHA-256, then the verified fixed fallback."""
    assets = []
    try:
        if api_json is None:
            import requests
            r = requests.get(PBS_API, headers={"Accept": "application/vnd.github+json"}, timeout=(5, 8))
            r.raise_for_status()
            api_json = r.json()
        rx = re.compile(r"^cpython-(3\.12\.(\d+))\+(\d+)-" + re.escape(triple) + r"-install_only\.tar\.gz$")
        found = []
        for a in (api_json or {}).get("assets", []):
            match = rx.fullmatch(str(a.get("name", "")))
            digest = str(a.get("digest", "")).lower()
            if match and re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
                version, patch, tag = match.groups()
                if int(patch) >= 12:
                    url = PBS_DL % (tag, version, tag, triple)
                    found.append((int(patch), url, digest[7:]))
        assets += [(u, d) for _, u, d in sorted(found, reverse=True)[:1]]
    except (AttributeError, TypeError, ValueError, OSError):
        # The pinned mirror is a verified asset from the same official upstream.
        pass
    for tag, version in PBS_PINNED:
        url = PBS_DL % (tag, version, tag, triple)
        if triple in PBS_PINNED_HASH and url not in {u for u, _ in assets}:
            assets.append((url, PBS_PINNED_HASH[triple]))
    return assets


def standalone_urls(triple, api_json=None):
    return [u for u, _ in _standalone_assets(triple, api_json)]


def standalone_python(venv_dir, log, cancel=None, urls=None, triple=None):
    """Install a private Mac Python only after validating the archive and interpreter."""
    import copy
    import hashlib
    import tarfile
    import tempfile
    import tools

    venv_dir = os.path.abspath(venv_dir)
    parent = os.path.dirname(venv_dir)
    os.makedirs(parent, exist_ok=True)
    stopped = lambda: bool(cancel and cancel())
    if stopped():
        raise EngineError("Đã dừng.")
    if not hasattr(tarfile, "data_filter"):
        raise EngineError("Python chạy Auto Studio quá cũ để giải nén an toàn. Hãy dùng Python 3.12 mới và mở lại.")
    assets = [(url, None) for url in urls] if urls else _standalone_assets(triple or mac_triple())
    errors = []
    for url, digest in assets:
        try:
            with tempfile.TemporaryDirectory(prefix=".mac-python-", dir=parent) as temp:
                part = os.path.join(temp, "python.tar.gz.part")
                stage = os.path.join(temp, "runtime")
                os.mkdir(stage)
                log("Đang tải Python (~16 MB) từ %s …" % url.split("/")[2])
                tools.download(url, part, lambda d, t: None, cancel, min_size=5_000_000)
                if digest:
                    with open(part, "rb") as stream:
                        checksum = hashlib.sha256()
                        for block in iter(lambda: stream.read(1024 * 1024), b""):
                            checksum.update(block)
                        if checksum.hexdigest() != digest:
                            raise EngineError("Mã SHA-256 không khớp; đã bỏ tệp tải về.")
                log("Đang giải nén Python…")
                count = 0
                try:
                    with tarfile.open(part, "r:gz") as tar:
                        for original in tar:
                            if stopped():
                                raise EngineError("Đã dừng.")
                            name = original.name
                            if not name.startswith("python/") or name == "python/" or "\\" in name:
                                continue
                            rel = name[len("python/"):]
                            if rel.startswith("/") or ".." in rel.split("/"):
                                continue
                            entry = copy.copy(original)
                            entry.name = rel
                            if entry.islnk():
                                if not entry.linkname.startswith("python/"):
                                    continue
                                entry.linkname = entry.linkname[len("python/"):]
                            try:
                                tar.extract(entry, stage, filter="data")
                            except tarfile.FilterError:
                                continue
                            count += 1
                except (tarfile.TarError, OSError, EOFError) as exc:
                    raise EngineError("Tệp Python tải về bị hỏng (%s)." % exc) from exc
                py = venv_python(stage)
                if count < 100 or not os.path.isfile(py):
                    raise EngineError("Python tải về thiếu bin/python.")
                result = _run([py, "-c", "import sys;print('%d.%d' % sys.version_info[:2])"], timeout=60)
                if result.returncode or result.stdout.strip() != "3.12":
                    raise EngineError("Không chạy được Python 3.12 vừa tải: %s" % (result.stderr or result.stdout)[-160:])
                if _run([py, "-m", "pip", "--version"], timeout=60).returncode:
                    log("Đang bật pip cho Python này…")
                    if _stream([py, "-m", "ensurepip", "--upgrade"], log, cancel):
                        raise EngineError("Không bật được pip cho Python tải về.")
                if stopped():
                    raise EngineError("Đã dừng.")
                previous = os.path.join(temp, "previous")
                if os.path.lexists(venv_dir):
                    os.replace(venv_dir, previous)
                try:
                    os.replace(stage, venv_dir)
                except OSError:
                    if os.path.lexists(previous):
                        os.replace(previous, venv_dir)
                    raise
                # Installation is complete; any old broken runtime lives only in temp.
                return venv_python(venv_dir)
        except (tools.Stopped, tools.ToolError, EngineError, OSError, subprocess.SubprocessError) as exc:
            if stopped() or isinstance(exc, tools.Stopped):
                raise EngineError("Đã dừng.") from exc
            errors.append(str(exc))
    raise EngineError("%s\n\n(%s)" % (_no_python_msg(), "; ".join(errors) or "Không có gói phù hợp."))


def embed_python(venv_dir, log, cancel=None, urls=None, getpip_url=None, force_nt=False):
    """May CHUA co Python: tai ban 'embeddable' cua python.org (~10 MB, khong can cai dat) vao <venv_dir>\\Scripts roi bat pip (get-pip).
    Sau do <venv_dir>\\Scripts\\python.exe dung nhu python cua .venv (venv_python() tim thay), pip install chay binh thuong. Chi cho Windows 64-bit.
    Nem EngineError (thong bao tieng Viet)."""
    import platform, zipfile, glob
    import tools
    if sys.platform == "darwin" and not force_nt:
        return standalone_python(venv_dir, log, cancel, urls=urls)
    if not (os.name == "nt" or force_nt):
        raise EngineError(_no_python_msg())
    if os.name == "nt" and platform.machine().lower() not in ("amd64", "x86_64"):
        raise EngineError(_no_python_msg())
    scripts = os.path.join(venv_dir, "Scripts")
    os.makedirs(scripts, exist_ok=True)
    stopped = lambda: bool(cancel and cancel())

    def fetch(url, dst, min_size):
        try:
            tools.download(url, dst, lambda d, t: None, cancel, min_size=min_size)
        except tools.Stopped:
            raise EngineError("Đã dừng.")
        except tools.ToolError as e:
            raise EngineError(str(e))

    part = os.path.join(venv_dir, "python_embed.zip.part")
    err = None
    for url in (urls or EMBED_URLS):
        try:
            log("Đang tải Python từ %s …" % url.split("/")[2])
            fetch(url, part, 3_000_000)
            err = None
            break
        except EngineError as e:
            if stopped():
                raise
            err = e
            try:
                os.remove(part)
            except OSError:
                pass
    if err is not None or not os.path.isfile(part):
        raise EngineError("%s\n\n(Lỗi tải: %s)" % (_no_python_msg(), err))
    try:
        with zipfile.ZipFile(part) as z:
            z.extractall(scripts)
    except (zipfile.BadZipFile, OSError) as e:
        try:
            os.remove(part)
        except OSError:
            pass
        raise EngineError("Tệp Python tải về bị hỏng (%s). Bấm Cài đặt lại." % e)
    os.remove(part)
    py = os.path.join(scripts, "python.exe")
    if not os.path.isfile(py):
        raise EngineError("Python tải về thiếu python.exe — bấm Cài đặt lại.")
    for f in glob.glob(os.path.join(scripts, "python3*._pth")):            # bat 'import site' + thu muc site-packages de pip / thu vien chay duoc
        keep = [ln.strip() for ln in open(f, encoding="utf-8").read().splitlines()
                if ln.strip() and not ln.strip().startswith("#") and ln.strip() not in ("import site", "Lib\\site-packages")]
        open(f, "w", encoding="utf-8").write("\n".join(keep + ["Lib\\site-packages", "import site"]) + "\n")
    if stopped():
        raise EngineError("Đã dừng.")
    log("Đang cài pip cho Python này…")
    gp = os.path.join(venv_dir, "get-pip.py")
    fetch(getpip_url or GETPIP_URL, gp, 300_000)
    rc = _stream([py, gp, "--no-warn-script-location"], log, cancel)
    try:
        os.remove(gp)
    except OSError:
        pass
    if stopped():
        raise EngineError("Đã dừng.")
    if rc != 0:
        raise EngineError("Không cài được pip cho Python tải về (mã %s). Kiểm tra mạng rồi bấm Cài đặt lại." % rc)
    return py


def setup_env(venv_dir, log, cancel=None, pip_target=None):
    """Cai dat 1 lan: tao .venv + pip install vieneu. Tra ve duong dan python cua .venv. Nem EngineError (thong bao tieng Viet) neu that bai."""
    pip_target = pip_target or PIP_TARGET
    py = venv_python(venv_dir)
    if os.path.isfile(py):
        try:
            ok = _run([py, "-m", "pip", "--version"], timeout=60).returncode == 0
        except Exception:
            ok = False
        if not ok:
            log("Môi trường cũ bị hỏng, đang tạo lại…")
            import shutil
            shutil.rmtree(venv_dir, ignore_errors=True)
    if not os.path.isfile(py):
        base, ver = find_base_python()
        if not base:
            log("1/3  Máy chưa có Python 3.10–3.13 → tự tải Python gọn nhẹ (~%s MB) rồi dùng riêng cho tool này…" % ("16" if sys.platform == "darwin" else "10"))
            embed_python(venv_dir, log, cancel)
        else:
            log("1/3  Tạo môi trường riêng bằng Python %s…" % ver)
            os.makedirs(os.path.dirname(venv_dir), exist_ok=True)
            rc = _stream(base + ["-m", "venv", venv_dir], log, cancel)
            if cancel and cancel():
                raise EngineError("Đã dừng.")
            if rc != 0 or not os.path.isfile(py):
                raise EngineError("Không tạo được môi trường Python (venv). Xem dòng thông báo ở khung log.")
    if cancel and cancel():
        raise EngineError("Đã dừng.")
    log("2/3  Cài VieNeu-TTS (vài trăm MB, cần Internet — chỉ làm 1 lần)…")
    rc = _stream([py, "-m", "pip", "install", "-U", pip_target], log, cancel)
    if rc != 0 and not (cancel and cancel()):
        log("Cài lần 1 lỗi, thử lại không dùng bộ nhớ đệm…")
        rc = _stream([py, "-m", "pip", "install", "-U", "--no-cache-dir", pip_target], log, cancel)
    if cancel and cancel():
        raise EngineError("Đã dừng.")
    if rc != 0:
        raise EngineError("Cài VieNeu-TTS không thành công (mã %s). Kiểm tra mạng rồi bấm Cài đặt lại; nếu lỗi liên quan pip hãy xóa thư mục:\n%s" % (rc, venv_dir))
    log("3/3  Kiểm tra…")
    if not has_vieneu(py):
        raise EngineError("Đã cài nhưng không nạp được 'vieneu'. Xóa thư mục môi trường rồi cài lại:\n%s" % venv_dir)
    log("Xong. Lần đầu tải model sẽ cần mạng (vài trăm MB), sau đó chạy OFFLINE.")
    return py


class Engine:
    """Tien trinh dong co + giao thuc JSON. Moi lan chi 1 yeu cau (call co khoa)."""

    def __init__(self, on_stderr=None):
        self.p, self.rq, self.lock = None, queue.Queue(), threading.Lock()
        self.tail = collections.deque(maxlen=40)
        self.on_stderr = on_stderr or (lambda s: None)
        self.sr, self.presets, self.key = 48000, [], None
        self._id = 0

    # ------------------------------------------------------------ tien trinh
    @property
    def alive(self):
        return self.p is not None and self.p.poll() is None

    def start(self, py, script_dir, extra_path=None, env_extra=None):
        """(Chay lai) tien trinh dong co bang python 'py'. Ghi worker.py vao script_dir."""
        self.stop()
        os.makedirs(script_dir, exist_ok=True)
        script = os.path.join(script_dir, "worker.py")
        try:
            cur = open(script, "r", encoding="utf-8").read()
        except OSError:
            cur = None
        if cur != WORKER_SRC:
            with open(script, "w", encoding="utf-8", newline="\n") as f:
                f.write(WORKER_SRC)
        env = dict(os.environ)
        env.update(PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1", HF_HUB_DISABLE_SYMLINKS_WARNING="1")
        if extra_path:
            env["PATH"] = extra_path + os.pathsep + env.get("PATH", "")
        if env_extra:
            env.update(env_extra)
        self.rq = queue.Queue()
        self.tail.clear()
        p = subprocess.Popen([py, "-u", script], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=script_dir, creationflags=NOWIN)
        self.p, self.key = p, None
        threading.Thread(target=self._read_out, args=(p, self.rq), daemon=True).start()
        threading.Thread(target=self._read_err, args=(p,), daemon=True).start()

    def stop(self):
        p, self.p, self.key = self.p, None, None
        if p is None:
            return
        try:
            if p.poll() is None:
                try:
                    p.stdin.write(b'{"cmd":"quit"}\n')
                    p.stdin.flush()
                    p.wait(timeout=2)
                except Exception:
                    pass
            if p.poll() is None:
                p.kill()
        except Exception:
            pass

    def _read_out(self, p, rq):
        for raw in p.stdout:
            s = raw.decode("utf-8", "replace").strip()
            if not s:
                continue
            try:
                rq.put(json.loads(s))
            except ValueError:
                self.tail.append(s)
        rq.put({"ev": "exit"})

    def _read_err(self, p):
        buf = b""
        while True:
            try:
                chunk = p.stderr.read1(4096)
            except Exception:
                break
            if not chunk:
                break
            buf += chunk
            parts = re.split(rb"[\r\n]+", buf)
            buf = parts.pop()
            for s in parts:
                s = s.decode("utf-8", "replace").strip()
                if s:
                    self.tail.append(s)
                    try:
                        self.on_stderr(s)
                    except Exception:
                        pass

    # ------------------------------------------------------------ giao thuc
    def call(self, cmd, timeout=None):
        """Gui 1 lenh va doi tra loi. Nem EngineError neu dong co bao loi / chet."""
        with self.lock:
            p, rq = self.p, self.rq
            if p is None:
                raise EngineError("Động cơ giọng chưa chạy.")
            if p.poll() is not None:
                raise EngineError(self._died())
            while not rq.empty():                                   # bo tin cu (hello...)
                try:
                    ev = rq.get_nowait()
                    if ev.get("ev") == "exit":
                        raise EngineError(self._died())
                except queue.Empty:
                    break
            try:
                p.stdin.write((json.dumps(cmd, ensure_ascii=False) + "\n").encode("utf-8"))
                p.stdin.flush()
            except Exception:
                raise EngineError(self._died())
            waited = 0.0
            while True:
                try:
                    ev = rq.get(timeout=0.3)
                except queue.Empty:
                    waited += 0.3
                    if p.poll() is not None:
                        raise EngineError(self._died())
                    if timeout and waited > timeout:
                        raise EngineError("Động cơ giọng không trả lời (quá %d giây)." % timeout)
                    continue
                k = ev.get("ev")
                if k == "hello" or k == "pong" and cmd.get("cmd") != "ping":
                    continue
                if k == "exit":
                    raise EngineError(self._died())
                if k == "error":
                    raise EngineError(ev.get("msg") or "Lỗi không rõ.")
                return ev

    def _died(self):
        t = "\n".join(list(self.tail)[-6:])
        return "Động cơ giọng đã dừng bất ngờ." + (("\n" + t) if t else "")

    def load(self, nano, int8):
        ev = self.call({"cmd": "load", "nano": bool(nano), "int8": bool(int8)})
        self.sr, self.presets, self.key = int(ev.get("sr") or 48000), list(ev.get("presets") or []), (bool(nano), bool(int8))
        return ev

    def speak(self, text, kind, val, voice_path, out_wav):
        """Doc 1 doan -> ghi WAV 16-bit mono vao out_wav. Tra ve sample rate."""
        self._id += 1
        ev = self.call({"cmd": "speak", "id": self._id, "text": text, "kind": kind, "val": val, "path": voice_path, "out": out_wav})
        return int(ev.get("sr") or self.sr)
