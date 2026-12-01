# -*- coding: utf-8 -*-
"""Doi chieu cau tra loi cua AI voi DONG GOC - de ban dich khong bao gio bi ghi nham dong.

Van de: AI (nhat la Gemini web) doi khi tra ve [622] la ban dich cua dong 623 va nguoc lai, hoac gop / chia lai y giua hai dong.
So thu tu mot minh khong du de phat hien. Nen:
  1. Moi dong tra ve phai CHEP LAI vai chu dau cua chinh dong goc:   [622] 他说我们明天 ||| Anh ay noi ngay mai chung ta...
     Tool so khop phan chep do voi dong goc cua so 622. Khop -> ghi. Khong khop nhung khop dong khac trong lo (AI ghi sai nhan so) -> xep ve
     DUNG dong do. Khong khop dong nao -> KHONG ghi (se gui bu).
  2. Du co chep lai hay khong, moi ban dich con duoc kiem tra do hop ly (do dai so voi cau goc, so/ chu so trong cau goc), hai dong ke nhau bi
     dao cho thi doi lai khi co bang chung manh; dong nghi gop / cat y thi khong ghi ma gui bu rieng (kem ngu canh).
  3. Moc gio: moi dong gui di mang ca moc gio bat dau ("[622 00:21:34,120] ...") va AI tra lai ca so lan moc gio. Khong co phan chep thi so thu tu va
     moc gio phai KHOP NHAU (so noi dong A ma gio lai la cua dong B -> bo, khong doan); AI danh so lai tu 1 nhung gio dung -> xep theo gio.
     File ket qua luon lay moc gio GOC cua file theo dong da XAC NHAN, khong bao gio ghi moc gio AI tra ve."""
import difflib
import math
import re
import unicodedata

from .srtio import Matched, _unfence, _FENCE, match_reply, parse_blocks, strip_marker, ts_to_sec

ANCHOR_CJK, ANCHOR_LATIN = 4, 12              # so ky tu dau cua dong goc AI phai chep lai: chu Han / Nhat / Han (4 chu ~ 5 token) , chu Latin (12 ky tu ~ 3 token) -> ngan de tra loi KHONG cham
ANCHOR = ANCHOR_CJK
SEP = "|||"
_SEP = re.compile(r"\s*(?:\|\|\||｜｜｜)\s*")
_BR = re.compile(r"^\s*\[\s*(\d{1,6})(?:\s*[|,;·]?\s*(\d{1,3}:\d{1,2}(?::\d{1,2})?(?:[.,]\d{1,6})?))?\s*\]\s*(.*?)\s*$")
_ALT = re.compile(r"^\s*\(?(\d{1,6})\)?\s*[.:)\-–—]\s*(.+?)\s*$")
_CJK = re.compile(r"[㐀-鿿豈-﫿]")                         # chu Han
_KANA = re.compile(r"[぀-ヿㇰ-ㇿ가-힯ᄀ-ᇿ]")                # kana / hangul: ti le do dai khac han (nhieu tro tu, okurigana) -> khong kiem tra do dai
_WORD = re.compile(r"[^\W_]+")


# --------------------------------------------------------------------------- so khop phan chep
def norm(s):
    """Chuan hoa de so sanh: NFKC, khong phan biet hoa thuong, bo dau cau / khoang trang (chi giu chu + so)."""
    s = unicodedata.normalize("NFKC", s or "").casefold()
    return "".join(ch for ch in s if ch.isalnum())


def anchor(s, k=ANCHOR):
    return norm(s)[:k]


def anchor_len(lines):
    """Do dai phan chep cho mot lo: chu Han / Nhat / Han chiem da so thi ngan (4), con lai 12. Dung CHUNG cho luc soan tin nhan va luc doc ket qua."""
    cjk = other = 0
    for e in lines:
        t = unicodedata.normalize("NFKC", e["text"] or "")
        c = len(_CJK.findall(t)) + len(_KANA.findall(t))
        cjk += c
        other += len(_WORD.findall(_CJK.sub(" ", t)))
    return ANCHOR_CJK if cjk and cjk >= other else ANCHOR_LATIN


