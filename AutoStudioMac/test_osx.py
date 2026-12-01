# -*- coding: utf-8 -*-
"""Thu phan ho tro macOS (osx.py + cac cho da vá): chay duoc tren moi he dieu hanh:  python -m unittest test_osx -v"""
import os, sys, tempfile, unittest
from types import SimpleNamespace as NS
from unittest import mock

import osx

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def fake_run(table):
    calls = []

    def run(cmd, **kw):
        calls.append(list(cmd))
        for key, out in table.items():
            if key in " ".join(cmd):
                return NS(returncode=out.get("rc", 0), stdout=out.get("out", ""), stderr=b"")
        return NS(returncode=1, stdout="", stderr=b"")
    run.calls = calls
    return run


class Paths(unittest.TestCase):
    def test_path_mac_adds_homebrew_once(self):
        got = osx.augment_path("/usr/bin:/bin", "darwin").split(":")
        self.assertEqual(got[:5], osx.MAC_PATHS)
        self.assertIn("/usr/bin", got)
        self.assertEqual(len(got), len(set(got)))
        self.assertEqual(osx.augment_path("/opt/homebrew/bin:/usr/bin", "darwin").split(":").count("/opt/homebrew/bin"), 1)
        self.assertIn("/usr/bin", osx.augment_path("", "darwin").split(":"))

    def test_path_other_platforms_untouched(self):
        self.assertEqual(osx.augment_path("/usr/bin:/bin", "linux"), "/usr/bin:/bin")

    def test_open_path_per_platform(self):
        calls = []
        with mock.patch.object(osx, "IS_WIN", False), mock.patch.object(osx, "IS_MAC", True):
            osx.open_path("/tmp/x y", run=lambda c: calls.append(c))
        with mock.patch.object(osx, "IS_WIN", False), mock.patch.object(osx, "IS_MAC", False):
            osx.open_path("/tmp/z", run=lambda c: calls.append(c))
        self.assertEqual(calls, [["open", "/tmp/x y"], ["xdg-open", "/tmp/z"]])

    def test_install_adds_startfile_and_mac_path(self):
        saved = getattr(os, "startfile", None)
        env = dict(os.environ)
        try:
            if hasattr(os, "startfile"):
                del os.startfile
            with mock.patch.object(osx, "IS_MAC", True):
                os.environ["PATH"] = "/usr/bin:/bin"
                osx.install()
                osx.install()
            self.assertTrue(callable(os.startfile))
            self.assertTrue(os.environ["PATH"].startswith("/opt/homebrew/bin:"))
        finally:
            os.environ.clear(); os.environ.update(env)
            if saved is not None:
                os.startfile = saved
            elif hasattr(os, "startfile"):
                del os.startfile

    def test_fonts(self):
        self.assertTrue(osx.UI and osx.MONO and osx.SYM)
        if sys.platform == "darwin":
            self.assertEqual((osx.UI, osx.MONO), ("Helvetica Neue", "Menlo"))
        elif os.name == "nt":
            self.assertEqual((osx.UI, osx.MONO), ("Segoe UI", "Consolas"))

    def test_tk_scaling_only_on_mac(self):
        root = mock.Mock()
        with mock.patch.object(osx, "IS_MAC", False):
            self.assertFalse(osx.tk_scaling(root))
        root.tk.call.assert_not_called()
        with mock.patch.object(osx, "IS_MAC", True):
            self.assertTrue(osx.tk_scaling(root))
        root.tk.call.assert_called_once_with("tk", "scaling", 96.0 / 72.0)


class Hardware(unittest.TestCase):
    def test_machine_uuid(self):
        out = '+-o Root\n    "IOPlatformUUID" = "ABCDEF12-3456-7890-ABCD-EF1234567890"\n    "other" = "x"\n'
        self.assertEqual(osx.machine_uuid(run=fake_run({"ioreg": {"out": out}})), "abcdef12-3456-7890-abcd-ef1234567890")
        self.assertEqual(osx.machine_uuid(run=fake_run({})), "")

    def test_mem_gb(self):
        vm = "Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages free:                               20000.\nPages inactive:                           30000.\nPages speculative:                         1000.\n"
        run = fake_run({"hw.memsize": {"out": str(16 * 2 ** 30)}, "vm_stat": {"out": vm}})
        total, free = osx.mem_gb(run=run)
        self.assertAlmostEqual(total, 16.0)
        self.assertAlmostEqual(free, 51000 * 16384 / 2.0 ** 30, places=3)
        self.assertIsNone(osx.mem_gb(run=fake_run({})))

    def test_backup_path(self):
        with mock.patch.object(osx, "IS_MAC", True):
            self.assertEqual(osx.lic_backup_path("/Users/a"), "/Users/a/Library/Application Support/AutoStudio/state.dat")
        with mock.patch.object(osx, "IS_MAC", False):
            self.assertEqual(osx.lic_backup_path("/home/a"), "")


