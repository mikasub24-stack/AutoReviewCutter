# -*- coding: utf-8 -*-
"""HIEU UNG GIONG cua CapCut (Bo loc giong + Giong doc) gan vao tung doan audio SAU KHI da doc xong, luc chen vao project qua pycapcut.
 - Day KHONG phai chon giong de doc van ban (cai do o phan Giong cua card). CapCut tu ap hieu ung luc MO project (can mang lan dau de CapCut tai hieu ung; hieu ung gan sao la phai co CapCut Pro). Nghe thu / xuat file audio trong Auto Studio KHONG co hieu ung nay.
 - Danh sach hieu ung duoc QUET tu chinh thu vien pycapcut dang cai (khong ghi cung), nen ban pycapcut khong co thi o chon tu an di; ban co thi hien du. Ten hien thi bang tieng Viet (xem voicefx_vi.py).
 - Hai o chon giong 2 tab cua CapCut: "Bo loc giong" (group 'scene') va "Giong doc" (group 'tone'). Khoa cua hieu ung = 'LOAI:TEN' voi LOAI la loai trong pycapcut ('scene' = AudioSceneEffectType, 'tone' = ToneEffectType).
   Luu y: pycapcut chi cho gan 1 hieu ung MOI LOAI cho 1 doan audio; nhieu giong nhan vat nam trong loai 'scene' nen chon ca 2 o cung loai thi chi gan duoc 1 (uu tien o Giong doc) va co bao.
 - Khong import pycapcut o day (nhan `cc` tu ben goi) de kiem thu duoc. Khong import tkinter."""
import unicodedata

import voicefx_vi as _vi

# (ma LOAI trong pycapcut, ten, cac ten lop co the co trong pycapcut)
GROUPS = (("scene", "Bộ lọc giọng", ("AudioSceneEffectType", "AudioSceneEffect", "VoiceFilterType")),
          ("tone", "Giọng đọc", ("ToneEffectType", "ToneEffect", "VoiceCharacterType")))
GROUP_NAME = {g: n for g, n, _ in GROUPS}                  # ten 2 o chon tren giao dien (group giao dien: 'scene' = Bo loc, 'tone' = Giong doc)
NONE_LABEL = "Không (giọng gốc)"
SWEET_RID = "7320193577613529602"  # Resource identifier in the supplied CapCut project
LOCAL_SWEET = "local:sweet"

def is_sweet(item):
    return bool(item and (item.get("rid") == SWEET_RID or item.get("name") == "小甜甜" or item.get("key") == LOCAL_SWEET))

def with_local(items):
    items = [dict(it, group="scene", gname=GROUP_NAME["scene"], vi="Ngọt ngào", disp="Ngọt ngào") if is_sweet(it) else it for it in items]
    if not any(is_sweet(it) for it in items):
        items.insert(0, dict(key=LOCAL_SWEET, cat="local", group="scene", gname=GROUP_NAME["scene"],
                             name="Ngọt ngào", vi="Ngọt ngào", disp="Ngọt ngào", vip=False, rid=""))
    return items

def for_output(items, keys, capcut=False):
    """Choose native CapCut metadata OR baked local audio, never both for one effect."""
    by_key = {it["key"]: it for it in items}
    sweet = any(is_sweet(by_key.get(key)) and (not capcut or key == LOCAL_SWEET) for key in keys)
    native = [key for key in keys if capcut and key != LOCAL_SWEET]
    return ("Ngọt ngào" if sweet else ""), native

def local_chain(preset):
    """Measured Sweet approximation for TTS → Edit, independent of the tempo/pitch switch."""
    if preset != "Ngọt ngào":
        return None
    import audio
    # 212 cents from the paired dry/filtered samples. Light low/high cuts match their tone.
    # The silent branch fixes the exact duration after atempo (no change to timeline anchors).
    pitch = audio.pitch_af(2.12)
    return (
        f"aresample={audio.SR},aformat=sample_fmts=s16:channel_layouts=mono,"
        "asplit=2[sweetref][sweetin];[sweetref]volume=0[sweetlen];"
        f"[sweetin]{pitch},highpass=f=115,treble=f=5800:g=-0.8,apad[sweetout];"
        "[sweetlen][sweetout]amix=inputs=2:duration=first:normalize=0"
    )


