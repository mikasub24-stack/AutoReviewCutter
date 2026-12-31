# -*- coding: utf-8 -*-
"""Long tieng HAI NGUOI: the nguoi noi o DAU dong SRT -> giong rieng cho tung nguoi.

Cac cach viet duoc nhan (khong phan biet hoa thuong / dau tieng Viet), chi o dau dong SRT (co the co gach dau dong "- "):
    [Nam] Anh di dau day?        (Nam) ...        {Nam} ...        Nam: ...
    [Nữ] Em ve nha.              [Nu] ...         [Female] ...     [F] ...      [M] ...
The bi bo khoi chu truoc khi doc (cung bo khoi phu de). Dong khong co the dung "giong chinh".
Chu "Nam:" / "Nữ:" dung dau cau (co dau hai cham) cung duoc coi la the nguoi noi."""
import re, unicodedata

NAM, NU = "nam", "nu"
LABEL = {NAM: "Nam", NU: "Nữ"}
CLONE_PREFIX = "clone:"                                   # giong ★ (clone, VieNeu offline) duoc ghi la "clone:<ten>"; con lai la ma giong CapCut

_BRACKET_WORDS = {"nam": NAM, "male": NAM, "m": NAM, "man": NAM, "boy": NAM,
                  "nu": NU, "female": NU, "f": NU, "woman": NU, "girl": NU}
_COLON_WORDS = {"nam": NAM, "nu": NU, "male": NAM, "female": NU}
_OPEN, _CLOSE = r"[\[\(\{（【]", r"[\]\)\}）】]"
_TAG = re.compile(r"^[ \t]*(?:[-–—][ \t]*)?(?:" + _OPEN + r"[ \t]*(?P<b>[^\W\d_]{1,6})[ \t]*" + _CLOSE + r"|(?P<c>[^\W\d_]{2,6})[ \t]*[:：](?=\s|$))[ \t]*[:：]?[ \t]*", re.U)


def _fold(word):
    s = unicodedata.normalize("NFD", word.lower().replace("đ", "d"))
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


def _speaker_of(m):
    if m.group("b") is not None:
        return _BRACKET_WORDS.get(_fold(m.group("b")))
    return _COLON_WORDS.get(_fold(m.group("c")))


def parse(text):
    """-> (speaker | None, chu da bo the, so the thua bi bo). Chi the o dau moi dong; the dau tien quyet dinh nguoi noi cua ca dong SRT."""
    lines = str(text or "").replace("\r", "").split("\n")
    speaker, out, extra = None, [], 0
    for i, ln in enumerate(lines):
        m = _TAG.match(ln)
        who = _speaker_of(m) if m else None
        if who is None:
            out.append(ln)
            continue
        if speaker is None:
            speaker = who
        else:
            extra += 1
        out.append(ln[m.end():])
    clean = "\n".join(out).strip()
    return speaker, clean, extra


def prepare(cues):
    """cues: [{n,start,end,text}] -> (cues moi co 'speaker' (None / 'nam' / 'nu') va text da bo the, thong ke {nam, nu, none, mixed}). Khong sua cues goc."""
    stats = {NAM: 0, NU: 0, "none": 0, "mixed": 0}
    res = []
    for c in cues:
        who, clean, extra = parse(c.get("text", ""))
        d = dict(c)
        d["text"] = clean if who is not None else str(c.get("text", ""))
        d["speaker"] = who if clean else None                      # dong chi co the ('[Nam]', khong con chu) -> khong co nguoi noi (se bao 'khong co chu de doc')
        stats[d["speaker"] or "none"] += 1
        if extra:
            stats["mixed"] += 1
        res.append(d)
    return res, stats


def has_tags(cues):
    return any(parse(c.get("text", ""))[0] for c in cues)


def is_clone(spec):
    return isinstance(spec, str) and spec.startswith(CLONE_PREFIX)


def clone_name(spec):
    return spec[len(CLONE_PREFIX):] if is_clone(spec) else ""


