# -*- coding: utf-8 -*-
"""Mo lai preset da luu: logo, kieu chu, nen chu, vien chu phai giu DUNG nhu luc luu.
Loi cu: load_preset gan cac o giao dien, o nao cung goi paint(); paint() ghi de self.layout bang gia tri CU cua cac o (kieu chu mac dinh «Chu thuong» = nen trang chu den,
co logo mac dinh 23%...) truoc khi preset kip nap xong, roi load_preset doc lai gia tri da bi ghi de.
Chay ham THAT Page.load_preset va Page.paint (lay tu autoplay/tab.py bang ast), khong mo Tk."""
import ast
import copy
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageFont

import edit_render as core
from autoplay import choices

SOURCE = Path(os.environ.get("AUTOSTUDIO_TAB_SRC") or Path(__file__).with_name("autoplay").joinpath("tab.py"))


class Var:
    """Giong tkinter.Variable: set() goi cac ham «write» ngay."""

    def __init__(self, value=None):
        self.v, self.cbs = value, []

    def get(self):
        return self.v

    def set(self, v):
        self.v = v
        for cb in list(self.cbs):
            cb()

    def trace_add(self, mode, cb):
        self.cbs.append(cb)


class Canvas:
    def winfo_width(self):
        return 960

    def winfo_height(self):
        return 540

    def __getattr__(self, name):
        if name.startswith("create_") or name in ("delete",):
            return lambda *a, **k: None
        raise AttributeError(name)


def real_methods():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Page")
    wanted = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in ("load_preset", "paint")]
    for n in wanted:
        n.decorator_list = []
    class FakeCore:
        def __getattr__(self, name):
            return getattr(core, name)
        _wrap_face = staticmethod(lambda *a, **k: ImageFont.load_default())
    from PIL import ImageDraw, ImageFilter
    env = {"copy": copy, "core": FakeCore(), "choices": choices, "Image": Image, "ImageDraw": ImageDraw, "ImageFilter": ImageFilter,
           "ImageTk": SimpleNamespace(PhotoImage=lambda *a, **k: object()), "theme": SimpleNamespace(PANEL2="#222222", TEXT="#fff", MUTED="#999", FONTB=None, FONTS=None, GUIDE="#0f0"),
           "METHODS": {"Bilibili": "bilibili", "OCR": "ocr"}, "SAMPLE": "Phụ đề tiếng Việt", "os": os}
    exec(compile(ast.Module(body=wanted, type_ignores=[]), str(SOURCE), "exec"), env)
    return env


SAVED_LOGO = {"path": "x.png", "x": 0.9278, "y": 0.1245, "w": 0.1374}


def saved_preset():
    return {
        "voice": "v", "voices": None, "voice_label": "V", "voice_rate": 1.2, "voice_gain": 3.0, "source_gain": .3, "trim": False, "pitch": True, "filter": "",
        "edit_voice_fx": "", "min_speed": .1, "late": 0., "caption_style": {},
        "translation_profile": {"prompt": "p"}, "method": "bilibili", "bili_workers": 1, "video_rate": 0.9, "output": "C:/out", "fill": True, "review": False, "auto_cleanup": False,
        "layout": {
            "caption": {"x": .5, "y": .9416, "size": .048, "look": "Viền đen", "bg_round": 40, "font": "Bangers", "font_file": "@Bangers", "bg_width": None, "bg_pad": 0.02,
                        "fixed_width": .06, "outline_1080": 3},
            "masks": [{"x": .5, "y": .94, "w": .68, "h": .09, "strength": 35}],
            "logo": dict(SAVED_LOGO), "mask_on": True},
        "export": {}, "ocr_opts": {}, "extract_opts": {}}


