# -*- coding: utf-8 -*-
"""Mau dung san (kieu CapCut «Mẫu»): mot mau = phong cach (mau, chuyen canh, thu phong, hieu ung, chu mo dau / ket thuc, kieu phu de).
Ap mau KHONG dung toi video / tieng cua ban: chi doi cach trinh bay. Cac mau san do AutoStudio tu thiet ke. DU LIEU THUAN (khong tkinter).

Nguoi dung luu duoc ban dung dang mo thanh mau cua minh (~/AutoStudioData/edit_templates.json)."""
import copy
import json
import os
from collections import Counter
from pathlib import Path

import edit_adjust
import edit_render as R
import edit_vfx

CLIP_COLOR = ("flt", "flta", "br", "ct", "sa", "wm", "hu", "hsl", "curve")
CLIP_VFX = ("vfx", "vfxa", "vfxs")
TEXT_STYLE = ("font", "font_file", "look", "size", "bg_round", "anim_in", "anim_loop", "anim_out")
SUB_STYLE = ("font", "font_file", "look", "size", "bg_round")
ZOOM = 0.08
LIFT = 0.09          # nang phu de len khi mau co vien dien anh


def _text(text, at, seconds, look, font, size, y, anim_in="Mờ dần", anim_out="Mờ dần", anim_loop="Không", offset=0.0, x=0.5):
    return dict(text=text, at=at, offset=offset, seconds=seconds, look=look, font=font, font_file="@" + font, size=size, x=x, y=y,
                anim_in=anim_in, anim_out=anim_out, anim_loop=anim_loop)


def _sub(look, font, size):
    return dict(look=look, font=font, font_file="@" + font, size=size)


def _make(key, name, about, size=None, color=None, tr=None, trd=0.4, zoom=False, vfx=None, vfxa=60, blur=False, texts=(), sub=None):
    t = dict(key=key, name=name, about=about, size=size, clip=dict(color or {}), zoom=zoom, blur=blur, texts=list(texts), sub=sub)
    t["tr"] = dict(tr=edit_vfx.TRANS_ID[tr], trd=trd) if tr else {}
    t["vfx"] = dict(vfx=edit_vfx.ID_OF[vfx], vfxa=vfxa) if vfx else {}
    return t


