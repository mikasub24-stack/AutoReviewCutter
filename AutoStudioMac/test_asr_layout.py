"""Real Tk regression: scan settings scroll, while execution UI stays on screen."""
from types import SimpleNamespace
import unittest


class ExtractLayout(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest("Requires a Tk display: " + str(exc))
        self.addCleanup(self.root.destroy)
        import suite
        self.assertTrue(suite.prepare(), suite._READY["err"])
        from subvoice import ui
        ui.setup_style(self.root)
        self.host = suite.Host(self.root, self.root)
        self.host.cfg = {}

    def assert_inside(self, page, widget):
        self.assertTrue(widget.winfo_ismapped(), str(widget))
        dy = widget.winfo_rooty() - page.winfo_rooty()
        self.assertGreater(widget.winfo_height(), 2, str(widget))
        self.assertGreaterEqual(dy, 0)
        self.assertLessEqual(dy + widget.winfo_height(), page.winfo_height())

    def test_pinned_footer_and_wheel_on_all_extract_pages(self):
        from app import App
        from subvoice.asr_cloud import SERVERS
        for tab in ("asr", "asrbili", "extract"):
            for width, scale in ((950, 1.66), (1400, 1.33)):
                with self.subTest(tab=tab, width=width, scale=scale):
                    self.root.tk.call("tk", "scaling", scale)
                    self.root.geometry(f"{width}x475+0+0")
                    self.host.show(tab)
                    page = self.host.pages[tab]
                    if tab == "asr":
                        page.v_srv.set(dict(SERVERS)["capcut"])
                    self.root.update()
                    sc = page.options_scroll
                    sc.to_top()
                    self.root.update()
                    old = sc.cv.yview()
                    footer_y = page.run_footer.winfo_rooty()
                    self.assertLess(old[1], 1.0)
                    options = next(w for w in sc.body.winfo_children() if w.winfo_class() == "Frame")
                    # Windows runners can cap the requested window width at the desktop width.
                    self.assertEqual(page._wide, options.winfo_width() >= (1250 if tab == "extract" else 950))
                    routing = SimpleNamespace(tab=tab, views={}, sub=self.host)
                    event = SimpleNamespace(widget=sc.body, delta=-120,
                                            x_root=sc.cv.winfo_rootx()+3, y_root=sc.cv.winfo_rooty()+3)
                    App._wheel(routing, event)
                    self.root.update()
                    self.assertGreater(sc.cv.yview()[0], old[0])
                    self.assertEqual(page.run_footer.winfo_rooty(), footer_y)
                    for w in (page.btn_go, page.btn_stop, page.pb, page.lb_status, page.logbox):
                        self.assert_inside(page, w)
                    first = sc.cv.yview()
                    App._wheel(routing, SimpleNamespace(widget=page.logbox, delta=-120))
                    self.assertEqual(sc.cv.yview(), first)
                    if tab == "asr":
                        self.assertEqual(page._server_key(), "capcut")
                    self.host.hide()
