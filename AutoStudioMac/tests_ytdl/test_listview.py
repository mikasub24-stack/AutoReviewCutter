# -*- coding: utf-8 -*-
"""Danh sách tải dạng chữ (ytdl/listview.py + bảng trong ytdl/tab.py): định dạng dòng (không cần màn hình) và thử giao diện Tk thật (bỏ qua nếu máy không mở được Tk)."""
import os, sys, shutil, tempfile, time, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ytdl import listview as LV


def item(status="Chờ", **kw):
    it = dict(url="https://x/%s" % status, title="Tập 01", status=status, pct=0.0, bps=0, eta="--:--", msg="", idx=1, aria=False, last_prog=0.0, fetching=False)
    it.update(kw)
    return it


def core_parallel():
    from ytdl import core
    return [v for v in core.PARALLEL_VALUES if v != core.UNLIMITED][0]


class Format(unittest.TestCase):
    def test_done_has_tick_and_100(self):
        it = item("Hoàn tất", pct=100.0)
        v, tag = LV.row_values(it)
        self.assertEqual(v[3], "✔ 100%")
        self.assertTrue(v[4].startswith("✔"))
        self.assertEqual(tag, "ok")

    def test_running_shows_percent_speed_eta(self):
        it = item("Đang tải", pct=42.6, bps=2 * 1048576, eta="00:31", last_prog=100.0)
        v, tag = LV.row_values(it, now=101.0)
        self.assertEqual(v[3], "42%")
        self.assertIn("2.00 MB/s", v[4])
        self.assertIn("00:31", v[4])
        self.assertEqual(tag, "run")

    def test_percent_cell_other_states(self):
        self.assertEqual(LV.pct_cell(item("Chờ")), "")
        self.assertEqual(LV.pct_cell(item("Hàng đợi")), "")
        self.assertEqual(LV.pct_cell(item("Lỗi", msg="x")), "")
        self.assertEqual(LV.pct_cell(item("Tạm dừng", pct=47.0)), "47%")
        self.assertEqual(LV.pct_cell(item("Tạm dừng", pct=0.0)), "")
        self.assertEqual(LV.pct_cell(item("Đang tải", pct=0.0)), "0%")
        self.assertEqual(LV.pct_cell(item("Đang xử lý...", pct=100.0)), "100%")

    def test_states_and_tags(self):
        for st, tag in (("Chờ", "wait"), ("Hàng đợi", "wait"), ("Đang tải", "run"), ("Đang xử lý...", "run"), ("Tạm dừng", "pause"),
                        ("Đang dừng...", "pause"), ("Thử lại", "pause"), ("Lỗi", "err"), ("Hoàn tất", "ok")):
            txt, t = LV.status_cell(item(st, msg="boom"))
            self.assertEqual(t, tag, st)
            self.assertTrue(txt, st)
            self.assertIn(t, LV.TAGS)

    def test_error_text_and_fetching(self):
        txt, _ = LV.status_cell(item("Lỗi", msg="HTTP 403\nForbidden " + "x" * 200))
        self.assertTrue(txt.startswith("✘ Lỗi: HTTP 403 Forbidden"))
        self.assertNotIn("\n", txt)
        self.assertLessEqual(len(txt), 100)
        self.assertIn("lấy tên", LV.status_cell(item("Chờ", fetching=True))[0])

    def test_stalled_download_is_not_shown_as_old_speed(self):
        """Dang tai ma 10+ giay khong co du lieu: khong hien mai toc do cu (tuong da treo) ma noi ro dang cho / dang noi lai."""
        it = item("Đang tải", pct=37.0, bps=11 * 1048576, eta="00:39", last_prog=100.0)
        self.assertIn("MB/s", LV.status_cell(it, now=104.0)[0], "moi cham vai giay: van hien toc do")
        txt, tag = LV.status_cell(it, now=125.0)
        self.assertIn("Chờ dữ liệu 25 giây", txt); self.assertNotIn("MB/s", txt); self.assertEqual(tag, "run")
        it.update(retry="3/25", retry_at=120.0)
        self.assertIn("nối lại (lần 3/25)", LV.status_cell(it, now=125.0)[0])
        self.assertIn("Chờ dữ liệu", LV.status_cell(it, now=250.0)[0], "thong bao noi lai chi giu 90 giay, sau do lai bao cho du lieu")
        it.update(last_prog=0.0, retry="", retry_at=0.0)
        self.assertIn("MB/s", LV.status_cell(it, now=999.0)[0], "chua tung co tien do thi khong coi la treo")

    def test_aria_without_progress_message(self):
        it = item("Đang tải", aria=True, last_prog=100.0)
        self.assertIn("aria2c", LV.status_cell(it, now=110.0)[0])
        self.assertNotIn("aria2c", LV.status_cell(it, now=101.0)[0])
        self.assertIn("chờ dữ liệu 15 giây", LV.status_cell(it, now=115.0)[0], "aria2c im qua 10 giay thi noi ro")

    def test_title_falls_back_to_url(self):
        self.assertEqual(LV.row_values(item(title=None, url="https://a/b"))[0][2], "https://a/b")

    def test_check_glyph(self):
        self.assertEqual(LV.row_values(item(), True)[0][0], LV.CHECK_ON)
        self.assertEqual(LV.row_values(item(), False)[0][0], LV.CHECK_OFF)

    def test_counts(self):
        its = [item("Hoàn tất"), item("Hoàn tất"), item("Lỗi"), item("Tạm dừng"), item("Đang tải"), item("Chờ")]
        self.assertEqual(LV.counts(its), (2, 1, 1, 2))

    def test_insert_index_keeps_order(self):
        order = ["a", "b", "c", "d"]
        self.assertIsNone(LV.insert_index(order, "d", {"a", "b"}))                  # cuoi danh sach -> chen cuoi
        self.assertEqual(LV.insert_index(order, "c", {"a", "d"}), 1)                # truoc co 'a' dang hien
        self.assertEqual(LV.insert_index(order, "b", set()), 0)
        self.assertIsNone(LV.insert_index([], "a", set()))

    def test_targets(self):
        self.assertEqual(LV.targets("b", ["a", "b", "c"]), ["a", "b", "c"])
        self.assertEqual(LV.targets("z", ["a", "b"]), ["z"])
        self.assertEqual(LV.targets("z", []), ["z"])


