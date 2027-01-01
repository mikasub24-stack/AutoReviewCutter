# -*- coding: utf-8 -*-
"""GIONG CLONE cua «Trinh doc van ban»: them giong tu file mau (wav / mp3 / m4a / flac / ogg / video...), DAT TEN THEO Y MINH, luu lai de lan sau van con,
doi ten, xoa. Khong import tkinter (test duoc ngay).

 - Moi giong = 1 file WAV mono 24 kHz trong ref\\ (ten file lay tu ten giong) + 1 dong trong voices.json: {ten giong: ten file}.
 - File mau dai qua max_sec duoc cat con max_sec giay dau (VieNeu chi can 3-8 giay giong sach); qua ngan (< 2 giay) thi bao loi.
 - Co ffmpeg thi mau duoc LOC ON (u trầm + tieng xi deu) va bo khoang lang dau: mau sach thi giong clone sach hon. Loc xong con qua ngan thi giu nguyen ban.
 - Khong ffmpeg: chi nhan file WAV (chep nguyen); dinh dang khac can ffmpeg de doi sang WAV."""
import os, re, shutil, subprocess, wave

from . import voicepack

BAD = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
MIN_SEC, MAX_SEC = 2.0, 12.0
NOWIN = 0x08000000 if os.name == "nt" else 0


def clean_name(name):
    """Ten giong nguoi dung go -> ten hop le (bo ky tu cam trong ten tep, gop khoang trang, toi da 40 ky tu). Rong -> ''."""
    n = BAD.sub(" ", str(name or ""))
    n = " ".join(n.split()).strip(" .")
    return n[:40].strip(" .")


def file_for(name):
    """Ten tep WAV tu ten giong (khac ten khac tep, giu duoc dau tieng Viet)."""
    stem = clean_name(name).replace(" ", "_") or "giong"
    return stem + ".wav"


def wav_seconds(path):
    try:
        with wave.open(path, "rb") as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except (wave.Error, EOFError, OSError):
        return None


CLEAN = "highpass=f=70,afftdn=nr=12:nf=-45,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.1"


def _convert(ffmpeg, src, dst, max_sec, af=""):
    cmd = [ffmpeg, "-v", "error", "-nostdin", "-y", "-t", "%g" % (max_sec + 15), "-i", src, "-vn", *(["-af", af] if af else []),
           "-t", "%g" % max_sec, "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", dst]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, creationflags=NOWIN)
    if r.returncode != 0 or not os.path.isfile(dst):
        raise ValueError("Không đọc được file mẫu này (%s)." % (r.stderr.decode("utf-8", "replace").strip().splitlines() or ["định dạng lạ"])[-1][:120])


HN_NAME = "Nữ Bắc Ấm"
HN_SOURCE = "0a2bc7a8e3572dcacd6b32bf8ae86f36807d279fecc6c38e4b9ed7d7d28e13ad"
HN_REF = "2be2efcd609eeea38ef700918ed99425115cf30fd506f979ede297b3240069b6"
HN_NEW = "8a56fd9a1863b1d05c6876acd54e5701bd4e6c702a8ff10fd16f5accd1c1b967"    # mau moi: 6,08 giay, 48 kHz, dung nguyen file
TM_NAME = "Nữ Thuyết Minh"         # giong thu hai tu cung mau: kieu thuyet minh phim
TM_PAD = bytes(7680)                # them 0,08 giay lang vao cuoi mau de tien trinh giong nhan ra kieu doc (thu vien tu cat lang khi doc mau)
TM_REF = "c5f5abed1302d2dcc5bb44af9688059f8af700515cd9c2417cc63ebe10c91c30"


def builtin_voices(app_dir):
    """Hai giong dung san: chi co khi bo cai rieng da dat goi giong canh chuong trinh. -> {ten: duong dan goi}."""
    p = os.path.join(app_dir, voicepack.PACK_FILE) if app_dir else ""
    return {HN_NAME: p, TM_NAME: p} if p and os.path.isfile(p) else {}


def is_builtin_recording(path):
    """Tep mau nay lam tu chinh ban ghi cua hai giong dung san (giong clone them o ban 2.6.49)?"""
    import hashlib
    try:
        with wave.open(str(path), "rb") as w:
            if (w.getframerate(), w.getnframes()) not in ((48000, 291840), (48000, 295680), (24000, 171840)):
                return False
            return hashlib.sha256(w.readframes(w.getnframes())).hexdigest() in (HN_NEW, TM_REF, HN_REF)
    except (OSError, wave.Error, EOFError):
        return False


def merge_voices(defaults, mine, ref_dir, builtin):
    """Danh sach giong ★: co san, giong dung san, giong nguoi dung them. Khi da co giong dung san thi giong clone lam tu cung ban ghi
    duoc AN di (khong xoa), de moi giong chi hien mot lan."""
    d = dict(defaults)
    d.update(builtin)
    for name, f in mine.items():
        if builtin and is_builtin_recording(f if os.path.isabs(str(f)) else os.path.join(ref_dir, str(f))):
            continue
        d[name] = f
    return d


