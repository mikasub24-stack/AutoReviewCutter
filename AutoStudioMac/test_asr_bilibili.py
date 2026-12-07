# -*- coding: utf-8 -*-
"""«Lay sub Bilibili» (subvoice/asr_cloud.Bilibili = Bijian / 必剪) voi may chu Bilibili GIA chay trong tien trinh (khong goi mang):
xin tai nguyen -> PUT tung phan (kem Etag) -> chot -> tao tac vu -> hoi ket qua; bao loi ro khi may chu tu choi; khong tu chuyen sang hang khac."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from requests.adapters import BaseAdapter
from subvoice import asr_cloud as A
from subvoice.store import Fatal

A._sleep = lambda sec, cancel: None            # khong cho that
PART = 100 * 1024


class FakeBilibili(BaseAdapter):
    def __init__(self, mode="ok", parts=3):
        super().__init__()
        self.mode, self.parts, self.calls, self.poll = mode, parts, [], 0
        self.parts_got, self.headers_seen, self.commit, self.task = [], [], None, None
        self.blocked, self.get_uas = 0, []
        self.bad_ct, self.creates, self.block_n, self.task_creates = 0, 0, 0, 0
        self.cookie_by_host = {}                       # host -> danh sach gia tri tieu de «Cookie» (None = khong co) cua tung yeu cau

    def html412(self, req):
        """Trang chan that cua Bilibili (chong quet tu dong): HTML, khong phai JSON."""
        r = requests.Response()
        r.status_code = 412
        r._content = b'<!DOCTYPE html><html lang="zh-cn"><head><meta http-equiv="Access-Control-Allow-Origin" content="*" /><meta http-equiv="Page-Enter" content="blendTrans(Duration=0.5)" /></head></html>'
        r.url, r.request = req.url, req
        r.headers["Content-Type"] = "text/html"
        return r

    def close(self):
        pass

    def reply(self, req, status, obj, headers=None):
        r = requests.Response()
        r.status_code = status
        r._content = json.dumps(obj).encode("utf-8")
        r.url, r.request = req.url, req
        r.headers["Content-Type"] = "application/json"
        r.headers.update(headers or {})
        return r

    def send(self, req, **kw):
        u = urlsplit(req.url)
        h = {k.lower(): v for k, v in req.headers.items()}
        body = req.body
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.calls.append((req.method, u.netloc, u.path))
        self.cookie_by_host.setdefault(u.netloc, []).append(h.get("cookie"))
        if u.netloc == "member.bilibili.com":
            self.headers_seen.append(h)
            if self.mode == "create_blocked_long" and u.path.endswith("/resource/create") and self.blocked < self.block_n:
                self.blocked += 1
                return self.html412(req)
            if self.mode == "need_headers" and ("chrome" not in h.get("user-agent", "").lower() or h.get("cache-control") != "no-cache"):
                return self.reply(req, 412, {"code": -412, "message": "request blocked"})
            if self.mode == "http412":
                return self.reply(req, 412, {"code": -412, "message": "request blocked"})
        if u.netloc == "member.bilibili.com" and req.method == "POST" and not u.path.endswith("/task"):
            if "json" in h.get("content-type", "").lower():                 # may chu that: khai bao JSON ma noi dung la form -> «请求错误» (code -400)
                try:
                    json.loads(body.decode())
                except ValueError:
                    self.bad_ct += 1
                    return self.reply(req, 200, {"code": -400, "message": "请求错误", "data": None})
            if u.path.endswith("/resource/create"):
                self.creates += 1
                if self.mode == "login_101" and h.get("cookie"):               # cookie het han: may chu bao «chua dang nhap» (code -101)
                    return self.reply(req, 200, {"code": -101, "message": "账号未登录", "data": None})
                if self.mode == "create_400_twice" and self.creates <= 2:
                    return self.reply(req, 200, {"code": -400, "message": "请求错误", "data": None})
        if u.path.endswith("/resource/create"):
            form = {k: v[0] for k, v in parse_qs(body.decode()).items()}
            assert form["type"] == "2" and form["model_id"] == "7" and form["resource_file_type"] == "mp3" and int(form["size"]) > 0, form
            self.size = int(form["size"])
            if self.mode == "code_error":
                return self.reply(req, 200, {"code": -400, "message": "ResourceFileType is required", "data": None})
            return self.reply(req, 200, {"code": 0, "data": {"in_boss_key": "boss-1", "resource_id": "res-1", "upload_id": "up-1", "per_size": PART,
                                                           "upload_urls": ["https://boss.fake.test/part/%d" % i for i in range(self.parts)]}})
        if u.netloc == "boss.fake.test":
            i = int(u.path.rsplit("/", 1)[1])
            self.parts_got.append((i, len(body)))
            return self.reply(req, 200, {}, {"Etag": '"etag-%d"' % i})
        if u.path.endswith("/resource/create/complete"):
            form = {k: v[0] for k, v in parse_qs(body.decode()).items()}
            self.commit = form
            return self.reply(req, 200, {"code": 0, "data": {"download_url": "https://dl.fake.test/audio.mp3"}})
        if u.path.endswith("/task") and req.method == "POST":
            self.task = json.loads(body.decode())
            self.task_creates += 1
            return self.reply(req, 200, {"code": 0, "data": {"task_id": "task-1", "state": 0}})
        if u.path.endswith("/task/result"):
            self.get_uas.append(h.get("user-agent", ""))
            if self.mode == "block_get_2" and self.blocked < 2:
                self.blocked += 1
                return self.html412(req)
            if self.mode == "block_get_forever":
                return self.html412(req)
            if self.mode == "block_get_long" and self.blocked < self.block_n:       # chan lien tuc N yeu cau (nhieu hon so lan thu moi luot), roi het
                self.blocked += 1
                return self.html412(req)
            if self.mode == "get_needs_lib_ua" and not h.get("user-agent", "").startswith("Bilibili/1.0.0"):
                return self.html412(req)
            self.poll += 1
            q = parse_qs(u.query)
            assert q["task_id"] == ["task-1"] and q["model_id"] == ["7"], q
            if self.mode == "task_failed":
                return self.reply(req, 200, {"code": 0, "data": {"task_id": "task-1", "state": 3, "remark": "audio too short", "result": ""}})
            if self.poll < 3:
                return self.reply(req, 200, {"code": 0, "data": {"task_id": "task-1", "state": 1, "result": "", "remark": ""}})
            utt = [{"transcript": "你好，欢迎收看", "start_time": 0, "end_time": 2400, "words": []}, {"transcript": "  ", "start_time": 2400, "end_time": 2600},
                   {"transcript": "今天我们聊聊剪辑", "start_time": 2600, "end_time": 5100}]
            res = {"utterances": utt, "version": "3.0"}
            return self.reply(req, 200, {"code": 0, "data": {"task_id": "task-1", "state": 4, "remark": "success", "result": json.dumps(res) if self.mode != "dict_result" else res}})
        return self.reply(req, 404, {"error": "no route " + req.url})


class BilibiliFlow(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="bili-")
        self.audio = os.path.join(self.d, "a.mp3")
        with open(self.audio, "wb") as f:
            f.write(os.urandom(PART * 2 + 5000))        # 3 phan: 100 KB + 100 KB + 5 KB

    def run_flow(self, mode, **kw):
        ad = FakeBilibili(mode, **kw)
        s = requests.Session()
        s.mount("https://", ad)
        return A.Bilibili(session=s), ad

    def test_success_uploads_every_part_and_commits_with_etags(self):
        b, ad = self.run_flow("ok")
        got = b.transcribe(self.audio, timeout=30)
        self.assertEqual([g["text"] for g in got], ["你好，欢迎收看", "今天我们聊聊剪辑"])            # cau rong bi bo
        self.assertEqual((got[0]["start_ms"], got[0]["end_ms"]), (0.0, 2400.0))
        self.assertEqual(sorted(ad.parts_got), [(0, PART), (1, PART), (2, 5000)])
        self.assertEqual(ad.commit["etags"], '"etag-0","etag-1","etag-2"')
        self.assertEqual((ad.commit["in_boss_key"], ad.commit["resource_id"], ad.commit["upload_id"], ad.commit["model_id"]), ("boss-1", "res-1", "up-1", "7"))
        self.assertEqual(ad.task, {"resource": "https://dl.fake.test/audio.mp3", "model_id": "7"})
        self.assertGreaterEqual(ad.poll, 3)

    def test_result_may_already_be_a_dict(self):
        b, ad = self.run_flow("dict_result")
        self.assertEqual(len(b.transcribe(self.audio, timeout=30)), 2)

    def test_browser_like_headers_are_sent_to_the_api_only(self):
        b, ad = self.run_flow("need_headers")                        # may chu gia tra 412 neu thieu User-Agent trinh duyet + Cache-Control
        self.assertEqual(len(b.transcribe(self.audio, timeout=30)), 2)
        puts = [c for c in ad.calls if c[1] == "boss.fake.test"]
        self.assertEqual(len(puts), 3)

    def test_http_412_is_reported_with_the_step(self):
        b, ad = self.run_flow("http412")
        with self.assertRaises(Fatal) as e:
            b.transcribe(self.audio, timeout=30)
        msg = str(e.exception)
        self.assertIn("Bilibili", msg)
        self.assertIn("412", msg)
        self.assertIn("xin tải lên", msg)

    def test_blocked_result_poll_is_retried_not_fatal(self):
        b, ad = self.run_flow("block_get_2")                         # y het loi that: lay ket qua bi 412 hai lan roi qua
        got = b.transcribe(self.audio, timeout=30)
        self.assertEqual(len(got), 2)
        self.assertEqual(ad.blocked, 2)
        self.assertGreater(len(set(ad.get_uas)), 1, "phai doi kieu tieu de khi bi chan")

    def test_switches_header_style_when_only_another_one_is_accepted(self):
        b, ad = self.run_flow("get_needs_lib_ua")
        self.assertEqual(len(b.transcribe(self.audio, timeout=30)), 2)
        self.assertTrue(ad.get_uas[-1].startswith("Bilibili/1.0.0"))
        later = [c for c in ad.get_uas[1:]]
        self.assertTrue(all(x.startswith("Bilibili/1.0.0") for x in later[-2:]), "nho kieu da qua duoc cho cac lan hoi tiep theo")

    def test_permanent_block_gives_a_clear_message_after_bounded_tries(self):
        b, ad = self.run_flow("block_get_forever")
        with self.assertRaises(Fatal) as e:
            b.transcribe(self.audio, timeout=30)
        msg = str(e.exception)
        self.assertIn("CHẶN", msg)
        self.assertIn("412", msg)
        self.assertIn("lấy kết quả", msg)
        self.assertEqual(len(ad.get_uas), A.BC_TRIES * (len(A.BC_COOLDOWNS) + 1))      # khong thu mai: moi luot BC_TRIES lan, nghi roi lam lai toi da len(BC_COOLDOWNS) lan

    def test_requests_to_bilibili_are_paced_and_chunks_limited(self):
        import inspect
        self.assertEqual(A.BC_WORKERS, 2)
        self.assertIn("_bc_pace(self.cancel)", inspect.getsource(A.Bilibili._call))
        self.assertIn('o.get("server") == "bilibili"', inspect.getsource(A.transcribe_video))

    def test_api_error_code_shows_server_message(self):
        b, ad = self.run_flow("code_error")
        with self.assertRaises(Fatal) as e:
            b.transcribe(self.audio, timeout=30)
        msg = str(e.exception)
        self.assertIn("ResourceFileType is required", msg)
        self.assertIn("code -400", msg)
        self.assertIn("xin tải lên", msg)
        self.assertEqual(ad.creates, A.BC_CODE_TRIES)                     # thu lai co gioi han roi bao loi

    def test_long_block_waits_then_repolls_without_reupload(self):
        b, ad = self.run_flow("block_get_long")
        ad.block_n = A.BC_TRIES + 3                                        # chan het luot dau (BC_TRIES lan) va them vai lan nua
        texts, sleeps = [], []
        real = A._sleep
        A._sleep = lambda sec, cancel: sleeps.append(sec)
        try:
            got = b.transcribe(self.audio, progress=lambda p, t: texts.append(t), timeout=30)
        finally:
            A._sleep = real
        self.assertEqual(len(got), 2)                                     # sau khi nghi, lam lai va lay duoc ket qua
        self.assertTrue(any("nghỉ" in t and "hỏi lại kết quả" in t for t in texts), texts)
        self.assertGreaterEqual(sum(sleeps), A.BC_COOLDOWNS[0] - 5)        # da nghi it nhat ~1 phut
        self.assertEqual(ad.creates, 1)                                   # tac vu da tao: chi hoi lai ket qua, KHONG tai am thanh len lai
        self.assertEqual(len([c for c in ad.calls if c[1] == 'boss.fake.test']), 3)

    def test_block_before_task_is_created_redoes_the_upload(self):
        """Bi chan khi MOI xin tai len (chua co tac vu): sau khi nghi phai tai len lai tu dau."""
        b, ad = self.run_flow("create_blocked_long")
        ad.block_n = A.BC_TRIES + 2
        real, A._sleep = A._sleep, lambda sec, cancel: None
        try:
            self.assertEqual(len(b.transcribe(self.audio, timeout=30)), 2)
        finally:
            A._sleep = real
        self.assertEqual(ad.task_creates, 1)

    def test_cancel_during_cooldown_stops_at_once(self):
        b, ad = self.run_flow("block_get_forever")
        st = {"stop": False, "sleeps": 0}
        b.cancel = lambda: st["stop"]

        def fake_sleep(sec, cancel):
            st["sleeps"] += 1
            if sec >= 5.0 or st["sleeps"] > 40:                            # dang nghi (cooldown) -> nguoi dung bam Dung
                st["stop"] = True
            if cancel():
                raise A.Cancelled("Đã dừng")
        A._sleep = fake_sleep
        try:
            with self.assertRaises(A.Cancelled):
                b.transcribe(self.audio, timeout=30)
        finally:
            A._sleep = lambda sec, cancel: None
        self.assertLessEqual(len(ad.get_uas), A.BC_TRIES)                  # dung ngay trong luot nghi dau, khong lam lai nua

    def test_code_400_is_not_a_long_wait(self):
        b, ad = self.run_flow("code_error")                                # -400 «yeu cau loi»: chi thu ngan roi bao ngay (khong nghi vai phut)
        waits = []
        A._sleep = lambda sec, cancel: waits.append(sec)
        try:
            with self.assertRaises(Fatal) as e:
                b.transcribe(self.audio, timeout=30)
        finally:
            A._sleep = lambda sec, cancel: None
        self.assertNotIsInstance(e.exception, A.BiliBlocked)
        self.assertLess(sum(waits), 60)

    def test_code_400_that_goes_away_is_retried(self):
        b, ad = self.run_flow("create_400_twice")                          # 2 lan dau «请求错误» roi qua
        self.assertEqual(len(b.transcribe(self.audio, timeout=30)), 2)
        self.assertEqual(ad.creates, 3)

    def test_no_header_profile_forces_a_content_type(self):
        for p in A.BC_PROFILES:
            self.assertNotIn("content-type", {k.lower() for k in p}, p)       # form / json do requests tu gan theo noi dung

    def test_worker_that_was_blocked_once_still_creates_next_chunks(self):
        """Loi that o ban 2.5.92: sau 1 lan bi chan (412) luong doi sang kieu tieu de #2 (khai bao JSON), cac doan SAU gui form voi tieu de JSON -> code -400."""
        b, ad = self.run_flow("block_get_2")
        self.assertEqual(len(b.transcribe(self.audio, timeout=30)), 2)       # lan 1: bi chan o buoc lay ket qua -> doi kieu tieu de
        self.assertGreaterEqual(b.prof, 1)
        ad.poll = 0
        self.assertEqual(len(b.transcribe(self.audio, timeout=30)), 2)       # doan sau cung luong nay: van xin tai len duoc
        self.assertEqual(ad.bad_ct, 0)
        b.prof = 1
        self.assertEqual(len(b.transcribe(self.audio, timeout=30)), 2)
        self.assertEqual(ad.bad_ct, 0)

    def test_failed_task_reports_remark(self):
        b, ad = self.run_flow("task_failed")
        with self.assertRaises(Fatal) as e:
            b.transcribe(self.audio, timeout=30)
        self.assertIn("audio too short", str(e.exception))

    def test_rejects_unsupported_audio_format(self):
        b, ad = self.run_flow("ok")
        bad = os.path.join(self.d, "a.ogg")
        with open(bad, "wb") as f:
            f.write(b"x" * 100)
        with self.assertRaises(Fatal):
            b.transcribe(bad)
        self.assertEqual(ad.calls, [])


