# -*- coding: utf-8 -*-
"""✨ Tự dựng trong Edit (2.6.30): giọng TTS + video gốc -> bản dựng hoàn chỉnh, sửa tiếp được bằng tay.

Phần KHÔNG có giao diện (kiểm thử được không cần Tk):
- find_inputs(p): lấy giọng (các lớp audio không phải nhạc nền) và video gốc (hàng Video) đang có trong Edit.
- voice_file(...): nhiều đoạn giọng -> một file giọng liền theo đúng vị trí trên timeline (để SmartCut nghe một lần).
- analyze(...): chạy SmartCut «Cắt theo lời review» (nghe giọng, hiểu từng đoạn video, chọn cảnh khớp lời).
- build(...): từ kết quả SmartCut -> hàng Video (cảnh nối liền, lấp đầy khung, phóng chậm / giật zoom đầu cảnh),
  giọng gốc giữ nguyên, tắt tiếng video gốc, phụ đề ngắn kiểu Shorts (không tràn mép khung dọc), nhạc nền miễn bản quyền.
Không có tiếng chuyển cảnh (Tâm, 23/12: «bỏ phần tiếng chuyển cảnh»).
Nút và hiệu ứng con trỏ kéo clip lên timeline: edit_autoedit_ui.py."""
import os, re, copy, hashlib
from pathlib import Path

import edit_render as core
import edit_timeline as TLm

FRAMES = (("Dọc 9:16 (Shorts / TikTok / Reels)", "1080 × 1920"), ("Ngang 16:9 (YouTube)", "1920 × 1080"),
          ("Vuông 1:1", "1080 × 1080"), ("Giữ khung đang chọn", None))
PACES = (("Nhanh (cảnh ~2,3 giây)", "fast"), ("Vừa (cảnh ~2,9 giây)", "mid"), ("Chậm (cảnh ~3,6 giây)", "slow"))
MOTIONS = (("Mạnh (giật zoom mỗi cảnh)", "strong"), ("Vừa (phóng chậm + giật zoom xen kẽ)", "mid"), ("Nhẹ (chỉ phóng chậm)", "soft"), ("Không", "off"))
CAPTION_FONT = "Montserrat ExtraBold"
DATA = os.path.join(os.path.expanduser("~"), "SmartCutData")
END_PUNCT = re.compile(r"[.!?…;:,]$")
EMPH = re.compile(r"\d|!")


# ------------------------------------------------------------------ đầu vào
def is_video(path):
    return Path(str(path)).suffix.lower() not in core.PICTURE


def find_inputs(p):
    """(các lớp giọng, các video gốc). Giọng = lớp audio không phải nhạc nền; video = tệp trên hàng Video (mỗi tệp một lần, theo thứ tự xuất hiện)."""
    voices = [a for a in p.get("audio", []) if TLm.audio_role(a) != "bgm"]
    vids = []
    for c in p.get("clips", []):
        if c.get("gap") or not c.get("path") or not is_video(c["path"]):
            continue
        if c["path"] not in vids:
            vids.append(c["path"])
    return voices, vids


def plain_voice(voices):
    """Một đoạn giọng nguyên file, bắt đầu từ 0, không đổi tốc độ / hiệu ứng: SmartCut nghe thẳng file gốc (dùng lại bộ nhớ đệm)."""
    if len(voices) != 1:
        return None
    a = voices[0]
    if abs(float(a.get("start", 0))) > .01 or abs(float(a.get("speed", 1) or 1) - 1) > .001:
        return None
    if a.get("voice_fx") not in (None, "", "Không") or a.get("semitones") or a.get("fade_in") or a.get("fade_out"):
        return None
    if float(a.get("in", 0) or 0) > .01 or abs(float(a["end"]) - float(a.get("raw", a["end"]))) > .05:
        return None
    return a["path"]


