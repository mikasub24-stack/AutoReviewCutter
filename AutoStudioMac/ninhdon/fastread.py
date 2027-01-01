# -*- coding: utf-8 -*-
"""Doc nhanh giong ★ / giong VieNeu:
   - may nao cung duoc: nhieu tien trinh CPU doc song song (moi tien trinh mot model);
   - card NVIDIA (CUDA, doc gop) hoac AMD / Intel (DirectML): chi dung khi DO tren chinh may do thay nhanh hon CPU.
Khong dung Tk."""
import collections, os, re, subprocess, tempfile, threading, time, shutil

from . import engine as E

POOL_MIN = 12                 # it doan hon thi nap them model con lau hon la doc luon
BATCH = 32                    # so doan moi luot doc gop tren card NVIDIA (bang muc mac dinh cua thu vien VieNeu)
BATCH_MIN = 8                 # card thieu bo nho thi giam dan toi muc nay
CARD = ("cuda", "dml")
TORCH_CUDA = ["torch==2.8.0", "torchaudio==2.8.0", "--index-url", "https://download.pytorch.org/whl/cu128"]
CUDA_CHECK = "import torch,sys;sys.exit(0 if torch.cuda.is_available() else 1)"
CUDA_EXTRA = ["transformers==4.57.6", "safetensors"]
EXTRA_CHECK = "import importlib.util,sys;sys.exit(0 if all(importlib.util.find_spec(m) for m in ('transformers','safetensors')) else 1)"
DML_CHECK = "import onnxruntime,sys;sys.exit(0 if 'DmlExecutionProvider' in onnxruntime.get_available_providers() else 1)"
SAMPLES = ["Xin chào các bạn.", "Hôm nay trời nắng đẹp, rất hợp để đi dạo.", "Anh ấy lặng lẽ bước vào phòng.", "Không ai ngờ chuyện đó lại xảy ra.",
           "Cả đội quân tiến về phía bờ sông khi trời vừa sáng, sương còn phủ kín mặt nước.", "Đúng lúc ấy, điện thoại reo.",
           "Bà cụ kể rằng ngôi nhà này đã có từ hơn một trăm năm trước.", "Chúng ta phải đi ngay.",
           "Người đàn ông mở chiếc hộp gỗ cũ, bên trong là một lá thư đã ngả màu.", "Thật không thể tin được!",
           "Sau nhiều năm xa cách, hai anh em cuối cùng cũng gặp lại nhau.", "Cảm ơn bạn đã theo dõi đến đây."]


# ------------------------------------------------------------ may
def free_ram_gb():
    try:
        if os.name == "nt":
            import ctypes

            class Mem(ctypes.Structure):
                _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "avail", "tpf", "apf", "tv", "av", "ext")]
            m = Mem()
            m.size = ctypes.sizeof(m)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.avail / 2.0 ** 30
        with open("/proc/meminfo", encoding="ascii") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / 2.0 ** 20
    except Exception:
        pass
    return 0.0


