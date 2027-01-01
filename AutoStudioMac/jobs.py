# -*- coding: utf-8 -*-
"""Hai viec chinh: (1) van ban -> 1 file audio, (2) tep SRT -> audio khop moc thoi gian (kem tung cau)."""
import json, os, re, time
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
import audio, textplan, voicefx
from engine import Cancelled, InvalidVoice, TtsBlocked, TtsError, log
from textplan import clean_line, speakable, fmt_t


class _Eta:
    """Thoi gian con lai tinh theo toc do GAN DAY (20 giay cuoi) chu khong theo trung binh ca dot: neu doan cuoi cham lai (bi gioi han / thu lai) thi con so khong con noi 'con 0:20' trong khi con ca nghin cau."""

    def __init__(self, win=20.0):
        self.win, self.h = win, []
        self.rate = 0.0                                    # cau/giay (gan day)

    def left(self, d, n, el):
        now = time.time()
        self.h.append((now, d))
        while len(self.h) > 2 and now - self.h[1][0] > self.win:
            self.h.pop(0)
        t0, d0 = self.h[0]
        avg = d / max(1, el) if el > 0 else 0.0
        rec = (d - d0) / (now - t0) if now - t0 >= 3.0 and d > d0 else 0.0
        rate = rec if rec > 0 else avg
        if rec > 0 and avg > 0:
            rate = min(rec, avg)                           # lay muc cham hon: uoc luong thua con hon uoc luong thieu
        self.rate = rec if rec > 0 else avg
        return (n - d) / rate if rate > 0 else 0.0

    def rate_text(self):
        return (" • %.1f câu/giây" % self.rate) if self.rate >= 0.05 else ""


def _half(text):
    mid = len(text) // 2
    cut = max(text.rfind(",", 0, mid + 20), text.rfind(" ", 0, mid + 20))
    cut = cut if cut > 15 else mid
    a, b = text[:cut + 1].strip(), text[cut + 1:].strip()
    return a, b


def synth_paths(engine, text, voice, rate, depth=0):
    """Mot doan chu -> danh sach file audio. Loi (sau khi da thu lai) thi chia doi doan chu roi thu tung nua."""
    try:
        return [engine.synth(text, voice, rate)]
    except (Cancelled, InvalidVoice, TtsBlocked):            # giong bi CapCut tu choi / CapCut chan: chia nho cau / thu lai khong giup gi (va chi lam bi chan lau hon)
        raise
    except TtsError:
        if depth >= 2 or len(text) < 50:
            raise
        a, b = _half(text)
        if not a or not b:
            raise
        log("Chia doi doan chu (%d ky tu) de thu lai" % len(text))
        return synth_paths(engine, a, voice, rate, depth + 1) + synth_paths(engine, b, voice, rate, depth + 1)


def voice_params(rate, pitch=0.0, link=False, voice_fx="", local_rate=True):
    """Local output renders tempo/pitch/effect once; legacy CapCut insertion can keep server tempo."""
    try:
        rate = float(rate)
    except (TypeError, ValueError):
        rate = 1.0
    if not local_rate:
        if not link or abs(rate - 1.0) < .005:
            return rate, audio.join_af(audio.pitch_af(pitch), voicefx.local_chain(voice_fx))
        # Original TTS/CapCut behavior outside the Edit handoff.
        return 1.0, audio.join_af(audio.speed_af(min(2.0, rate)), audio.pitch_af(pitch), voicefx.local_chain(voice_fx))
    return 1.0, audio.join_af(audio.tts_speed_af(rate, link), audio.pitch_af(pitch), voicefx.local_chain(voice_fx))


def speech_pieces(text, limit, comma=0.0, join=0.12):
    """Chu -> [(doan gui len giong, giay nghi SAU doan)]. Doan dai chia theo `limit` (nghi `join` giua cac doan nhu cu); comma > 0: moi doan con duoc tach tiep o dau phay /
    dau cau ben trong, moi ve doc rieng roi noi bang khoang nghi nhe (xem textplan.soft_split). comma = 0 -> y het cach cu. Doan cuoi cung: nghi 0."""
    out = []
    for c in textplan.split_text(clean_line(text), limit):
        if not speakable(c):
            continue
        sub = textplan.soft_split(_norm(c), comma) if comma > 0 else [(_norm(c), 0.0)]
        sub = [(t, w) for t, w in sub if speakable(t)] or [(_norm(c), 0.0)]
        out += sub[:-1] + [(sub[-1][0], join)]
    return out[:-1] + [(out[-1][0], 0.0)] if out else out


