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
        ns["send_to_edit"](app,"voice.wav",cue,.3,1.2)
        self.assertEqual(app.tab,"edit")
        self.assertEqual(calls,[(("voice.wav",cue,.3),dict(gain=1.2))])
    def test_local_button_does_not_stick_edit_mode(self):
        # 🎯 chi chay Tu can mot lan; neu doi luon o «Cach lam» thi nut ▶ (vao project CapCut) lan sau bi doi chon video
        app=(ROOT/"app.py").read_text(encoding="utf8")
        a=app.index("def start_srt_local")
        body=app[a:app.index("def open_local_draft",a) if app.find("def open_local_draft",a)>a else a+400]
        self.assertIn('force_mode="edit"',body)
        self.assertNotIn('v_mode.set',body)
        i=app.index("def select_project"); j=app.index("def paint_selected",i)
        self.assertIn('self.v_mode.set("insert")',app[i:j])
        k=app.index("def start_srt(self"); m=app.index('mode, xl = force_mode or self.v_mode.get()',k)
        self.assertGreater(m,k)

    def test_tab_and_both_tts_routes_and_no_draft_write(self):
        app=(ROOT/"app.py").read_text(encoding="utf8")
        tabs=(ROOT/"tabs.py").read_text(encoding="utf8")
        self.assertIn('Tool("edit",',tabs)
        self.assertIn('self.start_text(False, to_edit=True)',app)
        self.assertIn('self.open_local_draft(draft)',app)
        self.assertIn('self.start_srt_local',app)
        self.assertIn('stretch=timing["items"] if timing["stretched"] else None',app)               # hinh khong ma hoa lai luc tao giong: chi ghi doan + toc do
        self.assertNotIn('local_align.finish(',app)
        self.assertIn('o["clips"] = mode in ("insert", "new")',app)
        for f in ("edit_tab.py","edit_render.py"):
            code=(ROOT/f).read_text(encoding="utf8")
            ast.parse(code)
            self.assertNotIn("draft_content.json",code)
