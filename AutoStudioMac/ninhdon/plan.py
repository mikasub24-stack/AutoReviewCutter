# -*- coding: utf-8 -*-
"""Ninh Don TTS - phan chia van ban thanh cac doan doc + ke hoach nghi (khong can thu vien AI, chay duoc o tien trinh chinh).
Logic giu nguyen tu Local TTS ban rieng."""
import os, re
from . import ennum as EN, textsplit as TS

# Nguon giong cua tab «Trinh doc van ban»: (khoa, ten hien thi)
SRC_VIENEU, SRC_MS, SRC_AZ = "vieneu", "ms", "az"
SOURCES = [(SRC_VIENEU, "Ninh Đôn · VieNeu (offline)"), (SRC_MS, "Microsoft online"), (SRC_AZ, "Azure TTS V1")]
ENGINES = ["VieNeu v3 Turbo – chất lượng cao (48 kHz)", "VieNeu v3 Nano – nhanh hơn, chất lượng thấp hơn"]
KEEP_TAGS = {"[cười]", "[thở dài]", "[hắng giọng]"}
TAG_PAUSE = re.compile(r"\[\s*(?:nghỉ|ngắt|nghi|pause|break)\s*([\d.,]+)\s*(?:s|giây)?\s*\]", re.I)
TAG_ANY = re.compile(r"\[[^\[\]]{1,30}\]")
BAD_FN = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
# giong co san (tep mau 8 giay nam trong ninhdon/ref, duoc chep sang thu muc du lieu o lan dau). Chi con Ninh Don; Adam / Tung Dang da bo (2.5.1)
DEFAULT_VOICES = {"Ninh Đôn": "ninh_don_ref.wav"}


def split_text(text, limit=320):
    """Cat van ban thanh cac doan <= limit ky tu, uu tien cat o cuoi cau / dau phay / dau cach (tieng Trung, Nhat: dau 。！？，、 khong can dau cach)."""
    text = re.sub(r"[ \t]+", " ", text.replace("\r", "")).strip()
    chunks, cur = [], ""
    for p in TS.split_sentences(text, soft=True):
        while len(p) > limit:
            if cur:
                chunks.append(cur)
                cur = ""
            head = p[:limit]
            cut = max([head.rfind(c) for c in ", " + TS.COMMA_WIDE + TS.SOFT_WIDE + TS.WIDE_END])
            if TS.wide_ratio(head) > 0.3 and cut < limit * 0.4:
                cut = -1                                         # chu Han / Nhat: khong co cho cat dep thi cat dung gioi han, tranh doan 2-3 chu
            cut = cut + 1 if cut > 0 else limit
            chunks.append(p[:cut].strip())
            p = p[cut:].strip()
        if len(cur) + len(p) + 1 > limit:
            if cur:
                chunks.append(cur)
            cur = p
        else:
            cur = TS.join(cur, p)
    if cur:
        chunks.append(cur)
    return chunks


def merge_short(ss, mn=10):
    """Gop cau qua ngan (vd 'Vang.') vao cau ke tiep. Cau Trung / Nhat ngan hon nhieu van la mot cau hop le (xem textsplit.min_len)."""
    out, carry = [], ""
    for x in ss:
        x = TS.join(carry, x) if carry else x
        if len(x) < TS.min_len(x, mn):
            carry = x
            continue
        out.append(x)
        carry = ""
    if carry:
        if out:
            out[-1] = TS.join(out[-1], carry)
        else:
            out.append(carry)
    return out


def _soft(text, comma):
    from textplan import soft_split                       # dung chung voi tab Chu -> giong (nap muon: plan.py khong keo them gi khi khong bat nghi o dau phay)
    return soft_split(text, comma)


def build_plan(text, sent_pause, para_pause, limit, keep_tags=True, en_numbers=False, comma_pause=0.0):
    """[('text', cau) | ('pause', giay)]: nghi sau moi cau, nghi dai hon khi xuong dong, [nghi Xs] theo y ban.
    keep_tags=False (giong Microsoft / Azure): bo het the cam xuc [cuoi] [tho dai]... vi dich vu do se doc thanh tieng thay vi dien cam xuc.
    en_numbers=True (giong VieNeu): cau TIENG ANH co so thi doi so sang chu tieng Anh truoc khi doc (2024 -> twenty twenty-four); cau khac giu nguyen.
    comma_pause > 0: moi doan con duoc tach tiep o dau phay / dau cau ben trong (ve du dai), doc rieng tung ve va nghi nhe giua cac ve (xem textplan.soft_split)."""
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
        val = TAG_ANY.sub(lambda m: m.group(0) if (keep_tags and m.group(0).lower() in KEEP_TAGS) else " ", val)
        for par in re.split(r"\n+", val):
            par = re.sub(r"[ \t]+", " ", par).strip()
            if not par:
                continue
            sents = merge_short(TS.split_sentences(par))
            for k, sn in enumerate(sents):
                if en_numbers:
                    sn = EN.to_words(sn)
                for ch in split_text(sn, TS.limit_for(sn, limit)):
                    for piece, wait in (_soft(ch, comma_pause) if comma_pause > 0 else [(ch, 0.0)]):
                        plan.append(("text", piece))
                        if wait > 0:
                            plan.append(("pause", wait))
                if k < len(sents) - 1:
                    pause(sent_pause)
            pause(para_pause)
    while plan and plan[-1][0] == "pause":
        plan.pop()
    return plan


def first_sentence_name(text, limit=60):
    t = re.sub(r"\s+", " ", TAG_ANY.sub(" ", text)).strip()
    sn = ""
    for x in TS.split_sentences(t):                                  # cau dau tien, neu ngan hon 6 ky tu (3 voi chu Han / Nhat) thi lay them cau sau
        sn = TS.join(sn, x)
        if len(sn) >= (3 if TS.wide_ratio(sn) > 0.3 else 6):
            break
    sn = BAD_FN.sub("", sn or t).strip(" .。！？｡…")
    if len(sn) > limit:
        sn = sn[:limit].rsplit(" ", 1)[0] if " " in sn[:limit] else sn[:limit]
    return sn.strip(" .。！？｡…")


def unique_base(folder, base):
    """Ten chua ton tai o bat ky duoi nao (wav/mp3/_speed.wav) -> khong bao gio ghi de bai cu."""
    b, k = base, 2
    while any(os.path.exists(os.path.join(folder, b + e)) for e in (".wav", ".mp3", "_speed.wav")):
        b = f"{base} ({k})"
        k += 1
    return b


def fmt_t(s):
    s = int(max(0, s))
    return f"{s // 3600}:{(s % 3600) // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"
