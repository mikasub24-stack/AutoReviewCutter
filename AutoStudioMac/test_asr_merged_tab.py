# -*- coding: utf-8 -*-
"""Tab «Lấy sub Jianying / CapCut» là MỘT tab có ô chọn máy chủ (như trước 2.5.70); Bilibili là tab riêng.
Chạy trong tiến trình con với Tk giả (không cần màn hình): dựng trang thật, kiểm tra chọn máy chủ, nâng cấp cài đặt cũ (2 tab riêng), cấu hình lưu lại."""
import os, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CHILD = os.environ.get("AUTOSTUDIO_FAKE_TK") == "1"


class Runner(unittest.TestCase):
    @unittest.skipIf(CHILD, "dang chay trong tien trinh con")
    def test_in_child(self):
        r = subprocess.run([sys.executable, "-W", "ignore", "-m", "unittest", "test_asr_merged_tab.Headless"], cwd=HERE,
                           env=dict(os.environ, AUTOSTUDIO_FAKE_TK="1"), capture_output=True, text=True, timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-3000:])


class Wiring(unittest.TestCase):
    @unittest.skipIf(CHILD, "khong can Tk")
    def test_one_tab_for_jianying_and_capcut_and_one_for_bilibili(self):
        rd = lambda *p: open(os.path.join(HERE, *p), encoding="utf8").read()          # doc ma nguon: khong nap giao dien (khong can Tk)
        tabs, suite, lic, app = rd("tabs.py"), rd("suite.py"), rd("licensing.py"), rd("app.py")
        self.assertIn('Tool("asr", "🎧  Lấy sub Jianying / CapCut"', tabs)
        self.assertIn('Tool("asrbili", "🎧  Lấy sub Bilibili"', tabs)
        for src in (tabs, suite, lic, app, rd("subvoice", "store.py")):
            self.assertNotIn("asrcc", src)
        self.assertIn('"asr": ("page_extract", "AsrPage")', suite)
        self.assertIn('"asrbili": ("page_extract", "AsrBilibiliPage")', suite)
        self.assertEqual(app.count('("translate", "asr", "asrbili", "extract")'), 2)
        self.assertNotIn("class AsrCapCutPage", rd("subvoice", "page_extract.py"))


