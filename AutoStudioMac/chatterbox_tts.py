# -*- coding: utf-8 -*-
"""Giong Chatterbox Turbo (Resemble AI, giay phep MIT) chay TREN MAY bang ONNX Runtime: khong can Python / PyTorch cai them, khong can tai khoan.

CHI doc TIENG ANH (mo hinh khong co tieng Viet). Lan dau dung se tai mo hinh tu Hugging Face (~730 MB, mot lan), luu o ~/AutoStudioData/chatterbox.
Doc bang giong goc di kem, hoac bat chuoc giong tu file mau (giong ★ da them trong app). Dung chung giao dien voi giong ★ (check / synth_many / close)
nen jobs.run_edit_tts dung duoc ngay."""
import os
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.request

import numpy as np

SR = 24000
PREFIX = "Chatterbox · "
DEFAULT = "default"
DEFAULT_NAME = "Giọng gốc"

MODEL = ("ResembleAI/chatterbox-turbo-ONNX", "d21799bd0354adb85e348b8a0442a8405110a2cf")        # khoa dung ban da thu
VOICE = ("onnx-community/chatterbox-ONNX", "3cab09af388d3f02bba43443fce88c1f4525ac43")          # chi lay default_voice.wav (MIT)
PARTS = ("speech_encoder", "embed_tokens", "language_model", "conditional_decoder")
DTYPE = "_q4"
HOST = "https://huggingface.co"

START, STOP, SILENCE = 6561, 6562, 4299
KV_HEADS, HEAD_DIM = 16, 64
PENALTY = 1.2
MAX_TOKENS = 1000                  # ~40 giay tieng cho mot doan
CHUNK = 250                        # ky tu moi doan
REF_MIN, REF_MAX = 6.0, 15.0       # giay mau giong


def files():
    """(kho, ban, duong dan trong kho) cua moi tep can tai."""
    out = [MODEL + ("tokenizer.json",)]
    for name in PARTS:
        for tail in (".onnx", ".onnx_data"):
            out.append(MODEL + ("onnx/%s%s%s" % (name, DTYPE, tail),))
    out.append(VOICE + ("default_voice.wav",))
    return out


def model_dir():
    import appinfo
    return os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR, "chatterbox")


def installed(folder=None):
    folder = folder or model_dir()
    return all(os.path.isfile(os.path.join(folder, *path.split("/"))) for _r, _v, path in files())


def url(repo, revision, path):
    return "%s/%s/resolve/%s/%s" % (HOST, repo, revision, path)


def _fetch(address, dest, cancel, note, opener=urllib.request.urlopen, tries=4):
    """Tai `address` vao `dest` (tai tiep duoc neu dut giua chung). note(da_tai, tong) theo byte."""
    part = dest + ".part"
    last = None
    for attempt in range(tries):
        if cancel():
            raise InterruptedError("Đã dừng")
        have = os.path.getsize(part) if os.path.isfile(part) else 0
        headers = {"User-Agent": "AutoStudio"}
        if have:
            headers["Range"] = "bytes=%d-" % have
        try:
            with opener(urllib.request.Request(address, headers=headers), timeout=60) as response:
                if have and getattr(response, "status", 200) != 206:
                    have = 0
                total = int(response.headers.get("Content-Length") or 0) + have
                with open(part, "ab" if have else "wb") as out:
                    while True:
                        if cancel():
                            raise InterruptedError("Đã dừng")
                        block = response.read(1 << 20)
                        if not block:
                            break
                        out.write(block)
                        have += len(block)
                        note(have, total)
            if total and have < total:
                raise OSError("tải thiếu %d byte" % (total - have))
            os.replace(part, dest)
            return
        except InterruptedError:
            raise
        except urllib.error.HTTPError as e:
            if e.code == 416:                              # tep tai do hong: tai lai tu dau
                os.remove(part)
            last = e
        except OSError as e:
            last = e
        time.sleep(min(8, 2 ** attempt))
    raise RuntimeError("Không tải được mô hình Chatterbox (%s). Kiểm tra mạng rồi bấm lại." % str(last)[:120])


