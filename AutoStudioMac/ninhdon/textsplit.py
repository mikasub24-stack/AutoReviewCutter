# -*- coding: utf-8 -*-
"""Chia cau / chia doan cho moi ngon ngu: Viet, Anh, Phap, Duc... (cau cach nhau bang dau cach) va Trung, Nhat, Han, Thai, A Rap, Hindi...
Chu Han / Nhat khong co dau cach giua cac cau (「你好。我是…」) nen phai tach NGAY SAU dau cau toan chieu (。！？) chu khong doi khoang trang.
Dau cham cau ASCII (. ! ? ...) van chi tach khi sau no la khoang trang / het cau / chu Han, nen «3.5», «a.b», «example.com» khong bi cat doi."""

ASCII_END = ".!?…"                               # tach khi sau no la khoang trang / het cau / chu CJK
WIDE_END = "。！？｡．।॥؟۔።။។៕"                    # tach ngay (Trung/Nhat toan chieu, Hindi danda, A Rap «؟», Myanmar, Khmer, Ethiopia)
SOFT_ASCII = ";:"                               # nua cau (dung khi cat cau qua dai)
SOFT_WIDE = "；：؛"
COMMA_WIDE = "，、､،"
CLOSERS = "\"'”’」』）)]】》〕›»"                    # ngoac / nhay dong dinh vao cau truoc: 「你好。」 «Go.»


def is_wide(ch):
    """Chu Han / kana / Hangul / ky tu toan chieu: khong dung dau cach de ngan tu hay cau."""
    cp = ord(ch)
    return (0x2E80 <= cp <= 0x9FFF or 0xAC00 <= cp <= 0xD7AF or 0xF900 <= cp <= 0xFAFF or 0xFF00 <= cp <= 0xFFEF
            or 0x1100 <= cp <= 0x11FF or 0x20000 <= cp <= 0x2FA1F)


def wide_ratio(text):
    """Ti le (0..1) ky tu khong-khoang-trang la chu Han / Nhat / Han. > 0.3 thi coi la van ban CJK (cau ngan hon, khong noi bang dau cach)."""
    n = w = 0
    for ch in text:
        if not ch.isspace():
            n += 1
            if is_wide(ch):
                w += 1
    return w / n if n else 0.0


def join(a, b):
    """Noi hai doan: dau cach o giua, tru khi ranh gioi la chu CJK (khong chen dau cach vao giua cau tieng Trung / Nhat)."""
    if not a:
        return b
    if not b:
        return a
    return a + b if (is_wide(a[-1]) or is_wide(b[0])) else a + " " + b


ABBR = {"dr", "mr", "mrs", "ms", "prof", "mt", "vs", "e.g", "i.e"}          # viet tat tieng Anh: dau cham sau chung KHONG ket thuc cau ("Dr. Smith", "e.g. this")


def _abbr_dot(text, i):
    """text[i] la dau '.' dung ngay sau mot chu viet tat tieng Anh (nguyen tu, khong dinh vao chu khac)?"""
    k = i
    while k > 0 and (text[k - 1].isalpha() or text[k - 1] == "."):
        k -= 1
    w = text[k:i].lower()
    return w in ABBR and text[k].isalpha()


def _split(text, ws_marks, any_marks):
    out, n, i, start = [], len(text), 0, 0
    while i < n:
        if text[i] in ws_marks or text[i] in any_marks:
            j, force = i, False
            while j < n and (text[j] in ws_marks or text[j] in any_marks):
                force = force or text[j] in any_marks
                j += 1
            if j == i + 1 and text[i] == "." and _abbr_dot(text, i):        # "Dr. Smith": khong tach
                i = j
                continue
            while j < n and text[j] in CLOSERS:
                j += 1
            if force or j >= n or text[j].isspace() or is_wide(text[j]):
                seg = text[start:j].strip()
                if seg:
                    out.append(seg)
                while j < n and text[j].isspace():
                    j += 1
                start = j
            i = j
        else:
            i += 1
    tail = text[start:].strip()
    if tail:
        out.append(tail)
    return out


def split_sentences(text, soft=False):
    """Tach thanh cac cau. soft=True: tach them o dau ; : (de cat cau dai thanh doan nho)."""
    return _split(text, ASCII_END + (SOFT_ASCII if soft else ""), WIDE_END + (SOFT_WIDE if soft else ""))


def split_clauses(text):
    """Tach theo dau phay (, 、 ， ،): moi doan giu dau phay o cuoi. Dau phay ASCII chi tach khi sau no la khoang trang."""
    return _split(text, ",", COMMA_WIDE)


def min_len(text, mn):
    """Do dai toi thieu cua mot cau de doc rieng: chu Han / Nhat mang nhieu y hon nen ngan hon nhieu (vd «好。» van la mot cau)."""
    return max(2, round(mn * 0.4)) if wide_ratio(text) > 0.3 else mn


def limit_for(text, limit):
    """Gioi han ky tu moi doan: van ban CJK ~ 0.4 lan (1 chu Han ~ 2-3 am tiet)."""
    return max(30, int(limit * 0.4)) if wide_ratio(text) > 0.3 else limit
