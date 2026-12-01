# -*- coding: utf-8 -*-
"""CAC GOI DU LIEU can tai ve may (khong nam trong exe de exe nhe, gui nguoi khac nhanh): moi goi biet
   status() -> (state, text)   state: "ok" (da co) | "missing" (chua co, tai duoc) | "na" (khong tai duoc o ban nay, text la ly do)
   install(ctx)               tai / cai dat; ctx.progress(pct, text), ctx.log(text), ctx.cancelled(); nem PackError (thong bao tieng Viet) neu loi.
Chi chua logic, KHONG co giao dien (xem tab.py). Moi goi la tai lieu CONG KHAI cua ben thu ba (ffmpeg, mo hinh Whisper / CLIP, DLL CUDA cua NVIDIA, Python,
VieNeu-TTS) nen luu dang tep thuong, khong ma hoa."""
import os, re, sys, json, time, glob, hashlib, shutil, zipfile, threading

import appinfo, tools, tabs

HOME = os.path.expanduser("~")
CUDA_DIR = os.path.join(tools.DATA, "cuda")
NOWIN = 0x08000000 if os.name == "nt" else 0


class PackError(RuntimeError):
    pass


class Stopped(RuntimeError):
    pass


class Ctx:
    """Cong cu truyen cho install(): bao tien do, ghi nhat ky, hoi da bam Dung chua, dang ky ham 'huy' (vd tat tien trinh con)."""

    def __init__(self, progress=None, log=None, stop_event=None):
        self.progress = progress or (lambda pct, text="": None)
        self.log = log or (lambda text: None)
        self.ev = stop_event or threading.Event()
        self.hooks = []

    def cancelled(self):
        return self.ev.is_set()

    def check(self):
        if self.ev.is_set():
            raise Stopped("Đã dừng.")

    def on_cancel(self, fn):
        self.hooks.append(fn)

    def stop(self):
        self.ev.set()
        for fn in list(self.hooks):
            try:
                fn()
            except Exception:
                pass


def dir_size(path):
    n = 0
    for r, _, fs in os.walk(path):
        for f in fs:
            try:
                n += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return n


class Watcher:
    """Mo hinh Hugging Face tu tai trong thu vien (khong co tien do): cu 0.7 giay do dung luong thu muc tang them bao nhieu -> bao %."""

    def __init__(self, path, expect_mb, ctx, what):
        self.path, self.expect, self.ctx, self.what = path, max(1.0, float(expect_mb)) * 1048576.0, ctx, what
        self.stop_ev = threading.Event()

    def __enter__(self):
        os.makedirs(self.path, exist_ok=True)
        self.base = dir_size(self.path)
        self.ctx.progress(1, "Đang tải %s…" % self.what)
        threading.Thread(target=self._run, daemon=True).start()
        return self

    def _run(self):
        while not self.stop_ev.wait(0.7):
            got = max(0, dir_size(self.path) - self.base)
            self.ctx.progress(max(1.0, min(96.0, got * 100.0 / self.expect)), "Đang tải %s… %.0f MB" % (self.what, got / 1048576.0))

    def __exit__(self, *a):
        self.stop_ev.set()


def _have_lib(name):
    try:
        __import__(name)
        return True
    except Exception:
        return False


def hf_hub_dir():
    base = os.environ.get("HF_HUB_CACHE") or os.path.join(os.environ.get("HF_HOME") or os.path.join(HOME, ".cache", "huggingface"), "hub")
    return base


# ------------------------------------------------------------------ lop co so
class Pack:
    key = ""
    group = ""
    title = ""
    desc = ""
    size = ""                 # chuoi hien thi vd "~1,5 GB"
    mb = 0                    # dung luong tai ve uoc luong (MB) - de tinh tong va thanh %
    hard_cancel = False       # True: bam Dung co the ngat giua chung (nem Stopped vao luong dang tai)
    recommended = True

    def status(self):
        raise NotImplementedError

    def install(self, ctx):
        raise NotImplementedError


class FFmpeg(Pack):
    key, group = "ffmpeg", "Dùng chung"
    title = "ffmpeg (xử lý âm thanh / video)"
    desc = "Bắt buộc cho Lồng tiếng, Trình đọc văn bản, SmartCut. Dùng chung một bản cho mọi tab."
    size, mb = "~40–100 MB", 100

    def status(self):
        p = tools.find_ffmpeg(appinfo.APP_DIR)
        return ("ok", "Đã có: %s" % p) if p else ("missing", "Chưa có")

    def install(self, ctx):
        def prog(pct, text=""):
            ctx.progress(pct, text)
        try:
            tools.ensure_ffmpeg(prog, ctx.cancelled, app_dir=appinfo.APP_DIR)
        except tools.Stopped:
            raise Stopped("Đã dừng.")
        except tools.ToolError as e:
            raise PackError(str(e))