# Giong CapCut khong ghi male / female trong ma: tra theo ma.
_SEX_CODES = (("hoaimy", "Nữ"), ("namminh", "Nam"), ("1d5bb0smbpb10gx6iqeu", "Nam"), ("uesxro0nlf1bj93j2hvt", "Nam"), ("bv421_vivn", "Nữ"), ("bv074", "Nữ"), ("bv075", "Nam"), ("bv560", "Nam"), ("bv562", "Nữ"))
_SEX_WORDS = (("Nữ", {"nữ", "cô", "chị", "bà", "gái", "nàng", "mẹ"}), ("Nam", {"nam", "anh", "chàng", "chú", "ông", "trai", "cậu"}))
SEX_CHOICES = ("Tất cả", "Nam", "Nữ")


def voice_sex(code, name=""):
    """'Nam' / 'Nữ' / '' cua mot giong, theo ma (…_female_… / …_male_…), roi theo ten."""
    low = str(code or "").lower()
    if "female" in low:
        return "Nữ"
    if "male" in low:
        return "Nam"
    for key, sex in _SEX_CODES:
        if key in low:
            return sex
    words = set(re.findall(r"\w+", str(name or "").lower()))
    return next((sex for sex, keys in _SEX_WORDS if words & keys), "")


def voices_of_sex(labels, sexes, want):
    """Loc danh sach giong theo o Nam / Nu. Giong ★ clone (cua nguoi dung) luon hien."""
    if want not in ("Nam", "Nữ"):
        return list(labels)
    return [x for x in labels if x.startswith("★") or sexes.get(x) == want]


def spec_of_clone(name):
    return CLONE_PREFIX + name


def voices_for(cues, main, voices=None):
    """-> danh sach giong (ma giong CapCut hoac 'clone:<ten>') cho tung dong: nguoi noi co giong rieng thi dung, con lai dung giong chinh."""
    voices = voices or {}
    return [voices.get(c.get("speaker")) or main for c in cues]


def summary(stats):
    t = stats or {}
    s = "%d dòng [Nam], %d dòng [Nữ], %d dòng không gắn thẻ (giọng chính)" % (t.get(NAM, 0), t.get(NU, 0), t.get("none", 0))
    if t.get("mixed"):
        s += "; %d dòng có hai người nói trong cùng một mốc SRT (đọc bằng giọng người đầu)" % t["mixed"]
    return s

_ODD = re.compile(r"^[ \t]*(?:[-–—][ \t]*)?" + _OPEN + r"([^\]\)\}）】\n]{1,24})" + _CLOSE, re.U)
_ODD_WORDS = {"nam", "nu", "male", "female", "man", "woman", "boy", "girl", "nguoi", "speaker", "nhan", "vat"}


def leftover(cues):
    """Cac dong (so thu tu `n`) con the NGUOI NOI viet la o dau dong ('[Nam 1]', '[Nam - Hung]', '[Nu tre]') ma prepare() khong nhan ra -> se bi DOC THANH TIENG.
    Chi coi la the khi trong ngoac co tu chi nguoi noi (nam / nu / male / female / nguoi / speaker...); '(cuoi)', '[Tieng dong cua]' khong tinh."""
    out = []
    for c in cues:
        for ln in str(c.get("text", "")).replace("\r", "").split("\n"):
            m = _ODD.match(ln)
            if m and any(w in _ODD_WORDS for w in re.findall(r"[a-z]+", _fold(m.group(1)))):
                out.append(c.get("n"))
                break
    return out


def split_tags(entries):
    """Truoc khi DICH: tach the [Nam]/[Nu] dau dong ra khoi loi thoai -> e['text'] sach (AI khong thay the, khong dich, khong lam rot), e['tag'] = '[Nam]' / '[Nữ]'.
    Khi luu ban dich, translate.save_output gan lai dung the vao dung dong. Dong co 2 nguoi noi (nhieu 'the' trong 1 dong) hoac chi co the khong co chu -> de nguyen.
    Sua tai cho, tra ve so dong da tach the."""
    n = 0
    for e in entries:
        who, clean, extra = parse(e.get("text", ""))
        if who and not extra and clean.strip():
            e["tag"] = "[%s]" % LABEL[who]
            e["text"] = clean
            n += 1
    return n

