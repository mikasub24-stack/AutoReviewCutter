# -*- coding: utf-8 -*-
"""Tu kiem tra:  AutoStudio.exe --selftest   (hoac  python app.py --selftest)
Chay SAU KHI build de biet ban dong goi co du thu vien/du lieu khong (tkinter, numpy, Pillow, requests, OpenCV, onnxruntime, OCR doc duoc chu, playwright + driver, giong CapCut, pycapcut + MediaInfo.dll,
dung thu 1 project CapCut that, nap SmartCut + Ninh Don TTS, dung giao dien). Ghi ket qua vao selftest.txt canh chuong trinh; thoat 0 = tat ca OK."""
import os, sys, shutil, tempfile, time, json, wave

import appinfo


def run(app_class=None):
    lines, bad = [], []

    def chk(name, fn):
        try:
            r = fn()
            lines.append("OK    %-34s %s" % (name, "" if r is None else r))
        except Exception as e:
            bad.append(name)
            lines.append("LOI   %-34s %s: %s" % (name, type(e).__name__, str(e)[:300]))

    lines.append("%s %s — tu kiem tra (%s)" % (appinfo.NAME, appinfo.VERSION, time.strftime("%Y-%m-%d %H:%M:%S")))
    lines.append("Che do: %s | python %s | thu muc: %s" % ("ĐÃ BIÊN DỊCH (Nuitka)" if appinfo.COMPILED else ("đóng gói (PyInstaller)" if appinfo.FROZEN else "mã nguồn"),
                                                           sys.version.split()[0], appinfo.APP_DIR))

    def _tk():
        import tkinter as tk
        r = tk.Tk()
        r.withdraw()
        v = r.tk.call("info", "patchlevel")
        r.destroy()
        return "Tk " + str(v)
    chk("tkinter (Tcl/Tk)", _tk)

    def _np():
        import numpy as np
        a = np.hanning(8).astype(np.float32)
        return "numpy " + getattr(np, "__version__", "?") + (" (fft %s)" % type(np.fft.rfft(a)).__name__ if hasattr(np, "fft") else "")
    chk("numpy", _np)

    def _pil():
        from PIL import Image, ImageTk
        Image.new("RGB", (4, 4))
        return "Pillow " + getattr(Image, "__version__", "?")
    chk("Pillow + ImageTk", _pil)

    chk("requests", lambda: __import__("requests").__version__)

    def _voices():
        import engine as eng
        e = eng.Engine()
        v = e.voices()
        if not v:
            raise RuntimeError("Voice.json không có hoặc rỗng: %s" % e.catalog)
        return "%d giọng, %d ngôn ngữ" % (len(v), len(e.langs()))
    chk("capcut_tts_api + Voice.json", _voices)

    def _parse():
        import engine as eng
        u = lambda i: "https://cdn.example.com/a/%d.mp3?x=1" % i
        r = {"data": {"tasks": [{"payload": json.dumps({"audios": [{"index": i, "audio_url": u(i), "cover": "https://x/y.jpg"} for i in range(5)]})}]}}
        got = eng.find_audios(r, 5)
        if not got or [v for _, v in got] != [u(i) for i in range(5)]:
            raise RuntimeError("không tách được 5 link audio theo thứ tự")
        if eng.find_audios({"data": {"tasks": [{"payload": json.dumps({"audio_url": u(0)})}]}}, 3) is not None:
            raise RuntimeError("1 link mà báo đủ 3")
        return "tách nhiều link audio trong 1 phản hồi OK"
    chk("engine: tách link audio theo lô", _parse)

    def _batch_audio():
        import numpy as np, audio
        if not audio.have_ffmpeg():
            return "chưa có ffmpeg — bỏ qua (không phải lỗi)"
        d = tempfile.mkdtemp(prefix="as_selftest_")
        try:
            a = (np.sin(2 * np.pi * 440 * np.arange(24000) / 24000) * 8000).astype("<i2")
            p1, p2 = os.path.join(d, "a.mp3"), os.path.join(d, "b.mp3")
            audio.encode_many([(a, p1), (a[:12000], p2)], "mp3")
            r = audio.decode_many([p1, p2, os.path.join(d, "khong_co.mp3")], trim=True)
            if isinstance(r[0], Exception) or isinstance(r[1], Exception) or not isinstance(r[2], Exception):
                raise RuntimeError("giải mã hàng loạt trả kết quả sai: %r" % ([type(x).__name__ for x in r],))
            if abs(len(r[0]) - 24000) > 4000 or abs(len(r[1]) - 12000) > 4000:
                raise RuntimeError("độ dài sau giải mã lệch: %d, %d" % (len(r[0]), len(r[1])))
            t = audio.tempo_many([(r[0], 1.25)])[0]
            if abs(len(t) / float(len(r[0])) - 0.8) > 0.05:
                raise RuntimeError("tăng tốc hàng loạt sai tỉ lệ: %.3f" % (len(t) / float(len(r[0]))))
            return "giải mã / tăng tốc / ghi hàng loạt OK"
        finally:
            shutil.rmtree(d, ignore_errors=True)
    chk("audio hàng loạt (ffmpeg)", _batch_audio)

    def _tools():
        import tools
        p = tools.find_ffmpeg(appinfo.APP_DIR)
        return ("ffmpeg dùng chung: %s" % p) if p else "chưa có ffmpeg (sẽ hỏi tải 1 lần khi dùng) — không phải lỗi"
    chk("ffmpeg (tải 1 lần, dùng chung)", _tools)

    def _mi():
        import pymediainfo
        ok = pymediainfo.MediaInfo.can_parse()
        if not ok:
            raise RuntimeError("không nạp được thư viện MediaInfo (thiếu MediaInfo.dll?)")
        return "MediaInfo OK"
    chk("pymediainfo (MediaInfo.dll)", _mi)

    def _draft():
        import projects
        d = tempfile.mkdtemp(prefix="as_selftest_")
        try:
            wav = os.path.join(d, "t.wav")
            with wave.open(wav, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(24000)
                w.writeframes(b"\x00\x00" * 24000)
            drafts = os.path.join(d, "drafts")
            os.makedirs(drafts)
            path = projects.create_project(drafts, "selftest", [dict(file=wav, pos=0.0, dur=1.0)], None, False, log=lambda s: None)
            f = os.path.join(path, "draft_content.json")
            data = json.load(open(f, encoding="utf-8"))
            n = sum(1 for t in data.get("tracks", []) if t.get("type") == "audio")
            if not n:
                raise RuntimeError("project tạo ra không có track audio")
            return "tạo project CapCut thử OK (%d track audio)" % n
        finally:
            shutil.rmtree(d, ignore_errors=True)
    chk("pycapcut: tạo project thử", _draft)

    def _draft_vn():
        import projects, locale
        d = tempfile.mkdtemp(prefix="as_selftest_")
        try:
            sub = os.path.join(d, "tải xuống gemini dịch xong (Auto Studio)", "clips")
            os.makedirs(sub)
            wav = os.path.join(sub, "0001.wav")
            with wave.open(wav, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(24000)
                w.writeframes(b"\x00\x00" * 24000)
            try:
                locale.setlocale(locale.LC_CTYPE, "C")            # giống app mở bằng Finder: không có LANG
            except Exception:
                pass
            drafts = os.path.join(d, "drafts")
            os.makedirs(drafts)
            projects.create_project(drafts, "selftest_vn", [dict(file=wav, pos=0.0, dur=1.0)], None, False, log=lambda s: None)
            return "file nằm trong thư mục có dấu tiếng Việt vẫn chèn được vào CapCut"
        finally:
            shutil.rmtree(d, ignore_errors=True)
    chk("pycapcut: thư mục có dấu tiếng Việt", _draft_vn)

    def _styled():
        import projects, looks as L, textfx
        d = tempfile.mkdtemp(prefix="as_selftest_")
        try:
            srt = os.path.join(d, "t.srt")
            with open(srt, "w", encoding="utf-8") as f:
                f.write("1\n00:00:00,000 --> 00:00:01,500\nXin chào các bạn\n\n2\n00:00:01,600 --> 00:00:03,000\nĐây là phụ đề thử\n")
            drafts = os.path.join(d, "drafts")
            os.makedirs(drafts)
            notes = []
            look = L.default_looks()[4]                       # chu vang nen do bo goc: dung thu ca nen chu
            sub = dict(font=None, size=5.0, look=look, pos=dict(x=0.0, y=-0.7), cover=dict(mode="off"))
            path = projects.create_project(drafts, "selftest_sub", [], srt, True, log=notes.append, sub=sub)
            data = json.load(open(os.path.join(path, "draft_content.json"), encoding="utf-8"))
            n = sum(len(t.get("segments") or []) for t in data.get("tracks", []) if t.get("type") == "text")
            if n < 2:
                raise RuntimeError("phụ đề có kiểu chữ không được ghi vào project (%d dòng). Log: %s" % (n, "; ".join(notes)[:300]))
            try:
                import pycapcut as cc
                for line in textfx.support_report(cc):
                    lines.append("      - %s" % line)
            except Exception:
                pass
            for line in notes:
                lines.append("      - ghi chú: %s" % line[:200])
            return "chèn %d dòng phụ đề có kiểu chữ OK" % n
        finally:
            shutil.rmtree(d, ignore_errors=True)
    chk("pycapcut: phụ đề kiểu chữ / vị trí", _styled)

    def _vfx():
        """Hieu ung giong CapCut (tinh nang phu): bao cao co / khong, KHONG tinh la loi neu ban pycapcut khong co hoac gan khong duoc."""
        import projects, voicefx
        try:
            import pycapcut as cc
        except Exception:
            return "bỏ qua (không có pycapcut)"
        items = voicefx.scan(cc)
        if not items:
            return "bản pycapcut này KHÔNG có danh sách hiệu ứng giọng → mục «Bộ lọc giọng / Giọng đọc» sẽ tự ẩn (không phải lỗi)"
        sc = [x for x in items if x["group"] == "scene" and not x["vip"]] or [x for x in items if x["group"] == "scene"]
        tn = [x for x in items if x["group"] == "tone" and not x["vip"]] or [x for x in items if x["group"] == "tone"]
        keys = [x[0]["key"] for x in (sc, tn) if x]
        msg = "quét được %d bộ lọc + %d giọng đọc" % (sum(1 for x in items if x["group"] == "scene"), sum(1 for x in items if x["group"] == "tone"))
        d = tempfile.mkdtemp(prefix="as_selftest_")
        try:
            wav = os.path.join(d, "t.wav")
            with wave.open(wav, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(24000)
                w.writeframes(b"\x00\x00" * 24000)
            drafts = os.path.join(d, "drafts")
            os.makedirs(drafts)
            notes = []
            path = projects.create_project(drafts, "selftest_fx", [dict(file=wav, pos=0.0, dur=1.0)], None, False, log=notes.append, vfx=keys)
            data = json.load(open(os.path.join(path, "draft_content.json"), encoding="utf-8"))
            n = len((data.get("materials") or {}).get("audio_effects") or [])
            if n:
                return msg + "; gắn thử %d hiệu ứng vào project OK" % n
            return msg + "; ⚠ gắn thử KHÔNG ra hiệu ứng nào (%s) — tính năng này có thể không dùng được với bản pycapcut này" % ("; ".join(notes)[:200] or "không có ghi chú")
        except Exception as e:                                 # noqa
            return msg + "; ⚠ gắn thử lỗi %s: %s — không ảnh hưởng chức năng khác" % (type(e).__name__, str(e)[:160])
        finally:
            shutil.rmtree(d, ignore_errors=True)
    chk("pycapcut: hiệu ứng giọng (phụ)", _vfx)

    def _blurfx():
        """Hieu ung lam mo (che sub cu) + hop thoai chon hieu ung: bao so hieu ung co trong pycapcut; KHONG tinh la loi neu thieu (chi mat vai lua chon)."""
        import blurfx, blurui, textfx                           # noqa  (blurui import tkinter: kiem tra ban dong goi co du)
        try:
            import pycapcut as cc
        except Exception:
            return "bỏ qua (không có pycapcut)"
        av = blurfx.available(cc)
        eff = blurfx.member(cc, blurfx.DEFAULT_KEY)
        return "%d hiệu ứng làm mờ có trong pycapcut; hiệu ứng mặc định: %s" % (len(av), getattr(eff, "name", None) or "KHÔNG CÓ → che sub cũ báo rõ lý do, không thêm lớp che")
    chk("pycapcut: hiệu ứng làm mờ (che sub cũ)", _blurfx)

    def _align():
        import align, numpy as np
        TM = align.TimeMap
        return "align OK"
    chk("module căn chỉnh", _align)

    def _gop():
        import gop
        assert str(gop.fps_ratio(29.97)) == "30000/1001" and gop.speed_filter(1.0, False, 24000) is None and "atempo" in gop.speed_filter(1.5, False, 24000)
        return "gộp clip OK"
    chk("module gộp clip (sau căn chỉnh)", _gop)


    def _sv():
        import suite
        if not suite.prepare():
            raise RuntimeError(suite._READY["err"][-300:])
        from subvoice import store, hosttheme
        return "SubVoice nhúng OK, dữ liệu: %s" % store.DATA
    chk("Dịch phụ đề + Lấy sub (subvoice)", _sv)

    def _tools_new():
        import importlib, tabs
        names = []
        for t in tabs.TOOLS:
            if t.source not in ("builtin", "suite"):
                importlib.import_module(t.source)
                names.append(t.key)
        from smartcut import core, story, pipeline, capcut, evenui, storyui   # noqa
        from ninhdon import engine as nd_engine, plan as nd_plan
        from datahub import packs as hub_packs, worker as hub_worker, installall as hub_installall   # noqa
        hub_keys = [p.key for p in hub_packs.make_packs()]
        from selfupdate import core as upd_core   # noqa
        upd_core.parse_ver(appinfo.VERSION)
        compile(nd_engine.WORKER_SRC, "worker.py", "exec")
        # chia doan: 3 cau du dai -> 3 doan doc, nghi 0.35s giua cau, 0.8s khi xuong dong
        pl = nd_plan.build_plan("Xin chào các bạn. Hôm nay trời đẹp quá!\nĐoạn mới bắt đầu đây.", 0.35, 0.8, 320)
        kinds = [x[0] for x in pl]
        pauses = [round(x[1], 2) for x in pl if x[0] == "pause"]
        if kinds != ["text", "pause", "text", "pause", "text"] or pauses != [0.35, 0.8]:
            raise RuntimeError("chia đoạn Ninh Đôn sai: %s" % (pl,))
        # cau qua ngan (< 10 ky tu) phai duoc gop vao cau ke tiep, khong doc roi rac
        pl = nd_plan.build_plan("Vâng. Tôi hiểu rồi.", 0.35, 0.8, 320)
        if pl != [("text", "Vâng. Tôi hiểu rồi.")]:
            raise RuntimeError("gộp câu ngắn Ninh Đôn sai: %s" % (pl,))
        # cau dai hon gioi han phai bi cat, moi doan khong vuot gioi han
        pl = nd_plan.build_plan("Một hai ba bốn năm sáu bảy tám chín mười, mười một mười hai mười ba mười bốn.", 0.35, 0.8, 30)
        if len(pl) < 2 or any(len(x[1]) > 30 for x in pl if x[0] == "text"):
            raise RuntimeError("cắt câu dài Ninh Đôn sai: %s" % (pl,))
        # [nghi Xs] theo y nguoi dung
        pl = nd_plan.build_plan("Câu thứ nhất ở đây. [nghỉ 2s] Câu thứ hai ở đây.", 0.35, 0.8, 320)
        if sum(x[1] for x in pl if x[0] == "pause") < 2:
            raise RuntimeError("thẻ [nghỉ 2s] không được hiểu: %s" % (pl,))
        ref = os.path.join(os.path.dirname(os.path.abspath(sys.modules["ninhdon.tab"].__file__)), "ref", "ninh_don_ref.wav")
        if not os.path.isfile(ref):
            raise RuntimeError("thiếu giọng mẫu đi kèm: %s" % ref)
        # Trinh doc van ban: nguon Microsoft / Azure (khong can mang): bo the cam xuc, lam sach van ban, danh sach giong; thu vien edge-tts co mat (chi bao, khong lam hong ban build)
        from ninhdon import online as nd_online
        pl = nd_plan.build_plan("Xin chào. [cười] Rất vui. [nghỉ 1s] Hết rồi nhé bạn.", 0.35, 0.8, 320, keep_tags=False)
        if any("[" in x[1] for x in pl if x[0] == "text") or sum(x[1] for x in pl if x[0] == "pause") < 1:
            raise RuntimeError("bỏ thẻ cảm xúc cho Microsoft / Azure sai: %s" % (pl,))
        if nd_online.clean_text("**Xin** chào 😀") != "Xin chào" or len(nd_online.MS_VOICES) < 10:
            raise RuntimeError("lọc văn bản / danh sách giọng Microsoft sai")
        # da ngon ngu: chia cau Trung / Nhat khong can dau cach, danh sach giong theo ngon ngu, am luong
        from ninhdon import langs as nd_langs, rounded as nd_rounded   # noqa  (rounded: giao dien bo goc cua tab)
        zh = [x[1] for x in nd_plan.build_plan("你好，欢迎收听。今天天气很好！我们出发吧？", 0.35, 0.8, 320) if x[0] == "text"]
        if zh != ["你好，欢迎收听。", "今天天气很好！", "我们出发吧？"]:
            raise RuntimeError("chia câu tiếng Trung sai: %s" % (zh,))
        cat = nd_langs.build_catalog(nd_online.ms_entries())
        have = {k for k, _, _ in cat}
        if not {"vi", "en", "zh-CN", "zh-TW", "zh-HK", "ja", "ko", "th"} <= have or len(cat) < 50:
            raise RuntimeError("danh sách ngôn ngữ giọng Microsoft thiếu: %s" % sorted(have)[:12])
        import array as _arr
        _a = _arr.array("h", [1000, -1000, 16000])
        _b = _arr.array("h")
        _b.frombytes(nd_online.gain_pcm(_a.tobytes(), 0.5))
        if list(_b) != [500, -500, 8000] or nd_online.gain_pcm(_a.tobytes(), 1.0) != _a.tobytes():
            raise RuntimeError("âm lượng sai: %s" % list(_b))
        if list(nd_plan.DEFAULT_VOICES) != ["Ninh Đôn"]:
            raise RuntimeError("giọng có sẵn phải chỉ còn Ninh Đôn: %s" % list(nd_plan.DEFAULT_VOICES))
        try:
            nd_online.edge_module()
            edge = "edge-tts " + (nd_online.edge_version() or "OK")
        except RuntimeError:
            edge = "THIẾU edge-tts (nguồn Microsoft online sẽ báo thiếu thư viện)"
        return "tab nạp được: %s; giọng mẫu + worker OK; Trình đọc văn bản: %s; gói dữ liệu: %d" % (", ".join(names), edge, len(hub_keys))
    chk("SmartCut + Ninh Đôn TTS (gói)", _tools_new)

    def _phrase_cut():
        import random
        from smartcut import story
        rnd = random.Random(3)
        words, t = [], 0.5
        for ph in range(30):
            for k in range(rnd.randint(4, 7)):
                d = rnd.uniform(0.15, 0.27)
                words.append(dict(w="tu", s=t, e=t + d))
                t += d + (rnd.uniform(0.3, 0.6) if k == 5 else rnd.uniform(0.0, 0.05))
        total = t + 0.5
        segs = [(0.5, total - 0.5, "tu " * 30)]
        sents = story.build_sentences(segs, total)
        out = []
        for pace in ("fast", "mid", "slow"):
            sl = story.make_slots_phrase(sents, words, total, pace)
            ls = [x["l"] for x in sl]
            lo, tg, hi = story.PACES[pace]
            if not sl or abs(sum(ls) - total) > 0.05:
                raise RuntimeError("%s: các cảnh không phủ kín audio (%.2f / %.2f)" % (pace, sum(ls), total))
            if min(ls) < lo - 0.05 or max(ls) > hi + 0.05:
                raise RuntimeError("%s: cảnh ngoài khoảng cho phép (%.2f–%.2f, cho phép %.1f–%.1f)" % (pace, min(ls), max(ls), lo, hi))
            if max(ls) - min(ls) < 0.4:
                raise RuntimeError("%s: các cảnh gần như bằng nhau, chưa theo nhịp lời" % pace)
            out.append("%s %d cảnh ~%.1fs" % (pace, len(sl), sum(ls) / len(ls)))
        return "; ".join(out)
    chk("SmartCut: cắt theo nhịp lời (2.5.56)", _phrase_cut)

    def _phrase_24():
        import random
        from smartcut import story
        if story.SCENE_MAX != 4.0 or story.SCENE_MIN != 2.0 or any(v[2] > 4.0 or v[0] < 2.0 or not v[0] < v[1] < v[2] for v in story.PACES.values()) or story.PACES != {"fast": (2.0, 2.3, 4.0), "mid": (2.0, 2.9, 4.0), "slow": (2.0, 3.6, 4.0)}:
            raise RuntimeError("PACES sai (mọi nhịp cảnh 2–4 giây, hay 2,3 / 2,9 / 3,6): %s" % story.PACES)
        rnd = random.Random(11)
        n = 0
        for trial in range(300):
            words, t = [], 0.4
            for ph in range(rnd.randint(1, 40)):
                for k in range(rnd.randint(3, 9)):
                    d = rnd.uniform(0.12, 0.35)
                    words.append(dict(w=rnd.choice(["tu", "tu,", "tu."]), s=t, e=t + d))
                    t += d + (rnd.uniform(0.25, 0.6) if k % 5 == 4 else rnd.uniform(0.0, 0.06))
                if trial % 3 == 0 and ph % 7 == 3:
                    t += rnd.uniform(3, 9)                       # khoảng lặng / nhạc dài
            total = t + rnd.uniform(0.0, 2.0)
            for pace, (lo, tg, hi) in story.PACES.items():
                hard = sorted(set(round(rnd.uniform(0.5, total - 0.5), 2) for _ in range(rnd.randint(0, 6)))) if trial % 2 else []
                cuts = story.phrase_cuts(words, total, lo, tg, hi, hard)
                ls = [cuts[i + 1] - cuts[i] for i in range(len(cuts) - 1)]
                n += 1
                if abs(cuts[-1] - total) > 0.02 or (total >= lo and (min(ls) < lo - 0.01 or max(ls) > hi + 0.01)) or (total < lo and len(ls) != 1):
                    raise RuntimeError("%s: cảnh ngoài khoảng của nhịp %.1f–%.1f (audio %.2fs: %.2f–%.2f)" % (pace, lo, hi, total, min(ls), max(ls)))
        return "%d ca ngẫu nhiên, mọi cảnh 2–4 giây, không cảnh nào tới 5 giây" % n
    chk("SmartCut: mọi cảnh 2–4 giây, không cảnh nào tới 5 giây (2.5.81)", _phrase_24)

    def _bgm_check():
        import numpy as np
        from smartcut import bgm
        out = []
        for k in bgm.KINDS:
            L, R = bgm.render(k)
            X = np.stack([L, R])
            if np.isnan(X).any() or float(np.abs(X).max()) > 0.95:
                raise RuntimeError("%s: nhạc nền bị vỡ tiếng / NaN" % k)
            rms = 20 * np.log10(float(np.sqrt((X ** 2).mean())) + 1e-9)
            if not -18 < rms < -12:
                raise RuntimeError("%s: mức âm lượng lạ (%.1f dBFS)" % (k, rms))
            if abs(len(L) / bgm.RATE - bgm.loop_seconds(k)) > 0.01:
                raise RuntimeError("%s: độ dài bản nhạc lệch" % k)
            out.append("%s %.0fs" % (k, bgm.loop_seconds(k)))
        tl = bgm.tiles(100.0, bgm.loop_seconds("news"))
        if abs(tl[-1][0] + tl[-1][1] - 100.0) > 0.01:
            raise RuntimeError("các đoạn lặp không phủ hết audio")
        return "nhạc nền tự tạo: " + ", ".join(out)
    chk("SmartCut: nhạc nền tự tạo (2.5.56)", _bgm_check)

    def _beat_check():
        import threading as _th
        import time as _t
        from smartcut import pipeline as _pl, asr as _asr
        got = []

        def slow(can, cb):
            for k in range(8):
                _t.sleep(0.05)
                cb(k / 8)
            return 1
        res, errs, secs = _pl.run_parallel({"a": slow, "b": lambda can, cb: 2}, {"a": lambda f: None, "b": lambda f: None}, lambda: False,
                                           beat=lambda el, sc: got.append(sorted(sc)), every=0.1)
        if res != {"a": 1, "b": 2} or errs or len(got) < 2 or "a" in got[0] or "b" not in got[0]:
            raise RuntimeError("nhật ký tiến độ không chạy đúng: %s %s" % (res, got))
        saved = (_asr.gpu_info, _asr.model_ready, _asr._load)
        try:
            _asr.gpu_info = lambda: ("need_cuda", "")
            _asr.model_ready = lambda n: True
            if _pl.pick_fast_model({"model": "large-v3"}, lambda t: None) != "small":
                raise RuntimeError("máy CPU phải dùng 'small' để nghe tiếng gốc")
            _asr.gpu_info = lambda: ("gpu", "")
            if _pl.pick_fast_model({"model": "large-v3"}, lambda t: None) != "medium":
                raise RuntimeError("máy GPU đã có 'medium': tiếng gốc nghe bằng 'medium' cho nhanh (2.6.33)")
            _asr.model_ready = lambda n: n != "medium"
            if _pl.pick_fast_model({"model": "large-v3"}, lambda t: None) != "large-v3":
                raise RuntimeError("máy GPU chưa có 'medium' phải giữ mô hình đã chọn")
            if _pl.pick_fast_model({"model": "small"}, lambda t: None) != "small":
                raise RuntimeError("máy GPU phải giữ mô hình đã chọn")
        finally:
            _asr.gpu_info, _asr.model_ready, _asr._load = saved
        return "tiến độ %d lần, chọn mô hình CPU/GPU đúng" % len(got)
    chk("SmartCut: nhật ký tiến độ phân tích (2.5.57)", _beat_check)

    def _donate():
        import donate
        b = donate.qr_bytes()
        if b[:8] != b"\x89PNG\r\n\x1a\n" or len(b) < 20000:
            raise RuntimeError("ảnh QR trong bản build bị hỏng")
        if not donate.ACC_NO.isdigit():
            raise RuntimeError("số tài khoản sai")
        return "QR %d KB" % (len(b) // 1024)

    def _license():
        import licensing
        e = licensing.selfcheck()
        if e:
            raise RuntimeError(e)
        s = licensing.status(persist=False)
        return "Ed25519 đúng chuẩn RFC 8032, mã máy %s, trạng thái: %s" % (licensing.machine_code(), s["short"] or s["mode"])

    def _ytdl():
        from ytdl import core
        if not core.have_ytdlp():
            raise RuntimeError("bản này không kèm yt-dlp (build lại bằng build.bat)")
        import yt_dlp
        from yt_dlp.extractor import gen_extractor_classes
        n = len(gen_extractor_classes())
        if n < 500:
            raise RuntimeError("yt-dlp chỉ nạp được %d trang (thiếu module extractor trong bản build)" % n)
        p = core.BulkPlan("https://a.example/1\nhttps://a.example/2")
        if p.name(1, "Tập {n}") != "Tập 02":
            raise RuntimeError("đánh số tập sai: %s" % p.name(1, "Tập {n}"))
        # tai THAT 1 tep tu may chu cuc bo bang yt-dlp (kiem tra duong mang / trich xuat / tai cua yt-dlp trong ban build)
        import http.server, socketserver, threading
        blob = bytes(range(256)) * 1024

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Content-Length", str(len(blob)))
                self.end_headers()
                self.wfile.write(blob)
            do_HEAD = do_GET

        srv = socketserver.TCPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        d = tempfile.mkdtemp(prefix="as_selftest_")
        try:
            eng = core.Engine(os.path.join(d, "cookies.txt"), lambda: None)
            iid = eng.add_item("http://127.0.0.1:%d/clip.mp4" % srv.server_address[1], "thu")
            eng.enqueue(iid, {"folder": d, "q": core.QUALITIES["Tốt nhất tương thích (MP4)"], "cookie": False, "speed": core.SPEED_MODES["Thường"]})
            eng.ensure_workers(1)
            t0 = time.time()
            while time.time() - t0 < 40 and eng.items[iid]["status"] not in ("Hoàn tất", "Lỗi"):
                time.sleep(0.1)
            if eng.items[iid]["status"] != "Hoàn tất":
                raise RuntimeError("tải thử thất bại: %s %s" % (eng.items[iid]["status"], eng.items[iid]["msg"]))
            f = os.path.join(d, "thu.mp4")
            if not os.path.isfile(f) or os.path.getsize(f) != len(blob):
                raise RuntimeError("tệp tải thử sai: %s" % os.listdir(d))
        finally:
            srv.shutdown()
            srv.server_close()
            shutil.rmtree(d, ignore_errors=True)
        try:
            import yt_dlp_ejs.yt.solver as sv
            ejs = "ejs OK" if len(sv.core()) > 1000 else "ejs THIẾU script"
        except Exception as e:
            ejs = "ejs không có (%s) — YouTube có thể không tải được" % type(e).__name__
        return "yt-dlp %s, %d trang, tải thử OK, %s" % (core.ytdlp_version(), n, ejs)
    chk("Tải video (yt-dlp)", _ytdl)
    chk("Ủng hộ tác giả (QR)", _donate)
    chk("Bản quyền (Ed25519)", _license)

    def _libs():
        import playwright.sync_api  # noqa
        from playwright._impl._driver import compute_driver_executable
        d = compute_driver_executable()
        node = d[0] if isinstance(d, (tuple, list)) else d
        if not os.path.exists(str(node)):
            raise RuntimeError("không thấy driver playwright: %s" % (node,))
        import cv2, onnxruntime
        return "playwright + driver, OpenCV %s, onnxruntime %s" % (cv2.__version__, onnxruntime.__version__)
    chk("playwright / OpenCV / onnxruntime", _libs)

    def _ocr():
        from subvoice import hardsub as H
        res = H.ocr_selftest()
        for name, ok, det in res:
            lines.append("      - OCR %-16s %s %s" % (name, "đạt" if ok else "KHÔNG ĐẠT", det))
        if not all(ok for _, ok, _ in res):
            raise RuntimeError("OCR đọc chưa đúng — xem các dòng trên")
        return "RapidOCR chạy được, đọc đúng chữ thử"
    chk("OCR (RapidOCR / ONNX)", _ocr)

    def _asr():
        import requests
        from subvoice import asr_cloud as A, slowvideo as S
        sg, _ = A.jy_sign("/lv/v1/audio_subtitle/submit", "3961234567890", ts=1700000000)
        if sg != "74431dbce0311de2ec270b99298527ee":
            raise RuntimeError("chữ ký Jianying tính sai")
        if S.atempo_chain(0.1).count("atempo") != 4:
            raise RuntimeError("xích atempo sai")
        return "requests %s; thư viện lấy sub bằng giọng nói + đổi tốc độ nạp được (không gọi mạng)" % requests.__version__
    chk("Lấy sub bằng giọng nói (thư viện)", _asr)

    def _cuefix():
        from subvoice import cuefix as CF
        rows = [dict(start=0.0, end=3.0, text="Xin chào các bạn", conf=0.9), dict(start=1.0, end=3.5, text="Xin chào các bạn", conf=0.8, rescued=True),
                dict(start=2.5, end=5.0, text="Hôm nay trời đẹp", conf=0.9)]
        out, st = CF.fix_cues(rows)
        if len(out) != 2 or CF.overlaps(out) or st["merged"] != 1:
            raise RuntimeError("làm sạch giờ sub sai: %s %s" % (out, st))
        return "gộp dòng trùng + không chồng giờ"
    chk("Làm sạch giờ sub (2.5.11)", _cuefix)

    def _clone():
        from ninhdon import clonevoice as CV
        d = tempfile.mkdtemp()
        try:
            src = os.path.join(d, "m.wav")
            with wave.open(src, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(24000)
                w.writeframes(b"\x00\x01" * 24000 * 3)
            v = {}
            nm, sec = CV.add(v, os.path.join(d, "ref"), src, " Giọng thử: ")
            if nm != "Giọng thử" or v.get(nm) != "Giọng_thử.wav" or not os.path.isfile(os.path.join(d, "ref", v[nm])):
                raise RuntimeError("thêm giọng clone sai: %s %s" % (nm, v))
            CV.rename(v, os.path.join(d, "ref"), nm, "Bản thử")
            if "Bản thử" not in v or not CV.remove(v, os.path.join(d, "ref"), "Bản thử") or v:
                raise RuntimeError("đổi tên / xóa giọng sai")
            return "thêm / đổi tên / xóa giọng clone"
        finally:
            shutil.rmtree(d, ignore_errors=True)
    chk("Giọng clone (2.5.11)", _clone)

    def _split_en():
        from ninhdon import textsplit as TS
        r = TS.split_sentences("Today we talk about Dr. Smith's study. It's late. Mr. Lee agrees e.g. on this!")
        if r != ["Today we talk about Dr. Smith's study.", "It's late.", "Mr. Lee agrees e.g. on this!"]:
            raise RuntimeError("chia câu tiếng Anh sai: %s" % r)
        if len(TS.split_sentences("Xin chào các bạn. Hôm nay trời đẹp quá! Tôi chọn phương án A. Xong.")) != 4:
            raise RuntimeError("chia câu tiếng Việt đổi")
        return "Dr. / Mr. / e.g. không cắt nhầm"
    chk("Chia câu tiếng Anh (2.5.12)", _split_en)

    def _ennum():
        from ninhdon import ennum as EN, plan as P
        a = EN.to_words("The study was published in 2024 and it was 50% of the total for $5.")
        if a != "The study was published in twenty twenty-four and it was fifty percent of the total for five dollars.":
            raise RuntimeError("đổi số sang chữ sai: %s" % a)
        vi = "Năm 2024 có 3.5 triệu người và 50% đồng ý."
        if EN.to_words(vi) != vi:
            raise RuntimeError("câu tiếng Việt bị đổi số")
        t = [x[1] for x in P.build_plan("In 2024 we had 3 of the best.", 0.3, 0.6, 200, en_numbers=True) if x[0] == "text"]
        if t != ["In twenty twenty-four we had three of the best."]:
            raise RuntimeError("kế hoạch đọc sai: %s" % t)
        return "2024 → twenty twenty-four; câu tiếng Việt giữ nguyên"
    chk("Số → chữ tiếng Anh (2.5.13)", _ennum)

    def _vinum():
        from subvoice import matching as M
        cases = [("少5,000贯，别的不要。", "Bớt một hào so với năm ngàn quan thì miễn bàn"), ("我出100贯，你们看行不行吧", "Ta ra một trăm quan tiền"),
                 ("就说送来200两黄金，不要多问", "Cứ nói mang 200 lượng vàng đến đây"), ("让人拿5,000贯到二龙寨去送给他们", "Bảo người mang 5.000 quan tiền đến Nhị Long Trại")]
        for s, t in cases:
            why = M.implausible(s, t)
            if why:
                raise RuntimeError("số viết bằng chữ / chữ số đều phải được nhận: %r → %s" % (t, why))
        if not M.implausible("一共5,000贯，少一个子都不行啊", "Tổng cộng có một khoản tiền, thiếu một đồng cũng không được"):
            raise RuntimeError("mất hẳn số mà không bị bắt")
        if M.vi_numbers("hai mươi lăm") != {25} or 1500 not in M.vi_numbers("một nghìn rưỡi"):
            raise RuntimeError("đọc số tiếng Việt sai")
        return "số viết bằng chữ không bị coi là mất số"
    chk("Dịch: số viết bằng chữ (2.5.34)", _vinum)

    def _echo_short():
        from subvoice import matching as M
        chunk = [{"n": 1133, "start": 100.0, "end": 101.0, "text": "我们走吧"}, {"n": 1134, "start": 2384.4, "end": 2385.566, "text": "啊 1,000贯"},
                 {"n": 1135, "start": 2386.0, "end": 2387.0, "text": "这大概是两千贯钱的东西了"}]
        reply = "[1133] 我们走吧 ||| Chúng ta đi thôi\n[1134] 啊 1, ||| A, một ngàn quan\n[1135] 这大概是 ||| Chỗ này đại khái hơn hai ngàn quan tiền"
        got = M.read_reply(reply, chunk, final=True)
        if sorted(got) != [1133, 1134, 1135] or got.rejected:
            raise RuntimeError("dòng mở đầu bằng cảm thán + dấu câu bị từ chối: nhận %s, từ chối %s" % (sorted(got), got.rejected))
        return "đầu câu có dấu câu / khoảng trắng vẫn khớp dòng"
    chk("Dịch: chép đầu câu có dấu câu (2.5.34)", _echo_short)

    def _marker_strip():
        import tempfile
        from subvoice import matching as M, translate as T, store
        from subvoice.srtio import strip_marker
        # Gemini web hay chep CA nhan: '[753] [753] cau goc ||| [753] ban dich' -> so chi de doi chieu, KHONG vao ban dich / file SRT
        chunk = [{"n": 753, "start": 1.0, "end": 2.0, "text": "三位若无正当缘由"}, {"n": 754, "start": 2.0, "end": 3.0, "text": "尾随他人"},
                 {"n": 755, "start": 3.0, "end": 4.0, "text": "欺世入山"}, {"n": 756, "start": 4.0, "end": 5.0, "text": "于情于理都说不过去"}]
        reply = ("[753] [753] 三位若无正当缘由 ||| [753] Ba vị nếu không có chính đáng duyên do\n[754] [754] 尾随他人 ||| [754] Bám đuôi người khác\n"
                 "[755] [755] 欺世入山 ||| [755 00:00:03,000] Khi thế nhập sơn\n[756] [756] 于情于理都说不过去 ||| [756] Về tình về lý đều không nói nổi qua")
        got = M.read_reply(reply, chunk, final=True)
        if sorted(got) != [753, 754, 755, 756] or any(v.lstrip().startswith("[") for v in got.values()):
            raise RuntimeError("bản dịch còn nhãn [số]: %r" % dict(got))
        if got.unreliable or not got.echo or len(got.verified) != 4:
            raise RuntimeError("phần chép lại có [số] làm lệch đối chiếu: unreliable=%s verified=%s" % (got.unreliable, sorted(got.verified)))
        if strip_marker("[Cười] haha") != "[Cười] haha" or strip_marker("Ba vị [5]") != "Ba vị [5]" or strip_marker("[10] 行了") != "行了":
            raise RuntimeError("gỡ nhãn sai")
        old = store.CACHE
        store.CACHE = tempfile.mkdtemp(prefix="astm")
        try:
            ent = [{"n": 1, "start": 1.0, "end": 2.0, "text": "你好"}, {"n": 2, "start": 2.0, "end": 3.0, "text": "再见"}]
            c = T.Cache(ent, "selftest-mark")
            c.put(1, "[1] Xin chào")
            c.put_part(2, "[2] 再见")
            if c.text(1) != "Xin chào" or c.text(2) != "再见":
                raise RuntimeError("bộ nhớ dịch còn nhãn: %r %r" % (c.text(1), c.text(2)))
            c.tr[1] = "[1] Xin chào"              # bản lưu từ phiên bản cũ đã dính nhãn
            c.save()
            if T.Cache(ent, "selftest-mark").text(1) != "Xin chào":
                raise RuntimeError("bản lưu cũ dính nhãn không được dọn khi nạp lại")
        finally:
            store.CACHE = old
        return "bản dịch không mang [số] / [số mốc giờ] (kể cả khi AI chép cả nhãn ở phần chép lại), đối chiếu vẫn tin cậy, bản lưu cũ được dọn"
    chk("Dịch: số thứ tự chỉ để khớp, không vào bản dịch (2.5.37)", _marker_strip)

    def _part_promote():
        import tempfile
        from subvoice import translate as T, store
        old = store.CACHE
        store.CACHE = tempfile.mkdtemp(prefix="astr")
        try:
            ent = [{"n": i, "start": float(i), "end": i + 0.9, "text": s} for i, s in enumerate(["啊 1,000贯", "这是中文一句话", "我出100贯"], 1)]
            c = T.Cache(ent, "selftest")
            c.put_part(1, "A, một ngàn quan")
            c.put_part(2, "Đây 这是中文")
            c.put_part(3, "Ta ra một trăm quan")
            c.save()
            d = T.Cache(ent, "selftest")
            st = [d.status(n) for n in (1, 2, 3)]
            if st != ["ok", "warn", "ok"]:
                raise RuntimeError("bản tạm cũ đã có chữ Việt sạch phải được nhận, còn chữ Trung thì vẫn báo: %s" % st)
        finally:
            store.CACHE = old
        return "bản tạm tô vàng cũ: dòng sạch được nhận, dòng còn chữ Trung vẫn báo"
    chk("Dịch: nhận lại bản tạm cũ (2.5.34)", _part_promote)
    def _ttsmode():
        import engine as EN
        old_ui, old_env = EN.Engine.UI_MODE, os.environ.pop("AUTOSTUDIO_TTS_MODE", None)
        try:
            got = {}
            for ui in (None, "sami", "common", "auto"):
                EN.Engine.UI_MODE = ui
                got[ui] = EN.Engine.tts_mode()
            os.environ["AUTOSTUDIO_TTS_MODE"] = "auto"
            got["env-auto"] = EN.Engine.tts_mode()
        finally:
            EN.Engine.UI_MODE = old_ui
            os.environ.pop("AUTOSTUDIO_TTS_MODE", None)
            if old_env is not None:
                os.environ["AUTOSTUDIO_TTS_MODE"] = old_env
        want = {None: "sami", "sami": "sami", "common": "common", "auto": "sami", "env-auto": "sami"}
        if got != want:
            raise RuntimeError("cách đọc sai: %s" % got)
        return "chỉ còn SAMI / Cách cũ; «auto» cũ → SAMI"
    chk("Cách đọc: SAMI / Cũ, không còn Tự động (2.5.34)", _ttsmode)

    def _gender():
        import numpy as np, gender as GD, speakers as SP
        t = np.arange(GD.SR * 2) / GD.SR
        def tone(f0):
            return sum((1.0 / h) * np.sin(2 * np.pi * h * f0 * t) for h in range(1, 12)).astype(np.float32) * 0.2
        r = GD.estimate([dict(n=1, start=0.0, end=2.0)], tone(110))[0], GD.estimate([dict(n=1, start=0.0, end=2.0)], tone(230))[0]
        if (r[0]["gender"], r[1]["gender"]) != (GD.NAM, GD.NU):
            raise RuntimeError("đo cao độ sai: %s / %s" % (r[0], r[1]))
        ents = [{"text": "[Nam] xin chào"}, {"text": "không thẻ"}]
        if SP.split_tags(ents) != 1 or ents[0]["tag"] != "[Nam]" or ents[0]["text"] != "xin chào":
            raise RuntimeError("tách thẻ sai: %s" % ents)
        return "đo cao độ giọng 110 Hz → Nam, 230 Hz → Nữ; tách / gắn thẻ Nam-Nữ"
    chk("Nam/Nữ: đo giọng gốc + thẻ (2.5.64)", _gender)

    def _stage():
        import json, tempfile, shutil
        import projects as PJ
        from smartcut import capcut as CC
        tmp = tempfile.mkdtemp(prefix="as_stage_")
        try:
            root = os.path.join(tmp, "Projects", "com.lveditor.draft")
            os.makedirs(root)
            with open(os.path.join(root, "root_meta_info.json"), "w", encoding="utf-8") as fh:
                json.dump({"all_draft_store": [], "draft_ids": 0, "root_path": root}, fh)
            st = CC.stage_root(root)
            if not st or os.path.dirname(st) != os.path.dirname(root):
                raise RuntimeError("thư mục tạm không nằm cạnh thư mục project: %r" % st)
            d = os.path.join(st, "ProjA")
            os.makedirs(d)
            with open(os.path.join(d, "draft_meta_info.json"), "w", encoding="utf-8") as fh:
                json.dump({"draft_id": PJ._PYCC_TEMPLATE_ID, "draft_name": ""}, fh)
            with open(os.path.join(d, "draft_content.json"), "w", encoding="utf-8") as fh:
                json.dump({"duration": 5000000, "tracks": [], "materials": {}}, fh)
            final = os.path.join(root, "ProjA")
            PJ.fix_meta(d, final)
            os.replace(d, final)
            CC._drop(st)
            m = json.load(open(os.path.join(final, "draft_meta_info.json"), encoding="utf-8"))
            if m["draft_id"].upper() == PJ._PYCC_TEMPLATE_ID or m["draft_name"] != "ProjA" or not m["draft_fold_path"].endswith("ProjA") or m.get("tm_duration") != 5000000:
                raise RuntimeError("draft_meta_info sai: %s" % m)
            r = PJ.register_draft(final)
            idx = json.load(open(os.path.join(root, "root_meta_info.json"), encoding="utf-8"))
            if not r.get("added") or [e["draft_name"] for e in idx["all_draft_store"]] != ["ProjA"] or idx["all_draft_store"][0]["draft_id"] != m["draft_id"]:
                raise RuntimeError("ghi danh sách sai: %s %s" % (r, idx))
            if os.path.exists(st):
                raise RuntimeError("thư mục tạm không được dọn")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return "dựng ở thư mục tạm → id riêng → đổi tên vào thư mục CapCut → ghi danh sách"
    chk("SmartCut: project dựng ở thư mục tạm rồi đổi tên (2.5.34)", _stage)

    def _restart():
        import projects as PJ
        from smartcut import capcut as CC
        keep = (CC.capcut_exe, CC._close_capcut, CC._is_running, CC._launch, PJ.register_draft)
        ev = []
        try:
            state = {"run": 3}                                   # CapCut con "chay" qua 3 lan kiem tra roi tat
            def is_running():
                state["run"] -= 1
                return state["run"] >= 0
            CC.capcut_exe = lambda: "C:/x/CapCut.exe"
            CC._close_capcut = lambda force=False: ev.append(("close", force))
            CC._is_running = is_running
            CC._launch = lambda exe: ev.append(("launch", exe))
            PJ.register_draft = lambda path, log=None: ev.append(("reg", path)) or {"ok": True}
            r = CC.restart_capcut("D:/p/P1", sleep=lambda s: None)
            if not r["ok"] or [e[0] for e in ev] != ["close", "reg", "launch"] or ev[0][1]:
                raise RuntimeError("mở lại sai thứ tự (phải đóng → ghi danh sách → mở): %s %s" % (r, ev))
            ev.clear()
            CC._is_running = lambda: True                       # CapCut khong chiu tat
            r = CC.restart_capcut("D:/p/P1", wait=0.0, sleep=lambda s: None)
            if r["ok"] or not r["stuck"] or ev != [("close", False)]:
                raise RuntimeError("CapCut không tắt mà vẫn ép/mở: %s %s" % (r, ev))
            ev.clear()
            state["run"] = 1
            CC._is_running = is_running
            r = CC.restart_capcut("D:/p/P1", force=True, sleep=lambda s: None)
            if not r["ok"] or ev[0] != ("close", True):
                raise RuntimeError("ép tắt không truyền cờ force: %s %s" % (r, ev))
            ev.clear()
            CC.capcut_exe = lambda: ""
            r = CC.restart_capcut("D:/p/P1", sleep=lambda s: None)
            if r["ok"] or ev:
                raise RuntimeError("không có CapCut.exe mà vẫn đóng CapCut: %s %s" % (r, ev))
            if "mở lại" not in CC.done_note({"added": True, "running": True}) or "mở CapCut là thấy" not in CC.done_note({"added": True, "running": False}):
                raise RuntimeError("done_note sai")
        finally:
            CC.capcut_exe, CC._close_capcut, CC._is_running, CC._launch, PJ.register_draft = keep
        return "đóng → ghi lại danh sách → mở lại CapCut; không tắt được thì không ép; không thấy CapCut.exe thì không đóng"
    chk("SmartCut: đóng/mở lại CapCut để thấy project mới (2.5.49)", _restart)

    def _models():
        import re as _re
        from subvoice import modelcache as MC
        # menu Gemini that: moi muc 2 dong = TEN CHE DO tieng Viet (tren) + TEN MODEL (duoi)
        raw = [{"text": "check\nTrả lời nhanh\n3.5 Flash-Lite"}, {"text": "Trợ giúp hằng ngày\n4 Hydrogen"}, {"text": "Lập trình & phân tích\n4 Argon"},
               {"text": "Việc phức tạp nhất\n4 Carbon"}, {"text": "Cấp độ tư duy", "popup": True}, {"text": "Cấp độ tư duy\nTiêu chuẩn"}, {"text": "Nâng cấp lên Google AI Pro"}]
        it = MC.clean(raw)
        if [i["title"] for i in it] != ["3.5 Flash-Lite", "4 Hydrogen", "4 Argon", "4 Carbon"]:
            raise RuntimeError("đọc menu model sai: %r" % [i["title"] for i in it])
        if it[1]["desc"] != "Trợ giúp hằng ngày":
            raise RuntimeError("mất tên chế độ: %r" % it[1])
        # thu tu nguoc (ten model tren, mo ta duoi) va kieu ChatGPT / Claude van dung
        if [i["title"] for i in MC.clean([{"text": "4 Hydrogen\nTrợ giúp hằng ngày"}, {"text": "GPT-5.5 Pro\nResearch-grade"}, {"text": "Haiku\nUp to 5x faster"}])] != ["4 Hydrogen", "GPT-5.5 Pro", "Haiku"]:
            raise RuntimeError("kiểu menu khác bị đọc sai")
        en = {e["label"]: e for e in MC.entries(it)}
        if not _re.search(en["4 Hydrogen"]["match"], "Trợ giúp hằng ngày\n4 Hydrogen", _re.I) or _re.search(en["4 Hydrogen"]["match"], "Lập trình & phân tích 4 Argon", _re.I):
            raise RuntimeError("biểu thức khớp 4 Hydrogen sai")
        if not _re.search(en["4 Carbon"]["match"], "4 Carbon Việc phức tạp nhất", _re.I) or _re.search(en["4 Carbon"]["match"], "4 Argon Lập trình", _re.I):
            raise RuntimeError("biểu thức khớp model sai")
        fl = MC.entries([{"title": "3.8 Flash"}, {"title": "3.8 Flash-Lite"}])
        if not _re.search(fl[0]["match"], "3.8 Flash Nhanh") or _re.search(fl[0]["match"], "3.8 Flash-Lite Nhanh"):
            raise RuntimeError("Flash khớp nhầm Flash-Lite")
        from subvoice import sites as _s
        lb = [m["label"] for m in _s.BUILTIN["gemini"]["models"]][1:]
        if lb != ["3.5 Flash-Lite", "4 Hydrogen", "4 Argon", "4 Carbon"]:
            raise RuntimeError("danh sách có sẵn sai: %r" % lb)
        return "đọc menu Gemini 2 dòng → hiện TÊN MODEL (3.5 Flash-Lite / 4 Hydrogen / 4 Argon / 4 Carbon), giữ «Trợ giúp hằng ngày», bỏ «Cấp độ tư duy», khớp đúng từng model"
    chk("Dịch: danh sách model Gemini hiện TÊN MODEL, chọn được 4 Hydrogen (2.5.36)", _models)

    def _splash():
        import tkinter as tk, splash
        r = tk.Tk()
        r.withdraw()
        try:
            sp = splash.Splash(r, "Auto Studio", "x", "thử")
            if not sp.ok:
                raise RuntimeError("không dựng được màn hình khởi động")
            sp.step(50, "50")
            sp.step(100, "100")
            sp.close()
            ov = splash.Overlay(r, "thử")
            ov.close()
        finally:
            r.destroy()
        return "thanh Loading (màn hình khởi động + tấm che + thanh chờ model) dựng được"
    chk("Thanh Loading lúc mở app (2.5.35)", _splash)

    def _ui():
        if app_class is None:
            return "bỏ qua"
        a = app_class()
        for _ in range(5):
            a.update()
        n = len(a.lane_btns)
        a.show_tab("translate")
        a.update()
        a.show_tab("asr")
        a.update()
        a.show_tab("extract")
        a.update()
        import tabs
        for t in tabs.TOOLS:
            if t.source not in ("builtin", "suite"):
                a.show_tab(t.key)
                a.update()
                v = a.views.get(t.key)
                if v is None or v.page is None:
                    raise RuntimeError("tab %s không mở được: %s" % (t.key, (v.err if v is not None else "?")[-300:]))
        a.show_tab("tts")
        a.destroy()
        return "dựng giao diện OK (%d nhóm nút, %d tab)" % (n, len(tabs.TOOLS))
    chk("giao diện Auto Studio", _ui)

    lines.append("")
    lines.append("KẾT QUẢ: " + ("TẤT CẢ OK" if not bad else "CÓ %d LỖI: %s" % (len(bad), ", ".join(bad))))
    text = "\n".join(lines) + "\n"
    for d in (appinfo.APP_DIR, os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR)):
        try:
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "selftest.txt"), "w", encoding="utf-8") as f:
                f.write(text)
            break
        except Exception:
            continue
    try:
        print(text)
    except Exception:
        pass
    return 1 if bad else 0
