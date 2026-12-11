# -*- coding: utf-8 -*-
"""Doan khong co tieng khong duoc gui len may chu; may chu khong doc duoc tep thi ma hoa lai roi gui lai (loi Jianying 12301022 tren may khach)."""
import os, shutil, subprocess, tempfile, unittest
from pathlib import Path
from unittest import mock

from subvoice import asr_cloud as a

CUSTOMER = ("Jianying: Jianying báo lỗi ở bước «lấy kết quả» (mã 12301022): FFmpeg Error: [ b'[mp3 @ 0x562729762440] Failed to read frame size: "
            "Could not seek to 1026.\\n/tmp/tmp7dapqg26for_cap... ]")


class DecodeWords(unittest.TestCase):
    def test_customer_message_is_a_decode_error(self):
        self.assertTrue(a.is_decode_error(a.Fatal(CUSTOMER)))

    def test_network_and_device_errors_are_not(self):
        for t in ("Jianying báo lỗi (mã 3512 invalid subtitle device id)", "read timed out", "HTTP 429", "Jianying — tải âm thanh lên không thành công"):
            self.assertFalse(a.is_decode_error(a.Fatal(t)), t)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "can ffmpeg")
class RealEncode(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.base = os.path.join(self.t.name, "base.wav")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:d=10", "-ac", "1", "-ar", "16000", self.base], check=True)
        self.ff = mock.patch.object(a, "ffmpeg", return_value=shutil.which("ffmpeg"))
        self.ff.start()

    def tearDown(self):
        self.ff.stop()
        self.t.cleanup()

    def readable(self, path):
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True)
        return r.returncode == 0 and not r.stderr.strip() and float(r.stdout.strip()) > 0

    def test_chunk_past_the_end_of_the_audio_is_not_sent(self):
        for ss in (10.5, 12.0):
            dst = os.path.join(self.t.name, "p%s" % ss)
            self.assertIsNone(a.make_audio(self.base, ss, ss + 5, dst, ""), ss)
            self.assertEqual([f for f in os.listdir(self.t.name) if f.startswith("p%s" % ss)], [])

    def test_normal_chunk_and_plain_reencode_are_readable(self):
        for plain in (False, True):
            f = a.make_audio(self.base, 2.0, 5.0, os.path.join(self.t.name, "c%d" % plain), "", plain=plain)
            self.assertTrue(f and f.endswith(".mp3") and self.readable(f), plain)

    def test_short_real_chunk_still_goes_out(self):
        f = a.make_audio(self.base, 9.0, 9.5, os.path.join(self.t.name, "s"), "")
        self.assertTrue(f and self.readable(f))


class Queue(unittest.TestCase):
    def run_video(self, make_audio, transcribe, dur=8, chunk=10.0):
        with tempfile.TemporaryDirectory() as d:
            video = Path(d) / "v.mp4"
            video.write_bytes(b"fixture")
            opts = dict(server="jianying", fallback=False, clean=False, deep=False, gap_check=False, gap_retry=False, regroup=False, chunk=chunk, workers=1)
            srv = mock.Mock(name="provider")
            srv.name = "Jianying"
            srv.transcribe.side_effect = transcribe
            with mock.patch.object(a, "probe", return_value={"duration": dur, "has_audio": True}), mock.patch.object(a, "detect_silences", return_value=[]), \
                 mock.patch.object(a, "make_audio", side_effect=make_audio) as ma, mock.patch.object(a, "make_server", return_value=srv), mock.patch.object(a, "_sleep"):
                try:
                    res = a.transcribe_video(str(video), opts=opts)
                    err = None
                except a.Fatal as e:
                    res, err = None, e
            return res, err, srv, ma

    ROWS = [{"start_ms": 0, "end_ms": 2000, "text": "字幕"}]

    def test_decode_error_reencodes_once_and_resends(self):
        calls = []

        def make_audio(_v, _a, _b, name, _c, _stop, plain=False):
            calls.append(plain)
            return name

        res, err, srv, ma = self.run_video(make_audio, [a.Fatal(CUSTOMER), self.ROWS])
        self.assertIsNone(err, err)
        self.assertEqual(srv.transcribe.call_count, 2)
        self.assertEqual(calls, [False, True])               # lan 2 ma hoa lai kieu gon
        self.assertTrue(res["entries"])

    def test_decode_error_that_repeats_gives_up_instead_of_looping(self):
        def make_audio(_v, _a, _b, name, _c, _stop, plain=False):
            return name

        res, err, srv, ma = self.run_video(make_audio, [a.Fatal(CUSTOMER)] * 20)
        self.assertIsNotNone(err)
        self.assertLessEqual(srv.transcribe.call_count, 4)

    def test_chunk_without_audio_is_skipped_without_calling_the_server(self):
        seen = []

        def make_audio(_v, _a, _b, name, _c, _stop, plain=False):
            seen.append((_a, _b))
            return None if _a >= 10 else name

        res, err, srv, ma = self.run_video(make_audio, [self.ROWS, self.ROWS], dur=30, chunk=10.0)
        self.assertIsNone(err, err)
        self.assertEqual(len(seen), 3)
        self.assertTrue(res["entries"])
        self.assertEqual(srv.transcribe.call_count, 1)                  # chi doan 0-10 s co tieng; hai doan sau khong gui


if __name__ == "__main__":
    unittest.main()
