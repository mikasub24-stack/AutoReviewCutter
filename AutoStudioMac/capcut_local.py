# -*- coding: utf-8 -*-
"""Doc DANH TINH THIET BI that cua CapCut dang cai tren may nay (device_id / iid / did, ma ung dung, kenh, he dieu hanh...).
CapCut ban Windows ghi cac tham so nay vao nhat ky cua no (dong 'request settings url=...?device_platform=windows&...&iid=..&did=..&device_id=..'):
    %LOCALAPPDATA%\\CapCut\\User Data\\Log\\VeDetector_<ngay>.log
Ban CapCut 9.x khong con ghi device_id vao VeDetector; danh tinh nam o thu muc ParfaitServer: noi dung tep co \"tdid\":\"<ma>\" (header CapCut tu gui)
va ten tep ...\\ParfaitServer\\settings\\<aid>\\pft_<ban>_\\pft_capcutpc_0\\<ma>.pftconfig. Cung doc Config\\channel, Config\\DeviceRegister, Apps\\ProductInfo.xml.
Module nay CHI DOC nhat ky cuc bo cua CapCut; khong ghi, khong gui di dau. Khong thay file nao -> tra ve None (tool dung device.json, neu khong co thi ma mac dinh).
Ma ID khong bao gio duoc ghi ra log cua Auto Studio."""
import glob, json, os, re, time
from urllib.parse import unquote

LOG_SUB = os.path.join("CapCut", "User Data", "Log")
MAX_FILES, MAX_BYTES = 40, 6 * 1024 * 1024

# tham so trong URL cua nhat ky -> truong cua DeviceConfig
_MAP = {"device_id": "device_id", "iid": "iid", "did": "tdid", "aid": "aid", "channel": "channel", "device_platform": "device_platform",
        "os_version": "os_version", "language": "lan", "region": "region", "version_code": "version_code",
        "device_brand": "device_brand", "device_type": "device_type", "appvr": "appvr", "version_name": "version_name"}
_URL = re.compile(r"service/settings/v\d+/\?([^\r\n]*)")
_PAR = re.compile(r"(?:^|&)([A-Za-z_]+)=([^&]*)")
_cache = {}


def log_dir():
    """Thu muc nhat ky cua CapCut (hoac thu muc do bien AUTOSTUDIO_CAPCUT_LOGDIR chi ra - dung de kiem thu)."""
    env = os.environ.get("AUTOSTUDIO_CAPCUT_LOGDIR")
    if env:
        return env
    la = os.environ.get("LOCALAPPDATA") or ""
    return os.path.join(la, LOG_SUB) if la else ""


def version_from_code(code):
    """version_code kieu so (vd 591360 = 0x090600) -> '9.6.0'. Chi de tham khao; khong dung neu nhat ky da ghi ten phien ban."""
    try:
        c = int(code)
    except Exception:
        return ""
    return "%d.%d.%d" % (c >> 16, (c >> 8) & 255, c & 255) if c >= 0x10000 else ""


def parse_line(line):
    """Mot dong nhat ky -> dict truong DeviceConfig, hoac None neu dong do khong mang danh tinh thiet bi hop le."""
    m = _URL.search(line or "")
    if not m:
        return None
    raw = {}
    for k, v in _PAR.findall(m.group(1)):
        if k in _MAP and k not in raw:
            raw[k] = unquote(v).strip()
    did, iid = raw.get("device_id", ""), raw.get("iid", "")
    if not (did.isdigit() and len(did) >= 8 and iid.isdigit() and len(iid) >= 8):
        return None
    out = {_MAP[k]: v for k, v in raw.items() if v}
    out.setdefault("tdid", did)
    if not out["tdid"].isdigit():
        out["tdid"] = did
    if out.get("region"):
        out["loc"] = out["region"].upper()
        out["region"] = out["region"].upper()
    vc = out.get("version_code", "")
    if vc.isdigit() and not out.get("appvr") and not out.get("version_name"):
        v = version_from_code(vc)                          # nhat ky chi ghi version_code kieu so (vd 591360) -> suy ra ten phien ban (9.6.0)
        if v:
            out["appvr"] = out["version_name"] = out["_version_suy_ra"] = v
    if out.get("device_platform", "").lower() == "windows":
        out.setdefault("pf", "4")                           # CapCut PC Windows gui pf=4 (mac la 3)
    if out.get("device_brand") and not out.get("device_type"):
        out["device_type"] = out["device_brand"]           # nhat ky khong ghi kieu may; dung cung gia tri voi hang may de khong con 'MacBook' tren may Windows
    return out