if CHILD:
    import fake_tk  # noqa: F401
    from subvoice import asr_cloud as A, page_extract as PE

    class Shell:
        def __init__(self, cfg):
            self.cfg = cfg

    def page(cls, cfg):
        PE.ExtractPage.draw_region = lambda *a, **k: None
        return cls(None, Shell(cfg))

    JY, CC = dict(A.SERVERS)["jianying"], dict(A.SERVERS)["capcut"]

    class Headless(unittest.TestCase):
        def test_fresh_install_starts_on_jianying_with_a_two_item_selector(self):
            p = page(PE.AsrPage, {})
            self.assertEqual((p.SERVER, p._server_key()), ("jianying", "jianying"))
            self.assertEqual(p.CHOOSE, ("jianying", "capcut"))                  # chi hai may chu, Bilibili la tab rieng
            self.assertEqual(p.v_srv.get(), JY)
            self.assertEqual(p._speed(), 1.0)                                    # mac dinh 1.0 (giu nguyen toc do)

        def test_switching_server_changes_name_language_row_and_privacy_text(self):
            p = page(PE.AsrPage, {})
            self.assertIn("Jianying", p._priv_text())
            self.assertIn("Jianying tự nhận ngôn ngữ", p._priv_text())
            p.v_srv.set(CC)
            p._on_server()
            self.assertEqual((p.SERVER, p.SERVER_NAME, p._server_key()), ("capcut", "CapCut", "capcut"))
            self.assertIn("CapCut dùng ngôn ngữ chọn ở trên", p._priv_text())
            self.assertNotIn("Jianying", p._priv_text())
            p.v_srv.set(JY)
            p._on_server()
            self.assertEqual((p.SERVER, p.SERVER_NAME), ("jianying", "Jianying"))

        def test_saved_choice_and_language_survive_a_restart(self):
            p = page(PE.AsrPage, {})
            p.v_srv.set(CC)
            p._on_server()
            p.v_lang.set(dict(A.LANGS)["vi-VN"])
            p.collect()
            saved = p.shell.cfg["asr"]
            self.assertEqual((saved["server"], saved["language"], saved["merged"]), ("capcut", "vi-VN", True))
            q = page(PE.AsrPage, {"asr": saved})
            self.assertEqual((q.SERVER, q._lang_key()), ("capcut", "vi-VN"))

        def test_old_cfg_with_only_the_capcut_tab_opens_on_capcut(self):
            cc = dict(language="vi-VN", speed=0.8, slow_export=True, speed_pitch=True, asr_ok=True, clean=False)
            p = page(PE.AsrPage, {"asrcc": cc})
            self.assertEqual(p.SERVER, "capcut")
            self.assertEqual(p._lang_key(), "vi-VN")
            self.assertEqual(p._speed(), 0.8)
            self.assertTrue(p._asr_ok)                                           # da dong y gui am thanh o tab CapCut cu -> khong hoi lai
            self.assertFalse(p.v_clean.get())

        def test_old_cfg_with_both_tabs_keeps_jianying_settings_and_takes_capcut_language(self):
            jy = dict(server="jianying", language="zh-CN", speed=1.25, clean=True)
            cc = dict(language="en-US", speed=0.5, asr_ok=True)
            p = page(PE.AsrPage, {"asr": jy, "asrcc": cc})
            self.assertEqual(p.SERVER, "jianying")                               # mo tab Jianying (tab dau) nhu cu
            self.assertEqual(p._speed(), 1.25)                                   # toc do cua tab Jianying khong bi tab CapCut cu de len
            self.assertEqual(p._lang_key(), "en-US")                             # ngon ngu (chi CapCut dung) lay tu tab CapCut cu
            self.assertTrue(p._asr_ok)

        def test_already_merged_cfg_is_not_migrated_again(self):
            mine = dict(server="jianying", language="vi-VN", speed=2.0, merged=True)
            p = page(PE.AsrPage, {"asr": mine, "asrcc": dict(language="en-US", speed=0.5, asr_ok=True)})
            self.assertEqual((p._lang_key(), p._speed(), p._asr_ok), ("vi-VN", 2.0, False))

        def test_bilibili_tab_stays_fixed_and_keeps_the_speed_options(self):
            p = page(PE.AsrBilibiliPage, {"asr": dict(speed=0.9, slow_export=True, slow_fps="orig", speed_pitch=True, asr_ok=True)})
            self.assertEqual((p.SERVER, p._server_key(), p.CHOOSE), ("bilibili", "bilibili", ()))
            self.assertEqual(p._speed(), 0.9)
            self.assertTrue(p.v_slowexp.get())
            self.assertFalse(p._asr_ok)                                          # Bilibili la cong ty khac: phai hoi dong y rieng
            self.assertFalse(p.v_deep.get())
            self.assertIn("Bilibili", p._priv_text())

        def test_bilibili_cookie_option_uses_the_download_tab_cookie_file(self):
            import tempfile
            d = tempfile.mkdtemp(prefix="bili-pg-")
            cf = os.path.join(d, "cookies.txt")
            PE.ExtractPage._cookie_path = staticmethod(lambda: cf)
            try:
                p = page(PE.AsrBilibiliPage, {})
                self.assertFalse(p.v_cookie.get())                                           # mac dinh TAT (2.5.96): cookie la tuy chon, hay gap loi het luot 1500809
                self.assertEqual(p._cookie_opts(), {})
                p.v_cookie.set(True)
                p._cookie_hint()
                self.assertIn("Chưa có cookie Bilibili", p._cookie_status()[0])
                self.assertEqual(p._cookie_opts(), {"bili_cookies": []})                    # bat ma chua co cookie -> danh sach rong (engine ghi nhat ky «khong dang nhap»)
                with open(cf, "w", encoding="utf-8") as f:
                    f.write("# Netscape HTTP Cookie File\n.bilibili.com\tTRUE\t/\tTRUE\t4102444800\tSESSDATA\tabc\n.youtube.com\tTRUE\t/\tTRUE\t4102444800\tSID\tyt\n")
                p.on_show()                                                                  # quay lai tab sau khi quet cookie o tab Tai
                self.assertIn("Có cookie đăng nhập Bilibili (1 cookie)", p._cookie_status()[0])
                self.assertEqual(p._cookie_opts(), {"bili_cookies": [("SESSDATA", "abc")]})
                p.v_cookie.set(False)
                p._cookie_hint()
                self.assertEqual(p._cookie_opts(), {})
                self.assertIn("Đang tắt", p._cookie_status()[0])
                p.collect()
                self.assertFalse(p.shell.cfg["asrbili"]["bili_cookie_on"])
                q = page(PE.AsrBilibiliPage, {"asrbili": p.shell.cfg["asrbili"]})
                self.assertFalse(q.v_cookie.get())                                           # nho lua chon sau khi mo lai
                p.v_cookie.set(True)
                p.collect()
                self.assertTrue(page(PE.AsrBilibiliPage, {"asrbili": p.shell.cfg["asrbili"]}).v_cookie.get())
            finally:
                del PE.ExtractPage._cookie_path
                import shutil
                shutil.rmtree(d, ignore_errors=True)

        def test_old_cookie_setting_from_2_5_95_does_not_turn_the_cookie_on(self):
            p = page(PE.AsrBilibiliPage, {"asrbili": {"bili_cookie": True}})                 # ban 2.5.95 luu khoa cu (mac dinh bat) -> khoa moi, mac dinh tat
            self.assertFalse(p.v_cookie.get())

        def test_bilibili_workers_selector_default_clamp_and_saved(self):
            p = page(PE.AsrBilibiliPage, {})
            self.assertEqual(p._bili_workers(), 2)
            for txt, want in (("1", 1), ("3", A.BC_MAX_WORKERS), ("9", A.BC_MAX_WORKERS), ("0", 1), ("-4", 1), ("abc", 2), ("", 2)):
                p.v_bw.set(txt)
                self.assertEqual(p._bili_workers(), want, txt)
            p.v_bw.set("1")
            p.collect()
            self.assertEqual(p.shell.cfg["asrbili"]["bili_workers"], 1)
            self.assertEqual(page(PE.AsrBilibiliPage, {"asrbili": p.shell.cfg["asrbili"]})._bili_workers(), 1)
            self.assertEqual(page(PE.AsrBilibiliPage, {"asrbili": {"bili_workers": 99}})._bili_workers(), A.BC_MAX_WORKERS)
            self.assertEqual(page(PE.AsrBilibiliPage, {"asrbili": {"bili_workers": "x"}})._bili_workers(), 2)             # cai dat hong khong lam sap trang
            self.assertEqual(page(PE.AsrBilibiliPage, {"asrbili": {"bili_workers": None}})._bili_workers(), 2)

        def test_chunk_results_cache_folder_is_under_the_data_dir(self):
            d = PE.ExtractPage._cache_dir()
            self.assertEqual(os.path.basename(d), "asr_cache")
            self.assertEqual(os.path.dirname(d), PE.store.DATA)

        def test_ocr_check_option_is_on_by_default_on_voice_tabs_and_is_remembered(self):
            for cls in (PE.AsrBilibiliPage, PE.AsrPage if hasattr(PE, "AsrPage") else PE.AsrBilibiliPage):
                v = page(cls, {})
                self.assertTrue(v.v_ocr.get(), "video nao cung co sub cung: mac dinh bat")
                v.v_ocr.set(False)
                v.collect()
                self.assertFalse(v.shell.cfg[v.CFG]["ocr_check"])
                self.assertFalse(page(cls, {v.CFG: v.shell.cfg[v.CFG]}).v_ocr.get())            # nho lua chon

        def test_fill_missing_option_is_only_for_the_ocr_tab_and_off_by_default(self):
            o = page(PE.ExtractPage, {})
            self.assertFalse(o.v_fill.get())
            self.assertEqual(o._fill_opts(), {})
            o.v_fill.set(True)
            self.assertEqual(o._fill_opts(), {"fill_srt": True, "fill_win": True, "slow_export": False, "gender": False})   # che do bu: tat xuat video doi toc do / the Nam-Nu
            o.collect()
            self.assertTrue(o.shell.cfg[o.CFG]["fill"])
            self.assertTrue(page(PE.ExtractPage, {o.CFG: o.shell.cfg[o.CFG]}).v_fill.get())               # nho lua chon
            v = page(PE.AsrBilibiliPage, {})
            v.v_fill.set(True)
            self.assertEqual(v._fill_opts(), {})                                                         # tab giong noi khong bao gio vao che do bu

        def test_cookie_option_only_on_the_bilibili_tab(self):
            for cls in (PE.AsrPage,):
                p = page(cls, {})
                self.assertIsNone(p.lb_cookie)
                self.assertEqual(p._cookie_opts(), {})
                p._cookie_hint()                                                            # khong loi du khong co dong trang thai


if __name__ == "__main__":
    unittest.main()