def fold(s):
    """Chu thuong, bo dau tieng Viet, bo ★ va khoang trang thua -> de so khop khi go tim."""
    s = unicodedata.normalize("NFD", str(s or "").replace("★", "").replace("đ", "d").replace("Đ", "D"))
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").lower().split())


def _is_latin(s):
    return all(ord(c) < 0x2E80 for c in s)                 # khong co chu Trung / Nhat / Han


def _cls(cc, names):
    return next((getattr(cc, n) for n in names if getattr(cc, n, None) is not None), None)


def cat_of(key):
    """'scene:TEN' -> 'scene' (loai trong pycapcut); '' neu khong hop le."""
    s = str(key or "")
    return s.split(":", 1)[0] if ":" in s else ""


def _display(orig):
    """Ten hien thi: tieng Viet (kem ten goc neu goc la chu Latin va khac nghia), hoac nguyen ten goc neu chua co ban dich."""
    vi = _vi.VI.get(orig, "")
    if not vi:
        return "", orig
    if _is_latin(orig) and fold(vi) != fold(orig):
        return vi, "%s (%s)" % (vi, orig)
    return vi, vi


def scan(cc):
    """Quet pycapcut -> [dict(key 'scene:TEN', cat (loai pycapcut), group (o giao dien), gname, name (ten goc), vi, disp (ten hien thi), vip, rid)].
    Sap theo o giao dien (Bo loc truoc, Giong doc sau) roi theo ten hien thi. Rong neu ban pycapcut khong co."""
    allit = []
    for cid, _gname, names in GROUPS:
        cls = _cls(cc, names)
        if cls is None:
            continue
        try:
            members = list(cls)
        except Exception:
            continue
        for m in members:
            try:
                v = m.value
                orig = str(getattr(v, "name", "") or m.name).strip()
                if not orig:
                    continue
                vi, disp = _display(orig)
                ui = "tone" if (cid == "tone" or orig in _vi.VOICE) else "scene"
                allit.append(dict(key="%s:%s" % (cid, m.name), cat=cid, group=ui, gname=GROUP_NAME[ui], name=orig, vi=vi, disp=disp,
                                  vip=bool(getattr(v, "is_vip", False)), rid=str(getattr(v, "resource_id", "") or "")))
            except Exception:                                  # 1 muc hong thi bo muc do, giu cac muc con lai
                continue
    # cung TEN nhung 2 hieu ung khac nhau o 2 loai (vd. "Robot" bo loc va "Robot" giong): ban loai 'scene' xep o Bo loc cho khoi trung ten trong 1 o
    tone_rid = {}
    for it in allit:
        if it["cat"] == "tone":
            tone_rid.setdefault(it["name"], set()).add(it["rid"])
    for it in allit:
        if it["cat"] == "scene" and it["group"] == "tone" and it["name"] in tone_rid and it["rid"] not in tone_rid[it["name"]]:
            it["group"], it["gname"] = "scene", GROUP_NAME["scene"]
    # cung 1 hieu ung (cung ma tai nguyen) co o ca 2 loai -> giu ban 'tone' (dung loai cua Giong doc)
    best = {}
    for it in allit:
        if it["rid"]:
            k = (it["group"], it["rid"])
            if k not in best or (it["cat"] == "tone" and best[k]["cat"] != "tone"):
                best[k] = it
    out = [it for it in allit if not it["rid"] or best[(it["group"], it["rid"])] is it]
    out.sort(key=lambda d: (0 if d["group"] == "scene" else 1, fold(d["disp"]), d["key"]))
    return out


def label(item):
    return "%s%s" % (item["disp"], "  ★" if item["vip"] else "")