def _files(d):
    try:
        fs = glob.glob(os.path.join(d, "VeDetector_*.log")) + [p for p in glob.glob(os.path.join(d, "*.log")) if not os.path.basename(p).startswith("VeDetector_")]
        fs = [p for p in fs if os.path.isfile(p)]
        fs.sort(key=lambda p: (os.path.basename(p).startswith("VeDetector_"), os.path.getmtime(p)), reverse=True)
        return fs[:MAX_FILES]
    except Exception:
        return []


def _detect_log(force=False):
    """Cach 1 (nhat ky VeDetector cu): danh tinh moi nhat tim thay trong nhat ky CapCut -> dict (kem '_file') hoac None. Ket qua duoc nho trong tien trinh."""
    d = log_dir()
    if not d or not os.path.isdir(d):
        return None
    key = (d, tuple((p, os.path.getmtime(p)) for p in _files(d)))
    if not force and _cache.get("key") == key:
        return _cache.get("val")
    val = None
    for p in _files(d):
        try:
            with open(p, "rb") as f:
                f.seek(0, 2)
                size = f.tell()
                f.seek(max(0, size - MAX_BYTES))
                text = f.read().decode("utf-8", "replace")
        except Exception:
            continue
        best = None
        for line in text.splitlines():
            if "settings" not in line:
                continue
            r = parse_line(line)
            if r:
                best = r                                  # lay dong CUOI cung (moi nhat) cua file
        if best:
            best["_file"] = os.path.basename(p)
            val = best
            break
    _cache["key"], _cache["val"] = key, val
    return val


# ---------------------------------------------------------------- Cach 2: quet RONG thu muc du lieu cua CapCut (moi dang tep, moi dang ghi: URL, JSON, key=value, ca nhi phan)
# CapCut doi cach ghi nhat ky giua cac ban nen khong the chi doc 1 dang dong. Quet cac thu muc CapCut cua nguoi dung, bo qua thu muc bo nho dem / du an / video.
_SKIP_DIRS = {"apps", "cache", "code cache", "gpucache", "dawncache", "crashpad", "blob_storage", "temp", "tmp", "videocache", "projects", "draft", "drafts", "media",
              "thumbnail", "thumbnails", "materials", "effects", "resources", "extensions", "service worker", "local storage", "session storage"}
_KEYRE = re.compile(rb"(?i)(device[_\- ]?id|\bdid\b|\biid\b|install[_\- ]?id|\btdid\b)[\"'\s:=\\]{1,10}(\d{15,20})(?!\d)")
_FIELD = {"deviceid": "device_id", "did": "tdid", "tdid": "tdid", "iid": "iid", "installid": "iid"}
SCAN_MAX_FILES, SCAN_MAX_BYTES, SCAN_SECONDS = 6000, 8 * 1024 * 1024, 12.0
_SKIP_EXT = {".dll", ".exe", ".pak", ".mp4", ".mov", ".mp3", ".wav", ".m4a", ".aac", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".ttf", ".otf", ".woff", ".woff2",
             ".zip", ".7z", ".rar", ".lib", ".pdb", ".node", ".so", ".onnx", ".bin", ".mp4", ".webm", ".flv", ".avi", ".mkv", ".srt"}
