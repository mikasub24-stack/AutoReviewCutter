# -*- coding: utf-8 -*-
"""HIEU UNG LAM MO (blur) de che sub cu: danh sach de chon, do manh, HOC hieu ung «Mo» ma nguoi dung da tu gan trong CapCut, va du an nho de CapCut TAI hieu ung.
Khong dung tkinter. Hieu ung theo pycapcut chi dung khi ma hieu ung khop ban CapCut dang cai; hieu ung HOC tu project that cua nguoi dung luon dung may do."""
import copy, json, os, re, time

DEFAULT_KEY = "模糊"
# (khoa = ten thanh vien enum trong pycapcut, nhan hien cho nguoi dung, ghi chu)
CATALOG = [
    ("模糊", "Mờ — cơ bản (模糊)", "«Mờ» thường dùng nhất, nên chọn cái này trước"),
    ("失焦", "Mất nét (失焦)", "mờ như lệch tiêu cự"),
    ("虚化", "Mờ ảo (虚化)", "mờ mềm, có lệch tâm"),
    ("纵向模糊", "Mờ dọc (纵向模糊)", "chỉ mờ theo chiều dọc"),
    ("斜向模糊", "Mờ chéo (斜向模糊)", "mờ theo đường chéo"),
    ("动感模糊", "Mờ chuyển động (动感模糊)", "mờ như vệt chuyển động"),
    ("局部模糊", "Mờ cục bộ (局部模糊)", "hiệu ứng nhân vật, mờ một phần"),
]
NAME_HIT = ("mờ", "blur", "模糊", "虚化", "失焦", "defocus", "mất nét", "bokeh")
DEFAULT_LEVEL = 80


def _norm(s):
    return str(s or "").strip().lower()


def label_of(key):
    for k, lab, _ in CATALOG:
        if k == key:
            return lab
    return str(key or "")


def member(cc, key):
    """Thanh vien enum hieu ung theo ten (VideoSceneEffectType roi VideoCharacterEffectType) | None."""
    for en in ("VideoSceneEffectType", "VideoCharacterEffectType"):
        E = getattr(cc, en, None)
        if E is None:
            continue
        fn = getattr(E, "from_name", None)
        if fn is not None:
            try:
                m = fn(key)
                if m is not None:
                    return m
            except Exception:                                  # noqa
                pass
        try:
            for m in E:
                if getattr(m, "name", None) == key:
                    return m
        except TypeError:
            pass
    return None


def available(cc):
    """Cac hieu ung trong CATALOG ma ban pycapcut dang cai CO -> [(khoa, nhan, ghi chu)]."""
    return [(k, lab, note) for k, lab, note in CATALOG if member(cc, k) is not None]


def level_params(m, level):
    """Danh sach tham so (0..100) cho add_effect: dat do manh vao tham so 'blur' (hoac 'intensity'); None = de mac dinh."""
    try:
        names = [p.name for p in m.value.params]
    except Exception:                                          # noqa
        return None
    for key in ("effects_adjust_blur", "effects_adjust_intensity"):
        if key in names:
            i = names.index(key)
            arr = [None] * (i + 1)
            arr[i] = float(max(0, min(100, level)))
            return arr
    return None


# ------------------------------------------------------------------ hoc hieu ung tu project that
def _is_blur_name(name):
    n = _norm(name) + " "
    return any(h in n for h in NAME_HIT)


def effects_in(data):
    """Cac hieu ung lam mo trong noi dung 1 project: [dict(name, effect_id, resource_id, kind, count, entry)]. kind: 'clip' (gan len doan video) | 'bar' (thanh hieu ung rieng) | ''."""
    mats = (data.get("materials") or {}).get("video_effects") or []
    by_id = {m.get("id"): m for m in mats if isinstance(m, dict) and m.get("id") and _is_blur_name(m.get("name"))}
    if not by_id:
        return []
    use = {}
    for t in data.get("tracks") or []:
        ty = t.get("type")
        for s in t.get("segments") or []:
            for rid in s.get("extra_material_refs") or []:
                if rid in by_id:
                    kind = "bar" if ty == "effect" else ("clip" if ty == "video" else ty or "")
                    u = use.setdefault(rid, [kind, 0])
                    u[1] += 1
            if s.get("material_id") in by_id:                    # thanh hieu ung: material_id tro thang toi video_effects
                kind = "bar" if ty == "effect" else (ty or "")
                u = use.setdefault(s["material_id"], [kind, 0])
                u[1] += 1
    out = []
    for rid, m in by_id.items():
        k = use.get(rid, ["", 0])
        out.append(dict(name=str(m.get("name") or ""), effect_id=str(m.get("effect_id") or ""), resource_id=str(m.get("resource_id") or ""),
                        kind=k[0], count=k[1], entry=copy.deepcopy(m)))
    return out


