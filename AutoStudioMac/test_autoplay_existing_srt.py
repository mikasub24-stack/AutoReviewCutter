import os
import tempfile
import threading
import unittest
from pathlib import Path

from autoplay.workflow import STAGES, Workflow


class TestExistingSubtitles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.video = self.root / "gốc.mp4"
        self.video.write_bytes(b"video")
        self.srt = self.root / "phụ đề.srt"
        self.cancel = threading.Event()
        self.calls = []
        self.lines = "1\n00:00:00,100 --> 00:00:01,000\nXin chào.\n"
        self.srt.write_text(self.lines, encoding="utf-8")

    def adapter(self, stage):
        def run(job, previous, cancel):
            self.calls.append(stage)
            out = job.folder / stage
            out.write_bytes(Path(previous).read_bytes())
            return out
        return run

    def adapters(self):
        return {s: self.adapter(s) for s in STAGES}

    def test_translated_enters_at_dub_and_snapshot_survives_resume(self):
        job = Workflow.create(self.root/"jobs", self.video, {"fill":True, "video_rate":.9},
                              subtitle=self.srt, translated=True)
        self.assertEqual(self.srt.read_text(encoding="utf-8"), self.lines)
        self.srt.unlink()
        job = Workflow.load(job.folder)
        self.assertEqual(job.state["preset"]["video_rate"], .9)
        self.assertEqual(job.run(self.adapters(),self.cancel)[0],"done")
        self.assertEqual(self.calls, ["dub", "edit", "render"])
        self.assertEqual((job.folder/"render").read_text(encoding="utf-8"),self.lines)

    def test_original_srt_skips_extract_and_fill_but_translates(self):
        self.srt.write_text(self.lines.replace("Xin chào.", "你好"), encoding="utf-8")
        job = Workflow.create(self.root/"jobs", self.video, {"fill":True, "video_rate":1.0},
                              subtitle=self.srt)
        self.assertEqual(job.run(self.adapters(),self.cancel)[0],"done")
        self.assertEqual(self.calls, ["translate", "dub", "edit", "render"])
        self.assertIn("你好", self.srt.read_text(encoding="utf-8"))

    def test_reject_empty_and_untranslated_input(self):
        self.srt.write_text(self.lines.replace("Xin chào.", "你好"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "còn chữ Trung"):
            Workflow.create(self.root/"jobs",self.video,{},subtitle=self.srt,translated=True)
        self.assertFalse(list((self.root/"jobs").iterdir()))
        self.srt.write_text("Not an SRT", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "SRT trống"):
            Workflow.create(self.root/"jobs",self.video,{},subtitle=self.srt)

    def test_same_size_restore_preserves_checkpoints_and_speed(self):
        job = Workflow.create(self.root/"jobs",self.video,{"video_rate":.9, "review":True})
        self.assertEqual(job.run(self.adapters(),self.cancel)[0],"review")
        steps = dict(job.state["steps"])
        stamp = job.state["source"]
        t = self.video.stat()
        os.utime(self.video, ns=(t.st_atime_ns, t.st_mtime_ns+3_000_000_000))
        with self.assertRaisesRegex(ValueError, "Video gốc đã đổi"):
            job.run(self.adapters(),self.cancel)
        checked = job.restored_candidate()
        self.assertNotEqual(checked,stamp)
        self.assertEqual(checked[:2],stamp[:2])
        job.accept_restored_source(checked)
        job = Workflow.load(job.folder)
        self.assertEqual(job.state["steps"],steps)
        self.assertEqual(job.state["preset"]["video_rate"],.9)
        job.approve()
        self.calls.clear()
        self.assertEqual(job.run(self.adapters(),self.cancel)[0],"done")
        self.assertEqual(self.calls,["render"])

    def test_reject_size_change_and_race(self):
        job = Workflow.create(self.root/"jobs",self.video,{})
        t = self.video.stat()
        os.utime(self.video, ns=(t.st_atime_ns,t.st_mtime_ns+2_000_000_000))
        checked = job.restored_candidate()
        os.utime(self.video, ns=(t.st_atime_ns,t.st_mtime_ns+3_000_000_000))
        with self.assertRaisesRegex(ValueError,"trong lúc kiểm tra"):
            job.accept_restored_source(checked)
        self.video.write_bytes(b"wrong size")
        with self.assertRaisesRegex(ValueError,"dung lượng"):
            job.restored_candidate()
