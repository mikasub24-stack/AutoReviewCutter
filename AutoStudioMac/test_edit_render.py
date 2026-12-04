import subprocess, tempfile, unittest, threading
from pathlib import Path
from PIL import Image
import edit_render as ed

def ff(*args):
    r=subprocess.run(["ffmpeg","-hide_banner","-v","error","-y",*args],capture_output=True)
    if r.returncode:raise AssertionError(r.stderr.decode())
    return r.stdout

class RenderTests(unittest.TestCase):
    def test_ass_keeps_vietnamese_and_neutralizes_overrides(self):
        s=ed.make_ass([dict(kind="text",text="Tiếng Việt {\\pos(1,2)}",start=1.2,end=2.3,font="DejaVu Sans",size=.06)],1280,720)
        self.assertIn("Tiếng Việt ｛＼pos(1,2)｝",s)
        self.assertIn("0:00:01.20,0:00:02.30",s)
    def test_mp4_with_blur_logo_voice_and_two_sources(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t); p=lambda x:str(d/x)
            ff("-f","lavfi","-i","testsrc2=s=320x180:r=30:d=1","-f","lavfi","-i","sine=frequency=330:sample_rate=48000:d=1","-c:v","libx264","-threads","2","-c:a","aac",p("base.mp4"))
            ff("-f","lavfi","-i","color=c=blue:s=320x180:r=30:d=1","-c:v","libx264","-threads","2",p("second.mp4"))
            ff("-f","lavfi","-i","sine=frequency=900:sample_rate=48000:d=2.6",p("voice.wav"))
            Image.new("RGBA",(30,30),(245,70,25,230)).save(p("logo.png"))
            model=dict(size="1280 × 720",fps=30,source_gain=.15,
                clips=[{"path":p("base.mp4"),"in":0.,"out":1.,"audio":True},{"path":p("second.mp4"),"in":0.,"out":1.,"audio":False}],
                audio=[dict(path=p("voice.wav"),start=0.,end=2.2,speed=1.2,pitch=True,gain=.6)],
                layers=[dict(kind="blur",x=.5,y=.8,w=.8,h=.3,start=0,end=2.2,strength=18),
                        dict(kind="image",path=p("logo.png"),x=.8,y=.25,w=.2,h=.2,start=0,end=1.25),
                        dict(kind="text",text="Tiếng Việt có dấu",font="DejaVu Sans",look="Nền tối",x=.5,y=.8,size=.07,start=.1,end=2.1)])
            enc,elapsed=ed.render("ffmpeg",model,p("out.mp4"),True)
            self.assertEqual(enc,"cpu")  # Linux test container has no NVIDIA GPU
            info=ed.probe("ffmpeg",p("out.mp4"))
            self.assertEqual(info["size"],(1280,720))
            self.assertTrue(info["audio"])
            self.assertAlmostEqual(info["dur"],2.2,places=1)
            data=ff("-ss","0.5","-i",p("out.mp4"),"-vf","crop=2:2:1024:180","-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","-")
            self.assertGreater(data[0],150)
            self.assertLess(data[2],100)
            no=ff("-ss","1.6","-i",p("out.mp4"),"-vf","crop=2:2:1024:180","-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","-")
            self.assertGreater(no[2],200)
            print("720p two-source output:",round(elapsed,2),"s after GPU→CPU fallback")
            with self.assertRaisesRegex(ValueError,"ghi đè"):
                ed.render("ffmpeg",model,p("base.mp4"),False)
            c=threading.Event();c.set()
            with self.assertRaises(InterruptedError):
                ed.render("ffmpeg",model,p("cancelled.mp4"),False,cancel=c)
            self.assertFalse((d/"cancelled.mp4").exists())

if __name__=="__main__":unittest.main()
