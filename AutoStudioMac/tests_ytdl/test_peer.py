# -*- coding: utf-8 -*-
"""ytdl.peer + bridge.next_job: nhận trình duyệt theo tiến trình (Cốc Cốc / Brave khai UA giống Chrome)."""
import os, sys, threading, time, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ytdl import bridge, peer

NETSTAT = """
Active Connections

  Proto  Local Address          Foreign Address        State           PID
  TCP    127.0.0.1:50111        127.0.0.1:47653        ESTABLISHED     4242
  TCP    127.0.0.1:50999        127.0.0.1:443          ESTABLISHED     777
  TCP    [::1]:135              [::]:0                 LISTENING       888
"""


class Parse(unittest.TestCase):
    def test_exe(self):
        for n, c in (("browser.exe", "coccoc"), ("chrome.exe", "chrome"), ("msedge.exe", "edge"), ("brave.exe", "brave"), ("chrome", "chrome"),
                     (r"C:\Program Files\CocCoc\Browser\Application\browser.exe", "coccoc"), ("notepad.exe", ""), ("", "")):
            self.assertEqual(peer.exe_to_code(n), c, n)

    def test_netstat(self):
        self.assertEqual(peer.parse_netstat(NETSTAT, 50111, 47653), 4242)
        self.assertEqual(peer.parse_netstat(NETSTAT, 50999, 47653), 0)
        self.assertEqual(peer.parse_netstat("", 1, 2), 0)

    def test_tasklist(self):
        self.assertEqual(peer.parse_tasklist('"browser.exe","4242","Console","1","300,000 K"\r\n'), "browser.exe")
        self.assertEqual(peer.parse_tasklist("INFO: No tasks are running which match the specified criteria."), "")

    def test_peer_browser_cache(self):
        n = []
        old = peer.process_name
        peer.process_name = lambda c, s: (n.append(1), "browser.exe")[1]
        try:
            peer._CACHE.clear()
            self.assertEqual(peer.peer_browser(61000, 47653), "coccoc")
            self.assertEqual(peer.peer_browser(61000, 47653), "coccoc")
            self.assertEqual(len(n), 1)
        finally:
            peer.process_name = old


class Match(unittest.TestCase):
    def setUp(self):
        self.b = bridge.Bridge(port=0)

    def poll(self, ua, real, wait=1.0):
        return self.b.next_job(wait, ua, resolve=(lambda: real))

    def test_coccoc_job_reaches_extension_that_claims_chrome(self):
        j = self.b.submit("https://www.douyin.com/user/x", {"browser": "coccoc"}, "list")
        self.assertIsNone(self.poll("chrome", "chrome", 0.2))               # extension in real Chrome: not for it
        self.assertIs(self.poll("chrome", "coccoc"), j)                      # extension in Coc Coc (UA says chrome): gets it
        self.assertEqual(j.state, "running")
        self.assertIn("coccoc", self.b.seen_by)

    def test_unknown_process_chrome_compat_for_coccoc_and_brave(self):
        j = self.b.submit("https://www.douyin.com/user/x", {"browser": "coccoc"}, "list")
        self.assertIs(self.poll("chrome", ""), j)                            # khong tra cuu duoc -> 'chrome' duoc chap nhan
        self.b.job = None
        j = self.b.submit("https://www.douyin.com/user/x", {"browser": "edge"}, "list")
        self.assertIsNone(self.poll("chrome", "", 0.2))                      # edge thi khong

    def test_chrome_job_not_taken_by_coccoc(self):
        self.b.submit("https://www.douyin.com/user/x", {"browser": "chrome"}, "list")
        self.assertIsNone(self.poll("chrome", "coccoc", 0.2))

    def test_old_extension_and_no_filter(self):
        j = self.b.submit("https://www.douyin.com/user/x", {}, "list")
        self.assertIs(self.b.next_job(0.2, ""), j)
        self.b.job = None
        j = self.b.submit("https://www.douyin.com/user/x", {"browser": "coccoc"}, "list")
        self.assertIs(self.b.next_job(0.2, "", resolve=None), j)

    def test_job_submitted_while_waiting(self):
        res = []
        t = threading.Thread(target=lambda: res.append(self.b.next_job(5, "chrome", resolve=lambda: "coccoc")))
        t.start()
        time.sleep(0.5)
        j = self.b.submit("https://www.douyin.com/user/x", {"browser": "coccoc"}, "list")
        t.join(8)
        self.assertEqual(res, [j])

    def test_hint_mentions_other_browser(self):
        j = self.b.submit("https://www.douyin.com/user/x", {"browser": "coccoc"}, "list")
        self.b.seen_by["chrome"] = time.time()
        j.created -= 10
        self.assertIn("Chrome", self.b.hint(j))

    def test_retarget_to_browser_that_has_extension(self):
        j = self.b.submit("https://www.douyin.com/user/x", {"browser": "coccoc"}, "list")
        self.assertEqual(self.b.retarget(j), "")                                  # moi tao: chua doi
        j.created -= 10
        self.assertEqual(self.b.retarget(j), "")                                  # chua thay tien ich nao
        self.b.seen_by["chrome"] = time.time()
        self.assertEqual(self.b.retarget(j), "chrome")                            # Chrome co tien ich -> chuyen
        self.assertEqual(j.browser, "chrome")
        self.assertIs(self.poll("chrome", "chrome"), j)                           # tien ich trong Chrome nhan duoc

    def test_no_retarget_when_selected_browser_alive(self):
        j = self.b.submit("https://www.douyin.com/user/x", {"browser": "coccoc"}, "list")
        j.created -= 10
        self.b.seen_by["coccoc"] = time.time()
        self.b.seen_by["chrome"] = time.time()
        self.assertEqual(self.b.retarget(j), "")
        self.assertEqual(j.browser, "coccoc")

    def test_no_retarget_for_stale_other(self):
        j = self.b.submit("https://www.douyin.com/user/x", {"browser": "coccoc"}, "list")
        j.created -= 10
        self.b.seen_by["chrome"] = time.time() - 300
        self.assertEqual(self.b.retarget(j), "")


if __name__ == "__main__":
    unittest.main()
