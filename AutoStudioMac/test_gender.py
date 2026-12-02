# -*- coding: utf-8 -*-
"""Do Nam/Nu tu giong goc (gender.py) + gan the vao SRT. Dung giong TONG HOP (hai hoa + cong huong, cao do troi len xuong) nen chi chung minh THUAT TOAN chay dung,
KHONG chung minh do chinh xac tren giong that. Chay:  python test_gender.py"""
import os, sys, wave, tempfile, shutil, unittest
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import audio
import gender as G
import speakers as S
from subvoice import srtio


def voice(f0, dur, sr=G.SR, seed=0, jitter=0.07, fshift=1.0, pauses=True):
    """Giong tong hop: day hai hoa 1/h nhan cong huong (~700/1200/2600 Hz x fshift), cao do dao dong cham, bao nang luong nhu am tiet, co khoang lang."""
    rng = np.random.default_rng(seed)
    n = int(dur * sr)
    t = np.arange(n) / sr
    contour = f0 * (1 + jitter * np.sin(2 * np.pi * (0.7 + 0.6 * rng.random()) * t + 6 * rng.random()) + 0.03 * np.sin(2 * np.pi * 3.1 * t))
    phase = 2 * np.pi * np.cumsum(contour) / sr
    x = np.zeros(n)
    forms = [(700 * fshift, 120), (1200 * fshift, 140), (2600 * fshift, 250)]
    for h in range(1, max(2, int(3600 / f0))):
        fh = h * f0
        gain = sum(1.0 / (1.0 + ((fh - fc) / bw) ** 2) for fc, bw in forms) + 0.05
        x += (gain / h) * np.sin(h * phase + rng.random() * 6.28)
    env = 0.55 + 0.45 * np.sin(2 * np.pi * (3.5 + rng.random()) * t + 6 * rng.random())
    if pauses:
        env *= (np.sin(2 * np.pi * 0.9 * t + 6 * rng.random()) > -0.7)
    x = x * env
    return (0.4 * x / max(1e-6, np.abs(x).max())).astype(np.float32)


def with_noise(x, snr_db, seed=1):
    rng = np.random.default_rng(seed)
    p = float(np.mean(x ** 2)) + 1e-12
    n = rng.standard_normal(len(x)).astype(np.float32) * np.sqrt(p / (10 ** (snr_db / 10)))
    return (x + n).astype(np.float32)


def judge_one(x, sr=G.SR):
    return G.estimate([dict(n=1, start=0.0, end=len(x) / sr)], x, sr)[0]


class Estimator(unittest.TestCase):
    def test_male_and_female_clear(self):
        m = judge_one(voice(110, 3.0))
        f = judge_one(voice(225, 3.0, fshift=1.15))
        self.assertEqual((m["gender"], m["sure"]), (G.NAM, True), m)
        self.assertEqual((f["gender"], f["sure"]), (G.NU, True), f)
        self.assertAlmostEqual(m["f0"], 110, delta=12)
        self.assertAlmostEqual(f["f0"], 225, delta=20)

    def test_boundary_is_unsure(self):
        for f0 in (150, 165, 175):
            r = judge_one(voice(f0, 3.0))
            self.assertFalse(r["sure"], "f0=%s -> %s" % (f0, r))

    def test_silence_and_noise_are_none(self):
        self.assertIsNone(judge_one(np.zeros(8000 * 3, dtype=np.float32))["gender"])
        rng = np.random.default_rng(3)
        self.assertIsNone(judge_one((0.2 * rng.standard_normal(8000 * 3)).astype(np.float32))["gender"])

    def test_too_short_is_none(self):
        self.assertIsNone(judge_one(voice(120, 0.05, pauses=False))["gender"])

    def test_with_background_noise(self):
        ok = 0
        cases = [(105, G.NAM), (130, G.NAM), (210, G.NU), (260, G.NU)]
        for i, (f0, want) in enumerate(cases):
            r = judge_one(with_noise(voice(f0, 3.0, seed=i, fshift=1.15 if want == G.NU else 1.0), 12, seed=i))
            ok += (r["gender"] == want)
        self.assertEqual(ok, len(cases))

    def test_batch_accuracy_synthetic(self):
        rng = np.random.default_rng(7)
        total = right = sure_wrong = 0
        for i in range(60):
            male = i % 2 == 0
            f0 = rng.uniform(85, 145) if male else rng.uniform(190, 300)
            x = with_noise(voice(f0, 2.5, seed=100 + i, fshift=1.0 if male else 1.15), 15, seed=i)
            r = judge_one(x)
            total += 1
            want = G.NAM if male else G.NU
            right += (r["gender"] == want)
            sure_wrong += bool(r["gender"] and r["gender"] != want and r["sure"])
        self.assertGreaterEqual(right / total, 0.95, "dung %d/%d" % (right, total))
        self.assertEqual(sure_wrong, 0)

    def test_octave_error_guard(self):
        # nam tram (~90 Hz) co hai hoa thu 2 rat manh -> khong duoc doan thanh nu 180 Hz
        sr = G.SR
        t = np.arange(int(sr * 3)) / sr
        x = (0.5 * np.sin(2 * np.pi * 90 * t) + 1.0 * np.sin(2 * np.pi * 180 * t) + 0.5 * np.sin(2 * np.pi * 270 * t) + 0.3 * np.sin(2 * np.pi * 360 * t)).astype(np.float32)
        r = judge_one(x)
        self.assertTrue(r["gender"] is None or r["gender"] == G.NAM or not r["sure"], r)

    def test_per_cue_slicing(self):
        sr = G.SR
        pcm = np.concatenate([voice(110, 2.0, seed=1, pauses=False), np.zeros(sr), voice(230, 2.0, seed=2, fshift=1.15, pauses=False)])
        cues = [dict(n=1, start=0.0, end=2.0), dict(n=2, start=2.0, end=3.0), dict(n=3, start=3.0, end=5.0)]
        res = G.estimate(cues, pcm)
        self.assertEqual([r["gender"] for r in res], [G.NAM, None, G.NU])
        self.assertEqual(G.summary(res), dict(nam=1, nu=1, unsure=0, none=1, total=3))


