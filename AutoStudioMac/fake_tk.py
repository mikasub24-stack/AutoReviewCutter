"""Tkinter gia du de import edit_tab trong sandbox khong co Tk va chay thu logic ve (khong ve that)."""
import sys, types
from unittest import mock

class Widget:
    def __init__(self,*a,**k):self._cfg=dict(k)
    def __getattr__(self,name):
        if name.startswith("__"):raise AttributeError(name)
        return mock.MagicMock()
class Var:
    def __init__(self,*a,value=None,**k):self.v=value
    def get(self):return self.v
    def set(self,v):self.v=v
    def trace_add(self,*a,**k):return "trace"
class TclError(Exception):pass
tk=types.ModuleType("tkinter")
for n in ("Frame","Canvas","Label","Button","Toplevel","Entry","Text","Scrollbar","Listbox","Checkbutton","Radiobutton","Menu","Menubutton","PanedWindow","LabelFrame","Scale","Spinbox","Misc","Tk"):
    setattr(tk,n,type(n,(Widget,),{}))
tk.StringVar=tk.IntVar=tk.DoubleVar=tk.BooleanVar=Var
tk.TclError=TclError
for c in ("N","S","E","W","NW","NE","SW","SE","CENTER","END","LEFT","RIGHT","TOP","BOTTOM","BOTH","X","Y","NSEW","HORIZONTAL","VERTICAL","NONE","WORD","DISABLED","NORMAL","ACTIVE"):setattr(tk,c,c.lower())
ttk=types.ModuleType("tkinter.ttk")
for n in ("Frame","Label","Button","Scale","Scrollbar","Combobox","Style","Entry","Progressbar","Treeview","Checkbutton","Notebook","Separator","Spinbox","Radiobutton","PanedWindow"):setattr(ttk,n,type(n,(Widget,),{}))
font=types.ModuleType("tkinter.font")
class Font(Widget):
    def measure(self,t):return 7*len(t)
    def metrics(self,*a):return 12
    def actual(self,*a,**k):return {}
font.Font=Font;font.families=lambda *a,**k:("Arial",);font.nametofont=lambda *a,**k:Font()
for n in ("filedialog","messagebox","simpledialog","colorchooser"):
    m=types.ModuleType("tkinter."+n);m.__getattr__=lambda name:mock.MagicMock();setattr(tk,n,m);sys.modules["tkinter."+n]=m
tk.ttk=ttk;tk.font=font
sys.modules.update({"tkinter":tk,"tkinter.ttk":ttk,"tkinter.font":font})
try:
    import PIL.ImageTk  # noqa
except Exception:
    sys.modules["PIL.ImageTk"]=mock.MagicMock()