def echo_sim(e, a):
    """Do giong (0..1) giua phan AI chep lai 'e' va phan dau dong goc 'a' (da chuan hoa). So tren do dai ngan hon (AI co the chep thieu / thua)."""
    if not e or not a:
        return 0.0
    if len(a) >= len(e) >= 2 and a.startswith(e):   # AI chep dung nhung dau cau co dau cau / khoang trang ('啊 1,000' -> '啊 1,') nen sau khi bo chi con 2 ky tu: van la dau cau goc
        return 1.0
    n = min(len(e), len(a))
    if n < min(len(a), 3):                      # chep qua ngan de tin (tru dong goc von rat ngan)
        return 0.0
    return difflib.SequenceMatcher(None, e[:n], a[:n], autojunk=False).ratio()


def _row(n, rest, t=None):
    parts = _SEP.split(rest, 1)
    t = ts_to_sec(t) if t else None
    if len(parts) == 2:
        echo, tr = parts
        # AI hay chep CA nhan: '[753] [753] cau goc ||| [753] ban dich' -> go nhan o ca hai phia (nhan chi de doi chieu, khong vao ban dich)
        return {"n": n, "t": t, "echo": strip_marker(echo), "tr": strip_marker(tr)}
    return {"n": n, "t": t, "echo": None, "tr": strip_marker(rest)}


def parse_rows(text, drop_last=False):
    """Cau tra loi -> [{n, t (giay|None), echo|None, tr}] theo thu tu. Doc dong dang '[so mocgio] ...' / '[so] ...' (hoac '622. ...' neu khong co dong nao dang [so]).
    Dong khong co phan dich (de trong) bi bo qua. drop_last: bo dong cuoi (cau tra loi con dang viet)."""
    lines = [l for l in _unfence(text).split("\n") if l.strip() and not _FENCE.match(l)]
    if drop_last and lines:
        lines = lines[:-1]
    main, alt = [], []
    for l in lines:
        m = _BR.match(l)
        if m:
            main.append(_row(int(m.group(1)), m.group(3), m.group(2)))
            continue
        m = _ALT.match(l)
        if m:
            alt.append(_row(int(m.group(1)), m.group(2)))
    rows = main or alt
    return [r for r in rows if r["tr"]]


def _best_other(ech, k, anc, exact, prefer=None, alen=ANCHOR):
    """Dong NAO KHAC k trong lo co phan dau khop voi phan AI chep 'ech'? -> so dong hoac None (khong co / mo ho)."""
    cand = {}
    for m in exact.get(ech[:alen], ()):
        if m != k:
            cand[m] = 1.0
    if not cand:
        es = set(ech[:alen])
        for m, a in anc.items():
            if m != k and a and len(es & set(a)) >= min(2, len(a)):          # loc nhanh: it nhat 2 ky tu chung moi dang so khop ky hon
                s = echo_sim(ech, a)
                if s >= 0.85:
                    cand[m] = s
    if not cand:
        return None
    top = max(cand.values())
    best = [m for m, s in cand.items() if s >= top - 1e-9]
    if len(best) > 1:
        if len({anc[m] for m in best}) == 1:              # nhieu dong goc y het nhau: chon dong theo MOC GIO neu co, khong thi dong gan nhan AI ghi nhat
            if prefer in best:
                return prefer
            return min(best, key=lambda m: abs(m - k))
        return None
    second = max([s for m, s in cand.items() if m != best[0]] or [0.0])
    return best[0] if top - second >= 0.1 else None


