"""Local named channel presets and durable logo copies."""
from pathlib import Path
import copy
import hashlib
import io
import json
import os
import tempfile

from PIL import Image
from .workflow import atomic_json


def remember_logo(root, path):
    root = Path(root)/"logos"
    with Image.open(path) as input_image:
        im = input_image.convert("RGBA")
        im.thumbnail((2400,2400))
        buf = io.BytesIO()
        im.save(buf, format="PNG")
    data = buf.getvalue()
    root.mkdir(parents=True, exist_ok=True)
    dest = root/(hashlib.sha256(data).hexdigest()+".png")
    if not dest.exists():
        fd, name = tempfile.mkstemp(dir=root)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(data)
            os.replace(name,dest)
        finally:
            Path(name).unlink(missing_ok=True)
    return str(dest.resolve())


class Presets:
    def __init__(self, root):
        self.path = Path(root)/"presets.json"
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.is_file() else {"last":"","items":{}}

    def get(self,name):
        return copy.deepcopy(self.data["items"].get(name))

    def save(self,name,preset):
        name = str(name).strip()
        if not name:
            raise ValueError("Nhập tên preset kênh.")
        self.data["items"][name] = copy.deepcopy(preset)
        self.use(name)

    def use(self,name):
        if name not in self.data["items"]:
            return
        self.data["last"] = name
        atomic_json(self.path,self.data)
