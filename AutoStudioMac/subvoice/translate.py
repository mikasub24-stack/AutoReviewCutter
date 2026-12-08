# -*- coding: utf-8 -*-
"""Dich file .srt qua web (Gemini / ChatGPT / Claude / ...) hoac API.
- Chia lo theo 'so cau moi lan gui', gui song song nhieu tab / luong.
- Doc ket qua DAN trong luc AI dang viet va gui bang xem ngay (tung dong); dong thieu (nhat la dong chi 1 ky tu) duoc gui bu NGAY kem ngu canh.
- Bo nho tam theo (noi dung SRT + nguon dich): dung giua chung chay tiep duoc, dong ban da sua tay khong bi dich de.
- Ban dich luon ghi ra TEP RIENG ('<ten> <nguon> dich xong.srt'), khong bao gio dong vao tep goc."""
import hashlib, json, os, re, threading, time

from . import apis, drafts, store, webchat
from . import sites as sitelib
from .store import Cancelled, Fatal
from .srtio import srt_block, compact_lines, has_cjk, write_srt
from . import matching

FORMAT_RULE = ("ĐỊNH DẠNG TRẢ VỀ (bắt buộc): trả về đúng {k} khối phụ đề SRT bên dưới — mỗi khối gốc ↔ đúng 1 khối dịch, giữ nguyên số thứ tự và dòng thời gian "
               "của từng khối (không sửa một ký tự nào ở dòng thời gian), chỉ thay phần lời thoại bằng bản dịch tiếng Việt viết trên đúng 1 dòng. "
               "MỌI khối đều phải có bản dịch, kể cả khối chỉ có 1 ký tự hoặc 1 từ cảm thán "
               "(ví dụ 啊 → À, 嗯 → Ừm, 哦 → Ồ, 呃 → Ờ): không được bỏ khối, không để trống, không gộp hay tách khối. "
               "Đặt toàn bộ kết quả trong MỘT khối code duy nhất (```) và không viết thêm gì ngoài khối code đó.")

ECHO_RULE = ("Mỗi dòng trả về PHẢI có dạng:  [số] <{a} ký tự đầu của dòng gốc, chép NGUYÊN VĂN, không dịch, không sửa> ||| <bản dịch tiếng Việt>  "
             "(ví dụ: [7] 我不知道 ||| Tôi không biết). Số trong ngoặc vuông giữ NGUYÊN như dòng gốc (không đánh số lại); "
             "phần chép lại chỉ để tool đối chiếu đúng dòng nên phải là chữ của CHÍNH dòng có số đó; dòng gốc ngắn hơn {a} ký tự thì chép cả dòng. "
             "[số] chỉ viết MỘT lần ở đầu dòng: phần chép lại và phần bản dịch KHÔNG được ghi lại [số] hay mốc giờ (bản dịch chỉ là lời dịch thuần). ")

NOMERGE_RULE = ("Mỗi dòng gốc ↔ đúng 1 dòng dịch: chỉ dịch lời của ĐÚNG dòng đó, không chuyển ý sang dòng trước / sau, không gộp, không tách, không đổi thứ tự, "
                "không bỏ dòng, không để trống — kể cả dòng chỉ có 1 ký tự hoặc 1 từ cảm thán (啊 → À, 嗯 → Ừm, 哦 → Ồ, 呃 → Ờ…); "
                "câu chưa trọn ý ở cuối dòng thì cứ để dở theo đúng dòng đó. ")

LINES_RULE = ("ĐỊNH DẠNG TRẢ VỀ (bắt buộc): dưới đây là {k} dòng phụ đề, mỗi dòng có dạng [số] nội dung. Hãy trả về ĐÚNG {k} dòng, mỗi dòng dạng [số] bản dịch tiếng Việt "
              "(giữ nguyên số trong ngoặc vuông). " + NOMERGE_RULE +
              "Đặt toàn bộ kết quả trong MỘT khối code duy nhất (```) và không viết thêm gì ngoài khối code đó.")

LINES_RULE_ECHO = ("ĐỊNH DẠNG TRẢ VỀ (bắt buộc): dưới đây là {k} dòng phụ đề, mỗi dòng có dạng [số] nội dung. Hãy trả về ĐÚNG {k} dòng, giữ nguyên số trong ngoặc vuông. "
                   + ECHO_RULE + NOMERGE_RULE +
                   "Đặt toàn bộ kết quả trong MỘT khối code duy nhất (```) và không viết thêm gì ngoài khối code đó.")

SEND_FORMATS = [("lines", "Số + lời thoại (không gửi mốc giờ)"), ("srt", "Khối SRT đầy đủ (số + mốc giờ + lời thoại)")]

FIX_RULE = ("Dưới đây là {k} dòng phụ đề cần dịch, mỗi dòng có dạng [số] nội dung. Hãy trả về ĐÚNG {k} dòng, mỗi dòng dạng [số] bản dịch (giữ nguyên số trong ngoặc vuông). "
            "Dòng nào cũng phải có bản dịch, kể cả dòng chỉ có 1 ký tự hoặc 1 từ cảm thán (啊, 嗯, 哦, 呃…): dịch thành từ tương ứng trong tiếng Việt (À, Ừm, Ồ, Ờ…), "
            "không để trống, không để nguyên chữ gốc, không gộp dòng, không chuyển ý sang dòng khác — mỗi dòng chỉ dịch lời của chính nó. "
            "Đặt kết quả trong MỘT khối code duy nhất (```), không viết thêm gì ngoài khối code.")

