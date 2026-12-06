"""Tu can audio NGAY TRONG Edit.

Ban dung gom: 1 video, cac doan giong (lop audio, moi cau 1 doan), co the kem chu (lop text = khung cua tung cau).
Doan giong dai hon khung cua no / de len cau sau -> keo cham hinh dung cho do, giong khong de len nhau.
Dung lai bo tinh cua tab Long tieng (local_align.plan), nen ket qua giong «Tao giong, tu can → Edit» / Tu can qua CapCut.
KHONG dung lai hinh: cho nao phai lam cham thi clip hinh duoc tach ra va ghi TOC DO (nhu CapCut dat toc do cho doan) -> tinh ra trong vai giay;
hinh chi duoc ma hoa mot lan luc bam Xuat MP4. Video goc khong bi sua.
"""
import copy
import json
import os
import re
import time
from pathlib import Path

import edit_render as R
import local_align
from align import US

PIECE_MAX = 40.          # doan audio dai hon (nhac, ca bai) khong coi la giong tung cau neu khong co dau 'cue'
PAIR_NEAR = 2.0          # chu va giong chi ghep neu bat dau lech nhau khong qua so giay nay


def voice_pieces(p):
    """[(chi so trong p['audio'], lop)] cac doan giong can can: neu co doan gan 'cue' (nhap tu thu muc Long tieng) thi chi lay no; khong thi lay moi doan ngan."""
    rows = list(enumerate(p.get("audio", [])))
    tagged = [(i, a) for i, a in rows if a.get("cue") is not None]
    if tagged:
        return tagged
    return [(i, a) for i, a in rows if float(a["end"]) - float(a["start"]) <= PIECE_MAX]


def apply_voice_all(p, fx="Không", semitones=0., gain=1., extra=(), pitch=None):
    """Ap bo loc giong, cao do, am luong (va cong tac 'doi cao do theo toc do' neu pitch khong phai None) cho moi doan giong va cac lop audio trong 'extra'.
    Khong dung toc do / moc thoi gian (moi doan giu toc do rieng). Tra ve so lop da doi."""
    idx = {i for i, _ in voice_pieces(p)} | set(extra)
    for i in idx:
        a = p["audio"][i]
        a["gain"] = float(gain)
        if pitch is not None:
            a["pitch"] = bool(pitch)
        if fx and fx != "Không":
            a["voice_fx"] = fx
        else:
            a.pop("voice_fx", None)
        if abs(float(semitones)) >= .01:
            a["semitones"] = round(float(semitones), 2)
        else:
            a.pop("semitones", None)
    return len(idx)


def cuts_to_clips(ff, cuts):
    """[(duong dan, bat dau, do dai giay)] -> clip cho hang Video cua Edit. Khong cat/ma hoa lai: chi ghi diem vao/ra, video goc khong doi.
    Canh vuot qua do dai video bi cat bot, canh ngan hon 0,05 giay bi bo. Moi file chi do 1 lan."""
    info, out = {}, []
    for path, start, length in cuts:
        path = os.fspath(path)
        if path not in info:
            info[path] = R.probe(ff, path)
            if not info[path]["size"]:
                raise ValueError("Không phải video: " + Path(path).name)
        mx = info[path]["dur"] or 3600.
        a = max(0., float(start))
        b = min(mx, a + max(0., float(length)))
        if b - a < .05:
            continue
        out.append(dict(path=path, **{"in": a, "out": b}, max=mx, audio=info[path]["audio"]))
    if not out:
        raise ValueError("Không có cảnh nào dùng được (đều ngoài độ dài video hoặc quá ngắn).")
    return out


def text_layers(p):
    return [(j, l) for j, l in enumerate(p.get("layers", [])) if l.get("kind") == "text"]


