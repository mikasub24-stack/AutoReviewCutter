# -*- coding: utf-8 -*-
"""Kiem tra tai Douyin (ytdl/core.py) bang gia lap: khong goi mang that, khong can yt-dlp. Chay:  python tests_ytdl/test_douyin_flow.py"""
import os, sys, types, time, threading, tempfile, unittest, shutil, io, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

# yt-dlp gia: chi can sanitize_filename va YoutubeDL (neu bi goi = yt-dlp that se bao «Fresh cookies»)
ytd = types.ModuleType("yt_dlp"); utl = types.ModuleType("yt_dlp.utils")
utl.sanitize_filename = lambda s, **k: "".join(c for c in s if c not in '\\/:*?"<>|').strip()
YT_CALLS = []
class _YDL:
    def __init__(self, opts): pass
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def download(self, urls):
        YT_CALLS.append(urls)
        raise RuntimeError("ERROR: [Douyin] 123: Fresh cookies (not necessarily logged in) are needed; please report this issue on x")
ytd.YoutubeDL = _YDL; ytd.utils = utl
sys.modules["yt_dlp"] = ytd; sys.modules["yt_dlp.utils"] = utl

from ytdl import core


def make_engine(folder):
    e = core.Engine(os.path.join(folder, "cookies.txt"), ffmpeg_fn=lambda: None)
    e.conf = {"folder": folder, "q": ("best", "mp4", False), "speed": (1, 0, False), "cookie": False}
    e._wait = lambda it, sec: not (it["cancel"] or e.closing)       # khong ngu that
    e.finish_aria = lambda iid, parts, final, fext, audio: os.replace(parts[0], final)
    return e


def logs(e):
    out = []
    while not e.q.empty():
        m = e.q.get()
        if m[0] == "log":
            out.append(m[1])
    return out


