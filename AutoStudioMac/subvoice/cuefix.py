# -*- coding: utf-8 -*-
"""LAM SACH danh sach dong sub truoc khi ghi .srt (dung chung cho «Quet hardsub» va «Lay sub Jianying / CapCut»).

Van de truoc 2.5.11: sau cac luot «quet lai ky» / «nghe lai» / «luot 2», dong moi duoc them vao va mot so dong bi keo dai moc gio MA KHONG xu ly
chong gio -> trong .srt co rat nhieu dong DE CHONG len nhau (cong cu soi loi SRT bao «chong gio len dong truoc» hang tram cho; CapCut tu chinh gio hoac
bao SegmentOverlap). Ham o day dua moi thu ve dang SACH, va KHONG lam mat dong nao co chu (chi gop dong trung, cat bot / chia lai gio):

  1. bo dong rong; dong co end <= start thi cho do dai toi thieu;
  2. gop dong TRUNG (cung chu, hoac chu nay nam tron trong chu kia khi gio chong nhau) thanh 1 dong, lay chu day du hon;
  3. hai dong chong gio, khac chu: dong truoc bi cat bot o cho dong sau bat dau (giu nguyen gio BAT DAU cua moi dong);
     hai dong bat dau gan nhu cung luc: chia deu khoang thoi gian theo do dai ban dau (khong dong nao mat);
  4. moi dong dai it nhat min_dur (neu con cho trong truoc dong ke);
  5. lam tron mili giay, dam bao dong truoc KET THUC <= dong sau BAT DAU.

clip_rescued(): dong tim THEM o luot quet lai (rescued) chi duoc phep nam o cho CHUA CO dong nao (phan chong voi dong da co bi cat bo): tranh «dong ma»
(chu ngoai vung sub, logo, dong lap lai) de len cau thoai that.
Khong import tkinter / numpy (test duoc ngay)."""
import difflib
import re

_W = re.compile(r"\W+", re.U)


def _norm(t):
    return _W.sub("", str(t or "").lower())


def _sim(a, b):
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def _related(a, b, overlapping, same=0.88):
    """Hai dong co phai la CUNG mot cau (de gop) khong."""
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if _sim(a, b) >= same:
        return True
    if overlapping:                                              # dang chong gio: chu ngan nam tron trong chu dai = cung mot cau bi cat / doc thieu
        s, l = (na, nb) if len(na) <= len(nb) else (nb, na)
        if len(s) >= 3 and s in l:
            return True
    return False


def clip_rescued(rows, min_len=0.4):
    """Dong co co 'rescued' chi giu phan KHONG chong voi dong goc (hoac dong rescued da nhan truoc do). -> (rows moi, so dong ma da bo, so dong bi cat bot)"""
    base = [r for r in rows if not r.get("rescued")]
    covered = sorted((float(r["start"]), float(r["end"])) for r in base)

    def over(r):                                                  # ty le thoi gian cua dong nay da bi dong goc phu: cang it cang giong 'dong that bi sot'
        a, b = float(r["start"]), float(r["end"])
        return sum(max(0.0, min(b, t) - max(a, s)) for s, t in covered) / max(1e-6, b - a)
    extra = sorted((r for r in rows if r.get("rescued")), key=lambda r: (round(over(r), 2), -float(r.get("conf", 0) or 0), r["start"]))
    out, dropped, cut = list(base), 0, 0
    for e in extra:
        a, b = float(e["start"]), float(e["end"])
        pieces, cur = [], a
        for s, t in covered:
            if t <= cur:
                continue
            if s >= b:
                break
            if s > cur:
                pieces.append((cur, min(s, b)))
            cur = max(cur, t)
            if cur >= b:
                break
        if cur < b:
            pieces.append((cur, b))
        pieces = [(x, y) for x, y in pieces if y - x >= min_len]
        if not pieces:
            dropped += 1
            continue
        if len(pieces) > 1 or abs(pieces[0][0] - a) > 1e-6 or abs(pieces[0][1] - b) > 1e-6:
            cut += 1
        for x, y in pieces:
            d = dict(e)
            d["start"], d["end"] = x, y
            out.append(d)
            covered.append((x, y))
        covered.sort()
    out.sort(key=lambda r: (r["start"], r["end"]))
    return out, dropped, cut