def voice_file(ff, voices, folder=DATA, run=None):
    """Các đoạn giọng -> MỘT file giọng (wav) đặt đúng vị trí trên timeline, bắt đầu từ giây 0 của bản dựng."""
    if not voices:
        raise ValueError("Chưa có giọng: thêm file giọng TTS vào Edit (＋ Lớp → Thêm âm thanh) rồi bấm lại ✨ Tự dựng.")
    direct = plain_voice(voices)
    if direct:
        return direct
    os.makedirs(folder, exist_ok=True)
    sig = hashlib.md5(repr([(a["path"], a.get("start"), a.get("end"), a.get("speed"), a.get("in"), a.get("voice_fx"), a.get("semitones"),
                             os.path.getmtime(a["path"]) if os.path.exists(a["path"]) else 0) for a in voices]).encode()).hexdigest()[:12]
    dst = os.path.join(folder, "tudung_giong_%s.wav" % sig)
    if os.path.isfile(dst) and os.path.getsize(dst) > 1000:
        return dst
    cmd = [ff, "-hide_banner", "-nostdin", "-y", "-loglevel", "error"]
    f, tags = [], []
    for j, a in enumerate(voices):
        st = max(0., float(a.get("start", 0)))
        te = max(.01, float(a["end"]) - st)
        cmd += ["-i", a["path"]]
        f.append(f"[{j}:a]{core.voice_filters(a)},atrim=duration={te:.6f},asetpts=PTS-STARTPTS,adelay={round(st * 1000)}:all=1[v{j}]")
        tags.append(f"[v{j}]")
    f.append("".join(tags) + (f"amix=inputs={len(tags)}:normalize=0:duration=longest[out]" if len(tags) > 1 else "anull[out]"))
    cmd += ["-filter_complex", ";".join(f), "-map", "[out]", "-ac", "2", "-ar", "44100", dst]
    r = run(cmd) if run else core.shell(cmd[0], cmd[1:])
    if getattr(r, "returncode", 0) != 0 or not os.path.isfile(dst):
        err = getattr(r, "stderr", b"") or b""
        raise RuntimeError("Không ghép được các đoạn giọng: " + (err.decode("utf-8", "ignore") if isinstance(err, bytes) else str(err))[-300:])
    return dst


# ------------------------------------------------------------------ SmartCut
def session_for(voice, videos, pace="fast", model="medium", lang="vi"):
    from smartcut import pipeline
    S = pipeline.Session()
    S.files, S.audios = list(videos), [voice]
    c = S.cfg
    c.update(rhythm="phrase", pace=pace, model=model, lang=lang, trim=False,           # giọng TTS: giữ nguyên thời gian (không cắt khoảng lặng) để khớp đúng timeline
             use_src=True, neural=True, vis_on=True, avoid_head=True, fill=True, floor=3.0, gap=15.0, Lmax=4.0,
             ppl_on=True, ppl_strict=False, main_on=False, keep_order=False, cameo=False, cameo_every=0.0)
    return S


def analyze(S, log, progress, cancel, transcribe=None):
    """Nghe + hiểu video (0..85 %) rồi chọn cảnh (85..100 %)."""
    kw = {"transcribe": transcribe} if transcribe else {}
    S.analyze(log, lambda f: progress(.85 * f), cancel, **kw)
    if cancel():
        raise InterruptedError("Đã dừng.")
    log("Đang chọn cảnh khớp từng câu…")
    info = S.select(lambda f: progress(.85 + .15 * f), cancel)
    return info


# ------------------------------------------------------------------ dựng
def fill_zoom(src_wh, W, H):
    """Hệ số phóng để hình lấp kín khung (không viền đen) — cùng công thức nút «Lấp đầy khung»."""
    if not src_wh or not src_wh[0] or not src_wh[1]:
        return 1.
    asp, fa = src_wh[0] / src_wh[1], W / H
    return max(asp / fa, fa / asp) if abs(asp - fa) > .01 else 1.


def motion_for(n, k, style, changed):
    """(push, punch) cho cảnh thứ n: phóng chậm vào / ra xen kẽ, giật zoom ở cảnh mới (đổi video hoặc theo nhịp)."""
    if style == "off":
        return 0., 0.
    push = (.085 if n % 2 == 0 else -.07) if style != "soft" else (.05 if n % 2 == 0 else -.04)
    punch = 0.
    if n > 0 and style == "strong":
        punch = .14 if changed or n % 3 == 0 else .09
    elif n > 0 and style == "mid" and (changed or n % 2 == 1):
        punch = .11
    return push, punch


def lay_clips(S, probe, W, H, motion="mid"):
    """Cảnh SmartCut (vị trí t, độ dài l trong giọng) -> clip hàng Video NỐI LIỀN đúng khớp giọng (cảnh sau bắt đầu đúng lúc lời của nó bắt đầu)."""
    cl = sorted(S.clips, key=lambda c: c["t"])
    if not cl:
        raise ValueError("SmartCut chưa chọn được cảnh nào.")
    info, out = {}, []
    total = float(S.total or (cl[-1]["t"] + cl[-1]["l"]))
    prev_v = None
    for n, c in enumerate(cl):
        path = S.files[c["v"]]
        if path not in info:
            info[path] = probe(path)
        mx = float(info[path].get("dur") or 3600.)
        t0 = float(c["t"]) if n else 0.
        t1 = float(cl[n + 1]["t"]) if n + 1 < len(cl) else max(total, float(c["t"]) + float(c["l"]))
        want = max(.1, t1 - t0)
        a = max(0., float(c["start"]))
        if a + want > mx:                                  # cảnh sát cuối video: lùi điểm vào để đủ dài (giữ hàng Video liền, khớp giọng)
            a = max(0., mx - want)
        b = min(mx, a + want)
        rec = dict(path=path, **{"in": round(a, 3), "out": round(b, 3)}, max=mx, audio=bool(info[path].get("audio")))
        z = fill_zoom(info[path].get("size"), W, H)
        if z > 1.001:
            rec["zoom"] = round(z, 4)
        push, punch = motion_for(n, c.get("k", n), motion, prev_v is not None and c["v"] != prev_v)
        if abs(push) > .001:
            rec["push"] = round(push, 3)
        if abs(punch) > .001:
            rec["punch"] = round(punch, 3)
        rec["auto"] = True                                 # đánh dấu clip do Tự dựng đặt (không ảnh hưởng xuất)
        out.append(rec)
        prev_v = c["v"]
    return out


