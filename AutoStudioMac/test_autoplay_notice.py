import ast
import queue
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

# Load the production callbacks without opening Tk or importing TTS providers.
source = Path(__file__).with_name("autoplay").joinpath("tab.py")
tree = ast.parse(source.read_text(encoding="utf-8"))
node = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="Page")
poll = next(n for n in node.body if isinstance(n,ast.FunctionDef) and n.name=="poll")
notice = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="ExportNotice")

class ExportNoticeTests(unittest.TestCase):
    def test_poll_success_only_and_uses_host(self):
        calls=[]
        env={"queue":queue,"ExportNotice":SimpleNamespace(show=lambda *args:calls.append(args))}
        exec(compile(ast.Module(body=[poll],type_ignores=[]),str(source),"exec"),env)
        def var():return SimpleNamespace(set=lambda *value:None)
        class Bar(dict):
            def stop(self):pass
        host, open_folder, error=object(),object(),lambda text:None
        page=SimpleNamespace(q=queue.Queue(),go=SimpleNamespace(configure=lambda **opts:None),
                             stage_label=var(),progress_label=var(),status=var(),progressbar=Bar(),
                             after=lambda *args:None,poll=lambda:None,winfo_toplevel=lambda:host,open_local_path=open_folder,error=error)
        page.q.put(("done",("review","")));page.q.put(("done",("stopped","")));page.q.put(("done",("error","cancelled")))
        env["poll"](page)
        self.assertEqual(calls,[])
        page.q.put(("done",("done","path.mp4")));page.q.put(("cleanup_done",{"exported":"path.mp4"}))
        env["poll"](page)
        self.assertEqual(calls,[(host,"path.mp4",open_folder,error)])

    def test_notice_validates_file_and_deduplicates(self):
        show=next(n for n in notice.body if isinstance(n,ast.FunctionDef) and n.name=="show")
        show.decorator_list=[]
        env={"Path":Path,"tk":SimpleNamespace(TclError=ValueError)}
        exec(compile(ast.Module(body=[show],type_ignores=[]),str(source),"exec"),env)
        class Visible:
            def __init__(self,host,path,*actions):
                self.path=path; self.deleted=False
            def winfo_exists(self):return not self.deleted
            def destroy(self):self.deleted=True
        h=SimpleNamespace()
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"one.mp4";p.write_bytes(b"x")
            q=Path(t)/"two.mp4";q.write_bytes(b"y")
            show=env["show"]
            self.assertIsNone(show(Visible,h,Path(t)/"missing.mp4",None,None))
            n=show(Visible,h,p,None,None)
            self.assertIs(n,show(Visible,h,p,None,None))
            self.assertFalse(n.deleted)
            result=show(Visible,h,q,None,None)
            self.assertTrue(n.deleted);self.assertEqual(result.path,q)

    def test_notice_never_raises_even_for_unexpected_errors(self):
        show=next(n for n in notice.body if isinstance(n,ast.FunctionDef) and n.name=="show")
        show.decorator_list=[]
        env={"Path":Path,"tk":SimpleNamespace(TclError=ValueError)}
        exec(compile(ast.Module(body=[show],type_ignores=[]),str(source),"exec"),env)
        class Broken:
            def __init__(self,*args):raise RuntimeError("không ngờ tới")
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"one.mp4";p.write_bytes(b"x")
            self.assertIsNone(env["show"](Broken,SimpleNamespace(),p,None,None))      # the render result and UI polling must survive any failure

    def test_error_dialog_uses_the_window_not_a_possibly_hidden_tab(self):
        error=next(n for n in node.body if isinstance(n,ast.FunctionDef) and n.name=="error")
        shown=[]
        mb=SimpleNamespace(showerror=lambda title,text,parent=None:shown.append((title,text,parent)))
        env={"messagebox":mb,"tk":SimpleNamespace(TclError=ValueError)}
        exec(compile(ast.Module(body=[error],type_ignores=[]),str(source),"exec"),env)
        top=object()
        env["error"](SimpleNamespace(winfo_toplevel=lambda:top),"lỗi mẫu")
        self.assertEqual(shown,[("Tạo video tự động","lỗi mẫu",top)])
        def gone():raise ValueError("destroyed")
        page=SimpleNamespace(winfo_toplevel=gone)
        env["error"](page,"lỗi nữa")
        self.assertIs(shown[-1][2],page)                                             # no window to ask: fall back to the page itself
