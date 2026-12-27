# -*- coding: utf-8 -*-
"""Ten tep ngan theo BAI dang lam (anh khung hinh, video xuat, phu de) thay vi theo gio: moi bai mot ma rieng n1, n2, n3…, khong dung lai;
anh trong bai danh so n1_01, n1_02… Khong dung tkinter."""
import json
import re
from pathlib import Path


def videos_of(project):
    """Video goc tren hang chinh (clip phat nguoc lay video goc)."""
    out = []
    for clip in (project or {}).get("clips", []):
        path = clip.get("rev_of") or clip.get("path")
        if path and not clip.get("gap") and str(path) not in out:
            out.append(str(path))
    return out


def _load(registry):
    try:
        data = json.loads(Path(registry).read_text(encoding="utf-8"))
        items = [dict(code=int(x["code"]), pid=str(x["pid"]), videos=[str(v) for v in x["videos"]]) for x in data["items"]]
        return dict(next=max([int(data["next"])] + [x["code"] + 1 for x in items]), items=items)
    except Exception:
        return dict(next=1, items=[])


def piece_code(registry, pid, project):
    """Ma cua bai (luu trong `registry`). Cung bai = cung du an va con it nhat mot video cu; thay het video la sang bai moi."""
    videos = videos_of(project)
    data = _load(registry)
    item = next((x for x in reversed(data["items"]) if x["pid"] == pid and (not videos or set(x["videos"]) & set(videos))), None)
    if item is None:
        item = dict(code=data["next"], pid=pid, videos=[])
        data["next"] += 1
        data["items"].append(item)
    item["videos"] += [v for v in videos if v not in item["videos"]]
    try:
        Path(registry).parent.mkdir(parents=True, exist_ok=True)
        Path(registry).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return "n%d" % item["code"]


def next_numbered(folder, name, exts=(".png", ".jpg")):
    """«n1_01», «n1_02»…: so ke tiep sau so lon nhat da co trong thu muc."""
    pattern = re.compile(re.escape(name) + r"_(\d+)$", re.IGNORECASE)
    top = 0
    try:
        for path in Path(folder).iterdir():
            found = pattern.match(path.stem) if path.suffix.lower() in exts else None
            if found:
                top = max(top, int(found.group(1)))
    except OSError:
        pass
    return "%s_%02d" % (name, top + 1)


def free_name(folder, name, ext):
    """«n1», neu da co thi «n1_2», «n1_3»… (khong ghi de ban xuat truoc)."""
    folder = Path(folder)
    candidate, number = name, 1
    while (folder / (candidate + "." + ext.lstrip("."))).exists():
        number += 1
        candidate = "%s_%d" % (name, number)
    return candidate
