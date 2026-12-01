# -*- coding: utf-8 -*-
"""Giong ONLINE cho tab «Trinh doc van ban»: Microsoft online (thu vien edge-tts) va Azure TTS V1 (REST). Khong can numpy, chi can ffmpeg (doi mp3 -> wav).
 - EdgeSynth.speak(text, voice, out_wav)  : mot doan van ban -> tep WAV 24 kHz mono. LUON dung dung giong da chon (khong tu doi giong).
   Moi doan: thu lai co cho doi -> thu doc tung cau ngan. Loi tam thoi cua Microsoft nem VoiceBusy -> speak_with_waits() cho 15/30/60/90 giay roi lam tiep.
 - AzureSynth.speak(...)                  : POST SSML toi https://<vung>.tts.speech.microsoft.com/cognitiveservices/v1 (can key Azure Speech).
 - Moi thong bao loi la tieng Viet, noi ro nguyen nhan + cach xu ly."""
import array, asyncio, json, math, os, re, shutil, struct, subprocess, sys, tempfile, time, unicodedata, wave
import urllib.error, urllib.request
from xml.sax.saxutils import escape as _xesc
from . import langs, textsplit as TS

SR = 24000
NOWIN = 0x08000000 if os.name == "nt" else 0
BUSY_WAITS = (15, 30, 60, 90)                 # giay cho giua cac lan thu lai khi may chu giong tam thoi khong tra am thanh

# ---------------------------------------------------------------- danh sach giong Microsoft (Edge online / Azure dung chung ten Neural)
MS_STATIC = langs.STATIC                                                          # [(ShortName, 'f'|'m')] ~150 giong, ~60 ngon ngu (xem langs.py)
MS_VOICES = [(n, langs.voice_label(n, g)) for n, g in MS_STATIC]                  # [(ShortName, nhan)] phang, giu cho phan dung lai
MS_DEFAULT = "vi-VN-HoaiMyNeural"
_MS_LABELS = dict(MS_VOICES)


def ms_label(name):
    return _MS_LABELS.get(name) or langs.voice_label(name)


def ms_entries(live=None):
    """[(ShortName, nhan)] de dung trong o chon giong: danh sach tai tu Microsoft (live) neu co, khong thi danh sach san co."""
    rows = [(r[0], r[1]) for r in (live or []) if isinstance(r, (list, tuple)) and len(r) >= 2 and r[0]]
    return [(n, langs.voice_label(n, g)) for n, g in rows] if rows else list(MS_VOICES)


class VoiceBusy(RuntimeError):
    """Giong online tam thoi khong tra am thanh (loi phia may chu / mang): doi mot luc roi thu lai thi thuong duoc."""
    transient = True


class Stopped(RuntimeError):
    """Nguoi dung bam Dung trong luc cho thu lai."""


# ---------------------------------------------------------------- Microsoft online (edge-tts)
def edge_module():
    """Module edge_tts se dung: ban da tu tai (moi hon) neu co, khong thi ban dong goi san. Nem RuntimeError (tieng Viet) neu khong co ban nao."""
    m = None
    try:
        from . import edgeupdate
        m = edgeupdate.get()
    except Exception:
        m = None
    if m is None:
        try:
            import edge_tts as m
        except Exception:
            raise RuntimeError("Bản này chưa có thư viện edge-tts (giọng Microsoft online). Hãy build lại bằng build.bat (đã có edge-tts trong requirements.txt), "
                               "hoặc bấm «Cập nhật edge-tts» khi có mạng. Trong lúc đó có thể chọn nguồn «Ninh Đôn · VieNeu (offline)».")
    return m


def edge_version():
    try:
        from . import edgeupdate
        return edgeupdate.version()
    except Exception:
        return ""


def edge_transient(e):
    """Loi nay co kha nang tu het neu doi roi thu lai (Microsoft 'khong tra am thanh', mat mang, qua tai) -> khac 403 / sai ten giong."""
    s = " ".join(str(e).split()).lower()
    return (type(e).__name__ == "NoAudioReceived" or any(k in s for k in (
        "no audio was received", "cannot connect", "getaddrinfo", "name or service", "timed out", "timeout", "connection reset",
        "connection closed", "server disconnected", "temporarily", "429", "503", "502", "504", "service unavailable")))