def download(cancel=lambda: False, note=lambda pct, text: None, folder=None, opener=urllib.request.urlopen):
    folder = folder or model_dir()
    todo = files()
    for i, (repo, revision, path) in enumerate(todo):
        dest = os.path.join(folder, *path.split("/"))
        if os.path.isfile(dest):
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)

        def progress(have, total, i=i):
            share = have / total if total else 0.0
            note(int(100 * (i + share) / len(todo)), "Tải giọng Chatterbox (chỉ lần đầu): tệp %d/%d · %d/%d MB" % (i + 1, len(todo), have >> 20, total >> 20))

        _fetch(url(repo, revision, path), dest, cancel, progress, opener=opener)


_PUNCT = (("…", ", "), (":", ","), (";", ","), ("—", "-"), ("–", "-"), ("“", '"'), ("”", '"'), ("‘", "'"), ("’", "'"), (" ,", ","))


def clean_text(text):
    """Chuan hoa dau cau nhu ban goc cua Chatterbox: viet hoa dau cau, ket thuc bang dau."""
    s = " ".join(str(text or "").split())
    if not s:
        return ""
    for a, b in _PUNCT:
        s = s.replace(a, b)
    s = " ".join(s.split())
    s = s[0].upper() + s[1:]
    if not s.rstrip('"\'').endswith((".", "!", "?", "-", ",", "]")):
        s += "."
    return s


def is_vietnamese(text):
    """Chu co dau tieng Viet (mo hinh se doc sai hoan toan). Vai chu muon co dau trong cau tieng Anh (Cafe, deja vu) thi van cho doc."""
    s = unicodedata.normalize("NFD", str(text or "").lower())
    own = sum(1 for ch in s if ch in "\u0309\u0323\u031b\u0306") + s.count("đ")          # hoi, nang, moc (o, u), trang (a), đ
    marks = own + sum(1 for ch in s if ch in "\u0300\u0301\u0302\u0303")
    letters = sum(1 for ch in s if ch.isalpha())
    return marks >= 2 and marks > letters * (0.09 if own else 0.2)


def split_text(text, limit=CHUNK):
    """Chia thanh doan <= limit ky tu theo cau, roi theo dau phay, roi theo tu."""
    s = " ".join(str(text or "").split())
    pieces = []
    for sentence in re.split(r"(?<=[.!?…])\s+", s):
        while len(sentence) > limit:
            cut = max(sentence.rfind(", ", 0, limit), sentence.rfind("; ", 0, limit))
            if cut < limit // 3:
                cut = sentence.rfind(" ", 0, limit)
            if cut <= 0:
                cut = limit
            pieces.append(sentence[:cut + 1].strip())
            sentence = sentence[cut + 1:].strip()
        if sentence:
            pieces.append(sentence)
    out = []
    for piece in pieces:
        if out and len(out[-1]) + len(piece) + 1 <= limit:
            out[-1] += " " + piece
        else:
            out.append(piece)
    return out


