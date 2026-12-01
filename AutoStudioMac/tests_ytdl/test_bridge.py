# -*- coding: utf-8 -*-
"""Test cau noi Auto Studio <-> tien ich (ytdl/bridge.py) bang mot 'tien ich gia' goi HTTP that toi 127.0.0.1."""
import json, os, sys, threading, time, unittest, urllib.request, urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ytdl import bridge, core

H = {"X-AS-Bridge": "1", "Origin": "chrome-extension://abcdefghijklmnop"}


def req(port, path, data=None, headers=H, timeout=10):
    r = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=None if data is None else json.dumps(data).encode(),
                               headers=dict(headers or {}), method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(r, timeout=timeout) as f:
            raw = f.read()
            return f.status, (json.loads(raw) if raw else None), dict(f.headers)
    except urllib.error.HTTPError as e:
        raw = e.read()
        return e.code, (json.loads(raw) if raw else None), dict(e.headers)


class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.b = bridge.Bridge(port=0)
        # port=0 -> HDH chon cong trong; lay lai cong that
        ok, err = self.b.start()
        self.assertTrue(ok, err)
        self.port = self.b.server.server_address[1]

    def tearDown(self):
        self.b.stop()

    def test_security_headers(self):
        self.assertEqual(req(self.port, "/hello", headers={})[0], 403)                                    # thieu X-AS-Bridge
        self.assertEqual(req(self.port, "/hello", headers={"X-AS-Bridge": "1", "Origin": "https://evil.example"})[0], 403)
        self.assertEqual(req(self.port, "/hello", headers={"X-AS-Bridge": "1", "Origin": "chrome-extension://x", "Host": "evil.example"})[0], 403)  # DNS rebinding
        st, js, hd = req(self.port, "/hello")
        self.assertEqual(st, 200)
        self.assertEqual(js["app"], "AutoStudio")
        self.assertEqual(hd.get("Access-Control-Allow-Origin"), H["Origin"])
        st, js, hd = req(self.port, "/hello", headers={"X-AS-Bridge": "1"})                               # khong co Origin (khong qua CORS) van duoc
        self.assertEqual(st, 200)
        self.assertNotIn("Access-Control-Allow-Origin", hd)
        # preflight tu trang web la bi tu choi
        r = urllib.request.Request("http://127.0.0.1:%d/result" % self.port, method="OPTIONS", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(r, timeout=5)
        self.assertEqual(cm.exception.code, 403)

    def test_no_job_returns_204_and_marks_seen(self):
        self.assertIsNone(self.b.ext_age())
        t0 = time.time()
        st, js, _ = req(self.port, "/job?wait=1")
        self.assertEqual(st, 204)
        self.assertGreaterEqual(time.time() - t0, 0.9)
        self.assertLess(self.b.ext_age(), 3)

    def test_full_flow(self):
        job = self.b.submit("https://www.douyin.com/collection/7000000000000000001")
        self.assertEqual(job.state, "queued")
        st, js, _ = req(self.port, "/job?wait=5")
        self.assertEqual((st, js["url"], js["id"]), (200, job.url, job.id))
        self.assertEqual(js["opts"], {"merged": False, "ads": False, "mini": False, "total": 0})
        self.assertEqual(job.state, "running")
        st, js, _ = req(self.port, "/progress", {"id": job.id, "msg": "Đang cuộn trang", "found": 40})
        self.assertEqual((st, js), (200, {"cancel": False, "pick": None}))
        self.assertEqual((job.found, job.msg), (40, "Đang cuộn trang"))
        lines = ["https://www.douyin.com/video/1\tTập 1\thttps://v3-dy-o.zjcdn.com/x/video/tos/a.mp4?x=1",
                 "https://www.douyin.com/video/2\tTập 2",
                 "javascript:alert(1)", "rac khong phai link", "https://www.douyin.com/video/3\tTập\t3\nxuong dong"]
        st, js, _ = req(self.port, "/result", {"id": job.id, "ok": True, "lines": lines, "blocked": 1, "skipped": {"merged": 2, "ads": "x"}})
        self.assertEqual((st, js), (200, {"ok": True}))
        self.assertEqual(job.state, "done")
        self.assertEqual(len(job.lines), 3)                            # dong khong phai http(s) bi loai
        self.assertTrue(all("\n" not in x for x in job.lines))
        self.assertEqual(job.blocked, 1)
        self.assertEqual(job.skipped, {"merged": 2, "ads": 0})
        self.assertEqual(job.direct_count(), 1)
        # id la / da xong -> tien ich duoc bao dung
        self.assertEqual(req(self.port, "/progress", {"id": "khac", "msg": "x"})[1], {"cancel": True})
        self.assertEqual(req(self.port, "/progress", {"id": job.id, "msg": "x"})[1], {"cancel": True})
        self.assertEqual(req(self.port, "/result", {"id": job.id, "ok": True, "lines": lines})[1], {"ok": False})

    def test_result_feeds_bulkplan(self):
        job = self.b.submit("https://www.douyin.com/collection/1")
        req(self.port, "/job?wait=2")
        d = "https://v3-dy-o.zjcdn.com/abc/video/tos/cn/tos-cn-ve-15/o1/?a=1&b=2"
        req(self.port, "/result", {"id": job.id, "ok": True, "lines": [
            "https://www.douyin.com/video/10\tTập 1 - Mở đầu\t" + d, "https://www.douyin.com/video/11\t", "https://www.douyin.com/video/12\tTập 3"]})
        p = core.BulkPlan("\n".join(job.lines), set())
        self.assertEqual(p.urls, ["https://www.douyin.com/video/10", "https://www.douyin.com/video/11", "https://www.douyin.com/video/12"])
        self.assertEqual(p.directs, {"https://www.douyin.com/video/10": d})
        self.assertEqual([p.name(k, "Tập {n}", "1") for k in range(3)], ["Tập 1 - Mở đầu", "Tập 02", "Tập 3"])

    def test_cancel_queued_and_running(self):
        j = self.b.submit("https://www.douyin.com/collection/1")
        self.b.cancel(j)
        self.assertEqual(j.state, "cancelled")
        self.assertIsNone(req(self.port, "/job?wait=0")[1])            # khong con viec de nhan
        j2 = self.b.submit("https://www.douyin.com/collection/2")      # viec cu da ket thuc -> dat duoc viec moi
        req(self.port, "/job?wait=2")
        self.b.cancel(j2)
        self.assertEqual(j2.state, "cancelled")                        # huy ngay, khong doi tien ich
        self.assertEqual(req(self.port, "/progress", {"id": j2.id, "found": 3})[1], {"cancel": True})   # tien ich thay cancel -> tu dung
        self.assertEqual(req(self.port, "/result", {"id": j2.id, "ok": True, "lines": ["https://www.douyin.com/video/1"]})[1], {"ok": False})
        self.assertEqual(j2.lines, [])                                 # ket qua den muon sau khi huy bi bo
        j3 = self.b.submit("https://www.douyin.com/collection/3")      # quet lai duoc ngay sau khi huy
        self.assertEqual(j3.state, "queued")

    def test_busy_and_error_result(self):
        j = self.b.submit("https://www.douyin.com/collection/1")
        with self.assertRaises(bridge.Busy):
            self.b.submit("https://www.douyin.com/collection/2")
        req(self.port, "/job?wait=2")
        req(self.port, "/result", {"id": j.id, "ok": False, "error": "Douyin hỏi captcha"})
        self.assertEqual((j.state, j.error), ("error", "Douyin hỏi captcha"))
        self.assertEqual(self.b.submit("https://www.douyin.com/collection/2").state, "queued")

    def test_long_poll_wakes_on_submit(self):
        out = {}
        t = threading.Thread(target=lambda: out.update(r=req(self.port, "/job?wait=10")))
        t.start()
        time.sleep(0.6)
        j = self.b.submit("https://www.douyin.com/collection/1")
        t.join(5)
        self.assertEqual(out["r"][0], 200)
        self.assertEqual(out["r"][1]["id"], j.id)

    def test_timeouts_and_hint(self):
        j = self.b.submit("https://www.douyin.com/collection/1")
        self.assertEqual(self.b.hint(j), "")                           # moi dat viec: chua goi y
        j.created -= 10
        self.assertIn("YT Cookie Exporter", self.b.hint(j))            # chua thay tien ich sau vai giay
        req(self.port, "/hello")                                       # tien ich da hoi -> het goi y
        self.assertEqual(self.b.hint(j), "")
        j.created -= bridge.QUEUE_TIMEOUT
        self.assertEqual(self.b.check(j).state, "error")
        j2 = self.b.submit("https://www.douyin.com/collection/2")
        req(self.port, "/job?wait=2")
        j2.updated -= bridge.STALE + 1
        self.assertEqual(self.b.check(j2).state, "error")
        self.assertIn("ngừng phản hồi", j2.error)

    def test_empty_result_is_error(self):
        j = self.b.submit("https://www.douyin.com/collection/1")
        req(self.port, "/job?wait=2")
        req(self.port, "/result", {"id": j.id, "ok": True, "lines": []})
        self.assertEqual(j.state, "error")

    def test_bad_requests(self):
        self.assertEqual(req(self.port, "/nope")[0], 404)
        r = urllib.request.Request("http://127.0.0.1:%d/result" % self.port, data=b"{khong phai json", headers=dict(H), method="POST")
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(r, timeout=5)
        self.assertEqual(cm.exception.code, 400)

    def test_port_busy(self):
        b2 = bridge.Bridge(port=self.port)
        ok, err = b2.start()
        self.assertFalse(ok)
        self.assertIn(str(self.port), err)

    def test_job_options(self):
        self.b.submit("https://www.douyin.com/collection/1", {"merged": 1, "ads": ""})
        self.assertEqual(req(self.port, "/job?wait=2")[1]["opts"], {"merged": True, "ads": False, "mini": False, "total": 0})
        self.assertTrue(bridge.Job("https://www.douyin.com/collection/1", {"mini": 1}).opts["mini"])
        self.assertEqual(bridge.Job("https://www.douyin.com/collection/1", {"total": 167}).opts["total"], 167)
        self.assertEqual(bridge.Job("https://www.douyin.com/collection/1", {"total": "x"}).opts["total"], 0)
        self.assertEqual(bridge.Job("https://www.douyin.com/collection/1", {"total": 10 ** 9}).opts["total"], 5000)

    def test_choose_groups(self):
        j = self.b.submit("https://www.douyin.com/user/MS4wLjABAAAA")
        req(self.port, "/job?wait=2")
        gs = [{"key": "111", "name": "Bộ A  \n lạ", "n": 30}, {"key": "222", "name": "Bộ B", "n": "x"}, {"khong": "co key"}]
        st, js, _ = req(self.port, "/progress", {"id": j.id, "msg": "Có 2 bộ", "groups": gs})
        self.assertEqual((st, js), (200, {"cancel": False, "pick": None}))
        self.assertEqual(j.state, "choose")
        self.assertEqual(j.groups, [{"key": "111", "name": "Bộ A lạ", "n": 30, "url": "", "cover": ""}, {"key": "222", "name": "Bộ B", "n": 0, "url": "", "cover": ""}])
        # tien ich cu gui lai danh sach bo khi dang cho -> van la 'choose', pick chua co
        self.assertEqual(req(self.port, "/progress", {"id": j.id, "groups": gs})[1]["pick"], None)
        self.assertTrue(self.b.choose(j, ["222", "khong-ton-tai"]))
        self.assertEqual((j.state, j.pick), ("running", ["222"]))
        # sau khi chon: gui lai groups khong lam tro lai 'choose'; tien ich nhan duoc pick
        st, js, _ = req(self.port, "/progress", {"id": j.id, "groups": gs, "found": 5})
        self.assertEqual((j.state, js["pick"]), ("running", ["222"]))
        self.assertFalse(self.b.choose(j, ["111"]))                    # da chon roi: bo qua

    def test_cancel_while_choosing(self):
        j = self.b.submit("https://www.douyin.com/user/x")
        req(self.port, "/job?wait=2")
        req(self.port, "/progress", {"id": j.id, "groups": [{"key": "1", "name": "A", "n": 1}]})
        self.b.cancel(j)
        self.assertTrue(req(self.port, "/progress", {"id": j.id})[1]["cancel"])
        self.assertEqual(j.state, "cancelled")

    def test_choose_state_goes_stale_when_extension_silent(self):
        j = self.b.submit("https://www.douyin.com/user/x")
        req(self.port, "/job?wait=2")
        req(self.port, "/progress", {"id": j.id, "groups": [{"key": "1", "name": "A", "n": 1}]})
        j.updated -= bridge.STALE + 1
        self.assertEqual(self.b.check(j).state, "error")

    def test_list_kind_flow(self):
        j = self.b.submit("https://www.douyin.com/user/MS4wLjABAAAAx", None, "list")
        self.assertEqual(j.kind, "list")
        st, js, _ = req(self.port, "/job?wait=5")
        self.assertEqual((st, js["kind"], js["url"]), (200, "list", j.url))
        groups = [{"key": "7000000000000000001", "name": "Bộ  Một", "n": 30, "url": "https://www.douyin.com/collection/7000000000000000001"},
                  {"key": "7000000000000000002", "name": "Bộ Hai", "n": "12", "url": "javascript:alert(1)"},
                  {"name": "thiếu key"}, "rác"]
        st, js, _ = req(self.port, "/result", {"id": j.id, "ok": True, "groups": groups})
        self.assertEqual((st, js), (200, {"ok": True}))
        self.assertEqual(j.state, "done")
        self.assertEqual([(g["key"], g["name"], g["n"]) for g in j.groups], [("7000000000000000001", "Bộ Một", 30), ("7000000000000000002", "Bộ Hai", 12)])
        self.assertTrue(j.groups[0]["url"].startswith("https://www.douyin.com/collection/"))
        self.assertEqual(j.groups[1]["url"], "")                      # link khong phai http(s) bi bo
        self.assertEqual(j.lines, [])

    def test_list_kind_empty_or_error(self):
        j = self.b.submit("https://www.douyin.com/user/x", None, "list")
        req(self.port, "/job?wait=2")
        req(self.port, "/result", {"id": j.id, "ok": True, "groups": []})
        self.assertEqual(j.state, "error")
        self.assertIn("bộ", j.error)
        self.b.cancel(j)
        j2 = self.b.submit("https://www.douyin.com/user/y", None, "list")
        req(self.port, "/job?wait=2")
        req(self.port, "/result", {"id": j2.id, "ok": False, "error": "Trang đang hỏi captcha"})
        self.assertEqual((j2.state, j2.error), ("error", "Trang đang hỏi captcha"))

    def test_list_then_scan_jobs_in_a_row(self):
        j = self.b.submit("https://www.douyin.com/user/x", None, "list")
        req(self.port, "/job?wait=2")
        req(self.port, "/result", {"id": j.id, "ok": True, "groups": [{"key": "1234567", "name": "A", "n": 3, "url": "https://www.douyin.com/collection/1234567"}]})
        s = self.b.submit(j.groups[0]["url"], {"merged": False, "ads": False}, "scan")
        st, js, _ = req(self.port, "/job?wait=2")
        self.assertEqual((js["kind"], js["url"]), ("scan", j.groups[0]["url"]))
        req(self.port, "/result", {"id": s.id, "ok": True, "lines": ["https://www.douyin.com/video/1\tTập 1"]})
        self.assertEqual((s.state, len(s.lines)), ("done", 1))

    def test_job_original_name_option(self):
        j = self.b.submit("https://www.douyin.com/collection/1234567", {"merged": False, "ads": False, "name": "  霸道总裁  \n 爱上我 "}, "scan")
        st, js, _ = req(self.port, "/job?wait=2")
        self.assertEqual(js["opts"], {"merged": False, "ads": False, "mini": False, "total": 0, "name": "霸道总裁 爱上我"})

    def test_save_scan_txt(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = bridge.save_scan_txt(d, "https://www.douyin.com/collection/1", ["https://www.douyin.com/video/1\tBộ A - Tập 01\thttps://x/y.mp4"], 1, "Bộ A: tập/1?")
            self.assertTrue(os.path.isfile(p))
            self.assertEqual(os.path.basename(os.path.dirname(p)), "Danh sách quét")
            self.assertNotRegex(os.path.basename(p), r'[\\/:*?"<>|]')
            txt = open(p, encoding="utf-8-sig", newline="").read()
            self.assertIn("Bộ A - Tập 01", txt)
            self.assertIn("\r\n", txt)
            plan = core.BulkPlan("\n".join(l for l in txt.splitlines() if l and not l.startswith("#")), set(), False)
            self.assertEqual(len(plan.urls), 1)
            self.assertIn(plan.urls[0], plan.directs)


    PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="

    def test_scan_items_with_kinds_and_thumbs(self):
        j = self.b.submit("https://www.douyin.com/collection/1234567", None, "scan")
        req(self.port, "/job?wait=2")
        its = [{"url": "https://www.douyin.com/video/1", "name": "Bộ A - Tập 01", "direct": "https://v3-web.douyinvod.com/1.mp4", "kind": "ep", "thumb": self.PNG},
               {"url": "https://www.douyin.com/video/2", "name": "Bộ A - Tập 02\tx\ny", "kind": "ep", "thumb": "data:image/jpeg;base64,AAAA"},
               {"url": "https://www.douyin.com/video/3", "name": "Bộ A - Gộp 01-02", "direct": "javascript:1", "kind": "merged"},
               {"url": "https://www.douyin.com/video/4", "name": "Bộ A - Trailer 01", "kind": "bogus"},
               {"url": "ftp://x", "name": "bad"}, {"name": "no url"}, "rac"]
        st, js, _ = req(self.port, "/result", {"id": j.id, "ok": True, "items": its, "cover": self.PNG})
        self.assertEqual(js, {"ok": True})
        self.assertEqual(j.state, "done")
        self.assertEqual([(i["kind"], i["name"], bool(i["direct"]), bool(i["thumb"])) for i in j.items],
                         [("ep", "Bộ A - Tập 01", True, True), ("ep", "Bộ A - Tập 02 x y", False, False), ("merged", "Bộ A - Gộp 01-02", False, False), ("ep", "Bộ A - Trailer 01", False, False)])
        self.assertEqual(j.cover, self.PNG)
        self.assertEqual(len(j.lines), 4)
        self.assertEqual(j.direct_count(), 1)
        self.assertEqual(bridge.items_lines(j.items, ("ep",))[0], "https://www.douyin.com/video/1\tBộ A - Tập 01\thttps://v3-web.douyinvod.com/1.mp4")
        self.assertEqual(len(bridge.items_lines(j.items, ("merged",))), 1)

    def test_group_cover_only_png_data_url(self):
        j = self.b.submit("https://www.douyin.com/user/x", None, "list")
        req(self.port, "/job?wait=2")
        req(self.port, "/result", {"id": j.id, "ok": True, "groups": [
            {"key": "1", "name": "A", "n": 1, "cover": self.PNG}, {"key": "2", "name": "B", "n": 1, "cover": "https://evil.example/x.png"},
            {"key": "3", "name": "C", "n": 1, "cover": "data:image/png;base64," + "A" * (bridge.MAX_IMG + 10)}]})
        self.assertEqual([bool(g["cover"]) for g in j.groups], [True, False, False])

    def test_browser_filter(self):
        j = self.b.submit("https://www.douyin.com/user/x", {"browser": "Edge"}, "list")
        self.assertEqual(j.browser, "edge")
        self.assertIsNone(self.b.next_job(0.2, "chrome"))               # Chrome khong duoc nhan viec cua Edge
        self.assertEqual(j.state, "queued")
        self.assertLess(self.b.ext_age("chrome"), 3)
        self.assertIsNone(self.b.ext_age("edge"))
        self.assertIn("Edge", self.b.hint(self._aged(j)))
        st, js, _ = req(self.port, "/job?wait=2&b=edge")
        self.assertEqual((st, js["id"]), (200, j.id))
        j2 = self.b.submit("https://www.douyin.com/user/y", None, "list") if j.finished else None
        self.b.cancel(j)
        j2 = self.b.submit("https://www.douyin.com/user/y", None, "list")           # khong chi dinh trinh duyet -> bat ky nhan
        st, js, _ = req(self.port, "/job?wait=2&b=coccoc")
        self.assertEqual((st, js["id"]), (200, j2.id))

    def _aged(self, j):
        j.created -= bridge.HINT_AFTER + 1
        return j


if __name__ == "__main__":
    unittest.main()
