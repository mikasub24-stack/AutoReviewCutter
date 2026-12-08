"""Safely recycle only a completed AutoStudio job's working folder."""
import os
from pathlib import Path
import re
import stat
import subprocess

from .workflow import atomic_json, file_stamp


def recycle_windows(folder):
    if os.name != "nt":
        raise OSError("Tự dọn project chỉ hỗ trợ Thùng rác Windows.")
    # Use the Windows desktop recycle API, not a recursive permanent delete.
    # The path is data through the environment, never PowerShell source.
    script = ("$ErrorActionPreference='Stop'; Add-Type -AssemblyName Microsoft.VisualBasic; "
              "[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory("
              "$env:AUTOSTUDIO_RECYCLE_JOB, [Microsoft.VisualBasic.FileIO.UIOption]::OnlyErrorDialogs, "
              "[Microsoft.VisualBasic.FileIO.RecycleOption]::SendToRecycleBin, "
              "[Microsoft.VisualBasic.FileIO.UICancelOption]::ThrowException)")
    host = Path(os.environ["SystemRoot"])/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    subprocess.run([str(host),"-NoProfile","-NonInteractive","-Command",script],check=True,timeout=90,
                   creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),
                   env=dict(os.environ,AUTOSTUDIO_RECYCLE_JOB=str(folder)))


def cleanup_completed(root, job, recycle=recycle_windows):
    from subvoice.hardfill import REPORT_DIR
    root=Path(root).resolve()
    raw=job.folder
    folder=raw.resolve()
    # Windows TEMP and home paths can be expressed with 8.3 aliases. Compare
    # canonical parents, while refusing junctions/symlinks at the job itself.
    jobs=root/"jobs"
    if (jobs.resolve()!=jobs or raw.parent.resolve()!=jobs or folder.parent!=jobs
            or folder.name!=raw.name or not re.fullmatch(r"[0-9a-f]{32}",folder.name)
            or not folder.is_dir() or raw.is_symlink()
            or getattr(raw.lstat(),"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0x400)):
        raise ValueError("Không xác định được thư mục project tạm hợp lệ.")
    stamp=job.state["steps"].get("render")
    if not stamp or file_stamp(stamp[0])!=stamp:
        raise ValueError("Chưa có MP4 xuất thành công hoặc file xuất đã bị thay đổi.")
    out=Path(stamp[0]).resolve()
    source=Path(job.state["source"][0]).resolve()
    if out==source or out.suffix.lower()!=".mp4" or out.is_relative_to(folder) or source.is_relative_to(folder):
        raise ValueError("Giữ project vì video gốc hoặc video đã xuất không nằm ngoài project.")
    old_report=next(iter(sorted((folder/REPORT_DIR).glob("* - câu bù.txt"))),None)
    report=""
    if old_report is not None:
        if not old_report.resolve().is_relative_to(folder):
            raise ValueError("Không lưu được báo cáo bù ngoài project.")
        report_folder=out.parent/REPORT_DIR
        if report_folder.resolve().is_relative_to(folder):
            raise ValueError("Thư mục báo cáo không được nằm trong project.")
        report_folder.mkdir(exist_ok=True)
        dest=report_folder/(out.stem+" - câu bù.txt")
        data=old_report.read_bytes()
        if dest.is_symlink():
            raise ValueError("Đường dẫn báo cáo không hợp lệ.")
        try:
            with dest.open("xb") as f:
                f.write(data)
        except FileExistsError:
            if dest.read_bytes()!=data:
                raise ValueError("Đã có báo cáo khác trùng tên, giữ lại thư mục project.")
        report=str(dest)
    summary={"folder":folder.name,"exported":str(out),"report":report}
    # Store the output/report location before relinquishing the job metadata.
    atomic_json(root/"last_job.json",summary)
    recycle(folder)
    if folder.exists():
        raise OSError("Windows chưa chuyển thư mục project vào Thùng rác.")
    return summary
