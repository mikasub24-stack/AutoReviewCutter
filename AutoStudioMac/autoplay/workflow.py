"""Checkpointed workflow for the Windows one-click video tab.

Stage adapters own provider prompts, editor integration and cancellation.
This module neither uploads files nor writes to the source video/subtitles.
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import tempfile
from pathlib import Path
from uuid import uuid4

STAGES = ("extract", "fill", "translate", "dub", "edit", "render")


def atomic_json(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix="."+path.name+".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def file_stamp(path):
    p = Path(path).resolve()
    s = p.stat()
    if not p.is_file() or not s.st_size:
        raise ValueError("Tệp trống hoặc không đọc được: "+p.name)
    return [str(p), s.st_size, s.st_mtime_ns]


class Workflow:
    """One job per folder. A completed stage is never rerun to retry a later one."""
    def __init__(self, folder, state):
        self.folder = Path(folder)
        self.state = state

    @classmethod
    def create(cls, root, video, preset, subtitle=None, translated=False):
        p = Path(root) / uuid4().hex
        obj = cls(p, {"version": 1, "source": file_stamp(video), "preset": copy.deepcopy(preset),
                      "steps": {}, "approved": False})
        if translated and subtitle is None:
            raise ValueError("Chọn tệp SRT đã dịch.")
        if subtitle is None:
            obj.save()
        else:
            # Track a private snapshot, so resume never rereads or modifies the user's SRT.
            import srtio
            from subvoice.srtio import has_cjk

            obj.state["preset"]["fill"] = False
            obj.state["input_srt"] = "translated" if translated else "original"
            if file_stamp(subtitle)[0] == obj.state["source"][0]:
                raise ValueError("Chọn tệp SRT, không chọn video.")
            p.mkdir(parents=True)
            target = p / ("đã-dịch.srt" if translated else "gốc-nhập.srt")
            try:
                shutil.copyfile(subtitle, target)
                cues = srtio.load_srt(target)
                if not cues or any(not c["text"].strip() or c["end"] <= c["start"] for c in cues):
                    raise ValueError("SRT trống, có câu rỗng hoặc mốc giờ không hợp lệ.")
                if translated and any(has_cjk(c["text"]) for c in cues):
                    raise ValueError("SRT còn chữ Trung. Chọn «Có SRT gốc» để dịch trước.")
                step = "translate" if translated else "extract"
                obj.state["steps"][step] = file_stamp(target)
                obj.save()
            except Exception:
                target.unlink(missing_ok=True)
                p.rmdir()
                raise
        return obj

    @classmethod
    def load(cls, folder):
        p = Path(folder)
        data = json.loads((p/"workflow.json").read_text(encoding="utf-8"))
        if data.get("version") != 1:
            raise ValueError("Không đọc được phiên bản tác vụ này.")
        return cls(p, data)

    def save(self):
        atomic_json(self.folder/"workflow.json", self.state)

    def approve(self, draft=None):
        if "edit" not in self.state["steps"] or "render" in self.state["steps"]:
            raise ValueError("Chưa có bản dựng chờ xuất.")
        if draft is not None:
            # The review UI saves to a separate draft, not the input video.
            self.state["steps"]["edit"] = file_stamp(draft)
        self.state["approved"] = True
        self.save()

    def stages(self):
        return tuple(step for step in STAGES
                     if (step != "extract" or self.state.get("input_srt") != "translated")
                     and (step != "fill" or self.state["preset"].get("fill")))

    def restored_candidate(self):
        """Only accept a same-path/same-size restore; old jobs have no source hash."""
        old = self.state["source"]
        current = file_stamp(old[0])
        if current == old:
            return None
        if current[:2] != old[:2]:
            raise ValueError(
                "File tải lại không cùng đường dẫn hoặc dung lượng với file cũ "
                f"(gốc {old[1]:,} byte; hiện tại {current[1]:,} byte). "
                "Chưa dùng lại project để tránh lệch hình và tiếng."
            )
        return current

    def accept_restored_source(self, checked):
        if checked is None or checked != self.restored_candidate():
            raise ValueError("Video đã thay đổi trong lúc kiểm tra, chưa nối lại.")
        old = self.state["source"]
        self.state["source"] = checked
        try:
            self.save()
        except Exception:
            self.state["source"] = old
            raise

    def run(self, adapters, cancel, notify=lambda stage: None):
        source = self.state["source"]
        if file_stamp(source[0]) != source:
            raise ValueError("Video gốc đã đổi. Tạo tác vụ mới để không dùng nhầm phụ đề.")
        previous = source[0]
        for stage in self.stages():
            if cancel.is_set():
                return "stopped", previous
            saved = self.state["steps"].get(stage)
            if saved:
                if file_stamp(saved[0]) != saved:
                    raise ValueError("Tệp của bước %s đã đổi: %s" % (stage, Path(saved[0]).name))
                previous = saved[0]
                continue
            if stage == "render" and self.state["preset"].get("review") and not self.state["approved"]:
                return "review", previous
            notify(stage)
            output = adapters[stage](self, previous, cancel)
            if cancel.is_set():
                return "stopped", previous
            result = file_stamp(output)
            if result[0] == source[0]:
                raise ValueError("Không được ghi vào video gốc.")
            # Fill may return the original SRT when there is nothing to add.
            if stage in ("extract", "translate", "dub", "edit"):
                if not Path(result[0]).is_relative_to(self.folder.resolve()):
                    raise ValueError("Bước %s cần lưu vào thư mục riêng của tác vụ." % stage)
            self.state["steps"][stage] = result
            self.save()
            previous = result[0]
        return "done", previous