def text_pcm(engine, text, voice, rate, limit, trim, cancel, join=0.12, pitch=0.0, link=False, voice_fx="", local_rate=True, comma=0.0):
    """Chu bat ky -> PCM (gom nhieu doan neu dai). pitch: doi cao do (ban cung), xu ly bang ffmpeg sau khi tai giong (cache giong khong doi).
    link: cao do doi theo toc do (xem voice_params)."""
    import speakers
    if speakers.is_clone(voice):
        res, errs = _render_clone(engine, [text], speakers.clone_name(voice), rate if local_rate else min(2.0, rate), trim, cancel, pitch, link, None, voice_fx, _comma(comma))
        if 0 not in res:
            raise TtsError(str(errs.get(0) or "không tạo được câu này"))
        return res[0]
    api_rate, paf = voice_params(rate, pitch, link, voice_fx, local_rate)
    arrs = []
    for p, wait in speech_pieces(text, limit, comma, join):
        for path in synth_paths(engine, p, voice, api_rate):
            a = audio.decode(path, trim=trim, af=paf, cancel=cancel)
            if len(a) < audio.SR * 0.05:
                raise TtsError("CapCut trả về âm thanh rỗng cho: " + p[:40])
            arrs.append(a)
            arrs.append(audio.silence(wait))
    if not arrs:
        raise TtsError("không có chữ để đọc")
    return np.concatenate(arrs[:-1])


def run_edit_tts(engine, items, voice, rate, limit, trim, folder, progress, cancel, pitch=0.0, link=False, comma=0.0, stamp=None, clone=None, clone_name=None):
    """Edit: doc tung dong chu thanh MOT file wav rieng moi dong (khong ghep, khong xoa gi). items: [(chu, bat_dau_giay, ben_do_giay)].
    clone + clone_name: doc bang giong ★ (VieNeu offline, ninhdon.cloneproxy.CloneVoices) thay cho CapCut (toc do di qua ffmpeg atempo).
    Tra ve [{path, start, slot, dur, text}] theo dung thu tu; dong rong bi bo qua. Huy -> engine.Cancelled."""
    os.makedirs(folder, exist_ok=True)
    stamp = stamp or time.strftime("%Y%m%d_%H%M%S")
    todo = [(str(t).strip(), float(st), float(slot or 0)) for t, st, slot in items if str(t).strip()]
    if not todo:
        raise TtsError("không có chữ để đọc")
    pcms = {}
    tag = getattr(clone, "tag", "Giọng ★")
    if clone is not None:
        why = clone.check([clone_name])
        if why:
            raise TtsError(why)
        more = {"comma": _comma(comma)} if _comma(comma) > 0 else {}
        try:
            res, errs = clone.synth_many([t for t, _, _ in todo], clone_name, cancel, audio.decode,
                                         progress=lambda d, n: progress(int(100 * d / max(1, n)), "%s %s: dòng %d/%d…" % (tag, clone_name, d, n)), log=log,
                                         af=_clone_af(rate, pitch, link), trim=trim, **more)
        except Cancelled:
            raise
        except Exception as ex:
            if cancel():
                raise Cancelled("Đã dừng")
            raise TtsError("%s %s: %s" % (tag, clone_name, ex))
        if errs:
            k = min(errs)
            raise TtsError("%s %s, dòng %d (%s…): %s" % (tag, clone_name, k + 1, todo[k][0][:30], errs[k]))
        pcms = res
    out = []
    for k, (text, start, slot) in enumerate(todo):
        if clone is None:
            progress(int(100 * k / len(todo)), "Đang đọc dòng %d/%d…" % (k + 1, len(todo)))
            pcm = text_pcm(engine, text, voice, rate, limit, trim, cancel, pitch=pitch, link=link, local_rate=False, comma=comma)
        else:
            if k not in pcms:
                raise TtsError("%s %s không tạo được dòng %d." % (tag, clone_name, k + 1))
            pcm = pcms[k]
        path = os.path.join(folder, "%s_%03d.wav" % (stamp, k + 1))
        audio.write_wav(path, pcm)
        out.append(dict(path=path, start=start, slot=slot, dur=len(pcm) / float(audio.SR), text=text))
    progress(100, "Đã đọc %d dòng." % len(out))
    return out