def make_page(env, tmp):
    page = SimpleNamespace()
    page.canvas, page.preview, page.ocr_mode, page.guides, page.boxes = Canvas(), None, False, (False, False), []
    # gia tri HIEN TAI cua giao dien truoc khi nap preset (mac dinh / cua preset khac)
    page.caption, page.rounding, page.font_name = Var("Chữ thường"), Var(55), Var("Be Vietnam Pro")
    page.fixed, page.mask_on, page.logo_w = Var(False), Var(False), Var(23)
    page.backdrop_pad, page.backdrop_w, page.caption_px, page.stroke = Var(0), Var(55), Var(52), Var(0)
    page.method, page.bili_workers, page.output, page.speed = Var(""), Var("2"), Var(""), Var("1")
    page.fill, page.review, page.auto_cleanup, page.selected = Var(True), Var(False), Var(False), Var("")
    page.name, page.ocr_note = Var("Kênh"), Var("")
    page.layout = {"caption": {"x": .5, "y": .86, "size": .048}, "masks": [], "logo": None}
    page.store = SimpleNamespace(get=lambda n: copy.deepcopy(preset_holder["p"]), use=lambda n: None)
    page.apply_voice_settings = lambda s: None
    page.refresh_translators = lambda p=None: None
    page.refresh_prompts = lambda n=None: None
    page.apply_export_options = lambda e: None
    page.translation = lambda: ({},)
    page.sync_layers = lambda: None
    page.paint = lambda *a: env["paint"](page)
    page.draw_look_tiles = lambda: None
    for v in (page.fixed, page.mask_on, page.font_name):
        v.trace_add("write", lambda *_: page.paint())

    def look_changed(*_):
        page.stroke.set(core.default_outline(page.caption.get()))
        page.draw_look_tiles()
        page.paint()
    page.caption.trace_add("write", look_changed)
    Path(tmp, "x.png").write_bytes(b"")
    Image.new("RGBA", (200, 100), "white").save(os.path.join(tmp, "x.png"))
    return page


preset_holder = {}


class PresetReload(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.t = tempfile.TemporaryDirectory()
        self.env = real_methods()
        preset_holder["p"] = saved_preset()
        preset_holder["p"]["layout"]["logo"]["path"] = os.path.join(self.t.name, "x.png")
        self.page = make_page(self.env, self.t.name)

    def tearDown(self):
        self.t.cleanup()

    def load(self):
        self.env["load_preset"](self.page)
        return self.page.layout

    def test_caption_look_and_outline_survive(self):
        lay = self.load()
        self.assertEqual(lay["caption"]["look"], "Viền đen")                # khong thanh «Chu thuong» (nen trang chu den)
        self.assertEqual(self.page.caption.get(), "Viền đen")
        self.assertEqual(lay["caption"]["outline_1080"], 3)
        self.assertEqual(self.page.stroke.get(), 3)

    def test_logo_size_and_position_survive(self):
        lay = self.load()
        self.assertAlmostEqual(lay["logo"]["w"], SAVED_LOGO["w"], places=4)
        self.assertAlmostEqual(self.page.logo_w.get(), SAVED_LOGO["w"] * 100, places=3)
        self.assertEqual((lay["logo"]["x"], lay["logo"]["y"]), (SAVED_LOGO["x"], SAVED_LOGO["y"]))

    def test_other_caption_fields_survive(self):
        cap = self.load()["caption"]
        self.assertEqual((cap["font"], cap["bg_round"], cap["bg_width"]), ("Bangers", 40, None))
        self.assertAlmostEqual(cap["bg_pad"], .02, places=4)
        self.assertEqual((cap["x"], cap["y"], cap["size"]), (.5, .9416, .048))
        self.assertEqual(self.page.rounding.get(), 40)

    def test_masks_and_toggle_survive(self):
        lay = self.load()
        self.assertTrue(lay["mask_on"])
        self.assertTrue(self.page.mask_on.get())
        self.assertEqual(lay["masks"][0]["strength"], 35)

    def test_save_after_load_gives_the_same_layout(self):
        before = copy.deepcopy(preset_holder["p"]["layout"])
        lay = self.load()
        for k in ("look", "font", "bg_round", "bg_width", "outline_1080", "x", "y", "size"):
            self.assertEqual(lay["caption"][k], before["caption"][k], k)
        self.assertAlmostEqual(lay["logo"]["w"], before["logo"]["w"], places=4)

    def test_loading_flag_is_released_even_when_a_field_is_bad(self):
        del preset_holder["p"]["output"]
        with self.assertRaises(KeyError):
            self.load()
        self.assertFalse(getattr(self.page, "_loading", False))


if __name__ == "__main__":
    unittest.main()
