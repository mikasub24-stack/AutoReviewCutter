# -*- coding: utf-8 -*-
"""Tai YouTube khi «Requested format is not available»: tu thu bo cookie / doi client roi moi bao loi. Gia lap yt-dlp, khong goi mang.
Chay:  python tests_ytdl/test_youtube_fallback.py"""
import os, sys, types, tempfile, unittest, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

ytd = types.ModuleType("yt_dlp"); utl = types.ModuleType("yt_dlp.utils")
utl.sanitize_filename = lambda s, **k: "".join(c for c in s if c not in '\\/:*?"<>|').strip()
CALLS = []          # moi lan YoutubeDL(opts).download: (url, ban sao opts)
BEHAVE = [lambda opts: None]
FMT_ERR = "ERROR: [youtube] Qun2kAShRBY: Requested format is not available. Use --list-formats for a list of available formats"


class _YDL:
    def __init__(self, opts):
        self.opts = opts
        opts["logger"].warning("[youtube] Qun2kAShRBY: Only images are available for download. use --list-formats to see them")

    def __enter__(self): return self
    def __exit__(self, *a): return False

    def download(self, urls):
        CALLS.append((urls[0], dict(self.opts)))
        BEHAVE[0](self.opts)


ytd.YoutubeDL = _YDL; ytd.utils = utl
sys.modules["yt_dlp"] = ytd; sys.modules["yt_dlp.utils"] = utl
from ytdl import core

URL = "https://www.youtube.com/watch?v=Qun2kAShRBY"


def make_engine(folder, cookie=True, aria=False):
    e = core.Engine(os.path.join(folder, "cookies.txt"), ffmpeg_fn=lambda: None)
    if cookie:
        with open(e.cookie_file, "w") as f:
            f.write("# Netscape HTTP Cookie File\n")
    e.conf = {"folder": folder, "q": ("bv*+ba/b", "mp4", False), "speed": (1, 0, aria), "cookie": cookie, "overwrite": True}
    return e


def run(e, url=URL):
    iid = "i1"
    it = {"url": url, "title": "s1", "status": "Đang tải", "cancel": False, "pct": 0, "tries": 1, "msg": "", "failed": False}
    e.items[iid] = it
    e.download_one(iid, it, e.conf)
    return it


def logs(e):
    out = []
    while not e.q.empty():
        m = e.q.get()
        if m[0] == "log":
            out.append(m[1])
    return out


def clients(opts):
    return ((opts.get("extractor_args") or {}).get("youtube") or {}).get("player_client")


