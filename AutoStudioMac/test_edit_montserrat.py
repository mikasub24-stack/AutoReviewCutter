import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageFont
import edit_render as R


class TestMontserrat(unittest.TestCase):
    def test_extrabold_in_preview_and_export(self):
        asset=R.resolve_font("@Montserrat ExtraBold")
        self.assertTrue(asset.is_file())
        self.assertEqual(ImageFont.truetype(str(asset),28).getname()[1],"ExtraBold")
        ff=shutil.which("ffmpeg")
        self.assertTrue(ff)
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)
            f=d/"still.png"
            Image.new("RGB",(320,180),(34,46,62)).save(f)
            R.SIZES["320 × 180"]=(320,180)
            p={"size":"320 × 180","fps":24,"clips":[{"path":str(f),"in":0,"out":1,"audio":False}],
               "audio":[],"layers":[{"kind":"text","text":"Tiếng Việt rõ nét","font":"Montserrat ExtraBold",
                 "font_file":"@Montserrat ExtraBold","start":0.,"end":.9,"x":.5,"y":.5,"size":.17}]}
            cmd=R.build(ff,p,d,"x264",d/"font.mp4")
            cmd[cmd.index("-loglevel")+1]="verbose"
            r=subprocess.run(cmd,cwd=d,capture_output=True,timeout=35)
            log=r.stderr.decode("utf-8","replace")
            self.assertEqual(r.returncode,0,log[-3000:])
            selections=[line for line in log.splitlines() if "fontselect:" in line and "Montserrat" in line]
            self.assertTrue(selections,log[-3500:])
            # libass includes the exact face in its selection record, not a fallback.
            self.assertTrue(any("montserrat-extrabold" in row.partition("->")[2].lower() for row in selections),selections)
            self.assertGreater((d/"font.mp4").stat().st_size,2000)

if __name__=="__main__":
    unittest.main()