_scan_cache = {}
_PFT = re.compile(r"^(\d{15,20})\.pftconfig$", re.I)
_PRIO = ("parfaitserver", "config", "log", "mmkv")           # nhung thu muc hay chua danh tinh: quet truoc, de khong het gio truoc khi toi


def _dir_key(x):
    l = x.lower()
    return (0 if l == "user data" else 1, _PRIO.index(l) if l in _PRIO else len(_PRIO), l)


def scan_roots():
    out = []
    for env in ("LOCALAPPDATA", "APPDATA"):
        base = os.environ.get(env) or ""
        if base:
            out.append(os.path.join(base, "CapCut"))
    extra = os.environ.get("AUTOSTUDIO_CAPCUT_DATADIR")
    if extra:
        out.insert(0, extra)
    return [p for p in out if os.path.isdir(p)]


def _version_from_apps():
    """Ban CapCut dang cai: ten thu muc con cua %LOCALAPPDATA%\\CapCut\\Apps\\<ban> (vd 9.2.0.3541) -> '9.2.0'. Khong co -> ''."""
    la = os.environ.get("LOCALAPPDATA") or ""
    d = os.path.join(la, "CapCut", "Apps")
    best = ()
    try:
        for n in os.listdir(d):
            m = re.match(r"^(\d+)\.(\d+)\.(\d+)", n)
            if m and os.path.isdir(os.path.join(d, n)):
                best = max(best, tuple(int(x) for x in m.groups()))
    except Exception:
        return ""
    return ".".join(str(x) for x in best[:3]) if best else ""


def _ini_value(path, key):
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            for ln in f:
                k, _, v = ln.partition("=")
                if k.strip().lower() == key.lower() and v.strip():
                    return v.strip()
    except Exception:
        pass
    return ""


def machine_extras():
    """Cac tham so con lai cua CapCut PC tren may nay (kenh, vung, ban, he dieu hanh, kieu may). Khong co gi doc duoc -> bo qua truong do."""
    out = {"device_platform": "windows", "pf": "4"}
    cfg = os.path.join(os.environ.get("LOCALAPPDATA") or "", "CapCut", "User Data", "Config")
    ch = _ini_value(os.path.join(cfg, "channel"), "tea_channel")
    if ch:
        out["channel"] = ch
    rr = _ini_value(os.path.join(cfg, "DeviceRegister"), "real_region").upper()
    if re.fullmatch(r"[A-Z]{2}", rr):
        out["region"] = out["loc"] = rr
    v = _version_from_apps()
    if v:
        out.update({"appvr": v, "version_name": v, "version_code": v})
    try:
        import platform
        if platform.system() == "Windows":
            out["os_version"] = platform.version()
    except Exception:
        pass
    model = brand = ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS") as k:
            model = str(winreg.QueryValueEx(k, "SystemProductName")[0]).strip()
            brand = str(winreg.QueryValueEx(k, "SystemManufacturer")[0]).strip()
    except Exception:
        pass
    out["device_type"] = model or "Windows PC"
    out["device_brand"] = brand or model or "Windows PC"
    return out


