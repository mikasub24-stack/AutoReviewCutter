"""Translate an automatic layout preset into native AutoStudio Edit layers."""
from __future__ import annotations

import copy
from pathlib import Path

from PIL import Image

import edit_render as core


def apply_layout(draft, layout):
    """Input draft unchanged. Cover, then logo, then subtitle in the native renderer."""
    p = copy.deepcopy(draft)
    duration = core.base_length(p)
    if duration <= 0:
        raise ValueError("Bản dựng chưa có video.")
    w, h = core.SIZES[p["size"]]
    additions = []
    for mask in layout.get("masks", ()) if layout.get("mask_on", True) else ():
        additions.append(dict(kind="blur", start=0., end=duration,
            x=core.clamp(mask["x"],0,1), y=core.clamp(mask["y"],0,1),
            w=core.clamp(mask["w"],.02,1), h=core.clamp(mask["h"],.02,1),
            strength=core.clamp(mask.get("strength",16),1,35)))
    logo = layout.get("logo")
    if logo:
        path = Path(logo["path"]).resolve(strict=True)
        with Image.open(path) as im:
            iw, ih = im.size
            im.verify()
        width = core.clamp(logo.get("w",.2),.02,1)
        height = width*w*ih/(h*iw)
        if height > 1:
            width /= height
            height = 1.
        additions.append(dict(kind="image", path=str(path), start=0., end=duration,
            x=core.clamp(logo["x"],0,1),y=core.clamp(logo["y"],0,1),
            w=width,h=max(.02,height),opacity=core.clamp(logo.get("opacity",100),10,100)))
    caption = layout.get("caption", {})
    keys = ("font","font_file","look","size","x","y","bg_round","bg_width","bg_pad","outline_1080",
            "opacity","anim_in","anim_loop","anim_out")
    for layer in p["layers"]:
        if core.is_sub_line(layer):
            layer.update((key,caption[key]) for key in keys if key in caption)
    p["layers"] = additions + p["layers"]
    return p