def _parallel(items, fn, workers, cancel, progress=None, abort_after=5):
    """Chay fn(item) song song, giu thu tu. Tra ve (results{i: val}, errors{i: exc}). Nhieu loi lien tiep ngay tu dau -> dung som."""
    res, errs = {}, {}
    ex = ThreadPoolExecutor(max_workers=max(1, workers))
    futs = {ex.submit(fn, it): k for k, it in enumerate(items)}
    done = 0
    try:
        for f in as_completed(futs):
            k = futs[f]
            try:
                res[k] = f.result()
            except (Cancelled, TtsBlocked):
                raise
            except Exception as e:
                errs[k] = e
            done += 1
            if progress:
                progress(done, len(items))
            if cancel():
                raise Cancelled("Đã dừng")
            if not res and len(errs) >= abort_after:
                raise next(iter(errs.values()))
    finally:
        ex.shutdown(wait=True, cancel_futures=True)
    return res, errs


def _throttle(progress, gap=0.12):
    """Gioi han tan suat bao tien do (hang nghin cau/giay se lam nghen giao dien)."""
    st = {"t": 0.0}

    def f(pct, text):
        now = time.time()
        if pct >= 100 or now - st["t"] >= gap:
            st["t"] = now
            progress(pct, text)
    return f


def _comma(v):
    """Nghi o dau phay (giay) tu cai dat: so, 0 = tat, toi da 1.5; sai kieu -> 0 (khong tach)."""
    try:
        return min(1.5, max(0.0, float(str(v).replace(",", "."))))
    except (TypeError, ValueError):
        return 0.0


def _norm(t):
    return re.sub(r"\s+", " ", t or "").strip()


def render_groups(engine, groups, voice, rate, limit, trim, cancel, pitch=0.0, link=False, progress=None, voice_fx="", local_rate=True, comma=0.0):
    """groups: danh sach chu (moi phan tu = mot cau / mot doan van). -> (res{k: PCM}, errs{k: Exception}).
    Moi cau duoc chia thanh cac doan <= limit ky tu; TAT CA doan cua TAT CA cau duoc gui MOT LUOT (engine.synth_many tu chon gui theo lo hay tung cau song song, tu chinh
    so luong), audio duoc giai ma ngam song song ngay khi tai ve. Cau nao co doan loi thi thu lai bang cach cu (chia doi doan chu).
    progress(da_xong, tong, giai_doan)  giai_doan: 'net' | 'dec'  - chi goi tren luong goi ham."""
    import speakers
    if speakers.is_clone(voice):                  # giong ★ / VieNeu: doc offline, khong goi CapCut (toc do di qua ffmpeg atempo)
        return _render_clone(engine, groups, speakers.clone_name(voice), rate if local_rate else min(2.0, rate), trim, cancel, pitch, link, progress, voice_fx, comma)
    api_rate, paf = voice_params(rate, pitch, link, voice_fx, local_rate)
    pieces = [speech_pieces(g, limit, comma, 0.12) for g in groups]            # moi cau -> cac ve (+ nghi sau ve): comma > 0 thi nghi nhe o dau phay / dau cau
    parts = [[t for t, _ in ps] for ps in pieces]
    texts = list(dict.fromkeys(t for ps in parts for t in ps))
    total = len(texts)
    futs, fails, st = {}, {}, {"n": 0}
    dec = audio.Decoder(trim, paf, cancel)

    def on_item(t, r):
        st["n"] += 1
        if isinstance(r, Exception):
            fails[t] = r
        else:
            futs[t] = dec.submit(r)
        if progress:
            progress(st["n"], total, "net")
    arrs = {}
    try:
        if texts:
            engine.synth_many(texts, voice, api_rate, on_item=on_item)
        for i, (t, f) in enumerate(list(futs.items())):
            if cancel():
                raise Cancelled("Đã dừng")
            try:
                a = f.result()
                if len(a) < audio.SR * 0.05:
                    raise TtsError("CapCut trả về âm thanh rỗng cho: " + t[:40])
                arrs[t] = a
            except Cancelled:
                raise
            except Exception as e:
                fails[t] = e
            if progress and (i % 16 == 0 or i + 1 == len(futs)):
                progress(i + 1, len(futs), "dec")
    finally:
        dec.close()
    bad_voice = next((e for e in fails.values() if isinstance(e, InvalidVoice)), None)
    if bad_voice is not None:                                  # giong bi tu choi: dung ngay, khong 'thu lai bang cach cu'
        raise bad_voice
    res, errs, redo = {}, {}, []
    quiet = {}
    for k, ps in enumerate(parts):
        if not ps:
            errs[k] = TtsError("không có chữ để đọc")
        elif any(t in fails for t in ps):
            redo.append(k)
        else:
            seq = []
            for t, w in pieces[k]:
                seq += [arrs[t], quiet.setdefault(w, audio.silence(w))]
            res[k] = np.concatenate(seq[:-1])
    if redo:                                                   # con cau loi: thu lai bang cach cu (chia doi doan chu, thu tung nua)
        log("Thu lai %d cau loi bang cach cu (chia doi doan chu)" % len(redo))

        def again(k):
            return text_pcm(engine, groups[k], voice, rate, limit, trim, cancel, pitch=pitch, link=link, voice_fx=voice_fx, local_rate=local_rate, comma=comma)
        r2, e2 = _parallel(redo, again, 8, cancel, abort_after=10 ** 9)
        for j, k in enumerate(redo):
            if j in r2:
                res[k] = r2[j]
            else:
                errs[k] = e2.get(j) or fails.get(next((t for t in parts[k] if t in fails), ""), TtsError("lỗi không rõ"))
    return res, errs


