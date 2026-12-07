# -*- coding: utf-8 -*-
"""Luu cau hinh, kho prompt, nhat ky. Moi thu nam trong thu muc SubVoiceData (trong thu muc nguoi dung)."""
import copy, json, os, threading, time

POINTER = os.path.join(os.path.expanduser("~"), ".subvoice_data_dir")      # tro toi thu muc du lieu neu nguoi dung da doi cho luu cache


def _data_dir():
    env = os.environ.get("SUBVOICE_DATA")
    if env:
        return env
    try:
        with open(POINTER, encoding="utf-8") as f:
            d = f.read().strip()
        if d:
            return d
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "SubVoiceData")


DATA = _data_dir()
DEFAULT_DATA = os.path.join(os.path.expanduser("~"), "SubVoiceData")
CONFIG = os.path.join(DATA, "config.json")
PROMPTS = os.path.join(DATA, "prompts.json")
SITES = os.path.join(DATA, "sites.json")
LOG = os.path.join(DATA, "log.txt")
DEBUG = os.path.join(DATA, "debug")
CACHE = os.path.join(DATA, "translate_cache")
PROFILE = os.path.join(DATA, "chrome_profile")


def set_data_dir(path):
    """Ghi lai thu muc du lieu moi (co hieu luc o lan chay sau). path='' = ve mac dinh."""
    if not path or os.path.abspath(path) == os.path.abspath(DEFAULT_DATA):
        try:
            os.remove(POINTER)
        except Exception:
            pass
        return
    with open(POINTER, "w", encoding="utf-8") as f:
        f.write(os.path.abspath(path))


class Cancelled(RuntimeError):
    """Nguoi dung bam Dung."""


class Fatal(RuntimeError):
    """Loi chac chan se lap lai o moi lo (sai key, chua dang nhap...): dung han thay vi thu lai vo ich."""


# --------------------------------------------------------------------------- prompt mac dinh
DEFAULT_PROMPT = ("dịch cho tôi sang tiếng việt và để dạng srt, bối cảnh phim cổ trang tu tiên. thay tu vi, hành vi, phạm vi, vi sư thành tu vy, hành vy, phạm vy, vy sư, "
                  "không giải thích gì thêm trong ngoặc, không tự ý tách hay gộp dòng thoại của tôi, dịch hết câu hết từ không để lại tiếng gốc, sư phụ vẫn phải để là sư phụ "
                  "không được đổi thành vy sư, từ A lê ở cuối câu thì bỏ luôn vì không phải thoại, câu thoại cần mạch lạc, không bị ngược, "
                  "dịch hết câu hết chữ không để lại tiếng trung hoặc tiếng anh. câu thoại cần mạch lạc.")

DEFAULT_PROMPTS = [
    {"name": "Cổ trang tu tiên (mặc định)", "text": DEFAULT_PROMPT},
    {"name": "Trung → Việt thông thường",
     "text": "Dịch phụ đề sau sang tiếng Việt tự nhiên, mạch lạc, đúng ngữ cảnh. Không giải thích, không thêm ghi chú trong ngoặc, không tách hay gộp dòng, "
             "dịch hết câu hết chữ, không để sót tiếng Trung hoặc tiếng Anh."},
    {"name": "Phim hiện đại / đời thường",
     "text": "Dịch phụ đề sau sang tiếng Việt, văn nói tự nhiên của phim hiện đại, xưng hô phù hợp quan hệ giữa các nhân vật. Không giải thích, không ghi chú trong ngoặc, "
             "không tách hay gộp dòng, dịch hết không để sót chữ gốc."},
    {"name": "Anh → Việt",
     "text": "Translate these subtitles into natural Vietnamese. Keep each line separate (do not merge or split lines), do not add explanations or notes, "
             "and translate everything - leave no English words except proper names."},
]