class Tagging(unittest.TestCase):
    def test_tag_cues(self):
        cues = [dict(n=1, text="Xin chào"), dict(n=2, text="[Nữ] Đã có thẻ"), dict(n=3, text="Không đo được"), dict(n=4, text="Thế à")]
        out = G.tag_cues(cues, {1: G.NAM, 2: G.NAM, 3: None, 4: G.NU})
        self.assertEqual([c["text"] for c in out], ["[Nam] Xin chào", "[Nữ] Đã có thẻ", "Không đo được", "[Nữ] Thế à"])
        for c in out:                                           # the gan xong phai doc lai duoc dung bang speakers.parse
            if c["n"] in (1, 4):
                who, clean, _ = S.parse(c["text"])
                self.assertEqual(who, S.NAM if c["n"] == 1 else S.NU)
                self.assertEqual(clean, cues[c["n"] - 1 if c["n"] == 1 else 3]["text"])

    def test_find_video(self):
        d = tempfile.mkdtemp()
        try:
            for f in ("phim.mp4", "khac.mkv", "a b.mov"):
                open(os.path.join(d, f), "wb").close()
            self.assertEqual(os.path.basename(G.find_video(os.path.join(d, "phim.srt"))), "phim.mp4")
            self.assertEqual(os.path.basename(G.find_video(os.path.join(d, "phim.vi.srt"))), "phim.mp4")
            self.assertEqual(os.path.basename(G.find_video(os.path.join(d, "phim_vi.srt"))), "phim.mp4")
            self.assertEqual(os.path.basename(G.find_video(os.path.join(d, "phim (vi).srt"))), "phim.mp4")
            self.assertEqual(os.path.basename(G.find_video(os.path.join(d, "khac.nam-nu.srt"))), "khac.mkv")
            self.assertEqual(os.path.basename(G.find_video(os.path.join(d, "a b.srt"))), "a b.mov")
            self.assertEqual(G.find_video(os.path.join(d, "khong_co.srt")), "")
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TranslateKeepsTags(unittest.TestCase):
    """Dich: the [Nam]/[Nu] tach ra truoc khi gui AI, luu ban dich gan lai dung dong (moc gio / so thu tu goc khong doi)."""

    def setUp(self):
        from subvoice import store
        self.store = store
        self.old_cache = store.CACHE
        store.CACHE = tempfile.mkdtemp(prefix="gdc")
        self.d = tempfile.mkdtemp(prefix="gds")

    def tearDown(self):
        shutil.rmtree(self.store.CACHE, ignore_errors=True)
        shutil.rmtree(self.d, ignore_errors=True)
        self.store.CACHE = self.old_cache

    def make(self):
        src = os.path.join(self.d, "phim.srt")
        with open(src, "w", encoding="utf-8-sig", newline="") as f:
            f.write("7\r\n00:00:01,000 --> 00:00:02,500\r\n[Nam] 你去哪里？\r\n\r\n8\r\n00:00:03,000 --> 00:00:04,000\r\n[Nữ] 我回家。\r\n\r\n"
                    "9\r\n00:00:05,000 --> 00:00:06,000\r\n要下雨了。\r\n\r\n10\r\n00:00:07,000 --> 00:00:08,000\r\n- [Nam] 好\r\n- [Nữ] 行\r\n")
        return src, srtio.load_srt(src)

    def test_split_and_message_has_no_tags(self):
        from subvoice import translate as T
        src, ents = self.make()
        self.assertEqual(S.split_tags(ents), 2)                                   # dong 4 co hai nguoi noi -> de nguyen
        self.assertEqual([e.get("tag") for e in ents], ["[Nam]", "[Nữ]", None, None])
        self.assertEqual([e["text"] for e in ents][:3], ["你去哪里？", "我回家。", "要下雨了。"])
        msg = T.build_message("Dịch sang tiếng Việt.", ents[:3], "lines") + T.build_message("x", ents[:3], "srt")
        for bad in ("[Nam]", "[Nữ]", "Nam]", "Nữ]"):
            self.assertNotIn(bad, msg)

    def test_save_output_puts_tags_back(self):
        from subvoice import translate as T
        src, ents = self.make()
        S.split_tags(ents)
        cache = T.Cache(ents, "test")
        cache.put(1, "Anh đi đâu đấy?")
        cache.put(2, "Em về nhà.")
        cache.put(3, "Trời sắp mưa.")
        cache.put(4, "Được")
        p, miss = T.save_output(ents, cache, src, "test", self.d)
        self.assertEqual(miss, 0)
        got = srtio.load_srt(p)
        self.assertEqual([e["text"] for e in got], ["[Nam] Anh đi đâu đấy?", "[Nữ] Em về nhà.", "Trời sắp mưa.", "Được"][:3] + [got[3]["text"]])
        self.assertEqual([e["ts"] for e in got][:3], ["00:00:01,000 --> 00:00:02,500", "00:00:03,000 --> 00:00:04,000", "00:00:05,000 --> 00:00:06,000"])
        self.assertEqual([e["idx"] for e in got], ["7", "8", "9", "10"])                  # so thu tu goc khong doi
        for e in got[:2]:                                                                 # doc lai bang bo tach cua Long tieng phai ra dung nguoi noi + chu sach
            who, clean, _ = S.parse(e["text"])
            self.assertIn(who, (S.NAM, S.NU))
            self.assertNotIn("[", clean)

    def test_untranslated_line_keeps_tag_and_original_text(self):
        from subvoice import translate as T
        src, ents = self.make()
        S.split_tags(ents)
        cache = T.Cache(ents, "test2")
        cache.put(2, "Em về nhà.")                                                         # dong 1 chua dich -> giu chu goc nhung van mang the
        p, miss = T.save_output(ents, cache, src, "test2", self.d)
        self.assertGreaterEqual(miss, 1)
        got = [e["text"] for e in srtio.load_srt(p)]
        self.assertEqual(got[0], "[Nam] 你去哪里？")
        self.assertEqual(got[1], "[Nữ] Em về nhà.")

    def test_user_typed_tag_is_not_doubled(self):
        from subvoice import translate as T
        src, ents = self.make()
        S.split_tags(ents)
        cache = T.Cache(ents, "test3")
        cache.put(1, "[Nam] Anh đi đâu đấy?", edited=True)
        p, _ = T.save_output(ents, cache, src, "test3", self.d)
        self.assertEqual(srtio.load_srt(p)[0]["text"], "[Nam] Anh đi đâu đấy?")

    def test_files_without_tags_are_untouched(self):
        from subvoice import translate as T
        src = os.path.join(self.d, "plain.srt")
        with open(src, "w", encoding="utf-8") as f:
            f.write("1\n00:00:01,000 --> 00:00:02,000\nXin chào\n")
        ents = srtio.load_srt(src)
        self.assertEqual(S.split_tags(ents), 0)
        self.assertNotIn("tag", ents[0])
        cache = T.Cache(ents, "t4")
        cache.put(1, "Hello")
        p, _ = T.save_output(ents, cache, src, "t4", self.d)
        self.assertEqual(srtio.load_srt(p)[0]["text"], "Hello")