class DouyinFlow(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        YT_CALLS.clear()
        core.DY_SLOTS = threading.Semaphore(core.DY_MAX_DL)
        core.DY_SLOTS_DIRECT = threading.Semaphore(core.DY_MAX_DIRECT)
        self._share = core.douyin_share_info

    def tearDown(self):
        core.douyin_share_info = self._share
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_direct_link_items_use_the_bigger_limit(self):
        e = make_engine(self.dir)
        core.douyin_share_info = lambda *a: self.fail("tap co link truc tiep khong duoc hoi trang Douyin")
        now, peak, lock = [0], [0], threading.Lock()
        def dd(iid, it, url, hdr, part):
            with lock:
                now[0] += 1; peak[0] = max(peak[0], now[0])
            time.sleep(0.25)
            open(part, "wb").close()
            with lock: now[0] -= 1
        e.direct_download = dd
        n = core.DY_MAX_DIRECT + 6
        ids = [e.add_item("https://www.douyin.com/video/71000000%02d" % i, title="d%d" % i, direct="https://v3.douyinvod.com/x%d" % i) for i in range(n)]
        ths = [threading.Thread(target=lambda i=i: e.douyin_flow(i, e.items[i], e.conf, False, False)) for i in ids]
        [t.start() for t in ths]; [t.join() for t in ths]
        self.assertEqual(peak[0], core.DY_MAX_DIRECT)
        self.assertGreater(core.DY_MAX_DIRECT, core.DY_MAX_DL)
        self.assertTrue(all(os.path.exists(os.path.join(self.dir, "d%d.mp4" % i)) for i in range(n)))

    CDN = ("https://v3-web.douyinvod.com/5dbba69478579a711c533733354e90f2/6afc2a30/video/tos/cn/tos-cn-ve-15/okPIyIKa3AwN27IBkzPLIzTMQYNnvPwiTEsAi/"
           "?a=6383&ch=54&cr=3&mime_type=video_mp4&qs=0&rc=NzYz%3D%3D&btag=c0000e00038000&dy_q=1794899197&l=202611171506376AD257B19483B15954A0")

    def test_bare_douyin_cdn_link_is_a_direct_download(self):
        self.assertTrue(core.is_douyin(self.CDN))
        self.assertTrue(core.is_douyin_cdn(self.CDN))
        self.assertFalse(core.is_douyin_cdn("https://evil.example.com/douyinvod.com/x.mp4"))
        self.assertFalse(core.is_douyin_cdn("https://www.youtube.com/watch?v=abc"))
        e = make_engine(self.dir)
        core.douyin_share_info = lambda *a: self.fail("link may chu video khong duoc hoi trang Douyin")
        seen = {}
        def dd(iid, it, url, hdr, part):
            seen["url"], seen["hdr"] = url, dict(hdr)
            open(part, "wb").close()
        e.direct_download = dd
        iid = e.add_item(self.CDN, title="video_1", edited=True)
        self.assertEqual(e.items[iid]["direct"], self.CDN)
        self.assertTrue(e.douyin_flow(iid, e.items[iid], e.conf, False, False))
        self.assertEqual(seen["url"], self.CDN)
        self.assertIn("douyin.com", " ".join(str(v) for v in seen["hdr"].values()).lower())     # Referer cua Douyin
        self.assertTrue(os.path.exists(os.path.join(self.dir, "video_1.mp4")))
        iid2 = e.add_item(self.CDN)                                   # khong co ten: tu dat ten, khong chay luong lay ten
        self.assertFalse(e.items[iid2]["fetching"])
        self.assertTrue(e.items[iid2]["title"].startswith("douyin_"))

    def test_direct_and_lookup_items_do_not_share_slots(self):
        e = make_engine(self.dir)
        for _ in range(core.DY_MAX_DL): core.DY_SLOTS.acquire()          # 3 tap hoi-trang dang chiem het luot cua minh
        e.direct_download = lambda iid, it, url, hdr, part: open(part, "wb").close()
        iid = e.add_item("https://www.douyin.com/video/72000001", title="dd1", direct="https://v3.douyinvod.com/y")
        self.assertTrue(e.douyin_flow(iid, e.items[iid], e.conf, False, False))     # van tai ngay, khong phai doi
        self.assertTrue(os.path.exists(os.path.join(self.dir, "dd1.mp4")))

    def test_at_most_three_downloads_at_once(self):
        e = make_engine(self.dir)
        core.douyin_share_info = lambda url, ck: {"id": url[-4:], "desc": "tap " + url[-4:], "url": "https://x/" + url[-4:], "alts": []}
        now, peak, lock = [0], [0], threading.Lock()
        def dd(iid, it, url, hdr, part):
            with lock:
                now[0] += 1; peak[0] = max(peak[0], now[0])
            time.sleep(0.15)
            open(part, "wb").close()
            with lock: now[0] -= 1
        e.direct_download = dd
        ids = [e.add_item("https://www.douyin.com/video/70000000%02d" % i, title="t%d" % i) for i in range(9)]
        ths = [threading.Thread(target=lambda i=i: e.douyin_flow(i, e.items[i], e.conf, False, False)) for i in ids]
        [t.start() for t in ths]; [t.join() for t in ths]
        self.assertEqual(peak[0], core.DY_MAX_DL)
        self.assertTrue(all(os.path.exists(os.path.join(self.dir, "t%d.mp4" % i)) for i in range(9)))

    def test_cut_download_resumes_then_succeeds(self):
        e = make_engine(self.dir)
        core.douyin_share_info = lambda url, ck: {"id": "1", "desc": "a", "url": "https://x/1", "alts": []}
        calls = []
        def dd(iid, it, url, hdr, part):
            calls.append(url)
            if len(calls) < 3:
                raise ConnectionResetError("connection reset")
            open(part, "wb").close()
        e.direct_download = dd
        iid = e.add_item("https://www.douyin.com/video/111", title="cut")
        self.assertTrue(e.douyin_flow(iid, e.items[iid], e.conf, False, False))
        self.assertEqual(len(calls), 3)
        self.assertTrue(os.path.exists(os.path.join(self.dir, "cut.mp4")))
        self.assertTrue(any("nối tiếp" in l for l in logs(e)))

    def _fake_aria(self, lines, rc):
        """aria2c gia: in cac dong tien trinh KIEU THAT (ket thuc bang \\r, co chu B sau con so) roi thoat voi ma rc."""
        exe = os.path.join(self.dir, "aria2c_fake.py")
        with open(exe, "w", encoding="utf-8") as f:
            f.write("#!%s\nimport sys, time\nfor l in %r:\n    sys.stdout.write(l + '\\r'); sys.stdout.flush(); time.sleep(0.05)\nsys.exit(%d)\n" % (sys.executable, lines, rc))
        os.chmod(exe, 0o755)
        return exe

    def test_aria_progress_shows_percent_and_speed(self):
        e = make_engine(self.dir)
        iid = e.add_item("https://www.douyin.com/video/801", title="pg", direct="https://v3.douyinvod.com/z")
        exe = self._fake_aria(["[#4459a3 0B/0B CN:0 DL:0B]", "[#a1 1048576B/20971520B(5%) CN:4 DL:524288B ETA:37s]",
                               "[#a1 10485760B/20971520B(50%) CN:4 DL:1048576B ETA:10s]"], 0)
        part = os.path.join(self.dir, "pg.fdy.mp4")
        e.run_aria(iid, e.items[iid], exe, "https://x/y", {}, part, 0, 0, 0, 1, 0)
        progs = []
        while not e.q.empty():
            m = e.q.get()
            if m[0] == "prog": progs.append(m)
        self.assertTrue(progs, "khong co dong tien trinh nao duoc doc: thanh % se khong nhay")
        self.assertAlmostEqual(progs[-1][2], 50.0, places=1)
        self.assertEqual(progs[-1][3], 1048576)
        self.assertEqual(progs[0][3], 524288)

    def test_aria_error_code_has_plain_explanation(self):
        e = make_engine(self.dir)
        iid = e.add_item("https://www.douyin.com/video/802", title="er", direct="https://v3.douyinvod.com/z")
        exe = self._fake_aria(["[#4459a3 0B/0B CN:0 DL:0B]"], 22)
        with self.assertRaises(RuntimeError) as cm:
            e.run_aria(iid, e.items[iid], exe, "https://x/y", {}, os.path.join(self.dir, "er.part"), 0, 0, 0, 1, 0)
        self.assertIn("hết hạn", str(cm.exception)); self.assertIn("mã 22", str(cm.exception))

    def test_aria_uses_few_connections(self):
        e = make_engine(self.dir)
        core.douyin_share_info = lambda url, ck: {"id": "1", "desc": "a", "url": "https://x/1", "alts": []}
        seen = {}
        def ra(iid, it, exe, url, hdr, part, size, db, total, n, idx, conns=16):
            seen["conns"] = conns; open(part, "wb").close()
        e.run_aria = ra
        old = core.shutil.which; core.shutil.which = lambda n: "/bin/aria2c"
        try:
            iid = e.add_item("https://www.douyin.com/video/222", title="ar")
            self.assertTrue(e.douyin_flow(iid, e.items[iid], e.conf, True, False))
        finally:
            core.shutil.which = old
        self.assertEqual(seen["conns"], core.DY_CONNS)
        self.assertLess(core.DY_CONNS, 16)

    def test_direct_link_failure_shows_real_reason_and_skips_ytdlp(self):
        e = make_engine(self.dir)
        def dd(iid, it, url, hdr, part): raise RuntimeError("HTTP Error 403: Forbidden")
        e.direct_download = dd
        iid = e.add_item("https://www.douyin.com/video/333", title="d3", direct="https://v3.douyinvod.com/abc")
        it = e.items[iid]
        e.download_one(iid, it, e.conf)
        self.assertEqual(it["status"], "Lỗi")
        self.assertIn("403", it["msg"]); self.assertNotIn("Fresh cookies", it["msg"])
        self.assertEqual(YT_CALLS, [], "link trực tiếp lỗi thì không chuyển sang yt-dlp")
        self.assertTrue(any("Cookie mới KHÔNG giúp" in l for l in logs(e)))

    def test_share_blocked_falls_back_but_message_is_real(self):
        e = make_engine(self.dir)
        n = [0]
        def blocked(url, ck):
            n[0] += 1
            raise RuntimeError("share: trang share không có dữ liệu (bị chặn/captcha) | web: không thấy RENDER_DATA")
        core.douyin_share_info = blocked
        iid = e.add_item("https://www.douyin.com/video/444", title="d4")
        it = e.items[iid]
        e.download_one(iid, it, e.conf)
        self.assertEqual(n[0], 3, "thử lại 3 lần trước khi bỏ cuộc")
        self.assertEqual(len(YT_CALLS), 1, "link thường vẫn thử yt-dlp một lần")
        self.assertTrue(it["msg"].startswith("Douyin chặn / lỗi tải: share:"), it["msg"])
        self.assertNotIn("Fresh cookies", it["msg"])

    def test_cancel_while_waiting_for_slot(self):
        e = make_engine(self.dir)
        for _ in range(core.DY_MAX_DL): core.DY_SLOTS.acquire()
        iid = e.add_item("https://www.douyin.com/video/555", title="d5")
        it = e.items[iid]; it["cancel"] = "pause"
        with self.assertRaises(core.Cancelled):
            e.douyin_flow(iid, it, e.conf, False, False)

    def test_pacing_spaces_lookups(self):
        core._DY_NEXT[0] = 0.0
        t0 = time.time()
        for _ in range(4): core._dy_pace(0.2)
        self.assertGreaterEqual(time.time() - t0, 0.55)

    def test_anonymous_ttwid_retry_gets_share_data(self):
        core._DY_TTWID.update(v="", t=0.0)
        class R:
            headers = types.SimpleNamespace(get_all=lambda n: ["ttwid=1%7Cabc; Path=/; Domain=.bytedance.com", "other=1"])
            def __enter__(self): return self
            def __exit__(self, *a): return False
        old = core.urllib.request.urlopen
        core.urllib.request.urlopen = lambda req, timeout=0: R()
        try:
            self.assertEqual(core._dy_ttwid(), "1%7Cabc")
            self.assertEqual(core._dy_ttwid(), "1%7Cabc", "dùng lại, không gọi lần hai")
        finally:
            core.urllib.request.urlopen = old
        page = '<script>window._ROUTER_DATA = ' + json.dumps({"loaderData": {"p": {"item_list": [{"desc": "mô tả", "video": {"play_addr": {"url_list": ["https://a/playwm/x"]}}}]}}}) + ';</script>'
        seen = []
        def fake_get(url, hdr):
            seen.append(hdr.get("Cookie", ""))
            return "<html></html>" if len(seen) == 1 else page
        old_get, old_vid, old_pace = core._dy_get, core._dy_vid, core._dy_pace
        core._dy_get = fake_get; core._dy_vid = lambda u, h: "99"; core._dy_pace = lambda *a, **k: None
        try:
            info = core.douyin_share_info("https://www.douyin.com/video/99", os.path.join(self.dir, "none.txt"))
        finally:
            core._dy_get, core._dy_vid, core._dy_pace = old_get, old_vid, old_pace
        self.assertEqual(info["url"], "https://a/play/x")
        self.assertEqual(seen[1], "ttwid=1%7Cabc", "lần hai dùng ttwid ẩn danh")


    # ---------------- ghi de file trung ten ----------------
    def _share_one(self):
        core.douyin_share_info = lambda url, ck: {"id": "1", "desc": "a", "url": "https://x/1", "alts": []}

    def _writer(self, content, calls=None):
        def dd(iid, it, url, hdr, part):
            if calls is not None:
                calls.append(url)
            with open(part, "wb") as f:
                f.write(content)
        return dd

    def test_same_name_is_replaced_not_reported_done(self):
        """Tai lai tap da co (cung ten): mac dinh phai tai MOI roi THAY file cu, khong 'xong' ngay."""
        e = make_engine(self.dir); self._share_one()
        final = os.path.join(self.dir, "tap1.mp4")
        open(final, "wb").write(b"OLD")
        calls = []
        e.direct_download = self._writer(b"NEW-CONTENT", calls)
        iid = e.add_item("https://www.douyin.com/video/111", title="tap1")
        e.download_one(iid, e.items[iid], e.conf)
        self.assertEqual(len(calls), 1, "phải thật sự tải lại")
        self.assertEqual(open(final, "rb").read(), b"NEW-CONTENT", "file cũ phải bị thay")
        self.assertEqual(e.items[iid]["status"], "Hoàn tất")
        self.assertEqual([f for f in os.listdir(self.dir) if f.startswith("tap1")], ["tap1.mp4"], "không để lại file thừa")

    def test_overwrite_off_keeps_old_and_says_so(self):
        e = make_engine(self.dir); self._share_one()
        final = os.path.join(self.dir, "tap2.mp4")
        open(final, "wb").write(b"OLD")
        calls = []
        e.direct_download = self._writer(b"NEW", calls)
        conf = dict(e.conf, overwrite=False)
        iid = e.add_item("https://www.douyin.com/video/222", title="tap2")
        e.download_one(iid, e.items[iid], conf)
        self.assertEqual(calls, [])
        self.assertEqual(open(final, "rb").read(), b"OLD")
        self.assertTrue(any("bỏ qua" in l for l in logs(e)))

    def test_failed_replacement_keeps_old_file(self):
        """Tai moi bi loi giua chung: file cu van con nguyen (chi thay khi tai xong)."""
        e = make_engine(self.dir); self._share_one()
        final = os.path.join(self.dir, "tap3.mp4")
        open(final, "wb").write(b"OLD")
        def boom(iid, it, url, hdr, part):
            open(part, "wb").write(b"half")
            raise ConnectionResetError("reset")
        e.direct_download = boom
        iid = e.add_item("https://www.douyin.com/video/333", title="tap3", direct="https://x/direct")
        e.download_one(iid, e.items[iid], e.conf)
        self.assertEqual(e.items[iid]["status"], "Lỗi")
        self.assertEqual(open(final, "rb").read(), b"OLD")

    def test_keep_existing_rules(self):
        f = os.path.join(self.dir, "k.mp4")
        self.assertFalse(core.keep_existing({}, {"overwrite": False}, f), "chưa có file: luôn tải")
        open(f, "wb").write(b"x")
        self.assertFalse(core.keep_existing({}, {}, f), "mặc định: ghi đè")
        self.assertFalse(core.keep_existing({}, {"overwrite": True}, f))
        self.assertTrue(core.keep_existing({}, {"overwrite": False}, f))
        self.assertFalse(core.keep_existing({"failed": True}, {"overwrite": False}, f), "lần trước lỗi dở: làm tiếp")

    def test_replace_file_locked_gives_clear_message(self):
        old = core.os.replace
        def deny(a, b): raise PermissionError(13, "in use")
        core.os.replace = deny
        try:
            with self.assertRaises(RuntimeError) as cm:
                core.replace_file("a", os.path.join(self.dir, "dang_mo.mp4"))
        finally:
            core.os.replace = old
        self.assertIn("đang mở", str(cm.exception))

    def test_merge_goes_through_temp_then_replaces(self):
        e = make_engine(self.dir)
        final = os.path.join(self.dir, "m.mp4")
        open(final, "wb").write(b"OLD")
        parts = [os.path.join(self.dir, "m.f1.mp4"), os.path.join(self.dir, "m.f2.m4a")]
        for p in parts: open(p, "wb").write(b"p")
        old = core.subprocess.run
        seen = {}
        def fake(cmd, **k):
            seen["out"] = cmd[-1]
            self.assertEqual(open(final, "rb").read(), b"OLD", "ffmpeg chưa được đụng vào file cũ")
            open(cmd[-1], "wb").write(b"MERGED")
            return types.SimpleNamespace(returncode=0, stderr="")
        core.subprocess.run = fake
        try:
            core.Engine.finish_aria(e, "i", parts, final, "mp4", False)
        finally:
            core.subprocess.run = old
        self.assertNotEqual(seen["out"], final)
        self.assertEqual(open(final, "rb").read(), b"MERGED")
        self.assertEqual(sorted(os.listdir(self.dir)), ["m.mp4"])

    def test_merge_failure_keeps_old_file(self):
        e = make_engine(self.dir)
        final = os.path.join(self.dir, "m2.mp4")
        open(final, "wb").write(b"OLD")
        parts = [os.path.join(self.dir, "m2.f1.mp4"), os.path.join(self.dir, "m2.f2.m4a")]
        for p in parts: open(p, "wb").write(b"p")
        old = core.subprocess.run
        def fake(cmd, **k):
            open(cmd[-1], "wb").write(b"JUNK")
            return types.SimpleNamespace(returncode=1, stderr="boom")
        core.subprocess.run = fake
        try:
            with self.assertRaises(RuntimeError):
                core.Engine.finish_aria(e, "i", parts, final, "mp4", False)
        finally:
            core.subprocess.run = old
        self.assertEqual(open(final, "rb").read(), b"OLD")
        self.assertFalse(any("tmpout" in f for f in os.listdir(self.dir)), "file tạm phải được xóa")

    def test_default_setting_is_overwrite_on(self):
        d = core.load_settings(os.path.join(self.dir, "nope.json"), self.dir)
        self.assertTrue(d["overwrite"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