def edge_error(e):
    """Thong bao loi Microsoft online de hieu duoc: 403 = Microsoft tu choi (thu vien cu hoac dong ho may lech)."""
    s = " ".join(str(e).split())
    v = edge_version()
    if "403" in s or "Invalid response status" in s:
        return ("Microsoft từ chối kết nối giọng đọc (lỗi 403). Thường do thư viện edge-tts trong bản này đã cũ" + (" (đang là " + v + ")" if v else "")
                + " hoặc đồng hồ Windows lệch giờ. Bấm «Cập nhật edge-tts» (cần mạng) rồi đọc lại; nếu vẫn lỗi hãy bật «Đặt giờ tự động» trong Windows. "
                "Trong lúc đó có thể chọn nguồn «Ninh Đôn · VieNeu (offline)».")
    if "no audio was received" in s.lower() or type(e).__name__ == "NoAudioReceived":
        return ("Microsoft nhận câu nhưng không trả về âm thanh (\"No audio was received\"). Đây là lỗi bên máy chủ giọng Microsoft, "
                "thường chập chờn từng lúc hoặc chỉ với một giọng, không phải do văn bản của bạn" + (" (edge-tts " + v + ")" if v else "") + ". "
                "Tool đã thử lại nhiều lần và vẫn giữ đúng giọng bạn chọn (không tự đổi giọng). Đợi vài phút rồi bấm đọc lại, hoặc chọn giọng Microsoft khác, "
                "hoặc dùng nguồn «Ninh Đôn · VieNeu (offline)».")
    if "Cannot connect" in s or "getaddrinfo" in s or "Name or service" in s or "timed out" in s.lower():
        return "Không kết nối được Microsoft (kiểm tra mạng / VPN / tường lửa): " + s[:120]
    return "edge-tts lỗi: " + s[:200]


_BAD_CP = {0x20E3, 0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0x2060, 0xFEFF, 0x00AD}
_FULLWIDTH = re.compile("[\uFF10-\uFF19\uFF21-\uFF3A\uFF41-\uFF5A\uFF66-\uFF9F]+")
_MD_SYMS = str.maketrans({c: " " for c in "*_~`#|^\\[]{}<>=•●▪■□◆◇★☆→←↑↓►◄✔✘✓✗"})
_QUOTES = str.maketrans({"“": '"', "”": '"', "„": '"', "‘": "'", "’": "'", "‚": "'", "«": '"', "»": '"', "–": ", ", "—": ", ", "…": "...", " ": " "})


def clean_text(text):
    """Chuan hoa cau gui Microsoft / Azure: NFC, bo emoji / ky hieu dieu khien / dau markdown (dich vu khong doc ra tieng, doi khi tra 'No audio'). Tra ve van ban sach."""
    t = unicodedata.normalize("NFC", str(text or "")).translate(_QUOTES)
    t = _FULLWIDTH.sub(lambda m: unicodedata.normalize("NFKC", m.group()), t)      # chu / so toan chieu va katakana nua chieu (Nhat, Trung) -> chu thuong: dich vu doc dung hon
    out = []
    for ch in t:
        cp = ord(ch)
        cat = unicodedata.category(ch)
        if ch in "\r\n\t":
            out.append(" ")
        elif cp in (0x200C, 0x200D) and out and 0x0600 <= ord(out[-1]) < 0x3000:
            out.append(ch)                                                         # ZWNJ / ZWJ la mot phan cua chinh ta Ba Tu, Hindi, Bengal...: giu lai
        elif cp in _BAD_CP or 0xFE00 <= cp <= 0xFE0F or cat in ("So", "Sk", "Cc", "Cf", "Cs", "Co", "Cn"):
            continue
        else:
            out.append(ch)
    t = "".join(out).translate(_MD_SYMS)
    t = re.sub(r"\.{4,}", "...", t)
    t = re.sub(r"(?:,\s*){2,}", ", ", t)                                           # «——» (gach ngang tieng Trung) -> mot dau phay, khong phai ", , ,"
    return re.sub(r"\s+", " ", t).strip()


def speakable(text):
    """Co it nhat mot chu / so thi dich vu moi doc ra tieng; chi con dau cham cau thi Microsoft tra 'No audio was received'."""
    return any(ch.isalnum() for ch in text)