def fix_cues(rows, min_dur=0.30, merge_gap=0.5, same=0.88):
    """rows: list dict(start, end, text, ...) (giay). -> (list moi da sach, stats). Giu nguyen cac truong phu (conf, n, rescued...)."""
    st = dict(merged=0, trimmed=0, shared=0, stretched=0, dropped=0, total_in=len(rows or []))
    items = []
    for r in rows or []:
        tx = str(r.get("text") or "").strip()
        if not _norm(tx):
            continue
        try:
            a, b = float(r["start"]), float(r["end"])
        except (KeyError, TypeError, ValueError):
            st["dropped"] += 1
            continue
        a = max(0.0, a)
        if b <= a:
            b = a + min_dur
            st["stretched"] += 1
        d = dict(r)
        d["start"], d["end"], d["text"] = a, b, tx
        items.append(d)
    items.sort(key=lambda d: (d["start"], d["end"]))

    # 1) gop dong trung / dong cung cau
    out = []
    for d in items:
        hit = None
        for o in reversed(out[-5:]):
            overlapping = d["start"] < o["end"] and o["start"] < d["end"]
            if (overlapping or d["start"] <= o["end"] + merge_gap) and _related(o["text"], d["text"], overlapping, same):
                hit = o
                break
        if hit is None:
            out.append(d)
            continue
        if len(_norm(d["text"])) > len(_norm(hit["text"])) or (len(_norm(d["text"])) == len(_norm(hit["text"])) and float(d.get("conf", 0) or 0) > float(hit.get("conf", 0) or 0)):
            hit["text"] = d["text"]
        hit["start"], hit["end"] = min(hit["start"], d["start"]), max(hit["end"], d["end"])
        if "conf" in d or "conf" in hit:
            hit["conf"] = max(float(hit.get("conf", 0) or 0), float(d.get("conf", 0) or 0))
        if "n" in hit or "n" in d:
            hit["n"] = int(hit.get("n", 1) or 1) + int(d.get("n", 1) or 1)
        if not d.get("rescued"):
            hit.pop("rescued", None)
        st["merged"] += 1
    out.sort(key=lambda d: (d["start"], d["end"]))

    # 2) khong chong gio
    i, guard = 0, 0
    limit = 30 * max(1, len(out)) + 100
    while i + 1 < len(out) and guard < limit:
        guard += 1
        a, b = out[i], out[i + 1]
        if a["end"] <= b["start"] + 1e-9:
            i += 1
            continue
        if b["start"] - a["start"] >= min_dur:                    # dong sau bat dau muon hon du lau: cat bot cuoi dong truoc
            a["end"] = b["start"]
            st["trimmed"] += 1
            i += 1
            continue
        s, e = a["start"], max(a["end"], b["end"])                # bat dau gan nhu cung luc: chia khoang thoi gian cho ca hai
        la, lb = max(1e-3, a["end"] - a["start"]), max(1e-3, b["end"] - b["start"])
        total = e - s
        if total >= 2 * min_dur:
            cut = min(max(s + total * la / (la + lb), s + min_dur), e - min_dur)
        else:
            cut = s + total / 2.0
        a["end"], b["start"], b["end"] = cut, cut, e
        st["shared"] += 1
        out[i:i + 2] = sorted(out[i:i + 2], key=lambda d: (d["start"], d["end"]))
        i = max(0, i - 1) if i else 0
        out.sort(key=lambda d: (d["start"], d["end"]))

    # 3) do dai toi thieu (chi muon them khi con cho trong truoc dong ke)
    for k, d in enumerate(out):
        if d["end"] - d["start"] < min_dur:
            room = out[k + 1]["start"] if k + 1 < len(out) else d["start"] + min_dur
            e = min(d["start"] + min_dur, room)
            if e > d["end"] + 1e-9:
                d["end"] = e
                st["stretched"] += 1

    # 4) lam tron ms; bao dam khong chong; bo dong qua ngan (< 0.05 s) neu khong con cach nao
    res = []
    for d in out:
        d["start"], d["end"] = round(d["start"], 3), round(d["end"], 3)
        if res and d["start"] < res[-1]["end"]:
            res[-1]["end"] = max(res[-1]["start"], d["start"])
        res.append(d)
    final = []
    for d in res:
        if d["end"] - d["start"] < 0.05:
            if final and final[-1]["end"] - final[-1]["start"] > 0.45:      # chu cua dong qua ngan duoc nhuong cho 0.1 s tu dong truoc
                final[-1]["end"] = round(final[-1]["end"] - 0.1, 3)
                d["start"] = round(final[-1]["end"], 3)
                d["end"] = round(d["start"] + 0.1, 3)
            else:
                st["dropped"] += 1
                continue
        final.append(d)
    st["total_out"] = len(final)
    return final, st