FIX_RULE_ECHO = ("Dưới đây là {k} dòng phụ đề cần dịch, mỗi dòng có dạng [số] nội dung. Hãy trả về ĐÚNG {k} dòng, giữ nguyên số trong ngoặc vuông. "
                 + ECHO_RULE +
                 "Dòng nào cũng phải có bản dịch, kể cả dòng chỉ có 1 ký tự hoặc 1 từ cảm thán (啊, 嗯, 哦, 呃…): dịch thành từ tương ứng trong tiếng Việt (À, Ừm, Ồ, Ờ…), "
                 "không để trống, không để nguyên chữ gốc, không gộp dòng, không chuyển ý sang dòng khác — mỗi dòng chỉ dịch lời của chính nó. "
                 "Đặt kết quả trong MỘT khối code duy nhất (```), không viết thêm gì ngoài khối code.")

# tu cam than 1 ky tu: chi dung lam phuong an CUOI CUNG (danh dau canh bao) khi AI van khong tra ve
INTERJ = {"啊": "À", "阿": "A", "嗯": "Ừm", "哦": "Ồ", "噢": "Ồ", "呃": "Ờ", "额": "Ờ", "唉": "Haiz", "哎": "Ây", "诶": "Ế", "欸": "Ế", "哈": "Ha", "呵": "Ha",
          "嘿": "Này", "喂": "Này", "哼": "Hừ", "咦": "Ơ", "哇": "Ôi", "呀": "Ôi", "哟": "Ôi", "嗨": "Chà", "呸": "Phì", "啧": "Chậc", "咳": "Khụ", "嘻": "Hì", "嗷": "Gào"}
_PUNCT = {"！": "!", "？": "?", "。": ".", "，": ",", "…": "…", "、": ",", "～": "~", "；": ";", "：": ":"}


def rule_text(fmt="lines", k="N", echo=True, a=None):
    """echo=True: AI phai chep vai chu dau (4 chu Han / 12 ky tu Latin) cua dong goc truoc moi ban dich de tool doi chieu dung dong (chi kieu 'lines'; kieu 'srt' doi chieu bang so + moc gio)."""
    return (FORMAT_RULE if fmt == "srt" else (LINES_RULE_ECHO if echo else LINES_RULE)).format(k=k, a=a or matching.ANCHOR_CJK)


def build_message(prompt, chunk, fmt="lines", echo=True):
    """Noi dung gui cho AI. 'lines': '[so] loi thoai' (khong gui moc gio; echo=True: AI chep lai dau cau goc de tool doi chieu) ; 'srt': khoi SRT day du voi moc gio GOC.
    Du la kieu nao, file ket qua LUON dung moc gio goc cua file (xem srtio.write_srt)."""
    body = srt_block(chunk) if fmt == "srt" else compact_lines(chunk)
    return "%s\n\n---\n%s\n\n%s" % (prompt.strip(), rule_text(fmt, len(chunk), echo, matching.anchor_len(chunk)), body)


NOCJK_RULE = ("YÊU CẦU THÊM: bản dịch KHÔNG được còn bất kỳ chữ Hán / chữ Trung nào. Tên người, địa danh, chức danh, thuật ngữ… đều phải dịch nghĩa hoặc "
              "phiên âm sang chữ Việt (Hán Việt nếu hợp ngữ cảnh); câu nào trước đó bị bỏ sót chữ Trung thì dịch lại toàn bộ câu đó.")


def build_fix_message(prompt, lines, src_all, strict=False, echo=True):
    group = {e["n"] for e in lines}
    ctx = sorted({m for e in lines for m in range(e["n"] - 2, e["n"] + 3) if m in src_all and m not in group})[:40]
    parts = [prompt.strip(), "---", (FIX_RULE_ECHO if echo else FIX_RULE).format(k=len(lines), a=matching.anchor_len(lines))]
    if strict:
        parts.append(NOCJK_RULE)
    if ctx:
        parts.append("[NGỮ CẢNH — chỉ để hiểu nghĩa, KHÔNG dịch, KHÔNG trả về]\n" + compact_lines([{"n": m, "text": src_all[m]} for m in ctx]))
    parts.append("[CẦN DỊCH]\n" + compact_lines(lines))
    return "\n\n".join(parts)


VIET_RE = re.compile("[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]", re.I)


def has_viet(s):
    """Co chu cai rieng cua tieng Viet (ă â ê ô ơ ư đ + dau thanh)."""
    return bool(VIET_RE.search(s or ""))


def viet_done(s):
    """Dong 'goc' da la tieng Viet (mo nham ban dich do) -> coi nhu da dich, khong gui lai cho AI."""
    return has_viet(s) and not has_cjk(s)


def _good(src, tr):
    t = (tr or "").strip()
    if not t:
        return False
    s = (src or "").strip()
    if viet_done(s) and t == s:                          # dong goc da la tieng Viet va ban dich giu nguyen: dat
        return True
    if has_cjk(s) and has_cjk(t):                       # van con chu Trung trong ban dich
        return False
    if not has_cjk(s) and len(s) >= 20 and t == s and re.search(r"[A-Za-z]{4,}", s):      # con nguyen cau tieng nuoc ngoai
        return False
    return True


def pending_lines(entries, cache):
    """Cac dong chua dich xong (chua co ban dich dat). Dong trong / dong da sua tay khong tinh."""
    return [e for e in entries if not cache.is_done(e["n"])]


def _unmark(t):
    """Ban dich khong bao gio mang nhan '[so]' / '[so mocgio]' cua tool (xem srtio.strip_marker)."""
    from .srtio import strip_marker
    return strip_marker(t)


