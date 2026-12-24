# -*- coding: utf-8 -*-
"""🎙 Ghi am giong (kieu CapCut «Ghi âm»): ffmpeg doc micro (Windows dshow / macOS avfoundation / Linux pulse) ghi WAV 48 kHz mono,
dung bang cach gui «q» (ffmpeg dong file dung chuan). Danh sach micro lay tu `-list_devices`."""
import re, subprocess, sys, time
from pathlib import Path

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def backend():
    if sys.platform.startswith("win"):
        return "dshow"
    if sys.platform == "darwin":
        return "avfoundation"
    return "pulse"


def parse_devices(text, kind=None):
    """Ten micro tu loi ra `-list_devices` cua ffmpeg (ca kieu dshow moi «"Ten" (audio)», kieu cu co dong tieu de, va avfoundation «[0] Ten»)."""
    kind = kind or backend()
    out = []
    if kind == "dshow":
        section = None
        for ln in text.splitlines():
            if "DirectShow audio devices" in ln:
                section = "audio"; continue
            if "DirectShow video devices" in ln:
                section = "video"; continue
            if "Alternative name" in ln:
                continue
            m = re.search(r'"([^"]+)"\s*\((audio|video|none)[^)]*\)', ln)
            if m:
                if m.group(2) == "audio":
                    out.append(m.group(1))
                continue
            m = re.search(r'\]\s+"([^"]+)"\s*$', ln)
            if m and section == "audio":
                out.append(m.group(1))
    elif kind == "avfoundation":
        section = None
        for ln in text.splitlines():
            if "audio devices" in ln:
                section = "audio"; continue
            if "video devices" in ln:
                section = "video"; continue
            m = re.search(r"\]\s+\[(\d+)\]\s+(.+?)\s*$", ln)
            if m and section == "audio":
                out.append("%s: %s" % (m.group(1), m.group(2)))
    else:
        out = ["default"]
    seen = []
    for d in out:
        if d not in seen:
            seen.append(d)
    return seen


def list_devices(ff):
    kind = backend()
    if kind == "pulse":
        return ["default"]
    args = [str(ff), "-hide_banner", "-list_devices", "true", "-f", kind, "-i", "dummy" if kind == "dshow" else ""]
    try:
        r = subprocess.run(args, capture_output=True, timeout=15, creationflags=NOWIN, stdin=subprocess.DEVNULL)
    except Exception:
        return []
    return parse_devices((r.stderr or b"").decode("utf-8", "replace"), kind)


def input_args(device, kind=None):
    kind = kind or backend()
    if kind == "dshow":
        return ["-f", "dshow", "-audio_buffer_size", "50", "-i", "audio=" + device]
    if kind == "avfoundation":
        return ["-f", "avfoundation", "-i", ":" + str(device).split(":")[0]]
    return ["-f", "pulse", "-i", device or "default"]


class Recorder:
    """Ghi mot file: start() roi stop() (tra ve so giay da ghi)."""

    def __init__(self, ff, device, dest):
        self.ff, self.device, self.dest = str(ff), device, Path(dest)
        self.proc = None
        self.t0 = None

    def start(self):
        cmd = [self.ff, "-hide_banner", "-nostats", "-loglevel", "error", "-y"] + input_args(self.device) + \
              ["-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(self.dest)]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=NOWIN)
        self.t0 = time.time()
        time.sleep(.4)
        if self.proc.poll() is not None:
            err = (self.proc.stderr.read() or b"").decode("utf-8", "replace").strip()
            raise ValueError("Không mở được micro: " + (err.splitlines()[-1] if err else "không rõ lỗi"))
        return self

    def elapsed(self):
        return time.time() - self.t0 if self.t0 else 0.

    def stop(self):
        if self.proc is None:
            return 0.
        try:
            self.proc.stdin.write(b"q"); self.proc.stdin.flush()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.proc = None
        return self.elapsed()
