# -*- coding: utf-8 -*-
"""Kiem thu phan DOC cau tra loi tu trang chat (subvoice/webchat.py): READ_JS tren trinh duyet that (neu co Chrome + playwright, khong co thi bo qua) va _poll voi trang gia."""
import os, sys, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subvoice import webchat as W
from subvoice import matching as M

ROWS = [(19765 + i, "原文第%d句" % i, "Bản dịch câu %d." % i) for i in range(30)]


def rows_text(echo=True, sep="\n"):
    return sep.join("[%d] %s ||| %s" % (n, o, v) if echo else "[%d] %s" % (n, v) for n, o, v in ROWS)


CFG = {"resp": ["div[data-message-author-role='assistant']"], "generic": ["[data-message-author-role='assistant']", ".markdown", "pre"],
       "stop": ["button[data-testid='stop-button']"], "stop_re": r"^\s*(dừng|stop)", "head": "Hay dich cac dong sau"}


def page(body):
    return "<html><body><div data-message-author-role='user'>Hay dich cac dong sau [1] a</div>%s</body></html>" % body


def find_chrome():
    for p in (os.environ.get("SUBVOICE_TEST_CHROME", ""), "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"):
        if p and os.path.exists(p):
            return p
    return ""


class ReadJs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = cls.br = None
        exe = find_chrome()
        if not exe:
            return
        try:
            from playwright.sync_api import sync_playwright
            cls.pw = sync_playwright().start()
            cls.br = cls.pw.chromium.launch(executable_path=exe, headless=True, args=["--no-sandbox"])
        except Exception:
            cls.pw = cls.br = None

    @classmethod
    def tearDownClass(cls):
        try:
            if cls.br:
                cls.br.close()
            if cls.pw:
                cls.pw.stop()
        except Exception:
            pass

    def read(self, body, cfg=None):
        if self.br is None:
            self.skipTest("khong co Chrome / playwright")
        pg = self.br.new_page()
        try:
            pg.set_content(page(body))
            return pg.evaluate(W.READ_JS, cfg or CFG)
        finally:
            pg.close()

    def parse(self, text):
        chunk = [{"n": n, "text": o, "start": i * 2.0, "end": i * 2.0 + 1.5} for i, (n, o, v) in enumerate(ROWS)]
        return M.read_reply(text, chunk)

    def test_pre_code_not_duplicated(self):
        r = self.read("<div data-message-author-role='assistant'><div class='markdown'><pre><div>Văn bản thuần túy</div><button aria-label='Sao chép'>Sao chép</button><code>%s</code></pre></div></div>" % rows_text())
        self.assertEqual(r["n"], 1)
        self.assertEqual(r["text"].count("[19765]"), 1)          # truoc day <pre> va <code> bi lay hai lan
        self.assertEqual(len(self.parse(r["text"])), len(ROWS))

    def test_no_pre_rows_in_divs(self):
        body = "<div data-message-author-role='assistant'><div class='cm-content'>%s</div></div>" % "".join("<div class='cm-line'>[%d] %s ||| %s</div>" % x for x in ROWS)
        r = self.read(body)
        self.assertEqual(len(self.parse(r["text"])), len(ROWS))

    def test_rows_glued_in_spans(self):
        body = "<div data-message-author-role='assistant'><pre><code>%s</code></pre></div>" % "".join("<span>[%d] %s ||| %s</span>" % x for x in ROWS)
        r = self.read(body)
        self.assertEqual(len(self.parse(r["text"])), len(ROWS))

    def test_code_partial_but_whole_has_all(self):
        part = rows_text().split("\n")[:5]
        body = "<div data-message-author-role='assistant'><p>%s</p><pre><code>%s</code></pre></div>" % (rows_text(sep="<br>"), "\n".join(part))
        r = self.read(body)
        self.assertGreaterEqual(len(self.parse(r["text"])), len(ROWS) - 1)

    def test_plain_reply_without_code(self):
        r = self.read("<div data-message-author-role='assistant'><p>%s</p></div>" % rows_text(sep="<br>"))
        self.assertEqual(len(self.parse(r["text"])), len(ROWS))

    def test_refusal_text_is_returned(self):
        r = self.read("<div data-message-author-role='assistant'><p>Your request may go against my guidelines.</p></div>")
        self.assertIn("guidelines", r["text"])

    def test_stop_button_by_selector_and_by_name(self):
        base = "<div data-message-author-role='assistant'><p>x</p></div>"
        self.assertTrue(self.read(base + "<button data-testid='stop-button'>.</button>")["busy_sel"])
        r = self.read(base + "<button aria-label='Dừng đọc'>.</button>")
        self.assertTrue(r["busy"] and not r["busy_sel"])
        self.assertFalse(self.read(base)["busy"])

    def test_own_prompt_node_ignored(self):
        body = "<div data-message-author-role='assistant'>Hay dich cac dong sau [1] a</div>"
        r = self.read(body)
        self.assertEqual(r["n"], 0)