def resolve(chunk, rows, lenient=False):
    """Xep cac dong tra ve vao dung dong goc bang BA khoa: so thu tu, moc gio, phan chep dau cau goc.
    -> Matched + moved{dong_dung: nhan_AI_ghi}, rejected[nhan], conflict[nhan], unverified[n], verified{n}, unreliable.
    Quy tac: phan chep (nam sat ban dich) quyet dinh khi co; khong co phan chep thi so thu tu + moc gio phai KHOP NHAU, mau thuan thi bo."""
    expect = {e["n"]: e for e in chunk}
    alen = anchor_len(chunk)
    anc = {n: anchor(e["text"], alen) for n, e in expect.items()}
    exact = {}
    for n, a in anc.items():
        if a:
            exact.setdefault(a, []).append(n)
    starts = {}
    for e in chunk:
        starts.setdefault(int(round(e["start"] * 1000)), []).append(e["n"])

    def line_at(t):
        if t is None:
            return None
        ms = int(round(t * 1000))
        for d in (0, -1, 1, -2, 2, -5, 5, -20, 20, -50, 50):
            c = starts.get(ms + d)
            if c and len(c) == 1:
                return c[0]
        return None

    res = Matched()
    res.moved, res.rejected, res.unverified, res.verified, res.unreliable = {}, [], [], set(), False
    plan = []                                                  # (kind, dong_dich_den, dong_AI_ghi, ban_dich, dong_theo_moc_gio, (gio_bat_dau, gio_ket_thuc) AI tra)
    for r in rows:
        k, tl = r["n"], line_at(r.get("t"))
        tt = (r.get("t"), r.get("end"))
        ech = norm(r["echo"]) if r["echo"] is not None else ""
        kin = k in expect
        if ech and kin and len(ech) < 2 and len(anc[k]) > 2:
            ech = ""                                           # chi con 1 ky tu (cau goc mo dau bang dau cau / khoang trang): qua ngan de doi chieu, dung so thu tu + moc gio
        if ech and (not kin or anc[k]):                       # co phan chep dung duoc
            own = echo_sim(ech, anc[k]) if kin else 0.0
            if own >= 0.75:
                plan.append(("own", k, k, r["tr"], tl, tt))
                continue
            m = _best_other(ech, k, anc, exact, prefer=tl, alen=alen)
            if m is not None:
                plan.append(("moved", m, k, r["tr"], tl, tt))
            elif kin and lenient:                              # lan gui bu: AI chep sai dau cau (so Han -> chu so, gian / phon the...) nhung khong khop dong nao khac -> tin so thu tu AI ghi
                plan.append(("num" if (tl is None or tl == k) else "conflict", k, k, r["tr"], tl, tt))
            elif kin:
                plan.append(("none", k, k, r["tr"], tl, tt))
            else:
                res.extra += 1
            continue
        if kin:                                                # khong co phan chep: so thu tu va moc gio phai khop nhau
            plan.append(("num" if (tl is None or tl == k or lenient) else "conflict", k, k, r["tr"], tl, tt))
        elif tl is not None:                                   # nhan so vo nghia (AI danh so lai tu 1...) nhung moc gio dung
            plan.append(("timed", tl, k, r["tr"], tl, tt))
        else:
            res.extra += 1
    judged = [p for p in plan if p[0] in ("own", "moved", "none")]
    if len(judged) >= 3 and sum(1 for p in judged if p[0] == "none") * 2 >= len(judged):
        res.unreliable = True                                  # AI khong chep dung phan dau cau goc o phan lon dong: khong tin viec chep, dung so thu tu + moc gio
        plan = [(("num" if (p[4] is None or p[4] == p[2]) else "conflict"), p[2], p[2], p[3], p[4], p[5]) if p[0] in ("none", "moved", "own") and p[2] in expect else p for p in plan]
    for kind in ("own", "num", "moved", "timed", "none", "conflict"):      # dong khop thang duoc uu tien, roi moi toi dong xep lai
        for _, tgt, k, tr, _tl, tt in [p for p in plan if p[0] == kind]:
            if kind == "none":
                if k not in res:
                    res.rejected.append(k)
                continue
            if kind == "conflict":
                if k not in res:
                    res.conflict.append(k)
                continue
            if tgt in res:
                res.dup += 1
                continue
            res[tgt] = tr
            if (tt[0] is not None and abs(tt[0] - expect[tgt]["start"]) > 0.06) or (tt[1] is not None and abs(tt[1] - expect[tgt]["end"]) > 0.06):
                res.altered.append(tgt)                       # AI tu y doi moc gio cua dong nay (bi bo qua: file luon dung moc gio GOC)
            if kind in ("num", "timed"):
                res.unverified.append(tgt)
                if kind == "timed":
                    res.moved[tgt] = k
            else:
                res.verified.add(tgt)
                if kind == "moved":
                    res.moved[tgt] = k
    res.rejected = [k for k in res.rejected if k not in res]
    res.conflict = [k for k in res.conflict if k not in res]
    return res


# --------------------------------------------------------------------------- do hop ly
def _units_src(s):
    s = unicodedata.normalize("NFKC", s or "")
    c = len(_CJK.findall(s))
    w = len(_WORD.findall(_CJK.sub(" ", s)))
    return c, w


def _src_kind(s):
    """('cjk', so chu Han) | ('latin', so tu) | None (khong du can cu: Nhat / Han / Thai, cau ngan...)."""
    if _KANA.search(unicodedata.normalize("NFKC", s or "")):
        return None
    c, w = _units_src(s)
    if c and c >= 0.7 * (c + w):
        return "cjk", c
    if not c and w >= 3:
        return "latin", w
    return None


