# -*- coding: utf-8 -*-
"""Giong Viet co san cua VieNeu-TTS (ma nguon mo, Apache 2.0, chay offline tren may) cho nut doc chu cua tab Edit.

Dung CHUNG moi truong VieNeu va tien trinh voi giong ★ clone (ninhdon.cloneproxy.CloneVoices), khong tai them gi ngoai model cua thu vien.
Danh sach lay tu lan nap model gan nhat (vieneu_presets.json cua tab «Trinh doc van ban»); chua nap lan nao thi dung danh sach ban 3.x ben duoi."""
import json
import os

PREFIX = "VieNeu · "
# (ten = ma giong, gioi tinh, vung, phong cach) - VieNeu 3.x (v3 Turbo)
PRESETS = (
    ("Hải Đăng", "Nam", "Bắc", "tự nhiên"), ("Trúc Ly", "Nữ", "Bắc", "tự nhiên"), ("Mai Anh", "Nữ", "Bắc", "tin tức"),
    ("Thiện Minh", "Nam", "Bắc", "kể chuyện"), ("Ngọc Huyền", "Nữ", "Bắc", "tự nhiên"), ("Thùy Dung", "Nữ", "Nam", "tin tức"),
    ("Thiền Tâm Đức", "Nam", "Bắc", "kể chuyện"), ("Quang Sơn", "Nam", "Trung", "tự nhiên"), ("Ngọc Trân", "Nữ", "Trung", "tự nhiên"),
    ("Adam bựa", "Nam", "Bắc", "tự nhiên"), ("Minh Đức", "Nam", "Bắc", "tin tức"), ("Phạm Tuyên", "Nam", "Bắc", "tự nhiên"),
    ("Thái Sơn", "Nam", "Nam", "kể chuyện"), ("Xuân Vĩnh", "Nam", "Bắc", "tự nhiên"), ("Thanh Bình", "Nam", "Bắc", "kể chuyện"),
    ("Ngọc Linh", "Nữ", "Bắc", "kể chuyện"), ("Đoan Trang", "Nữ", "Bắc", "tự nhiên"), ("Thục Đoan", "Nữ", "Nam", "kể chuyện"),
    ("Minh Triết", "Nam", "Nam", "tin tức"), ("Mỹ Duyên", "Nữ", "Nam", "đọc truyện"), ("Quỳnh Anh", "Nữ", "Bắc", "đọc truyện"),
    ("Đức Trí", "Nam", "Nam", "đọc truyện"), ("Kim Thanh", "Nữ", "Nam", "đọc truyện"), ("Adam", "Nam", "Nam", "tự nhiên"),
    ("Quốc Tuấn", "Nam", "Bắc", "tự nhiên"),
)


def label(name):
    """Nhan giong trong luoi: «VieNeu · Ten (vi-VN) · ma» (cung kieu voi CapCut / Microsoft)."""
    return "%s%s (vi-VN) · %s" % (PREFIX, name, name)


def name_of(lab):
    """Ma giong tu nhan; '' neu khong phai giong VieNeu."""
    s = str(lab or "")
    return s.rsplit(" · ", 1)[-1] if s.startswith(PREFIX) else ""


def gender(name):
    return next((g for n, g, _r, _s in PRESETS if n == name), "")


def cached_ids(data_dir):
    """Ma giong cua lan nap model gan nhat tren may nay; [] neu chua co / tep hong."""
    try:
        with open(os.path.join(data_dir, "vieneu_presets.json"), "r", encoding="utf-8") as fh:
            rows = json.load(fh)
        return [str(r[1]) for r in rows if isinstance(r, list) and len(r) >= 2 and r[1]]
    except Exception:
        return []


def catalog(data_dir=""):
    """Nhan cac giong VieNeu cho luoi: theo bo dang cai trong may (neu da biet), khong thi theo ban 3.x."""
    ids = cached_ids(data_dir) if data_dir else []
    if ids:
        order = {n: i for i, (n, _g, _r, _s) in enumerate(PRESETS)}
        ids = sorted(ids, key=lambda n: order.get(n, len(order)))
    else:
        ids = [p[0] for p in PRESETS]
    return [label(n) for n in ids]


def voice_ids(data_dir=""):
    """Ma giong VieNeu dang co (theo bo dang cai, chua biet thi theo ban 3.x)."""
    return [name_of(lab) for lab in catalog(data_dir)]


class DubReader:
    """Bo doc cho tab Long tieng: nhan ca giong ★ (ten) va giong co san («VieNeu · ten»), dung chung mot CloneVoices."""
    tag = "Giọng"

    def __init__(self, voices):
        self.voices = voices

    @property
    def where(self):
        return getattr(self.voices, "where", "")

    def check(self, names):
        stars = [n for n in names if not n.startswith(PREFIX)]
        return self.voices.check(stars) if stars else self.voices.check_env("Giọng VieNeu")

    def synth_many(self, texts, name, *args, **kwargs):
        if name.startswith(PREFIX):
            return self.voices.synth_many(texts, name[len(PREFIX):], *args, preset=True, **kwargs)
        return self.voices.synth_many(texts, name, *args, **kwargs)

    def close(self):
        self.voices.close()


class PresetReader:
    """Cho jobs.run_edit_tts doc giong co san nhu doc giong ★: cung bo CloneVoices, khong can file mau."""
    tag = "Giọng VieNeu"

    def __init__(self, voices):
        self.voices = voices

    def check(self, names):
        return self.voices.check_env(self.tag)

    def synth_many(self, texts, name, *args, **kwargs):
        return self.voices.synth_many(texts, name, *args, preset=True, **kwargs)

    def close(self):
        self.voices.close()
