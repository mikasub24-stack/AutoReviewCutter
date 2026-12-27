# -*- coding: utf-8 -*-
"""Nhom / tim / yeu thich cho cac luoi kieu CapCut (bo loc, hieu ung video, chuyen canh, giong doc).
Yeu thich luu o ~/<DATA_DIR>/edit_favorites.json: {"flt": [...], "vfx": [...], "tr": [...], "voice": [...]}."""
import json, os, unicodedata
from pathlib import Path

import appinfo

FAV = "★ Yêu thích"
ALL = "Tất cả"

GROUPS = {
    "flt": (
        ("Thịnh hành", ("Điện ảnh", "Tươi", "Hollywood", "Phim Hàn", "Trong trẻo", "Rực rỡ", "Ấm", "Lạnh", "Matte", "Polaroid", "Hoài niệm", "Cyberpunk")),
        ("Đời sống", ("Tự nhiên", "Mềm mại", "Thanh xuân", "Ấm áp nhẹ", "Sáng sớm", "Ngọt ngào", "Kem sữa", "Nhẹ nhàng", "Trong veo", "Tươi", "Pastel", "Hồng phấn", "Xanh rêu")),
        ("Ẩm thực", ("Ngon mắt", "Bánh ngọt", "Cà phê", "Trái cây", "Đồ nướng", "Tươi mát", "Xanh cam")),
        ("Điện ảnh", ("Điện ảnh", "Hollywood", "Phim Hàn", "Phim Nhật", "Phim Âu", "Hành động", "Kinh dị", "Viễn tưởng", "Bí ẩn", "Lãng mạn", "Viễn Tây", "Bom tấn", "Tài liệu", "Ma trận", "Kịch tính", "Tương phản cao", "Noir")),
        ("Phim cũ", ("Cổ điển", "Phim cũ", "Polaroid", "Kodak", "Fuji", "Lomo", "Thập niên 70", "Thập niên 80", "Thập niên 90", "Phai màu", "Ố vàng", "Vintage xanh", "Nâu đỏ", "Hoài niệm", "Giấy cũ", "Bạc màu")),
        ("Đêm", ("Đêm xanh", "Đèn đường", "Neon", "Neon tím", "Cyberpunk", "Đêm ấm", "Đêm lạnh", "Phố đêm", "Xanh đen")),
        ("Phong cảnh", ("Nắng vàng", "Hoàng hôn", "Mát lạnh", "Trời xanh", "Rừng xanh", "Biển", "Núi", "Hoàng hôn tím", "Bình minh", "Sương mù", "Sa mạc", "Tuyết", "Hồ thu", "Mùa thu", "Mùa xuân", "Mùa hè", "Mùa đông")),
        ("Màu sắc", ("Kẹo ngọt", "Mộng mơ", "Cổ tích", "Sắc hồng", "Sắc tím", "Xanh ngọc", "Sắc cam", "Vàng chanh", "Lệch sắc", "Lệch sắc ngược", "Pop art", "Hoạt hình")),
        ("Đen trắng", ("Đen trắng", "Đen trắng cứng", "Đen trắng mềm", "Đen trắng tối", "Đen trắng sáng", "Than chì", "Bạc", "Noir", "Nâu đen")),
    ),
    "vfx": (
        ("Thịnh hành", ("Rung", "Nhịp phóng", "Băng VHS", "Tách màu RGB", "Lóe sáng", "Tuyết rơi", "Zoom chậm", "Viền điện ảnh", "Nhiễu sóng")),
        ("Cơ bản", ("Zoom chậm", "Zoom giật nhịp", "Lắc lư", "Viền điện ảnh", "Mờ chuyển động ngang", "Mờ chuyển động dọc", "Âm bản", "Phơi sáng ngược")),
        ("Nhịp điệu", ("Rung", "Động đất", "Nhịp phóng", "Nhịp tim", "Nhấp nháy trắng", "Nhấp nháy đen", "Đen trắng nháy", "Zoom giật nhịp", "Đổi màu liên tục")),
        ("Cổ điển", ("Băng VHS", "Phim cũ nhấp nháy", "Nhiễu sóng", "Tách màu RGB")),
        ("Ánh sáng", ("Lóe sáng", "Ánh sáng rò rỉ", "Sao lấp lánh", "Đốm sáng bay")),
        ("Thời tiết & hạt", ("Tuyết rơi", "Mưa", "Đốm sáng bay", "Tim bay", "Pháo giấy", "Sao lấp lánh")),
        ("Chia khung", ("Gương trái", "Gương phải", "Gương trên", "Gương dưới", "Chia đôi ngang", "Chia đôi dọc", "Chia 4 ô", "Chia 9 ô")),
        ("Nghệ thuật", ("Nổi khối", "Viền nét", "Phác thảo bút chì", "Truyện tranh", "Hai tông xanh tím", "Hai tông cam xanh", "Hai tông hồng", "Hai tông vàng", "Hai tông đỏ", "Hai tông xanh lá", "Ảnh nhiệt", "Nhìn đêm")),
    ),
    "tr": (
        ("Thịnh hành", ("Chớp trắng", "Hiện dần từ đen", "Phóng to vào", "Trượt từ trái", "Xoay vào", "Giật nhiễu vào")),
        ("Cơ bản", ("Chớp trắng", "Chớp đen", "Hiện dần từ đen", "Hiện dần từ trắng", "Mờ vào", "Đen trắng vào", "Âm bản vào")),
        ("Chuyển động", ("Phóng to vào", "Thu nhỏ vào", "Trượt từ trái", "Trượt từ phải", "Trượt từ trên", "Trượt từ dưới", "Xoay vào", "Xoay ngược vào")),
        ("Quét", ("Quét từ trái", "Quét từ phải", "Quét từ trên", "Quét từ dưới", "Mờ ngang vào")),
        ("Hiệu ứng", ("Rung vào", "Giật nhiễu vào", "Nháy sáng vào")),
    ),
}


