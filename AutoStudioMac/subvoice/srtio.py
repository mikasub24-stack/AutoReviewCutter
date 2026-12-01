# -*- coding: utf-8 -*-
"""Doc / ghi .srt (chiu duoc nhieu kieu thoi gian) va doc ket qua Gemini tra ve."""
import re

_T = re.compile(r"^\s*(?:(\d{1,3}):)?(\d{1,2}):(\d{1,2})(?:[.,](\d{1,6}))?\s*$")
_ARROW = re.compile(r"(\d[\d:.,]*)\s*(?:-->|->|—>|–>|→|⟶)\s*(\d[\d:.,]*)")


def ts_to_sec(s):
    """'01:59:11', '01:58:33.600000', '00:00:01,250', '12:30' -> giay (float); None neu khong doc duoc."""
    s = (s or "").strip().replace("：", ":")
    m = _T.match(s)
    if not m:
        return None
    h, mi, se, fr = m.group(1), m.group(2), m.group(3), m.group(4)
    t = (int(h) if h else 0) * 3600 + int(mi) * 60 + int(se)
    if fr:
        t += float("0." + fr)
    return t


def fmt_ts(sec):
    ms = int(round(max(0.0, sec) * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def read_text(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-16", "gb18030", "cp1258", "cp1252"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", "replace")


def parse_srt(text):
    """-> [{n, start, end, text, ts, idx}]
    n   = vi tri 1..N (khong tin so thu tu trong file vi co the trung/sai) - dung de doi chieu voi AI.
    ts  = NGUYEN DONG moc thoi gian cua file goc ('00:00:01,250 --> 00:00:03,000'), khong sua mot ky tu: khi ghi ban dich se dung lai y nguyen.
    idx = so thu tu goc cua khoi (chuoi) hoac None.
    Moi dong moc gio la mot khoi moi (ke ca file loi thieu dong trong giua cac khoi); chu nam giua hai moc gio thuoc ve khoi truoc."""
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    lines = text.split("\n")
    marks = []                                            # (vi tri dong moc gio, a, b)
    for k, l in enumerate(lines):
        m = _ARROW.search(l)
        if not m:
            continue
        a_, b_ = ts_to_sec(m.group(1)), ts_to_sec(m.group(2))
        if a_ is None or b_ is None:
            continue
        marks.append((k, a_, b_))
    out = []
    for j, (k, a_, b_) in enumerate(marks):
        idx = None
        prev_end = marks[j - 1][0] + 1 if j else 0
        if k - 1 >= prev_end and re.fullmatch(r"\d{1,7}", lines[k - 1].strip()):
            idx = lines[k - 1].strip()
        stop = len(lines)
        if j + 1 < len(marks):
            nk = marks[j + 1][0]
            stop = nk - 1 if nk - 1 > k and re.fullmatch(r"\d{1,7}", lines[nk - 1].strip()) else nk
        body = "\n".join(l.strip() for l in lines[k + 1:stop] if l.strip())
        out.append({"n": len(out) + 1, "start": a_, "end": max(b_, a_), "text": body, "ts": lines[k].strip(), "idx": idx})
    return out


def load_srt(path):
    return parse_srt(read_text(path))


def ts_line(e):
    """Dong moc gio cua entry: ban GOC neu co (khong chinh sua), neu khong thi dung dinh dang chuan tu start/end."""
    return (e.get("ts") or "").strip() or "%s --> %s" % (fmt_ts(e["start"]), fmt_ts(e["end"]))


_MARK = re.compile(r"^\s*(?:[\[［]\s*\d{1,6}(?:\s*[|,;·]?\s*\d{1,3}:\d{1,2}(?::\d{1,2})?(?:[.,]\d{1,6})?)?\s*[\]］]\s*)+")


def strip_marker(text):
    """Go nhan do TOOL tu gui ('[753]' / '[753 00:01:02,000]') o dau ban dich: so thu tu va moc gio CHI de doi chieu dong, KHONG bao gio duoc nam trong ban dich / file SRT
    (AI hay chep lai '[753] ban dich'). Nhan trong dau [] co chu (vd '[Cuoi]') thi giu nguyen."""
    t = text if isinstance(text, str) else ("" if text is None else str(text))
    return _MARK.sub("", t, count=1).strip() if _MARK.match(t) else t


def write_srt(entries, path, key="text"):
    """Ghi .srt qua file tam roi doi ten (loi giua chung khong lam hong file cu).
    Moc gio va so thu tu lay y nguyen tu file goc (e['ts'], e['idx']) - chi phan loi thoai duoc thay bang ban dich, moi khoi dung 1 dong."""
    parts = []
    for i, e in enumerate(entries, 1):
        body = (e.get(key) or e.get("text") or "").strip()
        if key != "text" and e.get(key):
            body = strip_marker(body)                        # ban dich: khong bao gio mang nhan [so] cua tool
        if not e.get("keep_lines"):                          # ban dich luon 1 dong; chi dong chua dich (giu chu goc) moi giu nguyen xuong dong
            body = " ".join(body.split())
        parts.append("%s\n%s\n%s\n" % (e.get("idx") or i, ts_line(e), body))
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        f.write("\n".join(parts).replace("\n", "\r\n"))          # CRLF co dinh tren moi he dieu hanh (chuan SRT)
    import os
    os.replace(tmp, path)


def srt_block(entries):
    """Doan SRT gui cho AI: so thu tu = n (de doi chieu), moc gio = dong GOC, loi thoai gop thanh 1 dong."""
    return "\n".join("%d\n%s\n%s\n" % (e["n"], ts_line(e), " ".join(e["text"].split())) for e in entries)


_FENCE = re.compile(r"^\s*```\w*\s*$")


def _fenced(text):
    """Noi dung BEN TRONG cac khoi code ``` (None neu khong co khoi nao co chu)."""
    t = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    if t.count("```") >= 2:
        segs = t.split("```")
        inner = []
        for k in range(1, len(segs), 2):
            seg = segs[k]
            seg = seg.split("\n", 1)[1] if "\n" in seg and re.match(r"^\s*\w*\s*$", seg.split("\n", 1)[0]) else seg
            inner.append(seg)
        if any(x.strip() for x in inner):
            return "\n".join(inner)
    return None


def _unfence(text):
    """Neu cau tra loi co khoi code ``` thi chi lay noi dung trong khoi (bo loi dan/loi chao ngoai khoi)."""
    f = _fenced(text)
    return f if f is not None else (text or "").replace("\r\n", "\n").replace("\r", "\n")


def parse_blocks(text):
    """-> [{num, start, end, body}] theo thu tu trong cau tra loi. Chiu duoc khoi thieu so thu tu (chi co dong thoi gian)."""
    lines = [l for l in _unfence(text).split("\n") if not _FENCE.match(l)]
    blocks, cur, i = [], None, 0
    while i < len(lines):
        l = lines[i].strip()
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        m = None
        if re.fullmatch(r"\d{1,6}", l) and _ARROW.search(nxt):
            m, num, step = _ARROW.search(nxt), int(l), 2
        elif _ARROW.fullmatch(l) or (_ARROW.search(l) and len(l) < 40):
            m, num, step = _ARROW.search(l), None, 1
        if m is not None:
            cur = {"num": num, "start": ts_to_sec(m.group(1)), "end": ts_to_sec(m.group(2)), "buf": []}
            blocks.append(cur)
            i += step
            continue
        if cur is not None:
            cur["buf"].append(lines[i])
        i += 1
    for b in blocks:
        b["body"] = " ".join(x.strip() for x in b.pop("buf") if x.strip()).strip()
    return blocks


def _id_lines(text, expect, drop_last=False):
    lines = [l for l in _unfence(text).split("\n") if l.strip() and not _FENCE.match(l)]
    if drop_last and lines:
        lines = lines[:-1]
    got = {}
    for l in lines:
        m = re.match(r"^\s*\[(\d{1,6})\]\s*(.+?)\s*$", l) or re.match(r"^\s*\(?(\d{1,6})\)?\s*[.:|)\-–—]\s*(.+?)\s*$", l)
        if m and int(m.group(1)) in expect and int(m.group(1)) not in got:
            got[int(m.group(1))] = m.group(2)
    return got


class Matched(dict):
    """{n: ban dich} + thong ke: altered = cac khoi AI da tu y doi moc gio (bi bo qua), extra = so khoi tra thua khong khop dong nao, dup = khoi trung,
    conflict = cac khoi co SO THU TU noi dong A nhung MOC GIO lai khop dong B (mau thuan -> khong biet tin ben nao, khong duoc ghi)."""
    altered, extra, dup, conflict = (), 0, 0, ()

    def __init__(self, *a):
        super().__init__(*a)
        self.altered, self.extra, self.dup, self.conflict = [], 0, 0, []


def match_reply(text, chunk, final=True):
    """Doc cau tra loi cua AI -> {n: ban dich} cho cac dong trong 'chunk' (list entry). Moi dong goc <-> dung 1 khoi tra ve.
    Ghep theo so thu tu; neu AI danh so lai / bo so thi ghep theo moc thoi gian. MOC GIO AI TRA VE CHI DUNG DE GHEP, KHONG BAO GIO DUOC GHI RA FILE.
    final=False: cau tra loi con dang viet, bo qua khoi cuoi (co the chua xong). Dong rong khong duoc tinh."""
    expect = {e["n"]: e for e in chunk}
    by_time = {}
    for e in chunk:
        by_time.setdefault(int(round(e["start"] * 1000)), []).append(e["n"])

    def by_start(t):
        if t is None:
            return None
        ms = int(round(t * 1000))
        for d in (0, -1, 1, -2, 2, -5, 5, -20, 20, -50, 50):
            c = by_time.get(ms + d)
            if c and len(c) == 1:
                return c[0]
        return None
    res = Matched()
    blocks = parse_blocks(text)
    if not final and blocks:
        blocks = blocks[:-1]
    nums = [b["num"] for b in blocks]
    # So thu tu 'dang tin' khi MOI khoi deu mang so nam trong lo va tang dan: khi do ghep hoan toan theo so (ke ca khi AI tu y doi gio).
    trust_nums = bool(nums) and all(x in expect for x in nums) and all(a < b_ for a, b_ in zip(nums, nums[1:]))
    for b in blocks:
        n = None
        tn = by_start(b["start"])
        if trust_nums:
            n = b["num"]
            if tn is not None and tn != n and b["start"] is not None and abs(b["start"] - expect[n]["start"]) > 1.0:
                res.conflict.append(n)           # so noi dong n, gio lai khop dong khac: mau thuan
        elif b["num"] in expect:
            n = b["num"]
            if tn is not None and tn != n and b["start"] is not None and abs(b["start"] - expect[n]["start"]) > 1.0:
                n = tn                           # so thu tu sai nhung moc thoi gian khop dong khac: tin moc thoi gian
        else:
            n = tn
        if n is None or not b["body"]:
            res.extra += 1 if n is None else 0
            continue
        if n in res:
            res.dup += 1
            continue
        res[n] = strip_marker(b["body"]) or b["body"]
        e = expect[n]
        if b["start"] is not None and b["end"] is not None and (abs(b["start"] - e["start"]) > 0.06 or abs(b["end"] - e["end"]) > 0.06):
            res.altered.append(n)
    if res:
        return res
    out = Matched(_id_lines(text, set(expect), drop_last=not final))
    fenced = _fenced(text)
    if not out and final and len(chunk) >= 2 and fenced is not None:
        # AI bo han so thu tu nhung dat ket qua trong khoi code voi DUNG so dong: ghep theo thu tu (chi khi nam trong khoi code, de loi dan khong bi nhan nham)
        plain = [l.strip() for l in fenced.split("\n") if l.strip() and not _FENCE.match(l)]
        if len(plain) == len(chunk) and all(l and not _ARROW.search(l) for l in plain):
            for e, l in zip(chunk, plain):
                out[e["n"]] = l
    return out


def parse_reply(text, expect):
    """(giu cho tuong thich) -> {n: van ban}, chi nhan cac so nam trong 'expect'."""
    expect = set(expect)
    got = {}
    for b in parse_blocks(text):
        if b["num"] in expect and b["num"] not in got and b["body"]:
            got[b["num"]] = b["body"]
    return got or _id_lines(text, expect)


def compact_lines(entries):
    return "\n".join("[%d] %s" % (e["n"], e["text"].replace("\n", " ").strip()) for e in entries)


CJK = re.compile(r"[㐀-鿿豈-﫿]")


def has_cjk(s):
    return bool(CJK.search(s or ""))