class CapCut(unittest.TestCase):
    def test_drafts_dir(self):
        d = osx.capcut_drafts_dirs("/Users/a")
        self.assertTrue(d[0].endswith("/Movies/CapCut/User Data/Projects/com.lveditor.draft"))
        self.assertEqual(osx.capcut_drafts_dir("/Users/a", isdir=lambda p: p == d[1]), d[1])
        self.assertEqual(osx.capcut_drafts_dir("/Users/a", isdir=lambda p: False), d[0])

    def test_app_running_quit_launch(self):
        self.assertEqual(osx.capcut_app(isdir=lambda p: p == "/Applications/CapCut.app"), "/Applications/CapCut.app")
        self.assertEqual(osx.capcut_app(isdir=lambda p: False, home="/Users/a"), "")
        self.assertTrue(osx.capcut_running(run=fake_run({"pgrep": {"out": b"123\n"}})))
        self.assertFalse(osx.capcut_running(run=fake_run({})))
        run = fake_run({"osascript": {}, "pkill": {}})
        osx.capcut_quit(False, run=run)
        osx.capcut_quit(True, run=run)
        self.assertEqual(run.calls[0][0], "osascript")
        self.assertEqual(run.calls[1][:3], ["pkill", "-9", "-x"])
        calls = []
        osx.capcut_launch("/Applications/CapCut.app", run=lambda c: calls.append(c))
        self.assertEqual(calls, [["open", "/Applications/CapCut.app"]])

    def test_capcut_modules_use_mac_paths(self):
        import capcut, projects
        with mock.patch.object(sys, "platform", "darwin"):
            with mock.patch.object(osx, "capcut_drafts_dir", return_value="/m/drafts"):
                self.assertEqual(capcut.default_drafts_dir(), "/m/drafts")
            with mock.patch.object(osx, "capcut_app", return_value="/Applications/CapCut.app"):
                self.assertEqual(capcut.capcut_exe(), "/Applications/CapCut.app")
            with mock.patch.object(osx, "capcut_running", return_value=True):
                self.assertTrue(projects.capcut_running())
                self.assertTrue(capcut._is_running())
            quit_calls = []
            with mock.patch.object(osx, "capcut_quit", side_effect=lambda f=False: quit_calls.append(f)):
                capcut._close_capcut(True)
            self.assertEqual(quit_calls, [True])
            launched = []
            with mock.patch.object(osx, "capcut_launch", side_effect=launched.append):
                capcut._launch("/Applications/CapCut.app")
            self.assertEqual(launched, ["/Applications/CapCut.app"])


