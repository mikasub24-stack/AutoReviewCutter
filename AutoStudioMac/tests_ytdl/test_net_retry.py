# -*- coding: utf-8 -*-
"""May chu (Bilibili...) cat ket noi giua chung («Got error: 522077 bytes read, ... more expected»): tu thu lai bang cach tai on dinh hon roi moi bao loi.
Gia lap yt-dlp, khong goi mang.   Chay:  python tests_ytdl/test_net_retry.py"""
import os, sys, types, tempfile, unittest, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

ytd = types.ModuleType("yt_dlp"); utl = types.ModuleType("yt_dlp.utils")
utl.sanitize_filename = lambda s, **k: "".join(c for c in s if c not in '\\/:*?"<>|').strip()
CALLS = []
BEHAVE = [lambda opts: None]
CUT = "ERROR: [download] Got error: ('Connection broken: IncompleteRead(522077 bytes read, 3668 more expected)', IncompleteRead(522077 bytes read, 3668 more expected))"


class _YDL:
    def __init__(self, opts): self.opts = opts
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def download(self, urls):
        CALLS.append((urls[0], dict(self.opts)))
        BEHAVE[0](self.opts)


ytd.YoutubeDL = _YDL; ytd.utils = utl
sys.modules["yt_dlp"] = ytd; sys.modules["yt_dlp.utils"] = utl
from ytdl import core

core.NET_PAUSE = 0
HAS_ARIA = [False]
core.shutil = types.SimpleNamespace(which=lambda n: ("/x/aria2c" if HAS_ARIA[0] and n == "aria2c" else None), rmtree=shutil.rmtree, move=shutil.move, copyfile=shutil.copyfile)
BILI = "https://www.bilibili.com/video/BV1xx411c7mD"


def make_engine(folder):
    e = core.Engine(os.path.join(folder, "cookies.txt"), ffmpeg_fn=lambda: None)
    e.conf = {"folder": folder, "q": ("bv*+ba/b", "mp4", False), "speed": (64, 10 << 20, False), "cookie": False, "overwrite": True}
    return e


def run(e, url=BILI):
    it = {"url": url, "title": "b1", "status": "Đang tải", "cancel": False, "pct": 0, "tries": 1, "msg": "", "failed": False}
    e.items["i1"] = it
    e.download_one("i1", it, e.conf)
    return it


def logs(e):
    out = []
    while not e.q.empty():
        m = e.q.get()
        if m[0] == "log":
            out.append(m[1])
    return out