class Whisper(Pack):
    group = "SmartCut — cắt video theo lời review"
    hard_cancel = True

    def __init__(self, name, label, mb, size, recommended):
        self.name, self.mb, self.size, self.recommended = name, mb, size, recommended
        self.key = "whisper_" + name
        self.title = "Nghe giọng (Whisper) — %s" % label
        self.desc = "Mô hình nghe lời review để cắt theo câu. Chọn một mức; «Cân bằng» là mức mặc định của tab SmartCut." if recommended else \
                    "Mức này chỉ cần nếu bạn chọn nó trong tab SmartCut."

    def complete(self):
        """Mo hinh da tai DAY DU: co tep danh dau (sau lan tai / nap thanh cong) hoac thu muc snapshot du cac tep can thiet.
        (Khong dung asr.model_ready: no chi can thay model.bin, ma tai dang do co the moi co model.bin.)"""
        from smartcut import asr
        if os.path.exists(os.path.join(asr.MODELS, ".ok_%s" % self.name)):
            return True
        for r, _, fs in os.walk(os.path.join(asr.MODELS, "models--Systran--faster-whisper-" + self.name, "snapshots")):
            if "model.bin" in fs and "config.json" in fs and "tokenizer.json" in fs and any(f.startswith("vocabulary") for f in fs):
                return True
        return False

    def status(self):
        from smartcut import asr
        if not asr.have():
            return "na", "Bản này không kèm thư viện nghe giọng (faster-whisper) — chạy lại build.bat sau khi cài được requirements-ai.txt"
        return ("ok", "Đã có") if self.complete() else ("missing", "Chưa tải")

    def install(self, ctx):
        from smartcut import asr
        from faster_whisper.utils import download_model
        os.makedirs(asr.MODELS, exist_ok=True)
        target = os.path.join(asr.MODELS, "models--Systran--faster-whisper-" + self.name)
        try:
            with Watcher(target, self.mb, ctx, "mô hình nghe giọng «%s»" % self.name):
                download_model(self.name, cache_dir=asr.MODELS)
        except Stopped:
            raise
        except Exception as e:
            raise PackError("Không tải được mô hình nghe giọng: %s\nKiểm tra mạng rồi bấm Tải lại (phần đã tải được giữ lại)." % e)
        open(os.path.join(asr.MODELS, ".ok_%s" % self.name), "w").write("1")


class Embed(Pack):
    key, group = "embed", "SmartCut — cắt video theo lời review"
    title = "Hiểu ý câu (đa ngôn ngữ)"
    desc = "Mô hình so ý giữa lời review và cảnh quay. Không có thì SmartCut dùng cách so từ khóa (kém chính xác hơn)."
    size, mb = "~220 MB", 220
    hard_cancel = True

    def status(self):
        from smartcut import embed
        if not embed.lib_ok():
            return "na", "Bản này không kèm thư viện fastembed"
        return ("ok", "Đã có") if os.path.exists(os.path.join(embed.DATA, "models", ".ok_embed")) else ("missing", "Chưa tải")   # tep danh dau chi ghi khi tai / nap THANH CONG

    def install(self, ctx):
        from smartcut import embed
        try:
            with Watcher(os.path.join(embed.DATA, "models"), self.mb, ctx, "mô hình hiểu ý câu"):
                embed.download()
        except Stopped:
            raise
        except Exception as e:
            raise PackError("Không tải được mô hình hiểu ý: %s" % e)


class Clip(Pack):
    key, group = "clip", "SmartCut — cắt video theo lời review"
    title = "Hiểu hình ảnh (CLIP)"
    desc = "So lời review với nội dung hình trong video. Không có thì bỏ qua tính năng «hiểu hình ảnh»."
    size, mb = "~600 MB", 600
    hard_cancel = True

    def status(self):
        from smartcut import vision
        if not vision.lib_ok():
            return "na", "Bản này không kèm thư viện fastembed / Pillow"
        return ("ok", "Đã có") if vision.model_ready() else ("missing", "Chưa tải")

    def install(self, ctx):
        from smartcut import vision
        try:
            with Watcher(os.path.join(vision.DATA, "models"), self.mb, ctx, "mô hình hiểu hình ảnh"):
                vision.Clip(ctx.log)
        except Stopped:
            raise
        except Exception as e:
            raise PackError("Không tải được mô hình hiểu hình ảnh: %s" % e)
        open(os.path.join(vision.DATA, "models", ".ok_clip"), "w").write("1")