DEFAULT_CONFIG = {
    "mode": "web",                 # web | api
    "site": "gemini",
    "custom_url": "",
    "access": "login",             # login = web da dang nhap | guest = tab khach (khong dang nhap)
    "browser": 0,
    "hide": False,
    "site_models": {},             # khoa trang -> model da chon
    "auto_models": True,           # mo tab Dich: tu doc lai danh sach model tu trang (chay ngam) neu da cu hon 12 gio
    "api_kind": "gemini",
    "api": {},                     # khoa nha cung cap -> {key, base_url, model}
    "save_keys": True,
    "batch": 250,                  # so cau gui moi lan
    "send_fmt": "lines",           # lines = '[so] loi thoai', AI tra '[so] chep dau cau goc ||| ban dich' de doi chieu dung dong | srt = khoi SRT day du. File ket qua luon dung moc gio GOC.
    "man_prompt": True,            # dich tay: copy kem prompt
    "man_time": True,              # dich tay: copy kem so thu tu + moc gio
    "tabs": 1,                     # so tab mo cung luc (web) / so luong song song (API)
    "reload_lines": 2000,          # web: moi tab giu 1 cuoc tro chuyen va chi tai lai tab sau chung nay dong (0 = tai lai sau MOI lo)
    "retries": 3,
    "delay": 0,                    # giay cho giua 2 lan gui (chong bi gioi han toc do)
    "close_browser": True,         # dong trinh duyet rieng cua SubVoice khi dich xong (nhe may; dang nhap van duoc nho)
    "timeout": 420,
    "temperature": "",
    "max_tokens": 16000,
    "prompt": DEFAULT_PROMPTS[0]["name"],
    "srt": "",
    "out": "",
    "redo": False,
    "show": "all",
    "notify": True,                # bao bang hop thoai + am thanh khi dich xong / co loi
    "extract": {},                 # trang 'Quet hardsub (OCR)': vung chu, do ky, tuy chon
    "asr": {},                     # trang 'Lay sub Jianying': toc do, lam sach, luot 2...
    "asrbili": {},                 # Cai dat doc lap cho Bilibili
    "asrcc": {},                   # trang 'Lay sub CapCut': ngon ngu, toc do, lam sach, luot 2...
}

_lock = threading.RLock()


def _ensure():
    os.makedirs(DATA, exist_ok=True)


def _atomic_write(path, text):
    _ensure()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


# --------------------------------------------------------------------------- cau hinh
def load_config():
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    try:
        with open(CONFIG, encoding="utf-8") as f:
            saved = json.load(f)
        for k, v in saved.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    except Exception:
        pass
    return cfg


def save_config(cfg):
    out = copy.deepcopy(cfg)
    if not out.get("save_keys", True):
        for p in out.get("api", {}).values():
            if isinstance(p, dict):
                p["key"] = ""
    try:
        with _lock:
            _atomic_write(CONFIG, json.dumps(out, ensure_ascii=False, indent=2))
        return True
    except Exception as e:
        log("Không lưu được cấu hình: %s" % e)
        return False


# --------------------------------------------------------------------------- kho prompt
def load_prompts():
    try:
        with open(PROMPTS, encoding="utf-8") as f:
            data = json.load(f)
        out = [{"name": str(p["name"]), "text": str(p["text"])} for p in data if isinstance(p, dict) and p.get("name") and "text" in p]
        if out:
            return out
    except Exception:
        pass
    return copy.deepcopy(DEFAULT_PROMPTS)


def save_prompts(prompts):
    with _lock:
        _atomic_write(PROMPTS, json.dumps(prompts, ensure_ascii=False, indent=2))


# --------------------------------------------------------------------------- nhat ky
def log(msg):
    try:
        _ensure()
        with _lock, open(LOG, "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def clear_log():
    """Xoa noi dung file log (nut 'Xoa log' xoa ca o tren man hinh lan file)."""
    try:
        _ensure()
        with _lock:
            open(LOG, "w", encoding="utf-8").close()
        return True
    except Exception:
        return False


def trim_log(limit=2_000_000):
    try:
        if os.path.getsize(LOG) > limit:
            clear_log()
    except Exception:
        pass
