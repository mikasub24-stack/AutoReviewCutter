"""Sao chep / dan THUOC TINH trong tab Edit (Ctrl+Shift+C / Ctrl+Shift+V): lay kieu cua mot clip / lop dan sang clip / lop khac CUNG LOAI.

Chi chep phan «kieu», khong chep noi dung, moc thoi gian, vi tri, tep:
  - clip video: toc do, am luong rieng, thu phong + lech, lat, mau (sang / tuong phan / bao hoa / am), bo loc, mo dan vao / ra, xoay
  - chu: font, co chu, kieu, bo goc nen, vien, rong nen, ngat dong, do mo, hieu ung vao / lap / ra
  - anh / nhan dan: do mo, hieu ung; hinh ve 2D: them mau nen, mau vien, day vien, bo goc (giu nguyen dang hinh)
  - video chong: do mo, am luong · vung che mo: do mo · am thanh: am luong, cao do, bo loc giong
Dan la dat DUNG nhu nguon: thuoc tinh nguon khong co (mac dinh) thi bo khoi dich. Module thuan, khong can Tk."""
import copy

import edit_adjust
import edit_render as R
import edit_shapes

CLIP = ("speed", "gain", "zoom", "ox", "oy", "flip") + edit_adjust.KEYS
TEXT = ("font", "font_file", "size", "look", "bg_round", "outline_1080", "bg_width", "bg_pad", "wrap_width", "opacity", "anim_in", "anim_loop", "anim_out")
LAYER = {"text": TEXT, "image": ("opacity", "anim_in", "anim_loop", "anim_out"), "video": ("opacity", "gain"), "blur": ("strength",),
         "audio": ("gain", "semitones", "voice_fx", "pitch")}
NAMES = {"clips": "clip Video", "text": "chữ", "image": "ảnh / hình vẽ", "video": "video chồng", "blur": "vùng che mờ", "audio": "âm thanh"}


def kind_of(group, o):
    """Loai dung de doi chieu: 'clips' | kind cua lop; khoang trong va loai la -> None."""
    if group == "clips":
        return None if o.get("gap") else "clips"
    k = o.get("kind")
    return k if k in LAYER else None


def copy_attrs(group, o):
    """Ban chup thuoc tinh cua `o` (nhom `group`), hoac None neu loai nay khong co gi de chep."""
    kind = kind_of(group, o)
    if kind is None:
        return None
    keys = CLIP if kind == "clips" else LAYER[kind]
    snap = {"kind": kind, "attrs": {k: copy.deepcopy(o[k]) for k in keys if k in o}}
    if kind == "image" and isinstance(o.get("shape"), dict):
        snap["shape"] = edit_shapes.normalize(o["shape"])
    return snap


def describe(snap):
    return NAMES.get(snap["kind"], "mục")


def paste_attrs(snap, group, o):
    """Ban moi cua `o` voi thuoc tinh tu `snap`, hoac None neu khong cung loai. Khong sua `o`."""
    if not snap or kind_of(group, o) != snap["kind"]:
        return None
    new = dict(o)
    kind, attrs = snap["kind"], snap["attrs"]
    keys = CLIP if kind == "clips" else LAYER[kind]
    skip = set()
    if kind == "clips":
        picture = R.Path(o["path"]).suffix.lower() in R.PICTURE
        if picture:
            skip |= {"speed", "gain"}                                  # clip anh khong co toc do / tieng
        elif not o.get("audio"):
            skip.add("gain")                                           # clip khong co tieng: khong co am luong
    for k in keys:
        if k in skip:
            continue
        if k in attrs:
            new[k] = copy.deepcopy(attrs[k])
        else:
            new.pop(k, None)
    if kind == "clips":
        total = R.amount(new)                                          # toc do moi doi thoi luong clip: mo dan khong duoc dai hon clip
        fi, fo = edit_adjust.fade_in(new), edit_adjust.fade_out(new)
        if fi + fo > total:
            fi = min(fi, total)
            fo = min(fo, max(0., total - fi))
            for k, v in (("fi", fi), ("fo", fo)):
                if v >= 0.05:
                    new[k] = round(v, 2)
                else:
                    new.pop(k, None)
    if kind == "image" and "shape" in snap and isinstance(o.get("shape"), dict):
        src = snap["shape"]
        keep = {"t": edit_shapes.normalize(o["shape"])["t"]}
        for k in ("fill", "fill2", "gdir", "line", "lw", "rad"):
            if k in src:
                keep[k] = src[k]
        keep = edit_shapes.normalize(keep)
        new["shape"] = keep if edit_shapes.visible(keep) else o["shape"]      # khong de hinh thanh vo hinh (khong nen, khong vien)
    return new


def paste_many(snap, group_items):
    """group_items = [(group, index, o), ...] -> ([(group, index, moi)], so_bo_qua). Chi tinh cac muc doi that su."""
    out, skipped = [], 0
    for group, i, o in group_items:
        new = paste_attrs(snap, group, o)
        if new is None:
            skipped += 1
        elif new != o:
            out.append((group, i, new))
    return out, skipped


# ---- chon nhieu clip roi chinh mot lan (kieu CapCut) ----
MULTI = CLIP + ("tro", "trod", "dn", "ln", "stab", "enh", "mask", "crop", "sm", "skw", "skr")


def multi_snapshot(o):
    return {k: copy.deepcopy(o[k]) for k in MULTI if k in o}


def multi_apply(src, o, keys):
    """Ban moi cua clip `o` voi cac muc `keys` dat dung nhu clip `src` (src khong co thi bo). None neu khong co gi doi."""
    if o.get("gap"):
        return None
    skip = set()
    if R.Path(o["path"]).suffix.lower() in R.PICTURE:
        skip = {"speed", "gain", "dn", "ln"}                          # anh khong co toc do / tieng
    elif not o.get("audio"):
        skip = {"gain", "dn", "ln"}
    new = dict(o)
    for k in keys:
        if k in skip:
            continue
        if k in src:
            new[k] = copy.deepcopy(src[k])
        else:
            new.pop(k, None)
    total = R.amount(new)                                             # mo dan khong dai hon clip
    fi, fo = edit_adjust.fade_in(new), edit_adjust.fade_out(new)
    if fi + fo > total:
        fi = min(fi, total)
        fo = min(fo, max(0., total - fi))
        for k, v in (("fi", fi), ("fo", fo)):
            if v >= 0.05:
                new[k] = round(v, 2)
            else:
                new.pop(k, None)
    return new if new != o else None