BUILTIN = (
    _make("tips", "Mẹo hay (dọc)", "Màu rực, phóng nhẹ, tiêu đề vàng to, phụ đề rõ", size="1080 × 1920", blur=True,
          color={"flt": "Rực rỡ", "flta": 60}, tr="Phóng to vào", trd=0.35, zoom=True,
          texts=[_text("MẸO HAY MỖI NGÀY", "start", 3.0, "Vàng · viền đen + bóng", "Baloo 2 ExtraBold", 0.052, 0.14, anim_in="Bật nảy"),
                 _text("Theo dõi để xem mẹo tiếp theo", "end", 2.5, "Trắng · nền tím", "Be Vietnam Pro", 0.032, 0.20, anim_in="Trượt từ dưới")],
          sub=_sub("Vàng · viền đen + bóng", "Montserrat ExtraBold", 0.04)),
    _make("review", "Review sản phẩm (dọc)", "Màu trong, chuyển trượt, tên sản phẩm trên đầu", size="1080 × 1920", blur=True,
          color={"flt": "Trong trẻo", "flta": 80, "ct": 8}, tr="Trượt từ phải", trd=0.35,
          texts=[_text("REVIEW THẬT", "start", 3.0, "Trắng · nền đỏ", "Anton", 0.056, 0.13, anim_in="Trượt từ trái"),
                 _text("Bạn thấy sao? Bình luận nhé", "end", 2.5, "Đen · nền trắng", "Be Vietnam Pro", 0.032, 0.20, anim_in="Phóng to")],
          sub=_sub("Trắng · viền đen + bóng", "Be Vietnam Pro", 0.038)),
    _make("travel", "Vlog du lịch", "Màu trời trong, hiện dần, chữ viết tay", color={"flt": "Trời xanh", "flta": 70, "sa": 10},
          tr="Hiện dần từ trắng", trd=0.6, zoom=True,
          texts=[_text("Hành trình của tôi", "start", 3.5, "Trắng · bóng đổ", "Pacifico", 0.09, 0.45, anim_in="Phóng to"),
                 _text("Hẹn gặp lại!", "end", 2.5, "Trắng · bóng đổ", "Pacifico", 0.07, 0.45)],
          sub=_sub("Trắng · bóng đổ", "Lexend", 0.044)),
    _make("news", "Bản tin nhanh", "Màu rõ nét, quét ngang, dải tên đỏ phía dưới", color={"flt": "Tương phản cao", "flta": 45},
          tr="Quét từ trái", trd=0.35,
          texts=[_text("TIN NHANH", "start", 4.0, "Trắng · nền đỏ", "Oswald Bold", 0.07, 0.12, anim_in="Trượt từ trái"),
                 _text("Theo dõi kênh để cập nhật", "end", 2.5, "Vàng nổi", "Be Vietnam Pro", 0.045, 0.14)],
          sub=_sub("Trắng · nền đỏ", "Be Vietnam Pro", 0.044)),
    _make("retro", "Kể chuyện hoài niệm", "Màu phim cũ, viền điện ảnh, chữ có chân", color={"flt": "Hoài niệm", "flta": 85},
          tr="Hiện dần từ đen", trd=0.8, vfx="Viền điện ảnh", vfxa=45,
          texts=[_text("Ngày ấy...", "start", 4.0, "Trắng · bóng đổ", "Lora", 0.085, 0.46, anim_in="Mờ dần")],
          sub=_sub("Vàng · bóng đổ", "Lora", 0.044)),
    _make("food", "Ẩm thực ngon mắt", "Màu ấm, món ăn nổi bật, chữ tròn", color={"flt": "Ngon mắt", "flta": 75, "sa": 8},
          tr="Thu nhỏ vào", trd=0.35, zoom=True,
          texts=[_text("Vào bếp thôi!", "start", 3.0, "Cam · viền trắng + bóng", "Lobster", 0.1, 0.16, anim_in="Bật nảy"),
                 _text("Chúc ngon miệng", "end", 2.5, "Cam · viền trắng + bóng", "Lobster", 0.085, 0.18)],
          sub=_sub("Vàng · viền đen + bóng", "Be Vietnam Pro", 0.044)),
    _make("sport", "Thể thao sôi động", "Tương phản mạnh, rung theo cảnh, chữ to", color={"flt": "Hành động", "flta": 80, "ct": 10},
          tr="Rung vào", trd=0.3, zoom=True,
          texts=[_text("BỨT PHÁ", "start", 2.5, "Vàng · viền đen", "Anton", 0.13, 0.46, anim_in="Phóng to", anim_loop="Nhịp đập")],
          sub=_sub("Vàng · viền đen", "Anton", 0.05)),
    _make("memory", "Kỷ niệm gia đình", "Màu ấm mềm, đốm sáng bay", color={"flt": "Ấm áp nhẹ", "flta": 80},
          tr="Mờ vào", trd=0.7, zoom=True, vfx="Đốm sáng bay", vfxa=45,
          texts=[_text("Khoảnh khắc đáng nhớ", "start", 3.5, "Trắng · viền hồng", "Charm Bold", 0.08, 0.18, anim_in="Mờ dần"),
                 _text("Mãi bên nhau", "end", 3.0, "Trắng · viền hồng", "Charm Bold", 0.08, 0.5)],
          sub=_sub("Trắng · bóng đổ", "Be Vietnam Pro", 0.044)),
    _make("festive", "Lễ hội", "Màu tươi, pháo giấy, chữ vàng đỏ", color={"flt": "Tươi", "flta": 80, "sa": 12},
          tr="Nháy sáng vào", trd=0.35, vfx="Pháo giấy", vfxa=55,
          texts=[_text("CHÚC MỪNG!", "start", 3.0, "Vàng · viền đỏ", "Paytone One", 0.11, 0.18, anim_in="Rơi từ trên")],
          sub=_sub("Vàng · viền đỏ", "Be Vietnam Pro", 0.046)),
    _make("tech", "Công nghệ", "Tông xanh neon, chuyển nhiễu, chữ góc cạnh", color={"flt": "Cyberpunk", "flta": 55},
          tr="Giật nhiễu vào", trd=0.3,
          texts=[_text("CÔNG NGHỆ MỚI", "start", 3.0, "Trắng · viền xanh", "Chakra Petch Bold", 0.075, 0.16, anim_in="Trượt từ trái")],
          sub=_sub("Trắng · viền xanh", "Chakra Petch Bold", 0.044)),
    _make("soft", "Nhẹ nhàng", "Màu kem sữa, chuyển mờ, chữ mảnh", color={"flt": "Kem sữa", "flta": 70},
          tr="Mờ vào", trd=0.8,
          texts=[_text("Một ngày bình yên", "start", 3.5, "Trắng · bóng đổ", "Patrick Hand", 0.075, 0.82)],
          sub=_sub("Chữ thường", "Lexend", 0.04)),
    _make("cinema", "Điện ảnh", "Tông xanh cam, viền đen rộng, tiêu đề lớn", color={"flt": "Xanh cam", "flta": 65, "ct": 6},
          tr="Hiện dần từ đen", trd=0.7, vfx="Viền điện ảnh", vfxa=60,
          texts=[_text("PHẦN MỘT", "start", 3.0, "Trắng · bóng đổ", "Montserrat ExtraBold", 0.085, 0.5),
                 _text("HẾT", "end", 2.0, "Trắng · bóng đổ", "Montserrat ExtraBold", 0.085, 0.5)],
          sub=_sub("Trắng · bóng đổ", "Be Vietnam Pro", 0.04)),
)


