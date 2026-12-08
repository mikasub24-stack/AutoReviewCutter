# -*- coding: utf-8 -*-
"""BAN QUYEN Auto Studio - key ky so Ed25519 kiem tra OFFLINE (khong can may chu), khong co giao dien (xem licensepage.py).

 - KEY: tac gia cap bang cong cu tao_key (giu khoa RIENG); chuong trinh chi chua khoa CONG KHAI nen khong tu tao key duoc.
   Moi key gan voi 1 MAY (ma may 16 ky tu hien trong tab Ban quyen) + ngay het han (thang / 3 thang / nam) hoac vinh vien.
 - DUNG THU TRIAL_DAYS ngay ke tu lan mo dau tien.
 - Gia han = nhap key moi. Chinh dong ho lui de keo dai han bi chan (tru key vinh vien).
 - Muc bao ve: vua phai (chong nguoi dung thuong, khong chong nguoi chuyen bien dich nguoc). Trang thai luu o tep + registry kem dau HMAC.
Khong import tkinter. Kiem thu: devtools/test_license.py."""
import os, sys, json, hmac, base64, hashlib, struct, uuid, datetime

import appinfo
import ed25519

PUBLIC_KEY_HEX = "d38b3e54395d83bbf66f9353024654dad5a6a03baebd11911a6be39ae3fb1a1c"
PUBLIC_KEY = bytes.fromhex(PUBLIC_KEY_HEX)
STORE_SECRET = b"AS-lic-store-502e8f51389323169eb66e0718ebf5a9"

TRIAL_DAYS = 3                                    # so ngay dung thu (tinh tu lan mo dau tien)
GATED = ("autoplay", "tts", "translate", "asr", "asrbili", "extract", "ninhdon", "smartcut", "ytdl")   # tab cong cu can key (het thoi gian dung thu thi khoa)
# Tab KHONG nam trong GATED luon mo duoc: data (Tai du lieu), update (Cap nhat), home (Du lieu & sao luu), license (Ban quyen)

KEY_PREFIX = "AS1"
DOMAIN = b"AutoStudio-license-v1|"
EPOCH = datetime.date(2024, 1, 1)
LIFETIME = 0xFFFF
PLANS = {1: ("Gói tháng", 30), 2: ("Gói 3 tháng", 90), 3: ("Gói năm", 365), 9: ("Vĩnh viễn", None), 0: ("Tuỳ chọn", None)}

_HEADER = ">BBH10s4s"                             # ban(1) goi(1) han(2: ngay ke tu EPOCH, 0xFFFF = vinh vien) may(10) so_seri(4)
_PAYLOAD_LEN = struct.calcsize(_HEADER)           # 18
_KEY_LEN = _PAYLOAD_LEN + 64                      # 82


def _today():
    return datetime.date.today()


def fmt_date(d):
    return d.strftime("%d/%m/%Y") if d else ""


# ------------------------------------------------------------------ ma may
def machine_raw():
    if sys.platform == "darwin":
        try:
            import osx
            v = osx.machine_uuid()
            if v:
                return v
        except Exception:
            pass
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0, winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)) as k:
            v, _ = winreg.QueryValueEx(k, "MachineGuid")
            if v:
                return str(v).strip().lower()
    except Exception:
        pass
    for p in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            with open(p, "r", encoding="utf-8") as f:
                v = f.read().strip()
            if v:
                return v.lower()
        except Exception:
            pass
    return "node-%012x" % uuid.getnode()


def machine_bytes():
    return hashlib.sha256(b"AutoStudio-machine|" + machine_raw().encode("utf-8")).digest()[:10]


def machine_code(b=None):
    """10 byte -> 'XXXX-XXXX-XXXX-XXXX' (16 ky tu A-Z 2-7)."""
    s = base64.b32encode(b if b is not None else machine_bytes()).decode("ascii")
    return "-".join(s[i:i + 4] for i in range(0, len(s), 4))