REFUSE_RE = re.compile(r"(against (my|our) (guidelines|policies)|can[’']?t (help|assist|comply|fulfill|do that)|cannot (help|assist|comply|fulfill)|unable to (help|assist|comply|fulfill)|"
                       r"i[’']?m sorry|i am sorry|not able to (help|assist)|không thể (giúp|hỗ trợ|thực hiện|đáp ứng|dịch)|xin lỗi|tôi không thể|rất tiếc)", re.I)
SPLIT_MIN, SPLIT_MAX = 1, 120           # lo bi tu choi: chia doi cho toi khi chi con 1 dong; toi da 120 lan gui them cho viec nay (het thi giu nguyen nhom con lai la 'bi tu choi')


def looks_refused(reply):
    """AI tra loi nhung khong co dong dich nao: lo i tu choi (\"Your request may go against my guidelines\", \"Xin loi, toi khong the…\") hoac tra loi qua ngan."""
    t = str(reply or "").strip()
    return bool(t) and (bool(REFUSE_RE.search(t)) or len(t) < 400)


def leftover(entries, cache):
    """Cac dong 'con sot' can dich lai rieng: ban dich van con chu Trung, chua co ban dich, hoac ban dich chua dat (giu nguyen chu nuoc ngoai...).
    Dong trong va dong ban da sua tay KHONG tinh (ban sua tay khong bao gio bi dich de).
    -> {"cjk": [n], "missing": [n], "bad": [n], "all": [n da sap xep]}"""
    cjk, missing, bad = [], [], []
    for e in entries:
        n = e["n"]
        if cache.blank(n) or n in cache.edited:
            continue
        t = cache.text(n)
        if not t.strip():
            missing.append(n)
        elif has_cjk(t):
            cjk.append(n)
        elif not cache.is_done(n):
            bad.append(n)
    return {"cjk": cjk, "missing": missing, "bad": bad, "all": sorted(cjk + missing + bad)}


def release(cache, ns):
    """Dong da duoc coi la 'dat' nhung ban dich van con chu Trung (nguon khong co chu Trung): chuyen thanh ban tam de duoc gui lai.
    Chu cu van duoc giu lam du phong - neu lan gui lai hong thi khong mat gi. Tra ve cac dong da chuyen."""
    moved = []
    with cache.lock:
        for n in ns:
            if n in cache.edited or n not in cache.tr:
                continue
            if has_cjk(cache.tr[n]) and cache.is_done(n):
                cache.part[n] = cache.tr.pop(n)
                moved.append(n)
    return moved


def merge_partial(entries, cache, other):
    """Nap mot ban dich DO (SRT da dich mot phan, cung moc gio voi tep goc) vao bo nho: dong nao trong ban do da la tieng Viet sach (khong con chu Trung) thi nhan,
    dong con chu Trung / trong thi bo qua (se duoc dich tiep). Khop theo so thu tu khi moc gio trung, khong thi theo moc gio bat dau.
    Dong ban da sua tay / dong da dat khong bi de. -> (so dong nhan, so dong bo qua)"""
    by_start = {}
    for e in entries:
        by_start.setdefault(round(e["start"] * 1000), e["n"])
    taken = skipped = 0
    for o in other:
        n = o["n"] if 1 <= o["n"] <= len(entries) and abs(entries[o["n"] - 1]["start"] - o["start"]) < 0.01 else by_start.get(round(o["start"] * 1000))
        if n is None or n not in cache.src or cache.blank(n) or n in cache.edited or cache.is_done(n):
            continue
        t = (o.get("text") or "").replace("\n", " ").strip()
        if not t or has_cjk(t) or not _good(cache.src[n], t):
            skipped += 1
            continue
        cache.put(n, t)
        taken += 1
    cache.save()
    return taken, skipped


def segments(entries, cache, size=250):
    """Gom cac dong chua dich thanh cac DOAN LIEN NHAU (khong gop cac cho roi nhau): moi doan = 'tu dong lo den dong hi', copy ca doan mot lan.
    Chi khi mot doan dai hon 'size' dong moi cat thanh nhieu phan de web khong bi qua tai (moi phan van ghi ro tu dong nao den dong nao).
    -> [{lo, hi, lines[entry], todo[n], cjk, part, parts}]"""
    todo = [e["n"] for e in pending_lines(entries, cache)]
    runs = []
    for n in todo:
        if runs and n == runs[-1][-1] + 1:
            runs[-1].append(n)
        else:
            runs.append([n])
    size = max(1, int(size))
    segs = []
    for run in runs:
        pieces = [run[i:i + size] for i in range(0, len(run), size)]
        for k, piece in enumerate(pieces, 1):
            lo, hi = piece[0], piece[-1]
            segs.append({"lo": lo, "hi": hi, "lines": entries[lo - 1:hi], "todo": piece, "part": k, "parts": len(pieces),
                         "cjk": sum(1 for n in piece if has_cjk(entries[n - 1]["text"]))})
    return segs


def all_segments(segs):
    """Gop MOI doan chua dich (ke ca cac cho roi nhau, nam xa nhau) thanh mot khoi de copy MOT LAN. So thu tu dong giu nguyen (khong danh so lai) nen dan ket qua ve
    van khop dung dong theo so. -> cung dang mot doan {lo, hi, lines, todo, cjk, part, parts, runs}; None neu khong con dong nao."""
    lines = [e for g in segs for e in g["lines"]]
    if not lines:
        return None
    todo = [n for g in segs for n in g["todo"]]
    return {"lo": todo[0], "hi": todo[-1], "lines": lines, "todo": todo, "part": 1, "parts": 1, "cjk": sum(g["cjk"] for g in segs),
            "runs": len({g["lo"] for g in segs if g["part"] == 1})}


