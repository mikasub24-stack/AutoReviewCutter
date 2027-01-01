import json, shutil, subprocess, tempfile, unittest, wave
from pathlib import Path
from unittest.mock import patch, Mock

import numpy as np

import audio
import edit_render
import jobs
import local_align


def entry(n, start, end, dur):
    return dict(n=n,start=start,end=end,dur=dur,text="Câu %d bằng tiếng Việt"%n)


class LocalAlign(unittest.TestCase):
    def test_stretch_and_subtitles(self):
        p=local_align.plan([entry(1,1,1.8,2.1),entry(2,2,3,1.)],6.)
        self.assertGreater(p["duration"], 7)
        self.assertEqual(p["positions"][1],1.)
        self.assertGreaterEqual(p["positions"][2],3.1+local_align.PAUSE-1e-6)
        self.assertEqual(p["cues"][1]["start"], p["positions"][2])
        self.assertLessEqual(p["cues"][0]["end"],p["cues"][1]["start"])
        self.assertEqual(p["items"][0],(0,1000000,1.))
        self.assertTrue(any(s<1 for a,b,s in p["items"]))

    def test_no_overrun_and_last_cue(self):
        p=local_align.plan([entry(1,1,1.8,.6),entry(2,2.2,3,1)],6.)
        self.assertEqual(p["stretched"],0)
        p=local_align.plan([entry(1,3,3.8,3.5)],5.)
        self.assertGreater(p["duration"],6.5)
        self.assertEqual(p["positions"][1],3.)
        cap=local_align.plan([entry(1,1,1.8,3),entry(2,2,3,.6)],6.,.9)
        self.assertGreater(cap["pushed"],0)
        self.assertGreaterEqual(min(s for a,b,s in cap["items"]),.9-1e-6)

    def test_lines_read_back_to_back_keep_a_real_pause(self):
        # câu nào cũng đọc lấn: hình chậm lại đủ cho cả quãng nghỉ, không phải đẩy giọng lệch khỏi hình
        lines=[entry(i,i,i+.9,1.4) for i in range(1,9)]
        p=local_align.plan(lines,12.)
        for a,b in zip(range(1,8),range(2,9)):
            self.assertGreaterEqual(p["positions"][b]-(p["positions"][a]+1.4),local_align.PAUSE-1e-5)
        self.assertGreaterEqual(local_align.PAUSE,.2)
        self.assertLess(p["pushed"],1)
        # hình không chậm thêm được: giọng câu sau đợi đủ quãng nghỉ
        q=local_align.plan(lines,12.,.99)
        self.assertGreaterEqual(q["positions"][8]-(q["positions"][7]+1.4),local_align.PAUSE-1e-5)
        # câu thưa: không đổi gì
        self.assertEqual(local_align.plan([entry(1,1,2,.8),entry(2,3,4,.8)],6.)["stretched"],0)

    def test_reject_mismatched_video(self):
        with self.assertRaisesRegex(Exception,"ngoài thời lượng"):
            local_align.plan([entry(1,9,10,1)],6)

    def test_source_tts_and_export_end_to_end(self):
        ff=shutil.which("ffmpeg")
        self.assertIsNotNone(ff, "CI requires FFmpeg")
        with tempfile.TemporaryDirectory() as folder, patch("audio.ffmpeg", return_value=ff):
            folder=Path(folder)
            src=folder/"Video gốc.mp4"
            subprocess.run([ff,"-y","-v","error","-f","lavfi","-i","testsrc2=s=320x180:r=25",
                            "-f","lavfi","-i","sine=frequency=300:sample_rate=48000",
                            "-t","6","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",str(src)],check=True,timeout=30)
            before=src.read_bytes()
            cues=[entry(1,1,1.8,2.1),entry(2,2,3,1.)]
            media=local_align.probe(str(src))
            pcm={k:np.full(round(audio.SR*c["dur"]),1000*(k+1),dtype="<i2") for k,c in enumerate(cues)}
            o=dict(clips=False,mix_fmt="wav",local_layout=lambda p:local_align.plan(p,media["dur"]))
            progress=lambda p,t:None
            cancel=lambda:False
            with patch("jobs.render_cues", return_value=(pcm,{})):
                result=jobs.run_srt(Mock(),cues,"fixture",1.,str(folder),"voice",o,progress,cancel,None)
            timing=result["local"]
            self.assertEqual(result["stats"]["over"],0)
            with wave.open(result["mix"],"rb") as f:
                samples=np.frombuffer(f.readframes(f.getnframes()),"<i2")
            first_end=round(3.1*audio.SR)
            second_start=round(timing["positions"][2]*audio.SR)
            self.assertTrue(np.all(samples[first_end:second_start]==0))
            self.assertEqual(int(samples[second_start+audio.SR//10]),2000)
            picture, info=local_align.finish(str(src),media,timing,result["dir"],progress,cancel)
            draft=local_align.write_draft(result["dir"],picture,info,result["mix"],timing["voice_end"],timing["cues"],.25,1.)
            doc=json.loads(Path(draft).read_text("utf8"))
            self.assertEqual(len(doc["layers"]),2)
            self.assertEqual(len(doc["audio"]),1)
            self.assertAlmostEqual(doc["clips"][0]["out"],timing["duration"],delta=.1)
            self.assertTrue(doc["clips"][0]["audio"])
            out=folder/"edited.mp4"
            edit_render.render(ff,doc,out,auto=False)
            final=local_align.probe(str(out))
            self.assertTrue(final["audio"])
            self.assertAlmostEqual(final["dur"],timing["duration"],delta=.15)
            self.assertEqual(src.read_bytes(),before)
            self.assertFalse(list(folder.rglob("draft_content.json")))

    def test_draft_without_reencoding_picture_has_same_timeline_and_exports_the_same_length(self):
        """«Tao giong, tu can → Edit» khong ma hoa Video-da-can.mp4 nua: ban dung ghi cac doan hinh + toc do, hinh chi ma hoa 1 lan khi Xuat."""
        ff=shutil.which("ffmpeg")
        self.assertIsNotNone(ff, "CI requires FFmpeg")
        for vs in (1.,.5):
            with tempfile.TemporaryDirectory() as folder, patch("audio.ffmpeg", return_value=ff):
                folder=Path(folder)
                src=folder/"goc.mp4"
                subprocess.run([ff,"-y","-v","error","-f","lavfi","-i","testsrc2=s=320x180:r=25","-f","lavfi","-i","sine=frequency=300:sample_rate=48000",
                                "-t","12","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",str(src)],check=True,timeout=30)
                before=src.read_bytes()
                cues=[entry(1,1,1.8,2.1),entry(2,2,3,1.)]
                media=local_align.probe(str(src))
                dur=media["dur"]/vs                                                  # SRT da theo video da doi toc do
                pcm={k:np.full(round(audio.SR*c["dur"]),1000*(k+1),dtype="<i2") for k,c in enumerate(cues)}
                o=dict(clips=True,mix_fmt="wav",fmt="wav",local_layout=lambda p:local_align.plan(p,dur))
                with patch("jobs.render_cues", return_value=(pcm,{})):
                    result=jobs.run_srt(Mock(),cues,"fixture",1.,str(folder),"voice",o,lambda p,t:None,lambda:False,None)
                timing=result["local"]
                self.assertGreater(timing["stretched"],0)
                pieces=[q for q in result["placements"] if q.get("file")]
                draft=local_align.write_draft(result["dir"],str(src),media,result["mix"],timing["voice_end"],timing["cues"],.25,1.,pieces=pieces,speed=vs,stretch=timing["items"])
                doc=json.loads(Path(draft).read_text("utf8"))
                self.assertFalse((Path(result["dir"])/"Video-da-can.mp4").exists(), "khong duoc ma hoa lai hinh luc tao giong")
                self.assertGreater(len(doc["clips"]),1)
                self.assertTrue(all(c["path"]==str(src) for c in doc["clips"]))
                tl=sum(edit_render.amount(c) for c in doc["clips"])
                self.assertAlmostEqual(tl,timing["duration"],delta=.12)                  # tong thoi luong tren timeline giu dung ke hoach
                self.assertTrue(any(c.get("speed",1.)<.999*vs for c in doc["clips"]))     # doan bi lam cham mang toc do rieng (da nhan he so toc do video)
                for a,b in zip(doc["clips"],doc["clips"][1:]):
                    self.assertAlmostEqual(a["out"],b["in"],delta=1e-3)                  # cac doan noi lien nhau trong video goc: khong sot / khong lap hinh
                out=folder/"edited.mp4"
                edit_render.render(ff,doc,out,auto=False)
                final=local_align.probe(str(out))
                self.assertAlmostEqual(final["dur"],timing["duration"],delta=.25)
                self.assertEqual(src.read_bytes(),before)

    def test_per_cue_draft_realigns_inside_edit(self):
        """Ban dung tu Long tieng co tung lop giong rieng -> Edit tu can lai khong lam gi them (da khop), va xuat duoc."""
        import edit_align
        ff=shutil.which("ffmpeg")
        self.assertIsNotNone(ff, "CI requires FFmpeg")
        with tempfile.TemporaryDirectory() as folder, patch("audio.ffmpeg", return_value=ff):
            folder=Path(folder)
            src=folder/"goc.mp4"
            subprocess.run([ff,"-y","-v","error","-f","lavfi","-i","testsrc2=s=320x180:r=25","-f","lavfi","-i","sine=frequency=300:sample_rate=48000",
                            "-t","6","-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac",str(src)],check=True,timeout=30)
            cues=[entry(1,1,1.8,2.1),entry(2,2,3,1.)]
            media=local_align.probe(str(src))
            pcm={k:np.full(round(audio.SR*c["dur"]),1000*(k+1),dtype="<i2") for k,c in enumerate(cues)}
            o=dict(clips=True,mix_fmt="wav",fmt="wav",local_layout=lambda p:local_align.plan(p,media["dur"]))
            with patch("jobs.render_cues", return_value=(pcm,{})):
                result=jobs.run_srt(Mock(),cues,"fixture",1.,str(folder),"voice",o,lambda p,t:None,lambda:False,None)
            timing=result["local"]
            pieces=[q for q in result["placements"] if q.get("file")]
            self.assertEqual(len(pieces),2)
            picture,info=local_align.finish(str(src),media,timing,result["dir"],lambda p,t:None,lambda:False)
            draft=local_align.write_draft(result["dir"],picture,info,result["mix"],timing["voice_end"],timing["cues"],.25,1.,pieces=pieces)
            doc=json.loads(Path(draft).read_text("utf8"))
            self.assertEqual(len(doc["audio"]),2)
            self.assertEqual([a["cue"] for a in doc["audio"]],[1,2])
            new,rep=edit_align.align(doc,ff,str(folder/"again"))
            self.assertEqual(rep["stretched"],0)
            self.assertFalse(rep["rendered"])
            self.assertEqual(rep["paired"],2)
            for x,y in zip(doc["audio"],new["audio"]):
                self.assertAlmostEqual(x["start"],y["start"],places=3)


import subprocess
from unittest.mock import patch
from edit_render import filter_file_option

class FilterFileFlags(unittest.TestCase):
    def test_legacy_and_new_ffmpeg(self):
        for binary, options, expected in (
            ("ffmpeg-old",b"-filter_complex_script <filename>","-filter_complex_script"),
            ("ffmpeg-new",b"-filter_complex <graph>","-/filter_complex"),
        ):
            filter_file_option.cache_clear()
            with patch("edit_render.shell", return_value=subprocess.CompletedProcess([],0,options,b"")):
                self.assertEqual(filter_file_option(binary),expected)
        filter_file_option.cache_clear()