def parse_machine_code(text):
    """'xxxx-xxxx-...' (khong phan biet hoa thuong, bo dau cach / gach) -> 10 byte, hoac None neu sai."""
    s = "".join(c for c in (text or "").upper() if c.isalnum())
    if len(s) != 16:
        return None
    try:
        b = base64.b32decode(s)
    except Exception:
        return None
    return b if len(b) == 10 else None


# ------------------------------------------------------------------ key
def make_key(secret, plan, expiry, machine10, serial=None):
    """(DUNG O CONG CU TAO KEY) -> chuoi key. expiry: datetime.date hoac None (vinh vien); machine10: 10 byte (b'\\0'*10 = moi may)."""
    if expiry is None:
        days = LIFETIME
    else:
        days = (expiry - EPOCH).days
        if not 0 <= days < LIFETIME:
            raise ValueError("ngay het han ngoai pham vi")
    if len(machine10) != 10:
        raise ValueError("ma may phai 10 byte")
    ser = os.urandom(4) if serial is None else struct.pack(">I", serial)
    payload = struct.pack(_HEADER, 1, plan, days, machine10, ser)
    raw = payload + ed25519.sign(secret, DOMAIN + payload)
    b32 = base64.b32encode(raw).decode("ascii").rstrip("=")
    return KEY_PREFIX + "-" + "-".join(b32[i:i + 8] for i in range(0, len(b32), 8))


class KeyError_(Exception):
    pass


def parse_key(text, public=None):
    """Chuoi key -> dict(plan, expiry (date|None), machine (bytes), serial (int)). Sai -> KeyError_(thong bao tieng Viet)."""
    s = "".join(c for c in (text or "").upper() if c.isalnum())
    if not s.startswith(KEY_PREFIX):
        raise KeyError_("Key không đúng định dạng (phải bắt đầu bằng «%s-»). Hãy dán nguyên văn key đã nhận." % KEY_PREFIX)
    body = s[len(KEY_PREFIX):]
    try:
        raw = base64.b32decode(body + "=" * (-len(body) % 8))
    except Exception:
        raise KeyError_("Key có ký tự lạ hoặc bị cắt cụt. Hãy dán lại nguyên văn key đã nhận.")
    if len(raw) != _KEY_LEN:
        raise KeyError_("Key bị thiếu hoặc thừa ký tự (đủ %d, bạn dán %d byte). Hãy dán lại nguyên văn." % (_KEY_LEN, len(raw)))
    payload, sig = raw[:_PAYLOAD_LEN], raw[_PAYLOAD_LEN:]
    if not ed25519.verify(public or PUBLIC_KEY, DOMAIN + payload, sig):
        raise KeyError_("Key không hợp lệ (sai chữ ký): có thể gõ sai ký tự hoặc không phải key của phần mềm này.")
    ver, plan, days, m10, ser = struct.unpack(_HEADER, payload)
    if ver != 1:
        raise KeyError_("Key thuộc phiên bản mới hơn — hãy cập nhật phần mềm.")
    expiry = None if days == LIFETIME else EPOCH + datetime.timedelta(days=days)
    return {"plan": plan, "expiry": expiry, "machine": m10, "serial": struct.unpack(">I", ser)[0]}


def check_key(text, today=None, public=None):
    """-> (info dict, None) nếu dùng được; (None, thong bao loi) nếu không."""
    today = today or _today()
    try:
        info = parse_key(text, public)
    except KeyError_ as e:
        return None, str(e)
    if info["machine"] != b"\x00" * 10 and info["machine"] != machine_bytes():
        return None, "Key này được cấp cho máy khác (mã máy không khớp). Mã máy của bạn: %s" % machine_code()
    if info["expiry"] is not None and info["expiry"] < today:
        return None, "Key đã hết hạn ngày %s. Hãy nhập key mới để gia hạn." % fmt_date(info["expiry"])
    return info, None


