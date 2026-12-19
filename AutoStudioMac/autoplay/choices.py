"""Translate UI choices into a job without sharing mutable tab settings or secrets."""
import copy
import hashlib
from edit_fonts import font_token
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


def follow_model_box(profile, mode, key, box):
    """Viec dang do giu model cu trong job. Neu nguoi dung da doi o Model (cung trang/API dich) thi dung model dang hien, khong dung model cu
    (trang doi danh sach model: '4 Hydrogen' bien mat thi Tiep tuc cu bao 'khong tim thay model'). Tra ve CHINH profile neu khong doi gi."""
    if not profile or not profile.get("mode") or mode != profile.get("mode"):
        return profile
    if key != (profile.get("api_kind") if mode == "api" else profile.get("site")):
        return profile
    model = str(box or "").strip()
    if not model or model == str(profile.get("model", "")).strip():
        return profile
    out = dict(profile)
    out["model"] = model
    return out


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


def ocr_drag_region(bounds,start,end):
    """Convert the drawn rectangle over the video, not the letterbox, to normalized coordinates."""
    x,y,w,h=bounds
    if w<=0 or h<=0:return None
    clip=lambda v,n:max(0.,min(1.,v/n))
    l,r=sorted((clip(start[0]-x,w),clip(end[0]-x,w)))
    t,b=sorted((clip(start[1]-y,h),clip(end[1]-y,h)))
    if (r-l)*w<12 or (b-t)*h<8:return None
    return tuple(round(v,4) for v in (l,t,r,b))
