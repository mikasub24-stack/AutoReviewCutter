# -*- coding: utf-8 -*-
"""Doc / ghi .srt (chiu duoc nhieu kieu thoi gian) va doc ket qua Gemini tra ve."""
import re

_T = re.compile(r"^\s*(?:(\d{1,3}):)?(\d{1,2}):(\d{1,2})(?:[.,](\d{1,6}))?\s*$")
_ARROW = re.compile(r"(\d[\d:.,]*)\s*(?:-->|->|—>|–>|→|⟶)\s*(\d[\d:.,]*)")
_ARROW_BAD = re.compile(r"^\s*\d\S*\s*-->")                 # dong 'gio' bi hong (vd 00:00:03,xx --> ...): van nhan ra la dong gio de khong dinh vao chu cua cau truoc


def _is_arrow(l):
    return bool(_ARROW.search(l) or _ARROW_BAD.match(l))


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
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8-sig", "utf-16", "gb18030", "cp1258", "cp1252"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", "replace")


def parse_srt(text):
    """-> [{n, start, end, text}] ; n = vi tri 1..N (khong tin so thu tu trong file vi co the trung/sai)."""
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿")
    out, attach = [], False
    for blk in re.split(r"\n\s*\n", text):
        blines = blk.split("\n")
        ks = [i for i, l in enumerate(blines) if _is_arrow(l)]
        parts, st = [], 0
        for t in ks[1:]:                                              # thieu dong trong giua 2 dong phu de: tach o dong so thu tu / dong gio cua dong sau
            cut = t - 1 if blines[t - 1].strip().isdigit() else t
            parts.append(blines[st:cut])
            st = cut
        parts.append(blines[st:])
        for lines in parts:
            k = next((i for i, l in enumerate(lines) if _is_arrow(l)), None)
            if k is None:                                             # khoi KHONG co gio = chu nam sau dong trong chen giua noi dung: GOP vao dong phia tren (khong bo chu)
                txt = "\n".join(l.strip() for l in lines if l.strip())
                if txt and not txt.isdigit() and out and attach:
                    out[-1]["text"] = (out[-1]["text"] + "\n" + txt).strip()
                continue
            m = _ARROW.search(lines[k])
            a, b = (ts_to_sec(m.group(1)), ts_to_sec(m.group(2))) if m else (None, None)
            if a is None or b is None:
                attach = False
                continue
            attach = True
            body = "\n".join(l.strip() for l in lines[k + 1:] if l.strip())
            out.append({"n": len(out) + 1, "start": a, "end": max(b, a), "text": body})
    return out


def load_srt(path):
    return parse_srt(read_text(path))


def no_overlap(entries, min_dur=0.04):
    """Phu de cho CapCut / pycapcut: 1 track KHONG cho 2 dong chong gio nhau (chen se bao SegmentOverlap va mat ca track phu de).
    Sap theo gio bat dau, bo dong rong; dong nao keo qua gio bat dau cua dong ke thi cat bot cuoi (giu nguyen gio BAT DAU cua moi dong).
    -> (danh sach moi, so dong da chinh gio)."""
    es = sorted((dict(e) for e in entries if (e.get("text") or "").strip()), key=lambda e: (e["start"], e["end"]))
    fixed = 0
    for i, e in enumerate(es):
        if e["end"] < e["start"] + min_dur:
            e["end"] = e["start"] + min_dur
            fixed += 1
        if i + 1 < len(es):
            nxt = es[i + 1]
            if nxt["start"] < e["start"] + min_dur:                      # hai dong bat dau gan nhu cung luc: day dong sau lui ra mot chut
                nxt["start"] = e["start"] + min_dur
                nxt["end"] = max(nxt["end"], nxt["start"] + min_dur)
                fixed += 1
            if e["end"] > nxt["start"]:
                e["end"] = nxt["start"]
                fixed += 1
    return es, fixed