class FakePage:
    """Trang gia: moi lan doc tra ve phan tu tiep theo cua danh sach (phan tu cuoi lap lai)."""
    def __init__(self, seq):
        self.seq, self.i = list(seq), 0

    def evaluate(self, js, cfg):
        r = self.seq[min(self.i, len(self.seq) - 1)]
        self.i += 1
        if isinstance(r, Exception):
            raise r
        return r


def mk_chat(stop=("button[data-testid='stop-button']",)):
    c = W.WebChat.__new__(W.WebChat)
    c.site = {"name": "Test", "stop": list(stop)}
    c.log = lambda *a, **k: None
    return c


def job(seq, before=0, base=""):
    return dict(g=FakePage(seq), cfg={}, before=before, base=base, last="", stable=0, saw_busy=False, still=0, t0=time.time(),
                seen_text=False, last_note=time.time(), dumped=False, err="", info=None, tab=0, idx=0)


def R(n, text, busy=False, sel=False):
    return {"n": n, "text": text, "busy": busy, "busy_sel": sel}


class Poll(unittest.TestCase):
    def run_poll(self, c, j, polls=40):
        out = []
        for _ in range(polls):
            txt, done = c._poll(j)
            if done:
                return txt, out
            if txt:
                out.append(txt)
        return None, out

    def test_normal_reply(self):
        c, j = mk_chat(), job([R(0, ""), R(1, "a", True, True), R(1, "ab", True, True), R(1, "abc", False)])
        txt, _ = self.run_poll(c, j)
        self.assertEqual(txt, "abc")

    def test_reply_seen_even_if_block_count_does_not_grow(self):
        """Trang chat dai bo bot tin cu: so khoi tra loi khong tang, nhung noi dung khoi cuoi da khac luc truoc khi gui."""
        c, j = mk_chat(), job([R(40, "cau tra loi cu"), R(40, "cau tra loi cu"), R(40, "moi", True, True), R(40, "moi xong")], before=40, base="cau tra loi cu")
        txt, _ = self.run_poll(c, j)
        self.assertEqual(txt, "moi xong")

    def test_old_reply_not_taken_as_new(self):
        c, j = mk_chat(), job([R(40, "cau tra loi cu")], before=40, base="cau tra loi cu")
        txt, partial = self.run_poll(c, j, polls=10)
        self.assertIsNone(txt)
        self.assertEqual(partial, [])

    def test_unrelated_stop_word_button_does_not_hang(self):
        """Nut ten 'Dung ...' khong lien quan (khong phai nut Dung that): xong sau ~12 giay yen, khong cho den het gio."""
        c, j = mk_chat(), job([R(1, "xong roi", busy=True, sel=False)])
        txt, _ = self.run_poll(c, j, polls=40)
        self.assertEqual(txt, "xong roi")

    def test_real_stop_button_keeps_waiting(self):
        c, j = mk_chat(), job([R(1, "dang viet", busy=True, sel=True)])
        txt, _ = self.run_poll(c, j, polls=40)
        self.assertIsNone(txt)

    def test_read_error_is_recorded(self):
        c, j = mk_chat(), job([RuntimeError("Execution context was destroyed\nmore")])
        c._poll(j)
        self.assertIn("Execution context", j["err"])

    def test_wait_note_logs_reason_once_per_interval(self):
        c, j = mk_chat(), job([R(1, "", False)])
        logs, dumps = [], []
        c.log = logs.append
        c._dump = lambda g, tag: dumps.append(tag)
        c._poll(j)
        j["t0"] -= 60
        j["last_note"] -= 60
        c._wait_note(j)
        c._wait_note(j)                                  # lan 2 ngay sau do: khong ghi lai
        self.assertEqual(len([l for l in logs if "chưa nhận được chữ nào" in l]), 1)
        self.assertEqual(len(dumps), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
