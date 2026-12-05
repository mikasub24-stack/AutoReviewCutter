import os, tempfile, unittest
from pathlib import Path
import workdir as W


def make(root, name="Phim (Auto Studio)", marked=True):
    f = Path(root) / name
    (f / "clips").mkdir(parents=True)
    for n in ("0001.mp3", "0002.mp3"):
        (f / "clips" / n).write_bytes(b"x" * 1000)
    (f / W.PICTURE).write_bytes(b"p" * 5000)
    (f / W.DRAFT).write_text("{}")
    (f / "placements.json").write_text("[]")
    if marked:
        W.mark(f)
    return f


class WorkDir(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp()

    def test_find_from_draft_or_folder(self):
        f = make(self.t)
        self.assertEqual(W.find(f / W.DRAFT), f.resolve())
        self.assertEqual(W.find(f), f.resolve())
        self.assertIsNone(W.find(Path(self.t) / "khac.autoedit.json"))
        self.assertIsNone(W.find(None))

    def test_old_folder_without_mark_needs_draft_and_name(self):
        f = make(self.t, marked=False)
        self.assertTrue(W.is_work_folder(f))
        g = make(self.t, "Tai lieu cua toi", marked=False)
        self.assertFalse(W.is_work_folder(g))                  # co ban dung nhung ten khong phai cua app
        h = Path(self.t) / "Rong (Auto Studio)"
        h.mkdir()
        self.assertFalse(W.is_work_folder(h))                  # khong co ban dung, khong co danh dau

    def test_never_deletes_home_or_unmarked_folder(self):
        with self.assertRaises(ValueError):
            W.delete(self.t)
        with self.assertRaises(ValueError):
            W.delete(Path.home())
        self.assertTrue(Path(self.t).exists())

    def test_delete_removes_everything_and_reports(self):
        f = make(self.t)
        before = W.size_of(f)
        n, freed, kept = W.delete(f)
        self.assertFalse(f.exists())
        self.assertEqual(kept, 0)
        self.assertGreaterEqual(n, 5)
        self.assertGreaterEqual(freed, 7000)
        self.assertGreaterEqual(before, freed)

    def test_keep_exported_file_inside_folder(self):
        f = make(self.t)
        out = f / "video.mp4"
        out.write_bytes(b"v" * 10)
        n, freed, kept = W.delete(f, keep=[out])
        self.assertTrue(out.exists())
        self.assertEqual(kept, 1)
        self.assertFalse((f / "clips").exists())
        self.assertFalse((f / W.PICTURE).exists())

    def test_keep_given_with_different_spelling_still_kept(self):
        f = make(self.t)
        out = f / "video.mp4"
        out.write_bytes(b"v")
        odd = os.path.join(str(f), "clips", "..", "video.mp4")      # cung tep, cach viet khac
        W.delete(f, keep=[odd])
        self.assertTrue(out.exists())

    def test_sibling_files_untouched(self):
        f = make(self.t)
        srt = Path(self.t) / "phim.srt"
        srt.write_text("1")
        vid = Path(self.t) / "goc.mp4"
        vid.write_bytes(b"g")
        W.delete(f)
        self.assertTrue(srt.exists() and vid.exists())

    def test_originals_inside_are_reported(self):
        f = make(self.t)
        own = f / "goc.mp4"
        own.write_bytes(b"g")
        proj = dict(clips=[dict(path=str(f / W.PICTURE)), dict(path=str(own))], layers=[dict(kind="image", path=str(Path(self.t) / "logo.png"))])
        self.assertEqual(W.originals_inside(f, proj), [str(own)])
        self.assertEqual(W.originals_inside(f, dict(clips=[dict(path=str(f / W.PICTURE))], layers=[])), [])

    def test_write_draft_marks_folder_and_ui_is_wired(self):
        import json, local_align
        f = Path(self.t) / "Moi (Auto Studio)"
        f.mkdir()
        info = dict(size=(1080, 1920), dur=10., audio=True, fps=30.)
        d = local_align.write_draft(str(f), "v.mp4", info, "a.wav", 9., [], 1., 1.)
        self.assertTrue((f / W.MARK).is_file())
        self.assertEqual(W.find(d), f.resolve())
        tab = (Path(__file__).parent / "edit_tab.py").read_text(encoding="utf8")
        for needle in ("def delete_open_work", "def delete_other_work", "workdir.find(self.src_path)", "keep=[target]", "🗑 Bản dựng tạm"):
            self.assertIn(needle, tab)

    def test_fmt_size(self):
        self.assertEqual(W.fmt_size(1 << 30), "1.0 GB")
        self.assertEqual(W.fmt_size(5 << 20), "5 MB")


if __name__ == "__main__":
    unittest.main()