def total_seconds(p):
    return sum(R.amount(c) for c in p.get("clips", []))


def apply(p, tpl):
    """Ban dung moi mang phong cach cua mau (khong sua `p`). Chu cua mau lan truoc duoc thay bang chu cua mau nay."""
    q = copy.deepcopy(p)
    q["layers"] = [l for l in q.get("layers", []) if not l.get("tpl")]
    if tpl.get("size") in R.SIZES:
        q["size"] = tpl["size"]
    index = 0
    for c in q.get("clips", []):
        if c.get("gap"):
            continue
        for key in CLIP_COLOR + CLIP_VFX + ("tr", "trd"):
            c.pop(key, None)
        c.update(copy.deepcopy(tpl.get("clip") or {}))
        c.update(tpl.get("vfx") or {})
        if index and tpl.get("tr"):
            c.update(tpl["tr"])
        if c.pop("tplzoom", None):
            c.pop("push", None)
        if tpl.get("zoom") and not c.get("push"):
            c["push"] = ZOOM if index % 2 == 0 else -ZOOM
            c["tplzoom"] = True
        if c.pop("tplbg", None):
            c.pop("bg", None)
        if tpl.get("blur") and not c.get("bg") and not R.has_xform(c):
            c["bg"] = "blur"
            c["tplbg"] = True
        index += 1
    total = total_seconds(q)
    for spec in tpl.get("texts") or ():
        if total <= 0:
            break
        seconds = min(float(spec.get("seconds", 3.0)), total)
        offset = max(0.0, min(float(spec.get("offset", 0.0)), total - seconds))
        start = offset if spec.get("at") != "end" else max(0.0, total - seconds - offset)
        layer = {k: spec[k] for k in TEXT_STYLE if k in spec}
        layer.update(kind="text", text=spec["text"], x=spec.get("x", 0.5), y=spec.get("y", 0.5), start=round(start, 3),
                     end=round(start + seconds, 3), tpl=True)
        q["layers"].append(layer)
    bars = (tpl.get("vfx") or {}).get("vfx") == edit_vfx.ID_OF["Viền điện ảnh"]
    for l in q["layers"]:
        if not R.is_sub_line(l):
            continue
        if "tpl_y" in l:                       # mau truoc da doi phu de len khoi vien den: tra ve cho cu
            l["y"] = l.pop("tpl_y")
        if tpl.get("sub"):
            l.update({k: v for k, v in tpl["sub"].items() if k in SUB_STYLE})
            if l.get("tl"):
                l["size"] = round(l.get("size", 0.048) * 0.85, 4)
        if bars:                               # phu de khong de len vien den duoi
            y = l.get("y", 0.9)
            moved = y - LIFT
            if y > 0.8:
                l["tpl_y"] = y
                l["y"] = round(moved, 4)
    return q


