from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest import TestCase

from PIL import Image, ImageChops
import edit_render as R


class RoundCaption(TestCase):
    def layer(self, value=None):
        row=dict(kind="text",text="Phụ đề tiếng Việt",look=R.ROUND_WHITE_LOOK,
                 font="Be Vietnam Pro",font_file="@Be Vietnam Pro",start=0,end=2,
                 size=.12,x=.5,y=.5,sub=True)
        if value is not None:row["bg_round"]=value
        return row

    def test_default_white_black_preset_background_vectors_and_legacy_native_boxes(self):
        row=self.layer()
        self.assertEqual(R.palette(row["look"]),("#000000",None,"#ffffff",False))
        self.assertEqual(R.bg_round(row),55)
        data=R.make_ass([row],400,240)
        self.assertIn("Dialogue: 1,",data)
        self.assertIn(r"\p1",data)
        self.assertIn(r"\1c&HFFFFFF&",data)
        self.assertIn(" b ",data)
        data=R.make_ass([self.layer(0)],400,240)
        self.assertNotIn(" b ",data)
        row["look"]="Nền tối"
        self.assertNotIn(r"\p1",R.make_ass([row],400,240))

    def test_export_contains_white_round_box_with_black_text(self):
        ff=shutil.which("ffmpeg")
        if not ff:self.skipTest("FFmpeg unavailable")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); fonts=p/"fonts";fonts.mkdir()
            face=R.bundled_fonts().get("Be Vietnam Pro")
            if face:shutil.copy2(face,fonts/face.name)
            def render(value):
                (p/"test.ass").write_text(R.make_ass([self.layer(value)],400,240),encoding="utf-8")
                r=subprocess.run([ff,"-y","-v","error","-f","lavfi","-i","color=c=0x283b52:s=400x240:r=30",
                                  "-vf","ass=test.ass:fontsdir=fonts","-frames:v","1","frame.png"],
                                 cwd=p,capture_output=True,check=True,timeout=20)
                with Image.open(p/"frame.png") as im:return im.convert("RGB")
            square,rounded=render(0),render(100)
            white_mask=square.point(lambda c:255 if c>=227 else 0).convert("L")
            x0,y0,x1,y1=white_mask.getbbox()
            self.assertAlmostEqual((x0+x1)/2,200,delta=12)
            self.assertAlmostEqual((y0+y1)/2,120,delta=12)
            self.assertGreater(x1-x0,130)
            self.assertGreater(y1-y0,15)
            self.assertGreater(min(square.getpixel((x0+2,y0+2))),225)
            self.assertLess(max(rounded.getpixel((x0+2,y0+2))),195)
            self.assertGreater(min(rounded.getpixel(((x0+x1)//2,y0+3))),225)
            center=square.crop((x0+15,y0+5,x1-15,y1-5))
            self.assertGreater(sum(1 for r,g,b in center.getdata() if max(r,g,b)<35),10)
