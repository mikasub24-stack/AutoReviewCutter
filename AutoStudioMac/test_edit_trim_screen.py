import unittest
import numpy as np
import edit_timeline as E
import edit_render as R
import theme
from types import SimpleNamespace
from smartcut import core, story

def clip(name='origin.mp4',a=3.,b=7.,speed=1.):
    return dict(path=name, **{'in':a,'out':b},max=12.,speed=speed,audio=True)

def scenes():
    n=48
    return {**{k:np.full(n,v) for k,v in dict(mean=125,sharp=55,std=30,diff=8,hist=0,mfrac=.08,dflat=.1,flat=.4,pal=30,sat=.4,scene_motion=.08).items()},'screen':np.zeros(n),'dur':12.}

class EditTrimScreen(unittest.TestCase):
    def test_resize_source_bounds_and_speed(self):
        c=clip(speed=.8)
        p,j=E.resize_main_clip([c],0,'left',-100)
        self.assertEqual((p[j]['in'],p[j]['out']),(0,7))
        p,j=E.resize_main_clip([c],0,'right',100)
        self.assertEqual((p[j]['in'],p[j]['out']),(3,12))
        p,j=E.resize_main_clip([c],0,'right',2)
        self.assertAlmostEqual(p[j]['out'],8.6)
        self.assertEqual(c['out'],7)

    def test_resize_magnet_off_keeps_other_clip_time(self):
        c,d=clip(),clip('next.mp4')
        p,j=E.resize_main_clip([c,E.gap_clip(2),d],0,'right',1,False)
        self.assertEqual(j,0)
        self.assertAlmostEqual(sum(map(R.amount,p[:-1])),6.)
        self.assertEqual(R.amount(p[1]),1.)
        p,j=E.resize_main_clip([E.gap_clip(1),c,d],1,'left',-2,False)
        self.assertEqual((j,p[j]['in']),(0,2.))
        self.assertAlmostEqual(sum(map(R.amount,p[:-1])),5.)
        q,j=E.resize_main_clip([c,d],0,'right',-1,False)
        self.assertEqual(q[j]['out'],6.)
        self.assertAlmostEqual(sum(map(R.amount,q[:-1])),4.)
        self.assertEqual(E.video_edge(2,0,10),'move')
        self.assertEqual(E.video_edge(2,0,70,False),'move')
        self.assertEqual(E.video_edge(67,0,70),'right')

    def test_copy_insert_splits_preserves_source(self):
        c=clip();d=clip('copy.mp4',2.,4.)
        new,j=E.paste_main_clips([c],[d],2.,True)
        self.assertEqual([o['path'] for o in new],['origin.mp4','copy.mp4','origin.mp4'])
        self.assertEqual(j,1)
        self.assertEqual((new[0]['out'],new[2]['in']),(5.,5.))
        self.assertEqual(new[1],d);self.assertIsNot(new[1],d)
        self.assertEqual(c,clip())

    def test_paste_gap_no_overwrite(self):
        c=clip();d=clip('copy.mp4',2.,4.)
        with self.assertRaises(ValueError):E.paste_main_clips([c],[d],2.,False)
        out,j=E.paste_main_clips([c,E.gap_clip(4.),c],[d],5.,False)
        self.assertEqual(j,2);self.assertAlmostEqual(sum(map(R.amount,out[:-1])),8.)

    def test_closed_selector_wheel_classes_only(self):
        events=[]
        patterns=("<MouseWheel>","<Button-4>","<TouchpadScroll>","<Down>","<Button-1>")
        tkstub=SimpleNamespace(call=lambda *a: events.append(a) if len(a)>2 else patterns,splitlist=lambda x:x)
        theme.protect_selector_wheel(SimpleNamespace(tk=tkstub))
        self.assertEqual({r[1] for r in events},{"TCombobox","TSpinbox","Spinbox"})
        self.assertEqual({r[2] for r in events},{"<MouseWheel>","<Button-4>","<TouchpadScroll>"})
        self.assertTrue(all(r[-1]=="" for r in events))

    def test_scene_gate(self):
        d=scenes();d['screen'][12:26]=1
        ok=core.make_window_filter(d)
        self.assertTrue(ok(.25,2.25))
        self.assertFalse(ok(2.75,4.75))
        self.assertFalse(ok(3.25,6.25))
        self.assertTrue(ok(7.,9.))
        self.assertTrue(all(ok(c['start'],c['end']) for c in core.candidates(d,2,step=.25,gap=1)))
        d['scene_motion'][:]=0;d['scene_motion'][1]=.7
        self.assertFalse(core.make_window_filter(d)(0,3))
        self.assertEqual(core.candidates(d,2),[])

    def test_title_and_bright_outdoors(self):
        # Fake title; central high-contrast text, then actual-looking sky + vegetation.
        rng=np.random.default_rng(761)
        rgb=np.zeros((2,90,160,3),np.uint8)
        for x in range(35,125,5):rgb[0,37:40,x:x+3,:]=220;rgb[0,42:49,x:x+2,:]=242
        rgb[1,:42]=(69,139,197);rgb[1,42:]=(90,140,66)
        rgb[1,42:]=np.clip(rgb[1,42:].astype(int)+rng.integers(-22,22,(48,160,1)),0,255)
        gs=(rgb.astype(np.float32)@np.array([.3,.59,.11])).astype(np.uint8)
        self.assertEqual(core.screen_flags(rgb,gs).tolist(),[True,False])

    def test_absolute_visual_gate(self):
        # A “best” relative score with an unrelated raw cosine shouldn't be promoted.
        T=np.array([[1,0]],np.float32)
        v={'VM':np.array([[.19,0],[-.20,1]],np.float32),'wins':[{},{}]}
        story.attach_visual([v],T)
        self.assertEqual(v['VS'].tolist(),[[0.,0.]])

if __name__=='__main__':unittest.main()
