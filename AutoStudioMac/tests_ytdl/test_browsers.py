# -*- coding: utf-8 -*-
"""ytdl.browsers.is_running: không mở thêm trình duyệt đang chạy sẵn."""
import os, sys, types, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ytdl import browsers


class IsRunning(unittest.TestCase):
    def test_not_installed(self):
        with mock.patch.object(browsers, "find", return_value=""):
            self.assertFalse(browsers.is_running("coccoc"))

    def test_windows_tasklist(self):
        exe = r"C:\Program Files\CocCoc\Browser\Application\browser.exe"
        with mock.patch.object(browsers, "find", return_value=exe), mock.patch.object(browsers.sys, "platform", "win32"):
            run = mock.Mock(return_value=types.SimpleNamespace(stdout='"browser.exe","1234","Console","1","200,000 K"\r\n', returncode=0))
            with mock.patch.object(browsers.subprocess, "run", run):
                self.assertTrue(browsers.is_running("coccoc"))
            run = mock.Mock(return_value=types.SimpleNamespace(stdout="INFO: No tasks are running which match the specified criteria.\r\n", returncode=0))
            with mock.patch.object(browsers.subprocess, "run", run):
                self.assertFalse(browsers.is_running("coccoc"))

    def test_error_means_not_running(self):
        with mock.patch.object(browsers, "find", return_value="/x/chrome"), mock.patch.object(browsers.subprocess, "run", side_effect=OSError("x")):
            self.assertFalse(browsers.is_running("chrome"))


if __name__ == "__main__":
    unittest.main()
