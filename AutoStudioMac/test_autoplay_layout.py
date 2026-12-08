import unittest
import edit_render as core
from autoplay.layout import apply_layout


class AutoLayoutTests(unittest.TestCase):
    def test_cover_two_lines_and_keep_subtitle_at_its_saved_position(self):
        original = {"size":"1920 × 1080","clips":[{"in":0,"out":12}],"layers":[
            dict(kind="text",cue=2,text="Một chữ",start=0,end=2,x=.5,y=.84)]}
        masks = [dict(x=.5,y=y,w=.6,h=.04) for y in (.81,.94)]
        result = apply_layout(original, {"masks":masks,"caption":{"y":.87,"bg_round":75}})
        self.assertEqual(len(original["layers"]),1)
        self.assertEqual([o["y"] for o in result["layers"]],[.81,.94,.87])
        self.assertEqual([o["end"] for o in result["layers"][:2]],[12,12])
        self.assertEqual(result["layers"][2]["bg_round"],75)

    def test_fixed_background_width_is_independent_of_caption_length(self):
        opt = dict(look=core.ROUND_WHITE_LOOK,bg_round=75,bg_width=.45)
        self.assertEqual(core.caption_box(opt,"Có",40,1280)[0],576)
        self.assertEqual(core.caption_box(opt,"Câu phụ đề dài hơn",40,1280)[0],576)
        self.assertEqual(core.caption_box(opt,"Có",60,1920)[0],864)

    def test_background_setting_does_not_add_a_box_to_a_no_background_style(self):
        look = next(k for k in core.LOOKS if not core.palette(k)[2])
        self.assertFalse(core.custom_bg(dict(look=look,bg_round=80,bg_width=.7)))