def pieces(text, limit=70):
    """Tach cau dai thanh cac doan ngan theo dau cau (thu doc tung doan khi ca cau bi Microsoft bo qua). Tra ve [] neu khong tach duoc.
    Biet dau cau toan chieu cua tieng Trung / Nhat (。！？，、) nen khong can dau cach sau dau cau."""
    wide = TS.wide_ratio(text) > 0.3
    lim = max(24, limit * 4 // 10) if wide else limit
    out = []
    for p in TS.split_sentences(text, soft=True):
        cl = TS.split_clauses(p) if len(p) > lim else []
        if len(cl) > 1:
            cur = ""
            for q in cl:
                if cur and len(cur) + len(q) > lim:
                    out.append(cur)
                    cur = q
                else:
                    cur = TS.join(cur, q)
            if cur:
                out.append(cur)
        else:
            out.append(p)
    merged = []
    for p in out:                                  # doan qua ngan (<12 ky tu; chu Han / Nhat <5) dinh vao doan ke ben cho khong bi bo qua
        if merged and (len(p) < TS.min_len(p, 12) or len(merged[-1]) < TS.min_len(merged[-1], 12)):
            merged[-1] = TS.join(merged[-1], p)
        else:
            merged.append(p)
    merged = [p for p in merged if speakable(p)]
    return merged if len(merged) > 1 else []


# ---------------------------------------------------------------- tep WAV
def write_pcm(path, pcm, rate=SR):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(rate))
        w.writeframes(pcm)


_GAIN_TABLES = {}


def _gain_table(gain):
    """Bang tra 65536 gia tri (chi so am = so am cua Python): nhan gain, tren 80% thang do thi nen mem bang tanh de to len ma khong vo tieng."""
    t = _GAIN_TABLES.get(gain)
    if t is None:
        knee, top = 0.8 * 32768.0, 32767.0
        t = []
        for k in range(65536):
            y = (k if k < 32768 else k - 65536) * gain
            a = abs(y)
            if a > knee:
                a = knee + (top - knee) * math.tanh((a - knee) / (top - knee))
            t.append(int(round(a if y >= 0 else -a)))
        if len(_GAIN_TABLES) > 6:
            _GAIN_TABLES.clear()
        _GAIN_TABLES[gain] = t
    return t


