# -*- coding: utf-8 -*-
"""Doc cau bang giong ★ (giong clone cua tab «Trinh doc van ban», VieNeu offline) cho tab LONG TIENG SRT - khong can mo tab kia.

Dung chung du lieu cua tab: thu muc du lieu ninhdon (settings.json: moi truong Python / model, voices.json + ref/: giong mau).
Khong dung Tk: nhan `engine` (E.Engine dang chay cua tab neu co, de khong nap model hai lan) hoac tu tao tien trinh rieng."""
import json, os, tempfile, time

from . import engine as E
from .plan import DEFAULT_VOICES, ENGINES, build_plan

SPOKEN_LIMIT = 320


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

    # ------------------------------------------------------------ du lieu
    def p(self, *a):
        return os.path.join(self.dir, *a)

    def settings(self):
        return _read_json(self.p("settings.json"), {})

    def voice_files(self):
        d = dict(DEFAULT_VOICES)
        d.update(_read_json(self.p("voices.json"), {}))
        return d

    def path_of(self, name):
        f = self.voice_files().get(name, "")
        return f if os.path.isabs(f) else os.path.join(self.p("ref"), f)

    def names(self):
        """Ten cac giong ★ co that su file mau tren may."""
        return [n for n in self.voice_files() if os.path.isfile(self.path_of(n))]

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
    def _engine(self, log):
        if self.eng is not None and getattr(self.eng, "alive", False):
            return self.eng
        nano, int8 = self.model_flags()
        if self.owned is None:
            self.owned = E.Engine(on_stderr=lambda s: None)
        if not (self.owned.alive and self.owned.key == (nano, int8)):
            log("Đang tải model giọng ★ (lần đầu có thể vài phút)…")
            ff = self.find_ffmpeg() if self.find_ffmpeg else ""
            self.owned.start(self.python(), self.p("engine"), extra_path=(os.path.dirname(ff) if ff else self.tools_dir) or None)
            self.owned.load(nano, int8)
        return self.owned

    def close(self):
        """Tat tien trinh rieng (khong dong dong co cua tab, neu dung chung)."""
        if self.owned is not None:
            try:
                self.owned.stop()
            except Exception:
                pass
            self.owned = None

    # ------------------------------------------------------------ doc
    def synth_many(self, texts, name, cancel, decode, progress=None, log=lambda s: None, limit=SPOKEN_LIMIT, af=None, trim=True, comma=0.0, preset=False):
        """texts: list chu. decode(path, trim, af, cancel) -> PCM (audio.decode). -> (res{k: PCM}, errs{k: Exception}); doc lan luot (mot tien trinh, mot model).
        Moi cau chia theo cau / doan <= limit ky tu (cau tieng Anh co so thi doi so sang chu), cac doan noi bang 0,12 giay lang;
        comma > 0: them nghi nhe o dau phay / dau cau trong cau (moi ve doc rieng)."""
        import numpy as np, audio, textplan
        err = self.check_env("Giọng VieNeu") if preset else self.check([name])
        if err:
            raise CloneError(err)
        eng = self._engine(log)
        if preset:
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
        res, errs = {}, {}
        tmpd = tempfile.mkdtemp(prefix="autostudio_clone_")
        wav = os.path.join(tmpd, "chunk.wav")
        t0 = time.time()
        try:
            for k, text in enumerate(texts):
                if cancel():
                    raise E.EngineError("Đã dừng")
                items = [(typ, v) for typ, v in build_plan(text, 0.0, 0.0, limit, keep_tags=True, en_numbers=True, comma_pause=comma) if typ == "pause" or textplan.speakable(v)]
                arrs, wait = [], None
                try:
                    if not any(typ == "text" for typ, _ in items):
                        raise CloneError("không có chữ để đọc")
                    for typ, part in items:
                        if typ == "pause":
                            wait = part                                  # nghi nhe o dau phay: dung cho doan chu ke tiep
                            continue
                        eng.speak(part, "preset" if preset else "custom", name, vpath, wav)
                        a = decode(wav, trim, af, cancel)
                        if len(a) < audio.SR * 0.05:
                            raise CloneError("giọng ★ trả về âm thanh rỗng cho: " + part[:40])
                        if arrs:
                            arrs.append(audio.silence(0.12 if wait is None else wait))
                        arrs.append(a)
                        wait = None
                    res[k] = np.concatenate(arrs)
                except E.EngineError:
                    raise
                except Exception as e:                            # mot cau loi (khong phai dong co chet) thi bo qua cau do, doc tiep
                    errs[k] = e
                if progress:
                    progress(k + 1, len(texts))
        finally:
            try:
                import shutil
                shutil.rmtree(tmpd, ignore_errors=True)
            except Exception:
                pass
        log("Đọc %d câu bằng giọng %s %s mất %.1f giây" % (len(texts), "VieNeu" if preset else "★", name, time.time() - t0))
        return res, errs