def overlaps(rows):
    """So cap dong lien nhau con chong gio (de test / bao cao)."""
    rs = sorted(rows, key=lambda r: (r["start"], r["end"]))
    return sum(1 for a, b in zip(rs, rs[1:]) if a["end"] > b["start"] + 0.0005)


def describe(st, dropped_ghost=0, cut_ghost=0):
    """Dong bao cao ngan gon (None neu khong chinh gi)."""
    parts = []
    if st.get("merged"):
        parts.append("gộp %d dòng trùng" % st["merged"])
    if st.get("trimmed"):
        parts.append("cắt bớt %d dòng đè lên dòng sau" % st["trimmed"])
    if st.get("shared"):
        parts.append("chia lại giờ %d cặp bắt đầu cùng lúc" % st["shared"])
    if dropped_ghost:
        parts.append("bỏ %d dòng «ma» chồng lên dòng có sẵn" % dropped_ghost)
    if cut_ghost:
        parts.append("cắt phần chồng của %d dòng quét lại" % cut_ghost)
    if st.get("stretched"):
        parts.append("kéo dài %d dòng quá ngắn" % st["stretched"])
    if st.get("dropped"):
        parts.append("bỏ %d dòng hỏng giờ" % st["dropped"])
    return ("Làm sạch giờ sub: " + ", ".join(parts) + ".") if parts else None


# ---------------------------------------------------------------- gop dong ngan thanh cau dai (chi cho «Lay sub» bang giong noi)
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
_STOP = re.compile(r"[.!?\u2026\u3002\uff01\uff1f][\"')\]]*$")


def _spaced(text):
    """Chu viet cach tung tu (Anh, Viet...) - khac chu Trung / Nhat / Han (dong ngan 16 ky tu la hop ly)."""
    letters = sum(c.isalpha() for c in text)
    return letters > 0 and len(_CJK.findall(text)) * 3 < letters


def regroup_phrases(rows, max_chars=42, max_gap=0.4, soft_gap=0.25, max_dur=7.0):
    """May chu CapCut / Jianying cat dong theo SO KY TU (mac dinh 15-16, dung cho tieng Trung) nen tieng Anh / Viet bi bam thanh cum 1-3 tu (~0.5 giay),
    dich xong rat roi. Ham nay noi cac dong LIEN NHAU thanh dong dai hon, chi khi:
      - khe hai dong <= max_gap giay (nghi giua cau thi giu nguyen), va dong gop khong qua max_chars ky tu / max_dur giay;
      - dong truoc chua ket thuc bang dau cham / hoi / than;
      - khe >= soft_gap giay thi chi gop tiep khi dong truoc con ngan (< 60% max_chars): cho nghi tu nhien thi ngat dong.
    Khong dong nao mat chu, khong doi gio bat dau cua dong dau nhom, gio ket thuc la cua dong cuoi nhom. Chu Trung / Nhat / Han giu nguyen.
    -> (rows moi, so dong da gop). Khong sua rows dau vao."""
    items = sorted((dict(r) for r in rows or []), key=lambda d: (d["start"], d["end"]))
    out, merged = [], 0
    for d in items:
        a = out[-1] if out else None
        if a is not None:
            gap = d["start"] - a["end"]
            ta, tb = str(a["text"]).strip(), str(d["text"]).strip()
            ok = (gap <= max_gap and _spaced(ta) and _spaced(tb) and not _STOP.search(ta)
                  and len(ta) + 1 + len(tb) <= max_chars and max(d["end"], a["end"]) - a["start"] <= max_dur
                  and (gap < soft_gap or len(ta) < 0.6 * max_chars))
            if ok:
                a["text"] = ta + " " + tb
                a["end"] = max(a["end"], d["end"])
                if "n" in a or "n" in d:
                    a["n"] = int(a.get("n", 1) or 1) + int(d.get("n", 1) or 1)
                if "conf" in a or "conf" in d:
                    a["conf"] = min(float(a.get("conf", 1.0) or 0), float(d.get("conf", 1.0) or 0))
                if not d.get("rescued"):
                    a.pop("rescued", None)
                merged += 1
                continue
        out.append(d)
    return out, merged