def pair(p, pieces):
    """{chi so audio: chi so lop chu}. Uu tien cung 'cue'; con lai ghep theo thu tu neu bang so luong, khong thi theo bat dau gan nhat."""
    texts = text_layers(p)
    out, used = {}, set()
    by_cue = {l["cue"]: j for j, l in texts if l.get("cue") is not None}
    for i, a in pieces:
        c = a.get("cue")
        if c is not None and c in by_cue and by_cue[c] not in used:
            out[i] = by_cue[c]
            used.add(by_cue[c])
    rest_p = sorted((float(a["start"]), i) for i, a in pieces if i not in out)
    rest_t = sorted((float(l["start"]), j) for j, l in texts if j not in used)
    if rest_p and len(rest_p) == len(rest_t):
        cand = [(i, j) for (_, i), (_, j) in zip(rest_p, rest_t)]
    else:
        cand, left = [], list(rest_t)
        for sp, i in rest_p:
            best = min(left, key=lambda t: abs(t[0] - sp), default=None)
            if best is not None:
                cand.append((i, best[1]))
                left.remove(best)
    for i, j in cand:
        if abs(float(p["audio"][i]["start"]) - float(p["layers"][j]["start"])) <= PAIR_NEAR:
            out[i] = j
    return out


def placements(p, pieces, pairing):
    rows = sorted(pieces, key=lambda t: (float(t[1]["start"]), t[0]))
    out = []
    for k, (i, a) in enumerate(rows):
        s = float(a["start"])
        d = float(a["end"]) - s
        if d <= .02:
            continue
        j = pairing.get(i)
        if j is not None:
            layer = p["layers"][j]
            e, text = float(layer["end"]), layer.get("text", "")
        else:
            nxt = float(rows[k + 1][1]["start"]) if k + 1 < len(rows) else s + d
            e, text = min(s + d, nxt), ""
        out.append(dict(n=i, start=s, end=max(e, s + .05), dur=d, text=text))
    return out


def remap_fn(items):
    """Moc thoi gian cu (giay, tinh tu dau clip) -> moc moi sau khi hinh bi keo cham."""
    pts, t_new = [(0., 0.)], 0.
    for a, b, speed in items:
        t_new += (b - a) / US / speed
        pts.append((b / US, t_new))

    def f(t):
        t = float(t)
        if t <= 0:
            return t
        for (s0, n0), (s1, n1) in zip(pts, pts[1:]):
            if t <= s1:
                return n0 + (t - s0) * ((n1 - n0) / (s1 - s0) if s1 > s0 else 1.)
        return pts[-1][1] + (t - pts[-1][0])
    return f


def describe(p):
    """Tom tat cho hop thoai xac nhan; nem ValueError (thong bao tieng Viet) neu chua can duoc."""
    clips = p.get("clips", [])
    if len(clips) != 1 or Path(clips[0]["path"]).suffix.lower() in R.PICTURE:
        raise ValueError("Tự căn cần đúng 1 clip video trên hàng Video (hiện có %d clip). Ghép hoặc xóa bớt clip rồi thử lại." % len(clips))
    pcs = voice_pieces(p)
    if not pcs:
        raise ValueError("Chưa có đoạn giọng nào để căn. Thêm âm thanh (mỗi câu một đoạn) hoặc dùng «Nhập giọng từng câu…» rồi thử lại.")
    pairing = pair(p, pcs)
    place = placements(p, pcs, pairing)
    if not place:
        raise ValueError("Các đoạn giọng quá ngắn để căn.")
    duration = R.amount(clips[0])
    late = [x for x in place if x["start"] >= duration - .03]
    if late:
        raise ValueError("Có %d đoạn giọng bắt đầu sau khi video kết thúc (giây %.1f, video dài %.1f giây). Kéo vào trong video hoặc xóa đoạn đó." % (len(late), late[0]["start"], duration))
    return dict(pieces=len(place), paired=sum(1 for x in place if x["n"] in pairing), duration=duration, place=place, pairing=pairing)


MIN_PIECE = .06      # doan hinh ngan hon (giay tren timeline) duoc gop vao doan ke ben: Edit khong nhan clip duoi 0,04 giay


def stretch_clips(clip, items, min_piece=MIN_PIECE):
    """Ke hoach lam cham local_align.plan()['items'] = [(a, b, toc do)] (micro giay TREN TIMELINE tinh tu dau clip, toc do <= 1: cham)
    -> danh sach clip hang Video: moi doan la mot clip cung tep nguon voi diem vao / ra va toc do rieng. Tong thoi luong tren timeline giu NGUYEN VEN
    (doan qua ngan gop vao doan ke ben, toc do tinh lai cho bu). clip co san toc do thi nhan them."""
    sp0 = R.clip_speed(clip)
    c_in = float(clip.get("in", 0))
    rows = [[c_in + a / US * sp0, c_in + b / US * sp0, (float(sp) * sp0)] for a, b, sp in items if b > a]
    if not rows:
        raise ValueError("Không có đoạn hình nào để căn.")
    tl = lambda r: (r[1] - r[0]) / r[2]
    merged = []
    for r in rows:
        if merged and (tl(r) < min_piece or tl(merged[-1]) < min_piece):
            m = merged[-1]
            total = tl(m) + tl(r)
            m[1] = r[1]
            m[2] = (m[1] - m[0]) / total
        else:
            merged.append(r)
    out = []
    for a, b, sp in merged:
        c = dict(clip, **{"in": round(a, 6), "out": round(b, 6)})
        if abs(sp - 1.) < .0005:
            c.pop("speed", None)
        else:
            c["speed"] = round(max(R.SPEED_MIN, min(R.SPEED_MAX, sp)), 6)
        out.append(c)
    return out


