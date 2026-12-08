from copy import deepcopy
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock

from edit_tab import Page
from edit_timeline import gap_clip


class FlipTimeline(TestCase):
    def page(self):
        clips=[dict(path="v.mp4",out=4,**{"in":0}) for _ in range(4325)]
        clips[3]["flip"]="h"
        clips[10]["flip"]="v"
        clips.insert(33,gap_clip(2))
        layers=[dict(kind="image",path="logo.png",start=0,end=4,x=.2),
                dict(kind="text",text="Chữ",start=2,end=4),
                dict(kind="blur",start=0,end=4,x=.3)]
        return NS(p=dict(clips=clips,layers=layers,audio=[dict(start=1,end=4)]),
                  sel=("clips",3),t=125.,message=Mock(),checkpoint=Mock(),
                  _export_lock=Mock(return_value=False),on_hide=Mock(),refresh=Mock(),timeline=Mock())

    def test_all_video_toggles_once_and_leaves_timing_audio_overlays_and_gap_unchanged(self):
        p=self.page();original=deepcopy(p.p)
        Page.flip_all_video(p)
        self.assertTrue(all("h" in c.get("flip","") for c in p.p["clips"] if not c.get("gap")))
        self.assertEqual(p.p["clips"][10]["flip"],"hv")
        self.assertEqual(p.p["clips"][33],original["clips"][33])
        self.assertEqual(p.p["layers"],original["layers"])
        self.assertEqual(p.p["audio"],original["audio"])
        self.assertEqual(p.t,125.)
        p.checkpoint.assert_called_once()
        Page.flip_all_video(p)
        self.assertTrue(all("h" not in c.get("flip","") for c in p.p["clips"]))
        self.assertEqual(p.p["clips"][10]["flip"],"v")
        self.assertEqual(p.checkpoint.call_count,2)

    def test_locked_main_track_and_busy_export_leave_everything_unchanged(self):
        p=self.page();p.p["lanes"]={"0":{"lock":True}}
        original=deepcopy(p.p)
        Page.flip_all_video(p)
        self.assertEqual(p.p,original);p.checkpoint.assert_not_called()
        p.p.pop("lanes");original.pop("lanes")
        p._export_lock.return_value=True
        Page.flip_all_video(p)
        self.assertEqual(p.p,original);p.checkpoint.assert_not_called()

    def test_f_only_affects_selected_video_clips_in_mixed_group(self):
        p=self.page();p.sel=None
        group=frozenset({("clips",0),("clips",10),("layers",0),("audio",0)})
        p._group_selection=group
        before=deepcopy(p.p)
        Page.flip_clip(p)
        self.assertEqual(p.p["clips"][0]["flip"],"h")
        self.assertEqual(p.p["clips"][10]["flip"],"hv")
        self.assertEqual(p.p["clips"][1],before["clips"][1])
        self.assertEqual(p.p["layers"],before["layers"])
        self.assertEqual(p.p["audio"],before["audio"])
        self.assertEqual(p._group_selection,group)
        p.checkpoint.assert_called_once()