def scan(force=False, seconds=None):
    """Quet rong -> (dict danh tinh | None, diag). diag: {roots, files, matched:[(ten tep, cac truong tim thay)], secs}. KHONG ghi, KHONG gui di dau; khong tra ve gia tri ma, chi ten truong."""
    key = tuple(scan_roots())
    if not force and _scan_cache.get("key") == key and _scan_cache.get("res"):
        return _scan_cache["res"]
    t0 = time.time()
    limit = SCAN_SECONDS if seconds is None else seconds
    nfiles, matched, best, pft = 0, [], None, []
    for root in scan_roots():
        for dp, dns, fns in os.walk(root):
            dns[:] = sorted((x for x in dns if x.lower() not in _SKIP_DIRS), key=_dir_key)   # 'User Data' truoc, trong do ParfaitServer / Config / Log / MMKV truoc
            for fn in fns:
                if nfiles >= SCAN_MAX_FILES or time.time() - t0 > limit:
                    break
                if os.path.splitext(fn)[1].lower() in _SKIP_EXT:
                    continue
                p = os.path.join(dp, fn)
                pm = _PFT.match(fn)
                if pm:                                          # ten tep .pftconfig CHINH la ma may (Parfait luu cau hinh theo ma may)
                    try:
                        pft.append((os.stat(p).st_mtime, pm.group(1), os.path.relpath(p, root)))
                        matched.append((os.path.relpath(p, root), ["ten-tep=device_id"]))
                    except Exception:
                        pass
                    continue
                try:
                    st = os.stat(p)
                    if st.st_size < 20 or st.st_size > SCAN_MAX_BYTES:
                        continue
                    with open(p, "rb") as f:
                        data = f.read(SCAN_MAX_BYTES)
                except Exception:
                    continue
                nfiles += 1
                found = {}
                for m in _KEYRE.finditer(data):
                    k = re.sub(rb"[_\- ]", b"", m.group(1).lower()).decode("ascii", "ignore")
                    f = _FIELD.get(k)
                    if f:
                        found[f] = m.group(2).decode("ascii")          # lay lan xuat hien CUOI (moi nhat) trong tep
                if found:
                    matched.append((os.path.relpath(p, root), sorted(found)))
                    rank = 2 if "device_id" in found else (1 if "tdid" in found else 0)      # tdid (header CapCut gui) du de lam ma may khi khong co device_id
                    if rank and (best is None or (rank, st.st_mtime) > (best[0], best[1])):
                        best = (rank, st.st_mtime, found, os.path.relpath(p, root))
    diag = {"roots": scan_roots(), "files": nfiles, "matched": matched[:12], "secs": round(time.time() - t0, 1)}
    ident = None
    if best:
        f, src = best[2], best[3]
        did = f.get("device_id") or f.get("tdid")
        ident = {"device_id": did, "iid": f.get("iid") or did, "tdid": f.get("tdid") or did, "_file": src.replace("\\", "/")}
    elif pft:
        pft.sort(reverse=True)
        ident = {"device_id": pft[0][1], "iid": pft[0][1], "tdid": pft[0][1], "_file": pft[0][2].replace("\\", "/")}
    if ident:
        ident.update(machine_extras())
    _scan_cache["key"], _scan_cache["res"] = key, (ident, diag)
    return ident, diag


# ---------------------------------------------------------------- chan doan: ghi tep bao cao KHONG chua ma may de gui cho nguoi viet tool khi khong doc duoc
_mask = lambda t: re.sub(r"\d{6,}", lambda m: m.group(0)[:2] + "#(%d so)" % len(m.group(0)), str(t))


def _ls(path, limit=60):
    try:
        names = sorted(os.listdir(path))
    except Exception as e:
        return ["(khong doc duoc: %s)" % e.__class__.__name__]
    out = []
    for n in names[:limit]:
        p = os.path.join(path, n)
        try:
            out.append(("[thu muc] " if os.path.isdir(p) else "") + _mask(n) + ("" if os.path.isdir(p) else " (%d byte)" % os.path.getsize(p)))
        except Exception:
            out.append(_mask(n))
    if len(names) > limit:
        out.append("... (con %d muc nua)" % (len(names) - limit))
    return out