def _clone_af(rate, pitch, link, voice_fx=""):
    return voice_params(rate, pitch, link, voice_fx)[1]


def _spec_name(v):
    """Ten hien thi cua giong: ★ Ten (clone), VieNeu · Ten, hoac nguyen ma CapCut."""
    import speakers
    n = speakers.clone_name(v)
    return (n if n.startswith("VieNeu · ") else "★ " + n) if n else v


def _render_clone(engine, groups, name, rate, trim, cancel, pitch, link, progress, voice_fx, comma):
    reader = getattr(engine, "dub_reader", None)
    if reader is None:
        raise TtsError("Giọng ★ chưa sẵn sàng (không có bộ đọc giọng clone).")
    why = reader.check([name])
    if why:
        raise TtsError(why)
    more = {"comma": comma} if comma > 0 else {}
    try:
        return reader.synth_many(list(groups), name, cancel, audio.decode, progress=(lambda d, n: progress(d, n, "net")) if progress else None, log=log,
                                 af=_clone_af(rate, pitch, link, voice_fx), trim=trim, **more)
    except Cancelled:
        raise
    except Exception as ex:
        if cancel():
            raise Cancelled("Đã dừng")
        raise TtsError("%s: %s" % (_spec_name("clone:" + name), ex))


def render_cues(engine, cues, voice, rate, limit, trim, cancel, pitch=0.0, link=False, progress=None, o=None):
    """Nhu render_groups nhung MOI DONG co the dung giong rieng: cue['speaker'] ('nam' / 'nu') -> o['voices'][speaker], khong co thi dung `voice`.
    Giong la ma giong CapCut hoac 'clone:<ten>' (giong ★, doc bang VieNeu offline qua o['clone'] = ninhdon.cloneproxy.CloneVoices).
    Mot giong duy nhat kieu CapCut -> chay y nhu cu. Tra ve (res{k: PCM}, errs{k: Exception}) theo thu tu dong; progress(da_xong, tong, 'net')."""
    import speakers
    o = o or {}
    voice_fx = o.get("voice_fx", "")
    local_rate = o.get("local_rate", True)
    comma = _comma(o.get("comma"))
    more = {"comma": comma} if comma > 0 else {}                  # tat (0) -> goi y het nhu truoc khi co tinh nang nay
    texts = [c["text"] for c in cues]
    specs = speakers.voices_for(cues, voice, o.get("voices"))
    uniq = list(dict.fromkeys(specs))
    if len(uniq) == 1 and not speakers.is_clone(uniq[0]):
        return render_groups(engine, texts, uniq[0], rate, limit, trim, cancel, pitch=pitch, link=link, progress=progress, voice_fx=voice_fx, local_rate=local_rate, **more)
    clone = o.get("clone") or getattr(engine, "dub_reader", None)
    names = [speakers.clone_name(sp) for sp in uniq if speakers.is_clone(sp)]
    if names:
        why = clone.check(names) if clone is not None else "Giọng ★ chưa sẵn sàng (không có bộ đọc giọng clone)."
        if why:
            raise TtsError(why)
    res, errs = {}, {}
    total, base = len(cues), 0
    for sp in uniq:
        idx = [k for k, x in enumerate(specs) if x == sp]
        sub = [texts[k] for k in idx]

        def prog(d, n, phase="net", _b=base, _m=len(idx)):
            f = (0.5 * d / max(1, n)) if phase == "net" else (0.5 + 0.5 * d / max(1, n))
            if progress:
                progress(_b + int(_m * f), total, "net")
        if speakers.is_clone(sp):
            try:
                # giong ★ doc va giai ma cung luc (khong co buoc "giai ma" rieng) -> moi cau xong la dem du 1 cau
                r, e = clone.synth_many(sub, speakers.clone_name(sp), cancel, audio.decode, log=log,
                                        progress=lambda d, n, _b=base, _m=len(idx): progress(_b + int(_m * d / max(1, n)), total, "net") if progress else None,
                                        af=_clone_af(rate if local_rate else min(2.0, rate), pitch, link, voice_fx), trim=trim, **more)
            except Cancelled:
                raise
            except Exception as ex:
                if cancel():
                    raise Cancelled("Đã dừng")
                raise TtsError("Giọng ★ %s: %s" % (speakers.clone_name(sp), ex))
        else:
            r, e = render_groups(engine, sub, sp, rate, limit, trim, cancel, pitch=pitch, link=link, progress=prog, voice_fx=voice_fx, local_rate=local_rate, **more)
        for j, k in enumerate(idx):
            if j in r:
                res[k] = r[j]
            elif j in e:
                errs[k] = e[j]
            else:
                errs[k] = TtsError("không tạo được câu này")
        base += len(idx)
    return res, errs