def labels(items, group):
    """Danh sach nhan hien thi cua 1 o chon, theo thu tu quet (trung nhan thi them so thu tu)."""
    out, seen = [], {}
    for it in items:
        if it["group"] != group:
            continue
        lb = label(it)
        n = seen.get(lb, 0)
        seen[lb] = n + 1
        out.append(lb if not n else "%s (%d)" % (lb, n + 1))
    return out


def find_member(cc, key):
    """'scene:TEN' -> thanh vien enum cua pycapcut, hoac None."""
    try:
        gid, nm = str(key).split(":", 1)
    except ValueError:
        return None
    for g, _, names in GROUPS:
        if g == gid:
            cls = _cls(cc, names)
            if cls is None:
                return None
            try:
                return cls[nm]
            except Exception:
                return getattr(cls, nm, None)
    return None


def pick(items, group, text):
    """Chu trong o chon -> key; '' = khong chon; None = khong nhan ra.
    Nhan dang: dung nhan / dung ten (Viet hoac goc, khong can dau) / duy nhat 1 ten chua doan go."""
    t = (text or "").strip()
    if not t or fold(t) in ("khong", fold(NONE_LABEL)):
        return ""
    mine = [it for it in items if it["group"] == group]
    labs = labels(mine, group)
    for it, lb in zip(mine, labs):
        if t == lb:
            return it["key"]
    f = fold(t)

    def hay(it):
        return [fold(it["disp"]), fold(it["name"]), fold(it["vi"])]
    hits = [it for it in mine if f == fold(label(it)) or f in hay(it)]
    if not hits:
        hits = [it for it in mine if any(f in h for h in hay(it))]
    return hits[0]["key"] if len(hits) == 1 else None


def label_of(items, key):
    """key -> nhan hien thi (de dat lai o chon tu cai dat da luu), hoac ''."""
    it = next((x for x in items if x["key"] == key), None)
    if it is None:
        return ""
    mine = [x for x in items if x["group"] == it["group"]]
    return labels(mine, it["group"])[mine.index(it)]


def same_cat(keys):
    """True neu trong danh sach key co 2 hieu ung cung LOAI pycapcut (chi gan duoc 1)."""
    cats = [cat_of(k) for k in (keys or []) if k]
    return len(cats) != len(set(cats))


def once(log):
    """Boc ham log: moi thong bao chi ghi 1 lan (tranh lap lai cho hang tram doan audio)."""
    seen = set()

    def f(s):
        if s not in seen:
            seen.add(s)
            log(s)
    return f


def _shown(cc, key):
    """Ten de ghi log (tieng Viet neu co)."""
    m = find_member(cc, key)
    try:
        orig = str(m.value.name)
    except Exception:
        return str(key)
    return _vi.VI.get(orig, orig)


def apply(cc, seg, keys, log=lambda s: None):
    """Gan cac hieu ung (keys: danh sach 'scene:..' / 'tone:..') vao doan audio `seg` (pycapcut.AudioSegment). Loi chi ghi log, khong lam hong viec chen.
    2 key cung loai -> chi gan key SAU (o Giong doc) va ghi log. -> so hieu ung da gan."""
    keys = [k for k in (keys or []) if k]
    last = {}
    for k in keys:
        last[cat_of(k)] = k                                    # moi loai giu key cuoi cung
    n = 0
    for key in keys:
        if last.get(cat_of(key)) != key:
            log("Chỉ gắn được 1 hiệu ứng mỗi loại: bỏ «%s», dùng «%s»." % (_shown(cc, key), _shown(cc, last[cat_of(key)])))
            continue
        m = find_member(cc, key)
        if m is None:
            log("Hiệu ứng giọng «%s» không có trong bản pycapcut này — bỏ qua." % key)
            continue
        try:
            seg.add_effect(m)
            n += 1
        except Exception as e:                                 # noqa  (ValueError: da co hieu ung cung loai; AttributeError: ban pycapcut khong co add_effect...)
            log("Không gắn được hiệu ứng giọng «%s»: %s: %s" % (_shown(cc, key), type(e).__name__, str(e)[:140]))
    return n