def diagnose(src="", version="", ident_found=None):
    """Bao cao chan doan (van ban) ve cach CapCut tren may nay luu danh tinh. KHONG chua ma may: moi day so dai bi che, chi giu do dai. An toan de gui."""
    import platform
    L = ["CHAN DOAN MA MAY CAPCUT (khong chua ma may - moi day so dai da bi che)",
         "Auto Studio %s | %s %s | %s" % (version, platform.system(), platform.version(), time.strftime("%Y-%m-%d %H:%M:%S")),
         "Ket qua: %s" % ("TIM THAY, nguon: %s" % _mask(src) if ident_found else "KHONG tim thay ma may")]
    la, ap = os.environ.get("LOCALAPPDATA") or "", os.environ.get("APPDATA") or ""
    for base in (la, ap):
        d = os.path.join(base, "CapCut") if base else ""
        L.append("")
        L.append("== %s : %s" % (_mask(d or "(khong co bien moi truong)"), "co" if d and os.path.isdir(d) else "KHONG co"))
        if not (d and os.path.isdir(d)):
            continue
        L += ["  " + x for x in _ls(d)]
        apps = os.path.join(d, "Apps")
        if os.path.isdir(apps):
            L.append("  -- Apps:")
            L += ["    " + x for x in _ls(apps, 20)]
            pi = os.path.join(apps, "ProductInfo.xml")
            try:
                with open(pi, "r", encoding="utf-8-sig", errors="replace") as f:
                    m = re.search(r'full_appver\s+value="([^"]*)"', f.read())
                L.append("    ProductInfo full_appver = %s" % (m.group(1) if m else "(khong co)"))
            except Exception:
                pass
        ud = os.path.join(d, "User Data")
        if os.path.isdir(ud):
            L.append("  -- User Data:")
            L += ["    " + x for x in _ls(ud, 60)]
            for sub in ("Config", "Log", "ParfaitServer", "MMKV", "mssdk", "Tracking", "TTNet", "SettingsSDK"):
                p = os.path.join(ud, sub)
                if os.path.isdir(p):
                    L.append("  -- User Data/%s:" % sub)
                    L += ["    " + x for x in _ls(p, 25)]
    # thong ke nhanh cac noi hay chua ma
    L.append("")
    L.append("== Thong ke")
    n_pft, n_ved, ved_keys = 0, 0, {"device_id=": 0, "iid=": 0, "did=": 0, "tdid": 0}
    for dp, dns, fns in os.walk(os.path.join(la, "CapCut")) if la else ():
        for fn in fns:
            if _PFT.match(fn):
                n_pft += 1
            if fn.startswith("VeDetector_") and fn.endswith(".log"):
                n_ved += 1
                if n_ved <= 3:
                    try:
                        with open(os.path.join(dp, fn), "rb") as f:
                            b = f.read(6 * 1024 * 1024)
                        for k in ved_keys:
                            ved_keys[k] += b.count(k.encode())
                    except Exception:
                        pass
    L.append("  tep .pftconfig co ten la ma: %d" % n_pft)
    L.append("  tep VeDetector: %d | trong 3 tep moi nhat, so lan xuat hien: %s" % (n_ved, ", ".join("%s=%d" % kv for kv in ved_keys.items())))
    try:
        _, dg = scan(force=True)
        L.append("  quet rong: %d tep trong %ss; tep co truong ma: %s" % (dg["files"], dg["secs"], "; ".join("%s=%s" % (_mask(n), "+".join(f)) for n, f in dg["matched"]) or "khong co"))
    except Exception as e:
        L.append("  quet rong loi: %s" % e)
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- nho danh tinh da tim thay (CapCut co the doi cach ghi, mat dong cu)
def save_cache(path, ident):
    try:
        d = {k: v for k, v in ident.items() if not k.startswith("_")}
        d["_saved"] = int(time.time())
        d["_src"] = ident.get("_file", "")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f)
    except Exception:
        pass


def load_cache(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and str(d.get("device_id", "")).isdigit():
            d["_file"] = "bo nho (" + str(d.get("_src") or "lan truoc") + ")"
            return d
    except Exception:
        pass
    return None


def detect(force=False, cache_path=None):
    """Danh tinh THAT cua CapCut tren may nay -> dict (kem '_file' = nguon) hoac None. Thu lan luot: nhat ky VeDetector dang cu, quet rong du lieu CapCut, bo nho lan truoc."""
    d = _detect_log(force)
    if d:
        if cache_path:
            save_cache(cache_path, d)
        return d
    ident, _ = scan(force)
    if ident:
        if cache_path:
            save_cache(cache_path, ident)
        return ident
    return load_cache(cache_path) if cache_path else None