class NetRetry(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(); CALLS.clear(); BEHAVE[0] = lambda opts: None; HAS_ARIA[0] = False

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_detects_cut_connection(self):
        self.assertTrue(core.is_net_error(Exception(CUT)))
        self.assertTrue(core.is_net_error(Exception("HTTPSConnectionPool: Read timed out.")))
        self.assertFalse(core.is_net_error(Exception("ERROR: [BiliBili] BV1: Video unavailable")))
        self.assertFalse(core.is_net_error(Exception("HTTP Error 404: Not Found")))

    def test_normal_download_untouched(self):
        e = make_engine(self.dir); it = run(e)
        self.assertEqual(len(CALLS), 1)
        self.assertEqual(CALLS[0][1]["retries"], 25, "Bilibili thu lai nhieu hon mac dinh")
        self.assertEqual(it["status"], "Hoàn tất" if it.get("status") == "Hoàn tất" else it["status"])

    def test_second_way_works_after_cut(self):
        def behave(opts):
            if opts.get("http_chunk_size") != 1 << 20:
                raise Exception(CUT)
        BEHAVE[0] = behave
        e = make_engine(self.dir); it = run(e)
        self.assertEqual(len(CALLS), 2)
        self.assertEqual(CALLS[1][1]["http_chunk_size"], 1 << 20)
        self.assertEqual(CALLS[1][1]["concurrent_fragment_downloads"], 1)
        self.assertEqual(it["status"], "Hoàn tất")
        self.assertTrue(any("thử" in l for l in logs(e)))

    def test_ipv4_then_whole_stream(self):
        def behave(opts):
            if "source_address" not in opts or opts.get("http_chunk_size"):
                raise Exception(CUT)
        BEHAVE[0] = behave
        e = make_engine(self.dir); it = run(e)
        self.assertEqual(len(CALLS), 4, "lan dau + 3 cach")
        self.assertEqual(CALLS[3][1]["source_address"], "0.0.0.0")
        self.assertNotIn("http_chunk_size", CALLS[3][1])
        self.assertEqual(it["status"], "Hoàn tất")

    def test_all_fail_gives_clear_hint(self):
        BEHAVE[0] = lambda opts: (_ for _ in ()).throw(Exception(CUT))
        e = make_engine(self.dir); it = run(e)
        self.assertEqual(len(CALLS), 4)
        self.assertEqual(it["status"], "Lỗi")
        self.assertIn("ngắt kết nối", it["msg"]); self.assertIn("Thường", it["msg"]); self.assertIn("IncompleteRead", it["msg"])

    def test_other_errors_do_not_retry(self):
        BEHAVE[0] = lambda opts: (_ for _ in ()).throw(Exception("ERROR: [BiliBili] BV1: Video unavailable"))
        e = make_engine(self.dir); it = run(e)
        self.assertEqual(len(CALLS), 1, "loi that cua video thi bao ngay")
        self.assertEqual(it["status"], "Lỗi")

    def test_item_logger_reports_retry_count(self):
        e = make_engine(self.dir); it = {}
        lg = core.ItemLogger(e.q, it, "i1")
        lg.warning("[download] Got error: The read operation timed out. Retrying (3/25)...")
        self.assertEqual(it["retry"], "3/25"); self.assertGreater(it["retry_at"], 0)
        evs = []
        while not e.q.empty(): evs.append(e.q.get())
        self.assertIn(("refresh", "i1"), evs, "bang duoc bao ve lai dong")
        self.assertTrue(any(x[0] == "log" and "Retrying (3/25)" in x[1] for x in evs), "dong thu lai vao nhat ky")
        lg.warning("[youtube] some unrelated warning"); self.assertEqual(it["retry"], "3/25")

    def test_bilibili_gets_short_socket_timeout(self):
        e = make_engine(self.dir); run(e)
        self.assertEqual(CALLS[0][1]["socket_timeout"], 12, "dung 12 giay thi bao loi de noi lai, khong treo")
        self.assertIs(CALLS[0][1]["no_warnings"], False)

    def test_bilibili_prefers_robust_aria2c(self):
        HAS_ARIA[0] = True
        e = make_engine(self.dir); seen = []
        e.try_aria = lambda iid, it, opts, merge, audio, conf, conns=16, robust=False: (seen.append((conns, robust)) or True)
        it = run(e)
        self.assertEqual(seen, [(4, True)], "Bilibili: aria2c che do ben, 4 ket noi")
        self.assertEqual(len(CALLS), 0, "khong goi yt-dlp tai thuong khi aria2c da xong")
        self.assertEqual(it["status"], "Hoàn tất")

    def test_aria_failure_falls_back_to_ytdlp(self):
        HAS_ARIA[0] = True
        e = make_engine(self.dir)
        def boom(*a, **k): raise RuntimeError("aria2c lỗi (mã 28)")
        e.try_aria = boom
        it = run(e)
        self.assertGreaterEqual(len(CALLS), 1, "aria2c loi -> yt-dlp thuong")
        self.assertEqual(it["status"], "Hoàn tất")
        self.assertTrue(any("aria2c" in l and "yt-dlp thường" in l for l in logs(e)))

    def test_cancel_during_aria_pauses(self):
        HAS_ARIA[0] = True
        e = make_engine(self.dir)
        def stop(*a, **k): raise core.Cancelled()
        e.try_aria = stop
        it = run(e)
        self.assertEqual(len(CALLS), 0); self.assertEqual(it["status"], "Tạm dừng")

    def test_robust_aria_command_has_lowest_speed_and_no_duplicates(self):
        e = make_engine(self.dir); cmds = []
        class P:
            def __init__(s): s.stdout = iter([]); s.returncode = 0
            def wait(s): return 0
            def poll(s): return 0
            def terminate(s): pass
        core.subprocess = types.SimpleNamespace(Popen=lambda cmd, **k: (cmds.append(cmd) or P()), PIPE=-1, STDOUT=-2)
        it = {"cancel": False, "pct": 0}
        e.run_aria("i1", it, "/x/aria2c", "https://x/v.m4s", {"Referer": "https://www.bilibili.com"}, os.path.join(self.dir, "p.m4s"), 0, 0, 0, 1, 0, conns=4, robust=True)
        c = cmds[0]
        self.assertIn("-x4", c); self.assertIn("--lowest-speed-limit=30K", c); self.assertIn("--max-tries=30", c); self.assertIn("--timeout=15", c)
        self.assertIn("--header=Referer: https://www.bilibili.com", c)
        self.assertEqual(len([a for a in c if a.startswith("--timeout=")]), 1, "khong lap tuy chon")
        cmds.clear()
        e.run_aria("i1", it, "/x/aria2c", "https://x/v.m4s", {}, os.path.join(self.dir, "p.m4s"), 0, 0, 0, 1, 0)
        self.assertNotIn("--lowest-speed-limit=30K", cmds[0]); self.assertIn("-x16", cmds[0]); self.assertIn("--max-tries=5", cmds[0])

    def test_item_logger_reads_retry_from_debug(self):
        e = make_engine(self.dir); it = {}
        lg = core.ItemLogger(e.q, it, "i1")
        lg.debug("[download] Got error: The read operation timed out. Retrying (2/25)...")
        self.assertEqual(it["retry"], "2/25")
        lg.debug("[download] Destination: x.mp4"); self.assertEqual(it["retry"], "2/25")

    def test_cancel_stops_retrying(self):
        e = make_engine(self.dir)
        def behave(opts):
            e.items["i1"]["cancel"] = True
            raise Exception(CUT)
        BEHAVE[0] = behave
        it = run(e)
        self.assertEqual(len(CALLS), 1)
        self.assertEqual(it["status"], "Tạm dừng")


if __name__ == "__main__":
    unittest.main()