def fold(s):
    """Chu thuong, bo dau tieng Viet (tim «hoang hon» ra «Hoàng hôn»)."""
    s = unicodedata.normalize("NFD", str(s).lower().replace("đ", "d"))
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


def categories(kind):
    return (FAV, ALL) + tuple(g for g, _ in GROUPS.get(kind, ()))


def names(kind, all_names, group=ALL, query="", favs=()):
    """Ten hien o luoi theo nhom + chu tim (bo dau). «Không» (o ⊘ Bỏ) luon dung dau."""
    pool = [n for n in all_names if n != "Không"]
    if group == FAV:
        pool = [n for n in pool if n in set(favs)]
    elif group not in (ALL, "", None):
        want = dict(GROUPS.get(kind, ())).get(group, ())
        pool = [n for n in want if n in set(all_names)]
    q = fold(query).strip()
    if q:
        pool = [n for n in pool if q in fold(n)]
    return (["Không"] if "Không" in all_names else []) + pool


def fav_file():
    return Path(os.path.expanduser("~")) / appinfo.DATA_DIR / "edit_favorites.json"


def load_favs(path=None):
    try:
        d = json.loads(Path(path or fav_file()).read_text(encoding="utf-8"))
        return {k: [str(x) for x in v] for k, v in d.items() if isinstance(v, list)}
    except Exception:
        return {}


def toggle_fav(kind, name, path=None):
    d = load_favs(path)
    cur = d.setdefault(kind, [])
    if name in cur:
        cur.remove(name)
    else:
        cur.append(name)
    f = Path(path or fav_file())
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, f)
    except OSError:
        pass
    return name in cur


VOICE_CATS = ("Tất cả", FAV, "Tiếng Việt", "VieNeu", "Chatterbox", "CapCut", "Microsoft", "★ Clone", "Tiếng Anh", "Tiếng Trung", "Nhật · Hàn", "Ngôn ngữ khác")
_LANG_CAT = {"vi": "Tiếng Việt", "en": "Tiếng Anh", "zh": "Tiếng Trung", "yue": "Tiếng Trung", "ja": "Nhật · Hàn", "ko": "Nhật · Hàn"}


def voice_info(label):
    """«CapCut · Ten (en-US) · ma» / «Microsoft · Ten · vi-VN-HoaiMyNeural» / «★ ten clone» -> (nguon, ten ngan, ma ngon ngu)."""
    s = str(label)
    if s.startswith("★ "):
        return "★ Clone", s[2:], ""
    parts = s.split(" · ")
    src = parts[0] if len(parts) > 1 else ""
    name = parts[1] if len(parts) > 1 else s
    lang = ""
    import re
    m = re.search(r"\(([a-z]{2,3}(?:-[A-Za-z]{2,4})?)\)", name)
    if m:
        lang = m.group(1); name = name[:m.start()].strip()
    elif len(parts) > 2:
        m = re.match(r"([a-z]{2,3}-[A-Z]{2})", parts[-1])
        if m:
            lang = m.group(1)
    return src, name, lang


def voice_cat(label):
    src, _, lang = voice_info(label)
    if src == "★ Clone":
        return "★ Clone"
    return _LANG_CAT.get(lang.split("-")[0].lower(), "Ngôn ngữ khác") if lang else "Ngôn ngữ khác"


