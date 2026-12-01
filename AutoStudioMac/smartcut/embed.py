# -*- coding: utf-8 -*-
"""So y giua cac cau: mo hinh da ngon ngu (fastembed, ONNX) hoac du phong theo tu khoa."""
import os, re, unicodedata, hashlib
import numpy as np

DATA = os.path.join(os.path.expanduser("~"), "SmartCutData")
MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def unaccent(s):
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def lib_ok():
    try:
        import fastembed  # noqa
        return True
    except Exception:
        return False


def model_ready():
    try:
        base = os.path.join(DATA, "models")
        if os.path.exists(os.path.join(base, ".ok_embed")):
            return True
        for d in os.listdir(base):
            if d.startswith("models--") and "multilingual-minilm" in d.lower():
                for r, _, fs in os.walk(os.path.join(base, d, "snapshots")):
                    if any(f.endswith(".onnx") for f in fs):
                        return True
    except Exception:
        pass
    return False


def _ortfix():
    try:
        import ortfix                                   # ORT co GPU (directml / gpu): fastembed khong tu truyen providers -> mac dinh CPU
        ortfix.install()
    except Exception:
        pass


def download():
    """Tai san mo hinh so y (~220MB) vao SmartCutData/models; nem loi neu that bai (tab 'Tai du lieu can thiet' dung ham nay)."""
    _ortfix()
    from fastembed import TextEmbedding
    base = os.path.join(DATA, "models")
    os.makedirs(base, exist_ok=True)
    TextEmbedding(MODEL, cache_dir=base)
    open(os.path.join(base, ".ok_embed"), "w").write("1")


class Embedder:
    def __init__(self, neural=True):
        self.model = None
        self.name = "từ khóa (dự phòng)"
        self.thr = 0.12
        if neural:
            try:
                _ortfix()
                from fastembed import TextEmbedding
                self.model = TextEmbedding(MODEL, cache_dir=os.path.join(DATA, "models"))
                try:
                    open(os.path.join(DATA, "models", ".ok_embed"), "w").write("1")
                except Exception:
                    pass
                self.name = "đa ngôn ngữ"
                self.thr = 0.42
            except Exception:
                self.model = None

    def encode(self, texts):
        if not texts:
            return np.zeros((0, 8), np.float32)
        if self.model is not None:
            v = np.array(list(self.model.embed(list(texts))), np.float32)
        else:
            v = np.zeros((len(texts), 4096), np.float32)
            for i, t in enumerate(texts):
                w = re.findall(r"\w+", unaccent(t))
                grams = w + [a + "_" + b for a, b in zip(w, w[1:])]
                for g in grams:
                    if len(g) >= 3 or "_" in g:
                        v[i, int(hashlib.md5(g.encode()).hexdigest()[:6], 16) % 4096] += 1.0
            v = np.sqrt(v)
        n = np.linalg.norm(v, axis=1, keepdims=True)
        return v / np.maximum(n, 1e-6)