AUDIT_LABELS = (
    ("blank_gap", "dòng trống chen giữa giờ/chữ → chữ bên dưới được GỘP vào câu đó (kiểm tra lại)"),
    ("bad_time", "giờ không đọc được → dòng bị BỎ"),
    ("empty", "câu không có chữ → không chèn"),
    ("no_word", "câu chỉ có dấu, không có chữ để đọc (như “...”) → không tạo giọng cho câu này"),
    ("zero_len", "giờ kết thúc ≤ giờ bắt đầu"),
    ("order", "giờ bắt đầu lùi so với dòng trước"),
    ("overlap", "chồng giờ lên dòng trước"),
    ("no_blank", "2 câu dính nhau (giờ nằm giữa, thiếu dòng trống) → đã tách đúng thành 2 câu"),
    ("no_index", "thiếu số thứ tự"),
    ("short_ms", "phần lẻ giây không đủ 3 số (vd 00:00:01,5)"),
    ("dot", "dùng dấu . thay dấu , ở giờ"),
)
AUDIT_FIXED = ("overlap", "order", "zero_len", "short_ms", "dot", "no_index")          # da tu chinh khi chen vao project (khong mat dong nao)


def audit_srt(text):
    """Soi tung dong cua tep SRT -> {"cues": so dong phu de, "problems": [{kind, line (so dong TRONG TEP), cue (so thu tu), info}], "counts": {kind: so}}.
    Chi bao cao, khong sua gi. Dung de bao nguoi dung ngay khi them tep (so dong cu the de ho mo ra sua)."""
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    lines = text.split("\n")
    arrows = [i for i, l in enumerate(lines) if _is_arrow(l)]
    probs = []

    def add(kind, i, cue, info=""):
        probs.append(dict(kind=kind, line=i + 1, cue=cue, info=info))

    prev = None                                                    # (start, end, cue) cua dong hop le truoc do
    for k, i in enumerate(arrows):
        m = _ARROW.search(lines[i])
        idx = None
        if i > 0 and lines[i - 1].strip().isdigit():
            idx = int(lines[i - 1].strip())
        cue = idx if idx is not None else k + 1
        if idx is None:
            add("no_index", i, cue)
        a, b = (ts_to_sec(m.group(1)), ts_to_sec(m.group(2))) if m else (None, None)
        if a is None or b is None:
            add("bad_time", i, cue, lines[i].strip()[:40])
        else:
            if "." in m.group(1) + m.group(2):
                add("dot", i, cue)
            if any(re.search(r"[.,](\d+)$", g) and len(re.search(r"[.,](\d+)$", g).group(1)) != 3 for g in (m.group(1), m.group(2))):
                add("short_ms", i, cue, lines[i].strip()[:40])
            if b <= a:
                add("zero_len", i, cue)
            if prev is not None:
                if a < prev[0] - 1e-6:
                    add("order", i, cue)
                elif a < prev[1] - 0.001:
                    add("overlap", i, cue, "%.2fs" % (prev[1] - a))
            prev = (a, b, cue)
        # vung chu cua dong: tu dong sau gio den truoc so thu tu cua dong ke
        j = arrows[k + 1] if k + 1 < len(arrows) else len(lines)
        if k + 1 < len(arrows) and lines[j - 1].strip().isdigit():
            j -= 1
        if k + 1 < len(arrows) and j - 1 > i and lines[j - 1].strip():
            add("no_blank", j, k + 2 if not lines[j].strip().isdigit() else int(lines[j].strip()), lines[j - 1].strip()[:40])
        region = lines[i + 1:j]
        first = next((n for n, l in enumerate(region) if l.strip()), None)
        if first is None:
            add("empty", i, cue)
            continue
        if first > 0:                                              # dong trong ngay sau dong gio: chu o duoi tro thanh 'mo coi'
            add("blank_gap", i + 1, cue, region[first].strip()[:40])
            continue
        n = first
        while n < len(region) and region[n].strip():
            n += 1
        rest = [(q, l) for q, l in enumerate(region[n:], n) if l.strip()]
        if rest:                                                   # dong trong chen giua noi dung: phan sau bi bo
            add("blank_gap", i + 1 + n, cue, rest[0][1].strip()[:40])
        body = " ".join(l.strip() for l in region[:n])
        body = re.sub(r"<[^>]{1,40}>|\{\\[^}]*\}", "", body)
        if not re.search(r"\w", body, re.U):
            add("no_word", i + 1, cue, body.strip()[:20])
    counts = {}
    for p in probs:
        counts[p["kind"]] = counts.get(p["kind"], 0) + 1
    return dict(cues=len(arrows), problems=probs, counts=counts)


