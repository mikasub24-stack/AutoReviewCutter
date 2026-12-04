from collections import defaultdict
from pathlib import Path
import io,os,tempfile,shutil,subprocess,sys,types,unittest
from PIL import Image
import edit_render as r
import edit_ocr as o
# The geometry helper doesn't depend on the AutoStudio plugin host.
sys.modules.setdefault("tools",types.ModuleType("tools"))
from edit_tab import timeline_window

class Tess:
    def ocr(self,frame):
        buff=io.BytesIO();Image.fromarray(frame[:,:,::-1]).save(buff,format="PNG")
        p=subprocess.run(["tesseract","stdin","stdout","--psm","11","tsv"],input=buff.getvalue(),capture_output=True,check=True)
        lines=defaultdict(list)
        for raw in p.stdout.decode().splitlines()[1:]:
            f=raw.split("\t")
            if len(f)!=12 or f[0]!="5" or not f[-1].strip():continue
            l,t,w,h=map(int,f[6:10]);conf=float(f[10])/100
            lines[tuple(f[1:5])].append((l,t,l+w,t+h,conf,f[-1]))
        return [dict(text=" ".join(x[5] for x in ws),score=sum(x[4] for x in ws)/len(ws),
                     box=(min(x[0] for x in ws),min(x[1] for x in ws),max(x[2] for x in ws),max(x[3] for x in ws))) for ws in lines.values()]

class TestEditChanges(unittest.TestCase):
    def test_zoom_anchor_keeps_timeline_immutable(self):
        z,l,s=timeline_window(200,0,1,70,2)
        self.assertEqual((z,l,s),(2,35,100))
        self.assertEqual(timeline_window(200,l,z,70,.5),(1,0,200))
        z,l,s=timeline_window(200,0,1,190,2)
        self.assertEqual((z,l,s),(2,95,100))
        self.assertAlmostEqual((190-l)/s,.95)
    def test_cut_twice_keeps_original_and_audio_timeline(self):
        clips=[dict(path="base",**{"in":2.0,"out":12.0},audio=True)]
        a,i,t=r.cut_clip(clips,0,3,"split")
        a,i,t=r.cut_clip(a,i,6,"split")
        a.pop(1)
        self.assertEqual([(c["in"],c["out"]) for c in a],[(2,5),(8,12)])
        self.assertEqual(clips[0]["out"],12)
        self.assertEqual(r.cut_clip(clips,0,3,"head")[0][0]["in"],5)
        self.assertEqual(r.cut_clip(clips,0,3,"tail")[0][0]["out"],5)
        with self.assertRaises(ValueError):r.cut_clip(clips,0,0,"split")
    def test_cut_middle_prerolls_video_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory);video=str(p/"colored.mp4")
            subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","color=c=red:s=320x180:r=30:d=1",
                "-f","lavfi","-i","color=c=green:s=320x180:r=30:d=1","-f","lavfi","-i","color=c=blue:s=320x180:r=30:d=1",
                "-filter_complex","[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]","-map","[v]","-c:v","libx264","-threads","2",video],check=True,capture_output=True)
            track=[dict(path=video,**{"in":0,"out":3},audio=False)]
            a,i,_=r.cut_clip(track,0,1,"split")
            a,i,_=r.cut_clip(a,i,2,"split");a.pop(1)
            m=dict(size="1280 × 720",fps=30,source_gain=0,clips=a,layers=[],audio=[])
            output=str(p/"cut.mp4")
            r.render("ffmpeg",m,output,False)
            pixel=lambda t:subprocess.check_output(["ffmpeg","-v","error","-ss",str(t),"-i",output,"-vf","scale=2:2","-frames:v","1","-pix_fmt","rgb24","-f","rawvideo","-"])
            r1,g1,b1=pixel(.5)[:3];r2,g2,b2=pixel(1.5)[:3]
            self.assertGreater(r1,200);self.assertLess(g1,20)
            self.assertGreater(b2,200);self.assertLess(g2,20)
            self.assertAlmostEqual(r.probe("ffmpeg",output)["dur"],2,places=1)
    def test_watermark_rejected_and_gap_kept(self):
        x=lambda tx,y=.81:(.33,y,.67,y+.04,tx)
        frames=[]
        for i in range(16):
            frame=[x("watermark",.65)]
            if 2<=i<=6:frame.append(x("different words now"))
            if 9<=i<=12:frame.append(x("more hard subtitles"))
            frames.append((i*.5,frame))
        a,b=o.propose(frames,8,.5,10)
        self.assertLess(a["end"],b["start"])
        self.assertGreater(a["start"],10.5)
        self.assertTrue(.8<a["y"]<.88)
    def test_automatic_masks_share_export_filter(self):
        l=dict(kind="blur",ocr=True,x=.5,y=.85,w=.35,h=.1,strength=14)
        ops=list(r.overlay_ops([dict(l,start=1,end=2),dict(l,start=3,end=4)],1280,720,5))
        self.assertEqual(len(ops),1)
        self.assertEqual(ops[0][1],[[1,2],[3,4]])
    @unittest.skipUnless(shutil.which("tesseract"),"Tesseract for independent OCR test is unavailable")
    def test_real_ocr_then_mp4(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory);video=str(p/"sub.mp4")
            cmd=["ffmpeg","-v","error","-y","-f","lavfi","-i","color=c=0x253449:s=960x540:r=20:d=7",
                 "-vf","drawtext=text='STATION LOGO':x=(w-tw)/2:y=350:fontsize=27:fontcolor=white,drawtext=text='Moving words on screen':x=(w-tw)/2:y=459:fontsize=31:fontcolor=white:enable='between(t,1,2.8)',drawtext=text='Second subtitle example':x=(w-tw)/2:y=459:fontsize=31:fontcolor=white:enable='between(t,4,6)'",
                 "-c:v","libx264","-threads","2",video]
            subprocess.run(cmd,check=True,capture_output=True)
            masks=o.scan("ffmpeg",video,0,7,16/9,backend=Tess())
            self.assertEqual(len(masks),2,masks)
            self.assertTrue(0.7<masks[0]["start"]<1.5,masks)
            self.assertTrue(2.5<masks[0]["end"]<3.35,masks)
            self.assertGreater(masks[1]["start"]-masks[0]["end"],.4,masks)
            self.assertTrue(all(.82<m["y"]<.92 for m in masks),masks)
            model=dict(size="1280 × 720",fps=30,source_gain=0,clips=[dict(path=video,**{"in":0,"out":7},audio=False)],layers=masks,audio=[])
            enc,_=r.render("ffmpeg",model,p/"masked.mp4",False)
            self.assertEqual(enc,"cpu")
            self.assertEqual(r.probe("ffmpeg",p/"masked.mp4")["size"],(1280,720))