def hn_reference(src):
    """Mau cua giong Nữ Bắc Ấm -> (tan so, PCM se luu lam mau), khong phai -> None. Mau moi (48 kHz) luu nguyen; mau 10 giay cu (24 kHz) cat
    con 7,16 giay. Khong sua hay ghi de file goc."""
    import hashlib
    try:
        with wave.open(str(src), "rb") as w:
            ch, sw, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            if (ch, sw) != (1, 2) or (sr, n) not in ((48000, 291840), (24000, 240000), (24000, 171840)):
                return None
            data = w.readframes(n)
    except (OSError, wave.Error, EOFError):
        return None
    h = hashlib.sha256(data).hexdigest()
    if (sr, h) in ((48000, HN_NEW), (24000, HN_REF)):
        return sr, data
    if (sr, h) != (24000, HN_SOURCE):
        return None
    cuts = [(2.20, 3.77), (4.06, 7.09), (7.33, 9.89)]
    ref = b"".join(data[round(a*24000)*2:round(b*24000)*2] for a, b in cuts)
    if hashlib.sha256(ref).hexdigest() != HN_REF:
        raise ValueError("Sai đoạn giọng Nữ Bắc Ấm.")
    return sr, ref


def add(voices, ref_dir, src, name, ffmpeg=None, overwrite=False, max_sec=MAX_SEC):
    """Them / ghi de 1 giong clone. voices: dict {ten: ten tep} (sua tai cho). -> (ten da luu, so giay mau). Loi -> ValueError voi cau tieng Viet de hien thang."""
    nm = clean_name(name)
    if not nm:
        raise ValueError("Tên giọng đang trống.")
    if not src or not os.path.isfile(src):
        raise ValueError("Không thấy file mẫu.")
    hn = hn_reference(src)
    if nm == HN_NAME and hn is None:
        raise ValueError("Nữ Bắc Ấm cần đúng file mẫu của giọng này. Hãy chọn lại mẫu hoặc đặt tên khác.")
    if nm in voices and not overwrite:
        raise ValueError("Đã có giọng tên «%s»." % nm)
    os.makedirs(ref_dir, exist_ok=True)
    fn = file_for(nm)
    for other, f in voices.items():                               # hai ten khac nhau nhung cung ra mot ten tep (vd 'A b' va 'A_b'): them hau to de khong ghi de giong kia
        if other != nm and f == fn:
            fn = os.path.splitext(fn)[0] + "_2.wav"
    dst = os.path.join(ref_dir, fn)
    tmp = dst + ".tmp.wav"
    try:
        if hn is not None:
            with wave.open(tmp, "wb") as w:
                w.setparams((1, 2, hn[0], 0, "NONE", "not compressed"))
                w.writeframes(hn[1])
        elif ffmpeg:
            try:
                _convert(ffmpeg, src, tmp, max_sec, CLEAN)
                cleaned = (wav_seconds(tmp) or 0) >= MIN_SEC
            except ValueError:                                    # ffmpeg qua cu khong co bo loc / file la
                cleaned = False
            if not cleaned:
                _convert(ffmpeg, src, tmp, max_sec)
        elif os.path.splitext(src)[1].lower() == ".wav":
            shutil.copyfile(src, tmp)
        else:
            raise ValueError("Cần ffmpeg để đổi file này sang WAV (Auto Studio tự tải ffmpeg khi bạn đọc / nghe thử lần đầu). Hoặc chọn file .wav.")
        sec = wav_seconds(tmp)
        if sec is not None and sec < MIN_SEC:
            raise ValueError("File mẫu quá ngắn (%.1f giây). Cần khoảng 3–8 giây giọng sạch, một người nói." % sec)
        if sec is not None and sec > max_sec + 0.5:
            raise ValueError("File WAV dài %.0f giây. Hãy chọn đoạn 3–8 giây (hoặc file mp3 / m4a để app tự cắt)." % sec)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    voices[nm] = fn
    if hn is not None and hn[0] == 48000 and nm != TM_NAME:
        _add_narrator(voices, ref_dir, hn)
    return nm, (sec if sec is not None else 0.0)


def _add_narrator(voices, ref_dir, hn):
    """Tao them giong «Nữ Thuyết Minh» canh giong chinh (cung mau). Khong de len giong khac trung ten."""
    fn = file_for(TM_NAME)
    if voices.get(TM_NAME, fn) != fn or any(f == fn for o, f in voices.items() if o != TM_NAME):
        return
    with wave.open(os.path.join(ref_dir, fn), "wb") as w:
        w.setparams((1, 2, hn[0], 0, "NONE", "not compressed"))
        w.writeframes(hn[1] + TM_PAD)
    voices[TM_NAME] = fn


def rename(voices, ref_dir, old, new):
    """Doi ten giong (doi ca ten tep cho khop). -> ten moi da luu. Ten moi trung giong khac -> ValueError."""
    nm = clean_name(new)
    if old not in voices:
        raise ValueError("Không thấy giọng «%s»." % old)
    if not nm:
        raise ValueError("Tên giọng đang trống.")
    if nm == old:
        return old
    if nm in voices:
        raise ValueError("Đã có giọng tên «%s»." % nm)
    src = os.path.join(ref_dir, voices[old])
    fn = file_for(nm)
    if any(f == fn for o, f in voices.items() if o != old):
        fn = os.path.splitext(fn)[0] + "_2.wav"
    if os.path.isfile(src):
        os.replace(src, os.path.join(ref_dir, fn))
    voices[nm] = fn if os.path.isfile(os.path.join(ref_dir, fn)) else voices[old]
    del voices[old]
    return nm


def remove(voices, ref_dir, name):
    """Xoa giong (va tep mau neu khong giong nao khac dung chung tep do). -> True neu da xoa."""
    fn = voices.pop(name, None)
    if fn is None:
        return False
    if not any(f == fn for f in voices.values()):
        try:
            p = os.path.join(ref_dir, fn)
            if os.path.isfile(p):
                os.remove(p)
        except OSError:
            pass
    return True