_MU = {"cjk": 1.35, "latin": 1.2}


def _dev(kind, us, ut):
    if us <= 0 or ut <= 0:
        return 9.0
    return math.log(ut / (us * _MU[kind])) ** 2


# --- so viet bang CHU: ban dich co the viet "nam ngan quan" thay vi "5000 quan"; hai cach deu DUNG, khong duoc coi la mat so
_VI_DIGIT = {"không": 0, "một": 1, "mốt": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "lăm": 5, "sáu": 6, "bảy": 7, "bẩy": 7, "tám": 8, "chín": 9,
             "nhất": 1, "nhị": 2, "tam": 3, "tứ": 4, "ngũ": 5, "lục": 6, "thất": 7, "bát": 8, "cửu": 9}
_VI_TENS = {"mươi", "chục"}                                    # "hai mươi" = 20, "hai chuc" = 20
_VI_TEN = {"mười", "thập"}                                     # "muoi lam" = 15, "tam thap" = 30
_VI_HUND = {"trăm", "bách"}
_VI_SCALE = {"nghìn": 1000, "ngàn": 1000, "thiên": 1000, "vạn": 10000, "triệu": 10 ** 6, "tỷ": 10 ** 9, "tỉ": 10 ** 9}
_VI_SKIP = {"lẻ", "linh", "lẽ"}
_NUM_TOK = re.compile(r"\d{1,3}(?:[.,]\d{3})+(?!\d)|\d+|[^\W\d_]+")


def vi_numbers(text):
    """Cac SO co trong 'text', ke ca so viet bang chu tieng Viet / Han Viet: 'nam ngan' -> 5000, 'mot tram hai muoi' -> 120, '5.000' -> 5000, '5 nghin' -> 5000."""
    toks = _NUM_TOK.findall(unicodedata.normalize("NFC", text or "").casefold())
    vals, st = set(), None                                     # st = [total, section, cur, last_mult] | None

    def flush():
        nonlocal st
        if st is not None:
            vals.add(st[0] + st[1] + st[2])
            st = None

    for t in toks:
        lit = t[0].isdigit()
        if lit:
            v = int(re.sub(r"[.,]", "", t))
        elif t in _VI_DIGIT:
            v = _VI_DIGIT[t]
        elif t in _VI_TEN or t in _VI_TENS or t in _VI_HUND or t in _VI_SCALE or t in _VI_SKIP or t == "rưỡi":
            v = None
        else:
            flush()
            continue
        if v is not None:                                      # chu so / so viet bang so
            if st is not None and st[2]:                       # hai so lien tiep ("nam ba nguoi"): tach thanh hai so
                flush()
            st = st or [0, 0, 0, 0]
            st[2] = v
            continue
        if t in _VI_SKIP:
            continue
        if st is None:
            if t in _VI_TEN:                                   # "muoi" / "thap" dung mot minh = 10
                st = [0, 10, 0, 10]
            elif t in _VI_SCALE and t not in ("thiên",):       # "ngan quan" = 1000 quan (khong co so dung truoc)
                st = [_VI_SCALE[t], 0, 0, _VI_SCALE[t]]
            elif t in _VI_HUND:
                pass
            continue
        if t in _VI_TEN:
            if st[2]:                                          # "tam thap" = 30
                st[1] += st[2] * 10
                st[2] = 0
            else:
                st[1] += 10
            st[3] = 10
        elif t in _VI_TENS:
            st[1] += (st[2] or 1) * 10
            st[2] = 0
            st[3] = 10
        elif t in _VI_HUND:
            st[1] += (st[2] or 1) * 100
            st[2] = 0
            st[3] = 100
        elif t in _VI_SCALE:
            if t == "thiên" and not (st[1] or st[2]):
                flush()                                        # "thien ha" (thien = troi): khong phai so
                continue
            st[0] += ((st[1] + st[2]) or 1) * _VI_SCALE[t]
            st[1] = st[2] = 0
            st[3] = _VI_SCALE[t]
        elif t == "rưỡi":                                      # "mot ngan ruoi" = 1500, "hai tram ruoi" = 250
            st[0] += st[3] // 2
            flush()
    flush()
    return {v for v in vals if v > 0}