def segment_text(seg, prompt="", fmt="srt", with_prompt=False, echo=False):
    """Noi dung copy cua mot doan: so thu tu + moc gio goc + loi thoai (fmt='srt') hoac chi '[so] loi thoai' (fmt='lines'); co the kem prompt + quy tac tra ve."""
    if with_prompt and prompt.strip():
        return build_message(prompt, seg["lines"], fmt, echo)
    return srt_block(seg["lines"]) if fmt == "srt" else compact_lines(seg["lines"])


good = _good


def interjection(src):
    """Dong chi la tu cam than 1-3 ky tu (vd '啊', '啊！', '嗯嗯') -> ban dich tu dien; None neu khong phai."""
    s = (src or "").strip()
    core = s.rstrip("".join(_PUNCT) + "!?.,~ ")
    if not core or len(core) > 3 or any(c not in INTERJ for c in core):
        return None
    words = [INTERJ[c] for c in core]
    out = " ".join([words[0]] + [w.lower() for w in words[1:]])
    return out + "".join(_PUNCT.get(c, c) for c in s[len(core):].strip())


# --------------------------------------------------------------------------- ten nguon dich / ten tep
def provider_label(cfg):
    if cfg.get("mode") == "api":
        k = cfg.get("api_kind", "gemini")
        base = {"openai": "gpt", "anthropic": "claude"}.get(k, k)
        return "%s api" % base
    k = cfg.get("site", "gemini")
    if k == "custom":
        host = re.sub(r"^https?://(www\.)?", "", (cfg.get("custom_url") or "").strip()).split("/")[0].split(":")[0]
        parts = [p for p in host.split(".") if p and p not in ("com", "vn", "net", "org", "io", "ai", "app", "chat")]
        return (parts[-1] if parts else "web") if host else "web"
    return {"chatgpt": "gpt"}.get(k, k)


def _safe(name):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip()


def out_path(src_path, label, complete=True, out_dir=""):
    """'p1.srt' + 'gemini' -> 'p1 gemini dịch xong.srt' (hoac 'dịch dở' neu con dong chua dich) NAM CANH tep SRT goc. Khong bao gio trung tep goc."""
    original = drafts.public_source(src_path)
    base = original.stem
    d = str(original.parent)            # LUON cung thu muc voi tep SRT goc (out_dir chi con de tuong thich, bi bo qua)
    if not os.access(d, os.W_OK):                              # thu muc goc chi doc (o dia khoa, Program Files...): moi phai chuyen cho khac
        d = os.path.join(store.DATA, "output")
    if complete:
        final = drafts.final_candidate(src_path, d)
        if final:
            return final
    name = _safe("%s %s %s.srt" % (base, label, "dịch xong" if complete else "dịch dở"))
    p = os.path.join(d, name)
    try:
        if os.path.exists(p) and os.path.samefile(p, src_path):
            p = os.path.join(d, _safe("%s %s %s (bản dịch).srt" % (base, label, "dịch xong" if complete else "dịch dở")))
    except Exception:
        pass
    return p


def remaining_path(src_path, label, out_dir=""):
    """'p1.srt' + 'gemini' -> 'p1 gemini còn lại.srt': CHI cac dong chua dich (de dua cho AI khac / dich tay roi 'Nap ban dich do'), nam canh ban 'dich do'."""
    p = out_path(src_path, label, complete=False, out_dir=out_dir)
    return os.path.join(os.path.dirname(p), _safe("%s %s còn lại.srt" % (os.path.splitext(os.path.basename(src_path))[0], label)))


def save_remaining(entries, cache, src_path, label, out_dir=""):
    """Ghi rieng cac dong CHUA dich (chu goc, giu so thu tu + moc gio goc) ra 'xxx con lai.srt'. Het dong thi xoa tep. -> (duong dan hoac None, so dong)."""
    p = remaining_path(src_path, label, out_dir)
    left = pending_lines(entries, cache)
    if not left:
        try:
            if os.path.exists(p) and not same_file(p, src_path):
                os.remove(p)
        except OSError:
            pass
        return None, 0
    if same_file(p, src_path):
        return None, len(left)
    rows = [{"start": e["start"], "end": e["end"], "ts": e.get("ts"), "idx": e.get("idx"), "text": e["text"], "keep_lines": True} for e in left]
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    write_srt(rows, p)
    return p, len(left)


def same_file(a, b):
    try:
        return os.path.abspath(a).lower() == os.path.abspath(b).lower() or (os.path.exists(a) and os.path.exists(b) and os.path.samefile(a, b))
    except Exception:
        return False


