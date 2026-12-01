# -*- coding: utf-8 -*-
"""DANH SACH MODEL DOC TU TRANG THAT cua tung AI web (Gemini, ChatGPT, Claude, ...). Cac trang hay doi model (vd Gemini 4 Hydrogen / 4 Argon / 4 Carbon), nen thay vi ghi cung
trong sites.py, tool MO MENU MODEL tren trang (bang dung session da dang nhap), doc cac muc dang hien, loc bo muc khong phai model (vd 'Cấp độ tư duy' la menu con),
roi luu vao SubVoiceData/models_cache.json. sites.all_sites() ghep danh sach nay de len danh sach co san => o Model luon co dung cac model trang dang cho chon.
Danh sach luu la TIEU DE + MO TA moi muc; bieu thuc khop ('match') duoc dung lai moi lan nap nen sua cach khop o ban sau la ap dung ngay."""
import json, os, re, threading, time

from . import store

MAX_AGE = 60 * 86400                     # cache cu hon 60 ngay thi bo (quay ve danh sach co san trong sites.py)
SCHEMA = 2                               # 2 = tieu de la TEN MODEL (ban cu luu nham ten che do tieng Viet, bi bo => tu doc lai tu trang)
REFRESH_EVERY = 12 * 3600                # tu cap nhat khi mo tab neu danh sach cu hon 12 gio
_lock = threading.RLock()

# muc trong menu KHONG phai model (nang cap, menu con chinh do tu duy, cai dat...)
NOT_MODEL = re.compile(
    r"^\s*(cấp độ tư duy|mức độ tư duy|thinking (level|effort|mode|time)|reasoning (effort|level)|level of thinking|nâng cấp|upgrade|get (plus|pro|max)|try (plus|pro|max)|"
    r"dùng thử|tìm hiểu thêm|learn more|so sánh|compare|xem thêm|show more|more models?|mô hình khác|other models?|legacy( models?)?|mô hình cũ|"
    r"settings?|cài đặt|feedback|phản hồi|trợ giúp|help|new chat|cuộc trò chuyện mới|temporary( chat)?|trò chuyện tạm thời|tìm kiếm|search|"
    r"công cụ|tools?|đăng nhập|sign in|log ?in|đăng ký|sign up|hủy|huỷ|cancel|đóng|close)\b", re.I)
ICON_WORDS = {"check", "done", "add", "close", "bolt", "stars", "lock", "info", "sparkles", "star", "arrow", "keyboard", "expand", "menu", "more"}


def _lines(text):
    out = []
    for ln in re.split(r"[\r\n]+", text or ""):
        ln = re.sub(r"[✓✔•·›❯●○]+", " ", ln)       # dau tick / cham / mui ten
        ln = re.sub(r"\s+", " ", ln).strip()
        if not ln:
            continue
        if re.fullmatch(r"[a-z]+(?:_[a-z]+)+", ln) or ln.lower() in ICON_WORDS:            # chu cua bieu tuong (Material Icons: 'check_circle', 'arrow_right'...)
            continue
        out.append(ln)
    return out


def _model_line(ls):
    """Menu model cua Gemini web co 2 dong moi muc: dong tren la TEN CHE DO tieng Viet ('Trợ giúp hằng ngày'), dong duoi moi la TEN MODEL ('4 Hydrogen').
    Tra ve chi so dong ten model neu muc co dang do, nguoc lai None. Tieu de tieng Viet (co dau) + dong sau toan ky tu thuong, ngan, moi tu viet hoa hoac la so."""
    if len(ls) < 2 or ls[0].isascii():
        return None
    for n in range(1, min(len(ls), 3)):
        s = ls[n]
        w = s.split()
        if (s.isascii() and len(s) <= 24 and 1 <= len(w) <= 3 and re.search(r"[A-Za-z]", s) and all(x[0].isupper() or x[0].isdigit() for x in w)
                and not NOT_MODEL.match(s)):
            return n
    return None


