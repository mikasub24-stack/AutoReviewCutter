import json
import tempfile
from pathlib import Path
from threading import Event
import unittest
from unittest.mock import patch

from autoplay.stages import Stages
from autoplay.workflow import Workflow
from subvoice import asr_cloud, hardfill, hardsub, srtio

class TargetedFill(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.src=root/"goc.mp4"
        self.src.write_bytes(b"unchanged")
        self.job=Workflow.create(root/"jobs",self.src,{"method":"jianying","fill":True,"video_rate":.85})
        self.srt=self.job.folder/"goc.srt"
        self.srt.write_text("1\n00:00:10.000 --> 00:00:12.000\nXin chào\n",encoding="utf-8")
        self.saved=self.job.folder/"ocr-suspect-gaps.json"
        self.stages=Stages("ffmpeg",{},"",lambda _:None)
        self.cancel=Event()

    def test_extract_check_and_save_exact_gaps_for_resume(self):
        with patch.object(asr_cloud,"transcribe_video",return_value=dict(
            entries=1,srt=str(self.srt),speech=True,gaps_left=[[14.32,16.05]])) as run:
            self.stages.extract(self.job,str(self.src),self.cancel)
            self.assertTrue(run.call_args.args[1]["gap_check"])
        self.assertEqual(json.loads(self.saved.read_text(encoding="utf-8")),
                         {"checked":True,"gaps":[[14.32,16.05]]})
        with patch.object(hardsub,"speech_segments",side_effect=AssertionError("unnecessary audio recheck")), \
             patch.object(hardfill,"fill_missing",return_value={"srt":"goc (đã bù).srt"}) as fill:
            self.assertEqual(self.stages.fill(Workflow.load(self.job.folder),self.srt,self.cancel),"goc (đã bù).srt")
            self.assertEqual(fill.call_args.args[2]["suspect_gaps"],[[14.32,16.05]])
            self.assertEqual(fill.call_args.args[2]["subtitle_rate"],.85)

    def test_ocr_review_is_advisory_and_keeps_the_written_input_for_translation(self):
        self.saved.write_text(json.dumps({"checked":True,"gaps":[[14,16]]}),encoding="utf-8")
        before=self.srt.read_bytes()
        merged=self.job.folder/"goc (đã bù).srt"
        merged.write_bytes(before)
        with patch.object(hardfill,"fill_missing",return_value=dict(
                srt=str(merged), filled=0, review=1,
                review_items=[{"kind":"chữ khác","start":10,"end":10.1}])):
            self.assertEqual(self.stages.fill(self.job,self.srt,self.cancel),str(merged))
        self.assertEqual(merged.read_bytes(),before)
        self.assertEqual(self.srt.read_bytes(),before)

    def test_real_ocr_failure_is_not_silently_ignored(self):
        self.saved.write_text(json.dumps({"checked":True,"gaps":[[14,16]]}),encoding="utf-8")
        with patch.object(hardfill,"fill_missing",side_effect=RuntimeError("OCR failed")):
            with self.assertRaisesRegex(RuntimeError,"OCR failed"):
                self.stages.fill(self.job,self.srt,self.cancel)

    def test_bilibili_reuses_provider_without_switching_or_storing_credentials(self):
        self.job.state["preset"]["method"]="bilibili"
        with patch.object(asr_cloud,"transcribe_video",return_value=dict(
            entries=1,srt=str(self.srt),speech=True,gaps_left=[])) as run:
            self.assertEqual(self.stages.extract(self.job,str(self.src),self.cancel),str(self.srt))
        opts=run.call_args.args[1]
        self.assertEqual(opts["server"],"bilibili")
        self.assertFalse(opts["fallback"])
        self.assertNotIn("bili_cookies",opts)
        self.assertTrue(opts["cache_dir"].endswith("asr_cache"))

    def test_old_jobs_check_only_audio_then_skip_ocr_if_no_gap(self):
        with patch.object(hardsub,"speech_segments",return_value=[(8.5,10.2)]) as speech, \
             patch.object(hardfill,"fill_missing",side_effect=AssertionError("OCR must not run")):
            self.assertEqual(self.stages.fill(self.job,self.srt,self.cancel),self.srt)
            speech.assert_called_once()
        self.assertEqual(json.loads(self.saved.read_text(encoding="utf-8")),{"checked":True,"gaps":[]})

    def test_strict_ocr_seeks_only_uncovered_suspect_intervals(self):
        opts=dict(suspect_gaps=[[10,11],[11.8,13],[14,14.5]],subtitle_rate=.85,
                  strict_suspect_gaps=True,write=False)
        with patch.object(hardfill,"probe",return_value={"duration":120,"fps":25}), \
             patch.object(hardsub,"get_backend",return_value=object()), \
             patch.object(hardsub,"scan_all",side_effect=AssertionError("full OCR is forbidden")), \
             patch.object(hardsub,"scan",return_value=[]) as scan:
            out=hardfill.fill_missing(str(self.src),str(self.srt),opts,out_dir=str(self.job.folder))
        self.assertEqual(scan.call_count,2)
        self.assertAlmostEqual(scan.call_args_list[0].kwargs["start"],12*.85)
        self.assertAlmostEqual(scan.call_args_list[0].kwargs["dur"],.85)
        self.assertAlmostEqual(scan.call_args_list[1].kwargs["start"],14*.85)
        self.assertAlmostEqual(out["scanned_sec"],1.5*.85)

    def test_automatic_ocr_ignores_repeated_static_text_but_keeps_short_cue(self):
        from types import SimpleNamespace
        opts=dict(suspect_gaps=[[30,31],[70,71],[110,111],[130,131]],
                  subtitle_rate=1,skip_static_ocr=True,write=False)
        seen=[[SimpleNamespace(t0=a-2.5,t1=a+3.35,text="品牌水印",conf=.99)] for a in (30,70,110)]
        seen.append([SimpleNamespace(t0=130,t1=130.5,text="嗯",conf=.99)])
        with patch.object(hardfill,"probe",return_value={"duration":200,"fps":25}), \
             patch.object(hardsub,"get_backend",return_value=object()), \
             patch.object(hardsub,"scan",side_effect=seen) as scan:
            out=hardfill.fill_missing(str(self.src),str(self.srt),opts,out_dir=str(self.job.folder))
        self.assertEqual(scan.call_count,4)
        self.assertEqual([row["text"] for row in srtio.load_srt(out["srt"])],["Xin chào","嗯"])

    def test_scan_seeks_original_speed_and_writes_caption_at_playback_speed(self):
        from types import SimpleNamespace
        before=self.srt.read_bytes()
        # Source video can be hours long, but the only OCR work is this window.
        opts=dict(suspect_gaps=[[14,16]],subtitle_rate=.85,win_pad=.5,write=False)
        with patch.object(hardfill,"probe",return_value={"duration":9600,"fps":25}), \
             patch.object(hardsub,"get_backend",return_value=object()), \
             patch.object(hardsub,"scan_all",side_effect=AssertionError("full OCR is forbidden")), \
             patch.object(hardsub,"scan",return_value=[SimpleNamespace(t0=12.75,t1=13.175,text="Tạm biệt",conf=.99)]) as scan:
            r=hardfill.fill_missing(str(self.src),str(self.srt),opts,out_dir=str(self.job.folder))
        scan.assert_called_once()
        self.assertAlmostEqual(scan.call_args.kwargs["start"],11.4)
        self.assertAlmostEqual(r["scanned_sec"],2.7)
        original,extra=srtio.load_srt(r["srt"])
        self.assertEqual(original["ts"],"00:00:10.000 --> 00:00:12.000")
        self.assertAlmostEqual(extra["start"],15)
        self.assertAlmostEqual(extra["end"],15.5)
        self.assertEqual(self.srt.read_bytes(),before)

class CompletedCleanup(unittest.TestCase):
    def setUp(self):
        from autoplay.workflow import file_stamp
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.source=self.root/"gốc.mp4"
        self.output=self.root/"đã xuất.mp4"
        self.source.write_bytes(b"source")
        self.output.write_bytes(b"export")
        self.job=Workflow.create(self.root/"jobs",self.source,{})
        self.job.state["steps"]["render"]=file_stamp(self.output)
        self.job.save()

    def test_preserves_videos_and_report_then_recycles_only_job(self):
        from autoplay.cleanup import cleanup_completed
        report_dir=self.job.folder/hardfill.REPORT_DIR
        report_dir.mkdir()
        (report_dir/"gốc - câu bù.txt").write_bytes(b"review report")
        moved=self.root/"recycle-simulation"
        last=cleanup_completed(self.root,self.job,lambda folder:folder.rename(moved))
        self.assertTrue(moved.is_dir())
        self.assertEqual(self.source.read_bytes(),b"source")
        self.assertEqual(self.output.read_bytes(),b"export")
        self.assertEqual(Path(last["report"]).read_bytes(),b"review report")
        self.assertEqual(json.loads((self.root/"last_job.json").read_text(encoding="utf-8")),last)

    def test_refuses_to_recycle_if_export_is_inside_the_work_folder(self):
        from autoplay.cleanup import cleanup_completed
        from autoplay.workflow import file_stamp
        wrong=self.job.folder/"đã xuất.mp4"
        wrong.write_bytes(b"inside")
        self.job.state["steps"]["render"]=file_stamp(wrong)
        with self.assertRaisesRegex(ValueError,"không nằm ngoài"):
            cleanup_completed(self.root,self.job,lambda _:self.fail("unsafe recycle"))
        self.assertTrue(wrong.is_file())

    def test_no_delete_for_unfinished_or_missing_export(self):
        from autoplay.cleanup import cleanup_completed
        self.output.unlink()
        with self.assertRaises(FileNotFoundError):
            cleanup_completed(self.root,self.job,lambda _:self.fail("unsafe recycle"))
        self.job.state["steps"].clear()
        with self.assertRaisesRegex(ValueError,"Chưa có MP4"):
            cleanup_completed(self.root,self.job,lambda _:self.fail("unsafe recycle"))
        self.assertTrue(self.job.folder.is_dir())


if __name__=="__main__":
    unittest.main()
