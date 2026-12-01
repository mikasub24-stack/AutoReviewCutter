# -*- coding: utf-8 -*-
"""SO -> CHU TIENG ANH cho cau tieng Anh doc bang VieNeu (model nay lam cho tieng Viet: so tran tro co the bi doc theo tieng Viet hoac doc sai).
Chi dong vao cau NHIN RA LA TIENG ANH (looks_english); cau tieng Viet / Trung giu nguyen. Khong import tkinter (test duoc ngay).

  2024 -> twenty twenty-four (nam)   1,250 -> one thousand two hundred fifty   3.5 -> three point five   50% -> fifty percent
  $5 -> five dollars   $3.50 -> three dollars fifty cents   $2 million -> two million dollars   1st -> first   3:30 -> three thirty
  dai so dai (>= 8 chu so, vd so dien thoai) -> doc tung chu so."""
import re

ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
        "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
SCALES = [(10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (10 ** 3, "thousand")]
ORD_IRR = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december",
          "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec"}
YEAR_PRE = {"in", "since", "by", "from", "until", "till", "during", "before", "after", "circa", "year", "of", "to", "through", "early", "late", "mid", "around", "about"} | MONTHS
YEAR_NEXT = {"was", "is", "saw", "marked", "will", "has", "had", "brought", "began", "ended", "became", "seemed", "looks", "looked"}
STOP = {"the", "and", "is", "are", "of", "to", "in", "that", "it", "for", "on", "with", "was", "we", "you", "i", "this", "be", "have", "has", "had", "not", "but", "they",
        "he", "she", "at", "as", "from", "by", "an", "or", "your", "our", "my", "his", "her", "their", "will", "would", "can", "could", "do", "does", "did", "what", "when",
        "which", "who", "there", "about", "so", "if", "just", "been", "were", "its", "than", "then", "also", "more", "all", "one", "new", "how", "why"}
_VI = re.compile("[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]", re.I)


def looks_english(text):
    """Cau nay co phai tieng Anh khong: khong co dau tieng Viet / chu CJK, va co it nhat 2 tu ngu phap tieng Anh chiem >= 20% so tu."""
    t = str(text or "")
    if _VI.search(t) or re.search(r"[⺀-鿿가-힯]", t):
        return False
    words = re.findall(r"[A-Za-z']+", t)
    if len(words) < 3:
        return False
    hit = sum(1 for w in words if w.lower() in STOP)
    return hit >= 2 and hit >= 0.2 * len(words)


