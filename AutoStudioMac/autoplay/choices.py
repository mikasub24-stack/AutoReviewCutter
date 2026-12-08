"""Translate UI choices into a job without sharing mutable tab settings or secrets."""
import copy
import hashlib
import os
import re
from functools import lru_cache
from pathlib import Path
from subvoice import apis, sites, slowvideo

PROFILE_KEYS=("mode","api_kind","site","access","custom_url","prompt")


def display_speed(raw, maximum=4.):
    speed=slowvideo.parse_speed(raw,None)
    if speed is None:
        raise ValueError("Nhập tốc độ video, ví dụ 0,90 hoặc 1,20.")
    if speed>maximum:
        raise ValueError("Lấy sub hỗ trợ nhanh hơn, nhưng xuất video trong Edit tối đa 4×. Chọn 0,10–4,00×.")
    return speed


def model_options(cfg,mode,key):
    if mode=="api":
        p=apis.profile(key)
        chosen=apis.resolve(key,(cfg.get("api") or {}).get(key))["model"]
        return chosen,list(dict.fromkeys([m for m in [chosen,*p.get("models",())] if m]))
    p=sites.get(key,cfg.get("custom_url",""))
    chosen=(cfg.get("site_models") or {}).get(key) or sites.DEFAULT_MODEL
    return chosen,list(dict.fromkeys([chosen,*sites.model_labels(p)]))


def profile_from_choices(cfg,mode,key,model,prompt):
    p={k:cfg[k] for k in PROFILE_KEYS if k in cfg}
    p["mode"]=mode
    p["api_kind" if mode=="api" else "site"]=key
    p["prompt"]=prompt
    p["model"]=str(model or "").strip()
    if not p["model"] and mode=="api":
        raise ValueError("Chọn hoặc nhập tên Model AI trước.")
    return p


def apply_translation_profile(cfg, profile):
    out=copy.deepcopy(cfg)
    out.update((k,profile[k]) for k in PROFILE_KEYS if k in profile)
    model=profile.get("model")
    if model:
        if out.get("mode")=="api":
            out.setdefault("api",{}).setdefault(out["api_kind"],{})["model"]=model
        else:
            out.setdefault("site_models",{})[out["site"]]=model
    return out


def translation_cache_label(label,prompt,model=""):
    key=hashlib.sha256((str(prompt)+"\0"+str(model)).encode("utf-8")).hexdigest()[:20]
    return "Autoplay:"+label+":"+key


def font_token(family,bundled):
    return "@"+family if family in bundled else system_font(family)


@lru_cache(maxsize=128)
def system_font(family):
    if os.name!="nt":return ""
    import winreg
    target=family.casefold()
    key=r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"
    roots=(winreg.HKEY_LOCAL_MACHINE,winreg.HKEY_CURRENT_USER)
    home=Path(os.environ.get("LOCALAPPDATA",""))/"Microsoft"/"Windows"/"Fonts"
    system=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
    for hive in roots:
        try:
            with winreg.OpenKey(hive,key) as fontkey:
                for i in range(winreg.QueryInfoKey(fontkey)[1]):
                    name,value,_=winreg.EnumValue(fontkey,i)
                    if target not in (n.strip().casefold() for n in re.sub(r"\s*\([^()]+\)\s*$","",name).split(" & ")):continue
                    item=Path(str(value))
                    f=item if item.is_absolute() else (home if hive==winreg.HKEY_CURRENT_USER else system)/item
                    if f.is_file() and f.suffix.lower() in (".ttf",".otf"):return str(f)
        except OSError:
            continue
    return ""


def ocr_drag_region(bounds,start,end):
    """Convert the drawn rectangle over the video, not the letterbox, to normalized coordinates."""
    x,y,w,h=bounds
    if w<=0 or h<=0:return None
    clip=lambda v,n:max(0.,min(1.,v/n))
    l,r=sorted((clip(start[0]-x,w),clip(end[0]-x,w)))
    t,b=sorted((clip(start[1]-y,h),clip(end[1]-y,h)))
    if (r-l)*w<12 or (b-t)*h<8:return None
    return tuple(round(v,4) for v in (l,t,r,b))