# ------------------------------------------------------------------ CUDA (card NVIDIA)
def has_nvidia():
    if os.name != "nt":
        return False
    if shutil.which("nvidia-smi"):
        return True
    return os.path.isfile(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvcuda.dll"))


def _vkey(v):
    return tuple(int(x) for x in re.findall(r"\d+", v))


def pypi_win_wheel(project, prefix=None, fetch=None):
    """Tra ve (url, size, sha256, ten_tep) cua ban wheel Windows moi nhat cua project (co the loc theo tien to phien ban, vd '9.')."""
    if fetch is None:
        import requests

        def fetch(u):
            r = requests.get(u, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            return r.json()
    data = fetch("https://pypi.org/pypi/%s/json" % project)
    rel = data.get("releases") or {}
    for ver in sorted(rel, key=_vkey, reverse=True):
        if prefix and not ver.startswith(prefix):
            continue
        for f in rel[ver]:
            if f.get("filename", "").endswith("win_amd64.whl") and not f.get("yanked"):
                return f["url"], int(f.get("size") or 0), (f.get("digests") or {}).get("sha256", ""), f["filename"]
    raise PackError("Không tìm thấy bản Windows của «%s» trên PyPI." % project)


def add_cuda_dll_dir():
    if os.name == "nt" and os.path.isdir(CUDA_DIR):
        try:
            os.add_dll_directory(CUDA_DIR)
        except Exception:
            pass
        os.environ["PATH"] = CUDA_DIR + os.pathsep + os.environ.get("PATH", "")


class Cuda(Pack):
    key, group = "cuda", "SmartCut — cắt video theo lời review"
    title = "Thư viện GPU NVIDIA (CUDA) — nghe giọng nhanh gấp nhiều lần"
    desc = "Chỉ cần nếu máy có card đồ họa NVIDIA. Không có card thì bỏ qua (nghe giọng vẫn chạy bằng CPU, chậm hơn)."
    size, mb = "~1 GB", 1100
    PKGS = (("nvidia-cublas-cu12", None), ("nvidia-cudnn-cu12", "9."))
    NEED = ("cublas64_12.dll", "cudnn64_9.dll")
    fetch = None                     # de thu: ham thay cho requests.get(...).json()

    @property
    def recommended(self):
        return has_nvidia()

    def _have(self):
        dirs = [CUDA_DIR, appinfo.APP_DIR, os.path.join(appinfo.APP_DIR, "_internal")]
        return all(any(os.path.isfile(os.path.join(d, n)) for d in dirs) for n in self.NEED)

    def _win(self):
        return os.name == "nt"

    def status(self):
        if not self._win():
            return "na", "Chỉ dành cho Windows"
        if self._have():
            return "ok", "Đã có"
        return "missing", "Chưa tải — " + ("máy có card NVIDIA, nên tải" if has_nvidia() else "không thấy card NVIDIA, có thể bỏ qua")

    def install(self, ctx):
        if not self._win():
            raise PackError("Chỉ dành cho Windows.")
        os.makedirs(CUDA_DIR, exist_ok=True)
        n = len(self.PKGS)
        for i, (proj, pref) in enumerate(self.PKGS):
            ctx.check()
            ctx.progress(i * 100.0 / n, "Đang tra cứu %s…" % proj)
            try:
                url, size, sha, fn = pypi_win_wheel(proj, pref, self.fetch)
            except PackError:
                raise
            except Exception as e:
                raise PackError("Không kết nối được PyPI để tải %s: %s" % (proj, e))
            part = os.path.join(CUDA_DIR, fn + ".part")

            def on_bytes(done, total, i=i, proj=proj):
                t = total or size or 1
                ctx.progress((i + min(0.95, done / float(t))) * 100.0 / n, "Đang tải %s… %.0f/%.0f MB" % (proj, done / 1048576.0, t / 1048576.0))
            try:
                tools.download(url, part, on_bytes, ctx.cancelled, min_size=1_000_000)
            except tools.Stopped:
                raise Stopped("Đã dừng.")
            except tools.ToolError as e:
                raise PackError(str(e))
            if sha:
                ctx.progress((i + 0.96) * 100.0 / n, "Đang kiểm tra %s…" % proj)
                h = hashlib.sha256()
                with open(part, "rb") as f:
                    for blk in iter(lambda: f.read(1 << 20), b""):
                        h.update(blk)
                if h.hexdigest().lower() != sha.lower():
                    os.remove(part)
                    raise PackError("Tệp %s tải về bị lỗi (sai mã kiểm tra). Bấm Tải lại." % fn)
            ctx.progress((i + 0.98) * 100.0 / n, "Đang giải nén %s…" % proj)
            got = 0
            try:
                with zipfile.ZipFile(part) as z:
                    for m in z.namelist():
                        if re.match(r"nvidia/[^/]+/bin/[^/]+\.dll$", m):
                            dst = os.path.join(CUDA_DIR, os.path.basename(m))
                            with z.open(m) as src, open(dst + ".tmp", "wb") as out:
                                shutil.copyfileobj(src, out, 1 << 20)
                            os.replace(dst + ".tmp", dst)
                            got += 1
            except (zipfile.BadZipFile, OSError) as e:
                raise PackError("Không giải nén được %s: %s" % (fn, e))
            finally:
                try:
                    os.remove(part)
                except OSError:
                    pass
            if not got:
                raise PackError("Gói %s không chứa DLL nào (PyPI đổi cấu trúc?)." % proj)
            ctx.log("%s: đã chép %d tệp DLL vào %s" % (proj, got, CUDA_DIR))
        add_cuda_dll_dir()
        ctx.progress(100, "Đã có thư viện GPU.")


# ------------------------------------------------------------------ Ninh Don TTS
def nd_dir():
    return tabs.data_dir("ninhdon")


def nd_python():
    """Python cua moi truong giong noi (cung cach tab Ninh Don tim): thu muc nguoi dung chon trong cai dat, hoac <data>/ninhdon/.venv."""
    from ninhdon import engine as E
    py = ""
    try:
        with open(os.path.join(nd_dir(), "settings.json"), encoding="utf-8") as f:
            py = E.resolve_python(json.load(f).get("py") or "")
    except Exception:
        py = ""
    if py:
        return py
    d = E.venv_python(os.path.join(nd_dir(), ".venv"))
    return d if os.path.isfile(d) else ""


class NinhEnv(Pack):
    key, group = "nd_env", "Trình đọc văn bản — giọng Ninh Đôn (VieNeu, offline)"
    title = "Môi trường giọng nói (VieNeu-TTS)"
    desc = "Tạo môi trường Python riêng và cài VieNeu-TTS. Máy chưa có Python thì tự tải bản Python gọn nhẹ (~10 MB) về dùng riêng."
    size, mb = "~1–2 GB", 1500

    def status(self):
        from ninhdon import engine as E
        py = nd_python()
        if not py:
            return "missing", "Chưa cài"
        return ("ok", "Đã cài") if E.has_vieneu(py) else ("missing", "Có môi trường nhưng thiếu VieNeu-TTS")

    def install(self, ctx):
        from ninhdon import engine as E
        step = [8.0]

        def log(s):
            ctx.log(s)
            m = re.match(r"(\d)/3", s)
            if m:
                step[0] = {"1": 8.0, "2": 20.0, "3": 96.0}.get(m.group(1), step[0])
            else:
                if step[0] < 94.0:
                    step[0] = min(94.0, step[0] + 0.15)         # pip in nhieu dong khi tai: nhich tien do cham de thay con chay
            ctx.progress(step[0], s[:90])
        try:
            E.setup_env(os.path.join(nd_dir(), ".venv"), log, ctx.cancelled)
        except E.EngineError as e:
            if ctx.cancelled():
                raise Stopped("Đã dừng.")
            raise PackError(str(e))


class NinhModel(Pack):
    key, group = "nd_model", "Trình đọc văn bản — giọng Ninh Đôn (VieNeu, offline)"
    title = "Mô hình giọng (VieNeu v3 Turbo)"
    desc = "Tải sẵn mô hình để lần đọc đầu không phải chờ. Cần cài xong «Môi trường giọng nói» trước."
    size, mb = "~vài trăm MB", 500
    hard_cancel = False

    def marker(self):
        return os.path.join(nd_dir(), ".ok_model_turbo")

    def status(self):
        if os.path.isfile(self.marker()):
            return "ok", "Đã tải"
        if not nd_python():
            return "na", "Cần cài «Môi trường giọng nói» trước"
        return "missing", "Chưa tải"

    def install(self, ctx):
        from ninhdon import engine as E
        py = nd_python()
        if not py:
            raise PackError("Chưa có môi trường giọng nói — tải mục «Môi trường giọng nói» trước.")
        ff = tools.find_ffmpeg(appinfo.APP_DIR)
        eng = E.Engine(on_stderr=lambda s: ctx.log(s))
        ctx.on_cancel(eng.stop)                                   # bam Dung -> tat tien trinh dong co ngay
        try:
            with Watcher(hf_hub_dir(), self.mb, ctx, "mô hình giọng nói"):
                eng.start(py, os.path.join(nd_dir(), "engine"), extra_path=os.path.dirname(ff) if ff else tools.TOOLS)
                eng.load(False, False)
        except Exception as e:
            if ctx.cancelled():
                raise Stopped("Đã dừng.")
            raise PackError("Không tải được mô hình giọng nói: %s" % e)
        finally:
            eng.stop()
        open(self.marker(), "w").write("1")


# ------------------------------------------------------------------ Tai video (deno, aria2c)
class ZipTool(Pack):
    """Cong cu dong lenh nho tai tu GitHub (zip -> 1 file .exe) ve thu muc tools dung chung (~/AutoStudioData/tools), dung cho tab Tai video."""
    group = "Tải video — YouTube, Douyin, Bilibili…"
    exe = ""                                   # ten cong cu: deno, aria2c
    url = ""                                   # chi co ban Windows
    min_size = 1_000_000
    needed_for = ""

    def status(self):
        p = tools.find_tool(self.exe, appinfo.APP_DIR)
        if p:
            return "ok", "Đã có: %s" % p
        if os.name != "nt" and not self.url:
            return "na", "Chỉ tự tải được trên Windows (máy này hãy tự cài %s và để trong PATH, vd brew install %s)" % (self.exe, self.exe)
        return "missing", "Chưa có — %s" % self.needed_for

    def install(self, ctx):
        def prog(pct, text=""):
            ctx.progress(pct, text)
        try:
            tools.install_zip_tool(self.exe, self.url, prog, ctx.cancelled, self.min_size, label=self.exe)
        except tools.Stopped:
            raise Stopped("Đã dừng.")
        except tools.ToolError as e:
            raise PackError(str(e))


class Deno(ZipTool):
    key, exe = "deno", "deno"
    title = "Deno (giải mã link YouTube cho yt-dlp)"
    desc = "YouTube giấu link tải sau một đoạn mã JavaScript; yt-dlp cần Deno để chạy nó. Thiếu Deno thì tải YouTube hay báo thiếu định dạng. Douyin / Bilibili / TikTok không cần."
    size, mb = "~45 MB", 45
    if sys.platform == "darwin":
        import platform as _pf
        url = "https://github.com/denoland/deno/releases/latest/download/deno-%s-apple-darwin.zip" % ("aarch64" if _pf.machine().lower() in ("arm64", "aarch64") else "x86_64")
    elif os.name == "nt":
        url = "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip"
    else:
        url = ""
    min_size = 10_000_000
    needed_for = "cần để tải YouTube"
    recommended = True


class Aria2(ZipTool):
    key, exe = "aria2c", "aria2c"
    title = "aria2c (chế độ tăng tốc «Siêu tốc», 16 kết nối)"
    desc = "Chia mỗi file thành 16 kết nối song song. Không có thì chế độ «Siêu tốc» tự quay về «Tối đa» (vẫn nhanh)."
    size, mb = "~2 MB", 2
    url = "https://github.com/aria2/aria2/releases/download/release-1.37.0/aria2-1.37.0-win-64bit-build1.zip" if os.name == "nt" else ""
    min_size = 500_000
    needed_for = "dùng cho chế độ Siêu tốc"
    recommended = True


def make_packs():
    return [FFmpeg(),
            Whisper("small", "Nhanh (small)", 480, "~480 MB", False),
            Whisper("medium", "Cân bằng (medium)", 1500, "~1,5 GB", True),
            Whisper("large-v3", "Chính xác (large-v3)", 3000, "~3 GB", False),
            Embed(), Clip(), Cuda(),
            NinhEnv(), NinhModel(),
            Deno(), Aria2()]
