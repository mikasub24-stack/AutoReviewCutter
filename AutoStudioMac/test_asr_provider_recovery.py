"""Offline tests for the three provider failures reported from Windows."""
from pathlib import Path
import tempfile
from unittest import TestCase, mock

import requests
from subvoice import asr_cloud as a


class ProviderRecovery(TestCase):
    def test_jianying_3512_reports_official_export_without_more_calls(self):
        r = mock.Mock()
        r.json.return_value = {"ret": 3512, "errmsg": "invalid subtitle device id"}
        j = a.Jianying()
        with mock.patch.object(j.h, "call", return_value=r) as call:
            with self.assertRaisesRegex(a.ProviderRejected, "3512.*xuất phụ đề SRT"):
                j._api("/mock", {}, "gửi yêu cầu nhận dạng")
            self.assertEqual(call.call_count, 1)

    def test_capcut_rate_limit_does_not_retry_an_http_request(self):
        r = mock.Mock(status_code=429, text="", headers={"retry-after": "75"})
        r.headers = requests.structures.CaseInsensitiveDict(r.headers)
        s = mock.Mock()
        s.request.return_value = r
        with self.assertRaisesRegex(a.ProviderRejected, "75 giây"):
            a._CcSession(lambda: False, s).get("https://example.invalid/mock")
        self.assertEqual(s.request.call_count, 1)

    def test_capcut_3100_stops_polling_without_resubmitting_audio(self):
        c = mock.Mock()
        c.upload_audio.return_value = mock.Mock(vid="video", md5="fake", duration_ms=1000)
        c.create_stt_task.return_value = {"ret": 0, "data": {"tasks": [{"id": "id", "token": "token"}]}}
        c.query_stt_task.return_value = {"ret": 3100, "errmsg": "task rate limit"}
        with tempfile.TemporaryDirectory() as d:
            cc = a.CapCut(client_factory=lambda _: c, debug_dir=d)
            with self.assertRaisesRegex(a.ProviderRejected, "3100.*Đã dừng gửi thêm"):
                cc.transcribe("fake.mp3")
        self.assertEqual(c.query_stt_task.call_count, 1)
        self.assertEqual(c.create_stt_task.call_count, 1)
        self.assertEqual(c.upload_audio.call_count, 1)

    def test_bilibili_upload_reservation_retries_only_once_after_reset(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(a, "_bc_check"), mock.patch.object(a, "_bc_pace"), mock.patch.object(a, "_sleep") as pause:
            audio = Path(d) / "fake.mp3"
            audio.write_bytes(b"fake")
            session = mock.Mock()
            session.request.side_effect = requests.ConnectionError("Connection aborted / 10054")
            bili = a.Bilibili(session=session)
            with self.assertRaisesRegex(a.BiliUploadReset, "hai lần"):
                bili._submit(str(audio), lambda *_: None)
            self.assertEqual(session.request.call_count, 2)
            self.assertEqual(pause.call_count, 1)

    def test_refusal_stops_queue_and_preserves_previous_chunk_and_original_srt(self):
        cases = [
            ("jianying", a.ProviderRejected("Jianying 3512")),
            ("capcut", a.ProviderRejected("CapCut 3100")),
            ("bilibili", a.BiliUploadReset("Bilibili mất kết nối")),
        ]
        for server, failure in cases:
            with self.subTest(server=server), tempfile.TemporaryDirectory() as d:
                video = Path(d) / "3h.mp4"
                video.write_bytes(b"fixture")
                original = video.with_suffix(".srt")
                original.write_bytes(b"keep the input SRT unchanged")
                cache_dir = str(Path(d) / "cache")
                opts = dict(server=server, fallback=False, clean=False, deep=False,
                            gap_check=False, gap_retry=False, regroup=False,
                            chunk=10.0, workers=1, cache_dir=cache_dir,
                            speed=0.85, language="zh-CN")
                srv = mock.Mock(name="provider")
                srv.name = server
                rows = [{"start_ms": 0, "end_ms": 2000, "text": "字幕"}]
                srv.transcribe.side_effect = [rows, failure]
                def make_audio(_v, _a, _b, name, _c, _stop):
                    return name
                with mock.patch.object(a, "probe", return_value={"duration": 30, "has_audio": True}), \
                     mock.patch.object(a, "detect_silences", return_value=[]), \
                     mock.patch.object(a, "make_audio", side_effect=make_audio), \
                     mock.patch.object(a, "make_server", return_value=srv):
                    with self.assertRaisesRegex(a.Fatal, "giữ lại 1 đoạn"):
                        a.transcribe_video(str(video), opts=opts)
                self.assertEqual(srv.transcribe.call_count, 2)
                cache = a.ChunkCache(cache_dir, str(video), server, "zh-CN" if server == "capcut" else "")
                self.assertEqual(cache.load(0, 10, ""), rows)
                self.assertEqual(original.read_bytes(), b"keep the input SRT unchanged")
