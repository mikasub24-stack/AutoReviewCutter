# -*- coding: utf-8 -*-
"""Phim tat tuy chinh (kieu CapCut PC): doi su kien -> to hop, tra cuu, gan lai / trung phim, dat lai, luu tep."""
import json, os, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_keys as K


class Combo(unittest.TestCase):
    def test_letters_ctrl_shift_caps(self):
        self.assertEqual(K.combo_of("s", "s", 0), "S")
        self.assertEqual(K.combo_of("S", "S", 2), "S")                     # Caps Lock khong tinh
        self.assertEqual(K.combo_of("z", "\x1a", 4), "Ctrl+Z")
        self.assertEqual(K.combo_of("Z", "\x1a", 4 | 1), "Ctrl+Shift+Z")
        self.assertEqual(K.combo_of("k", "k", 4 | 0x20000, windows=True), "Ctrl+Alt+K")
        self.assertEqual(K.combo_of("k", "k", 4 | 0x8, windows=False), "Ctrl+Alt+K")

    def test_symbols_ignore_shift_and_named_keys(self):
        self.assertEqual(K.combo_of("asciitilde", "~", 1), "~")
        self.assertEqual(K.combo_of("plus", "+", 1), "+")
        self.assertEqual(K.combo_of("equal", "=", 4), "Ctrl+=")
        self.assertEqual(K.combo_of("space", " ", 0), "Space")
        self.assertEqual(K.combo_of("Left", "", 1), "Shift+Left")
        self.assertEqual(K.combo_of("Delete", "", 0), "Delete")
        self.assertEqual(K.combo_of("F5", "", 0), "F5")
        self.assertIsNone(K.combo_of("Shift_L", "", 1))

    def test_ime_fallbacks(self):
        self.assertEqual(K.combo_of("Unidentified", "z", 0), "Z")           # bo go doi keysym, con ky tu
        self.assertEqual(K.combo_of("??", "", 0, keycode=0x5A), "Z")         # chi con ma phim ao Windows
        self.assertIsNone(K.combo_of("??", "", 0, keycode=0x5A, windows=False))

    def test_norm(self):
        self.assertEqual(K.norm("shift+ctrl+z"), "Ctrl+Shift+Z")
        self.assertEqual(K.norm("Ctrl++"), "Ctrl++")
        self.assertEqual(K.norm("+"), "+")
        self.assertEqual(K.norm("space"), "Space")
        self.assertEqual(K.norm("Shift+~"), "~")
        self.assertIsNone(K.norm("Hyper+Q"))
        self.assertIsNone(K.norm(""))


class Map(unittest.TestCase):
    def test_defaults_match_the_old_hard_coded_keys(self):
        km = K.KeyMap()
        for combo, act in (("S", "split"), ("Q", "cut_head"), ("W", "cut_tail"), ("F", "flip"), ("Delete", "delete"), ("BackSpace", "delete"),
                           ("Ctrl+Z", "undo"), ("Ctrl+Y", "redo"), ("Ctrl+Shift+Z", "redo"), ("Ctrl+C", "copy"), ("Ctrl+Shift+C", "copy_attrs"),
                           ("Space", "play"), ("Z", "zoom_in"), ("X", "zoom_out"), ("N", "snap_auto"), ("P", "snap_main"), ("`", "link"),
                           ("C", "to_start"), ("Left", "step_left"), ("Shift+Left", "step_left_1"), ("Ctrl+B", "split"), ("Ctrl+E", "export")):
            self.assertEqual(km.lookup(combo), act, combo)
        self.assertEqual(km.lookup("Shift+S"), "split")                    # chu hoa bang Shift van la Tach nhu truoc
        self.assertFalse(km.customized)
        self.assertEqual(km.conflicts(), {})

    def test_reassign_moves_the_key_and_reset(self):
        km = K.KeyMap()
        taken = km.set("add_text", ["S"])
        self.assertEqual(taken, ["split"])
        self.assertEqual(km.lookup("S"), "add_text")
        self.assertEqual(km.combos("split"), ("Ctrl+B",))
        self.assertTrue(km.customized)
        km.reset("split")
        self.assertEqual(km.combos("split"), ("S", "Ctrl+B"))
        km.reset()
        self.assertFalse(km.customized)
        self.assertEqual(km.lookup("S"), "split")

    def test_clear_and_text(self):
        km = K.KeyMap()
        km.set("flip", [])
        self.assertIsNone(km.lookup("F"))
        self.assertEqual(km.text("flip"), "")
        self.assertEqual(km.text("redo"), "Ctrl+Y / Ctrl+Shift+Z")
        self.assertEqual(km.text("play"), "Phím cách")

    def test_save_and_load_keep_other_prefs(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "edit_prefs.json"
            f.write_text(json.dumps({"jump_frames": 5}), encoding="utf-8")
            km = K.KeyMap()
            km.set("export", ["Ctrl+Shift+E"])
            self.assertTrue(K.save(km, f))
            data = json.loads(f.read_text(encoding="utf-8"))
            self.assertEqual(data["jump_frames"], 5)
            km2 = K.load(f)
            self.assertEqual(km2.lookup("Ctrl+Shift+E"), "export")
            self.assertIsNone(km2.lookup("Ctrl+E"))
            f.write_text("{hong", encoding="utf-8")
            self.assertFalse(K.load(f).customized)

    def test_help_text_follows_the_map(self):
        km = K.KeyMap()
        self.assertIn("S / Ctrl+B   Cắt đôi", K.help_text(km))
        km.set("split", ["B"])
        self.assertIn("B   Cắt đôi", K.help_text(km, 10))
        self.assertIn("Lùi 10 khung", K.help_text(km, 10))


if __name__ == "__main__":
    unittest.main()