# ------------------------------------------------------------------ van ban -> audio
def run_text(engine, text, voice, rate, sgap, pgap, limit, out_dir, base, fmt, workers, trim, progress, cancel, say, preview=False, pitch=0.0, link=False, voice_fx="", local_rate=True, comma=0.0):
    """Tra ve (duong dan file, thong bao)."""
    plan = textplan.build_plan(text, sgap, pgap, limit)
    idx = [i for i, (t, _) in enumerate(plan) if t == "text"]
    if not idx:
        raise TtsError("không có chữ để đọc")
    t0 = time.time()
    tp = _throttle(progress)
    eta = _Eta()

    def on_prog(d, n, phase):
        el = time.time() - t0
        tp(d / max(1, n) * (85 if phase == "net" else 95), "%s %d/%d đoạn • đã %s • còn ~%s" % ("Tạo giọng" if phase == "net" else "Giải mã", d, n, fmt_t(el),
                                                                                           fmt_t(eta.left(d, n, el))))
    res, errs = render_groups(engine, [plan[i][1] for i in idx], voice, rate, limit, trim, cancel, pitch=pitch, link=link, progress=on_prog, voice_fx=voice_fx, local_rate=local_rate, comma=_comma(comma))
    if errs:
        k = min(errs)
        raise TtsError("Lỗi ở đoạn %d/%d: %s" % (k + 1, len(idx), str(errs[k])[:250]))
    out, parts = None, []
    pos = {i: k for k, i in enumerate(idx)}
    for i, (typ, v) in enumerate(plan):
        parts.append(audio.silence(v) if typ == "pause" else res[pos[i]])
    pcm = np.concatenate(parts)
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, base + "." + fmt)
    progress(100, "Đang ghi file…")
    audio.encode_timeline(pcm, out, fmt, cancel)                     # ca bai dai co cho nghi: mp3 CBR (khong VBR) de CapCut / trinh phat tua dung cho
    return out, "Xong! %s → %s" % (fmt_t(audio.seconds(pcm)), out)


# ------------------------------------------------------------------ SRT -> audio khop thoi gian
def load_cues(path):
    import srtio
    cues = srtio.load_srt(path)
    out = []
    for c in cues:
        t = clean_line(re.sub(r"\s*\n\s*", " ", c["text"]))
        if speakable(t):
            out.append(dict(n=c["n"], start=float(c["start"]), end=float(max(c["end"], c["start"] + 0.2)), text=t))
    out.sort(key=lambda c: (c["start"], c["n"]))
    return out


# ------------------------------------------------------------------ con sot chu Trung -> khong cho doc TTS
Y, R, RD = "\x1b[93m", "\x1b[0m", "\x1b[91m"                              # mau so thu tu / dat lai / do