NEED_FF = unittest.skipUnless(audio.have_ffmpeg() or shutil.which("ffmpeg"), "cần ffmpeg")      # runner Mac của CI chưa có ffmpeg ở bước test


def write_wav(path, x, sr):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


class SrtFile(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        sr = 16000
        a, b, c = voice(110, 2.0, sr, seed=1, pauses=False), voice(235, 2.0, sr, seed=2, fshift=1.15, pauses=False), voice(155, 2.0, sr, seed=3, pauses=False)
        gap = np.zeros(int(0.5 * sr), dtype=np.float32)
        self.pcm = np.concatenate([a, gap, b, gap, c, gap, np.zeros(sr, dtype=np.float32)])
        self.wav = os.path.join(self.d, "clip.wav")
        write_wav(self.wav, self.pcm, sr)
        self.cues = [dict(start=0.0, end=2.0, text="Anh đi đâu đấy?"), dict(start=2.5, end=4.5, text="Em về nhà."), dict(start=5.0, end=7.0, text="Thế à."), dict(start=7.5, end=8.5, text="(im lặng)")]

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def run_tag(self, cues, speed=1.0):
        srt = os.path.join(self.d, "clip.srt")
        srtio.write_srt(cues, srt)
        logs = []
        r = G.tag_srt_file(srt, self.wav, speed=speed, log=logs.append)
        return srt, r, logs

    @NEED_FF
    def test_real_ffmpeg_end_to_end(self):
        srt, r, logs = self.run_tag(self.cues)
        got = srtio.load_srt(srt)
        self.assertEqual([c["text"] for c in got][:2], ["[Nam] Anh đi đâu đấy?", "[Nữ] Em về nhà."])
        self.assertTrue(got[3]["text"] == "(im lặng)")                       # doan lang -> khong gan the
        self.assertEqual([(round(c["start"], 2), round(c["end"], 2)) for c in got], [(0.0, 2.0), (2.5, 4.5), (5.0, 7.0), (7.5, 8.5)])   # moc gio khong doi
        self.assertEqual((r["nam"] >= 1, r["nu"] >= 1, r["none"] >= 1), (True, True, True))
        with open(r["report"], encoding="utf-8-sig") as f:
            rep = f.read()
        self.assertIn("Dòng 4", rep)                                          # dong khong do duoc phai nam trong bao cao de nguoi dung nghe lai
        self.assertIn("Dòng 3", rep)                                          # 155 Hz: vung khong chac -> phai bao
        self.assertNotIn("Dòng 1 ", rep)
        self.assertTrue(any("Gắn thẻ Nam/Nữ" in s for s in logs))

    @NEED_FF
    def test_speed_scaled_srt_measures_original_video(self):
        # SRT cua video da tang toc x2 -> moc gio = goc / 2; phai do tren video goc o start*2
        half = [dict(start=c["start"] / 2, end=c["end"] / 2, text=c["text"]) for c in self.cues]
        srt, r, _ = self.run_tag(half, speed=2.0)
        got = [c["text"] for c in srtio.load_srt(srt)]
        self.assertEqual(got[:2], ["[Nam] Anh đi đâu đấy?", "[Nữ] Em về nhà."])

    @NEED_FF
    def test_already_tagged_lines_are_kept_and_rerun_is_stable(self):
        cues = [dict(c) for c in self.cues]
        cues[0]["text"] = "[Nữ] Anh đi đâu đấy?"                              # nguoi dung da tu sua the -> khong ghi de
        srt, _, _ = self.run_tag(cues)
        first = [c["text"] for c in srtio.load_srt(srt)]
        self.assertEqual(first[0], "[Nữ] Anh đi đâu đấy?")
        G.tag_srt_file(srt, self.wav)                                         # chay lai lan 2: khong them the thu hai
        again = [c["text"] for c in srtio.load_srt(srt)]
        self.assertEqual(first, again)

    @NEED_FF
    def test_keeps_original_timestamp_line_idx_and_crlf(self):
        srt = os.path.join(self.d, "clip.srt")
        with open(srt, "w", encoding="utf-8-sig", newline="") as f:
            f.write("5\r\n00:00:00,000 --> 00:00:02,000\r\nAnh đi đâu đấy?\r\n\r\n6\r\n00:00:02,500 --> 00:00:04,500\r\nEm về nhà.\r\n")
        G.tag_srt_file(srt, self.wav)
        with open(srt, "rb") as f:
            raw = f.read()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf5\r\n00:00:00,000 --> 00:00:02,000\r\n[Nam] Anh"), raw[:60])
        self.assertIn(b"\r\n6\r\n00:00:02,500 --> 00:00:04,500\r\n[N", raw)
        self.assertNotIn(b"\n\n", raw.replace(b"\r\n", b""))

    def test_missing_audio_raises_clear_error(self):
        srt = os.path.join(self.d, "x.srt")
        srtio.write_srt(self.cues, srt)
        with self.assertRaises(Exception):
            G.tag_srt_file(srt, os.path.join(self.d, "khong_co.mp4"))

    def test_empty_srt(self):
        srt = os.path.join(self.d, "e.srt")
        open(srt, "w").close()
        self.assertIsNone(G.tag_srt_file(srt, self.wav))


if __name__ == "__main__":
    unittest.main(verbosity=1)
