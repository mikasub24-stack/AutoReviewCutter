"""Archive only unchanged files explicitly written by the OCR/ASR job."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

from . import store

FOLDER = "Nháp phụ đề AutoStudio"
SUFFIX = " (đã bù)"
MARKER = ".autostudio-srt.json"


def _digest(p):
    if p.is_symlink() or not p.is_file():
        return None
    digest = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".draft-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def public_source(source):
    path = Path(os.path.abspath(source))
    if path.parent.parent.name == FOLDER:
        try:
            mark = json.loads((path.parent / MARKER).read_text(encoding="utf-8"))
            if mark.get("source") == path.name:
                return path.parent.parent.parent / path.name
        except (OSError, ValueError, TypeError, AttributeError):
            pass
    return path


def _record_path(source):
    key = hashlib.sha256(os.path.normcase(str(source)).encode("utf-8")).hexdigest()
    return Path(store.DATA) / "ocr_draft_jobs" / (key + ".json")


def _record(source):
    try:
        return json.loads(_record_path(source).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def available_source(source):
    path = Path(source)
    if path.is_file():
        return str(path)
    original = public_source(source)
    archive = _record(original).get("archive")
    if archive:
        candidate = original.parent / FOLDER / Path(archive).name / original.name
        if candidate.is_file() and not candidate.is_symlink():
            return str(candidate)
    return str(path)


def create_workspace(source, report):
    source, report = Path(os.path.abspath(source)), Path(os.path.abspath(report))
    try:
        root = source.parent / FOLDER
        if root.is_symlink():
            return str(source), str(report)
        root.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix="phu-de-", dir=root))
        _write(directory / MARKER, {"source": source.name})
        return str(directory / source.name), str(directory / report.name)
    except OSError as exc:
        store.log("Không mở được thư mục nháp OCR: %s" % exc)
        return str(source), str(report)


def register(source, companions=(), *, created=True, input_source=None):
    """Record working OCR output, never the raw SRT or a user-provided source."""
    if not source:
        return
    current = Path(os.path.abspath(source))
    original = public_source(current)
    if not original.stem.endswith(SUFFIX) or original.suffix.lower() != ".srt":
        return
    try:
        previous = _record(original)
        if not created and not previous.get("files"):
            return
        paths = {name:sig for name,sig in previous.get("files", {}).items()
                 if _move_allowed(name,original)}
        sig = _digest(current)
        if not sig:
            return
        paths[original.name] = sig
        for value in companions:
            if not value:
                continue
            path = Path(os.path.abspath(value))
            if path.parent == original.parent and path.suffix.lower() == ".txt" and _move_allowed(path.name,original):
                sig = _digest(path)
                if sig:
                    paths[path.name] = sig
        job = {"files": paths, "final": previous.get("final"), "partial": previous.get("partial")}
        if input_source:
            raw = Path(os.path.abspath(input_source))
            if raw.parent == original.parent and raw.stem + SUFFIX == original.stem:
                raw_sig = _digest(raw)
                if raw_sig:
                    job["input_sha"] = raw_sig
        if current != original:
            job["archive"] = current.parent.name
        _write(_record_path(original), job)
    except (OSError, ValueError, TypeError) as exc:
        store.log("Không ghi được thông tin nháp OCR: %s" % exc)


def _move_allowed(name, original):
    return Path(name).name == name and (name == original.name or
        name.endswith((" dịch dở.srt", " còn lại.srt", " - câu bù.txt", ".kiểm tra sub.txt")))


def working_for_raw(source):
    """Link only the exact unmodified SRT chosen by the user to its OCR working copy."""
    raw = Path(os.path.abspath(source))
    if raw.suffix.lower() != ".srt" or raw.stem.endswith(SUFFIX):
        return None
    filled = raw.with_name(raw.stem + SUFFIX + ".srt")
    job = _record(filled)
    sig = job.get("input_sha")
    if not sig:
        return None
    try:
        if _digest(raw) != sig:
            return None
        output = Path(available_source(filled))
        if output.is_file() and _digest(output) == (job.get("files") or {}).get(filled.name):
            return str(output)
    except OSError:
        pass
    return None


def report_beside_work(source, report):
    path = Path(source)
    return str(path.parent / Path(report).name) if public_source(path) != path.absolute() else report


def report_for_raw(source, report):
    raw = Path(source).absolute()
    filled = raw.with_name(raw.stem + SUFFIX + ".srt")
    candidate = Path(available_source(filled))
    if candidate != filled and candidate.is_file():
        report_file = candidate.parent / Path(report).name
        if report_file.is_file():
            return str(report_file)
    return report


def managed(source):
    return bool(_record(public_source(source)).get("files"))


def remember_partial(source, output, created):
    if not output:
        return
    p = Path(os.path.abspath(output))
    original = public_source(source)
    if p.parent != original.parent or p.suffix.lower() != ".srt":
        return
    if not p.stem.endswith((" dịch dở", " còn lại")):
        return
    job = _record(original)
    files = job.get("files") or {}
    if not files or not (created or p.name in files):
        return
    try:
        sig = _digest(p)
        if sig:
            files[p.name] = sig
            if p.stem.endswith(" dịch dở"):
                job["partial"] = {"path":str(p),"sha":sig}
            _write(_record_path(original), job)
    except OSError as exc:
        store.log("Không ghi được thông tin bản dịch dở: %s" % exc)


def final_candidate(source, directory, complete=True):
    original = public_source(source)
    job = _record(original)
    if not job.get("files"):
        return None
    previous = job.get("final" if complete else "partial") or {}
    stem = original.stem[:-len(SUFFIX)]
    for n in range(1, 1000):
        tail = "" if n == 1 else " (AutoStudio %d)" % n
        p = Path(directory) / (stem + tail + (" dịch xong.srt" if complete else " dịch dở.srt"))
        if not p.exists() and not p.is_symlink():
            return str(p)
        if previous.get("path") == str(p):
            try:
                if _digest(p) == previous.get("sha"):
                    return str(p)
            except OSError:
                pass
    return None


def after_complete(source, destination):
    """After a complete SRT is written, move draft copies to a recoverable folder."""
    original = public_source(source)
    job = _record(original)
    files = job.get("files") or {}
    if original.name not in files:
        return
    final = Path(os.path.abspath(destination))
    try:
        sig = _digest(final)
        if not sig:
            return
        job["final"] = {"path": str(final), "sha": sig}
        work = Path(available_source(original))
        if _digest(work) != files[original.name]:
            return
        moving = []
        for name, expected in files.items():
            if not _move_allowed(name,original):
                continue
            p = original.parent / name
            if p != final and _digest(p) == expected:
                moving.append(p)
        if not moving:
            _write(_record_path(original), job)
            return
        root = original.parent / FOLDER
        if root.is_symlink():
            return
        root.mkdir(exist_ok=True)
        archive = work.parent if work != original else Path(tempfile.mkdtemp(prefix="phu-de-", dir=root))
        moved = []
        try:
            _write(archive / MARKER, {"source": original.name})
            for p in moving:
                target = archive / p.name
                if target.exists():
                    fd, spare = tempfile.mkstemp(prefix="ban-cu-", suffix="-"+p.name, dir=archive)
                    os.close(fd)
                    target = Path(spare)
                    os.replace(p,target)
                else:
                    p.rename(target)
                moved.append((p,target))
            job["archive"] = archive.name
            job.pop("partial",None)
            _write(_record_path(original), job)
        except OSError:
            # If a file is locked, recover whatever can safely be restored. Never overwrite.
            for p,target in reversed(moved):
                if not p.exists():
                    try:
                        target.rename(p)
                    except OSError:
                        pass
            raise
    except (OSError, ValueError, TypeError) as exc:
        store.log("Không gom được một số bản nháp OCR; bản dịch vẫn đã lưu: %s" % exc)