def fit_reference(audio):
    """Mau giong float32 SR: lap lai cho du REF_MIN giay, cat o REF_MAX giay."""
    a = np.asarray(audio, np.float32).reshape(-1)
    if not len(a):
        raise ValueError("File mẫu giọng trống.")
    need = int(REF_MIN * SR)
    if len(a) < need:
        a = np.tile(a, need // len(a) + 1)[:need]
    return a[:int(REF_MAX * SR)]


def penalize(logits, seen, penalty=PENALTY):
    scores = logits[0, seen]
    logits[0, seen] = np.where(scores < 0, scores * penalty, scores / penalty)
    return logits


class Turbo:
    """4 mo hinh ONNX + bo tach tu. Nap ~vai giay, giu trong RAM cho toi khi close()."""

    def __init__(self, folder=None, session=None, tokenizer=None):
        folder = folder or model_dir()
        if session is None:
            import onnxruntime as ort

            def session(path):
                options = ort.SessionOptions()
                options.intra_op_num_threads = max(1, min(8, (os.cpu_count() or 4) - 1))
                options.log_severity_level = 3
                return ort.InferenceSession(path, sess_options=options, providers=["CPUExecutionProvider"])
        if tokenizer is None:
            from tokenizers import Tokenizer
            tokenizer = Tokenizer.from_file(os.path.join(folder, "tokenizer.json"))
        self.tokenizer = tokenizer
        self.encoder, self.embed, self.model, self.decoder = [session(os.path.join(folder, "onnx", name + DTYPE + ".onnx")) for name in PARTS]
        inputs = self.model.get_inputs()
        self.past = [i for i in inputs if i.name.startswith("past_key_values")]
        self.positions = any(i.name == "position_ids" for i in inputs)
        self.outputs = [o.name for o in self.model.get_outputs()]

    def voice(self, audio):
        """Dac trung giong tu mau (float32, SR)."""
        return self.encoder.run(None, {"audio_values": fit_reference(audio)[None, :]})

    def _empty(self, info):
        shape = list(info.shape)
        heads = shape[1] if len(shape) > 1 and isinstance(shape[1], int) else KV_HEADS
        dim = shape[3] if len(shape) > 3 and isinstance(shape[3], int) else HEAD_DIM
        return np.zeros((1, heads, 0, dim), np.float16 if info.type == "tensor(float16)" else np.float32)

    def tokens(self, text, voice, cancel=lambda: False, limit=MAX_TOKENS):
        """Sinh ma tieng cho mot doan chu (chon tham lam, phat lap)."""
        cond = voice[0]
        ids = np.array([self.tokenizer.encode(clean_text(text)).ids], np.int64)
        embeds = np.concatenate((cond, self.embed.run(None, {"input_ids": ids})[0]), axis=1)
        past = {i.name: self._empty(i) for i in self.past}
        length = embeds.shape[1]
        mask = np.ones((1, length), np.int64)
        position = np.arange(length, dtype=np.int64)[None, :]
        made = [START]
        for _step in range(limit):
            if cancel():
                raise InterruptedError("Đã dừng")
            feed = dict(inputs_embeds=embeds, attention_mask=mask, **past)
            if self.positions:
                feed["position_ids"] = position
            result = self.model.run(None, feed)
            logits = result[0][:, -1, :].astype(np.float32)
            token = int(np.argmax(penalize(logits, sorted(set(made)))[0]))
            if token == STOP:
                break
            made.append(token)
            byname = dict(zip(self.outputs[1:], result[1:]))
            for k, info in enumerate(self.past):
                twin = info.name.replace("past_key_values", "present", 1)
                past[info.name] = byname[twin] if twin in byname else result[1 + k]
            embeds = self.embed.run(None, {"input_ids": np.array([[token]], np.int64)})[0]
            mask = np.concatenate((mask, np.ones((1, 1), np.int64)), axis=1)
            position = position[:, -1:] + 1
        return made[1:]

    def speak(self, text, voice, cancel=lambda: False):
        """float32 mono SR."""
        made = self.tokens(text, voice, cancel)
        if not made:
            raise RuntimeError("mô hình không tạo được tiếng cho đoạn này")
        _cond, prompt, speaker, features = voice
        codes = np.concatenate((np.asarray(prompt, np.int64), np.array([made + [SILENCE] * 3], np.int64)), axis=1)
        wave = self.decoder.run(None, {"speech_tokens": codes, "speaker_embeddings": speaker, "speaker_features": features})[0]
        return np.asarray(wave, np.float32).reshape(-1)


def label(key, shown=""):
    return "%s%s (en-US) · %s" % (PREFIX, shown or (DEFAULT_NAME if key == DEFAULT else key), key)


def name_of(lab):
    s = str(lab or "")
    return s.rsplit(" · ", 1)[-1] if s.startswith(PREFIX) else ""


def catalog(clone_names=()):
    """Nhan cac giong Chatterbox cho luoi: giong goc + cac giong ★ da co file mau."""
    return [label(DEFAULT)] + [label(n) for n in clone_names]


_ENGINE = {}
_LOCK = threading.Lock()


class Reader:
    """Cho jobs.run_edit_tts / nghe thu dung nhu giong ★. note(pct, chu) bao tien trinh tai mo hinh."""
    tag = "Giọng Chatterbox"

    def __init__(self, sample_of=None, folder=None, engine=None):
        self.sample_of = sample_of                  # ten giong ★ -> duong dan file mau
        self.folder = folder
        self.engine = engine
        self.note = lambda pct, text: None

    def sample(self, name):
        if name in (DEFAULT, DEFAULT_NAME):
            return os.path.join(self.folder or model_dir(), "default_voice.wav")
        return self.sample_of(name) if self.sample_of else ""

    def check(self, names):
        for name in names:
            if name not in (DEFAULT, DEFAULT_NAME) and not os.path.isfile(self.sample(name) or ""):
                return "Không thấy file mẫu của giọng ★ %s. Chọn giọng khác hoặc thêm lại ở tab «Trình đọc văn bản»." % name
        return ""

    def _engine(self, cancel):
        if self.engine is not None:
            return self.engine
        folder = self.folder or model_dir()
        with _LOCK:
            if not installed(folder):
                download(cancel, self.note, folder)
            if _ENGINE.get("folder") != folder:
                self.note(100, "Đang nạp mô hình Chatterbox…")
                _ENGINE["engine"], _ENGINE["folder"] = Turbo(folder), folder
            return _ENGINE["engine"]

    def synth_many(self, texts, name, cancel, decode, progress=None, log=lambda s: None, af=None, trim=True, comma=0.0):
        """Nhu CloneVoices.synth_many: (res{k: PCM int16 SR}, errs{k: Exception}). decode(path, trim, af, cancel) -> PCM."""
        res, errs = {}, {}
        usable = [k for k, t in enumerate(texts) if not is_vietnamese(t)]
        for k in range(len(texts)):
            if k not in usable:
                errs[k] = RuntimeError("Chatterbox chỉ đọc tiếng Anh. Dịch dòng này sang tiếng Anh hoặc chọn giọng tiếng Việt.")
        if errs:
            return res, errs
        engine = self._engine(cancel)
        reference = decode(self.sample(name), False, None, cancel).astype(np.float32) / 32768.0
        voice = engine.voice(reference)
        started = time.time()
        for k, text in enumerate(texts):
            if progress:
                progress(k, len(texts))
            try:
                parts = []
                for piece in split_text(text):
                    wave = engine.speak(piece, voice, cancel)
                    if parts:
                        parts.append(np.zeros(int(SR * 0.12), np.float32))
                    parts.append(wave)
                if not parts:
                    raise RuntimeError("không có chữ để đọc")
                pcm = (np.clip(np.concatenate(parts), -1.0, 1.0) * 32767).astype("<i2")
                if trim or af:
                    pcm = _through_ffmpeg(pcm, decode, trim, af, cancel)
                res[k] = pcm
            except InterruptedError:
                raise
            except Exception as e:
                errs[k] = e
                break
        log("Chatterbox: %d dòng trong %.1f giây" % (len(res), time.time() - started))
        return res, errs

    def close(self):
        """Tha mo hinh khoi RAM."""
        with _LOCK:
            _ENGINE.clear()


def _through_ffmpeg(pcm, decode, trim, af, cancel):
    """Cat lang dau / cuoi va ap toc do / cao do bang cung bo loc voi cac giong khac (decode doc tu tep)."""
    import tempfile
    import wave
    fd, path = tempfile.mkstemp(suffix=".wav", prefix="chatterbox_")
    os.close(fd)
    try:
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        return decode(path, trim, af, cancel)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