FF = shutil.which("ffmpeg")


@unittest.skipUnless(FF, "can ffmpeg tren PATH")
class EndToEnd(unittest.TestCase):
    """Di het duong transcribe_video voi video that + may chu Bilibili gia: SRT canh video, doi toc do thi moc gio nhan 1/toc do (giong tab Jianying / CapCut)."""

    def setUp(self):
        from subvoice import ffmpeg_dl as fd
        fd._FOUND["path"] = FF                                  # ffmpeg tren PATH (find_ffmpeg chi tim ban cai cua chuong trinh)
        self.d = tempfile.mkdtemp(prefix="bili-e2e-")
        self.vid = os.path.join(self.d, "clip.mp4")
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=160x90:d=20:r=10", "-f", "lavfi", "-i", "sine=frequency=300:duration=20",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", self.vid], check=True)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def run_with(self, speed):
        ad = FakeBilibili("ok", parts=1)
        ses = requests.Session()
        ses.mount("https://", ad)
        out = os.path.join(self.d, "o%s" % speed)
        os.makedirs(out)
        logs = []
        res = A.transcribe_video(self.vid, opts=dict(server="bilibili", fallback=False, speed=speed, clean=False, deep=False, gap_check=False, gap_retry=False, regroup=False,
                                                     bili_session=ses), log=logs.append, out_dir=out)
        with open(res["srt"], encoding="utf-8-sig") as f:
            return res, f.read(), logs, ad

    def test_normal_speed(self):
        res, text, logs, ad = self.run_with(1.0)
        self.assertEqual(res["entries"], 2)
        self.assertIn("00:00:00,000 --> 00:00:02,400", text)
        self.assertIn("你好，欢迎收看", text)
        self.assertEqual(os.path.basename(res["srt"]), "clip.srt")             # ten = ten video goc
        self.assertTrue(all(c[1] in ("member.bilibili.com", "boss.fake.test") for c in ad.calls), ad.calls)

    def test_slowed_video_gets_slowed_timestamps(self):
        res, text, logs, ad = self.run_with(0.5)
        self.assertIn("00:00:00,000 --> 00:00:04,800", text)                    # 2.4 s / 0.5
        self.assertIn("00:00:05,200 --> 00:00:10,200", text)                    # 2.6 s..5.1 s / 0.5
        self.assertEqual(res["speed"], 0.5)
        self.assertTrue(any("tốc độ 0.5" in x or "0.5x" in x for x in logs), logs)


