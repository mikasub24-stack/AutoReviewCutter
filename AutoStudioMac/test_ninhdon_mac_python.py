# -*- coding: utf-8 -*-
"""Trinh doc van ban (Ninh Don) tren Mac: may chua co Python 3.10-3.13 thi tu tai Python dong goi san (python-build-standalone) thay vi bao loi kieu Windows."""
import http.server, io, os, shutil, socketserver, stat, sys, tarfile, tempfile, threading, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ninhdon import engine as E

FAKE_PY = "#!/bin/sh\ncase \"$*\" in\n  *sys.version_info*) echo 3.12;;\n  *\"-m pip --version\"*) echo pip 24.0;;\n  *) exit 0;;\nesac\n"


def make_tar(path, evil=False, filler=150, with_python=True):
    with tarfile.open(path, "w:gz") as tf:
        def add(name, data=b"x", mode=0o644):
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode = len(data), mode
            tf.addfile(ti, io.BytesIO(data))
        if with_python:
            add("python/bin/python3.12", FAKE_PY.encode(), 0o755)
            ln = tarfile.TarInfo("python/bin/python")
            ln.type, ln.linkname = tarfile.SYMTYPE, "python3.12"
            tf.addfile(ln)
            ln = tarfile.TarInfo("python/bin/python3")
            ln.type, ln.linkname = tarfile.SYMTYPE, "python3.12"
            tf.addfile(ln)
        for i in range(filler):
            add("python/lib/python3.12/m%03d.py" % i, b"# m")
        add("README-ngoai-thu-muc", b"khong duoc giai nen")
        if evil:
            add("python/../../thoat.txt", b"evil")
            add("python//tuyet_doi/../../thoat2.txt", b"evil")
            ln = tarfile.TarInfo("python/bin/lien_ket_xau")
            ln.type, ln.linkname = tarfile.SYMTYPE, "/etc/passwd"
            tf.addfile(ln)
            ln = tarfile.TarInfo("python/bin/lien_ket_len")
            ln.type, ln.linkname = tarfile.SYMTYPE, "../../../etc/passwd"
            tf.addfile(ln)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@unittest.skipIf(os.name == "nt", "dung shell gia lap python")
