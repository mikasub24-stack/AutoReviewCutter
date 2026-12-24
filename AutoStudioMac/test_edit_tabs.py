# -*- coding: utf-8 -*-
"""Nhieu dong thoi gian: luu / mo tep (ban cu van mo duoc), keo tha, dong, dong nhanh tab chua ghim."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edit_tabs as E


def proj(n=0):
    return {"clips": [{"path": "v%d.mp4" % i} for i in range(n)], "audio": [], "layers": [], "size": "1920 × 1080", "fps": 30, "source_gain": .25}


class Tabs(unittest.TestCase):
    def test_old_file_is_one_tab_and_single_tab_writes_old_format(self):
        p, tabs, i = E.unpack_doc(dict(proj(2), version=1))
        self.assertEqual(len(tabs), 1)
        self.assertEqual(i, 0)
        self.assertNotIn("version", p)
        d = E.pack_doc(p, tabs, 0)
        self.assertNotIn("timelines", d)
        self.assertEqual(d["version"], 1)

    def test_round_trip_keeps_names_pins_and_hidden_projects(self):
        tabs = [E.new_tab("A"), E.new_tab("B", proj(3), pinned=True), E.new_tab("C", proj(1))]
        d = E.pack_doc(proj(2), tabs, 0)
        self.assertEqual(len(d["clips"]), 2)
        p, back, i = E.unpack_doc(d)
        self.assertEqual(i, 0)
        self.assertEqual([t["name"] for t in back], ["A", "B", "C"])
        self.assertTrue(back[1]["pinned"])
        self.assertEqual(len(back[1]["p"]["clips"]), 3)
        self.assertIsNone(back[0]["p"])
        self.assertEqual(len(p["clips"]), 2)
        seen = []
        E.check_rows(d, lambda q: seen.append(q["version"]))
        self.assertEqual(seen, [1, 1])

    def test_unique_names(self):
        tabs = [E.new_tab("Dòng thời gian 1"), E.new_tab("Dòng thời gian 2")]
        self.assertEqual(E.unique_name(tabs), "Dòng thời gian 3")

    def test_move_keeps_active_tab(self):
        tabs = [E.new_tab(n) for n in "ABCD"]
        out, act = E.move(tabs, 0, 3, 1)
        self.assertEqual([t["name"] for t in out], ["B", "C", "D", "A"])
        self.assertEqual(out[act]["name"], "B")

    def test_close_rules(self):
        tabs = [E.new_tab("A"), E.new_tab("B", pinned=True), E.new_tab("C")]
        self.assertIsNone(E.close_one(tabs, 1, 0))                       # ghim: khong dong
        out, act = E.close_one(tabs, 0, 2)
        self.assertEqual([t["name"] for t in out], ["B", "C"])
        self.assertEqual(out[act]["name"], "C")
        self.assertIsNone(E.close_one([E.new_tab("X")], 0, 0))            # tab cuoi cung

    def test_close_unpinned_keeps_active_and_pinned(self):
        tabs = [E.new_tab("A"), E.new_tab("B", pinned=True), E.new_tab("C"), E.new_tab("D")]
        out, act, n = E.close_unpinned(tabs, 2)
        self.assertEqual([t["name"] for t in out], ["B", "C"])
        self.assertEqual(out[act]["name"], "C")
        self.assertEqual(n, 2)

    def test_drop_index(self):
        xs = [(0, 100), (100, 200), (200, 300)]
        self.assertEqual(E.drop_index(xs, 10), 0)
        self.assertEqual(E.drop_index(xs, 160), 2)
        self.assertEqual(E.drop_index(xs, 999), 2)


if __name__ == "__main__":
    unittest.main()


class Projects(unittest.TestCase):
    """Tab du an: ＋ Dự án mới (mo ngay canh), ✕ xoa (tep chuyen sang edit_backups)."""

    def test_add_write_read_remove(self):
        import tempfile, json
        from pathlib import Path
        import edit_projects as P
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "edit_projects"
            pr = P.Projects(root)
            a = pr.ensure()
            self.assertEqual(pr.name_of(a), "Dự án 1")
            pr.write(a, dict(proj(2), version=1))
            b = pr.add(after=a)
            self.assertEqual(pr.cur, b)
            self.assertEqual(pr.name_of(b), "Dự án 2")
            pr2 = P.Projects(root)                                        # mo lai app: danh sach + du an dang mo con nguyen
            self.assertEqual([x["id"] for x in pr2.items], [a, b])
            self.assertEqual(pr2.cur, b)
            self.assertEqual(len(pr2.read(a)["clips"]), 2)
            nxt = pr2.remove(a, backups=Path(d) / "bk")
            self.assertEqual(nxt, b)
            self.assertEqual(len(list((Path(d) / "bk").glob("*.autoedit.json"))), 1)
            self.assertIsNone(pr2.read(a))
            self.assertIsNone(pr2.remove(b, backups=Path(d) / "bk"))