class Wiring(unittest.TestCase):
    def test_parse_variants(self):
        self.assertEqual(A.bc_utterances(json.dumps({"utterances": [{"transcript": "a", "start_time": 1, "end_time": 5}]})), [dict(start_ms=1.0, end_ms=5.0, text="a")])
        self.assertEqual(A.bc_utterances({"utterances": [{"text": "b", "start_time": "2", "end_time": "1"}]}), [dict(start_ms=2.0, end_ms=2.0, text="b")])
        self.assertEqual(A.bc_utterances({"result": json.dumps({"utterances": []})}), [])
        self.assertIsNone(A.bc_utterances(""))
        self.assertIsNone(A.bc_utterances("khong phai json"))

    def test_make_server_and_never_falls_back_to_another_company(self):
        self.assertIsInstance(A.make_server("bilibili", lambda: False, {}), A.Bilibili)
        self.assertEqual(A.server_order("bilibili", True), ["bilibili"])                      # chon Bilibili: khong tu chuyen sang Jianying / CapCut
        self.assertEqual(A.server_order("jianying", True), ["jianying", "capcut"])            # hai may chu cu giu nguyen, khong tu them Bilibili
        self.assertEqual(A.server_order("capcut", True), ["capcut", "jianying"])
        self.assertEqual(A.server_order("jianying", False), ["jianying"])
        self.assertIn(("bilibili", "Bilibili (Bijian)"), A.SERVERS)

    def test_tab_is_registered_everywhere_the_other_asr_tabs_are(self):
        root = os.path.dirname(os.path.abspath(__file__))
        rd = lambda *p: open(os.path.join(root, *p), encoding="utf8").read()          # doc ma nguon: khong nap giao dien (khong can Tk, khong lam ban Tk cua test khac)
        self.assertIn('Tool("asrbili", "🎧  Lấy sub Bilibili"', rd("tabs.py"))
        self.assertIn('"asrbili": ("page_extract", "AsrBilibiliPage")', rd("suite.py"))
        self.assertIn('"asrbili"', rd("licensing.py"))
        app = open(os.path.join(root, "app.py"), encoding="utf8").read()
        self.assertEqual(app.count('("translate", "asr", "asrbili", "extract")'), 2)
        store = open(os.path.join(root, "subvoice", "store.py"), encoding="utf8").read()
        self.assertIn('"asrbili": {}', store)
        page = open(os.path.join(root, "subvoice", "page_extract.py"), encoding="utf8").read()
        self.assertIn('key, title = "asrbili", "Lấy sub Bilibili"', page)
        self.assertIn('SERVER, SERVER_NAME, COMPANY = "bilibili", "Bijian", "Bilibili"', page)