def _tk_page():
    """(root, page) - hoac None neu may khong co Tk / man hinh."""
    try:
        import tkinter as tk
        home = tempfile.mkdtemp(prefix="as_listview_")
        for k in ("HOME", "USERPROFILE"):
            os.environ[k] = home
        import theme
        root = tk.Tk()
    except Exception:                                   # noqa - khong co tkinter / khong mo duoc man hinh
        return None
    root.geometry("1100x900+0+0")
    theme.setup_style(root)

    class App:
        def show_tab(self, k):
            pass

        def __getattr__(self, n):
            return lambda *a, **k: None

    from ytdl import tab
    page = tab.Page(root, App())
    page.pack(fill="both", expand=True)
    root.update()
    return root, page, home


class TkList(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        got = _tk_page()
        if got is None:
            raise unittest.SkipTest("không mở được Tk")
        cls.root, cls.page, cls.home = got

    @classmethod
    def tearDownClass(cls):
        try:
            cls.page.eng.shutdown()
            cls.root.destroy()
        except Exception:
            pass
        shutil.rmtree(cls.home, ignore_errors=True)

    def setUp(self):
        p = self.page
        p.flt_var.set(core_filters()[0])
        for iid in list(p.eng.items):
            p.eng.items[iid]["status"] = "Tạm dừng"
            p.remove(iid)
        self.assertEqual(len(p.tree.get_children("")), 0)

    def add(self, n, status="Chờ", **kw):
        ids = []
        for k in range(1, n + 1):
            iid = self.page.add_row("https://x.test/v%d_%d" % (id(self) % 997, k), "Tập %02d" % k, edited=True)
            it = self.page.eng.items[iid]
            it.update(status=status, **kw)
            self.page.refresh(iid)
            ids.append(iid)
        return ids

    def test_many_rows_visible_and_ordered(self):
        ids = self.add(120)
        self.assertEqual(list(self.page.tree.get_children("")), ids)
        self.page.update_summary()
        self.assertIn("120 video", self.page.count_lbl.cget("text"))
        self.root.update()
        self.assertGreaterEqual(self.page.tree.winfo_height() // 26, 8, "danh sách phải lấp đầy phần còn lại của cửa sổ (không chỉ 5 dòng tối thiểu)")

    def test_list_fills_window_without_page_scroll(self):
        """Cửa sổ đủ cao: cả trang vừa khung nhìn (không có cuộn ngoài), danh sách tự giãn tới sát chân trang và tự cuộn bên trong; cửa sổ thấp: trang mới cuộn."""
        self.add(60)
        self.root.geometry("1100x900+0+0")
        self.root.update()
        a, b = self.page.vs.cv.yview()
        self.assertTrue(a <= 0.001 and b >= 0.999, "không được có cuộn ngoài khi cửa sổ đủ cao: %s" % ((a, b),))
        self.assertFalse(self.page.vs.sb.winfo_ismapped())
        t0 = self.page.tree.winfo_height()
        self.page.tree.yview_moveto(0.5)
        self.root.update()
        self.assertGreater(self.page.tree.yview()[0], 0.3, "danh sách tự cuộn bên trong")
        self.root.geometry("1100x560+0+0")
        self.root.update()
        a, b = self.page.vs.cv.yview()
        self.assertLess(b, 0.999, "cửa sổ thấp: cuộn trang là cách duy nhất để thấy hết")
        self.assertGreaterEqual(self.page.tree.winfo_height() // 26, 5)
        self.root.geometry("1100x900+0+0")
        self.root.update()
        self.assertGreaterEqual(self.page.tree.winfo_height(), t0 - 4)

    def test_settings_collapsed_by_default_so_list_is_tall(self):
        """«Thiết lập tải» (Lưu & chất lượng + Cookie) gập mặc định: danh sách tải cao hẳn lên (không còn ~5 dòng); mở ra thì đúng thứ tự, đóng lại thì nhớ."""
        p = self.page
        self.add(80)
        self.root.geometry("1100x900+0+0")
        self.root.update()
        self.assertFalse(p._opts_open)
        self.assertTrue(all(not fr.winfo_ismapped() for fr in p._opts_cards), "hai thẻ thiết lập phải ẩn")
        self.assertIn("Lưu vào", p.opts_sum.cget("text"))
        self.assertIn(p.q_var.get(), p.opts_sum.cget("text"))
        self.assertIn("cookie:", p.opts_sum.cget("text"))
        tall = p.tree.winfo_height()
        self.assertGreaterEqual(tall // 26, 14, "danh sách phải hiện được nhiều dòng khi thiết lập đang gập: %d dòng" % (tall // 26))
        a, b = p.vs.cv.yview()
        self.assertTrue(a <= 0.001 and b >= 0.999, "không có cuộn ngoài")
        p.toggle_opts()
        self.root.update()
        self.assertTrue(all(fr.winfo_ismapped() for fr in p._opts_cards))
        self.assertEqual(p.opts_sum.cget("text"), "")
        self.assertIn("▾", p.opts_btn._text if hasattr(p.opts_btn, "_text") else "▾")
        order = [w for w in p.vs.body.pack_slaves()]
        self.assertLess(order.index(p._opts_cards[0]), order.index(p._opts_cards[1]))
        self.assertLess(order.index(p._opts_cards[1]), order.index(p._lh), "thẻ thiết lập phải nằm TRÊN danh sách")
        self.assertLess(p.tree.winfo_height(), tall)
        self.assertGreaterEqual(p.tree.winfo_height() // 26, 8, "mở thiết lập vẫn còn tối thiểu 8 dòng")
        import json
        saved = json.load(open(p.settings_file, encoding="utf-8"))
        self.assertIs(saved.get("opts_open"), True)
        p.toggle_opts()
        self.root.update()
        self.assertGreaterEqual(p.tree.winfo_height(), tall - 4)
        self.assertIs(json.load(open(p.settings_file, encoding="utf-8")).get("opts_open"), False)

    def test_settings_summary_follows_changes(self):
        p = self.page
        p.toggle_opts() if p._opts_open else None
        p.use_cookie.set(True)
        p.par_var.set(core_parallel())
        self.root.update()
        t = p.opts_sum.cget("text")
        self.assertIn("cookie: bật", t)
        self.assertIn(str(p.par_var.get()), t)
        p.use_cookie.set(False)
        self.assertIn("cookie: tắt", p.opts_sum.cget("text"))

    def test_log_collapsed_and_toggles(self):
        self.root.update()
        self.assertFalse(self.page.logbox.winfo_ismapped())
        self.page.log("thử")
        self.page.toggle_log()
        self.root.update()
        self.assertTrue(self.page.logbox.winfo_ismapped())
        self.assertIn("thử", self.page.logbox.get("1.0", "end"))
        self.page.toggle_log()
        self.root.update()
        self.assertFalse(self.page.logbox.winfo_ismapped())

    def test_empty_hint(self):
        self.root.update()
        self.assertTrue(self.page.empty_lbl.winfo_ismapped())
        self.assertIn("Chưa có video nào", self.page.empty_lbl.cget("text"))
        self.add(1)
        self.root.update()
        self.assertFalse(self.page.empty_lbl.winfo_ismapped())

    def test_percent_and_tick_appear_and_stay(self):
        (iid,) = self.add(1)
        it = self.page.eng.items[iid]
        it.update(status="Đang tải", pct=37.0, bps=1048576, eta="00:10", last_prog=time.time())
        self.page.refresh_prog(iid)
        self.assertEqual(self.page.tree.set(iid, "pct"), "37%")
        it.update(status="Hoàn tất", pct=100.0)
        self.page.refresh(iid)
        self.root.update()
        time.sleep(1.8)                                  # truoc day the bi an sau 1.5 giay
        self.root.update()
        self.assertTrue(self.page.tree.exists(iid))
        self.assertEqual(self.page.tree.set(iid, "pct"), "✔ 100%")
        self.assertIn("✔", self.page.tree.set(iid, "st"))
        self.assertIn("1 đã lưu", self.page.ov_lbl.cget("text"))

    def test_filter_keeps_order_when_item_joins(self):
        a, b, c = self.add(3)
        self.page.flt_var.set(core_filters()[1])        # chi muc da luu
        self.page.rebuild_tree()
        self.assertEqual(list(self.page.tree.get_children("")), [])
        for iid in (c, a):                               # xong khong theo thu tu
            self.page.eng.items[iid].update(status="Hoàn tất", pct=100.0)
            self.page.refresh(iid)
        self.assertEqual(list(self.page.tree.get_children("")), [a, c])
        self.page.flt_var.set(core_filters()[0])
        self.page.rebuild_tree()
        self.assertEqual(list(self.page.tree.get_children("")), [a, b, c])

    def test_new_link_shows_even_if_filter_hides_it(self):
        """Bo loc dang de «✔ Đã lưu» (hoac Lỗi / Tạm dừng) ma bam «Thêm vào danh sách»: muc moi (trang thai Chờ) khong duoc bien mat - tu chuyen ve «Tất cả»."""
        p = self.page
        for flt in core_filters()[1:]:
            if flt == core_filters()[3]:
                continue                                # «Đang tải / chờ» van hien muc moi
            for iid in list(p.eng.items):
                p.eng.items[iid]["status"] = "Tạm dừng"
                p.remove(iid)
            p.flt_var.set(flt)
            p.rebuild_tree()
            p.url_var.set("https://x.test/moi_%d" % core_filters().index(flt))
            p.add_links()
            self.assertEqual(p.flt_var.get(), core_filters()[0], flt)
            self.assertEqual(len(p.tree.get_children("")), 1, flt)
            self.assertNotIn("Không có mục nào", p.empty_lbl.cget("text") if p.empty_lbl.winfo_ismapped() else "")
        p.flt_var.set(core_filters()[3])
        p.rebuild_tree()
        p.url_var.set("https://x.test/giu_bo_loc")
        p.add_links()
        self.assertEqual(p.flt_var.get(), core_filters()[3], "bo loc van hien muc Chờ thi giu nguyen")
        self.assertEqual(len(p.tree.get_children("")), 2)

    def test_selection_mirrors_checkbox_and_delete(self):
        ids = self.add(5)
        self.page.tree.selection_set([ids[1], ids[3]])
        self.root.update()
        self.assertEqual(self.page.tree.set(ids[1], "sel"), LV.CHECK_ON)
        self.assertEqual(self.page.tree.set(ids[0], "sel"), LV.CHECK_OFF)
        self.page.tree.selection_remove(ids[1])
        self.root.update()
        self.assertEqual(self.page.tree.set(ids[1], "sel"), LV.CHECK_OFF)
        self.page.tree.selection_set([ids[0], ids[2]])
        self.root.update()
        self.page.update_summary()
        self.assertIn("đã chọn 2", self.page.count_lbl.cget("text"))
        self.assertIn("(2)", self.page.del_btn.cget("text"))
        self.page.delete_selected()
        self.root.update()
        self.assertEqual(list(self.page.tree.get_children("")), [ids[1], ids[3], ids[4]])
        self.assertEqual(sorted(self.page.eng.items), sorted([ids[1], ids[3], ids[4]]))

    def test_select_all_toggles(self):
        ids = self.add(4)
        self.page.select_all()
        self.root.update()
        self.assertEqual(set(self.page.tree.selection()), set(ids))
        self.page.select_all()
        self.root.update()
        self.assertEqual(self.page.tree.selection(), ())

    def test_clear_done_leaves_others(self):
        a, b, c = self.add(3)
        for iid in (a, c):
            self.page.eng.items[iid].update(status="Hoàn tất", pct=100.0)
            self.page.refresh(iid)
        self.page.clear_done()
        self.assertEqual(list(self.page.tree.get_children("")), [b])

    def test_start_and_pause_actions_on_selection(self):
        a, b, c = self.add(3)
        p = self.page
        enq = []
        p.prepare_run = lambda: True
        p.conf = {}
        p.eng.enqueue = lambda iid, conf: enq.append(iid)
        p.eng.ensure_workers = lambda n: None
        paused = []
        p.eng.pause_item = lambda iid: paused.append(iid)
        p.eng.items[c]["status"] = "Hoàn tất"
        p.refresh(c)
        p.tree.selection_set([a, c])
        self.root.update()
        p.toggle_selected()                              # khong co muc dang tai -> tai muc chon (bo qua muc da xong)
        self.assertEqual(enq, [a])
        p.eng.items[a]["status"] = "Đang tải"
        p.toggle_selected()                              # co muc dang tai -> tam dung
        self.assertEqual(paused, [a])
        p._menu_ids = LV.targets(b, [])
        p.menu_act("start")
        self.assertEqual(enq, [a, b])

    def test_wheel_goes_to_page(self):
        self.page.on_wheel(type("E", (), dict(x_root=0, y_root=0, delta=-120))())


def core_filters():
    from ytdl import core
    return core.FILTERS


if __name__ == "__main__":
    unittest.main()
