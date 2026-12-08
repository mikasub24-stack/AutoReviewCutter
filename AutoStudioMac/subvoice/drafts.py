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


def register(source, companions=(), *, created=True):
    """Registration is explicit; a matching filename alone never permits a move."""
    if not source:
        return
    original = public_source(source)
    if not original.stem.endswith(SUFFIX) or original.suffix.lower() != ".srt":
        return
    try:
        previous = _record(original)
        if not created and not previous.get("files"):
            return
        paths = dict(previous.get("files", {}))
        for value in (str(original), *companions):
            if not value:
                continue
            path = Path(os.path.abspath(value))
            # Do not move files in different directories or unrelated extensions.
            if path.parent == original.parent and path.suffix.lower() in (".txt", ".srt"):
                sig = _digest(path)
                if sig:
                    paths[path.name] = sig
        # Do not grant authority to a pre-existing external file from its name.
        _write(_record_path(original), {"files": paths, "final": previous.get("final")})
    except (OSError, ValueError, TypeError) as exc:
        store.log("Không ghi được thông tin gom bản nháp: %s" % exc)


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
            _write(_record_path(original), job)
    except OSError as exc:
        store.log("Không ghi được thông tin bản dịch dở: %s" % exc)


def final_candidate(source, directory):
    original = public_source(source)
    job = _record(original)
    if not job.get("files"):
        return None
    previous = job.get("final") or {}
    stem = original.stem[:-len(SUFFIX)]
    for n in range(1, 1000):
        tail = "" if n == 1 else " (AutoStudio %d)" % n
        p = Path(directory) / (stem + " dịch xong" + tail + ".srt")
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
        if job.get("archive"):
            _write(_record_path(original), job)
            return
        if _digest(original) != files[original.name]:
            return  # User replaced or edited the OCR source; keep their files untouched.
        moving = []
        for name, expected in files.items():
            if Path(name).name != name:
                continue
            p = original.parent / name
            if p != final and _digest(p) == expected:
                moving.append(p)
        root = original.parent / FOLDER
        if root.is_symlink():
            return
        root.mkdir(exist_ok=True)
        archive = Path(tempfile.mkdtemp(prefix="phu-de-", dir=root))
        moved = []
        try:
            _write(archive / MARKER, {"source": original.name})
            for p in moving:
                target = archive / p.name
                p.rename(target)
                moved.append((p,target))
            job["archive"] = archive.name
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
