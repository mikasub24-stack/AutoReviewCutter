# -*- coding: utf-8 -*-
"""Tiep tuc viec dang do: o Model dang hien phai thang model cu luu trong job.
Loi cu: job luu translation_profile.model = '4 Hydrogen'; Gemini doi menu (Tu dong, Heli, Neon, Carbon); nguoi dung chon lai o Model
nhung Tiep tuc van dung model cu -> 'Khong chon duoc model 4 Hydrogen'. Chay ham THAT choices.follow_model_box va Page.begin (lay bang ast)."""
import ast
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from autoplay import choices

SOURCE = Path(__file__).with_name("autoplay").joinpath("tab.py")
OLD = {"mode": "web", "site": "gemini", "access": "guest", "prompt": "p", "model": "4 Hydrogen"}


class Follow(unittest.TestCase):
    def test_box_wins_for_same_translator(self):
        out = choices.follow_model_box(OLD, "web", "gemini", "Mặc định (giữ nguyên)")
        self.assertEqual(out["model"], "Mặc định (giữ nguyên)")
        self.assertEqual(OLD["model"], "4 Hydrogen", "ban goc khong bi sua")
        self.assertEqual({k: v for k, v in out.items() if k != "model"}, {k: v for k, v in OLD.items() if k != "model"})

    def test_untouched_cases_return_same_object(self):
        self.assertIs(choices.follow_model_box(OLD, "web", "gemini", "4 Hydrogen"), OLD)
        self.assertIs(choices.follow_model_box(OLD, "web", "gemini", "  4 Hydrogen "), OLD)
        self.assertIs(choices.follow_model_box(OLD, "web", "gemini", ""), OLD)
        self.assertIs(choices.follow_model_box(OLD, "web", "chatgpt", "GPT-5"), OLD, "doi sang trang khac: giu profile cua job")
        self.assertIs(choices.follow_model_box(OLD, "api", "openai", "x"), OLD)
        empty = {}
        self.assertIs(choices.follow_model_box(empty, "web", "gemini", "x"), empty, "SRT da dich: khong co profile")

    def test_api_mode_matches_api_kind(self):
        prof = {"mode": "api", "api_kind": "openai", "model": "old"}
        self.assertEqual(choices.follow_model_box(prof, "api", "openai", "new")["model"], "new")
        self.assertIs(choices.follow_model_box(prof, "api", "gemini", "new"), prof)


class BeginUsesIt(unittest.TestCase):
    def test_begin_saves_the_live_model_into_the_job(self):
        src = SOURCE.read_text(encoding="utf-8")
        tree = ast.parse(src)
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Page")
        begin = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "begin")
        seg = ast.get_source_segment(src, begin).split("\n")
        i = next(k for k, l in enumerate(seg) if "follow_model_box" in l)
        j = next(k for k, l in enumerate(seg) if "apply_translation_profile" in l)
        self.assertLess(i, j, "doi model truoc khi dung profile")
        self.assertIn("self.job.save()", "\n".join(seg[i:j]), "ghi lai vao job de lan Tiep tuc sau khong quay lai model cu")
        self.assertIn("p[\"translation_profile\"]=live", "\n".join(seg[i:j]))


if __name__ == "__main__":
    unittest.main()
