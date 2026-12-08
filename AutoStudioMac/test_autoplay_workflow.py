import tempfile
import threading
import unittest
from pathlib import Path

from autoplay.workflow import STAGES, Workflow


class TestWorkflow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "goc.mp4"
        self.source.write_bytes(b"original")
        self.cancel = threading.Event()
        self.calls = []

    def adapter(self, name):
        def go(job, previous, cancel):
            self.calls.append((name, Path(previous).name))
            target = job.folder / name
            target.write_text(name, encoding="utf8")
            return target
        return go

    def adapters(self):
        return {stage:self.adapter(stage) for stage in STAGES}

    def test_order_and_independent_original_and_review(self):
        job = Workflow.create(self.root, self.source, {"fill":True, "review":True})
        self.assertEqual(job.run(self.adapters(), self.cancel)[0], "review")
        self.assertEqual([i[0] for i in self.calls], list(STAGES[:-1]))
        self.assertEqual(self.source.read_bytes(), b"original")
        job = Workflow.load(job.folder)
        job.approve()
        self.assertEqual(job.run(self.adapters(), self.cancel)[0], "done")
        self.assertEqual(self.calls[-1], ("render", "edit"))
        self.assertEqual(len(self.calls), len(STAGES))

    def test_fail_resume_does_not_repeat_extract_or_translate(self):
        job = Workflow.create(self.root, self.source, {})
        adapters = self.adapters()
        def fail(*_):
            raise RuntimeError("dịch vụ giọng lỗi")
        adapters["dub"] = fail
        with self.assertRaisesRegex(RuntimeError, "giọng lỗi"):
            job.run(adapters, self.cancel)
        self.assertEqual(set(Workflow.load(job.folder).state["steps"]), {"extract","translate"})
        self.assertEqual(Workflow.load(job.folder).run(self.adapters(),self.cancel)[0], "done")
        self.assertEqual([i[0] for i in self.calls], ["extract","translate","dub","edit","render"])

    def test_modified_source_stops_before_any_provider_is_called(self):
        job = Workflow.create(self.root, self.source, {})
        self.source.write_bytes(b"modified source")
        with self.assertRaisesRegex(ValueError, "Video gốc đã đổi"):
            job.run(self.adapters(), self.cancel)
        self.assertEqual(self.calls, [])

    def test_cancellation_never_commits_partial_stage(self):
        job = Workflow.create(self.root,self.source,{})
        adapters = self.adapters()
        def stop(job, previous, cancel):
            path = self.adapter("extract")(job,previous,cancel)
            cancel.set()
            return path
        adapters["extract"] = stop
        self.assertEqual(job.run(adapters,self.cancel)[0],"stopped")
        self.assertEqual(Workflow.load(job.folder).state["steps"], {})


if __name__ == "__main__":
    unittest.main()


class TestPresets(unittest.TestCase):
    def test_keeps_logo_when_original_path_is_removed(self):
        from PIL import Image
        from autoplay.presets import Presets, remember_logo
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"logo.png"
            Image.new("RGBA",(20,12),(120,0,230,140)).save(p)
            out = remember_logo(tmp,p)
            p.unlink()
            with Image.open(out) as im:
                self.assertEqual(im.getpixel((0,0)),(120,0,230,140))
            data = Presets(tmp)
            data.save("Kênh A", {"layout":{"logo":{"path":out,"x":.86,"y":.14}}})
            data.save("Kênh B", {"layout":{"logo":{"path":out,"x":.12,"y":.14}}})
            p2 = Presets(tmp)
            self.assertEqual(p2.data["last"],"Kênh B")
            self.assertEqual(p2.get("Kênh A")["layout"]["logo"]["x"],.86)
