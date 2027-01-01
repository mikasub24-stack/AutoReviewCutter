# -*- coding: utf-8 -*-
"""Dong co giong cho tab Ninh Don TTS: VieNeu-TTS (thu vien AI rat nang: torch...) KHONG dong goi duoc vao file exe -> chay trong TIEN TRINH RIENG
bang Python cua moi truong .venv (tao 1 lan ngay trong tab). Tien trinh chinh chi trao doi cac dong JSON qua stdin/stdout:
   -> {"cmd":"load","nano":false,"int8":false,"device":"","threads":0}   <- {"ev":"loaded","sr":48000,"presets":[...],"backend":"onnx|pytorch|dml"}
   -> {"cmd":"speak_many","items":[{"text":..,"out":..}],"kind":..,"val":..,"path":..}   <- {"ev":"done"}   (doc gop, card NVIDIA)
   -> {"cmd":"speak","id":1,"text":..,"kind":"custom|preset","val":..,"path":<tep WAV mau>,"out":<tep WAV ket qua>}   <- {"ev":"done","id":1,"sr":48000}
   -> {"cmd":"quit"}
Loi -> {"ev":"error","msg":..}. Moi doan van ban la 1 lan goi => Dung / tien do / nghi do tien trinh chinh dieu khien."""
import collections, json, os, queue, re, subprocess, sys, threading

from . import voicepack

NOWIN = 0x08000000 if os.name == "nt" else 0
PIP_TARGET = "vieneu"

