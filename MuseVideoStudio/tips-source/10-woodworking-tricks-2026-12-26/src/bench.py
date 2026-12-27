import sys, os, time, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scene import render
mod = importlib.import_module(sys.argv[1]); sc = mod.build()
for t in (16.0, 37.0, 49.0):
    objs, cam, ov = sc.frame(t)
    tt = time.time(); render(objs, cam, sc.light); a = time.time() - tt
    tt = time.time(); render(objs, cam, sc.light); b = time.time() - tt
    print(t, round(a, 2), round(b, 2), sum(len(m.P) for m in objs if m is not None))
