"""2.6.39 (kieu CapCut): mat na, nhom / tim / yeu thich, kho giong, ghi am (doc danh sach micro), kieu chu rieng trong ASS, mau van ban."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
import numpy as np
import edit_catalog as C, edit_mask as M, edit_record as REC, edit_render as R, edit_adjust as A, edit_vfx as V

FF = shutil.which("ffmpeg")


class Mask(unittest.TestCase):
    def test_shapes_and_feather(self):
        for t, _ in M.SHAPES:
            im = np.asarray(M.image(320, 180, M.new(t)))
            self.assertEqual(im.shape, (180, 320))
            self.assertGreater(im.max(), 200, t)
        c = np.asarray(M.image(320, 180, M.new("circle")))
        self.assertEqual(c[90, 160], 255); self.assertEqual(c[5, 5], 0)
        inv = np.asarray(M.image(320, 180, dict(M.new("circle"), inv=True)))
        self.assertEqual(inv[90, 160], 0)
        soft = np.asarray(M.image(320, 180, dict(M.new("rect"), fe=60)))
        self.assertTrue(0 < soft[90, 75] < 255)

    @unittest.skipUnless(FF, "can ffmpeg")
    def test_clip_and_layer_masks_render_like_preview(self):
        d = Path(tempfile.mkdtemp(prefix="mask-")); R.SIZES["320 × 180"] = (320, 180)
        try:
            Image.new("RGB", (320, 180), (250, 40, 40)).save(d / "a.png"); Image.new("RGB", (160, 90), (20, 220, 20)).save(d / "g.png")
            m = M.new("rect"); m.update(w=.5, h=1., x=-.25)
            c = dict(path=str(d / "a.png"), **{"in": 0., "out": 2.}, max=3600., audio=False, mask=M.new("circle"))
            lay = dict(kind="image", path=str(d / "g.png"), start=0, end=2, x=.5, y=.5, w=.5, h=.5, mask=m)
            R.render(FF, dict(clips=[c], audio=[], layers=[lay], size="320 × 180", fps=25, source_gain=0), d / "o.mp4", auto=False)
            subprocess.run([FF, "-y", "-loglevel", "error", "-ss", "1", "-i", str(d / "o.mp4"), "-frames:v", "1", str(d / "f.png")], check=True)
            f = np.asarray(Image.open(d / "f.png").convert("RGB")).astype(int)
            self.assertLess(f[8, 8].sum(), 60)                       # ngoai mat na tron cua clip: den
            self.assertGreater(f[90, 110][1], 150)                   # nua trai lop anh: con xanh
            self.assertGreater(f[90, 200][0], 150)                   # nua phai lop anh bi mat na: thay clip do phia sau
        finally:
            R.SIZES.pop("320 × 180", None); shutil.rmtree(d, ignore_errors=True)


class Catalog(unittest.TestCase):
    def test_groups_cover_every_name(self):
        for k, ns in (("flt", A.FILTER_NAMES), ("vfx", V.NAMES), ("tr", V.TRANS_NAMES)):
            cov = {n for _, l in C.GROUPS[k] for n in l}
            self.assertFalse([n for n in ns if n != "Không" and n not in cov], k)
            self.assertTrue(all(n in ns for n in cov), k)

    def test_search_folds_accents_and_favorites_persist(self):
        self.assertEqual(C.names("flt", A.FILTER_NAMES, query="hoang hon"), ["Không", "Hoàng hôn", "Hoàng hôn tím"])
        d = Path(tempfile.mkdtemp()); f = d / "fav.json"
        try:
            self.assertTrue(C.toggle_fav("vfx", "Rung", f)); self.assertTrue(C.toggle_fav("vfx", "Mưa", f))
            self.assertEqual(C.names("vfx", V.NAMES, C.FAV, favs=C.load_favs(f)["vfx"]), ["Không", "Rung", "Mưa"])
            self.assertFalse(C.toggle_fav("vfx", "Rung", f))
            C.save_presets([dict(name="Của tôi", look="Viền đen", txs=dict(glow="#ff0000"))], f)
            self.assertEqual(C.load_presets(f)[0]["txs"]["glow"], "#ff0000")
            self.assertEqual(json.loads(f.read_text(encoding="utf-8"))["vfx"], ["Mưa"])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_voice_grid_groups(self):
        vs = ["Giọng tab", "★ Tâm", "CapCut · A (vi-VN) · a", "CapCut · B (en-US) · b", "Microsoft · Hoài My · vi-VN-HoaiMyNeural", "CapCut · C (zh-CN) · c"]
        self.assertEqual(C.voices(vs, "Tiếng Việt"), ["CapCut · A (vi-VN) · a", "Microsoft · Hoài My · vi-VN-HoaiMyNeural"])
        self.assertEqual(C.voices(vs, "★ Clone"), ["★ Tâm"])
        self.assertEqual(C.voices(vs, "Microsoft"), ["Microsoft · Hoài My · vi-VN-HoaiMyNeural"])
        self.assertEqual(C.voices(vs, query="hoai my"), ["Microsoft · Hoài My · vi-VN-HoaiMyNeural"])
        self.assertEqual(C.voices(vs, keep_first=("Giọng tab",))[0], "Giọng tab")

    def test_templates_are_valid(self):
        for t in C.TEXT_TEMPLATES:
            self.assertIn(t["look"], R.LOOKS)
            for k, pool in (("anim_in", R.TEXT_ENTER), ("anim_loop", R.TEXT_LOOP)):
                if k in t:
                    self.assertIn(t[k], pool)


class Record(unittest.TestCase):
    def test_parse_dshow_new_and_old_and_avfoundation(self):
        new = '[dshow @ 0] "Integrated Camera" (video)\n[dshow @ 0]   Alternative name "@device_pnp_x"\n[dshow @ 0] "Microphone (Realtek(R) Audio)" (audio)\n[dshow @ 0]   Alternative name "@device_cm_y"\n'
        self.assertEqual(REC.parse_devices(new, "dshow"), ["Microphone (Realtek(R) Audio)"])
        old = '[dshow @ 0] DirectShow video devices\n[dshow @ 0]  "Cam"\n[dshow @ 0] DirectShow audio devices\n[dshow @ 0]  "Mic USB"\n'
        self.assertEqual(REC.parse_devices(old, "dshow"), ["Mic USB"])
        mac = "[AVFoundation indev @ 0] AVFoundation video devices:\n[AVFoundation indev @ 0] [0] FaceTime HD Camera\n[AVFoundation indev @ 0] AVFoundation audio devices:\n[AVFoundation indev @ 0] [0] MacBook Pro Microphone\n"
        self.assertEqual(REC.parse_devices(mac, "avfoundation"), ["0: MacBook Pro Microphone"])
        self.assertEqual(REC.input_args("Mic USB", "dshow")[-1], "audio=Mic USB")
        self.assertEqual(REC.input_args("0: MacBook Pro Microphone", "avfoundation")[-1], ":0")


class TextStyle(unittest.TestCase):
    def test_overrides_reach_ass(self):
        o = dict(kind="text", text="Xin chào", start=0, end=2, x=.5, y=.5, size=.06, font="Be Vietnam Pro", look="Chữ thường",
                 txs=dict(fill="#ff0000", glow="#00ffff", glw=10, rot=20, shadow=True, shc="#112233", shd=6, bub="speech", bg="#ffffff"))
        ass = R.make_ass([o], 1920, 1080)
        self.assertIn(r"\1c&H0000FF&", ass)
        self.assertIn(r"\frz-20.00", ass)
        self.assertIn(r"\4c&H332211&", ass)
        self.assertIn(r"\blur", ass)
        self.assertIn(r"\p1", ass)                                    # khung thoai ve bang duong vector, co duoi
        self.assertEqual(R.palette_of(o)[:3], ("#ff0000", None, "#ffffff"))
        self.assertTrue(R.custom_bg(o))
        self.assertEqual(R.txt_text([o, dict(o, text="Hai", start=3, end=4)]), "Xin chào\nHai\n")


if __name__ == "__main__":
    unittest.main()