class Standalone(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(prefix="ndmac-")
        cls.web = os.path.join(cls.d, "web")
        os.makedirs(cls.web)
        make_tar(os.path.join(cls.web, "ok.tar.gz"))
        make_tar(os.path.join(cls.web, "evil.tar.gz"), evil=True)
        make_tar(os.path.join(cls.web, "khong_python.tar.gz"), with_python=False)
        with open(os.path.join(cls.web, "hong.tar.gz"), "wb") as f:
            f.write(b"khong phai tar" * 600000)
        h = lambda *a, **k: Quiet(*a, directory=cls.web, **k)
        cls.srv = socketserver.TCPServer(("127.0.0.1", 0), h)
        cls.base = "http://127.0.0.1:%d/" % cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        import tools
        cls.min_size = tools.download.__defaults__                      # tep thu nho: ha min_size de tai duoc
        cls._dl = tools.download
        tools.download = lambda url, part, progress=None, cancel=None, timeout=(20, 60), min_size=0: cls._dl(url, part, progress, cancel, timeout, min_size=100)

    @classmethod
    def tearDownClass(cls):
        import tools
        tools.download = cls._dl
        cls.srv.shutdown()
        cls.srv.server_close()
        shutil.rmtree(cls.d, ignore_errors=True)

    def venv(self):
        v = os.path.join(self.d, "v%d" % len(os.listdir(self.d)))
        return v

    def test_installs_into_venv_layout(self):
        v, logs = self.venv(), []
        py = E.standalone_python(v, logs.append, urls=[self.base + "ok.tar.gz"])
        self.assertEqual(py, E.venv_python(v))
        self.assertTrue(os.access(py, os.X_OK))
        self.assertEqual(os.readlink(os.path.join(v, "bin", "python3")), "python3.12")
        self.assertTrue(os.path.isfile(os.path.join(v, "lib", "python3.12", "m149.py")))
        self.assertFalse(os.path.exists(os.path.join(v, "README-ngoai-thu-muc")))          # chi giai nen thu muc python/
        self.assertEqual([f for f in os.listdir(v) if f.endswith(".part")], [])
        self.assertTrue(any("Đang tải Python" in x for x in logs), logs)

    def test_unsafe_entries_are_not_extracted(self):
        v = self.venv()
        E.standalone_python(v, lambda s: None, urls=[self.base + "evil.tar.gz"])
        for bad in ("thoat.txt", "thoat2.txt"):
            self.assertFalse(os.path.exists(os.path.join(self.d, bad)), bad)
            self.assertFalse(os.path.exists(os.path.join(os.path.dirname(v), bad)), bad)
        self.assertFalse(os.path.lexists(os.path.join(v, "bin", "lien_ket_xau")))
        self.assertFalse(os.path.lexists(os.path.join(v, "bin", "lien_ket_len")))

    def test_first_url_fails_second_works(self):
        v, logs = self.venv(), []
        py = E.standalone_python(v, logs.append, urls=[self.base + "khong_co.tar.gz", self.base + "ok.tar.gz"])
        self.assertTrue(os.path.isfile(py))
        self.assertEqual(sum("Đang tải Python" in x for x in logs), 2)

    def test_corrupt_archive_gives_vietnamese_error(self):
        with self.assertRaises(E.EngineError) as c:
            E.standalone_python(self.venv(), lambda s: None, urls=[self.base + "hong.tar.gz"])
        self.assertIn("hỏng", str(c.exception))

    def test_archive_without_python_is_rejected(self):
        with self.assertRaises(E.EngineError) as c:
            E.standalone_python(self.venv(), lambda s: None, urls=[self.base + "khong_python.tar.gz"])
        self.assertIn("thiếu", str(c.exception))

    def test_all_urls_fail_shows_mac_message(self):
        with mock.patch.object(sys, "platform", "darwin"):
            with self.assertRaises(E.EngineError) as c:
                E.standalone_python(self.venv(), lambda s: None, urls=[self.base + "khong_co.tar.gz"])
        msg = str(c.exception)
        self.assertIn("brew install python@3.12", msg)
        self.assertNotIn("python.exe", msg)                             # khong con loi huong dan kieu Windows tren Mac

    def test_cancel_stops_cleanly(self):
        with self.assertRaises(E.EngineError) as c:
            E.standalone_python(self.venv(), lambda s: None, cancel=lambda: True, urls=[self.base + "ok.tar.gz"])
        self.assertIn("dừng", str(c.exception))

    def test_embed_python_on_mac_uses_standalone(self):
        v = self.venv()
        with mock.patch.object(sys, "platform", "darwin"):
            py = E.embed_python(v, lambda s: None, urls=[self.base + "ok.tar.gz"])
        self.assertEqual(py, E.venv_python(v))

    def test_bad_checksum_does_not_replace_existing_directory(self):
        v = self.venv()
        os.makedirs(v, exist_ok=True)
        kept = os.path.join(v, "keep")
        with open(kept, "w") as stream:
            stream.write("existing")
        with mock.patch.object(E, "_standalone_assets", return_value=[(self.base + "ok.tar.gz", "0" * 64)]):
            with self.assertRaisesRegex(E.EngineError, "SHA-256"):
                E.standalone_python(v, lambda s: None)
        self.assertTrue(os.path.isfile(kept))
        self.assertFalse(os.path.isfile(E.venv_python(v)))
        self.assertFalse(any(x.startswith(".mac-python-") for x in os.listdir(self.d)))

    def test_windows_message_unchanged(self):
        with mock.patch.object(sys, "platform", "win32"):
            self.assertIn("python.exe", E._no_python_msg())


class Discovery(unittest.TestCase):
    API = {"assets": [
        {"name": "cpython-3.12.13+20260410-aarch64-apple-darwin-install_only.tar.gz", "digest": "sha256:" + "1" * 64},
        {"name": "cpython-3.12.14+20260710-aarch64-apple-darwin-install_only.tar.gz", "digest": "sha256:" + "2" * 64},
        {"name": "cpython-3.12.15+20260810-aarch64-apple-darwin-install_only.tar.gz"},
        {"name": "cpython-3.13.1+20260410-aarch64-apple-darwin-install_only.tar.gz", "digest": "sha256:" + "3" * 64},
        {"name": "cpython-3.12.13+20260410-x86_64-apple-darwin-install_only.tar.gz", "digest": "sha256:" + "4" * 64},
    ]}

    def test_picks_newest_verified_312_for_arch(self):
        self.assertEqual(E._standalone_assets("aarch64-apple-darwin", self.API)[0],
                         (E.PBS_DL % ("20260710", "3.12.14", "20260710", "aarch64-apple-darwin"), "2" * 64))
        self.assertEqual(E._standalone_assets("x86_64-apple-darwin", self.API)[0],
                         (E.PBS_DL % ("20260410", "3.12.13", "20260410", "x86_64-apple-darwin"), "4" * 64))

    def test_falls_back_to_pinned_when_api_unusable(self):
        for bad in ({}, {"assets": []}, {"message": "rate limit"}):
            urls = E.standalone_urls("aarch64-apple-darwin", bad)
            self.assertEqual(len(urls), len(E.PBS_PINNED))
            self.assertTrue(all(u.startswith("https://github.com/astral-sh/python-build-standalone/releases/download/") for u in urls))
            self.assertTrue(all("aarch64-apple-darwin-install_only.tar.gz" in u and "%2B" in u for u in urls))

    def test_api_error_does_not_raise(self):
        import requests
        with mock.patch.object(requests, "get", side_effect=requests.ConnectionError("mang")):
            self.assertEqual(len(E.standalone_urls("x86_64-apple-darwin")), len(E.PBS_PINNED))

    def test_pinned_comes_after_api_result_without_duplicates(self):
        urls = E.standalone_urls("aarch64-apple-darwin", self.API)
        self.assertEqual(len(urls), len(set(urls)))
        self.assertEqual(len(urls), 1 + len(E.PBS_PINNED))

    def test_arch_mapping(self):
        self.assertEqual(E.mac_triple("arm64"), "aarch64-apple-darwin")
        self.assertEqual(E.mac_triple("x86_64"), "x86_64-apple-darwin")


class FindBase(unittest.TestCase):
    def test_mac_skips_apple_stub_and_looks_in_homebrew(self):
        seen = []

        def fake_run(cmd, timeout=40, **kw):
            seen.append(cmd[0])
            import subprocess
            if cmd[0].endswith("python3.12"):
                return subprocess.CompletedProcess(cmd, 0, "3.12\n", "")
            return subprocess.CompletedProcess(cmd, 1, "", "")
        real_isfile = os.path.isfile
        with mock.patch.object(sys, "platform", "darwin"), mock.patch.object(E, "_run", fake_run), \
                mock.patch("os.path.isfile", lambda p: p == "/opt/homebrew/bin/python3.12" or real_isfile(p)), \
                mock.patch("shutil.which", lambda n: "/usr/bin/python3" if n == "python3" else None):
            cmd, ver = E.find_base_python()
        self.assertEqual((cmd, ver), (["/opt/homebrew/bin/python3.12"], "3.12"))
        self.assertNotIn("/usr/bin/python3", seen)                      # khong goi ban gia /usr/bin/python3 (co the bat hop thoai cai Command Line Tools)

    def test_nothing_found_returns_none(self):
        import subprocess
        with mock.patch.object(sys, "platform", "darwin"), mock.patch.object(E, "_run", lambda *a, **k: subprocess.CompletedProcess(a[0], 1, "", "")), \
                mock.patch("shutil.which", lambda n: None):
            self.assertEqual(E.find_base_python(), (None, ""))


if __name__ == "__main__":
    unittest.main()