def scan(root, limit=30, secs=45.0, progress=None):
    """Quet cac project CapCut moi nhat trong `root` tim hieu ung lam mo nguoi dung da tu gan. Moi hieu ung (theo ma) 1 dong, project moi nhat truoc.
    -> (danh sach [dict(name, effect_id, resource_id, kind, count, project, mtime, entry)], so project da doc, so project khong doc duoc)."""
    import projects
    t0 = time.time()
    found, seen, locked = {}, 0, 0
    for pr in projects.list_projects(root)[:limit]:
        if time.time() - t0 > secs:
            break
        if pr.get("state") != "ok":
            locked += 1
            continue
        data = None
        for n in ("draft_content.json", "draft_info.json"):
            f = os.path.join(pr["path"], n)
            if os.path.isfile(f) and projects._looks_json(f):
                data = projects._readjson(f)
                if isinstance(data, dict) and "materials" in data:
                    break
                data = None
        if data is None:
            locked += 1
            continue
        seen += 1
        if progress:
            progress(seen, pr["name"])
        for e in effects_in(data):
            key = (e["effect_id"], e["resource_id"], e["name"])
            if key not in found:
                e.update(project=pr["name"], mtime=pr["mtime"])
                found[key] = e
            else:
                found[key]["count"] += e["count"]
    res = sorted(found.values(), key=lambda e: (-e["mtime"], e["name"]))
    return res, seen, locked


def describe_learned(e):
    if not isinstance(e, dict):
        return ""
    ent = e.get("entry") if "entry" in e else e
    nm = e.get("name") or (ent or {}).get("name") or "?"
    return "%s (mã %s)" % (nm, str((ent or {}).get("effect_id") or e.get("effect_id") or "?")[-8:])


def slim_learned(e):
    """Chi giu phan can luu vao cai dat: ten + muc hieu ung goc (JSON thuan)."""
    ent = copy.deepcopy(e.get("entry") if "entry" in e else e)
    return dict(name=str(e.get("name") or ent.get("name") or ""), entry=ent)


def norm_learned(v):
    if not isinstance(v, dict) or not isinstance(v.get("entry"), dict) or not v["entry"].get("effect_id"):
        return None
    return dict(name=str(v.get("name") or v["entry"].get("name") or ""), entry=v["entry"])


def _set_level(entry, level):
    """Dat do manh (0..100) vao tham so blur / intensity cua muc hieu ung (neu chi co 1 tham so thi dat tham so do)."""
    ps = entry.get("adjust_params")
    if not isinstance(ps, list) or not ps:
        return
    tgt = None
    for p in ps:
        if isinstance(p, dict) and any(k in str(p.get("name", "")) for k in ("blur", "intensity")):
            tgt = p
            break
    if tgt is None and len(ps) == 1 and isinstance(ps[0], dict):
        tgt = ps[0]
    if tgt is not None:
        tgt["value"] = max(0, min(100, float(level))) / 100.0


def apply_learned(out, learned, level):
    """Thay MOI muc hieu ung (video_effects) trong ban nhap `out` bang muc hieu ung da hoc (giu id / render_index / apply_target_type cua muc cu). -> so muc da thay."""
    learned = norm_learned(learned)
    if not learned:
        return 0
    n = 0
    lst = (out.get("materials") or {}).get("video_effects") or []
    for i, old in enumerate(lst):
        new = copy.deepcopy(learned["entry"])
        new["id"] = old.get("id")
        for k in ("render_index", "track_render_index", "apply_target_type"):
            if k in old:
                new[k] = old[k]
        _set_level(new, level)
        lst[i] = new
        n += 1
    return n