def clean(raw):
    """raw = [{text|title, desc, popup}] doc tu trang -> [{title, desc}] chi giu cac muc trong giong ten model, bo trung.
    Muc 2 dong kieu Gemini (ten che do tieng Viet / ten model): title = TEN MODEL ('4 Hydrogen'), desc = ten che do."""
    out, seen = [], set()
    for it in raw or []:
        if not isinstance(it, dict) or it.get("popup"):
            continue
        ls = _lines(it.get("title") or it.get("text") or "")
        if not ls:
            continue
        mi = _model_line(ls)
        if mi is not None:
            title = ls[mi]
            rest = ls[:mi] + ls[mi + 1:]
        else:
            title, rest = ls[0], ls[1:]
        desc = " ".join(rest + _lines(it.get("desc") or ""))[:90]
        if len(title) > 44 or len(title.split()) > 6 or not re.search(r"[A-Za-z0-9]", title) or title.endswith((":", ".", "?", "!")):
            continue
        if mi is None and NOT_MODEL.match(title):
            continue
        k = title.lower()
        if k in seen:
            continue
        seen.add(k)
        out.append({"title": title, "desc": desc})
    return out


def _tokens(label):
    return [t for t in re.findall(r"[^\s\-_/]+", label) if t]


def _rx(tokens):
    return r"[\s\-]*".join(re.escape(t) for t in tokens)


def entries(items):
    """[{title, desc}] -> [{label, match, param, desc, live}] cho o Model. 'match' khop DUNG muc do, khong khop nham muc dai hon cung ten (vd 'Flash' khong khop 'Flash-Lite')."""
    toks = [_tokens(i["title"]) for i in items]
    out = []
    for n, (it, t) in enumerate(zip(items, toks)):
        if not t:
            continue
        ext, conflict = [], False
        for m, u in enumerate(toks):
            if m == n or not u:
                continue
            if len(u) > len(t) and [x.lower() for x in u[:len(t)]] == [x.lower() for x in t]:
                ext.append(u[len(t)])                                   # muc dai hon bat dau bang chinh ten nay
            elif len(u) > len(t) and any([x.lower() for x in u[i:i + len(t)]] == [x.lower() for x in t] for i in range(1, len(u) - len(t) + 1)):
                conflict = True                                         # ten nay nam GIUA / CUOI ten muc khac (vd 'Pro' trong 'Extended Pro')
        rx = _rx(t)
        if conflict:
            rx = r"^\W*" + rx
        else:
            rx = r"(?<![\w.])" + rx
        rx += r"(?![\w]|\.\d)"
        for e in dict.fromkeys(ext):
            rx += r"(?![\s\-]*%s)" % re.escape(e)
        out.append({"label": it["title"], "match": rx, "param": "", "desc": it.get("desc", ""), "live": True})
    return out


# ------------------------------------------------------------------ luu / nap
def _path():
    return os.path.join(store.DATA, "models_cache.json")


def load():
    try:
        with open(_path(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save(key, items):
    """Luu danh sach model vua doc cua trang `key`. Rong thi khong luu (giu ban cu). True neu da luu."""
    items = [{"title": i["title"], "desc": i.get("desc", "")} for i in (items or []) if i.get("title")]
    if not key or not items:
        return False
    with _lock:
        d = load()
        d[key] = {"ts": time.time(), "v": SCHEMA, "models": items}
        try:
            store._atomic_write(_path(), json.dumps(d, ensure_ascii=False, indent=1))
            return True
        except Exception:
            return False


def _entry(key):
    c = load().get(key) or {}
    return c if isinstance(c, dict) and int(c.get("v") or 1) >= SCHEMA else {}


def items_of(key):
    c = _entry(key)
    if time.time() - float(c.get("ts") or 0) > MAX_AGE:
        return []
    return [i for i in (c.get("models") or []) if isinstance(i, dict) and i.get("title")]


def age(key):
    """So giay ke tu lan cap nhat gan nhat (None neu chua tung doc)."""
    ts = _entry(key).get("ts")
    return None if not ts else max(0.0, time.time() - float(ts))


def stale(key, every=REFRESH_EVERY):
    a = age(key)
    return a is None or a > every


def age_text(key):
    a = age(key)
    if a is None:
        return ""
    if a < 90:
        return "vừa cập nhật"
    if a < 5400:
        return "cập nhật %d phút trước" % round(a / 60)
    if a < 2 * 86400:
        return "cập nhật %d giờ trước" % round(a / 3600)
    return "cập nhật %d ngày trước" % round(a / 86400)


def merge(key, base):
    """Danh sach model cua trang: muc 'Mac dinh' + cac model doc tu trang (neu da co); chua co thi dung danh sach co san `base`."""
    items = items_of(key)
    if not items:
        return base
    live = entries(items)
    default = [m for m in base if not m.get("match") and not m.get("param")][:1]
    return default + live
