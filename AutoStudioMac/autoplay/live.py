"""Khung xem chay theo cho dang lam (lay sub, dich, doc giong, xuat video). Khong goi Tk o day.

Cac buoc goi `LiveView.push(...)` tu luong nen bat ky; mot luong rieng lay MOI NHAT (bo cac muc cu), toi da mot khung moi `every` giay,
roi tra anh ve cho giao dien. Loi khi lay khung thi bo qua: xem truoc khong bao gio duoc lam hong viec dang chay."""
import io
import os
import subprocess
import tempfile
import threading
import time


def clock(seconds):
    s = int(max(0, seconds))
    return "%d:%02d:%02d" % (s // 3600, s % 3600 // 60, s % 60)


def source_frame(ff, video, t, width=960):
    from PIL import Image
    r = subprocess.run([ff, "-v", "error", "-nostdin", "-ss", "%.3f" % max(0.0, t), "-i", str(video), "-frames:v", "1",
                        "-vf", "scale=%d:-2" % width, "-f", "image2pipe", "-vcodec", "png", "pipe:1"],
                       capture_output=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if not r.stdout:
        return None
    with Image.open(io.BytesIO(r.stdout)) as im:
        return im.convert("RGB")


def export_frame(ff, project, t, width=960):
    """Khung hinh o giay `t` cua ban dang xuat: dung dung chuoi loc cua ban xuat (phu de, logo, che mo)."""
    from PIL import Image
    import edit_render
    with tempfile.TemporaryDirectory(prefix="autostudio_live_") as folder:
        path = os.path.join(folder, "live.jpg")
        edit_render.save_frame(ff, project, t, path)
        with Image.open(path) as im:
            im = im.convert("RGB")
            im.thumbnail((width, width))
            return im


class LiveView:
    def __init__(self, ffmpeg, video, deliver, every=1.5):
        self.ff, self.video, self.deliver, self.every = ffmpeg, video, deliver, every
        self.item = None
        self.closed = False
        self.wake = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def push(self, t, note, text="", project=None):
        """t: giay cua video nguon; neu co `project` thi t la giay cua ban xuat."""
        self.item = (float(t), str(note), str(text or ""), project)
        self.wake.set()

    def close(self):
        self.closed = True
        self.wake.set()

    def _run(self):
        while True:
            self.wake.wait()
            self.wake.clear()
            if self.closed:
                return
            item, self.item = self.item, None
            if item is None:
                continue
            t, note, text, project = item
            started = time.monotonic()
            try:
                image = export_frame(self.ff, project, t) if project else source_frame(self.ff, self.video, t)
            except Exception:
                image = None
            if self.closed:
                return
            if image is not None:
                self.deliver(dict(image=image, note="%s · %s" % (note, clock(t)), text=text, exact=project is not None))
            # May yeu / du an lon: lay khung cang lau thi cang thua ra, khong tranh CPU voi viec xuat.
            spent = time.monotonic() - started
            end = time.monotonic() + max(self.every - spent, spent * 2)
            while not self.closed and time.monotonic() < end:
                time.sleep(.1)