def _src_numbers(src):
    """Cac so >= 10 trong cau goc (bo gio 12:30 va so thap phan 3.5; 5,000 / 5.000 tinh la nam nghin)."""
    s = unicodedata.normalize("NFKC", src or "")
    s = re.sub(r"\d{1,2}:\d{2}(?::\d{2})?", " ", s)
    s = re.sub(r"(?<![\d.,])\d+[.,]\d{1,2}(?![\d])", " ", s)
    out = []
    for m in re.finditer(r"\d{1,3}(?:[.,]\d{3})+(?!\d)|\d+", s):
        v = int(re.sub(r"[.,]", "", m.group(0)))
        if v >= 10 and v not in out:
            out.append(v)
    return out


def implausible(src, tr, loose=False, check_numbers=True):
    """Ly do nghi ban dich 'tr' khong phai cua dong 'src' (gop / cat y / sai dong); '' neu hop ly. Chi bat truong hop RO RANG, de khong dich lai oan.
    loose=True: dong ke ben cung lo bi THIEU trong cau tra loi (dau hieu AI nuot dong ke vao day) -> nguong do dai chat hon.
    check_numbers=False: bo qua viec doi chieu so (dung cho lan gui bu: AI da tra loi lai ma van viet y nhu vay thi chap nhan, khong gui di gui lai)."""
    kind = _src_kind(src)
    ut = len(_WORD.findall(unicodedata.normalize("NFKC", tr or "")))
    if kind:
        k, us = kind
        div = len(set(norm(src)))
        if us >= ((6 if loose else 8) if k == "cjk" else (5 if loose else 6)) and div > 3:
            r = ut / float(us)
            if r > (2.6 if loose else 3.6) or r < (0.35 if k == "cjk" else 0.4):
                return "độ dài lệch quá xa câu gốc (gốc %d %s, dịch %d tiếng)" % (us, "chữ" if k == "cjk" else "từ", ut)
    if check_numbers:
        s_nums = _src_numbers(src)
        if s_nums:
            t_flat = re.sub(r"[\s,.]", "", unicodedata.normalize("NFKC", tr or ""))
            t_vals = vi_numbers(unicodedata.normalize("NFKC", tr or ""))
            lost = [v for v in s_nums if str(v) not in t_flat and v not in t_vals]
            if lost:
                return "thiếu số %s có trong câu gốc (không thấy cả dạng chữ số lẫn dạng viết bằng chữ)" % lost[0]
    return ""


def fix_swaps(chunk, res):
    """Hai dong KE NHAU bi dao noi dung (ke ca khi nhan + phan chep van dung): do dai ban dich khop cheo hon khop thang RAT NHIEU -> doi lai. -> [(a, b)].
    Chi doi khi bang chung manh (do lech cua cap goc >= 1.2 va cap doi <= 35% cua no) - cap do dai tuong tu nhau thi khong the biet nen khong dong vao."""
    expect = {e["n"]: e for e in chunk}
    done = []
    for a in sorted(res):
        b = a + 1
        if b not in res or a not in expect or b not in expect:
            continue
        ka, kb = _src_kind(expect[a]["text"]), _src_kind(expect[b]["text"])
        if not ka or not kb or ka[0] != kb[0] or ka[1] < 3 or kb[1] < 3:
            continue
        kind = ka[0]
        ta, tb = (len(_WORD.findall(res[a])), len(_WORD.findall(res[b])))
        orig = _dev(kind, ka[1], ta) + _dev(kind, kb[1], tb)
        swap = _dev(kind, ka[1], tb) + _dev(kind, kb[1], ta)
        if orig >= 1.2 and swap <= orig * 0.35:
            res[a], res[b] = res[b], res[a]
            done.append((a, b))
    return done