class YoutubeFallback(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        CALLS.clear()
        BEHAVE[0] = lambda opts: None

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_normal_download_is_untouched(self):
        e = make_engine(self.dir)
        run(e)
        self.assertEqual(len(CALLS), 1, "tai duoc ngay thi khong thu cach nao khac")
        self.assertIn("cookiefile", CALLS[0][1])
        self.assertIsNone(clients(CALLS[0][1]))

    def test_cookie_free_retry_recovers(self):
        def behave(o):
            if "cookiefile" in o:
                raise RuntimeError(FMT_ERR)
        BEHAVE[0] = behave
        e = make_engine(self.dir)
        it = run(e)
        self.assertEqual(len(CALLS), 2)
        self.assertNotIn("cookiefile", CALLS[1][1], "lan thu hai khong dung cookie hong")
        self.assertEqual(it["status"], "Hoàn tất")
        text = "\n".join(logs(e))
        self.assertIn("thử: bỏ cookie", text)
        self.assertIn("lấy được định dạng", text)

    def test_next_client_when_cookie_free_default_fails(self):
        def behave(o):
            if clients(o) != ["android_vr", "tv"]:
                raise RuntimeError(FMT_ERR)
        BEHAVE[0] = behave
        e = make_engine(self.dir)
        run(e)
        self.assertEqual([c[1].get("cookiefile") is not None for c in CALLS], [True, False, False])
        self.assertEqual(clients(CALLS[2][1]), ["android_vr", "tv"])

    def test_client_that_needs_cookie_keeps_it(self):
        def behave(o):
            if clients(o) != ["tv", "web_safari"]:
                raise RuntimeError(FMT_ERR)
        BEHAVE[0] = behave
        e = make_engine(self.dir)
        run(e)
        self.assertIn("cookiefile", CALLS[-1][1])
        self.assertEqual(clients(CALLS[-1][1]), ["tv", "web_safari"])

    def test_without_cookie_there_is_no_cookie_only_variant(self):
        BEHAVE[0] = lambda o: (_ for _ in ()).throw(RuntimeError(FMT_ERR))
        e = make_engine(self.dir, cookie=False)
        it = run(e)
        self.assertEqual(it["status"], "Lỗi")
        self.assertEqual([clients(c[1]) for c in CALLS], [None, ["android_vr", "tv"], ["ios", "mweb"]])
        self.assertTrue(all("cookiefile" not in c[1] for c in CALLS))

    def test_all_fail_gives_an_actionable_message(self):
        BEHAVE[0] = lambda o: (_ for _ in ()).throw(RuntimeError(FMT_ERR))
        e = make_engine(self.dir)
        it = run(e)
        self.assertEqual(it["status"], "Lỗi")
        self.assertTrue(it["msg"].startswith("YouTube không trả định dạng nào"), it["msg"])
        self.assertIn("Quét cookie", it["msg"])
        self.assertEqual(len(CALLS), 1 + len(core.yt_variants(True)))
        text = "\n".join(logs(e))
        self.assertIn("Requested format is not available", text, "loi goc cua YouTube van duoc ghi o nhat ky")

    def test_other_errors_are_reported_at_once(self):
        BEHAVE[0] = lambda o: (_ for _ in ()).throw(RuntimeError("ERROR: [youtube] Qun2kAShRBY: Private video. Sign in if you've been granted access"))
        e = make_engine(self.dir)
        it = run(e)
        self.assertEqual(len(CALLS), 1, "video rieng tu: thu lai cung vo ich")
        self.assertIn("Private video", it["msg"])

    def test_real_yt_dlp_warnings_reach_the_log(self):
        BEHAVE[0] = lambda o: None
        e = make_engine(self.dir)
        run(e)
        self.assertIn("Only images are available", "\n".join(logs(e)))

    def test_stop_during_retries(self):
        e = make_engine(self.dir)
        def behave(o):
            if len(CALLS) == 1:
                e.items["i1"]["cancel"] = True
            raise RuntimeError(FMT_ERR)
        BEHAVE[0] = behave
        it = run(e)
        self.assertEqual(len(CALLS), 1, "bam tam dung thi khong thu them cach nao")
        self.assertEqual(it["status"], "Tạm dừng")

    def test_aria_path_uses_the_same_ladder(self):
        e = make_engine(self.dir, aria=True)
        seen = []
        def fake_aria(iid, it, opts, merge, audio, conf):
            seen.append((("cookiefile" in opts), clients(opts)))
            if "cookiefile" in opts:
                raise RuntimeError(FMT_ERR)
            return True
        e.try_aria = fake_aria
        it = run(e)
        self.assertEqual(seen, [(True, None), (False, None)])
        self.assertEqual(it["status"], "Hoàn tất")

    def test_other_sites_are_not_affected(self):
        BEHAVE[0] = lambda o: (_ for _ in ()).throw(RuntimeError(FMT_ERR))
        e = make_engine(self.dir)
        it = run(e, "https://example.com/video.mp4")
        self.assertEqual(len(CALLS), 1, "chi YouTube moi co thang thu cach")
        self.assertEqual(it["status"], "Lỗi")

    def test_url_detection(self):
        for u in ("https://www.youtube.com/watch?v=x", "https://youtu.be/x", "https://m.youtube.com/shorts/x", "https://www.youtube-nocookie.com/embed/x"):
            self.assertTrue(core.is_youtube(u), u)
        for u in ("https://douyin.com/video/1", "https://notyoutu.example/x", "", None):
            self.assertFalse(core.is_youtube(u), u)
        self.assertTrue(core.is_format_error(Exception("ERROR: [youtube] x: Only images are available for download")))
        self.assertFalse(core.is_format_error(Exception("HTTP Error 403: Forbidden")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