def from_project(p, name):
    """Mau lay phong cach cua ban dung `p`."""
    clips = [c for c in p.get("clips", []) if not c.get("gap")]
    if not clips:
        raise ValueError("Thêm video vào bản dựng rồi mới lưu mẫu được.")
    first = clips[0]
    trans = Counter((c.get("tr"), c.get("trd")) for c in clips if edit_vfx.trans_of(c)).most_common(1)
    total = total_seconds(p)
    texts, sub = [], None
    for l in p.get("layers", []):
        if l.get("kind") != "text":
            continue
        if R.is_sub_line(l):
            if sub is None and not l.get("tl"):
                sub = {k: l[k] for k in SUB_STYLE if k in l}
            continue
        start, end = float(l.get("start", 0)), float(l.get("end", 0))
        at = "start" if start < total / 2 else "end"
        spec = {k: l[k] for k in TEXT_STYLE if k in l}
        spec.update(text=l.get("text", ""), x=l.get("x", 0.5), y=l.get("y", 0.5), at=at, seconds=round(max(0.5, end - start), 3),
                    offset=round(max(0.0, start if at == "start" else total - end), 3))
        texts.append(spec)
    return dict(key="", name=str(name).strip()[:40] or "Mẫu của tôi", about="Mẫu bạn tự lưu", size=p.get("size"),
                clip={k: copy.deepcopy(first[k]) for k in CLIP_COLOR if k in first},
                vfx={k: first[k] for k in CLIP_VFX if k in first},
                tr={k: v for k, v in zip(("tr", "trd"), trans[0][0]) if v is not None} if trans else {},
                zoom=any(c.get("push") for c in clips), blur=any(c.get("bg") == "blur" for c in clips), texts=texts[:8], sub=sub)


def user_file():
    import appinfo
    return Path(os.path.expanduser("~")) / appinfo.DATA_DIR / "edit_templates.json"


def load_user(path=None):
    try:
        data = json.loads(Path(path or user_file()).read_text(encoding="utf-8"))
        return [t for t in data if isinstance(t, dict) and t.get("name")]
    except (OSError, ValueError, TypeError):
        return []


def save_user(templates, path=None):
    f = Path(path or user_file())
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(templates, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, f)


def thumbnail(tpl, scene, width=104, height=130):
    """Anh dai dien: anh mau qua mau cua mau, khung dung ti le, co chu tieu de."""
    from PIL import Image, ImageDraw, ImageFont
    size = R.SIZES.get(tpl.get("size") or "", (1920, 1080))
    ratio = size[0] / size[1]
    w, h = (width, round(width / ratio)) if ratio >= width / height else (round(height * ratio), height)
    im = scene.convert("RGB")
    scale = max(w / im.width, h / im.height)
    im = im.resize((max(w, round(im.width * scale)), max(h, round(im.height * scale))), Image.LANCZOS)
    im = im.crop(((im.width - w) // 2, (im.height - h) // 2, (im.width - w) // 2 + w, (im.height - h) // 2 + h))
    try:
        im = edit_adjust.preview(im, dict(tpl.get("clip") or {}))
    except Exception:
        pass
    if (tpl.get("vfx") or {}).get("vfx") == edit_vfx.ID_OF.get("Viền điện ảnh"):
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, w, h // 10), fill="black")
        d.rectangle((0, h - h // 10, w, h), fill="black")
    texts = tpl.get("texts") or ()
    if texts:
        spec = texts[0]
        fill, stroke, bg, _shadow = R.palette_of(spec)
        d = ImageDraw.Draw(im)
        px = max(9, round(spec.get("size", 0.06) * h * 1.6))
        while True:
            try:
                face = ImageFont.truetype(str(R.resolve_font(spec.get("font_file", "@Be Vietnam Pro"))), px)
            except (OSError, ValueError):
                face = ImageFont.load_default(size=px)
            words, lines, line = str(spec["text"]).split(), [], ""
            for word in words:
                trial = (line + " " + word).strip()
                if face.getlength(trial) <= w - 8 or not line:
                    line = trial
                else:
                    lines.append(line)
                    line = word
            lines.append(line)
            if px <= 9 or (len(lines) <= 3 and all(face.getlength(x) <= w - 6 for x in lines)):
                break
            px -= 1
        lh = round(px * 1.25)
        y = max(2, min(h - lh * len(lines) - 2, round(spec.get("y", 0.5) * h - lh * len(lines) / 2)))
        for text in lines:
            tw = face.getlength(text)
            x = (w - tw) / 2
            if bg:
                d.rounded_rectangle((x - 3, y - 1, x + tw + 3, y + lh), radius=3, fill=bg)
            d.text((x, y), text, font=face, fill=fill, stroke_width=1 if stroke else 0, stroke_fill=stroke or None)
            y += lh
    return im
