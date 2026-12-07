"""Test actual picker callbacks without requiring a system display."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest


class StickerPicker(unittest.TestCase):
    def setUp(self):
        tree = ast.parse(Path(__file__).with_name("edit_sticker_ui.py").read_text(encoding="utf8"))
        cls = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="StickerPanel")
        self.events=[]
        self.ns={"messagebox":SimpleNamespace(showerror=lambda *a,**kw:self.events.append("error"))}
        functions=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in ("add","combo_subscribe")]
        exec(compile(ast.Module(body=functions,type_ignores=[]),"edit_sticker_ui.py","exec"),self.ns)
        self.layers=[]
        self.picker=SimpleNamespace(page=SimpleNamespace(p={"layers":self.layers}), mult=lambda:1.,
                                   anim=lambda s:{},dur=lambda:3.,destroy=lambda:self.events.append("close"))

    def test_pick_closes_after_inserting(self):
        self.picker.page.add_sticker=lambda *a:self.layers.append({"kind":"image"})
        self.ns["add"](self.picker,"like")
        self.assertEqual(self.events,["close"])

    def test_blocked_and_failed_stay_open(self):
        self.picker.page.add_sticker=lambda *a:None
        self.ns["add"](self.picker,"like")
        self.assertEqual(self.events,[])
        def fail(*a):raise OSError("bad asset")
        self.picker.page.add_sticker=fail
        self.ns["add"](self.picker,"like")
        self.assertEqual(self.events,["error"])

    def test_combo_closes_only_when_all_three_added(self):
        self.picker.page.add_subscribe_combo=lambda *a:self.layers.extend([{}]*2)
        self.ns["combo_subscribe"](self.picker)
        self.assertEqual(self.events,[])
        self.picker.page.add_subscribe_combo=lambda *a:self.layers.extend([{}]*3)
        self.ns["combo_subscribe"](self.picker)
        self.assertEqual(self.events,["close"])