def _ranges(ns):
    """[3,4,5,9] -> '3→5, 9'"""
    out, ns = [], sorted(set(ns))
    i = 0
    while i < len(ns):
        j = i
        while j + 1 < len(ns) and ns[j + 1] == ns[j] + 1:
            j += 1
        out.append(str(ns[i]) if j == i else "%d→%d" % (ns[i], ns[j]))
        i = j + 1
    return ", ".join(out)


def audit_lines(rep, max_show=12):
    """Bao cao cho nguoi doc: moi loai van de 1 dong, kem SO DONG trong tep (toi da max_show so dong moi loai) + vi du noi dung."""
    out = []
    by = {}
    for p in rep["problems"]:
        by.setdefault(p["kind"], []).append(p)
    for kind, label in AUDIT_LABELS:
        ps = by.get(kind)
        if not ps:
            continue
        shown = _ranges([p["line"] for p in ps[:max_show]])
        more = " … (+%d chỗ nữa)" % (len(ps) - max_show) if len(ps) > max_show else ""
        ex = next((p["info"] for p in ps if p["info"]), "")
        out.append("%d × %s — dòng %s%s%s%s" % (len(ps), label, shown, more, "  (vd: %s)" % ex if ex and kind in ("blank_gap", "no_word", "bad_time", "no_blank") else "",
                                                "  [tự chỉnh khi chèn]" if kind in AUDIT_FIXED else ""))
    return out


def audit_needs_look(rep):
    """Co cau nao BAT THUONG can nguoi dung xem lai (dong trong chen giua, 2 cau dinh nhau, cau trong / chi co dau, gio hong)? (Loi nhe ve gio thi tu chinh, khong tinh.)"""
    return any(k in rep["counts"] for k in ("blank_gap", "no_blank", "bad_time", "empty", "no_word"))


def audit_has_loss(rep):
    """Co cau thuc su bi BO (gio khong doc duoc)?"""
    return "bad_time" in rep["counts"]


def write_srt(entries, path, key="text"):
    parts = []
    for i, e in enumerate(entries, 1):
        parts.append("%d\n%s --> %s\n%s\n" % (i, fmt_ts(e["start"]), fmt_ts(e["end"]), (e.get(key) or e.get("text") or "").strip()))
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(parts))


def srt_block(entries):
    """Doan SRT gui cho Gemini (giu so thu tu 'n' de doi chieu)."""
    return "\n".join("%d\n%s --> %s\n%s\n" % (e["n"], fmt_ts(e["start"]), fmt_ts(e["end"]), e["text"].replace("\n", " ").strip()) for e in entries)


_FENCE = re.compile(r"^\s*```\w*\s*$")


def parse_reply(text, expect):
    """Doc cau tra loi cua Gemini -> {n: van ban}. Chi nhan cac so n nam trong 'expect' (set/list).
    Thu lan luot: (1) khoi SRT day du, (2) dong kieu '12. noi dung' / '[12] noi dung' / '12|noi dung'."""
    expect = set(expect)
    lines = [l for l in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n") if not _FENCE.match(l)]
    got, cur, buf = {}, None, []

    def flush():
        if cur is not None and cur in expect:
            body = " ".join(x.strip() for x in buf if x.strip()).strip()
            if body and cur not in got:
                got[cur] = body

    i = 0
    while i < len(lines):
        l = lines[i].strip()
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if re.fullmatch(r"\d{1,6}", l) and _ARROW.search(nxt):          # dong so thu tu + dong thoi gian
            flush(); cur, buf = int(l), []
            i += 2
            continue
        if cur is not None:
            buf.append(lines[i])
        i += 1
    flush()
    if got:
        return got
    # du phong: moi dong 1 cau co danh so
    for l in lines:
        m = re.match(r"^\s*\[(\d{1,6})\]\s*(.+?)\s*$", l) or re.match(r"^\s*\(?(\d{1,6})\)?\s*[.:|)\-–—]\s*(.+?)\s*$", l)
        if m and int(m.group(1)) in expect and int(m.group(1)) not in got:
            got[int(m.group(1))] = m.group(2)
    return got


CJK = re.compile("[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0002a6df]")


def has_cjk(s):
    return bool(CJK.search(s or ""))
