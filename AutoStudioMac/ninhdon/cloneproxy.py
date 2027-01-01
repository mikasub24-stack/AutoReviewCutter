# -*- coding: utf-8 -*-
"""Doc cau bang giong ★ (giong clone cua tab «Trinh doc van ban», VieNeu offline) cho tab LONG TIENG SRT - khong can mo tab kia.

Dung chung du lieu cua tab: thu muc du lieu ninhdon (settings.json: moi truong Python / model, voices.json + ref/: giong mau).
Khong dung Tk: nhan `engine` (E.Engine dang chay cua tab neu co, de khong nap model hai lan) hoac tu tao tien trinh rieng."""
import hashlib, json, os, shutil, tempfile, time
from concurrent.futures import ThreadPoolExecutor

from . import clonevoice as CV
from . import engine as E
from . import fastread as F
from .plan import DEFAULT_VOICES, ENGINES, build_plan

SPOKEN_LIMIT = 320
KEEP_MIN = 8              # tu chung nay cau tro len thi luu tung doan da doc: bam Dung / loi giua chung, chay lai khong mat
KEEP_DAYS = 7


def _read_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, type(default)) else default
    except Exception:
        return default


class CloneError(RuntimeError):
    pass


class CloneVoices:
    def __init__(self, data_dir, app_dir="", find_ffmpeg=None, engine=None, tools_dir=""):
        self.dir = data_dir
        self.app_dir, self.find_ffmpeg, self.tools_dir = app_dir, find_ffmpeg, tools_dir
        self.eng = engine
        self.owned = None                                   # tien trinh rieng do minh khoi dong (de dung lai / tat)
        self.where = ""                                     # dang doc bang gi (card / CPU) - hien o dong tien do

    # ------------------------------------------------------------ du lieu
    def p(self, *a):
        return os.path.join(self.dir, *a)

    def settings(self):
        return _read_json(self.p("settings.json"), {})

    def builtins(self):
        return CV.builtin_voices(self.app_dir)

    def voice_files(self):
        return CV.merge_voices(DEFAULT_VOICES, _read_json(self.p("voices.json"), {}), self.p("ref"), self.builtins())

    def path_of(self, name):
        f = self.voice_files().get(name, "")
        return f if os.path.isabs(f) else os.path.join(self.p("ref"), f)

    def names(self):
        """Ten cac giong ★ co that su file mau tren may."""
        return [n for n in self.voice_files() if os.path.isfile(self.path_of(n))]

    def wav_names(self):
        """Giong ★ co tep am thanh mau (de dong co khac bat chuoc); giong dung san khong co tep am thanh."""
        return [n for n in self.names() if n not in self.builtins()]

    def wav_of(self, name):
        return "" if name in self.builtins() else self.path_of(name)

    def model_flags(self):
        cfg = self.settings()
        return "Nano" in str(cfg.get("engine") or ENGINES[0]), bool(cfg.get("int8"))

    def python(self):
        cfg = self.settings()
        p = E.resolve_python(cfg.get("py") or "")
        if p:
            return p
        d = E.venv_python(self.p(".venv"))
        return d if os.path.isfile(d) else ""

    def check(self, names):
        """Co the doc cac giong ★ nay khong? Tra ve '' neu duoc, nguoc lai la cau giai thich cho nguoi dung."""
        missing = [n for n in names if n not in self.names()]
        if missing:
            return "Không thấy file mẫu của giọng ★ %s (đã xóa?). Chọn giọng khác hoặc thêm lại ở tab «Trình đọc văn bản»." % ", ".join(missing)
        return self.check_env("Giọng ★")

    def check_env(self, what="Giọng ★"):
        """Moi truong VieNeu da san sang chua (giong ★ va giong co san deu can): '' neu duoc, nguoc lai la cau giai thich."""
        if self.eng is not None and getattr(self.eng, "alive", False):
            return ""
        py = self.python()
        if not py:
            return "%s cần môi trường VieNeu (cài một lần ở tab «Trình đọc văn bản»: bấm «Cài đặt»). Chưa cài nên chưa đọc được." % what
        if not E.has_vieneu(py):
            return "Môi trường giọng nói có nhưng thiếu VieNeu-TTS. Mở tab «Trình đọc văn bản» và bấm «Cài đặt» để cài thêm."
        return ""

    # ------------------------------------------------------------ dong co
    def _engine(self, log, device=None):
        """device None: dung dong co cua tab neu dang chay, khong thi khoi dong theo lua chon da do (settings "gpu")."""
        if device is None:
            if self.eng is not None and getattr(self.eng, "alive", False):
                return self.eng
            device = str(self.settings().get("gpu") or "")
        nano, int8 = self.model_flags()
        if self.owned is None:
            self.owned = E.Engine(on_stderr=lambda s: None)
        if not (self.owned.alive and self.owned.key == (nano, int8) and getattr(self.owned, "device", "") == device):
            log("Đang tải model giọng ★ (lần đầu có thể vài phút)…")
            self.owned.start(self.python(), self.p("engine"), extra_path=self._extra_path())
            self.owned.load(nano, int8, device)
        return self.owned

    def _extra_path(self):
        ff = self.find_ffmpeg() if self.find_ffmpeg else ""
        return (os.path.dirname(ff) if ff else self.tools_dir) or None

    def close(self):
        """Tat tien trinh rieng (khong dong dong co cua tab, neu dung chung)."""
        if self.owned is not None:
            try:
                self.owned.stop()
            except Exception:
                pass
            self.owned = None

    # ------------------------------------------------------------ doan da doc
    def _store(self):
        """Thu muc luu cac doan da doc (de chay lai khong phai doc lai); don tep cu hon 7 ngay."""
        d = self.p("tts_cache")
        try:
            os.makedirs(d, exist_ok=True)
            old = time.time() - KEEP_DAYS * 86400
            for f in os.scandir(d):
                if f.is_file() and f.stat().st_mtime < old:
                    os.remove(f.path)
        except OSError:
            pass
        return d if os.path.isdir(d) else ""

    # ------------------------------------------------------------ doc
    def synth_many(self, texts, name, cancel, decode, progress=None, log=lambda s: None, limit=SPOKEN_LIMIT, af=None, trim=True, comma=0.0, preset=False):
        """texts: list chu. decode(path, trim, af, cancel) -> PCM (audio.decode). -> (res{k: PCM}, errs{k: Exception}).
        Moi cau chia theo cau / doan <= limit ky tu (cau tieng Anh co so thi doi so sang chu), cac doan noi bang 0,12 giay lang;
        comma > 0: them nghi nhe o dau phay / dau cau trong cau (moi ve doc rieng).
        Nhieu cau: doc nhieu luong CPU cung luc, hoac doc gop tren card NVIDIA; doan da doc duoc luu lai."""
        import numpy as np, audio, textplan
        err = self.check_env("Giọng VieNeu") if preset else self.check([name])
        if err:
            raise CloneError(err)
        eng = None
        if preset:
            eng = self._engine(log)
            have = [str(r[1]) for r in (getattr(eng, "presets", None) or []) if len(r) >= 2]
            if have and name not in have:
                raise CloneError("bộ giọng trong máy chưa có «%s». Mở tab «Trình đọc văn bản» bấm «Cài đặt» để cập nhật, hoặc chọn giọng khác." % name)
            if have:
                try:                                             # ghi lai de luoi giong lan sau hien dung bo dang cai
                    with open(self.p("vieneu_presets.json"), "w", encoding="utf-8") as fh:
                        json.dump([list(r[:2]) for r in eng.presets], fh, ensure_ascii=False)
                except OSError:
                    pass
        vpath = "" if preset else self.path_of(name)
        kind = "preset" if preset else "custom"
        res, errs, plans, users, left = {}, {}, {}, {}, {}
        total, t0 = len(texts), time.time()
        for k, text in enumerate(texts):
            try:
                items = [(typ, v) for typ, v in build_plan(text, 0.0, 0.0, limit, keep_tags=True, en_numbers=True, comma_pause=comma) if typ == "pause" or textplan.speakable(v)]
                if not any(typ == "text" for typ, _ in items):
                    raise CloneError("không có chữ để đọc")
            except Exception as e:
                errs[k] = e
                continue
            plans[k] = items
            need = {v for typ, v in items if typ == "text"}
            left[k] = len(need)
            for part in need:
                users.setdefault(part, []).append(k)
        parts = list(dict.fromkeys(v for k in plans for typ, v in plans[k] if typ == "text"))
        count = [len(errs)]

        def done(part, report=True):
            for k in users.get(part, ()):
                left[k] -= 1
                if not left[k]:
                    count[0] += 1
                    if progress and report:
                        progress(count[0], total)

        if errs and progress:
            progress(count[0], total)
        tmpd = tempfile.mkdtemp(prefix="autostudio_clone_")
        store = self._store() if len(texts) >= KEEP_MIN else ""
        sig = ""
        if store:
            try:
                st = os.stat(vpath) if vpath else None
                sig = json.dumps([kind, name, list(self.model_flags()), [st.st_size, int(st.st_mtime)] if st else 0], ensure_ascii=False)
            except OSError:
                sig = json.dumps([kind, name, list(self.model_flags())], ensure_ascii=False)

        if store and vpath:
            from .clonevoice import hn_reference
            if hn_reference(vpath) is not None:
                sig += "|hn-warm-3"

        def saved(part):
            return os.path.join(store, hashlib.sha1((sig + part).encode("utf-8")).hexdigest() + ".wav") if store else ""

        def fresh():
            fd, wav = tempfile.mkstemp(suffix=".tmp.wav", dir=store or tmpd)
            os.close(fd)
            return wav

        def sound(part, wav):
            """WAV vua doc (hoac da luu) -> PCM; doan hop le thi giu lai cho lan sau."""
            keep = saved(part)
            a = decode(wav, trim, af, cancel)
            if len(a) < audio.SR * 0.05:
                try:
                    os.remove(wav)
                except OSError:
                    pass
                raise CloneError("giọng ★ trả về âm thanh rỗng cho: " + part[:40])
            if keep and wav != keep:
                try:
                    os.replace(wav, keep)
                except OSError:
                    pass
            return a

        def one(engine, part):
            wav = fresh()
            try:
                engine.speak(part, kind, name, vpath, wav)
                return sound(part, wav)
            finally:
                if wav.startswith(tmpd) is False and os.path.isfile(wav):
                    try:
                        os.remove(wav)                            # ban nhap con sot trong thu muc luu
                    except OSError:
                        pass

        out, self.where = {}, ""

        def read_card(engine, todo):
            """Card NVIDIA: đọc gộp. Giải mã từng đoạn (ffmpeg) chạy song song, gối lên lượt đọc kế tiếp để card không phải ngồi chờ."""
            todo = sorted(todo, key=len, reverse=True)          # doan dai gan nhau vao mot luot: do phi vong chay cho doan dai nhat
            size, i, gen, post, began = F.BATCH, 0, 0.0, 0.0, time.time()
            pool = ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 4))
            pending = []

            def harvest(wait=False):
                before = count[0]
                while pending and (wait or pending[0][1].done()):
                    part, job = pending.pop(0)
                    try:
                        out[part] = job.result()
                    except Exception as ex:
                        out[part] = ex
                    done(part, report=False)
                if progress and count[0] > before:      # bao 1 lan cho ca dot: bao don dap thi dong tien do chi nhan lan dau
                    progress(count[0], total)
            self.where = "card NVIDIA"
            log("Đọc bằng card NVIDIA, gộp %d đoạn mỗi lượt…" % size)
            try:
                while i < len(todo):
                    if cancel():
                        raise E.EngineError("Đã dừng")
                    group = [(part, fresh()) for part in todo[i:i + size]]
                    try:
                        took = engine.speak_many(group, kind, name, vpath) or {}
                    except E.EngineError as ex:
                        if cancel() or not engine.alive:
                            raise
                        if "memory" in str(ex).lower() and size > F.BATCH_MIN:
                            size //= 2
                            log("Card thiếu bộ nhớ, giảm còn %d đoạn mỗi lượt…" % size)
                            continue
                        log("Đọc gộp lỗi (%s), đọc từng câu…" % str(ex)[:80])
                        harvest(True)
                        F.read(engine, [part for part, _ in group], one, cancel, out, done=done)
                        i += len(group)
                        continue
                    i += len(group)
                    if "gen" in took:
                        gen, post = gen + took["gen"], post + took.get("post", 0.0)
                        self.where = "card NVIDIA, mỗi %d đoạn: đọc %.1fs + xử lý %.1fs" % (len(group), took["gen"], took.get("post", 0.0))
                    harvest()
                    pending += [(part, pool.submit(sound, part, wav)) for part, wav in group]
            finally:
                harvest(True)
                pool.shutdown()
            log("Card NVIDIA: %d đoạn trong %.0f giây (mô hình đọc %.0f giây, xử lý âm thanh %.0f giây)." % (len(todo), time.time() - began, gen, post))

        def read_all(engine, todo):
            backend, device = getattr(engine, "backend", ""), getattr(engine, "device", "")
            if backend == "pytorch" and len(todo) > 1:
                read_card(engine, todo)
                return
            if device in F.CARD and backend == "onnx":
                self.where = "CPU, card không nạp được"
                log("Không nạp được card đồ họa, đang đọc bằng CPU.")
            else:
                self.where = "card (DirectML)" if backend == "dml" else "CPU"
            helpers, start = [], None
            if len(todo) >= F.POOL_MIN and getattr(engine, "backend", "onnx") == "onnx" and getattr(engine, "device", "") not in F.CARD and self.python():
                n, threads = F.plan_workers()
                if n > 1:
                    nano, int8 = self.model_flags()
                    py, extra = self.python(), self._extra_path()
                    helpers = [E.Engine() for _ in range(n - 1)]
                    self.where = "CPU, %d luồng" % n

                    def start(x):
                        x.start(py, self.p("engine"), extra_path=extra)
                        x.load(nano, int8, "cpu", threads)
                    log("Đọc bằng %d luồng cùng lúc…" % n)
            F.read(engine, todo, one, cancel, out, helpers=helpers, start=start, done=done, log=log)

        try:
            todo = []
            for part in parts:
                keep = saved(part)
                if keep and os.path.isfile(keep):
                    try:
                        out[part] = sound(part, keep)
                        os.utime(keep)
                        done(part)
                        continue
                    except CloneError:
                        pass
                todo.append(part)
            if len(todo) < len(parts):
                log("Dùng lại %d đoạn đã đọc lần trước." % (len(parts) - len(todo)))
            if todo:
                if cancel():
                    raise E.EngineError("Đã dừng")
                eng = eng or self._engine(log)
                try:
                    read_all(eng, todo)
                except E.EngineError:
                    if cancel() or getattr(eng, "device", "") not in F.CARD:
                        raise
                    log("Card đồ họa báo lỗi, đọc tiếp bằng CPU…")
                    self.close()
                    eng = self._engine(log, device="cpu")
                    read_all(eng, [part for part in todo if part not in out])
            for k, items in plans.items():
                arrs, wait = [], None
                for typ, v in items:
                    if typ == "pause":
                        wait = v                                  # nghi nhe o dau phay: dung cho doan chu ke tiep
                        continue
                    a = out[v]
                    if isinstance(a, Exception):                  # mot cau loi (khong phai dong co chet) thi bo qua cau do
                        errs[k] = a
                        break
                    if arrs:
                        arrs.append(audio.silence(0.12 if wait is None else wait))
                    arrs.append(a)
                    wait = None
                else:
                    res[k] = np.concatenate(arrs)
        finally:
            shutil.rmtree(tmpd, ignore_errors=True)
        log("Đọc %d câu bằng giọng %s %s mất %.1f giây" % (len(texts), "VieNeu" if preset else "★", name, time.time() - t0))
        return res, errs
