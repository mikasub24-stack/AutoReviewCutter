# -*- coding: utf-8 -*-
"""Tiến độ tải / cài cho thanh tiến trình (không cần Tk): đọc từng dòng pip (--progress-bar raw) và thư viện tải model (huggingface_hub) in ra."""
import re, urllib.parse

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
PIP_FILE = re.compile(r"^(?:Downloading|Resuming download) (\S+)")
PIP_RAW = re.compile(r"^Progress (\d+) of (\d+)$")
# "update/model.safetensors: reconstructing file:  45%|###  |  111MB /  248MB" hoặc "model.safetensors:  45%|###  | 111M/248M [...]"
HUB_PCT = re.compile(r"^(.*?)(\d{1,3})%\|[^|]*\|\s*([\d.]+)\s*([kMG]?)B?\s*/\s*([\d.]+)\s*([MG])B?")
# "update/model.safetensors: downloading bytes:  |  213MB, 17.7MB/s": kho xet đang tải thì chỉ dòng này nhích, dòng trên đứng ở 0%
HUB_NET = re.compile(r"^(.*?)downloading bytes:[^|]*\|\s*([\d.]+)\s*([kMG]?)B")
OTHER_BAR = re.compile(r"\d+%\||downloading bytes|reconstructing file")
MB = {"": 1e-6, "k": 1e-3, "M": 1.0, "G": 1e3}


def _short(name):
    return name.split(":")[0].strip().rsplit("/", 1)[-1] or "model"


def _show(name, done, total):
    if total <= 0:
        return None, "Đang tải %s: %d MB" % (name, done)
    pct = max(0, min(100, int(100 * done / total)))
    return pct, "Đang tải %s: %d%% · %d / %d MB" % (name, pct, done, total)


class Reader:
    """Mỗi lần tải / cài dùng một đối tượng."""

    def __init__(self):
        self.pip = "thư viện"
        self.total, self.done = {}, {}               # tệp model -> MB

    def _hub(self, name, done, finished=False):
        total = self.total[name]
        done = max(min(done, total), self.done.get(name, 0.0))
        self.done[name] = done
        pct, text = _show(name, done, total)
        if not finished and pct == 100:              # tải đủ byte nhưng còn ghép tệp
            pct = 99
            text = "Đang tải %s: 99%% · %d / %d MB" % (name, done, total)
        return pct, text

    def feed(self, line):
        """-> (có ghi dòng này vào khung log không, None hoặc (phần trăm, dòng trạng thái); phần trăm None = bước không đo được)."""
        s = ANSI.sub("", line).strip()
        m = PIP_RAW.match(s)
        if m:
            return False, _show(self.pip, int(m.group(1)) / 1e6, int(m.group(2)) / 1e6)
        m = HUB_PCT.match(s)
        if m:
            name = _short(m.group(1))
            self.total[name] = float(m.group(5)) * MB[m.group(6)]
            if int(m.group(2)) >= 100:
                return False, self._hub(name, self.total[name], finished=True)
            return False, self._hub(name, float(m.group(3)) * MB[m.group(4)])
        m = HUB_NET.match(s)
        if m:
            name = _short(m.group(1))
            return False, self._hub(name, float(m.group(2)) * MB[m.group(3)]) if name in self.total else None
        if OTHER_BAR.search(s):
            return False, None
        m = PIP_FILE.match(s)
        if m:
            self.pip = urllib.parse.unquote(m.group(1)).rsplit("/", 1)[-1].split("-")[0] or "thư viện"
            return True, None
        if s.startswith("Installing collected packages"):
            return True, (None, "Đã tải xong, đang cài đặt (vài phút, đừng đóng app)")
        if s.startswith("Successfully installed"):
            return True, (None, "Đang chuẩn bị bước tiếp theo")
        if s.startswith("Đọc thử"):
            return True, (None, s.rstrip("…"))
        return True, None