def align(p, ff, folder, min_speed=.1, late=0., progress=None, cancel=None):
    """-> (ban dung moi, bao cao). p khong bi sua. Chi dung file hinh moi khi that su phai keo cham."""
    progress = progress or (lambda pct, msg: None)
    cancel = cancel or (lambda: False)
    info = describe(p)
    clip = p["clips"][0]
    duration, c_in, place, pairing = info["duration"], float(clip.get("in", 0)), info["place"], info["pairing"]
    progress(3, "Đang tính chỗ cần làm chậm hình…")
    plan = local_align.plan(place, duration, min_speed, late)
    src = os.fspath(clip["path"])
    new = copy.deepcopy(p)
    if plan["stretched"]:
        if cancel():
            raise InterruptedError("Đã dừng căn.")
        new["clips"] = stretch_clips(clip, plan["items"])                  # chi ghi diem vao / ra + toc do tung doan: khong dung lai hinh
        progress(90, "Đang ghi tốc độ từng đoạn…")
    remap = remap_fn(plan["items"])
    ordered = sorted(place, key=lambda x: (x["start"], x["n"]))
    moved = set()
    for x, cue in zip(ordered, plan["cues"]):
        a = new["audio"][x["n"]]
        a["start"], a["end"] = plan["positions"][x["n"]], plan["positions"][x["n"]] + x["dur"]
        j = pairing.get(x["n"])
        if j is not None:
            new["layers"][j]["start"], new["layers"][j]["end"] = cue["start"], cue["end"]
            moved.add(j)
    for j, l in enumerate(new.get("layers", [])):
        if j not in moved:
            l["start"], l["end"] = remap(l["start"]), remap(l["end"])
    voice = {x["n"] for x in place}
    other = [a for i, a in enumerate(new.get("audio", [])) if i not in voice]
    return new, dict(pieces=len(place), paired=len(moved), stretched=plan["stretched"], pushed=plan["pushed"], old=duration, new=plan["duration"],
                     rendered=False, clips=len(new["clips"]), video=new["clips"][0]["path"], other_audio=len(other))


def load_pieces(folder):
    """Doc thu muc dau ra cua Long tieng (placements.json + clips/0001.mp3…) -> (lop audio, lop chu) de dat vao ban dung."""
    folder = Path(folder)
    meta = folder / "placements.json"
    if not meta.is_file():
        raise ValueError("Thư mục này không có placements.json. Chọn thư mục kết quả của tab Lồng tiếng (có tick «Mỗi câu 1 đoạn riêng»).")
    rows = json.loads(meta.read_text(encoding="utf8"))
    audio, texts = [], []
    for r in rows:
        f = folder / "clips" / (r.get("file") or "")
        if not r.get("file") or not f.is_file():
            continue
        audio.append(dict(kind="audio", path=str(f), start=float(r["pos"]), end=float(r["pos"]) + float(r["dur"]), raw=float(r["dur"]), gain=1., speed=1., pitch=False, cue=r["n"],
                          **({"label": " ".join(str(r["text"]).split())[:300]} if r.get("text") else {})))
        texts.append(dict(kind="text", text=r.get("text", ""), start=float(r["start"]), end=float(r["end"]), x=.5, y=.86, font="Be Vietnam Pro", font_file="@Be Vietnam Pro",
                          look=R.LOOKS[0], size=.048, cue=r["n"]))
    if not audio:
        raise ValueError("Không thấy file giọng từng câu trong clips/. Tạo lại với tick «Mỗi câu 1 đoạn riêng» (mục Chỉ xuất file audio).")
    return audio, texts