WORKER_SRC = r'''# -*- coding: utf-8 -*-
# Tien trinh dong co giong (tu Auto Studio sinh ra, KHONG sua tay - se bi ghi de). Chay bang python cua .venv.
import os, sys, json, wave, traceback
OUT = sys.stdout
sys.stdout = sys.stderr            # thu vien in gi ra stdout cung khong lam hong giao thuc JSON

tts, sr, backend = None, 48000, "onnx"
enrolled, bad = {}, set()                          # enrolled: ten giong -> (kich thuoc, mtime) cua file mau luc nap; file mau doi (ghi de / them lai cung ten) thi nap lai
pid = {}                           # nhan hien thi (mo ta: "⭐ Adam bựa — Nam · Bắc…") -> TEN/ID that cua giong; thu vien chi tra cuu theo ID


def send(o):
    OUT.write(json.dumps(o, ensure_ascii=False) + "\n")
    OUT.flush()


on_card = []                       # ten cac model that su dang chay tren card (DirectML)


def real_copy(path):
    """Cache Hugging Face dung lien ket tuong trung; vai ban onnxruntime (ban DirectML) khong chiu doc du lieu qua lien ket.
    Tao thu muc toan tep that (lien ket cung, khong ton them dia) va tra ve duong dan model trong do."""
    import hashlib, shutil
    src = os.path.dirname(os.path.abspath(str(path)))
    dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "real", hashlib.md5(src.encode("utf-8")).hexdigest()[:12])
    os.makedirs(dst, exist_ok=True)
    for name in os.listdir(src):
        a, b = os.path.realpath(os.path.join(src, name)), os.path.join(dst, name)
        if not os.path.isfile(a) or (os.path.isfile(b) and os.path.getsize(a) == os.path.getsize(b)):
            continue
        tmp = b + ".%d.tmp" % os.getpid()
        try:
            os.link(a, tmp)
        except OSError:
            shutil.copy2(a, tmp)
        try:
            os.replace(tmp, b)
        except OSError:                      # tien trinh khac vua tao xong va dang mo
            os.remove(tmp)
    return os.path.join(dst, os.path.basename(str(path)))


def patch_sessions(card):
    """Boc onnxruntime.InferenceSession: (1) model khong doc duoc qua lien ket -> doc ban tep that; (2) card=True: dua cac model
    lon len card (DirectML). Model chay tung buoc ti hon (decode_step, acoustic) o lai CPU vi chep qua card moi buoc con cham hon."""
    try:
        import onnxruntime as ort
    except ImportError:
        return
    card = card and "DmlExecutionProvider" in ort.get_available_providers()
    base = getattr(ort.InferenceSession, "_base", ort.InferenceSession)

    class Session(base):
        _base = base

        def __init__(self, path, sess_options=None, providers=None, **kw):
            def open_(p):
                name = os.path.basename(str(p))
                if card and "decode_step" not in name and "acoustic" not in name:
                    so = ort.SessionOptions()
                    so.enable_mem_pattern = False
                    so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
                    try:
                        base.__init__(self, p, so, providers=["DmlExecutionProvider", "CPUExecutionProvider"], **kw)
                        if "DmlExecutionProvider" in self.get_providers():
                            on_card.append(name)
                        return
                    except Exception as e:
                        if "External data" in str(e):
                            raise
                        sys.stderr.write("Card khong chay duoc %s: %s\n" % (name, str(e)[:120]))
                base.__init__(self, p, sess_options, providers=providers, **kw)

            try:
                open_(path)
            except Exception as e:
                if "External data" not in str(e) or not isinstance(path, (str, os.PathLike)):
                    raise
                open_(real_copy(path))

    ort.InferenceSession = Session


def load(nano, int8, device="", threads=0):
    """device: "" = thu vien tu chon, "cpu", "cuda" (NVIDIA), "dml" (AMD / Intel)."""
    global tts, sr, backend
    on_card.clear()
    patch_sessions(device == "dml")
    from vieneu import Vieneu
    kw = {"mode": "v3nano" if nano else "v3turbo"}
    if not nano:
        if int8 and device != "dml":
            kw["precision"] = "int8"
        if device in ("cpu", "dml"):
            kw["backend"] = "onnx"
    if threads:
        kw["threads"] = int(threads)
    try:
        tts = Vieneu(**kw)
    except Exception:
        if nano or kw.get("backend") == "onnx":
            raise
        sys.stderr.write(traceback.format_exc())
        kw["backend"] = "onnx"                      # card loi -> van doc duoc bang CPU
        tts = Vieneu(**kw)
    backend = "dml" if on_card else str(getattr(tts, "backend", "onnx"))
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


def enroll(val, path):
    """Nap giong mau 1 lan. False = thu vien khong nap duoc, doc thang tu tep mau (ref_audio)."""
    if val in bad:
        return False
    try:
        try:
            sig = (os.path.getsize(path), int(os.path.getmtime(path)))
        except OSError:
            sig = None
        if enrolled.get(val, "-") != sig:
            tts.add_voice(val, path)
            enrolled[val] = sig
        return True
    except Exception as e:
        bad.add(val)
        sys.stderr.write("add_voice khong dung duoc (%s), chuyen sang ref_audio.\n" % str(e)[:80])
        return False


''' + voicepack.SRC + r'''

packs = {}                          # goi giong dung san da giai ma trong tien trinh nay


def pack_voice(path, name):
    """Giong dung san trong tep ma hoa -> {"style", "emb", "codes"}."""
    st = os.stat(path)
    key = (str(path), st.st_size, st.st_mtime)
    if key not in packs:
        with open(path, "rb") as fh:
            got = pack_open(fh.read())["voices"]
        packs.clear()
        packs[key] = got
    if name not in packs[key]:
        raise ValueError("Không thấy giọng «%s» trong tệp giọng đi kèm." % name)
    return packs[key][name]


# (tan so, so mau) -> (ma kiem PCM, kieu doc). "goc": mau moi, da la am thanh mong muon; "am": mau cu, chinh do am; "tm": thuyet minh phim.
HN_REFS = {
    (48000, 291840): ("8a56fd9a1863b1d05c6876acd54e5701bd4e6c702a8ff10fd16f5accd1c1b967", "goc"),
    (48000, 295680): ("c5f5abed1302d2dcc5bb44af9688059f8af700515cd9c2417cc63ebe10c91c30", "tm"),
    (24000, 171840): ("2be2efcd609eeea38ef700918ed99425115cf30fd506f979ede297b3240069b6", "am"),
}


def is_hn(kind, path, val=""):
    """None neu khong phai giong Nữ Bắc Ấm / Nữ Thuyết Minh; nguoc lai la kieu doc."""
    if kind != "custom" or not path:
        return None
    if str(path).endswith(".vpk"):
        return pack_voice(path, val)["style"]
    import hashlib
    try:
        with wave.open(str(path), "rb") as w:
            hit = HN_REFS.get((w.getframerate(), w.getnframes()))
            if hit is None or (w.getnchannels(), w.getsampwidth()) != (1, 2):
                return None
            if hashlib.sha256(w.readframes(w.getnframes())).hexdigest() != hit[0]:
                return None
            return hit[1]
    except (OSError, wave.Error, EOFError):
        return None


def hn_body(a,sr):
    """Tăng độ đầy ở nguyên âm, giữ âm đầu và cao độ."""
    import numpy as np
    if len(a)<1024: return a
    pad=512
    u=np.pad(a,pad,mode='reflect')
    n=1<<(len(u)-1).bit_length()
    hz=np.fft.rfftfreq(n,d=1/sr)
    def bell(center,width):
        return np.exp(-.5*(np.log2(np.maximum(hz,1.)/center)/width)**2)
    gain=1.25*bell(308,.62)+1.1*bell(555,.40)+2.55*bell(976,.51)+1.72*bell(1550,.48)-1.25*bell(2700,.35)+.72*bell(4400,.44)-.6*bell(6700,.4)
    y=np.fft.irfft(np.fft.rfft(u,n=n)*10**(gain/20),n=n)[pad:pad+len(a)]
    # Small gain rides on the body of each phrase, with a soft ceiling.
    hop=sr//100
    frames=np.pad(y,(0,(-len(y))%hop)).reshape(-1,hop)
    power=np.mean(frames**2,axis=1)
    win=np.hanning(25)
    rms=np.sqrt(np.convolve(np.pad(power,12,mode='edge'),win/win.sum(),mode='valid'))
    weight=np.clip((rms-.008)/.045,0,1)
    level=weight*np.clip((-18.0-20*np.log10(rms+1e-7))*.22,-1.25,1.45)
    y*=10**(np.interp(np.arange(len(y)),(np.arange(len(level))+.5)*hop,level)/20)
    y*=min(1.32,.86/max(1e-7,abs(y).max()))
    return y.astype(np.float32)


def hn_trim(a, sr):
    """Cat im lang thua o dau / cuoi moi doan, de khoang nghi giua cac cau dung bang muc da dat (khong cong them duoi im cua mo hinh)."""
    import numpy as np
    hop = sr // 100
    env = np.sqrt(np.mean(a[:len(a) // hop * hop].reshape(-1, hop) ** 2, axis=1))
    if not env.size:
        return a
    loud = np.flatnonzero(env > env.max() * .012)                  # nguong -38 dB so voi cho to nhat
    if not loud.size:
        return a
    out = a[max(0, loud[0] * hop - sr // 25):min(len(a), (loud[-1] + 1) * hop + sr // 11)].copy()     # chua 0,04 s dau, 0,09 s duoi
    fade = min(sr // 200, len(out) // 2)
    if fade:
        ramp = np.linspace(0, 1, fade, dtype=np.float32)
        out[:fade] *= ramp
        out[-fade:] *= ramp[::-1]
    return out


def hn_tempo(a, sr, rate):
    """Doc nhanh hon ma giu cao do (ffmpeg atempo, app da co san); khong chay duoc ffmpeg thi giu nguyen toc do."""
    import numpy as np, subprocess
    pcm = ["-f", "f32le", "-ar", str(sr), "-ac", "1"]
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", *pcm, "-i", "pipe:0", "-filter:a", "atempo=%.3f" % rate, *pcm, "pipe:1"],
                           input=a.astype("<f4").tobytes(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=0x08000000 if os.name == "nt" else 0)
    except OSError:
        sys.stderr.write("Khong thay ffmpeg, giu toc do doc binh thuong.\n")
        return a
    if r.returncode or not r.stdout:
        return a
    return np.frombuffer(r.stdout, dtype="<f4").astype(np.float32)


def hn_args(path, style, val=""):
    """Tham so doc chung cho 1 doan va cho doc gop, de hai cach ra cung mot kieu giong."""
    if sr != 48000:
        raise ValueError("Chọn VieNeu v3 Turbo 48 kHz cho giọng Nữ Bắc Ấm.")
    temperature, top_k, top_p = (.8, 25, .95) if style == "tm" else (.72, 20, .92)      # thuyet minh: len xuong giong nhieu hon
    kw = dict(temperature=temperature, top_k=top_k, top_p=top_p)
    if str(path).endswith(".vpk"):                                   # giong dung san: ma giong tinh truoc, khong co tep am thanh
        import numpy as np
        v = pack_voice(path, val)
        kw["voice"] = {"speaker_emb": np.array(v["emb"], np.float32), "codes": np.array(v["codes"], np.int64)}
    else:
        kw.update(ref_audio=path, denoise=False)
    return kw


def hn_synth(text, path, style, val=""):
    import numpy as np
    kw = hn_args(path, style, val)
    rng = np.random.get_state()
    try:
        np.random.seed(56)
        a = tts.infer(text, **kw)
    finally:
        np.random.set_state(rng)
    return hn_finish(a, style)


def hn_finish(a, style):
    """Phan xu ly sau khi mo hinh doc xong 1 doan."""
    import numpy as np
    a = np.asarray(a, dtype=np.float32).reshape(-1)
    if not a.size or not np.isfinite(a).all() or np.max(np.abs(a)) < 1e-5:
        raise ValueError("Giọng Nữ Bắc Ấm trả về âm thanh trống hoặc lỗi.")
    a = hn_trim(a, sr)
    if style == "tm":
        return hn_tempo(a, sr, 1.1)
    return hn_body(a, sr) if style == "am" else a


def synth(text, kind, val, path):
    import numpy as np
    style = is_hn(kind, path, val)
    if style is not None:
        return hn_synth(text, path, style, val)
    if kind == "preset":
        a = tts.infer(text, voice=preset_id(val))
    else:
        a = None
        if enroll(val, path):
            try:
                a = tts.infer(text, voice=val)
            except Exception as e:
                bad.add(val)
                sys.stderr.write("Giong da nap khong doc duoc (%s), chuyen sang ref_audio.\n" % str(e)[:80])
        if a is None:
            a = tts.infer(text, ref_audio=path)
    return np.asarray(a, dtype=np.float32).reshape(-1)


def synth_many(items, kind, val, path):
    """Doc nhieu doan mot luot (card NVIDIA nhanh hon han khi gop)."""
    import numpy as np, time
    from concurrent.futures import ThreadPoolExecutor
    style = is_hn(kind, path, val)
    if style is not None and backend == "pytorch" and hasattr(tts, "infer_batch"):      # card NVIDIA: doc gop, cung tham so voi doc tung doan
        t0 = time.time()
        out = tts.infer_batch([it["text"] for it in items], batch_size=len(items), **hn_args(path, style, val))
        t1 = time.time()
        # hau ky (cat lang, doi toc do bang ffmpeg) chay song song: lam lan luot tung doan thi card ngoi cho
        with ThreadPoolExecutor(min(8, os.cpu_count() or 4)) as pool:
            list(pool.map(lambda p: write_wav(p[0]["out"], hn_finish(p[1], style)), zip(items, out)))
        return {"gen": t1 - t0, "post": time.time() - t1}
    if style is not None or not hasattr(tts, "infer_batch"):
        for it in items:
            write_wav(it["out"], synth(it["text"], kind, val, path))
        return
    if kind == "preset":
        kw = {"voice": preset_id(val)}
    else:
        kw = {"voice": val} if enroll(val, path) else {"ref_audio": path}
    out = tts.infer_batch([it["text"] for it in items], batch_size=len(items), **kw)
    for it, a in zip(items, out):
        write_wav(it["out"], np.asarray(a, dtype=np.float32).reshape(-1))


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
            presets = load(bool(c.get("nano")), bool(c.get("int8")), c.get("device") or "", c.get("threads") or 0)
            send({"ev": "loaded", "sr": sr, "presets": presets, "backend": backend})
        elif cmd == "speak_many":
            if tts is None:
                raise RuntimeError("Model chua duoc tai.")
            took = synth_many(c["items"], c.get("kind", "custom"), c.get("val", ""), c.get("path", ""))
            send(dict(took or {}, ev="done", id=c.get("id"), sr=sr))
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
    cands += [["python"], ["python3"]]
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
    return ("Chưa có Python 3.10–3.13 trên máy và không tự tải được.\nCài Python 3.12 từ https://www.python.org/downloads/ "
            "(nhớ tick «Add python.exe to PATH»), mở lại chương trình rồi bấm Cài đặt.")


def embed_python(venv_dir, log, cancel=None, urls=None, getpip_url=None, force_nt=False):
    """May CHUA co Python: tai ban 'embeddable' cua python.org (~10 MB, khong can cai dat) vao <venv_dir>\\Scripts roi bat pip (get-pip).
    Sau do <venv_dir>\\Scripts\\python.exe dung nhu python cua .venv (venv_python() tim thay), pip install chay binh thuong. Chi cho Windows 64-bit.
    Nem EngineError (thong bao tieng Viet)."""
    import platform, zipfile, glob
    import tools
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


def pip_progress(py, log):
    """Tham so de pip in tien do tung dong luc dang tai (pip >= 24.1); pip cu thi cap nhat truoc, khong duoc thi thoi."""
    new_enough = "import pip,sys;v=pip.__version__.split('.');sys.exit(0 if (int(v[0]),int(v[1]))>=(24,1) else 1)"
    try:
        if _run([py, "-c", new_enough], timeout=60).returncode:
            log("Cập nhật pip để hiện được tiến độ tải…")
            _run([py, "-m", "pip", "install", "-U", "pip"], timeout=300)
            if _run([py, "-c", new_enough], timeout=60).returncode:
                return []
        return ["--progress-bar", "raw"]
    except Exception:
        return []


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
            log("1/3  Máy chưa có Python 3.10–3.13 → tự tải Python gọn nhẹ của python.org (~10 MB) rồi dùng riêng cho tool này…")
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
    raw = pip_progress(py, log)
    rc = _stream([py, "-m", "pip", "install", *raw, "-U", pip_target], log, cancel)
    if rc != 0 and not (cancel and cancel()):
        log("Cài lần 1 lỗi, thử lại không dùng bộ nhớ đệm…")
        rc = _stream([py, "-m", "pip", "install", *raw, "-U", "--no-cache-dir", pip_target], log, cancel)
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
        self.device, self.backend = "", "onnx"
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
        env.setdefault("TQDM_POSITION", "-1")          # huggingface_hub: in tien do tai model ca khi khong co cua so lenh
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

    def load(self, nano, int8, device="", threads=0):
        ev = self.call({"cmd": "load", "nano": bool(nano), "int8": bool(int8), "device": device or "", "threads": int(threads or 0)})
        self.sr, self.presets, self.key = int(ev.get("sr") or 48000), list(ev.get("presets") or []), (bool(nano), bool(int8))
        self.device, self.backend = device or "", str(ev.get("backend") or "onnx")
        return ev

    def speak_many(self, pairs, kind, val, voice_path):
        """pairs: [(chu, tep WAV ra)] - doc gop mot luot."""
        self._id += 1
        return self.call({"cmd": "speak_many", "id": self._id, "items": [{"text": t, "out": o} for t, o in pairs], "kind": kind, "val": val, "path": voice_path})

    def speak(self, text, kind, val, voice_path, out_wav):
        """Doc 1 doan -> ghi WAV 16-bit mono vao out_wav. Tra ve sample rate."""
        self._id += 1
        ev = self.call({"cmd": "speak", "id": self._id, "text": text, "kind": kind, "val": val, "path": voice_path, "out": out_wav})
        return int(ev.get("sr") or self.sr)