def save_output(entries, cache, src_path, label, out_dir="", path=None):
    """Ghi ban dich ra tep rieng. Tra ve (duong_dan, so_dong_thieu). Dong chua dich giu van ban goc. Co dong thieu -> '... dich do.srt'."""
    rows = []
    miss = 0
    for e in entries:
        t = cache.text(e["n"])
        if not t.strip():
            if not cache.blank(e["n"]):
                miss += 1
            t = e["text"]
        # moc gio + so thu tu = NGUYEN VAN tu file goc (ts, idx); chi phan loi thoai bi thay
        keep = t is e["text"]
        if e.get("tag"):                                  # the [Nam]/[Nu] da tach truoc khi dich (speakers.split_tags) -> gan lai dung dong, ca dong da dich lan dong giu chu goc
            try:
                import speakers
                had = bool(speakers.parse(t)[0])          # nguoi dung tu go the vao o dich -> khong them lan nua
            except ImportError:
                had = False
            if not had:
                t = "%s %s" % (e["tag"], t)
        rows.append({"start": e["start"], "end": e["end"], "ts": e.get("ts"), "idx": e.get("idx"), "text": t, "keep_lines": keep})
    managed = drafts.managed(src_path)
    if managed and entries:
        unfinished = set(leftover(entries, cache)["all"])
        unfinished.update(e["n"] for e,r in zip(entries,rows) if has_cjk(r["text"]))
        miss = max(miss,len(unfinished))
    incomplete_ocr = managed and not entries
    p = path or out_path(src_path, label, complete=(miss == 0 and not incomplete_ocr), out_dir=out_dir)
    if same_file(p, src_path):
        raise Fatal("Không lưu đè lên tệp gốc: %s" % src_path)
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    created = not os.path.lexists(p)
    write_srt(rows, p)
    if managed and not path and miss:
        drafts.remember_partial(src_path, p, created)
    if not path and (not managed or pending_lines(entries, cache)):
        try:
            remaining = remaining_path(src_path, label, out_dir)
            remaining_created = not os.path.lexists(remaining)
            saved_remaining, _ = save_remaining(entries, cache, src_path, label, out_dir)
            if managed:
                drafts.remember_partial(src_path, saved_remaining, remaining_created)
        except Exception as e:
            store.log("Không ghi được tệp phần còn lại: %s" % e)
    if not path and not managed and miss == 0 and not incomplete_ocr:                           # da xong: bo ban 'dich do' cu cung ten (neu co)
        old = out_path(src_path, label, complete=False, out_dir=out_dir)
        if old != p and os.path.exists(old) and not same_file(old, src_path):
            try:
                os.remove(old)
            except Exception:
                pass
    if not path and managed and miss == 0 and not incomplete_ocr:
        drafts.after_complete(src_path, p)
    return p, miss


# --------------------------------------------------------------------------- bo nho tam
# Ten nguon hay gap: cac tep nho cu (moi nguon mot tep) duoc gop vao bo nho chung o lan mo dau tien sau khi nang cap.
LEGACY_LABELS = ("gemini", "gpt", "claude", "deepseek", "copilot", "gemini api", "gpt api", "claude api", "deepseek api", "openrouter api", "groq api", "mistral api")


class Cache:
    """Ban dich theo (noi dung SRT [+ nguon dich]). Luu: dong dat ('tr'), dong sua tay ('edited'), ban chua dat ('part').
    share=True (trang Dich phu de): MOT bo nho chung cho moi nguon (Gemini / ChatGPT / Claude…) cua cung noi dung SRT, nen dich do dang roi doi AI
    hay de mai dich tiep thi chi dich phan con thieu, khong dich lai tu dau. share=False: moi nguon mot tep rieng (nhu truoc)."""

    def __init__(self, entries, label, share=False):
        self.label, self.share = label, bool(share)
        self.src = {e["n"]: e["text"] for e in entries}
        rows = [("%d|%.3f|%s\n" % (e["n"], e["start"], e["text"])).encode("utf-8") for e in entries]

        def digest(prefix):
            h = hashlib.sha1(prefix.encode("utf-8"))
            for r in rows:
                h.update(r)
            return h.hexdigest()[:20]
        os.makedirs(store.CACHE, exist_ok=True)
        self.legacy_path = os.path.join(store.CACHE, digest(label) + ".json")
        self.shared_path = os.path.join(store.CACHE, digest("~chung~") + ".json")
        self._digest = digest
        self.path = self.shared_path if self.share else self.legacy_path
        self.lock = threading.RLock()
        self.tr, self.edited, self.part = {}, set(), {}
        self.legacy_done = False
        self._last = 0.0
        self.load()

    def _read(self, path):
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            return None
        tr = {int(k): _unmark(v) for k, v in d.get("tr", {}).items() if int(k) in self.src}            # ban luu tu phien ban cu co the dinh nhan [so]
        edited = {int(k) for k in d.get("edited", []) if int(k) in self.src}
        part = {int(k): _unmark(v) for k, v in d.get("part", {}).items() if int(k) in self.src}
        return tr, edited, part, bool(d.get("legacy_done"))

    def _legacy_files(self):
        """Cac tep nho cu theo tung nguon cua cung noi dung SRT (da ton tai), cu truoc moi sau."""
        out = []
        for lb in dict.fromkeys(list(LEGACY_LABELS) + [self.label]):
            p = os.path.join(store.CACHE, self._digest(lb) + ".json")
            if os.path.isfile(p):
                try:
                    out.append((os.path.getmtime(p), p))
                except OSError:
                    pass
        return [p for _, p in sorted(out)]

    def load(self):
        got = self._read(self.path)
        if got:
            self.tr, self.edited, self.part, self.legacy_done = got
        if self.share and not self.legacy_done:                      # lan dau dung bo nho chung: gop cac tep rieng cua tung nguon (Gemini, GPT…) da co tu truoc
            merged = 0
            for p in self._legacy_files():
                g = self._read(p)
                if not g:
                    continue
                tr, edited, part, _ = g
                for n, t in tr.items():
                    if n in self.edited:
                        continue
                    if _good(self.src.get(n, ""), t) or n not in self.tr:
                        if self.tr.get(n) != t:
                            merged += 1
                        self.tr[n] = t
                self.edited |= edited
                for n, t in part.items():
                    if n not in self.tr and n not in self.part:
                        self.part[n] = t
            self.legacy_done = True
            if merged or got is None:
                self._after_load()
                self.save()
        self._after_load()

    def _after_load(self):
        if self.share:                                       # tep goc la ban dich do (mot phan da la tieng Viet): cac dong do coi nhu da dich, chi dich phan con tieng Trung
            for n, s_ in self.src.items():
                if n not in self.tr and n not in self.edited and not self.blank(n) and viet_done(s_):
                    self.tr[n] = s_.replace("\n", " ").strip()
        # Ban tam (to vang) tu cac phien ban cu: dong da co chu Viet sach (khong con chu Trung) thi nhan luon - truoc day bi giu tam chi vi 'nghi gop y / thieu so'.
        for n in [n for n, t in self.part.items() if n not in self.tr and n not in self.edited and _good(self.src.get(n, ""), t)]:
            self.tr[n] = self.part.pop(n)

    def save(self):
        with self.lock:
            data = {"v": 2, "label": self.label, "tr": {str(k): v for k, v in self.tr.items()}, "edited": sorted(self.edited),
                    "part": {str(k): v for k, v in self.part.items()}}
            if self.share:
                data["legacy_done"] = True
            try:
                tmp = self.path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False)
                os.replace(tmp, self.path)
            except Exception as e:
                store.log("Không lưu được bộ nhớ tạm: %s" % e)
            self._last = time.time()

    def save_soon(self, gap=3.0):
        if time.time() - self._last > gap:
            self.save()

    def blank(self, n):
        """Dong trong (khong co chu): giu nguyen, khong gui cho AI."""
        return not (self.src.get(n, "") or "").strip()

    def is_done(self, n):
        with self.lock:
            return self.blank(n) or n in self.edited or (n in self.tr and _good(self.src.get(n, ""), self.tr[n]))

    def put(self, n, text, edited=False):
        """Ghi ban dich dat. Dong da sua tay khong bi de (tru khi edited=True)."""
        with self.lock:
            if n in self.edited and not edited:
                return False
            self.tr[n] = _unmark(text)
            self.part.pop(n, None)
            if edited:
                self.edited.add(n)
            return True

    def put_part(self, n, text):
        with self.lock:
            if n not in self.edited and n not in self.tr:
                self.part[n] = _unmark(text)

    def drop(self, n):
        with self.lock:
            self.tr.pop(n, None)
            self.part.pop(n, None)
            self.edited.discard(n)

    def clear(self):
        """Xoa HET ban dich da nho cua tep nay (dong dat, dong sua tay, ban chua dat) va tep nho tren dia: lan dich sau bat dau lai tu dau.
        Bo nho chung: xoa luon cac tep rieng cu cua moi nguon (khong de lan sau gop lai) roi ghi tep trong danh dau da gop."""
        with self.lock:
            self.tr, self.edited, self.part = {}, set(), {}
            paths = [self.path, self.path + ".tmp", self.legacy_path]
            if self.share:
                paths += self._legacy_files() + [self.shared_path + ".tmp"]
            for p in paths:
                try:
                    os.remove(p)
                except OSError:
                    pass
            if self.share:
                self.legacy_done = True
                self.save()
            self._last = time.time()

    def text(self, n):
        with self.lock:
            return _unmark(self.tr.get(n) or self.part.get(n) or "")

    def status(self, n):
        with self.lock:
            if self.blank(n):
                return "blank"
            if n in self.edited:
                return "edit"
            if n in self.tr:
                return "ok" if _good(self.src.get(n, ""), self.tr[n]) else "warn"
            if n in self.part:
                return "warn"
            return ""


