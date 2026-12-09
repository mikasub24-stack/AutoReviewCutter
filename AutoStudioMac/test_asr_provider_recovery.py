"""Offline tests for the three provider failures reported from Windows."""
from pathlib import Path
import tempfile
from unittest import TestCase, mock

import requests
from subvoice import asr_cloud as a


class ProviderRecovery(TestCase):
    def test_jianying_3512_is_a_plain_device_error_with_one_call(self):
        r = mock.Mock()
        r.json.return_value = {"ret": 3512, "errmsg": "invalid subtitle device id"}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict("os.environ", {"AUTOSTUDIO_JIANYING_TDID_FILE": str(Path(d) / "g.txt")}):
            j = a.Jianying()
            with mock.patch.object(j.h, "call", return_value=r) as call:
                with self.assertRaisesRegex(a.JianyingDevice, "3512"):
                    j._api("/mock", {}, "gửi yêu cầu nhận dạng")
                self.assertEqual(call.call_count, 1)
        self.assertFalse(issubclass(a.JianyingDevice, a.ProviderRejected))       # nhu ban 2.6.8: khong «dung han» ca hang doi

    def test_capcut_429_is_retried_like_before_then_reported_as_http_429(self):
        r = mock.Mock(status_code=429, text="", headers={"retry-after": "75"})
        r.headers = requests.structures.CaseInsensitiveDict(r.headers)
        s = mock.Mock()
        s.request.return_value = r
        with mock.patch.object(a, "_sleep") as pause:
            with self.assertRaisesRegex(requests.RequestException, "HTTP 429"):
                a._CcSession(lambda: False, s).get("https://example.invalid/mock")
        self.assertEqual(s.request.call_count, 4)
        self.assertEqual(pause.call_count, 4)

    def _capcut(self, replies):
        c = mock.Mock()
        c.upload_audio.return_value = mock.Mock(vid="video", md5="fake", duration_ms=1000)
        c.create_stt_task.return_value = {"ret": 0, "data": {"tasks": [{"id": "id", "token": "token"}]}}
        c.query_stt_task.side_effect = replies
        return c

    def test_capcut_3100_waits_and_asks_again_about_the_same_task(self):
        done = {"ret": 0, "data": {"tasks": [{"id": "id", "status": "success", "payload": {"utterances": [{"start_time": 0, "end_time": 900, "text": "xin chao"}]}}]}}
        limited = {"ret": 3100, "errmsg": "task rate limit"}
        c = self._capcut([limited, limited, done])
        notes = []
        with tempfile.TemporaryDirectory() as d, mock.patch.object(a, "_sleep") as pause:
            cc = a.CapCut(client_factory=lambda _: c, debug_dir=d)
            cc.note = notes.append
            rows = cc.transcribe("fake.mp3")
        self.assertEqual(rows[0]["text"], "xin chao")
        self.assertEqual(c.query_stt_task.call_count, 3)
        self.assertEqual((c.upload_audio.call_count, c.create_stt_task.call_count), (1, 1))          # khong tai len lai, khong tao tac vu moi
        waits = [x.args[0] for x in pause.call_args_list if x.args[0] >= 5]
        self.assertTrue(any(5.0 <= w <= 7.0 for w in waits) and any(9.0 <= w <= 11.0 for w in waits), waits)      # nghi 6 s roi 10 s (+-10%)
        self.assertEqual(len(notes), 2)
        self.assertIn("lần 1/%d" % len(a.CC_RATE_WAITS), notes[0])

    def test_capcut_http_429_while_polling_also_waits_instead_of_failing(self):
        done = {"ret": 0, "data": {"tasks": [{"id": "id", "status": "success", "payload": {"utterances": [{"start_time": 0, "end_time": 900, "text": "ok"}]}}]}}
        c = self._capcut([requests.RequestException("HTTP 429"), done])
        with tempfile.TemporaryDirectory() as d, mock.patch.object(a, "_sleep"):
            rows = a.CapCut(client_factory=lambda _: c, debug_dir=d).transcribe("fake.mp3")
        self.assertEqual(rows[0]["text"], "ok")
        self.assertEqual(c.query_stt_task.call_count, 2)

    def test_capcut_that_never_stops_limiting_ends_with_a_clear_stop_and_no_resubmit(self):
        c = self._capcut(lambda *x, **k: {"ret": 3100, "errmsg": "task rate limit"})
        with tempfile.TemporaryDirectory() as d, mock.patch.object(a, "_sleep"):
            cc = a.CapCut(client_factory=lambda _: c, debug_dir=d)
            with self.assertRaisesRegex(a.ProviderRejected, "3100.*Đã dừng gửi thêm"):
                cc.transcribe("fake.mp3")
        self.assertEqual(c.query_stt_task.call_count, len(a.CC_RATE_WAITS) + 1)
        self.assertEqual((c.upload_audio.call_count, c.create_stt_task.call_count), (1, 1))

    def test_capcut_polls_slower_than_before(self):
        proc = {"ret": 0, "data": {"tasks": [{"id": "id", "status": "processing"}]}}
        done = {"ret": 0, "data": {"tasks": [{"id": "id", "status": "success", "payload": {"utterances": []}}]}}
        c = self._capcut([proc, proc, proc, done])
        with tempfile.TemporaryDirectory() as d, mock.patch.object(a, "_sleep") as pause:
            a.CapCut(client_factory=lambda _: c, debug_dir=d).transcribe("fake.mp3")
        gaps = [x.args[0] for x in pause.call_args_list]
        self.assertTrue(all(g >= 2.2 for g in gaps), gaps)                       # truoc day 1.5 giay -> bi 3100 sau vai lan hoi

    def test_bilibili_upload_reservation_retries_with_waits_after_resets(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(a, "_bc_check"), mock.patch.object(a, "_bc_pace"), mock.patch.object(a, "_sleep") as pause:
            audio = Path(d) / "fake.mp3"
            audio.write_bytes(b"fake")
            session = mock.Mock()
            session.request.side_effect = requests.ConnectionError("Connection aborted / 10054")
            bili = a.Bilibili(session=session)
            with self.assertRaisesRegex(a.BiliUploadReset, "4 lần liên tiếp"):
                bili._submit(str(audio), lambda *_: None)
            self.assertEqual(session.request.call_count, len(a.BC_RESET_WAITS) + 1)
            self.assertEqual([x.args[0] for x in pause.call_args_list], list(a.BC_RESET_WAITS))

    def _resp(self, obj, status=200, headers=None):
        r = requests.Response()
        r.status_code = status
        r._content = (obj if isinstance(obj, bytes) else __import__("json").dumps(obj).encode("utf-8"))
        r.headers.update(headers or {})
        return r

    def _bili(self, replies):
        session = mock.Mock()
        session.request.side_effect = replies
        return a.Bilibili(session=session), session

    RESULT = {"code": 0, "data": {"state": 4, "result": '{"utterances":[{"transcript":"xin chao","start_time":0,"end_time":900}]}'}}

    def test_bilibili_poll_reset_waits_and_asks_again_without_reuploading(self):
        bili, session = self._bili([requests.ConnectionError("10054"), requests.ReadTimeout("read timed out"), self._resp(self.RESULT)])
        with mock.patch.object(a, "_bc_check"), mock.patch.object(a, "_bc_pace"), mock.patch.object(a, "_sleep") as pause:
            rows = bili._poll("task1", lambda *_: None, 420.0)
        self.assertEqual(rows[0]["text"], "xin chao")
        self.assertEqual(session.request.call_count, 3)
        self.assertEqual([x.args[0] for x in pause.call_args_list][:2], list(a.BC_POLL_RETRY[:2]))

    def test_bilibili_poll_gives_up_after_the_bounded_number_of_resets(self):
        bili, session = self._bili(requests.ConnectionError("10054"))
        with mock.patch.object(a, "_bc_check"), mock.patch.object(a, "_bc_pace"), mock.patch.object(a, "_sleep"):
            with self.assertRaises(a.HttpFail):
                bili._poll("task1", lambda *_: None, 420.0)
        self.assertEqual(session.request.call_count, len(a.BC_POLL_RETRY) + 1)

    def test_bilibili_poll_http_412_is_still_a_stop_not_a_retry(self):
        bili, session = self._bili([self._resp({"code": 0}, status=412)])
        with mock.patch.object(a, "_bc_check"), mock.patch.object(a, "_bc_pace"), mock.patch.object(a, "_sleep"):
            with self.assertRaises(a.BiliBlocked):
                bili._poll("task1", lambda *_: None, 420.0)
        self.assertEqual(session.request.call_count, 1)
        a._bc_ban[0] = None

    def test_bilibili_task_failure_is_resubmitted_once(self):
        bili, _ = self._bili([])
        calls = {"submit": 0}

        def submit(path, progress):
            calls["submit"] += 1
            return "task%d" % calls["submit"]
        polls = []

        def poll(tid, progress, timeout):
            polls.append(tid)
            if tid == "task1":
                raise a.BiliTaskFailed("Bilibili báo nhận dạng thất bại.")
            return [{"start_ms": 0, "end_ms": 900, "text": "ok"}]
        notes = []
        bili.note = notes.append
        with mock.patch.object(a, "_bc_check"), mock.patch.object(a, "_sleep"), mock.patch.object(bili, "_submit", side_effect=submit), mock.patch.object(bili, "_poll", side_effect=poll):
            rows = bili.transcribe("x.mp3")
        self.assertEqual(rows[0]["text"], "ok")
        self.assertEqual((calls["submit"], polls), (2, ["task1", "task2"]))
        self.assertEqual(len(notes), 1)

    def test_bilibili_task_failure_twice_is_reported_not_looped(self):
        bili, _ = self._bili([])
        with mock.patch.object(a, "_bc_check"), mock.patch.object(a, "_sleep"), mock.patch.object(bili, "_submit", return_value="t") as sub, \
                mock.patch.object(bili, "_poll", side_effect=a.BiliTaskFailed("Bilibili báo nhận dạng thất bại.")):
            with self.assertRaisesRegex(a.Fatal, "thất bại"):
                bili.transcribe("x.mp3")
        self.assertEqual(sub.call_count, 2)

    def test_bilibili_upload_part_timeout_is_retried_before_the_chunk_fails(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(a, "_bc_check"), mock.patch.object(a, "_bc_pace"), mock.patch.object(a, "_sleep"):
            audio = Path(d) / "fake.mp3"
            audio.write_bytes(b"x" * 10)
            create = {"code": 0, "data": {"upload_urls": ["https://up.example.test/p1"], "per_size": 100, "in_boss_key": "k", "resource_id": "r", "upload_id": "u"}}
            complete = {"code": 0, "data": {"download_url": "https://dl.example.test/f"}}
            task = {"code": 0, "data": {"task_id": "t1"}}
            put_ok = self._resp(b"", headers={"Etag": "e1"})
            bili, session = self._bili([self._resp(create), requests.ReadTimeout("read timed out"), requests.ConnectionError("10054"), put_ok, self._resp(complete), self._resp(task)])
            tid = bili._submit(str(audio), lambda *_: None)
        self.assertEqual(tid, "t1")
        self.assertEqual(session.request.call_count, 6)                          # tao cho + PUT x3 (2 loi) + chot + tao tac vu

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