def _under_1000(n):
    out = []
    if n >= 100:
        out.append(ONES[n // 100] + " hundred")
        n %= 100
        if n == 0:
            return " ".join(out)
    if n < 20:
        out.append(ONES[n])
    else:
        out.append(TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else ""))
    return " ".join(out)


def cardinal(n):
    """So nguyen >= 0 -> chu tieng Anh ('one thousand two hundred fifty')."""
    n = int(n)
    if n < 0:
        return "minus " + cardinal(-n)
    if n == 0:
        return "zero"
    parts = []
    for val, name in SCALES:
        if n >= val:
            parts.append(_under_1000(n // val) + " " + name)
            n %= val
    if n:
        parts.append(_under_1000(n))
    return " ".join(parts)


def ordinal(n):
    w = cardinal(n)
    head, sep, last = w.rpartition(" ")
    if "-" in last:
        a, _, b = last.partition("-")
        last, pre = b, (head + sep + a + "-")
    else:
        pre = head + sep
    if last in ORD_IRR:
        last = ORD_IRR[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last = last + "th"
    return pre + last


def year(n):
    """1100-2099 -> cach doc nam: 2024 'twenty twenty-four', 1999 'nineteen ninety-nine', 2005 'two thousand five', 1905 'nineteen oh five'."""
    n = int(n)
    if 2000 <= n <= 2009:
        return "two thousand" + (" " + ONES[n - 2000] if n > 2000 else "")
    a, b = divmod(n, 100)
    if b == 0:
        return cardinal(a) + " hundred"
    if b < 10:
        return cardinal(a) + " oh " + ONES[b]
    return cardinal(a) + " " + cardinal(b)


def digits(s):
    return " ".join(ONES[int(c)] for c in s if c.isdigit())


def _decimal(intpart, frac):
    return cardinal(int(intpart.replace(",", "") or 0)) + " point " + digits(frac)


_NUM = r"\d{1,3}(?:,\d{3})+|\d+"
_MONEY = re.compile(r"\$\s?(%s)(?:\.(\d{1,2}))?(?!\d)(\s*(?:thousand|million|billion|trillion)\b)?" % _NUM, re.I)
_PCT = re.compile(r"(%s)(?:\.(\d+))?\s?%%" % _NUM)
_ORD = re.compile(r"\b(\d+)(st|nd|rd|th)\b", re.I)
_TIME = re.compile(r"\b(\d{1,2}):(\d{2})\b(\s?(?:a\.?m\.?|p\.?m\.?))?", re.I)
_DEC = re.compile(r"(?<![\d.,])(%s)\.(\d+)(?![\d.])" % _NUM)
_DECADE = re.compile(r"\b(1[1-9]\d0|20\d0)s\b")
_INT = re.compile(r"(?<![\w.,])(%s)(?![\w])" % _NUM)


def _prev_word(s, i):
    m = re.search(r"([A-Za-z]+)[\s,(]*$", s[:i])
    return m.group(1).lower() if m else ""


def _next_word(s, j):
    m = re.match(r"\s*([A-Za-z]+)", s[j:])
    return m.group(1).lower() if m else ""


def to_words(text):
    """Doi cac so trong 1 cau TIENG ANH sang chu. Khong phai tieng Anh -> tra nguyen van."""
    if not looks_english(text) or not re.search(r"\d", text):
        return text
    s = text

    def money(m):
        whole = int(m.group(1).replace(",", ""))
        cents = m.group(2)
        scale = (m.group(3) or "").strip().lower()
        if scale:
            body = cardinal(whole) + (" point " + digits(cents) if cents else "") + " " + scale + " dollars"
            return body
        body = cardinal(whole) + (" dollar" if whole == 1 else " dollars")
        if cents:
            c = int(cents.ljust(2, "0"))
            if c:
                body += " " + cardinal(c) + (" cent" if c == 1 else " cents")
        return body
    s = _MONEY.sub(money, s)
    s = _PCT.sub(lambda m: (_decimal(m.group(1), m.group(2)) if m.group(2) else cardinal(int(m.group(1).replace(",", "")))) + " percent", s)
    s = _ORD.sub(lambda m: ordinal(int(m.group(1))), s)

    def tm(m):
        h, mi, ap = int(m.group(1)), int(m.group(2)), m.group(3)
        if h > 24 or mi > 59:
            return m.group(0)
        out = cardinal(h) + (" o'clock" if mi == 0 and not ap else (" oh " + ONES[mi] if mi < 10 and mi else (" " + cardinal(mi) if mi else "")))
        if ap:
            out += " " + ("A M" if ap.strip().lower().startswith("a") else "P M")
        return out
    s = _TIME.sub(tm, s)

    def decade(m):
        w = year(int(m.group(1)))
        return (w[:-1] + "ies") if w.endswith("y") else (w + "s")
    s = _DECADE.sub(decade, s)
    s = _DEC.sub(lambda m: _decimal(m.group(1), m.group(2)), s)

    def integer(m):
        raw = m.group(1)
        if "," not in raw and len(raw) >= 8:
            return digits(raw)                                          # so dien thoai / ma: doc tung so
        n = int(raw.replace(",", ""))
        if "," not in raw and len(raw) == 4 and 1100 <= n <= 2099:
            pw, nw = _prev_word(m.string, m.start()), _next_word(m.string, m.end())
            at_start = m.string[:m.start()].strip() == ""
            if pw in YEAR_PRE or (at_start and nw in YEAR_NEXT):
                return year(n)
        return cardinal(n)
    s = _INT.sub(integer, s)
    return re.sub(r"\s+", " ", s).strip()
