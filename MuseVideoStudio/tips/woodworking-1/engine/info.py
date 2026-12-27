"""Muse: số khung của từng đoạn, để app tính tiến độ và cắt tiếng cho Shorts.
python info.py long  -> {"fps", "chunk", "segs": [[tên, số khung], ...]}
python info.py short tipNN ... -> {"shorts": {tipNN: {"frames", "start"}}}
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if __name__ == "__main__":
    if sys.argv[1] == "short":
        os.environ["VERTICAL"] = "1"
        import farm, shorts
        out = {name: {"frames": shorts.nframes(name), "start": shorts.SHORTS[name]["start"]} for name in sys.argv[2:]}
        print(json.dumps({"shorts": out}), flush=True)
    else:
        import farm
        print(json.dumps({"fps": farm.FPS, "chunk": farm.CHUNK, "segs": [[s, farm.nframes(s)] for s in farm.SEGS]}), flush=True)
