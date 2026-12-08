import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT=Path(__file__).parent
class RouteTests(unittest.TestCase):
    def test_handoff_sets_edit_and_passes_all_fields(self):
        tree=ast.parse((ROOT/"app.py").read_text(encoding="utf8"))
        fn=next(f for f in ast.walk(tree) if isinstance(f,ast.FunctionDef) and f.name=="send_to_edit")
        ns={"messagebox":SimpleNamespace(showerror=lambda *a,**kw:self.fail(str(a)))}
        exec(compile(ast.Module(body=[fn],type_ignores=[]),"app.py","exec"),ns)
        calls=[]; page=SimpleNamespace(import_tts=lambda *a,**kw:calls.append((a,kw)))
        app=SimpleNamespace(tab="tts",views={"edit":SimpleNamespace(page=page)})
        app.show_tab=lambda key:setattr(app,"tab",key)
        cue=[dict(start=1,end=3,text="Tiếng Việt")]
        ns["send_to_edit"](app,"voice.wav",cue,.3,1.2,voice_rate=1.20)
        self.assertEqual(app.tab,"edit")
        self.assertEqual(calls,[(("voice.wav",cue,.3),dict(gain=1.2,voice_rate=1.20))])
    def test_local_button_does_not_stick_edit_mode(self):
        # 🎯 chi chay Tu can mot lan; neu doi luon o «Cach lam» thi nut ▶ (vao project CapCut) lan sau bi doi chon video
        app=(ROOT/"app.py").read_text(encoding="utf8")
        a=app.index("def start_srt_local")
        body=app[a:app.index("def open_local_draft",a) if app.find("def open_local_draft",a)>a else a+400]
        self.assertIn('force_mode="edit_align"',body)
        self.assertNotIn('v_mode.set',body)
        i=app.index("def select_project"); j=app.index("def paint_selected",i)
        self.assertIn('self.v_mode.set("insert")',app[i:j])
        k=app.index("def start_srt(self"); m=app.index('mode, xl = force_mode or self.v_mode.get()',k)
        self.assertGreater(m,k)

    def test_srt_handoff_routes_voice_without_rebuilding_video(self):
        tree=ast.parse((ROOT/"app.py").read_text(encoding="utf8"))
        fn=next(f for f in ast.walk(tree) if isinstance(f,ast.FunctionDef) and f.name=="send_srt_to_edit")
        ns={"messagebox":SimpleNamespace(showerror=lambda *a,**kw:self.fail(str(a)))}
        exec(compile(ast.Module(body=[fn],type_ignores=[]),"app.py","exec"),ns)
        calls=[]
        page=SimpleNamespace(import_srt_voice=lambda *args:calls.append(args))
        app=SimpleNamespace(tab="tts",views={"edit":SimpleNamespace(page=page)})
        app.show_tab=lambda key:setattr(app,"tab",key)
        args=([dict(file="voice.wav",pos=1.,dur=2.,n=1)], [], "source.mp4", 0., 1.2, {}, "Giọng", 1.30, .90)
        ns["send_srt_to_edit"](app,*args)
        self.assertEqual(app.tab,"edit")
        self.assertEqual(calls,[args])

    def test_tab_and_both_tts_routes_and_no_draft_write(self):
        app=(ROOT/"app.py").read_text(encoding="utf8")
        tabs=(ROOT/"tabs.py").read_text(encoding="utf8")
        self.assertIn('Tool("edit",',tabs)
        self.assertIn('self.start_text(False, to_edit=True)',app)
        self.assertIn('self.start_srt_local',app)
        start=app.index("    def start_srt(self")
        srt=app[start:app.index("    def start_align(self",start)]
        self.assertIn('self.send_srt_to_edit(',srt)
        self.assertIn('separate_only=True',srt)
        self.assertNotIn('local_align.finish(',srt)
        # Calls that change alignment may only exist under the explicit auto-align mode.
        function=next(n for n in ast.walk(ast.parse(app)) if isinstance(n,ast.FunctionDef) and n.name=="start_srt")
        aligned=[n for n in ast.walk(function) if isinstance(n,ast.If)
                 and ast.unparse(n.test)=="mode == 'edit_align'"]
        enabled=set()
        for node in aligned:
            for statement in node.body:
                enabled.update(ast.walk(statement))
        names={"local_align.plan","local_align.write_draft","self.open_local_draft"}
        actual={ast.unparse(n.func) for n in ast.walk(function) if isinstance(n,ast.Call)
                and ast.unparse(n.func) in names and n in enabled}
        self.assertEqual(actual,names)
        self.assertFalse(any(isinstance(n,ast.Call) and ast.unparse(n.func) in names
                             and n not in enabled for n in ast.walk(function)))
        self.assertIn('o["clips"] = mode in ("insert", "new")',srt)
        for f in ("edit_tab.py","edit_render.py"):
            code=(ROOT/f).read_text(encoding="utf8")
            ast.parse(code)
            self.assertNotIn("draft_content.json",code)