class Licensing(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.patches = [mock.patch.dict(os.environ, {"HOME": self.home, "USERPROFILE": self.home}), mock.patch.object(sys, "platform", "darwin"), mock.patch.object(osx, "IS_MAC", True)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_machine_code_comes_from_hardware_uuid(self):
        import licensing
        with mock.patch.object(osx, "machine_uuid", return_value="aaaa-bbbb"):
            a = licensing.machine_code()
        with mock.patch.object(osx, "machine_uuid", return_value="cccc-dddd"):
            b = licensing.machine_code()
        with mock.patch.object(osx, "machine_uuid", return_value="aaaa-bbbb"):
            self.assertEqual(licensing.machine_code(), a)
        self.assertNotEqual(a, b)
        self.assertRegex(a, r"^[A-Z2-7]{4}(-[A-Z2-7]{4}){3}$")

    def test_trial_is_3_days_and_survives_deleting_the_main_file(self):
        import datetime, licensing
        self.assertEqual(licensing.TRIAL_DAYS, 3)
        day0 = datetime.date(2026, 12, 1)
        with mock.patch.object(osx, "machine_uuid", return_value="aaaa-bbbb"):
            s = licensing.status(today=day0)
            self.assertEqual((s["mode"], s["days_left"]), ("trial", 3))
            backup = osx.lic_backup_path()
            self.assertTrue(os.path.isfile(backup), "ban sao thu hai (thay registry) phai duoc ghi")
            os.remove(licensing._store_path())                   # nguoi dung xoa tep de dung thu lai
            s2 = licensing.status(today=day0 + datetime.timedelta(days=2))
            self.assertEqual((s2["mode"], s2["days_left"]), ("trial", 1), "xoa tep chinh khong duoc reset dung thu")
            s3 = licensing.status(today=day0 + datetime.timedelta(days=3))
            self.assertEqual(s3["mode"], "expired")


class Config(unittest.TestCase):
    def test_no_self_update_on_mac(self):
        import importlib, appinfo
        with mock.patch.object(sys, "platform", "darwin"):
            importlib.reload(appinfo)
            self.assertEqual(appinfo.UPDATE_URL, "")
        importlib.reload(appinfo)

    def test_ffmpeg_lookup_on_mac(self):
        import tools
        with mock.patch.object(sys, "platform", "darwin"):
            self.assertIn("/opt/homebrew/bin/ffmpeg", tools.candidates())
            with mock.patch.object(tools, "find_ffmpeg", return_value=None):
                with self.assertRaises(tools.ToolError) as cm:
                    tools.ensure_ffmpeg()
            self.assertIn("brew install ffmpeg", str(cm.exception))

    def test_deno_download_url_matches_mac_arch(self):
        import importlib
        for machine, want in (("arm64", "aarch64-apple-darwin"), ("x86_64", "x86_64-apple-darwin")):
            with mock.patch.object(sys, "platform", "darwin"), mock.patch("platform.machine", return_value=machine):
                from datahub import packs
                importlib.reload(packs)
                self.assertIn(want, packs.Deno.url)
                self.assertEqual(packs.Aria2.url, "" if os.name != "nt" else packs.Aria2.url)
        from datahub import packs
        importlib.reload(packs)

    def test_browsers_found_in_mac_applications(self):
        from ytdl import browsers
        chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        with mock.patch.object(sys, "platform", "darwin"), mock.patch("os.path.isfile", side_effect=lambda p: p == chrome):
            self.assertEqual(browsers.find("chrome"), chrome)
            self.assertEqual(browsers.find("edge"), "")


class Extension(unittest.TestCase):
    """Cau noi voi tien ich YT Cookie Exporter + quet cookie tren macOS."""
    LSOF = ("p4321\nn127.0.0.1:47653\n"                                      # chinh Auto Studio dang nghe
            "p4321\nn127.0.0.1:47653->127.0.0.1:50321\n"                      # dau server cua ket noi
            "p777\nn127.0.0.1:50321->127.0.0.1:47653\n")                      # dau client = tien ich (trinh duyet)

    def test_lsof_finds_client_pid(self):
        from ytdl import peer
        self.assertEqual(peer.parse_lsof(self.LSOF, 50321, 47653), 777)
        self.assertEqual(peer.parse_lsof(self.LSOF, 50999, 47653), 0)
        self.assertEqual(peer.parse_lsof("", 1, 2), 0)

    def test_mac_browser_names(self):
        from ytdl import peer
        for n, c in (("/Applications/Google Chrome.app/Contents/Frameworks/Google Chrome Framework.framework/Versions/130/Helpers/Google Chrome Helper.app/Contents/MacOS/Google Chrome Helper", "chrome"),
                     ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "chrome"),
                     ("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge Helper (Renderer)", "edge"),
                     ("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser Helper", "brave"),
                     ("/Applications/CocCoc.app/Contents/MacOS/CocCoc Helper", "coccoc"),
                     ("/System/Applications/Safari.app/Contents/MacOS/Safari", "")):
            self.assertEqual(peer.exe_to_code(n), c, n)

    def test_process_name_uses_lsof_then_ps_on_mac(self):
        from ytdl import peer
        run = fake_run({"lsof": {"out": self.LSOF}, "ps -p 777": {"out": "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser Helper\n"}})
        with mock.patch.object(sys, "platform", "darwin"), mock.patch("subprocess.run", run):
            name = peer.process_name(50321, 47653)
        self.assertEqual(peer.exe_to_code(name), "brave")
        self.assertTrue(any("lsof" in " ".join(c) for c in run.calls))

    def test_launch_uses_open_a_on_mac(self):
        from ytdl import browsers
        chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        popen = mock.Mock()
        with mock.patch.object(sys, "platform", "darwin"), mock.patch.object(browsers, "find", return_value=chrome), \
                mock.patch("subprocess.Popen", popen):
            self.assertEqual(browsers.launch("chrome"), (True, ""))
        self.assertEqual(popen.call_args[0][0], ["/usr/bin/open", "-a", "/Applications/Google Chrome.app"])

    def test_safari_only_offered_on_mac(self):
        import importlib
        from ytdl import core
        try:
            with mock.patch.object(sys, "platform", "darwin"):
                importlib.reload(core)
                self.assertIn("safari", core.BROWSERS)
            with mock.patch.object(sys, "platform", "win32"):
                importlib.reload(core)
                self.assertNotIn("safari", core.BROWSERS)
        finally:
            importlib.reload(core)


class SubvoiceBrowser(unittest.TestCase):
    def test_all_four_browsers_found_on_mac_including_user_applications(self):
        from subvoice import browser
        home = os.path.expanduser("~")
        want = {1: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                2: "/Applications/CocCoc.app/Contents/MacOS/CocCoc",
                3: "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                4: "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"}
        with mock.patch.object(sys, "platform", "darwin"):
            for choice, path in want.items():
                self.assertIn(path, browser.browser_paths(choice), choice)
                self.assertIn(os.path.join(home, path.lstrip("/")), browser.browser_paths(choice), choice)
            with mock.patch("os.path.exists", side_effect=lambda p: p == want[2]):
                self.assertEqual(browser.find_browser(0), want[2])      # tu dong: co Coc Coc la dung duoc

    def test_not_found_message_tells_mac_user_what_to_do(self):
        from subvoice import browser
        with mock.patch.object(sys, "platform", "darwin"), mock.patch.object(browser, "port_open", return_value=False), \
                mock.patch.object(browser, "find_browser", return_value=""):
            with self.assertRaises(RuntimeError) as cm:
                browser.launch(0)
        self.assertIn("Applications", str(cm.exception))
        self.assertIn("google.com/chrome", str(cm.exception))

    def test_windows_paths_unchanged(self):
        from subvoice import browser
        with mock.patch.object(sys, "platform", "linux"), mock.patch.dict(os.environ, {"PROGRAMFILES": "C:/PF"}, clear=False):
            self.assertFalse([p for p in browser.browser_paths(0) if ".app/" in p])        # ngoai macOS khong them duong dan .app


class MacAppNames(unittest.TestCase):
    def test_coc_coc_found_by_name_whatever_the_app_is_called(self):
        from subvoice import browser
        for app in ("CocCoc.app", "Cốc Cốc.app", "Co\u0302\u0301c Co\u0302\u0301c.app"):
            with tempfile.TemporaryDirectory() as root:
                d = os.path.join(root, app, "Contents", "MacOS"); os.makedirs(d)
                exe = os.path.join(d, "Coc Coc Browser"); open(exe, "w").close()
                os.makedirs(os.path.join(root, "Docker.app", "Contents", "MacOS"))
                real_listdir, real_join = os.listdir, os.path.join
                with mock.patch.object(sys, "platform", "darwin"), mock.patch("os.path.expanduser", return_value="/nonexistent"):
                    with mock.patch.object(browser.os, "listdir", side_effect=lambda p: real_listdir(root if p == "/Applications" else p)), \
                            mock.patch.object(browser.os.path, "join", side_effect=lambda *a: real_join(*(root if x == "/Applications" else x for x in a))):
                        self.assertEqual(browser._mac_scan("coccoc"), [exe], app)


class MediaInfoUnicodePath(unittest.TestCase):
    """Loi that: 'An error occured while opening /Users/.../tai xuong gemini dich xong/clips/0001.mp3 with libmediainfo' (duong dan co dau, app mo bang Finder)."""
    VN = "tải xuống gemini dịch xong (Auto Studio)"

    def _file(self, root):
        d = os.path.join(root, self.VN, "clips"); os.makedirs(d)
        f = os.path.join(d, "0001.mp3"); open(f, "wb").write(b"x")
        return f

    def _orig(self, ok_after_locale=False):
        state = {"calls": [], "locale": False}

        def orig(path, *a, **k):
            state["calls"].append(path)
            if not path.isascii() and not (ok_after_locale and state["locale"]):
                raise RuntimeError("An error occured while opening %s with libmediainfo" % path)
            return "INFO:" + os.path.basename(path)
        return orig, state

    def test_ascii_or_windows_untouched(self):
        orig, st = self._orig()
        with tempfile.TemporaryDirectory() as root, mock.patch.object(osx, "IS_MAC", True):
            f = os.path.join(root, "a.mp3"); open(f, "wb").close()
            self.assertEqual(osx.mediainfo_parse(orig, f), "INFO:a.mp3")
            self.assertEqual(st["calls"], [f])
        orig, st = self._orig()
        with tempfile.TemporaryDirectory() as root, mock.patch.object(osx, "IS_MAC", False):
            f = self._file(root)
            with self.assertRaises(RuntimeError):
                osx.mediainfo_parse(orig, f)                    # Windows: khong an loi, khong thu lai
            self.assertEqual(st["calls"], [f])

    def test_mac_retry_after_utf8_locale(self):
        orig, st = self._orig(ok_after_locale=True)
        with tempfile.TemporaryDirectory() as root, mock.patch.object(osx, "IS_MAC", True), \
                mock.patch.object(osx, "fix_locale", side_effect=lambda: st.__setitem__("locale", True) or "en_US.UTF-8") as fl:
            f = self._file(root)
            self.assertEqual(osx.mediainfo_parse(orig, f), "INFO:0001.mp3")
            fl.assert_called_once()
            self.assertEqual(st["calls"], [f, f])

    def test_mac_falls_back_to_ascii_temp_link(self):
        orig, st = self._orig()
        with tempfile.TemporaryDirectory() as root, mock.patch.object(osx, "IS_MAC", True), mock.patch.object(osx, "fix_locale", return_value=""):
            f = self._file(root)
            self.assertEqual(osx.mediainfo_parse(orig, f), "INFO:f.mp3")
            self.assertEqual(len(st["calls"]), 3)
            tmp = st["calls"][-1]
            self.assertTrue(tmp.isascii())
            self.assertFalse(os.path.exists(tmp))                # da don dep thu muc tam

    def test_missing_file_keeps_original_error(self):
        orig, _ = self._orig()
        with mock.patch.object(osx, "IS_MAC", True), self.assertRaises(RuntimeError):
            osx.mediainfo_parse(orig, "/khong/co/tệp/0001.mp3")

    def test_fix_locale_noop_off_mac_and_never_raises(self):
        with mock.patch.object(osx, "IS_MAC", False):
            self.assertEqual(osx.fix_locale(), "")
        import locale
        with mock.patch.object(osx, "IS_MAC", True), mock.patch.object(locale, "setlocale", side_effect=locale.Error("x")):
            self.assertEqual(osx.fix_locale(), "")

    def test_patched_parse_uses_the_helper(self):
        """capcut._fix_mediainfo (va ban smartcut, projects) phai goi osx.mediainfo_parse."""
        import types
        for modname in ("capcut", "smartcut.capcut", "projects"):
            class MI:
                @staticmethod
                def parse(filename, *a, **k):
                    return types.SimpleNamespace(video_tracks=[], audio_tracks=[], image_tracks=[], general_tracks=[])
            fake = types.ModuleType("pymediainfo")
            fake.MediaInfo = MI
            mod = __import__(modname, fromlist=["x"])
            with mock.patch.dict(sys.modules, {"pymediainfo": fake}), mock.patch.object(osx, "mediainfo_parse", wraps=osx.mediainfo_parse) as mp:
                mod._fix_mediainfo()
                MI.parse("/tmp/x.mp3")
                self.assertEqual(mp.call_count, 1, modname)


if __name__ == "__main__":
    unittest.main()
