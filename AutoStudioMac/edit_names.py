# -*- coding: utf-8 -*-
"""Ten tep theo BAI dang lam (anh khung hinh, video xuat, phu de) thay vi theo gio: cung bai thi nam canh nhau, danh so tang dan.
Khong dung tkinter."""
import re
from pathlib import Path

import edit_projects


def safe(text, limit=60):
    """Chu dung lam ten tep duoc tren Windows / macOS."""
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", str(text or ""))
    return " ".join(name.split()).strip(" .")[:limit].strip(" .")


def piece_name(project_name, project):
    """Ten bai: ten du an neu ban da dat ten rieng, khong thi ten video dau tien cua ban dung, cuoi cung moi la «Du an N»."""
    own = safe(project_name)
    if own and not re.fullmatch(re.escape(edit_projects.BASE) + r"( \d+)?", own):
        return own
    for clip in (project or {}).get("clips", []):
        if not clip.get("gap") and clip.get("path"):
            stem = safe(Path(clip.get("rev_of") or clip["path"]).stem)          # clip phat nguoc: lay ten video goc
            if stem:
                return stem
    return own or "Video"


def next_numbered(folder, name, exts=(".png", ".jpg")):
    """«bai_01», «bai_02»…: so ke tiep sau so lon nhat da co trong thu muc."""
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
    """«bai», neu da co thi «bai_2», «bai_3»… (khong ghi de ban xuat truoc)."""
    folder = Path(folder)
    candidate, number = name, 1
    while (folder / (candidate + "." + ext.lstrip("."))).exists():
        number += 1
        candidate = "%s_%d" % (name, number)
    return candidate
