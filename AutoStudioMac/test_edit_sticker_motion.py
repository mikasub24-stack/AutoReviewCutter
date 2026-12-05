import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

import edit_render as R
import edit_stickers as E
from edit_sticker_motion import frame_index, frame_times


class TestMotion(unittest.TestCase):
    def test_catalog_apng_and_export(self):
        self.assertEqual(len(E.MOTION_IDS), 7)
        self.assertIn("Mạng xã hội", dict(E.catalog()))
        self.assertEqual(len(dict(E.catalog())["Nhãn động"]), 7)
        ff = shutil.which("ffmpeg")
        self.assertTrue(ff, "FFmpeg is required")
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)
            E.build(d,only=sorted(E.MOTION_IDS))
            self.assertEqual(len(list(d.glob("*.apng"))),7)
            src=d/"background.png"
            Image.new("RGB",(640,360),(25,104,128)).save(src)
            for sid in sorted(E.MOTION_IDS):
                asset=str(d/E.asset_name(sid))
                self.assertAlmostEqual(frame_times(asset)[-1],3500,delta=1)
                with Image.open(asset) as im:
                    self.assertGreater(im.n_frames,10)
                    self.assertEqual(im.getpixel((2,2))[3],0)
                    early=im.convert("RGB")
                    im.seek(frame_index(asset,2.1))
                    self.assertIsNotNone(ImageChops.difference(early,im.convert("RGB")).getbbox())
            if "640 × 360" not in R.SIZES:
                R.SIZES["640 × 360"] = (640,360)
            clip={"path":str(src),"in":0,"out":8.7,"audio":False}
            p={"size":"640 × 360","fps":24,"audio":[],"clips":[clip],"layers":[
                {"kind":"image","path":str(d/E.asset_name(sid)),"start":i*.65,"end":i*.65+4.5,
                 "x":.5,"y":.5,"w":.7,"h":.56} for i,sid in enumerate(sorted(E.MOTION_IDS))]}
            mp4=d/"animated.mp4"
            R.render(ff,p,str(mp4),auto=False)
            frames=[]
            for t in (.4, 2.0, 8.15):
                buf=subprocess.check_output([ff,"-loglevel","error","-ss",str(t),"-i",str(mp4),
                    "-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","-"])
                self.assertEqual(len(buf),640*360*3)
                frame=Image.frombytes("RGB",(640,360),buf)
                self.assertLess(max(abs(b-a) for a,b in zip((25,104,128),frame.getpixel((4,4)))),8)
                frames.append(frame)
            self.assertIsNotNone(ImageChops.difference(frames[0],frames[1]).getbbox())

if __name__=="__main__":
    unittest.main()
