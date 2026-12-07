# -*- coding: utf-8 -*-
"""Tab Long tieng: nut «🗑 Xoa thu muc «… (Auto Studio)»» don thu muc tam sau «Tao giong, tu can → Edit» (khong dung toi video goc / SRT / video da xuat)."""
import json, tempfile, unittest
from pathlib import Path
from unittest import mock

try:
    import tkinter  # noqa: F401
except ImportError:
    import fake_tk  # noqa: F401
import app
import workdir as W
from test_workdir import make


class ClearWorkFolders(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp()
        self.me = mock.MagicMock()
        self.me.running = False
        self.me.waiting = False
        self.me.views = {}
        self.me.v_srt.get.return_value = str(Path(self.t) / "a.srt")
        self.me.v_sfolder.get.return_value = ""
        (Path(self.t) / "a.srt").write_text("1")
        (Path(self.t) / "video goc.mp4").write_bytes(b"orig")

    def run_clear(self, answer=True):
        with mock.patch.object(app.messagebox, "askyesno", return_value=answer) as q, mock.patch.object(app.messagebox, "showinfo"), mock.patch.object(app.messagebox, "showwarning") as w:
            app.App.clear_work_folders(self.me)
        return q, w

    def test_deletes_work_folders_but_keeps_exports_originals_and_srt(self):
        a, b, c = make(self.t, "A (Auto Studio)"), make(self.t, "B (Auto Studio)"), make(self.t, "C (Auto Studio)")
        (a / "xuat.mp4").write_bytes(b"x" * 50)                                    # video da xuat luu chung thu muc
        src = c / "goc.mp4"
        src.write_bytes(b"g")                                                       # tep nguon cua ban dung nam trong thu muc
        (c / W.DRAFT).write_text(json.dumps({"clips": [{"path": str(src)}], "layers": []}))
        q, w = self.run_clear()
        self.assertEqual(q.call_count, 1)
        self.assertFalse(b.exists())
        self.assertEqual(sorted(p.name for p in a.iterdir()), ["xuat.mp4"])
        self.assertTrue(src.is_file(), "thu muc co tep nguon khong duoc xoa")
        self.assertTrue(w.called)                                                   # bao ro thu muc nao bi bo qua
        self.assertTrue((Path(self.t) / "video goc.mp4").is_file() and (Path(self.t) / "a.srt").is_file())

    def test_no_when_asked_removes_nothing(self):
        a = make(self.t, "A (Auto Studio)")
        self.run_clear(answer=False)
        self.assertTrue(a.exists() and (a / "clips" / "0001.mp3").exists())

    def test_nothing_to_clear_does_not_ask(self):
        q, _ = self.run_clear()
        self.assertEqual(q.call_count, 0)

    def test_does_not_run_while_a_job_is_running(self):
        a = make(self.t, "A (Auto Studio)")
        self.me.running = True
        q, _ = self.run_clear()
        self.assertEqual(q.call_count, 0)
        self.assertTrue(a.exists())


if __name__ == "__main__":
    unittest.main()