def plan_name(info):
    return "Vĩnh viễn" if info["expiry"] is None else PLANS.get(info["plan"], ("Tuỳ chọn", None))[0]


# ------------------------------------------------------------------ luu trang thai (tep + registry, kem HMAC)
def data_dir():
    return os.path.join(os.path.expanduser("~"), appinfo.DATA_DIR)


def _store_path():
    return os.path.join(data_dir(), "license.dat")


def _mac_key():
    return hashlib.sha256(b"AS-lic|" + machine_bytes() + STORE_SECRET).digest()


def _pack(d):
    s = json.dumps(d, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(s).decode("ascii") + "." + hmac.new(_mac_key(), s, hashlib.sha256).hexdigest()[:32]


def _unpack(txt):
    try:
        b, mac = txt.strip().rsplit(".", 1)
        s = base64.b64decode(b)
        if not hmac.compare_digest(mac, hmac.new(_mac_key(), s, hashlib.sha256).hexdigest()[:32]):
            return None
        d = json.loads(s.decode("utf-8"))
        return d if isinstance(d, dict) else None
    except Exception:
        return None


_REG = r"Software\AutoStudio"


def _bak_path():
    try:
        import osx
        return osx.lic_backup_path()
    except Exception:
        return ""


def _reg_read():
    p = _bak_path()
    if p:                                           # macOS: ban sao thu hai thay cho registry
        try:
            with open(p, "r", encoding="utf-8") as f:
                return _unpack(f.read())
        except Exception:
            return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _REG, 0, winreg.KEY_READ) as k:
            v, _ = winreg.QueryValueEx(k, "lic")
            return _unpack(v)
    except Exception:
        return None


def _reg_write(txt):
    p = _bak_path()
    if p:
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(txt)
        except Exception:
            pass
        return
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _REG) as k:
            winreg.SetValueEx(k, "lic", 0, winreg.REG_SZ, txt)
    except Exception:
        pass


def _file_read():
    try:
        with open(_store_path(), "r", encoding="utf-8") as f:
            return _unpack(f.read())
    except Exception:
        return None


def _d(s):
    try:
        return datetime.date.fromisoformat(s)
    except Exception:
        return None


def load():
    """Gop ban ghi o tep + registry: ngay dung thu som nhat, lan thay cuoi muon nhat, key (uu tien tep)."""
    recs = [r for r in (_file_read(), _reg_read()) if r]
    out = {}
    t0 = [x for x in (_d(r.get("t0")) for r in recs) if x]
    ls = [x for x in (_d(r.get("ls")) for r in recs) if x]
    if t0:
        out["t0"] = min(t0).isoformat()
    if ls:
        out["ls"] = max(ls).isoformat()
    for r in recs:
        if r.get("key"):
            out["key"] = r["key"]
            break
    return out


def save(d):
    txt = _pack(d)
    try:
        os.makedirs(data_dir(), exist_ok=True)
        tmp = _store_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(txt)
        os.replace(tmp, _store_path())
    except Exception:
        pass
    _reg_write(txt)


# ------------------------------------------------------------------ trang thai
def _rank(info):
    return datetime.date.max if info["expiry"] is None else info["expiry"]