def plan_workers(cpus=None, free=None):
    """(so luong doc, so nhan moi luong). Moi luong them can khoang 1,5 GB RAM trong."""
    cpus = cpus or os.cpu_count() or 4
    free = free_ram_gb() if free is None else free
    n = min(6 if cpus >= 16 else 4, max(1, cpus - 1), 1 + int(max(0.0, free - 2.0) // 1.5))
    return n, (max(1, cpus // (2 * n)) if n > 1 else 0)


def gpu_names():
    if os.name != "nt":
        return []
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_VideoController | ForEach-Object Name"],
                           capture_output=True, text=True, timeout=30, creationflags=E.NOWIN)
        return [s.strip() for s in r.stdout.splitlines() if s.strip()]
    except Exception:
        return []


def pick_card(names):
    """Ten cac card -> ("cuda" | "dml" | "", ten card se dung). NVIDIA uu tien."""
    for n in names:
        if re.search(r"nvidia|geforce|quadro|tesla|\brtx\b|\bgtx\b", n, re.I):
            return "cuda", n
    for n in names:
        if re.search(r"radeon|\bamd\b|intel|\barc\b", n, re.I):
            return "dml", n
    return "", ""


# ------------------------------------------------------------ cai thu vien cho card
def _check(py, code):
    try:
        return E._run([py, "-c", code], timeout=180).returncode == 0
    except Exception:
        return False


def setup_card(py, kind, log, cancel=None):
    """Cai thu vien de chay tren card (1 lan). Nem EngineError; hong giua chung thi tra lai thu vien CPU cu."""
    def pip(*a, stop=True):
        rc = E._stream([py, "-m", "pip"] + list(a), log, cancel if stop else None)
        if stop and cancel and cancel():
            raise E.EngineError("Đã dừng.")
        return rc

    if kind == "cuda":
        torch_ok = _check(py, CUDA_CHECK)
        if torch_ok and _check(py, EXTRA_CHECK):
            return
        if not torch_ok:
            log("Tải thư viện cho card NVIDIA (khoảng 3,5 GB, chỉ 1 lần)…")
        raw = E.pip_progress(py, log)
        failed = "Tải thư viện cho card NVIDIA không xong. Kiểm tra mạng và ổ đĩa còn trống rồi bấm lại."
        if not torch_ok:                                        # đã có torch chạy được card thì không tải lại 3,4 GB
            pip("uninstall", "-y", "torch", "torchaudio")       # ban torch chi-CPU cung so phien ban thi pip se khong thay
            if pip("install", *raw, *TORCH_CUDA):
                raise E.EngineError(failed)
        if pip("install", *raw, *CUDA_EXTRA):
            raise E.EngineError(failed)
        if not _check(py, CUDA_CHECK):
            raise E.EngineError("Card NVIDIA chưa chạy được. Cập nhật driver NVIDIA rồi bấm lại.")
        return
    if _check(py, DML_CHECK):
        return
    log("Tải thư viện cho card AMD / Intel (chỉ 1 lần)…")
    ok = False
    raw = E.pip_progress(py, log)
    try:
        pip("uninstall", "-y", "onnxruntime")
        ok = pip("install", *raw, "onnxruntime-directml") == 0 and _check(py, DML_CHECK)
    finally:
        if not ok:                                              # tra lai ban CPU de van doc duoc
            restore_cpu(py, log)
    if not ok:
        raise E.EngineError("Card này không dùng được DirectML. Máy vẫn đọc bằng CPU như cũ.")


def restore_cpu(py, log):
    """Go ban DirectML, cai lai onnxruntime thuong (khi card AMD / Intel khong nhanh hon hoac loi)."""
    log("Trả lại thư viện CPU…")
    E._stream([py, "-m", "pip", "uninstall", "-y", "onnxruntime-directml"], log, None)
    E._stream([py, "-m", "pip", "install", "--force-reinstall", "--no-deps", "onnxruntime"], log, None)


# ------------------------------------------------------------ doc song song
def read(main, parts, one, cancel, out, helpers=(), start=None, done=lambda part: None, log=lambda s: None):
    """Doc cac doan bang tien trinh 'main' + cac tien trinh phu. one(engine, part) -> gia tri, ghi vao out[part];
    loi rieng cua 1 doan -> out[part] = Exception. EngineError o 'main' -> nem ra (cac doan da xong van con trong out);
    o tien trinh phu -> tra doan lai cho nguoi khac va bo tien trinh phu do. helpers: cac E.Engine chua chay, start(x) khoi dong + nap model."""
    jobs = collections.deque(parts)
    cv = threading.Condition()
    state = {"run": 0, "stop": False}

    def take():
        with cv:
            if state["stop"] or not jobs:
                return None
            state["run"] += 1
            return jobs.popleft()

    def work(eng, part):
        try:
            val = one(eng, part)
        except E.EngineError:
            with cv:
                state["run"] -= 1
                jobs.appendleft(part)
                cv.notify_all()
            raise
        except Exception as e:
            val = e
        with cv:
            out[part] = val
            state["run"] -= 1
            done(part)
            cv.notify_all()

    def idle():
        with cv:
            if not jobs and not state["run"]:
                return False
            cv.wait(0.2)
        return True

    def helper(x):
        try:
            start(x)
            while not (state["stop"] or cancel()):
                part = take()
                if part is None:
                    if not idle():
                        return
                    continue
                work(x, part)
        except Exception as e:
            if not (state["stop"] or cancel()):
                log("Một luồng đọc phụ dừng: %s" % str(e)[:120])
        finally:
            x.stop()

    for x in helpers:
        threading.Thread(target=helper, args=(x,), daemon=True).start()
    try:
        while True:
            if cancel():
                raise E.EngineError("Đã dừng")
            part = take()
            if part is None:
                if not idle():
                    break
                continue
            work(main, part)
    finally:
        with cv:
            state["stop"] = True
            cv.notify_all()
        for x in helpers:
            x.stop()
    return out


# ------------------------------------------------------------ do tren may nay
def progress_only(log):
    """Tu tien trinh giong chi chuyen ra cac dong tien do tai model (de thanh tien trinh chay), bo dong khac."""
    def take(s):
        if "%|" in s or "downloading bytes" in s:
            log(s)
    return take


def benchmark(py, script_dir, nano, int8, kind, cancel, log=lambda s: None, extra_path=None):
    """Doc cung 12 cau bang CPU (nhieu luong) va bang card. -> (giay_cpu, giay_card | None neu card khong chay duoc, so luong CPU)."""
    tmp = tempfile.mkdtemp(prefix="autostudio_bench_")
    n, th = plan_workers()

    def run(device, count, threads):
        engines = [E.Engine(on_stderr=progress_only(log)) for _ in range(count)]
        try:
            for x in engines:
                if cancel():
                    raise E.EngineError("Đã dừng.")
                x.start(py, script_dir, extra_path=extra_path)
                x.load(nano, int8, device, threads)
            main = engines[0]
            if device in CARD and main.backend not in ("pytorch", "dml"):
                return None                                     # thu vien tu quay ve CPU: card khong chay
            voice = main.presets[0][0] if main.presets else ""

            def one(eng, i):
                eng.speak(SAMPLES[i], "preset", voice, "", os.path.join(tmp, "%s_%d.wav" % (device, i)))
                return True

            batched = main.backend == "pytorch"
            for x in engines:                                   # doc nhap 1 cau (lan dau luon cham), khong tinh gio
                if batched:
                    x.speak_many([(s, os.path.join(tmp, "warm%d.wav" % i)) for i, s in enumerate(SAMPLES[:2])], "preset", voice, "")
                else:
                    one(x, 0)
            t0 = time.time()
            if batched:
                main.speak_many([(s, os.path.join(tmp, "b%d.wav" % i)) for i, s in enumerate(SAMPLES)], "preset", voice, "")
            else:
                out = {}
                read(main, range(len(SAMPLES)), one, cancel, out, helpers=engines[1:], start=lambda x: None, log=log)
                for v in out.values():
                    if isinstance(v, Exception):
                        raise v
            return time.time() - t0
        finally:
            for x in engines:
                x.stop()

    try:
        log("Đọc thử bằng CPU (%d luồng)…" % n)
        cpu = run("cpu", n, th)
        log("Đọc thử bằng card…")
        try:
            card = run(kind, 1, 0)
        except E.EngineError as e:
            if cancel():
                raise
            log("Card báo lỗi khi đọc thử: %s" % str(e)[:200])
            card = None
        return cpu, card, n
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