NETSCAPE = "\n".join([
    "# Netscape HTTP Cookie File",
    ".bilibili.com\tTRUE\t/\tTRUE\t4102444800\tSESSDATA\tsess%2Cvalue",
    "#HttpOnly_.bilibili.com\tTRUE\t/\tTRUE\t4102444800\tbili_jct\tjct123",
    "member.bilibili.com\tFALSE\t/\tTRUE\t0\tbuvid3\tbuv-1",
    ".bilibili.com\tTRUE\t/\tTRUE\t1000\told_cookie\texpired",
    ".evilbilibili.com\tTRUE\t/\tTRUE\t4102444800\tleak1\tno",
    ".bilibili.com.evil.test\tTRUE\t/\tTRUE\t4102444800\tleak2\tno",
    ".youtube.com\tTRUE\t/\tTRUE\t4102444800\tSID\tyt",
    ".bilibili.com\tTRUE\t/\tTRUE\t4102444800\tbad;name\tx",
    ".bilibili.com\tTRUE\t/\tTRUE\t4102444800\tviet\tti\u1ebfng",
    "dong hong khong du cot",
    "",
])


class BilibiliCookie(unittest.TestCase):
    """Cookie dang nhap Bilibili lay tu tep cookie cua tab «Tai»: tuy chon, chi gui toi member.bilibili.com."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="bili-ck-")
        self.cf = os.path.join(self.d, "cookies.txt")
        with open(self.cf, "w", encoding="utf-8") as f:
            f.write(NETSCAPE)
        self.audio = os.path.join(self.d, "a.mp3")
        with open(self.audio, "wb") as f:
            f.write(os.urandom(PART * 2 + 5000))

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def flow(self, mode="ok", cookies=None, jar=()):
        ad = FakeBilibili(mode)
        s = requests.Session()
        s.mount("https://", ad)
        for n, v in jar:
            s.cookies.set(n, v, domain="member.bilibili.com", path="/")
        return A.Bilibili(session=s, cookies=cookies), ad

    def test_reader_keeps_only_valid_bilibili_cookies(self):
        pairs, login = A.bili_cookie_pairs(self.cf)
        self.assertEqual(dict(pairs), {"SESSDATA": "sess%2Cvalue", "bili_jct": "jct123", "buvid3": "buv-1"})
        self.assertTrue(login)                                                      # co SESSDATA = da dang nhap
        for bad in ("old_cookie", "leak1", "leak2", "SID", "bad;name", "viet"):         # het han / ten mien giong / cookie trang khac / ky tu khong gui duoc qua tieu de
            self.assertNotIn(bad, dict(pairs))

    def test_reader_handles_missing_and_login_less_files(self):
        self.assertEqual(A.bili_cookie_pairs(os.path.join(self.d, "khong-co.txt")), ([], False))
        with open(self.cf, "w", encoding="utf-8") as f:
            f.write(".bilibili.com\tTRUE\t/\tTRUE\t4102444800\tbuvid3\tx\n")
        self.assertEqual(A.bili_cookie_pairs(self.cf), ([("buvid3", "x")], False))

    def test_cookie_goes_only_to_member_host_never_to_upload_host(self):
        pairs, _ = A.bili_cookie_pairs(self.cf)
        b, ad = self.flow(cookies=pairs)
        got = b.transcribe(self.audio, timeout=30)
        self.assertEqual(len(got), 2)
        member = ad.cookie_by_host["member.bilibili.com"]
        self.assertTrue(len(member) >= 5)                                            # create, complete, task, result...
        for c in member:
            self.assertIn("SESSDATA=sess%2Cvalue", c)
            self.assertIn("bili_jct=jct123", c)
        self.assertEqual(set(ad.cookie_by_host["boss.fake.test"]), {None})           # kho luu tru tai len: KHONG co cookie nao
        self.assertEqual(set(ad.cookie_by_host) - {"member.bilibili.com", "boss.fake.test"}, set())

    def test_without_cookies_nothing_is_sent_as_before(self):
        b, ad = self.flow(cookies=None)
        b.transcribe(self.audio, timeout=30)
        self.assertEqual({c for v in ad.cookie_by_host.values() for c in v}, {None})

    def test_cookie_survives_other_cookies_already_in_the_session(self):
        """requests ghi de tieu de «Cookie» tu tay neu kho cookie cua phien co cookie cho host do -> cookie dang nhap phai nam TRONG kho."""
        b, ad = self.flow(cookies=[("SESSDATA", "abc")], jar=[("buvid4", "from-server")])
        b.transcribe(self.audio, timeout=30)
        for c in ad.cookie_by_host["member.bilibili.com"]:
            self.assertIn("SESSDATA=abc", c)
            self.assertIn("buvid4=from-server", c)

    def test_expired_cookie_is_dropped_and_run_continues_anonymously(self):
        b, ad = self.flow("login_101", cookies=[("SESSDATA", "stale")])
        got = b.transcribe(self.audio, timeout=30)
        self.assertEqual(len(got), 2)
        self.assertEqual(b.cookies, [])
        self.assertEqual(ad.creates, 2)                                              # lan 1 bi -101 (co cookie), lan 2 khong cookie -> qua
        self.assertEqual(ad.cookie_by_host["member.bilibili.com"][-1], None)

    def test_make_server_passes_cookies_only_for_bilibili(self):
        s = A.make_server("bilibili", lambda: False, {"bili_cookies": [("SESSDATA", "x")], "bili_session": requests.Session()})
        self.assertEqual(s.cookies, [("SESSDATA", "x")])
        self.assertEqual(s.http.s.cookies.get("SESSDATA", domain="member.bilibili.com"), "x")
        self.assertEqual(A.make_server("bilibili", lambda: False, {}).cookies, [])
        self.assertNotIn("cookies", A.make_server("jianying", lambda: False, {"bili_cookies": [("SESSDATA", "x")]}).__dict__)

    def test_cookie_is_bound_to_the_exact_member_host(self):
        b, _ = self.flow(cookies=[("SESSDATA", "x")])
        sent = lambda url: b.http.s.prepare_request(requests.Request("GET", url)).headers.get("Cookie")
        self.assertEqual(sent("https://member.bilibili.com/x"), "SESSDATA=x")
        for other in ("https://upos-sz.bilibili.com/x", "https://www.bilibili.com/", "https://bilibili.com/", "https://upos-sz.bilivideo.com/x", "https://example.com/"):
            self.assertIsNone(sent(other), other)

    def test_cookie_value_never_appears_in_error_text(self):
        b, ad = self.flow("http412", cookies=[("SESSDATA", "SECRET-TOKEN-123")])
        with self.assertRaises(Exception) as cm:
            b.transcribe(self.audio, timeout=5)
        self.assertNotIn("SECRET-TOKEN-123", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