def status(today=None, persist=True):
    """Trang thai ban quyen hien tai:
    dict(ok, mode: key|trial|expired|clock, level: good|warn|bad, plan, expiry, days_left, msg, short)."""
    today = today or _today()
    st = load()
    changed = False
    if not st.get("t0"):
        st["t0"] = today.isoformat()
        changed = True
    ls = _d(st.get("ls"))
    info, err = (None, None)
    if st.get("key"):
        info, err = check_key(st["key"], today)
    lifetime = bool(info and info["expiry"] is None)
    rolled = bool(ls and today < ls - datetime.timedelta(days=2)) and not lifetime
    if not rolled and (ls is None or today > ls):
        st["ls"] = today.isoformat()
        changed = True
    if changed and persist:
        save(st)

    def res(**kw):
        base = {"ok": False, "mode": "expired", "level": "bad", "plan": "", "expiry": None, "days_left": None, "msg": "", "short": ""}
        base.update(kw)
        return base

    if rolled:
        return res(mode="clock", msg="Ngày giờ của máy đang sớm hơn lần dùng trước (đồng hồ bị chỉnh lùi). Hãy chỉnh lại đúng ngày giờ để tiếp tục.",
                   short="🔑 Sai ngày giờ máy")
    if info:
        if info["expiry"] is None:
            return res(ok=True, mode="key", level="good", plan="Vĩnh viễn", msg="Đã kích hoạt bản quyền vĩnh viễn.", short="🔑 Bản quyền: vĩnh viễn")
        left = (info["expiry"] - today).days
        nm = plan_name(info)
        lvl = "good" if left > 7 else "warn"
        return res(ok=True, mode="key", level=lvl, plan=nm, expiry=info["expiry"], days_left=left,
                   msg="%s — hết hạn ngày %s (còn %d ngày)." % (nm, fmt_date(info["expiry"]), left),
                   short="🔑 Còn %d ngày (đến %s)" % (left, info["expiry"].strftime("%d/%m")))
    t0 = _d(st.get("t0")) or today
    left = TRIAL_DAYS - (today - t0).days
    if left > 0:
        extra = (" " + err) if err else ""
        return res(ok=True, mode="trial", level="warn", days_left=left,
                   msg="Đang dùng thử — còn %d ngày (hết ngày %s). Hết dùng thử cần nhập key để tiếp tục dùng các công cụ.%s" % (
                       left, fmt_date(t0 + datetime.timedelta(days=TRIAL_DAYS - 1)), extra),
                   short="🔑 Dùng thử còn %d ngày" % left)
    msg = err or "Đã hết thời gian dùng thử (%d ngày). Nhập key bản quyền để tiếp tục dùng các công cụ." % TRIAL_DAYS
    return res(msg=msg, short="🔑 Hết hạn — cần nhập key")


def allowed(tab, today=None):
    """Tab nay co mo duoc khong (tab ngoai GATED luon mo duoc)."""
    return tab not in GATED or status(today)["ok"]


def activate(text, today=None):
    """Nhap key. -> (True, thong bao) hoac (False, loi). Key moi chi thay key cu khi tot hon (han xa hon / vinh vien)."""
    today = today or _today()
    info, err = check_key(text, today)
    if not info:
        return False, err
    st = load()
    if not st.get("t0"):
        st["t0"] = today.isoformat()
    old, _ = check_key(st["key"], today) if st.get("key") else (None, None)
    if old and _rank(old) > _rank(info):
        return True, "Bạn đang có key còn hạn lâu hơn nên giữ nguyên key đó."
    st["key"] = normalize_key(text)
    st["ls"] = max([x for x in (_d(st.get("ls")), today) if x]).isoformat()
    save(st)
    s = status(today, persist=False)
    return True, "Kích hoạt thành công! " + s["msg"]


def normalize_key(text):
    """Chuoi key sach: AS1-XXXXXXXX-XXXXXXXX-..."""
    s = "".join(c for c in (text or "").upper() if c.isalnum())
    body = s[len(KEY_PREFIX):] if s.startswith(KEY_PREFIX) else s
    return KEY_PREFIX + "-" + "-".join(body[i:i + 8] for i in range(0, len(body), 8))


def selfcheck():
    """Kiem tra nhanh (selftest): None neu on, nguoc lai chuoi mo ta loi."""
    e = ed25519.selfcheck()
    if e:
        return "Ed25519: " + e
    if len(PUBLIC_KEY) != 32:
        return "khoa cong khai sai do dai"
    mc = machine_code()
    if parse_machine_code(mc) != machine_bytes():
        return "ma may khong doc nguoc lai duoc"
    try:
        parse_key("AS1-" + "A" * 40)
        return "chap nhan key rac"
    except KeyError_:
        pass
    return None