# --------------------------------------------------------------------------- noi dung chinh
def make_backend(cfg, log, cancel):
    if cfg.get("mode") == "api":
        k = cfg.get("api_kind", "gemini")
        r = apis.resolve(k, (cfg.get("api") or {}).get(k))
        return apis.Client(k, r["key"], r["base_url"], r["model"], cfg.get("temperature", ""), cfg.get("max_tokens", 16000), cfg.get("timeout", 420), log, cancel,
                           delay=cfg.get("delay", 0))
    site = sitelib.get(cfg.get("site", "gemini"), cfg.get("custom_url", ""))
    if not site.get("url"):
        raise Fatal("Chưa nhập địa chỉ trang web (mục 'Trang web' đang chọn 'Trang khác').")
    return webchat.WebChat(site, (cfg.get("site_models") or {}).get(site["key"], ""), guest=(cfg.get("access") == "guest"), hide=cfg.get("hide", False),
                           browser=cfg.get("browser", 0), log=log, cancel=cancel, close_browser=cfg.get("close_browser", False), gap=cfg.get("delay", 0),
                           reload_lines=cfg.get("reload_lines", webchat.RELOAD_LINES))


def translate(entries, prompt, cfg, cache, log=print, progress=lambda d, t: None, cancel=None, on_update=None, backend=None,
              targets=None, redo=False, keep_edited=True, fix_first=False):
    """Dich cac dong 'targets' (None = tat ca) chua co ban dich dat. redo=True: bo ban dich cu cua cac dong do dich lai (keep_edited: giu dong sua tay).
    fix_first=True ('dich lai cau con sot'): moi lo gui kem ngu canh + yeu cau khong de sot chu Trung; ban dich cu van duoc giu cho toi khi co ban moi dat.
    on_update({n: (van_ban, trang_thai)}) goi ngay khi co ket qua moi. Tra ve dict(done, total, missing[n], flagged[n])."""
    cancel = cancel or threading.Event()
    src = cache.src
    tset = set(targets) if targets is not None else set(src)
    changed = {}
    if redo:
        for n in sorted(tset):
            if keep_edited and n in cache.edited:
                continue
            if n in cache.tr or n in cache.part or n in cache.edited:
                cache.drop(n)
                changed[n] = ("", "")
        cache.save()
        if changed and on_update:
            on_update(changed)
    if fix_first:
        moved = release(cache, tset)
        if moved:
            cache.save()
            if on_update:
                on_update({n: (cache.text(n), "warn") for n in moved})
    kept = len([n for n in tset if n in cache.edited])
    if kept:
        log("Giữ nguyên %d dòng bạn đã sửa tay." % kept)

    def count():
        return sum(1 for n in tset if cache.is_done(n))
    total = len(tset)
    pending = [e for e in entries if e["n"] in tset and not cache.is_done(e["n"])]
    if total - len(pending) > 0 and pending:
        log("Đã có sẵn %d/%d dòng (tiếp tục phần còn lại)." % (total - len(pending), total))
    if total and not pending:
        log("Cả %d dòng đã có bản dịch nhớ từ lần trước nên không gửi gì cả. Muốn dịch lại từ đầu (kể cả bằng AI khác): bấm «Xóa Log» (xoá cả bản dịch đã nhớ) rồi bấm Dịch." % total)
    progress(count(), total)
    sus_text = {}                                            # dong AI co tra loi nhung nghi sai dong / gop y: KHONG ghi nhu ban dat, chi giu de to vang neu het cach
    refused, splits = set(), [0]                             # dong AI tu choi dich (da chia nho van bi chan) / so lan gui them de khoanh vung
    be = None
    if pending:
        be = backend or make_backend(cfg, log, cancel)
        batch = max(1, int(cfg.get("batch", 250)))
        tabs = max(1, int(cfg.get("tabs", 1)))
        timeout = max(30, int(cfg.get("timeout", 420)))
        retries = max(0, int(cfg.get("retries", 3)))
        send_fmt = "srt" if cfg.get("send_fmt", "lines") == "srt" else "lines"
        echo = bool(cfg.get("echo", True))                                   # AI chep lai dau cau goc de doi chieu (kieu gui "lines")
        fatal = []
        try:
            log("Đang kết nối…")
            be.start()
            size, last_gain = batch, None
            for rnd in range(retries + 1):
                pending = [e for e in entries if e["n"] in tset and not cache.is_done(e["n"]) and e["n"] not in refused]
                if not pending:
                    break
                if cancel.is_set():
                    raise Cancelled("Đã dừng")
                chunks = [pending[i:i + size] for i in range(0, len(pending), size)]
                log("%s: %d dòng còn lại → %d lô (≤%d dòng/lô), %d %s cùng lúc" % ("Lượt đầu" if rnd == 0 else "Thử lại lần %d" % rnd, len(pending), len(chunks), size,
                                                                              min(tabs, len(chunks)), "tab" if cfg.get("mode") != "api" else "luồng"))
                metas = [{"lines": c, "fix": fix_first, "seen": set(), "fmt": "lines" if fix_first else send_fmt} for c in chunks]
                texts = [build_fix_message(prompt, c, src, strict=True, echo=echo) if fix_first else build_message(prompt, c, send_fmt, echo) for c in chunks]
                before = count()
                fixed = set()
                pool, outstanding = [], [len(chunks)]                  # dong thieu gom lai, gui bu THEO LO (so cau/lo ban chon), khong gui le te

                def flush(force):
                    while pool and (len(pool) >= batch or force):
                        grp = pool[:batch]
                        del pool[:batch]
                        fixed.update(e["n"] for e in grp)
                        metas.append({"lines": grp, "fix": True, "seen": set(), "fmt": "lines"})
                        texts.append(build_fix_message(prompt, grp, src, strict=fix_first, echo=echo))

                def apply(lines, got, final):
                    out = {}
                    for n_, t_ in (getattr(got, "suspect_text", None) or {}).items():
                        sus_text[n_] = t_
                    for e in lines:
                        n = e["n"]
                        t = got.get(n)
                        if t is None:
                            continue
                        if _good(e["text"], t):
                            if (n not in cache.tr or cache.tr[n] != t) and cache.put(n, t):
                                out[n] = (t, "ok")
                        elif final and n not in cache.tr:
                            cache.put_part(n, t)
                            out[n] = (t, "warn")
                    if out:
                        cache.save_soon()
                        if on_update:
                            on_update(out)
                        progress(count(), total)
                    return out

                def on_partial(idx, text, metas=metas):
                    m = metas[idx]
                    apply(m["lines"], matching.read_reply(text, m["lines"], final=False, check_numbers=not m["fix"], lenient=m["fix"]), False)

                def on_done(idx, res, metas=metas, texts=texts, chunks=chunks):
                    m = metas[idx]
                    tag = m.get("tag") or ((("lô sót %d/%d" % (idx + 1, len(chunks))) if fix_first and idx < len(chunks) else ("bù %d dòng thiếu" % len(m["lines"]))) if m["fix"] else ("lô %d/%d" % (idx + 1, len(chunks))))
                    if isinstance(res, Exception):
                        log("  %s lỗi: %s" % (tag, res))
                        if isinstance(res, Fatal):
                            fatal.append(res)
                        if not m["fix"]:
                            outstanding[0] -= 1
                            flush(outstanding[0] <= 0)
                        return
                    got = matching.read_reply(res, m["lines"], final=True, check_numbers=not m["fix"], lenient=m["fix"])      # lần gửi bù: AI đã trả lời lại thì tin số thứ tự nó ghi (kể cả khi chép đầu câu gốc lệch chữ), khỏi gửi đi gửi lại
                    if getattr(res, "truncated", False) and got:
                        last = list(got)[-1]
                        got.pop(last)                                # khoi cuoi bi cat giua chung: khong tin
                        got.moved.pop(last, None)
                        log("  %s: câu trả lời bị cắt do hết giới hạn token — dòng cuối sẽ dịch lại (hãy giảm 'số câu mỗi lần gửi' hoặc tăng giới hạn token)" % tag)
                    if getattr(got, "altered", None):
                        log("  %s: AI tự đổi mốc giờ ở %d khối — bỏ qua, bản dịch vẫn dùng mốc giờ GỐC của file" % (tag, len(got.altered)))
                    if getattr(got, "extra", 0):
                        log("  %s: AI trả thừa %d khối không khớp dòng nào — bỏ qua" % (tag, got.extra))
                    for ln in matching.describe(got, tag, want_echo=(m["fmt"] != "srt" and echo)):
                        log(ln)
                    if not got and m["lines"] and looks_refused(res):                       # AI khong dich dong nao (hay noi 'trai huong dan'): chia doi lo de khoanh vung dong bi chan
                        if len(m["lines"]) > SPLIT_MIN and splits[0] < SPLIT_MAX:
                            half = len(m["lines"]) // 2
                            for part in (m["lines"][:half], m["lines"][half:]):
                                metas.append({"lines": part, "fix": m["fix"], "seen": set(), "fmt": m["fmt"], "tag": "chia nhỏ %d dòng" % len(part)})
                                texts.append(build_fix_message(prompt, part, src, strict=fix_first, echo=echo) if m["fix"] else build_message(prompt, part, m["fmt"], echo))
                            splits[0] += 2
                            if not m["fix"]:
                                outstanding[0] += 1                                          # 1 lo -> 2 lo con
                            log("  %s: AI không dịch dòng nào (có thể từ chối vì nội dung nhạy cảm) → chia đôi %d dòng, gửi lại từng nửa để tìm đúng dòng bị chặn" % (tag, len(m["lines"])))
                            return
                        refused.update(e["n"] for e in m["lines"])
                        log("  %s: AI từ chối dịch nhóm %d dòng này (dòng %s)" % (tag, len(m["lines"]), ", ".join(str(e["n"]) for e in m["lines"][:8])))
                    apply(m["lines"], got, True)
                    miss = [e for e in m["lines"] if not cache.is_done(e["n"])]
                    ok = len(m["lines"]) - len(miss)
                    log("  %s: nhận %d/%d dòng%s" % (tag, ok, len(m["lines"]), "" if not miss else " — thiếu %d dòng, gom lại gửi bù theo lô" % len(miss) if not m["fix"] else " — còn thiếu %d dòng" % len(miss)))
                    if not m["fix"]:
                        outstanding[0] -= 1
                        if miss and cfg.get("inline_fix", True):
                            pool.extend(e for e in miss if e["n"] not in fixed and e not in pool and e["n"] not in refused)
                        flush(outstanding[0] <= 0)

                be.ask_many(texts, tabs, timeout=timeout, on_done=on_done, on_partial=on_partial, weight=lambda i, metas=metas: len(metas[i]["lines"]))
                cache.save()
                if fatal:
                    raise fatal[0]
                gain = count() - before
                if rnd >= 1 and gain == 0:
                    log("Lượt này không thêm được dòng nào — dừng thử lại để khỏi tốn công vô ích.")
                    break
                if cfg.get("retry_shrink", False):                     # mac dinh GIU dung so cau/lo ban chon; bat tuy chon nay moi thu nho lo o lan thu lai
                    size = max(min(size, 30), size // 2)
        finally:
            cache.save()
            try:
                be.stop()
            except Exception:
                pass
    # ban dich nghi sai dong / gop y ma sau cac lan gui bu van chua co ban dat: giu lam ban TAM to vang de ban xem (khong coi la dich xong)
    out = {}
    for n, t in sus_text.items():
        if n in tset and not cache.is_done(n) and not cache.text(n):
            cache.put_part(n, t)
            out[n] = (t, "warn")
    if out:
        log("⚠ %d dòng AI có trả lời nhưng nghi sai dòng / gộp ý nên KHÔNG coi là đã dịch — đã giữ tạm, tô vàng để bạn xem lại: %s" % (len(out), sorted(out)[:20]))
        if on_update:
            on_update(out)
    # phuong an cuoi: tu cam than 1 ky tu van thieu -> dien tu dien, danh dau canh bao
    out = {}
    for e in entries:
        n = e["n"]
        if n in tset and not cache.is_done(n) and not cache.text(n):
            w = interjection(e["text"])
            if w:
                cache.put(n, w)                                  # chu Viet day du -> nhan luon (khong tô vàng, khong bao sot)
                out[n] = (w, "ok")
    if out:
        log("%d dòng chỉ là tiếng cảm thán AI không trả về — đã điền bằng từ điển: %s" % (len(out), sorted(out)[:20]))
        if on_update:
            on_update(out)
    cache.save()
    missing = [n for n in sorted(tset) if not cache.text(n) and not cache.blank(n)]
    flagged = [n for n in sorted(tset) if not cache.is_done(n)]
    if flagged:
        log("⚠ %d dòng chưa dịch sạch (%d dòng hoàn toàn thiếu). Xem các dòng tô vàng trong bảng." % (len(flagged), len(missing)))
    progress(count(), total)
    left = [n for n in sorted(tset) if not cache.is_done(n)]
    gone = [n for n in sorted(refused) if not cache.is_done(n)]
    if gone:
        log("⚠ %d dòng AI TỪ CHỐI dịch (thường do nội dung bạo lực / nhạy cảm): %s. Đổi sang AI khác (ChatGPT, Claude, DeepSeek…) rồi bấm «Dịch lại câu còn sót»: chỉ gửi đúng các dòng này, phần đã dịch được giữ nguyên."
            % (len(gone), ", ".join(str(n) for n in gone[:30]) + ("…" if len(gone) > 30 else "")))
    return {"done": count(), "total": total, "missing": missing, "flagged": flagged, "left": left, "left_cjk": sum(1 for n in left if has_cjk(src.get(n, ""))), "refused": gone}