def scan_cjk(path):
    """Cac dong cua tep SRT con chu Trung -> [{n (so dong trong SRT), start, text}]. Doc truc tiep tu tep, truoc moi buoc loc khac."""
    import srtio
    return [dict(n=c["n"], start=c["start"], text=re.sub(r"\s*\n\s*", " ", c["text"]).strip()) for c in srtio.load_srt(path) if srtio.has_cjk(c["text"])]


def cjk_ranges(ns):
    """[1,2,3,7,9,10] -> '1→3, 7, 9→10' (cac doan lien nhau ghi tu dong nao den dong nao)."""
    ns, out, i = sorted(set(ns)), [], 0
    while i < len(ns):
        j = i
        while j + 1 < len(ns) and ns[j + 1] == ns[j] + 1:
            j += 1
        out.append(str(ns[i]) if j == i else "%d→%d" % (ns[i], ns[j]))
        i = j + 1
    return ", ".join(out)


def cjk_console_text(hits, color=True):
    """Noi dung in ra console, dung kieu tool TTS cu:  1: noi dung / 2: noi dung ..."""
    y, r, rd = (Y, R, RD) if color else ("", "", "")
    lines = ["=" * 50, ""]
    lines += ["%s%d:%s %s" % (y, h["n"], r, h["text"]) for h in hits]
    lines += ["", "%s⛔ CÒN SÓT CHỮ TRUNG Ở %d DÒNG (đoạn: %s)%s" % (rd, len(hits), cjk_ranges([h["n"] for h in hits]), r),
              "   Không tạo giọng TTS được vì CapCut sẽ báo lỗi. Hãy dịch hết các dòng trên rồi thêm lại tệp SRT.", ""]
    return "\n".join(lines)


def _voice_report(voice, o):
    import speakers
    vm = o.get("voices") or {}
    if not any(vm.values()):
        return _spec_name(voice)
    nice = _spec_name
    return "giọng chính %s; Nam %s; Nữ %s" % (nice(voice), nice(vm.get(speakers.NAM) or voice), nice(vm.get(speakers.NU) or voice))


