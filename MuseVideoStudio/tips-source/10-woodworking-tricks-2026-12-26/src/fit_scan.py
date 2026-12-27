"""Refit the hand poses (posefit.py, posefit2.py) to the scanned hand; writes poses_scan.json."""
import os
import sys

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 0
OUT = sys.argv[2] if len(sys.argv) > 2 else "poses_scan.json"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def patched(name):
    src = open(os.path.join(HERE, name)).read()
    a = "h = Hand()\nops, _ = h.subdiv()\nS = np.eye(len(h.V))\nfor op in ops:\n    S = op(S)\nS = S.astype(np.float32)\n"
    if "h = Hand()" in src:
        assert a in src, name
        src = src.replace(a, "from scanhand import ScanHand\nh = ScanHand()\nS = np.eye(len(h.V), dtype=np.float32)\n")
    # the fingers must rest on the tool, not hover over it
    src = src.replace("r.append((d[k] - R_PEN) * w)", "r.append((d[k] - R_PEN) * w * 2.2)")
    src = src.replace("r.append((np.linalg.norm(d - axis * (d @ axis)) - R_H) * w)",
                      "r.append((np.linalg.norm(d - axis * (d @ axis)) - R_H) * w * 1.8)")
    src = src.replace("def solve(res, z0, lo, hi, trials=5, seed=1):", "def solve(res, z0, lo, hi, trials=6, seed=SEED):")
    return src.replace("SEED", str(SEED)).replace('"poses.json"', '"%s"' % OUT)


g = {"__name__": "__main__", "__file__": os.path.join(HERE, "posefit.py")}
sys.argv = ["posefit.py", str(SEED)]
exec(compile(patched("posefit.py"), "posefit.py", "exec"), g)

second = patched("posefit2.py")
pre = 'exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "posefit.py")).read().split("def seg_dist")[0])'
assert pre in second
second = second.replace(pre, 'exec(patched("posefit.py").split("def seg_dist")[0])')
exec(compile(second, "posefit2.py", "exec"), {"__name__": "__main__", "__file__": os.path.join(HERE, "posefit2.py"),
                                              "patched": patched})
