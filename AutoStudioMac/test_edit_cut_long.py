from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock

import edit_render as core
from edit_tab import Page, TL_X


class LongCut(TestCase):
    def page(self, count=4325):
        p=NS(t=101.5,tleft=100.,tscale=10.,p=dict(
            clips=[dict(path=str(i),out=3.,**{"in":0.}) for i in range(count)],
            layers=[dict(kind="text",start=112.,end=113.)],
            audio=[dict(start=112.,end=113.)],fps=30), sel=None,
            _group_selection=frozenset(),_track_bounds=(40,120),rendering=False,
            drag=None,drag_recorded=False,undo=[],redo=[],dirty=False,
            tboxes=[],timeline=Mock(),scale=Mock(),message=Mock(),refresh=Mock(),
            inspect=Mock(), draw_timeline=Mock(), draw=Mock(),_head_press=Mock(),
            on_hide=Mock(),_export_lock=Mock(return_value=False),_locked=Mock(return_value=False),
            _select_group=Mock(),_scrub_to=Mock(),checkpoint=Mock(),snap_main=True,snap_auto=True)
        p.current=lambda:p.p[p.sel[0]][p.sel[1]]
        return p

    def test_click_video_and_release_keep_playhead_but_ruler_seeks(self):
        p=self.page(2)
        p.tleft=0.;p.t=4.
        p.tboxes=[(("clips",1),TL_X+30,50,TL_X+60,70,True)]
        Page.t_press(p,NS(x=TL_X+45,y=60,state=0))
        self.assertEqual(p.sel,("clips",1))
        self.assertEqual(p.t,4.)
        self.assertEqual(p.drag[3]["off"],1.5)
        p.scale.set.assert_not_called()
        Page.release(p,NS())
        self.assertEqual(p.t,4.)
        self.assertIsNone(p.drag)
        Page.t_press(p,NS(x=TL_X+45,y=10,state=0))
        p._scrub_to.assert_called_once_with(TL_X+45)

    def test_three_cut_commands_work_above_100_clips(self):
        for mode,expected in (("split",4326),("head",4325),("tail",4325)):
            with self.subTest(mode=mode):
                p=self.page();p.sel=("clips",33);p.t=100.5
                old_duration=core.base_length(p.p)
                Page.cut_at_playhead(p,mode)
                self.assertEqual(len(p.p["clips"]),expected)
                p.checkpoint.assert_called_once()
                self.assertAlmostEqual(core.base_length(p.p),old_duration-({"split":0,"head":1.5,"tail":1.5}[mode]))

    def test_remove_closes_video_track_without_changing_other_lanes(self):
        p=self.page()
        p.sel=("clips",33);p._group_selection=frozenset({p.sel})
        before=core.base_length(p.p)
        Page.remove(p)
        self.assertEqual(p.p["clips"][33]["path"],"34")
        self.assertEqual(sum(core.amount(c) for c in p.p["clips"][:33]),99.)
        self.assertEqual(core.base_length(p.p),before-3.)
        self.assertEqual(p.p["audio"][0]["start"],112.)
        self.assertEqual(p.p["layers"][0]["start"],112.)
        self.assertFalse(p._group_selection)
        p.checkpoint.assert_called_once()

    def test_linked_delete_moves_all_lanes_by_same_delta_and_keeps_offsets(self):
        p=self.page();p.sel=("clips",33);p.snap_link=True;p.t=100.
        p.p["layers"] += [dict(kind="image",start=109.,end=115.),
                          dict(kind="blur",start=0.,end=200.),
                          dict(kind="video",start=103.,end=108.,**{"in":2.})]
        p.p["audio"] += [dict(start=105.,end=109.,speed=1.2,**{"in":.25})]
        Page.remove(p)
        self.assertEqual(p.t,99.)
        self.assertEqual([(o["start"],o["end"]) for o in p.p["layers"]],
                         [(109.,110.),(106.,112.),(0.,197.),(100.,105.)])
        self.assertEqual([(o["start"],o["end"]) for o in p.p["audio"]],[(109.,110.),(102.,106.)])
        self.assertEqual(p.p["audio"][1]["in"],.25)
        self.assertEqual(p.p["layers"][3]["in"],2.)

    def test_linked_trim_moves_tracks_but_split_does_not(self):
        for mode,delta in (("head",1.5),("tail",1.5),("split",0.)):
            p=self.page();p.sel=("clips",33);p.t=100.5;p.snap_link=True
            Page.cut_at_playhead(p,mode)
            self.assertEqual(p.p["audio"][0]["start"],112.-delta)
            self.assertEqual(p.p["layers"][0]["start"],112.-delta)

    def test_locked_affected_row_aborts_before_changing_anything(self):
        p=self.page();p.sel=("clips",33);p.snap_link=True
        p.p["lanes"]={"3":{"lock":True}}
        before=len(p.p["clips"])
        Page.remove(p)
        self.assertEqual(len(p.p["clips"]),before)
        p.checkpoint.assert_not_called()
        self.assertIn("đang khóa",p.message.set.call_args.args[0])

    def test_disjoint_cuts_preserve_source_offsets_for_crossing_audio(self):
        src=dict(start=0.,end=12.,speed=1.5,**{"in":.25})
        p=dict(audio=[src],layers=[dict(kind="blur",start=0.,end=12.)])
        from edit_timeline import Ripple
        out=Ripple([(2.,4.),(8.,9.)]).tracks(p)
        self.assertEqual([(o["start"],o["end"],o["in"]) for o in out["audio"]],
                         [(0.,2.,.25),(2.,6.,6.25),(6.,9.,13.75)])
        self.assertEqual(out["layers"],[dict(kind="blur",start=0.,end=9.)])
        self.assertEqual(src["end"],12.)