# --------------------------------------------------------------------------- cau tra loi hoan chinh
def read_reply(text, chunk, final=True, check_numbers=True, lenient=False):
    """Doc cau tra loi -> Matched {n: ban dich} CHI GOM cac dong da qua doi chieu, kem thong tin:
       moved{n: nhan AI ghi}  - dong da duoc xep lai dung cho nho phan chep
       rejected[nhan]         - AI chep lai cau goc nhung khong khop dong nao -> khong ghi
       suspect{n: ly do}      - GHI CHU: ban dich co do dai lech / khac so so voi cau goc - VAN ghi nhan (khong bao sot, khong gui bu)
       swapped[(a,b)]         - cap dong ke nhau da doi lai
       conflict[n]            - (kieu SRT) so thu tu noi dong nay nhung moc gio lai khop dong khac -> bo
       echo (bool)            - AI co chep lai cau goc hay khong; unreliable - co chep nhung phan lon khong khop (khong tin viec chep)"""
    if "-->" in (text or ""):                                  # tra loi dang khoi SRT (so + dong gio + loi): doi chieu bang so + moc gio
        rows = srt_rows(text, final)
    else:
        rows = parse_rows(text, drop_last=not final)
    echo = any(r["echo"] is not None for r in rows)
    if rows:
        res = resolve(chunk, rows, lenient=lenient)            # co/khong chep cau goc: luon doi chieu so + moc gio (+ phan chep neu co)
    else:
        res = match_reply(text, chunk, final=final)
        res.moved, res.rejected, res.verified, res.unreliable = {}, [], set(), False
        res.unverified = list(res)
    res.echo = echo
    for n in list(getattr(res, "conflict", ()) or ()):
        res.pop(n, None)
        if n in res.unverified:
            res.unverified.remove(n)
    res.swapped = fix_swaps(chunk, res)
    expect = {e["n"]: e for e in chunk}
    res.suspect, res.suspect_text = {}, {}
    present = set(res)
    for n in list(res):
        loose = ((n + 1) in expect and (n + 1) not in present) or ((n - 1) in expect and (n - 1) not in present)
        why = implausible(expect[n]["text"], res[n], loose=loose, check_numbers=check_numbers) if n in expect else ""
        if why:                                                # CHI GHI CHU: dong co ban dich tieng Viet thi van ghi nhan, khong to vang, khong gui bu (chi dong chua co chu Viet / con chu Trung moi bi bao sot)
            res.suspect[n] = why
    return res


def srt_rows(text, final=True):
    """Cau tra loi dang khoi SRT -> cac dong [{n (0 = khoi khong co so), t, end, echo=None, tr}] de dung chung bo doi chieu (so + moc gio)."""
    blocks = parse_blocks(text)
    if not final and blocks:
        blocks = blocks[:-1]
    return [{"n": b["num"] if b["num"] is not None else 0, "t": b["start"], "end": b["end"], "echo": None, "tr": strip_marker(b["body"])} for b in blocks if b["body"]]


def describe(res, tag, want_echo=True):
    """Cac dong nhat ky ngan gon ve nhung gi da xu ly o mot cau tra loi (de nguoi dung thay tool da lam gi). want_echo: lo nay co yeu cau AI chep lai cau goc."""
    out = []
    if getattr(res, "unreliable", False):
        out.append("  %s: AI không chép lại đầu câu gốc đúng yêu cầu ở phần lớn dòng → chỉ đối chiếu theo số thứ tự + độ dài" % tag)
    elif want_echo and not getattr(res, "echo", False) and len(res):
        out.append("  %s: AI không chép lại đầu câu gốc → chỉ đối chiếu theo số thứ tự + độ dài" % tag)
    mv = getattr(res, "moved", {})
    if mv:
        out.append("  %s: AI ghi sai số thứ tự ở %d dòng → đã xếp lại ĐÚNG dòng theo câu gốc (dòng đúng ← số AI ghi): %s" %
                   (tag, len(mv), ", ".join("%d←%d" % (n, k) for n, k in sorted(mv.items())[:12]) + (" …" if len(mv) > 12 else "")))
    rj = getattr(res, "rejected", [])
    if rj:
        out.append("  %s: %d dòng AI chép lại câu gốc KHÔNG khớp dòng nào → không ghi, sẽ gửi bù: %s" % (tag, len(rj), ", ".join(map(str, sorted(rj)[:15])) + (" …" if len(rj) > 15 else "")))
    sw = getattr(res, "swapped", [])
    if sw:
        out.append("  %s: %d cặp dòng liền kề bị AI đảo chỗ → đã đổi lại: %s" % (tag, len(sw), ", ".join("%d↔%d" % p for p in sw[:10])))
    cf = getattr(res, "conflict", ())
    if cf:
        out.append("  %s: %d khối có SỐ THỨ TỰ và MỐC GIỜ mâu thuẫn nhau (số nói dòng này, giờ lại khớp dòng khác) → bỏ, không đoán: %s" % (tag, len(cf), ", ".join(map(str, sorted(cf)[:15]))))
    return out
