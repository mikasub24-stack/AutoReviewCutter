"""Real Edit and FFmpeg handoff with local fake external providers."""
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

import appinfo, audio, engine, tools
from autoplay.workflow import Workflow
from autoplay.stages import Stages
from subvoice import hardsub, store, translate


@unittest.skipUnless(audio.have_ffmpeg(),"FFmpeg required")
class AutoEndToEnd(unittest.TestCase):
    def test_one_button_generates_video_without_overwriting_sources(self):
        from test_tts_edit_voice import FixedWavEngine
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/"Phim 01.mp4"; wav=root/"giọng-mẫu.wav"; logo=root/"logo.png"
            ff=tools.find_ffmpeg(appinfo.APP_DIR)
            subprocess.run([ff,"-y","-v","error","-f","lavfi","-i","color=gray:s=320x180:r=24",
                            "-t","2","-c:v","libx264",str(src)],check=True)
            audio.write_wav(str(wav),np.round(4600*np.sin(np.arange(audio.SR)*np.pi*2*220/audio.SR)).astype("<i2"))
            Image.new("RGBA",(90,44),(255,5,20,255)).save(logo)
            original=src.read_bytes()
            collision=root/"Phim 01 đã xuất.mp4";collision.write_bytes(b"previous")
            job=Workflow.create(root/"jobs",src,dict(method="ocr", fill=False, review=False, video_rate=1.,
                voice="voice",voice_label="voice",voice_rate=1.2, voice_gain=1.,source_gain=0.,trim=False,pitch=False,filter="",
                min_speed=.1,late=0.,output=str(root),export={"res":"480p","encoder":"Chỉ CPU"},
                layout={"logo":{"x":.85,"y":.2,"w":.2,"path":str(logo)},"mask_on":False,
                        "masks":[{"x":.5,"y":.82,"w":.6,"h":.12}],
                        "caption":{"x":.52,"y":.76,"look":"Đen · nền trắng","bg_round":60,"bg_width":.6}}))
            def fake_extract(v,opts,log,progress,cancel,out_dir):
                f=Path(out_dir)/"gốc.srt"
                f.write_text("7\n00:00:00,100 --> 00:00:01,200\n你好吗？\n",encoding="utf-8")
                return {"entries":1,"srt":str(f)}
            def fake_translate(rows,prompt,cfg,cache,**kwargs):
                cache.put(rows[0]["n"],"Bạn khỏe không?")
                return {"missing":[],"flagged":[]}
            runner=Stages(ff,{"mode":"api","api_kind":"gemini"},"",lambda _:None)
            with patch.object(store,"CACHE",str(root/"cache")),patch.object(hardsub,"extract",fake_extract),patch.object(translate,"translate",fake_translate),patch.object(engine,"Engine",return_value=FixedWavEngine(str(wav))):
                status, dest=job.run(runner.adapters(),threading.Event())
            self.assertEqual(status,"done")
            self.assertEqual(Path(dest).name,"Phim 01 đã xuất (2).mp4")
            self.assertEqual(collision.read_bytes(),b"previous")
            self.assertEqual(src.read_bytes(),original)
            self.assertIn("你好吗",Path(job.state["steps"]["extract"][0]).read_text(encoding="utf-8"))
            self.assertIn("00:00:00,100 --> 00:00:01,200",Path(job.state["steps"]["translate"][0]).read_text(encoding="utf-8-sig"))
            p=json.loads(Path(job.state["steps"]["edit"][0]).read_text(encoding="utf-8"))
            self.assertEqual([x["kind"] for x in p["layers"]],["image","text"])
            self.assertEqual(p["layers"][1]["bg_width"],.6)
            self.assertEqual(p["audio"][0]["tts_rate"],1.2)
            self.assertTrue(all(Path(c["path"]).samefile(src) for c in p["clips"]))