def voices(labels, cat="Tất cả", query="", favs=(), keep_first=()):
    """Loc danh sach giong cho luoi: theo nhom (ngon ngu / nguon / ★), chu tim (bo dau, tim ca ten, ma ngon ngu, ma giong)."""
    out = []
    q = fold(query).strip()
    fs = set(favs)
    for v in labels:
        if v in keep_first:
            continue
        src, name, lang = voice_info(v)
        if cat == FAV and v not in fs:
            continue
        if cat in ("VieNeu", "Chatterbox", "CapCut", "Microsoft") and src != cat:
            continue
        if cat not in ("Tất cả", FAV, "Chatterbox", "CapCut", "Microsoft") and voice_cat(v) != cat:
            continue
        if q and q not in fold(v):
            continue
        out.append(v)
    return [k for k in keep_first if not q and cat == "Tất cả"] + out


# ---- Kieu chu cua toi (Lưu làm cài đặt sẵn) + mau van ban ----
PRESET_KEYS = ("look", "font", "font_file", "txs", "outline_1080", "bg_round", "anim_in", "anim_loop", "anim_out", "anim_dur_in", "anim_dur_out")


def load_presets(path=None):
    try:
        d = json.loads(Path(path or fav_file()).read_text(encoding="utf-8"))
        return [p for p in d.get("text_presets", []) if isinstance(p, dict) and p.get("name")]
    except Exception:
        return []


def save_presets(items, path=None):
    f = Path(path or fav_file())
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    d["text_presets"] = list(items)[-60:]
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, f)
    except OSError:
        pass


def preset_from(layer, name):
    p = {k: layer[k] for k in PRESET_KEYS if k in layer}
    p["name"] = str(name)[:40]
    return p


def apply_preset(layer, preset):
    for k in PRESET_KEYS:
        layer.pop(k, None) if k not in ("look", "font", "font_file") else None
        if k in preset:
            layer[k] = json.loads(json.dumps(preset[k]))
    return layer


TEXT_TEMPLATES = (                     # mau van ban (kieu CapCut «Mẫu văn bản»): chu + kieu + hoat anh tu viet
    dict(name="Tiêu đề lớn", text="TIÊU ĐỀ", size=.12, font="Be Vietnam Pro", look="Trắng · viền đen + bóng", anim_in="Phóng to", txs=dict(glow="#7aa8ff", glw=10)),
    dict(name="Neon xanh", text="NEON", size=.1, font="Be Vietnam Pro", look="Chữ thường", txs=dict(fill="#e8fbff", glow="#2ad4ff", glw=16), anim_loop="Nhấp nháy"),
    dict(name="Neon hồng", text="Hot sale", size=.1, font="Be Vietnam Pro", look="Chữ thường", txs=dict(fill="#fff0fa", glow="#ff3ea5", glw=16)),
    dict(name="Khung thoại", text="Xin chào!", size=.07, font="Be Vietnam Pro", look="Đen · nền trắng", txs=dict(bub="speech", bg="#ffffff", fill="#111111"), bg_round=40, anim_in="Bật nảy"),
    dict(name="Nhãn vàng", text="MỚI", size=.07, font="Be Vietnam Pro", look="Đen · nền vàng", txs=dict(bub="pill"), bg_round=100, anim_in="Bật nảy"),
    dict(name="Ghi chú", text="Ghi chú", size=.06, font="Be Vietnam Pro", look="Chữ thường", txs=dict(bub="note", bg="#fff4a8", fill="#3a2a00", rot=-4), bg_round=6),
    dict(name="Phụ đề điện ảnh", text="Phụ đề điện ảnh", size=.05, font="Be Vietnam Pro", look="Trắng · bóng đổ", txs=dict(shadow=True, shc="#000000", shd=4)),
    dict(name="Lửa", text="CHÁY", size=.11, font="Be Vietnam Pro", look="Vàng · viền đen", txs=dict(glow="#ff5a1f", glw=14), anim_loop="Rung"),
    dict(name="Kẹo ngọt", text="Ngọt ngào", size=.09, font="Be Vietnam Pro", look="Hồng · viền đen", txs=dict(stroke="#ffffff", glow="#ff9ad5", glw=8)),
    dict(name="Chữ nghiêng", text="Cực chất", size=.09, font="Be Vietnam Pro", look="Trắng · viền đen", txs=dict(rot=-8, shadow=True, shc="#5b2bd8", shd=8)),
    dict(name="Bảng đen", text="Bài học", size=.07, font="Be Vietnam Pro", look="Chữ thường", txs=dict(bub="square", bg="#1f2a24", fill="#f0f6e8"), bg_round=0),
    dict(name="Chạy chữ", text="Tin nóng · cập nhật liên tục", size=.06, font="Be Vietnam Pro", look="Trắng · nền đỏ", anim_loop="Chạy ngang sang trái"),
)
