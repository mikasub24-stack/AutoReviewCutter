# -*- coding: utf-8 -*-
"""Chia van ban thanh cac doan ngan de gui CapCut + ke hoach nghi (giong tool Local TTS)."""
import os, re, time

TAG_PAUSE = re.compile(r"\[\s*(?:nghỉ|ngắt|nghi|pause|break)\s*([\d.,]+)\s*(?:s|giây)?\s*\]", re.I)
TAG_ANY = re.compile(r"\[[^\[\]]{1,30}\]")
BAD_FN = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def clean_line(s):
    s = re.sub(r"<[^>]{1,40}>", "", s)                    # <i> <b> <font ...>
    s = re.sub(r"\{\\[^}]*\}", "", s)                     # {\an8} (ASS)
    s = s.replace("​", "").replace("﻿", "")
    return re.sub(r"[ \t]+", " ", s).strip()


def split_text(text, limit=250):
    """Cat theo cau, gop den gioi han ky tu; cau qua dai cat o dau phay/khoang trang."""
    text = re.sub(r"[ \t]+", " ", text.replace("\r", "")).strip()
    parts = [p for p in re.split(r"(?<=[\.!\?…;:])\s+", text) if p.strip()]
    chunks, cur = [], ""
    for p in parts:
        while len(p) > limit:
            if cur:
                chunks.append(cur)
                cur = ""
            cut = max(p.rfind(",", 0, limit), p.rfind(" ", 0, limit))
            cut = cut + 1 if cut > 0 else limit
            chunks.append(p[:cut].strip())
            p = p[cut:].strip()
        if len(cur) + len(p) + 1 > limit:
            if cur:
                chunks.append(cur)
            cur = p
        else:
            cur = (cur + " " + p).strip()
    if cur:
        chunks.append(cur)
    return chunks


SOFT_BREAK = re.compile(r"([,;:.!?…]+[\"”’')\]]*)\s+")
SOFT_MIN = 14                                             # moi ve toi thieu (ky tu) khi tach o dau cau: ngan hon thi gop vao ve ke ben (giong khong bi cut)


def soft_split(text, comma, mn=SOFT_MIN):
    """Tach mot doan tai dau phay / cham phay / hai cham / dau ket cau BEN TRONG doan: [(ve, giay nghi sau ve)], ve cuoi nghi 0.
    Moi ve van GIU dau cau o cuoi (de giong doc xuong/giu giong dung kieu); ve nao ngan hon `mn` ky tu (hoac phan con lai ngan hon `mn`) thi khong tach.
    Nghi: phay = comma, ; : = 1.5 x comma, het cau (. ! ? …) = 2 x comma. comma <= 0 -> khong tach gi."""
    text = re.sub(r"\s+", " ", text or "").strip()
    if comma <= 0 or len(text) < 2 * mn:
        return [(text, 0.0)]
    out, start = [], 0
    for m in SOFT_BREAK.finditer(text):
        cut, nxt = m.end(1), m.end()
        if cut - start < mn or len(text) - nxt < mn or not speakable(text[nxt:]):
            continue
        mark = m.group(1)[0]
        out.append((text[start:cut], comma * (2.0 if mark in ".!?…" else 1.5 if mark in ";:" else 1.0)))
        start = nxt
    out.append((text[start:], 0.0))
    return [(t, w) for t, w in out if t.strip()] if len(out) > 1 else [(text, 0.0)]


def merge_short(ss, mn=10):
    out, carry = [], ""
    for x in ss:
        x = (carry + " " + x).strip() if carry else x
        if len(x) < mn:
            carry = x
            continue
        out.append(x)
        carry = ""
    if carry:
        if out:
            out[-1] += " " + carry
        else:
            out.append(carry)
    return out


def speakable(s):
    """Co it nhat 1 chu/so de doc (tranh gui '...' hay '-' len CapCut)."""
    return bool(re.search(r"\w", s, re.U))


def build_plan(text, sent_pause, para_pause, limit):
    """[('text', doan) | ('pause', giay)]: nghi sau moi cau, nghi dai hon khi xuong dong, [nghi Xs] theo y ban."""
    plan = []

    def pause(sec):
        if sec <= 0 or not plan:
            return
        if plan[-1][0] == "pause":
            plan[-1] = ("pause", plan[-1][1] + sec)
        else:
            plan.append(("pause", sec))

    pieces, pos = [], 0
    for m in TAG_PAUSE.finditer(text):
        pieces += [("t", text[pos:m.start()]), ("p", float(m.group(1).replace(",", ".")))]
        pos = m.end()
    pieces.append(("t", text[pos:]))
    for kind, val in pieces:
        if kind == "p":
            pause(val)
            continue
        val = TAG_ANY.sub(" ", val)
        for par in re.split(r"\n+", val):
            par = clean_line(par)
            if not par:
                continue
            sents = merge_short([x for x in re.split(r"(?<=[\.!\?…])\s+", par) if x.strip()])
            for k, sn in enumerate(sents):
                for ch in split_text(sn, limit):
                    if speakable(ch):
                        plan.append(("text", ch))
                if k < len(sents) - 1:
                    pause(sent_pause)
            pause(para_pause)
    while plan and plan[-1][0] == "pause":
        plan.pop()
    return plan


def first_sentence_name(text, limit=60):
    t = re.sub(r"\s+", " ", TAG_ANY.sub(" ", text)).strip()
    m = re.match(r"(.{6,}?[\.!\?…])(\s|$)", t)
    sn = BAD_FN.sub("", m.group(1) if m else t).strip(" .")
    if len(sn) > limit:
        sn = sn[:limit].rsplit(" ", 1)[0] if " " in sn[:limit] else sn[:limit]
    return sn.strip(" .")


def unique_base(folder, base, exts=(".wav", ".mp3", ".m4a")):
    """Ten chua ton tai o bat ky duoi nao -> khong bao gio ghi de ban cu."""
    b, k = base, 2
    while any(os.path.exists(os.path.join(folder, b + e)) for e in exts) or os.path.isdir(os.path.join(folder, b)):
        b = "%s (%d)" % (base, k)
        k += 1
    return b


def fmt_t(s):
    s = int(max(0, s))
    return "%d:%02d:%02d" % (s // 3600, (s % 3600) // 60, s % 60) if s >= 3600 else "%d:%02d" % (s // 60, s % 60)