def words_of(S):
    w = [x for x in (S.words or []) if str(x.get("w", "")).strip()]
    if w:
        return sorted(w, key=lambda x: x["s"])
    from smartcut import story
    return sorted(story.words_from_sents(S.sents), key=lambda x: x["s"])


def caption_chunks(words, max_words=4, max_len=1.9, total=None):
    """Mốc từng từ -> dòng phụ đề ngắn kiểu Shorts (2–4 từ, ngắt ở dấu câu / chỗ ngừng), nối liền nhau để chữ không nhấp nháy."""
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        text = str(w["w"]).strip()
        span = float(w["e"]) - float(cur[0]["s"])
        pause = nxt is not None and float(nxt["s"]) - float(w["e"]) > .35
        hard = nxt is None or END_PUNCT.search(text) or pause
        soft = len(cur) >= max_words or span >= max_len
        if soft and not hard and END_PUNCT.search(str(nxt["w"]).strip()) and len(cur) <= max_words and float(nxt["e"]) - float(cur[0]["s"]) < max_len + .8:
            continue                                       # từ sau kết thúc cụm (có dấu câu): gộp vào dòng này, không để một từ đứng lẻ
        if hard or soft:
            out.append(dict(text=" ".join(str(x["w"]).strip() for x in cur), start=float(cur[0]["s"]), end=float(w["e"])))
            cur = []
    for a, b in zip(out, out[1:]):                         # kéo dài tới câu sau nếu cách nhau ít (chữ không chớp tắt giữa hai dòng)
        if b["start"] - a["end"] < .45:
            a["end"] = b["start"]
        else:
            a["end"] = min(b["start"], a["end"] + .25)
    if out:
        out[-1]["end"] = min(float(total), out[-1]["end"] + .4) if total else out[-1]["end"] + .4
    clean = []
    for c in out:
        t = re.sub(r"\s+", " ", c["text"]).strip().strip(",;:")
        if t and c["end"] - c["start"] >= .12:
            clean.append(dict(text=t, start=round(c["start"], 3), end=round(c["end"], 3)))
    return clean


def caption_style(W, H):
    """Cỡ chữ (theo chiều cao khung), độ rộng ngắt dòng (theo chiều ngang), vị trí: khung dọc chữ nằm trên vùng nút của TikTok / Shorts."""
    if H > W * 1.2:
        return dict(size=.05, wrap_width=.86, y=.70, words=3)
    if abs(H - W) <= W * .2:
        return dict(size=.06, wrap_width=.86, y=.80, words=4)
    return dict(size=.07, wrap_width=.80, y=.84, words=4)


def caption_layers(cues, W, H):
    st = caption_style(W, H)
    out = []
    for c in cues:
        look = "Vàng nổi" if EMPH.search(c["text"]) else core.LOOKS[0]          # câu có số / dấu chấm than: chữ vàng
        out.append(dict(kind="text", text=c["text"], start=c["start"], end=c["end"], x=core.SUB_X, y=st["y"], font=CAPTION_FONT, font_file="@" + CAPTION_FONT,
                        look=look, size=st["size"], wrap_width=st["wrap_width"], outline_1080=5, sub=True, auto=True,
                        anim_in="Bật nảy", anim_dur_in=.22))
    return out


def build(S, size_key, probe, voices, opts=None, bgm_path=None, bgm_dur=None):
    """Bản dựng mới (dict giống Edit.p, chỉ các khóa cần thay) + báo cáo."""
    opts = dict(opts or {})
    W, H = core.SIZES[size_key]
    clips = lay_clips(S, probe, W, H, opts.get("motion", "mid"))
    total = sum(core.amount(c) for c in clips)
    audio = [copy.deepcopy(a) for a in voices]
    for a in audio:
        a.setdefault("role", "voice")
    if bgm_path and bgm_dur:
        audio += TLm.bgm_layers(bgm_path, bgm_dur, total, opts.get("bgm_vol", .1))
    layers = []
    cues = []
    if opts.get("subs", True):
        cues = caption_chunks(words_of(S), caption_style(W, H)["words"], total=total)
        layers = caption_layers(cues, W, H)
    rep = dict(clips=len(clips), videos=len({c["path"] for c in clips}), total=total, captions=len(cues), bgm=bool(bgm_path),
               missing=int(getattr(S, "info", {}).get("missing") or 0))
    return dict(size=size_key, clips=clips, audio=audio, layers=layers, source_gain=0.), rep