def gain_pcm(data, gain):
    """Nhan bien do am thanh PCM 16 bit (little-endian) voi he so `gain` (1.0 = giu nguyen). Gain > 1 duoc nen mem o dinh song de khong vo tieng."""
    gain = round(float(gain), 3)
    if not data or abs(gain - 1.0) < 0.005:
        return data
    a = array.array("h")
    a.frombytes(data[:len(data) // 2 * 2])
    if sys.byteorder == "big":
        a.byteswap()
    tbl = _gain_table(gain)
    out = array.array("h", map(tbl.__getitem__, a))
    if sys.byteorder == "big":
        out.byteswap()
    return out.tobytes()


def write_silence(path, sec, rate=SR):
    write_pcm(path, b"\x00\x00" * int(sec * rate), rate)


def join_wavs(paths, gap, out):
    """Noi cac tep WAV cung dinh dang (24 kHz mono 16 bit), xen khoang lang `gap` giay."""
    sil = b"\x00\x00" * int(gap * SR)
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        for i, p in enumerate(paths):
            if i and sil:
                w.writeframes(sil)
            with wave.open(p, "rb") as r:
                w.writeframes(r.readframes(r.getnframes()))


def wav_seconds(path):
    with wave.open(path, "rb") as r:
        return r.getnframes() / float(r.getframerate() or 1)


class EdgeSynth:
    """Microsoft online (edge-tts). ffmpeg_path: duong dan ffmpeg de doi mp3 -> wav 24 kHz."""
    WAITS = (1.0, 2.5)

    def __init__(self, ffmpeg_path, edge_tts=None):
        self.ffmpeg = ffmpeg_path
        self.edge_tts = edge_tts or edge_module()

    def _one(self, text, name, variant, d, out):
        mp3 = os.path.join(d, "a.mp3")
        try:
            os.remove(mp3)
        except OSError:
            pass

        async def go():
            kw = dict(rate="+0%", pitch="+0Hz") if variant == 0 else (dict(rate="+0%") if variant == 1 else {})
            c = self.edge_tts.Communicate(text, name, **kw)
            await c.save(mp3)
        asyncio.run(go())
        if not os.path.isfile(mp3) or os.path.getsize(mp3) < 200:
            raise RuntimeError("No audio was received (file giọng rỗng)")
        r = subprocess.run([self.ffmpeg, "-y", "-i", mp3, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", out], capture_output=True, creationflags=NOWIN)
        if r.returncode != 0:
            raise RuntimeError("ffmpeg không đọc được file giọng")
        if wav_seconds(out) < 0.05:
            raise RuntimeError("No audio was received (âm thanh rỗng)")

    def _try(self, text, name, d, out, n):
        """Thu n lan (doi bien the tham so, nghi 1 -> 2.5 giay giua cac lan). Xong thi `out` co am thanh; that bai thi nem loi cuoi."""
        last = None
        for k in range(n):
            try:
                return self._one(text, name, min(k, 2), d, out)
            except Exception as e:
                last = e
                if k < n - 1:
                    time.sleep(self.WAITS[min(k, len(self.WAITS) - 1)])
        raise last

    def speak(self, text, name, out):
        clean = clean_text(text)
        if not speakable(clean):                   # chi co dau cham / ky hieu ("...", emoji): dich vu khong doc duoc -> nghi ngan thay vi loi
            write_silence(out, 0.4)
            return
        d = tempfile.mkdtemp(prefix="edge_")
        try:
            err = None
            try:
                return self._try(clean, name, d, out, 3)
            except Exception as e:
                err = e
            pcs = pieces(clean)
            if pcs and edge_transient(err):
                try:
                    parts = []
                    for i, p in enumerate(pcs):
                        f = os.path.join(d, "p%d.wav" % i)
                        self._try(p, name, d, f, 2)
                        parts.append(f)
                    join_wavs(parts, 0.14, out)
                    return
                except Exception as e:
                    err = e
            msg = edge_error(err)
            raise (VoiceBusy(msg) if edge_transient(err) else RuntimeError(msg))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def diagnose(self, names=("vi-VN-HoaiMyNeural", "vi-VN-NamMinhNeural", "en-US-AriaNeural")):
        """Thu moi giong 1 cau ngan (dung ngon ngu cua giong): de biet Microsoft dang hong het hay chi hong mot giong. Tra ve [(giong, True/False, loi ngan)]."""
        res = []
        d = tempfile.mkdtemp(prefix="edge_")
        try:
            for nm in names:
                txt = langs.sample_text(nm) or "Hello everyone."
                try:
                    self._try(txt, nm, d, os.path.join(d, "t.wav"), 1)
                    res.append((nm, True, ""))
                except Exception as e:
                    res.append((nm, False, " ".join(str(e).split())[:80] or type(e).__name__))
        finally:
            shutil.rmtree(d, ignore_errors=True)
        return res


def fetch_edge_voices(edge_tts=None):
    """Tai danh sach giong dang chay that tu Microsoft (can mang). Tra ve [[ShortName, 'f'|'m'], ...]; nem RuntimeError (tieng Viet) khi that bai."""
    m = edge_tts or edge_module()

    async def go():
        return await m.list_voices()
    try:
        rows = asyncio.run(go())
    except Exception as e:
        raise RuntimeError("Không tải được danh sách giọng từ Microsoft. " + edge_error(e))
    out, seen = [], set()
    for v in rows if isinstance(rows, list) else []:
        sn = str((v or {}).get("ShortName") or "").strip()
        if sn.count("-") < 2 or sn in seen:
            continue
        seen.add(sn)
        out.append([sn, "f" if str(v.get("Gender", "")).lower().startswith("f") else "m"])
    if not out:
        raise RuntimeError("Microsoft không trả về giọng nào (thử lại sau hoặc bấm «Cập nhật edge-tts»).")
    return out


def edge_report(res):
    """Ket qua diagnose -> mot dong de doc: giong nao chay, giong nao khong."""
    v = edge_version()
    ok = [ms_label(n).split(" — ")[0] for n, o, _ in res if o]
    bad = [ms_label(n).split(" — ")[0] for n, o, _ in res if not o]
    s = "Thử nhanh Microsoft" + (" (edge-tts " + v + ")" if v else "") + ": "
    if ok and bad:
        return s + "chạy được " + ", ".join(ok) + "; KHÔNG chạy " + ", ".join(bad) + ". Hãy chọn một giọng đang chạy được."
    if ok:
        return s + "cả " + ", ".join(ok) + " đều chạy tốt."
    return s + "cả " + ", ".join(bad) + " đều không trả âm thanh — máy chủ giọng Microsoft đang lỗi hoặc bị chặn mạng; đợi vài phút, thử «Cập nhật edge-tts» hoặc dùng nguồn Ninh Đôn (offline)."


# ---------------------------------------------------------------- Azure TTS V1 (REST)
AZURE_BASE = [None]          # chi de kiem thu: dia chi may chu gia thay cho https://<vung>.tts.speech.microsoft.com
REGION_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{1,30}$")


def _azure_base(region):
    return AZURE_BASE[0] or "https://%s.tts.speech.microsoft.com" % region


def _azure_http(url, key, data=None, headers=None, timeout=60):
    h = {"Ocp-Apim-Subscription-Key": key, "User-Agent": "AutoStudio"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _azure_err(e):
    body = ""
    try:
        body = e.read().decode("utf-8", "ignore")[:160]
    except Exception:
        pass
    if e.code in (401, 403):
        return "Azure từ chối key hoặc vùng (HTTP %d). Kiểm tra lại key và vùng (region) của tài nguyên Speech." % e.code
    if e.code == 429:
        return "Azure báo quá nhiều yêu cầu / hết hạn mức (HTTP 429)."
    return "Azure lỗi HTTP %d: %s" % (e.code, body)


def check_region(region):
    region = (region or "").strip().lower()
    if not REGION_RE.match(region):
        raise RuntimeError("Vùng (region) Azure không hợp lệ, ví dụ: southeastasia, eastasia, eastus.")
    return region


def _latin(text):
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and all(unicodedata.name(c, "").startswith("LATIN") for c in letters)


def azure_label(v):
    """Nhan giong Azure: 'Hoài My — Nữ · vi-VN'; ten ban dia khong phai chu Latin thi them ten Latin: 'Xiaoxiao (晓晓) — Nữ · zh-CN'."""
    sn = str(v.get("ShortName") or "")
    loc = str(v.get("Locale") or "-".join(sn.split("-")[:2]))
    g = "Nữ" if str(v.get("Gender", "")).lower().startswith("f") else "Nam"
    nm = str(v.get("LocalName") or v.get("DisplayName") or "").strip()
    if not nm:
        return langs.voice_label(sn, "f" if g == "Nữ" else "m")
    if not _latin(nm):
        latin = langs.voice_label(sn).split(" · ")[0]
        nm = "%s (%s)" % (latin, nm) if latin and latin != nm else nm
    return "%s — %s · %s" % (nm, g, loc)


def azure_voices(key, region):
    """Danh sach giong Neural cua tai khoan Azure, MOI ngon ngu (tieng Viet, tieng Anh truoc, roi Trung / Nhat / Han...): [[ShortName, nhan, gioi tinh m/f, locale], ...]. Nem RuntimeError (tieng Viet)."""
    key = (key or "").strip()
    if not key:
        raise RuntimeError("Chưa nhập key Azure Speech.")
    region = check_region(region)
    try:
        raw = _azure_http(_azure_base(region) + "/cognitiveservices/voices/list", key, timeout=30)
        rows = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(_azure_err(e))
    except Exception as e:
        raise RuntimeError("Không kết nối được Azure (%s). Kiểm tra mạng và vùng." % str(e)[:100])
    out, seen = [], set()
    for v in rows if isinstance(rows, list) else []:
        sn = str(v.get("ShortName") or "")
        if sn.count("-") < 2 or sn in seen:
            continue
        if "Neural" not in str(v.get("VoiceType") or "Neural") or str(v.get("Status") or "").lower() == "deprecated":
            continue
        seen.add(sn)
        g = "f" if str(v.get("Gender", "")).lower().startswith("f") else "m"
        out.append([sn, azure_label(v), g, str(v.get("Locale") or "-".join(sn.split("-")[:2]))])
    order = {k: i for i, k in enumerate(langs.PRIORITY)}
    out.sort(key=lambda r: (order.get(langs.lang_key(r[0]), 99), langs.lang_key(r[0]), r[3], r[0]))
    return out


def pcm_from_riff(data):
    """Azure tra WAV (riff-24khz-16bit-mono-pcm). Doc tay: kich thuoc chunk 'data' co the la 0 / 0xFFFFFFFF khi stream -> lay phan con lai. Tra ve (pcm, tan so)."""
    if data[:4] != b"RIFF":
        raise RuntimeError("Azure trả dữ liệu không phải WAV (%d byte)." % len(data))
    pos, rate = 12, SR
    while pos + 8 <= len(data):
        cid, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        if cid == b"fmt " and pos + 16 <= len(data):
            rate = struct.unpack("<I", data[pos + 12:pos + 16])[0]
        if cid == b"data":
            body = data[pos + 8:]
            if 0 < size <= len(body):
                body = body[:size]
            return body[:len(body) // 2 * 2], rate
        pos += 8 + size + (size & 1)
    raise RuntimeError("Azure trả WAV không có phần âm thanh.")


class AzureSynth:
    """Azure Speech (REST v1): POST SSML, nhan WAV 24 kHz. Khong can them thu vien."""

    def __init__(self, key, region):
        self.key = (key or "").strip()
        if not self.key:
            raise RuntimeError("Chưa nhập key Azure Speech (mục «Azure TTS V1» ở khung Nguồn giọng).")
        self.region = check_region(region)
        self.url = _azure_base(self.region) + "/cognitiveservices/v1"

    @staticmethod
    def ssml(text, name):
        lang = "-".join(name.split("-")[:2]) if name.count("-") >= 2 else "vi-VN"
        t = _xesc(text.replace("…", "...").strip() or ".")
        return ("<speak version='1.0' xml:lang='%s' xmlns='http://www.w3.org/2001/10/synthesis'><voice name='%s'>%s</voice></speak>" % (lang, _xesc(name), t))

    def speak(self, text, name, out):
        clean = clean_text(text)
        if not speakable(clean):
            write_silence(out, 0.4)
            return
        body = self.ssml(clean, name).encode("utf-8")
        hdr = {"Content-Type": "application/ssml+xml", "X-Microsoft-OutputFormat": "riff-24khz-16bit-mono-pcm"}
        last = None
        for k in range(3):
            try:
                pcm, rate = pcm_from_riff(_azure_http(self.url, self.key, body, hdr, timeout=60))
                if len(pcm) < 200:
                    raise RuntimeError("Azure trả âm thanh rỗng.")
                write_pcm(out, pcm, rate)
                return
            except urllib.error.HTTPError as e:
                last = RuntimeError(_azure_err(e))
                if e.code not in (429, 500, 502, 503, 504):
                    raise last
            except RuntimeError:
                raise
            except Exception as e:
                last = RuntimeError("Azure lỗi mạng: %s" % str(e)[:100])
            time.sleep(1.5 + 2 * k)
        raise VoiceBusy(str(last))


# ---------------------------------------------------------------- cho + thu lai
def speak_with_waits(synth, text, voice, out, stop=None, notify=None, waits=None):
    """Goi synth.speak; gap VoiceBusy thi cho 15/30/60/90 giay roi thu lai CUNG doan do (cac doan truoc da nam trong file, khong doc lai). Het luot thi nem loi cuoi."""
    waits = BUSY_WAITS if waits is None else waits
    for k in range(len(waits) + 1):
        try:
            return synth.speak(text, voice, out)
        except VoiceBusy as e:
            if k >= len(waits):
                raise
            w = waits[k]
            end = time.time() + w
            while True:
                left = end - time.time()
                if stop and stop():
                    raise Stopped("Đã dừng.")
                if left <= 0:
                    break
                if notify:
                    notify("Dịch vụ giọng chưa trả âm thanh — chờ %ds rồi thử lại đoạn này (lần %d/%d)…" % (int(left) + 1, k + 1, len(waits)), str(e))
                time.sleep(min(0.5, left))