def run_srt(engine, cues, voice, rate, out_dir, base, o, progress, cancel, say):
    """cues -> thu muc out_dir/base/ gom: base.<fmt> (ca bai khop moc), clips/0001.mp3... (tung cau), bao_cao.txt.
    o: limit, trim, workers, max_speed, min_gap, fmt, clips(bool), pitch(ban cung), link(cao do doi theo toc do),
       clip_speed (>0, khac 1 va clips=True: KHONG nuong toc do vao file - giong tai o toc do 1.0, tung clip duoc dat toc do nay tren timeline CapCut; `rate` bi bo qua),
       clip_pitch (tick 'Thay doi cao do am thanh' cua clip khi doi toc do).
    Tra ve dict(mix, dir, placements[{n,pos,dur,start,end,text,speed,file}], failed[], stats{}). Khi clip_speed: dur = do dai tren timeline (da chia toc do), raw = do dai file;
    khong tao file ghep (mix = thu muc)."""
    if not cues:
        raise TtsError("tệp SRT không có dòng nào đọc được")
    import srtio
    bad = [c for c in cues if srtio.has_cjk(c["text"])]
    if bad:                                              # chot chan cuoi: con chu Trung thi khong gui len CapCut
        raise TtsError("Còn sót chữ Trung ở %d dòng (đoạn: %s) — hãy dịch hết rồi thử lại." % (len(bad), cjk_ranges([c["n"] for c in bad])))
    limit, trim = o.get("limit", 250), o.get("trim", True)
    max_speed, min_gap, fmt = min(2.0, max(1.0, o.get("max_speed", 1.0))), max(0.0, o.get("min_gap", 0.05)), o.get("fmt", "mp3")      # mac dinh 1.0 = KHONG tang toc audio (giong doc giu nguyen)
    cs = 1.0
    try:
        cs = max(0.25, min(4.0, float(o.get("clip_speed") or 1.0)))
    except (TypeError, ValueError):
        pass
    if abs(cs - 1.0) < 0.005 or not o.get("clips", True):
        cs = 1.0                                          # 1.0 hoac khong tach tung cau => nuong toc do vao file nhu cu (rate + link)
    native = cs != 1.0
    r_rate, r_link = (1.0, False) if native else (rate, bool(o.get("link")))
    t0 = time.time()
    tp = _throttle(progress)
    eta = _Eta()

    reader = o.get("clone") or getattr(engine, "dub_reader", None)

    def on_prog(d, n, phase):
        el = time.time() - t0
        where = getattr(reader, "where", "")
        tp(d / max(1, n) * (70 if phase == "net" else 80), "%s %d/%d câu • đã %s • còn ~%s%s%s" % ("Tạo giọng" if phase == "net" else "Giải mã", d, n, fmt_t(el),
                                                                                           fmt_t(eta.left(d, n, el)), eta.rate_text(), " • " + where if where else ""))
    res, errs = render_cues(engine, cues, voice, r_rate, limit, trim, cancel, pitch=o.get("pitch", 0.0), link=r_link, progress=on_prog, o=o)
    t_net = time.time() - t0
    failed = [(cues[k]["n"], str(e)[:160]) for k, e in sorted(errs.items())]
    # ---- xep len dong thoi gian (luot 1: quyet dinh cau nao phai tang toc theo do dai DU DOAN; luot 2: xep lai theo do dai THAT sau khi tang toc song song)
    tp(80, "Đang khớp thời gian…")
    order = [k for k in range(len(cues)) if k in res]

    def layout(durs):                                                 # moi cau DAT DUNG moc bat dau trong SRT (khong day lui); cau doc dai hon khung thi chong len cau sau
        place = []
        rs = {}
        for j, k in enumerate(order):
            c = cues[k]
            nxt = cues[order[j + 1]]["start"] if j + 1 < len(order) else None
            pos = c["start"]
            limit_end = max(c["end"], (nxt - min_gap) if nxt is not None else c["end"] + 2.0)
            d = durs[k]
            avail = limit_end - pos
            r = 1.0
            if d > avail + 0.02:
                r = min(max_speed, d / max(avail, 0.3))
                if r < 1.03:
                    r = 1.0
            rs[k] = r
            place.append((k, pos, d / r if r > 1.0 else d, limit_end))
        return place, rs
    _, rate_of = layout({k: audio.seconds(res[k]) / cs for k in order})
    todo = [k for k in order if rate_of[k] > 1.0]
    if todo:
        fast = audio.tempo_many([(res[k], rate_of[k]) for k in todo], cancel)
        for k, a in zip(todo, fast):
            res[k] = a
    # luot 2: do dai that sau tang toc -> vi tri cuoi cung (khong doi quyet dinh tang toc)
    place = []
    nfast, maxr, nover, maxshift = len(todo), max([rate_of[k] for k in todo] or [1.0]), 0, 0.0      # maxshift luon 0: KHONG day cau lui, cau doc dai thi chong len cau sau
    for j, k in enumerate(order):
        c, a = cues[k], res[k]
        nxt = cues[order[j + 1]]["start"] if j + 1 < len(order) else None
        pos = c["start"]
        raw = audio.seconds(a)
        d = raw / cs                                                  # do dai tren timeline (clip chay toc do cs)
        if nxt is not None and pos + d > nxt + 0.02:                  # giong doc dai hon khung -> chong len cau sau
            nover += 1
        place.append(dict(n=c["n"], pos=pos, dur=d, raw=raw, start=c["start"], end=c["end"], text=c["text"], speed=rate_of[k], clip_speed=cs, speaker=c.get("speaker"), pcm=a))
    if not place:
        raise TtsError("không tạo được câu nào. Lỗi đầu tiên: " + (failed[0][1] if failed else "?"))
    local = None
    if o.get("local_layout"):
        if failed:
            raise TtsError("Chưa căn video vì %d câu chưa tạo được giọng (dòng: %s). Thử tạo lại để tránh thiếu lời." %
                           (len(failed), cjk_ranges([n for n, _ in failed])[:200]))
        local = o["local_layout"](place)
        for p in place:
            p["pos"] = local["positions"][p["n"]]
        nover = 0
        maxshift = max(p["pos"] - p["start"] for p in place)
    total = max(p["pos"] + p["dur"] for p in place)
    mix = None
    if not native and not o.get("separate_only"):                      # native: khong ghep file (clip chay toc do khac file) - CapCut ghep luc phat
        mix = np.zeros(int(round(total * audio.SR)) + 1, dtype=np.int32)
        for p in place:
            s = int(round(p["pos"] * audio.SR))
            mix[s:s + len(p["pcm"])] += p["pcm"]
        mix = np.clip(mix, -32768, 32767).astype("<i2")
    # ---- ghi file
    root = os.path.join(out_dir, base)
    os.makedirs(root, exist_ok=True)
    mfmt = o.get("mix_fmt") or fmt                                   # file ghep DAI (chen vao CapCut thanh 1 clip): wav de thoi gian chinh xac tuyet doi (mp3 VBR bi tua lech, xem audio.encode_timeline)
    mixp = os.path.join(root, base + "." + mfmt) if mix is not None else root
    progress(85, "Đang ghi file ghép…" if mix is not None else "Đang ghi từng câu…")
    with ThreadPoolExecutor(max_workers=1) as ex:                    # file ghep (1 ffmpeg dai) ghi song song voi tung cau le
        fm = ex.submit(audio.encode_timeline, mix, mixp, mfmt, cancel) if mix is not None else None
        if o.get("clips", True):
            cdir = os.path.join(root, "clips")
            os.makedirs(cdir, exist_ok=True)
            cfmt = "mp3" if fmt != "wav" else "wav"
            for p in place:
                p["file"] = os.path.join(cdir, "%04d.%s" % (p["n"], cfmt))
            audio.encode_many([(p["pcm"], p["file"]) for p in place], cfmt, cancel,
                              progress=lambda d, n: tp(85 + 14 * d / max(1, n), "Ghi từng câu %d/%d…" % (d, n)))
        if fm is not None:
            fm.result()
    for p in place:
        p.pop("pcm", None)
    stats = dict(cues=len(cues), ok=len(place), failed=len(failed), fast=nfast, max_speed=maxr, over=nover, max_shift=maxshift, total=total, sec=time.time() - t0, clip_speed=cs,
                 net_sec=t_net, mode=getattr(engine, "mode_text", lambda: "")())
    rep = [
        "TTS tệp SRT - CapCut",
        "Giọng: %s · tốc độ %s · %s" % (_voice_report(voice, o),
                                       ("%g đặt trên từng clip trong CapCut%s (file giọng giữ tốc độ gốc)" % (cs, " + đổi cao độ theo tốc độ" if o.get("clip_pitch") else "")) if native else
                                       "%g%s" % (rate, " (cao độ đổi theo tốc độ)" if o.get("link") and abs(rate - 1.0) >= 0.005 else ""),
                                       "không tự tăng tốc thêm để ép vừa câu" if max_speed <= 1.0 else "tối đa tăng tốc khi vượt khung %.2fx" % max_speed),
        "Tổng %d câu: %d xong, %d lỗi. Độ dài file %s." % (stats["cues"], stats["ok"], stats["failed"], fmt_t(total)),
        "Phải tăng tốc %d câu (cao nhất %.2fx). Mọi câu giữ ĐÚNG mốc bắt đầu trong SRT (không đẩy lùi); %d câu đọc dài hơn khung nên chồng lên câu sau (trong CapCut nằm ở track phụ)." % (nfast, maxr, nover),
        "Thời gian: tạo giọng + giải mã %.1f giây, cả tác vụ %.1f giây • %s." % (t_net, stats["sec"], stats["mode"]),
    ]
    if local is not None:
        rep[3] = "Đã căn theo video gốc. Không đổi tốc độ giọng đã chọn; câu sau không chồng lên câu trước."
    if failed:
        rep.append("")
        rep.append("CÂU LỖI (để trống tiếng):")
        rep += ["  #%d: %s" % f for f in failed]
    try:
        with open(os.path.join(root, "bao_cao.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(rep) + "\n")
    except Exception:
        pass
    try:                                                   # mốc gốc của từng câu: 'Tự căn chỉnh' dùng để biết câu nào đè nhau
        side = [dict(n=p["n"], pos=p["pos"], dur=p["dur"], start=p["start"], end=p["end"], text=p["text"], speed=p["speed"], clip_speed=p["clip_speed"], speaker=p.get("speaker"), file=os.path.basename(p.get("file", "")))
                for p in place]
        with open(os.path.join(root, "placements.json"), "w", encoding="utf-8") as f:
            json.dump(side, f, ensure_ascii=False, indent=1)
    except Exception:
        pass
    progress(87 if local is not None else 100, "Đã tạo xong giọng" if local is not None else "Xong")
    return dict(mix=mixp, dir=root, placements=place, failed=failed, stats=stats, report="\n".join(rep), local=local)
