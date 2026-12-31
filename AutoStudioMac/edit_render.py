"""Render the AutoStudio Edit timeline without opening or changing CapCut."""
import copy, math, os, re, shutil, subprocess, tempfile, time, unicodedata
from functools import lru_cache
from pathlib import Path

import edit_adjust
import edit_blend
import edit_vfx
import edit_keyframes as KF
import edit_mask
import edit_shapes

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
VIDEO = {".mp4",".mov",".mkv",".m4v",".avi",".webm",".mts"}
PICTURE = {".png",".jpg",".jpeg",".jfif",".webp",".bmp",".tif",".tiff"}
ANIMATED = {".gif",".apng"}  # chi dung lam lop dan (nhan dan dong), khong lam clip nen
LAYER_PICTURE = PICTURE | ANIMATED
ENTER = ("Không","Mờ dần","Bật nảy","Phóng to","Xoay vào","Trượt từ trái","Trượt từ phải","Trượt từ dưới","Rơi từ trên")
LOOP = ("Không","Nhịp đập","Lắc lư","Nảy lên xuống","Bồng bềnh","Xoay chậm","Nhấp nháy")
EXIT = ("Không","Mờ dần","Thu nhỏ","Trượt xuống")
# Hoat anh rieng cho CHU (2.6.35, kieu CapCut): them vao cac bo tren; anh / nhan dan van dung bo goc
TEXT_ENTER = ENTER + ("Trượt từ trên","Phóng từ lớn","Lật dọc vào","Lật ngang vào","Nhòe vào","Giãn chữ vào","Xoay nghiêng vào","Nảy từ dưới","Hiện dần sáng")
TEXT_LOOP = LOOP + ("Rung","Phát sáng","Co giãn ngang","Đập mạnh","Đổi màu","Lấp lánh","Lắc ngang","Sóng nhẹ")
TEXT_EXIT = EXIT + ("Trượt lên","Trượt sang trái","Trượt sang phải","Phóng to biến mất","Xoay ra","Nhòe ra","Lật ra","Thu chữ lại")
# 2.6.36: kieu chay TUNG CHU / TUNG TU (kieu CapCut) va chu chay ngang
CHAR_ENTER = ("Đánh máy","Hiện từng chữ","Hiện từng từ","Từng từ mờ dần","Phóng từng chữ","Nảy từng chữ","Nhòe từng chữ","Sáng từng chữ","Bung từng từ","Hiện từ giữa","Lật từng chữ","Nhòe từng từ")
CHAR_LOOP = ("Chạy ngang sang trái","Chạy ngang sang phải","Chạy dọc lên","Chạy dọc xuống","Sóng chữ","Đổi màu từng chữ","Nhấp nháy từng chữ","Nhảy từng chữ","Tô màu chạy")
MARQUEE = ("Chạy ngang sang trái","Chạy ngang sang phải","Chạy dọc lên","Chạy dọc xuống")
CHAR_EXIT = ("Xóa từng chữ","Mờ từng chữ","Thu nhỏ từng chữ","Tắt từng từ")
TEXT_ENTER += CHAR_ENTER
TEXT_LOOP += CHAR_LOOP
TEXT_EXIT += CHAR_EXIT
CHAR_ANIMS = frozenset(CHAR_ENTER + CHAR_LOOP + CHAR_EXIT) - set(MARQUEE)
RES_SHORT = {"480P":480,"720P":720,"1080P":1080,"2K":1440,"4K":2160,"Theo khung hình":0}
QUALITY = ("Thấp","Được đề xuất","Cao","Tùy chỉnh")
CODECS = ("H.264","HEVC (H.265)")
FORMATS = ("mp4","mov")
AUDIO_FORMATS = ("mp3","aac","wav")           # xuat RIENG am thanh (render_audio): khong can video
FPS_CHOICES = (24,25,30,50,60)
AUDIO_CHOICES = ("AAC 128 kbps","AAC 192 kbps","AAC 320 kbps","Không âm thanh")
ENCODERS = ("Tự động (GPU rồi CPU)","Chỉ CPU")
JOBS_AUTO = "Tự động theo máy"
JOBS_CHOICES = (JOBS_AUTO,"3","4","5","6")       # so lenh ffmpeg chay CUNG LUC khi xuat bang card do hoa: x3..x6 (0 = tu dong theo so nhan CPU, xem edit_parallel.auto_jobs)
EXPORT_DEFAULTS = {"res":"1080P","quality":"Được đề xuất","custom_mbps":10.0,"codec":"H.264","fmt":"mp4","fps":30,"encoder":ENCODERS[0],"audio":"AAC 192 kbps",
                   "cover":False,"srt":False,"mp3":False,"gif":False,"jobs":0}
_CRF = {"x264":(26,21,17),"x265":(29,24,20),"nvenc":(28,23,19),"qsv":(28,23,19),"amf":(30,25,21)}
# Original, local presets: only EQ/dynamics, no tempo, pitch, delay or tail.
VOICE_PRESETS = {
    "Không": (),
    "Ngọt ngào": (
        "highpass=f=72", "equalizer=f=260:t=o:w=1.25:g=1.5",
        "equalizer=f=3100:t=o:w=1.15:g=-1.6", "treble=f=7100:g=-3",
        "acompressor=threshold=0.16:ratio=1.75:attack=14:release=145:makeup=1.10",
    ),
    "Ấm áp": (
        "highpass=f=58", "bass=f=175:g=3.2",
        "equalizer=f=420:t=o:w=0.9:g=-1.1", "treble=f=5000:g=-1.8",
        "acompressor=threshold=0.18:ratio=1.8:attack=20:release=135:makeup=1.05",
    ),
    "Rõ lời": (
        "highpass=f=98", "equalizer=f=300:t=o:w=1.3:g=-2.6",
        "equalizer=f=2750:t=o:w=1.1:g=3", "equalizer=f=7600:t=o:w=0.85:g=-1.2",
        "acompressor=threshold=0.13:ratio=2.2:attack=8:release=115:makeup=1.12",
    ),
}
VOICE_PRESETS.update({                         # them bo loc giong (chi EQ / nen tieng: khong doi do dai, khong tre)
    "Trong trẻo": ("highpass=f=90", "equalizer=f=4200:t=o:w=1.2:g=2.6", "treble=f=9000:g=1.5", "acompressor=threshold=0.15:ratio=2:attack=10:release=120:makeup=1.08"),
    "Trầm": ("highpass=f=45", "bass=f=140:g=4.5", "treble=f=6000:g=-2.5"),
    "Sáng": ("highpass=f=110", "equalizer=f=3500:t=o:w=1.3:g=3.2", "treble=f=8000:g=2.5"),
    "Podcast": ("highpass=f=85", "equalizer=f=220:t=o:w=1:g=1.8", "equalizer=f=3000:t=o:w=1.2:g=2", "acompressor=threshold=0.1:ratio=3:attack=6:release=100:makeup=1.25"),
    "Phát thanh viên": ("highpass=f=70", "bass=f=160:g=2.5", "equalizer=f=2600:t=o:w=1:g=2.4", "acompressor=threshold=0.09:ratio=3.5:attack=5:release=90:makeup=1.3"),
    "Mềm mại": ("highpass=f=80", "equalizer=f=2800:t=o:w=1.4:g=-2.4", "treble=f=6500:g=-3.5", "acompressor=threshold=0.2:ratio=1.6:attack=20:release=160:makeup=1.04"),
    "Mạnh mẽ": ("highpass=f=60", "bass=f=120:g=3", "equalizer=f=1800:t=o:w=1:g=2.5", "acompressor=threshold=0.08:ratio=4:attack=4:release=80:makeup=1.35"),
    "Giảm xì": ("highpass=f=80", "deesser=i=0.55:m=0.6:f=0.5:s=o",),
    "Ấm trầm": ("highpass=f=50", "bass=f=200:g=3.6", "equalizer=f=900:t=o:w=1:g=-1.5", "treble=f=5200:g=-2.2"),
    "Gần micro": ("highpass=f=40", "bass=f=110:g=5", "equalizer=f=4500:t=o:w=1:g=1.5", "acompressor=threshold=0.12:ratio=2.5:attack=8:release=110:makeup=1.15"),
})
VOICE_CHOICES = tuple(VOICE_PRESETS)


def _pitch(st):
    f = 2 ** (st / 12)
    return (f"asetrate={round(48000 * f)}", "aresample=48000", f"atempo={1 / f:.6f}")


# Hieu ung giong (cong thuc rieng): doi cao do giu do dai, vang, rung, loa, dien thoai, robot...
VOICE_EFFECTS = {
    "Không": (),
    "Sóc chuột": (*_pitch(7), "highpass=f=180"),
    "Trẻ con": (*_pitch(4), "treble=f=5000:g=2"),
    "Giọng nữ hóa": (*_pitch(3), "equalizer=f=3000:t=o:w=1:g=1.5"),
    "Giọng nam hóa": (*_pitch(-3), "bass=f=150:g=2"),
    "Giọng trầm": (*_pitch(-4),),
    "Quái vật": (*_pitch(-7), "bass=f=120:g=4", "acompressor=threshold=0.1:ratio=3:attack=5:release=80:makeup=1.2"),
    "Robot": ("afftfilt=real='hypot(re,im)*cos(0)':imag='hypot(re,im)*sin(0)':win_size=512:overlap=0.75", "volume=3"),
    "Tiếng vang": ("aecho=0.8:0.7:120:0.35",),
    "Hang động": ("aecho=0.8:0.85:60|130|210:0.5|0.35|0.25",),
    "Hội trường": ("aecho=0.8:0.9:90|180|300|420:0.4|0.3|0.2|0.12", "lowpass=f=7000"),
    "Micro karaoke": ("aecho=0.8:0.6:40|80:0.3|0.2", "bass=f=150:g=2"),
    "Loa phóng thanh": ("highpass=f=500", "lowpass=f=3500", "acompressor=threshold=0.08:ratio=6:attack=2:release=50:makeup=2", "asoftclip=type=tanh"),
    "Điện thoại": ("highpass=f=300", "lowpass=f=3400", "acompressor=threshold=0.12:ratio=3:attack=5:release=80:makeup=1.3"),
    "Radio cũ": ("highpass=f=400", "lowpass=f=2800", "acrusher=bits=8:mix=0.35:mode=log", "acompressor=threshold=0.1:ratio=4:attack=4:release=60:makeup=1.4"),
    "Lofi": ("highpass=f=150", "lowpass=f=3200", "acrusher=bits=10:mix=0.5"),
    "Dưới nước": ("flanger=delay=0:depth=5:regen=0:width=100:speed=1.5", "lowpass=f=500", "volume=1.4"),
    "Rung giọng": ("flanger=delay=0:depth=3:regen=0:width=100:speed=6",),
    "Nhấp nhô": ("tremolo=f=8:d=0.6",),
    "Người ngoài hành tinh": (*_pitch(2), "flanger=delay=2:depth=4:speed=0.8"),
    "Hợp xướng": ("chorus=0.6:0.9:50|60:0.4|0.32:0.25|0.4:2|2.3",),
    "Ma quái": (*_pitch(-2), "aphaser=type=t:speed=0.5", "aecho=0.8:0.8:150|300:0.4|0.25", "volume=3.5"),
    "Phaser": ("aphaser=speed=0.7:decay=0.5",),
    "Méo tiếng": ("volume=2.2", "asoftclip=type=atan", "volume=0.6"),
}
VOICE_EFFECT_CHOICES = tuple(VOICE_EFFECTS)
VOICE_GAIN_MAX = 6.3  # TTS input allows up to +15.9 dB


def voice_rate(clip):
    return clamp(clip.get("speed",1),.5,2)


def baked_voice_rate(clip):
    """TTS tempo on disk, used for display, never reapplied during rendering."""
    return clamp(clip.get("tts_rate",1),.5,2.5)


def displayed_voice_rate(clip):
    return round(baked_voice_rate(clip)*voice_rate(clip),3)


def relative_voice_rate(clip, displayed):
    displayed=float(str(displayed).replace(",","."))
    baked=baked_voice_rate(clip)
    if abs(displayed-displayed_voice_rate(clip))<.0005:return voice_rate(clip)
    value=displayed/baked
    if not .5-1e-6<=value<=2.+1e-6:
        raise ValueError(f"Tốc độ lớp này từ {baked*.5:g} đến {baked*2:g}×.")
    return clamp(value,.5,2.)


def voice_semitones(clip):
    """Cao do rieng (nua cung, -12..+12), khong doi toc do; 0 neu thieu hoac sai."""
    try:
        return clamp(float(clip.get("semitones",0) or 0),-12,12)
    except (TypeError,ValueError):
        return 0.


def voice_shift(clip):
    """asetrate doi cao do, atempo tra lai do dai cu: do dai giong khong doi nen Tu can audio khong lech."""
    st=voice_semitones(clip)
    if abs(st)<.01:
        return ()
    f=2**(st/12)
    return (f"asetrate={round(48000*f)}","aresample=48000",f"atempo={1/f:.6f}")


def voice_in(clip):
    """Giay dau cua tep nguon bi bo (cat dau bang phim Q); 0 neu khong co hoac sai."""
    try:
        return max(0.,float(clip.get("in",0) or 0))
    except (TypeError,ValueError):
        return 0.


def voice_filters(clip):
    rate=voice_rate(clip)
    speed=f"asetrate={round(48000*rate)},aresample=48000" if clip.get("pitch") else f"atempo={rate:.6f}"
    preset=clip.get("voice_fx")
    preset=preset if isinstance(preset,str) else "Không"
    head=voice_in(clip)
    skip=(f"atrim=start={head:.6f}","asetpts=PTS-STARTPTS") if head>.001 else ()      # cat dau: bo `in` giay dau cua tep nguon, phan con lai van dung cho cu tren timeline
    eff=clip.get("voice_eff")
    eff=eff if isinstance(eff,str) else "Không"
    return ",".join((*skip,"aresample=48000","aformat=channel_layouts=stereo",speed,*voice_shift(clip),*VOICE_PRESETS.get(preset,()),*VOICE_EFFECTS.get(eff,())))


def voice_sample(ff, clip, dest, at, seconds=6.0):
    """Export the selected voice only, using exactly the Edit export filter chain."""
    length=float(clip["end"])-float(clip["start"])
    offset=max(0.,float(at)-float(clip["start"]))
    # Reset to the clip start if selected outside it or too close to its end.
    if offset>=max(0.,length-.2):
        offset=0.
    seek=max(0.,offset*voice_rate(clip))
    duration=min(max(.05,length-offset),max(.05,min(float(seconds),8.0)))
    gain=clamp(clip.get("gain",1),0,VOICE_GAIN_MAX)
    af=voice_filters(clip)+f",volume={gain:.4f},alimiter=limit=0.95:level=0:latency=1"
    proc=subprocess.run([str(ff),"-y","-nostdin","-loglevel","error","-ss",f"{seek:.5f}","-i",str(clip["path"]),
                         "-vn","-af",af,"-t",f"{duration:.5f}","-map","0:a:0","-c:a","pcm_s16le",str(dest)],
                        stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=NOWIN,timeout=30)
    if proc.returncode:
        raise RuntimeError("Không nghe thử được: "+proc.stderr.decode("utf-8","replace").strip()[-500:])


def out_size(p,opts):
    """Kich thuoc anh ra: giu ti le cua khung, canh ngan = do phan giai chon (chan, chia het cho 2)."""
    w0,h0=SIZES[p["size"]]
    short=RES_SHORT.get((opts or {}).get("res","Theo khung hình"),0)
    if not short:return w0,h0
    k=short/min(w0,h0)
    return max(2,round(w0*k/2)*2),max(2,round(h0*k/2)*2)
def est_mbps(w,h,fps,codec,quality,custom=10.0):
    """Uoc luong toc do bit video (Mbps) de bao dung luong; 'Duoc de xuat' ~ 8 Mbps cho 1080p30 H.264."""
    if quality=="Tùy chỉnh":return max(.2,float(custom))
    base=(8.0 if codec.startswith("H.264") else 5.2)*((w*h)/(1920*1080))**.9*(fps/30)**.6
    return base*{"Thấp":.5,"Được đề xuất":1.0,"Cao":1.8}.get(quality,1.0)
def est_size_mb(p,opts):
    w,h=out_size(p,opts);dur=length(p)
    aud=0 if opts.get("audio")=="Không âm thanh" else int(re.search(r"(\d+)",opts.get("audio","192")).group(1))/1000
    return (est_mbps(w,h,int(opts.get("fps",30)),opts.get("codec","H.264"),opts.get("quality"),opts.get("custom_mbps",10))+aud)*dur/8
def encoder_threads():
    """So luong cho bo ma hoa CPU: dung het nhan (toi da 12) thay vi co dinh 4; may it nhan van it nhat 4 nhu truoc."""
    return min(12,max(4,os.cpu_count() or 4))
def video_args(encoder,codec,quality,custom,hevc_tag=True):
    hevc=codec.startswith("HEVC");q=QUALITY.index(quality) if quality in QUALITY[:3] else 1
    key={"cpu":"x265" if hevc else "x264"}.get(encoder,encoder)
    crf=_CRF[key][q]
    br=[] if quality!="Tùy chỉnh" else ["-b:v",f"{float(custom):.2f}M","-maxrate",f"{float(custom)*1.25:.2f}M","-bufsize",f"{float(custom)*2:.2f}M"]
    if encoder=="cpu":
        a=["-c:v","libx265" if hevc else "libx264","-preset","veryfast"]+(br if br else ["-crf",str(crf)])
        if hevc:a+=["-x265-params","log-level=error"]
    elif encoder=="nvenc":
        a=["-c:v","hevc_nvenc" if hevc else "h264_nvenc","-preset","p3","-rc","vbr"]+(br if br else ["-cq",str(crf),"-b:v","0"])
    elif encoder=="qsv":
        a=["-c:v","hevc_qsv" if hevc else "h264_qsv","-preset","veryfast"]+(br if br else ["-global_quality",str(crf)])
    else:
        a=["-c:v","hevc_amf" if hevc else "h264_amf","-quality","speed"]+(br if br else ["-rc","cqp","-qp_i",str(crf),"-qp_p",str(crf+2)])
    if hevc and hevc_tag:a+=["-tag:v","hvc1"]
    return a
def srt_text(layers):
    rows=sorted((o for o in layers if o.get("kind")=="text" and str(o.get("text","")).strip()),key=lambda o:o.get("start",0))
    def ts(t):
        ms=max(0,round(float(t)*1000));return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
    return "".join(f"{i}\n{ts(o['start'])} --> {ts(o['end'])}\n{str(o['text']).strip()}\n\n" for i,o in enumerate(rows,1))

def txt_text(layers):
    """Phu de dang TXT: moi dong phu de mot dong (theo thu tu thoi gian), khong moc gio."""
    rows=sorted((o for o in layers if o.get("kind")=="text" and str(o.get("text","")).strip()),key=lambda o:o.get("start",0))
    return "".join(" ".join(str(o["text"]).split())+"\n" for o in rows)

def layer_turn(o):
    """Goc xoay (do, theo chieu kim) cua lop anh / video chong."""
    try:
        return clamp(float(o.get("rot",0) or 0),-3600,3600)
    except (TypeError,ValueError):
        return 0.


def opacity(o):
    """Do ro cua chu / nhan dan / anh: 0 (trong suot) .. 1 (ro han, mac dinh). Sai kieu thi coi nhu 1."""
    try:
        return clamp(float(o.get("opacity",1)),0,1)
    except (TypeError,ValueError):
        return 1.


def ass_alphas(o,base_shadow=0):
    """(alpha chu+vien, alpha bong) dang ASS cho do ro cua lop; None neu ro han. Bong giu muc 'mo san' cua kieu chu roi nhan them do ro."""
    op=opacity(o)
    if op>=.999:
        return None
    return round((1-op)*255),round(255-(255-base_shadow)*op)


def has_anim(o):
    return any(o.get(k) not in (None,"","Không") for k in ("anim_in","anim_loop","anim_out"))
SIZES = {"1920 × 1080": (1920,1080), "1080 × 1920": (1080,1920), "1080 × 1080": (1080,1080), "1280 × 720": (1280,720),
         "1440 × 1080": (1440,1080), "1080 × 1440": (1080,1440), "1080 × 1350": (1080,1350), "2520 × 1080": (2520,1080)}      # 4 khoa dau giu nguyen thu tu (tep cu / kiem thu dua vao); 4:3, 3:4, 4:5, 21:9 them sau
# Ti le khung hinh hien o menu duoi trinh phat (nhu CapCut): (nhan, khoa SIZES). Chon ti le -> dat do phan giai chuan cua ti le do.
RATIOS = (("16:9","1920 × 1080"),("9:16","1080 × 1920"),("1:1","1080 × 1080"),("4:3","1440 × 1080"),("3:4","1080 × 1440"),("4:5","1080 × 1350"),("21:9","2520 × 1080"),("16:9 · HD","1280 × 720"))

def ratio_label(size):
    """Nhan ti le cua mot khoa SIZES (vd. «16:9»); khung la thi ghi ti le gan dung dang «2.4:1»."""
    for name,key in RATIOS:
        if key==size:return name
    w,h=SIZES[size]
    for name,key in RATIOS:
        a,b=SIZES[key]
        if abs(a*h-b*w)<=.004*b*w:return name.split(" ")[0]
    return f"{w/h:.2f}:1"

ZOOM_MIN,ZOOM_MAX=.1,4.        # thu phong clip hang Video so voi luc vua khung (1 = vua khung): nho nhat 10 %, lon nhat 400 %
def clip_zoom(c):
    try:v=float(c.get("zoom",1.))
    except (TypeError,ValueError):return 1.
    return clamp(v,ZOOM_MIN,ZOOM_MAX) if v==v else 1.
def clip_shift(c):
    """Do lech tam hinh so voi tam khung, theo ti le khung (-1..1): ngang, doc."""
    out=[]
    for k in ("ox","oy"):
        try:v=float(c.get(k,0.))
        except (TypeError,ValueError):v=0.
        out.append(clamp(v,-1.,1.) if v==v else 0.)
    return tuple(out)
def has_xform(c):
    """Clip hang Video co bi keo / co gian khoi cho vua khung khong."""
    if c.get("gap"):return False
    ox,oy=clip_shift(c)
    return abs(clip_zoom(c)-1)>=.001 or abs(ox)>=.0005 or abs(oy)>=.0005
PUNCH_LEN=.32        # giay: cu "giat zoom" (dau canh / chu nhan manh) thu ve 100 % trong khoang nay
TRANS_LEN=edit_vfx.TRANS_LEN      # chuyen canh vao o dau clip (giay mac dinh): chop trang / chop den cua Tu dung + cac kieu moi (edit_vfx)
def _num(c,k,lim,default=0.):
    try:v=float(c.get(k,default) if c.get(k) is not None else default)
    except (TypeError,ValueError):return default
    return clamp(v,-lim,lim) if v==v else default
def clip_motion(c):
    """(push, punch) cua clip hang Video: push = phong / thu cham dan het clip (+0.08 = to dan them 8 %, -0.08 = tu 108 % thu ve 100 %),
    punch = giat zoom o dau canh (+0.12 = mo canh o 112 % roi thu ve 100 % trong PUNCH_LEN giay). Khong co thi (0, 0)."""
    return _num(c,"push",.5),_num(c,"punch",.6)
def clip_beats(c):
    """Cac moc (giay tinh tu dau clip) giat zoom them theo chu nhan manh: [(giay, muc)]."""
    out=[]
    for b in c.get("beats") or ():
        try:t,k=(float(b[0]),float(b[1])) if isinstance(b,(list,tuple)) else (float(b),.1)
        except (TypeError,ValueError,IndexError):continue
        if t==t and k==k and t>=0:out.append((t,clamp(k,0,.5)))
    return out[:8]
def clip_focus(c,u):
    """Diem khung hinh huong toi khi phong (0..1 ngang, doc): tam chu the (fx, fy) + lia ngang `pan` theo tien do u (0..1)."""
    fx=clamp(_num(c,"fx",1.,.5),0.,1.);fy=clamp(_num(c,"fy",1.,.5),0.,1.)
    return clamp(fx+_num(c,"pan",1.)*(u-.5),0.,1.),fy
def has_motion(c):
    if c.get("gap"):return False
    push,punch=clip_motion(c)
    return abs(push)>=.001 or abs(punch)>=.001 or abs(_num(c,"zb",1.))>=.001 or bool(clip_beats(c)) or abs(_num(c,"pan",1.))>=.001
def motion_factor(c,sec,whole):
    """He so phong cua khung tai giay `sec` tinh tu dau clip (clip dai `whole` giay tren timeline). Cung cong thuc voi motion_filter (xuat)."""
    push,punch=clip_motion(c);whole=max(.05,float(whole));sec=float(sec);u=clamp(sec/whole,0.,1.)
    f=(1.+_num(c,"zb",1.))*(1.+push*u if push>=0 else 1.-push*(1.-u))
    if punch:
        k=max(0.,1.-sec/PUNCH_LEN);f*=1.+punch*k*k
    for t,k in clip_beats(c):
        if sec>=t:
            q=max(0.,1.-(sec-t)/PUNCH_LEN);f*=1.+k*q*q
    return max(1.,f)
def motion_filter(w,h,c,lo,whole,tag="m"):
    """Loc ffmpeg cho phong cham / giat zoom / lia ngang: phong ca khung theo thoi gian roi lay dung w x h quanh diem chu the (khung luon kin).
    lo = giay da troi qua cua clip truoc doan nay (xuat song song cat giua clip).
    Khong dung crop sau scale eval=frame: crop giu kich thuoc dau vao luc khoi tao nen x / y bi kep ve 0 -> zoom luon lech ve goc tren trai.
    Thay bang overlay eval=frame (doc kich thuoc tung khung) dan hinh da phong len chinh khung goc w x h. `tag` = nhan rieng cho tung clip trong do thi."""
    push,punch=clip_motion(c);whole=max(.05,float(whole))
    T=f"(t+{float(lo):.6f})"
    u=f"min(1,max(0,{T}/{whole:.6f}))"
    f=f"(1+{_num(c,'zb',1.):.5f})*"+(f"(1+{push:.5f}*{u})" if push>=0 else f"(1+{-push:.5f}*(1-{u}))")
    if abs(punch)>=.001:f+=f"*(1+{punch:.5f}*pow(max(0,1-{T}/{PUNCH_LEN}),2))"
    for t,k in clip_beats(c):
        f+=f"*(1+{k:.5f}*if(gte({T},{t:.4f}),pow(max(0,1-({T}-{t:.4f})/{PUNCH_LEN}),2),0))"
    f=f"max(1,{f})"
    fx=clamp(_num(c,"fx",1.,.5),0.,1.);fy=clamp(_num(c,"fy",1.,.5),0.,1.);pan=_num(c,"pan",1.)
    px=f"min(1,max(0,{fx:.4f}+{pan:.4f}*({u}-0.5)))" if abs(pan)>=.001 else f"{fx:.4f}"
    a,b,z=f"mza{tag}",f"mzb{tag}",f"mzz{tag}"
    return (f"setpts=PTS-STARTPTS,split[{a}][{b}];"
            f"[{b}]scale=w='2*trunc(({w}*{f}+1)/2)':h='2*trunc(({h}*{f}+1)/2)':eval=frame[{z}];"
            f"[{a}][{z}]overlay=x='-(w-W)*{px}':y='-(h-H)*{fy:.4f}':eval=frame:format=yuv420,setsar=1")
def bgmask_input(o,skip,tail):
    """(tham so dau vao ffmpeg, None) cua video mat na nguoi cho video chong da «Xóa nền người»; [] neu khong co."""
    mk=o.get("bgmask")
    if not mk or not os.path.isfile(str(mk)):return []
    off=max(0.,float(o.get("in",0))-float(o.get("bgmask_in",0))+skip)
    return ["-ss",f"{off:.3f}","-t",f"{tail:.3f}","-i",str(mk)]
CHROMA={"Xanh lá":"0x00FF00","Xanh dương":"0x0047BB"}
def chroma_filter(o):
    """Xoa nen phong xanh cua video chong (kieu CapCut «Xóa nền màu»): '' neu khong bat."""
    col=CHROMA.get(o.get("ck"))
    if not col:return ""
    sim=clamp(o.get("ck_sim",.14),.01,.6)
    return f"chromakey={col}:{sim:.3f}:0.06,"
def chroma_key(im,o):
    """Khung xem: xoa nen mau tren anh PIL RGBA (gan dung bo loc chromakey cua ffmpeg: khoang cach mau tren mat phang Cb / Cr)."""
    col=CHROMA.get(o.get("ck"))
    if not col:return im
    import numpy as np
    from PIL import Image
    sim=clamp(o.get("ck_sim",.14),.01,.6)
    rgb=int(col,16);key=Image.new("RGB",(1,1),((rgb>>16)&255,(rgb>>8)&255,rgb&255)).convert("YCbCr").getpixel((0,0))
    ycc=np.asarray(im.convert("RGB").convert("YCbCr"),dtype=np.float32)
    d=np.hypot(ycc[:,:,1]-key[1],ycc[:,:,2]-key[2])/255.
    a=np.clip((d-sim)/.06,0,1)
    out=im.convert("RGBA");arr=np.asarray(out).copy();arr[:,:,3]=(arr[:,:,3]*a).astype("uint8")
    return Image.fromarray(arr,"RGBA")
def denoise_chain(c):
    """Loc tieng goc cua clip: «Giảm tiếng ồn» va «Chuẩn hóa độ lớn» (-14 LUFS, muc YouTube / TikTok), kieu CapCut."""
    if c.get("gap"):return ""
    out=",highpass=f=60,afftdn=nr=16:nf=-32" if c.get("dn") else ""
    if c.get("ln"):out+=",loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"           # loudnorm nang tan so len 192 kHz: ha lai 48 kHz
    return out
def clip_crop(c):
    """(trai, tren, phai, duoi) phan bi cat 0..0,45 cua clip; (0,0,0,0) neu khong cat."""
    v=c.get("crop")
    if not isinstance(v,(list,tuple)) or len(v)!=4 or c.get("gap"):return (0.,0.,0.,0.)
    return tuple(clamp(x,0.,.45) for x in v)
def crop_filter(c):
    l,t,r,b=clip_crop(c)
    if max(l,t,r,b)<.001:return ""
    return f"crop=w='trunc(iw*{1-l-r:.5f}/2)*2':h='trunc(ih*{1-t-b:.5f}/2)*2':x='iw*{l:.5f}':y='ih*{t:.5f}',"
def crop_image(im,c):
    l,t,r,b=clip_crop(c)
    if max(l,t,r,b)<.001:return im
    W,H=im.size
    return im.crop((round(W*l),round(H*t),max(round(W*l)+2,round(W*(1-r))),max(round(H*t)+2,round(H*(1-b)))))
def smooth_filter(c):
    """Cai thien chat luong: khu nhieu nhe + lam net (ca khung). Lam min / trang / hong da: skin_filter."""
    if c.get("gap"):return ""
    return "hqdn3d=1.5:1.5:4:4,unsharp=5:5:0.7:5:5:0," if c.get("enh") else ""
def smooth_preview(im,c):
    """Khung xem gan dung cua cai thien chat luong."""
    from PIL import ImageFilter
    return im.filter(ImageFilter.UnsharpMask(radius=2,percent=70,threshold=2)) if c.get("enh") else im
SKIN_CB=(77,127);SKIN_CR=(133,173)      # vung mau da trong YCbCr (cach nhan da co dien)
def skin_amounts(c):
    """(lam min, trang da, hong hao) 0..1 cua clip."""
    out=[]
    for k in ("sm","skw","skr"):
        try:out.append(clamp(float(c.get(k,0) or 0),0,100)/100)
        except (TypeError,ValueError):out.append(0.)
    return (0.,0.,0.) if c.get("gap") or max(out)<=.004 else tuple(out)
def _skin_curve(white,rosy):
    """(gamma, he so kenh do, he so kenh xanh la) ap len vung da."""
    return 1/(1+.45*white),1+.06*rosy,1-.035*rosy
def skin_filter(c,tag=0):
    """Lam dep da (kieu CapCut «Chỉnh sửa»): min (bilateral: giu net vien) / trang / hong CHI tren vung mau da, mat na mem; phan con lai giu nguyen."""
    smooth,white,rosy=skin_amounts(c)
    if not max(smooth,white,rosy):return ""
    n=f"sk{tag}";eff=[]
    if smooth:eff.append(f"bilateral=sigmaS={2+6*smooth:.2f}:sigmaR={.05+.1*smooth:.3f}:planes=1")
    if white or rosy:
        g,kr,kg=_skin_curve(white,rosy)
        ch=lambda k:f"'clip(255*pow(val/255,{g:.4f})*{k:.4f},0,255)'"
        eff.append(f"format=gbrp,lutrgb=r={ch(kr)}:g={ch(kg)}:b={ch(1.)},format=yuv444p")
    ramp=lambda r:f"'clip(min(val-{r[0]},{r[1]}-val)*32,0,255)'"
    return (f"format=yuv444p,split=3[{n}a][{n}b][{n}c];[{n}c]extractplanes=u+v[{n}u][{n}v];"
            f"[{n}u]lut=y={ramp(SKIN_CB)}[{n}um];[{n}v]lut=y={ramp(SKIN_CR)}[{n}vm];"
            f"[{n}um][{n}vm]blend=all_mode=darken,boxblur=3:1,format=gray[{n}m];"
            f"[{n}b]{','.join(eff)}[{n}e];"
            f"[{n}e][{n}m]alphamerge[{n}f];[{n}a][{n}f]overlay=format=yuv444,")
def skin_preview(im,c):
    """Khung xem gan dung cua lam min / trang / hong da (cung vung mau va duong cong voi ban xuat)."""
    smooth,white,rosy=skin_amounts(c)
    if not max(smooth,white,rosy):return im
    import numpy as np
    from PIL import ImageFilter, Image as _I
    im=im.convert("RGB")
    ycc=np.asarray(im.convert("YCbCr"),dtype=np.int16)
    ramp=lambda v,r:np.clip(np.minimum(v-r[0],r[1]-v)*32,0,255)
    mask=_I.fromarray(np.minimum(ramp(ycc[:,:,1],SKIN_CB),ramp(ycc[:,:,2],SKIN_CR)).astype("uint8"),"L").filter(ImageFilter.BoxBlur(2))
    eff=_I.blend(im,im.filter(ImageFilter.GaussianBlur(1+2*smooth)),.35+.45*smooth) if smooth else im
    if white or rosy:
        g,kr,kg=_skin_curve(white,rosy)
        eff=eff.point([min(255,round(255*(v/255)**g*k)) for k in (kr,kg,1.) for v in range(256)])
    return _I.composite(eff,im,mask)
def stab_filter(c):
    """Chong rung (kieu CapCut «Ổn định»): deshake cua ffmpeg, chi luc xuat."""
    return "deshake=rx=32:ry=32," if c.get("stab") and not c.get("gap") else ""
def trans_of(c):
    t=c.get("tr")
    return t if t in TRANS_LEN and not c.get("gap") else None
def trans_filter(c,lo,w=None,h=None,tag="t"):
    """Chuyen canh bang hinh o dau clip (khong co tieng): chop trang / chop den roi hien dan; kieu moi (phong, truot, quet, xoay...) o edit_vfx."""
    t=trans_of(c)
    if not t:return ""
    if t not in edit_vfx.OLD_TRANS:return edit_vfx.trans_ffmpeg(c,w,h,lo,tag) if w and h else ""
    if float(lo)>.001:return ""
    return f",fade=t=in:st=0:d={edit_vfx.trans_len(c):g}:color={'white' if t=='flash' else 'black'}"
def trans_alpha(c,sec):
    """(mau, do dam 0..1) cua lop chop phu len khung tai giay `sec` cua clip — khung xem dung cung cong thuc (chi chop trang / chop den)."""
    t=trans_of(c)
    if not t or t not in edit_vfx.OLD_TRANS:return None,0.
    d=edit_vfx.trans_len(c);return ("#ffffff" if t=="flash" else "#000000"),clamp(1.-float(sec)/d,0.,1.)
def blur_bg(c):
    """Clip dat nguyen hinh tren nen mo (thay vi phong to cat hai ben)."""
    return c.get("bg")=="blur" and not c.get("gap") and not has_xform(c)
def xform_rect(w,h,fw,fh,c):
    """Hop (x0,y0,x1,y1) cua hinh clip trong khung w x h khi hinh vua khung co kich thuoc fw x fh: giua khung + do lech, nhan thu phong.
    Cung mot cong thuc voi xform_filter (xuat) va edit_tab (khung xem / nut keo)."""
    z=clip_zoom(c);ox,oy=clip_shift(c);pw,ph=fw*z,fh*z
    cx=w/2+ox*w;cy=h/2+oy*h
    return cx-pw/2,cy-ph/2,cx+pw/2,cy+ph/2
def xform_filter(w,h,c):
    """Chuoi loc ffmpeg dat hinh cua clip: vua khung -> nhan he so thu phong -> cat phan nam trong khung -> dan vao nen den, lech theo (ox,oy).
    Chi dung kich thuoc khung nen khong can biet kich thuoc tep goc; thu phong lam tu tep goc (khong phong to ban da thu nho) nen van net. Xem trong khung xem: edit_tab.draw()."""
    z=clip_zoom(c);ox,oy=clip_shift(c)
    OX,OY=round(ox*w,2),round(oy*h,2)
    sg=lambda v:("+" if v>=0 else "-")+f"{abs(v):g}"
    px=f"(({w}-iw)/2{sg(OX)})";py=f"(({h}-ih)/2{sg(OY)})"
    k=f"min({w}/iw,{h}/ih)*{z:.4f}"
    return (f"scale=w='max(2,trunc(iw*{k}/2)*2)':h='max(2,trunc(ih*{k}/2)*2)',"
            f"crop=w='max(2,min(iw,{w}-{px})-max(0,-{px}))':h='max(2,min(ih,{h}-{py})-max(0,-{py}))':x='max(0,-{px})':y='max(0,-{py})',"
            f"pad=w={w}:h={h}:x='min(max(({w}-iw)/2{sg(OX)},0),{w}-iw)':y='min(max(({h}-ih)/2{sg(OY)},0),{h}-ih)':color=black")
LOOKS = ("Viền đen", "Bóng đổ", "Nền tối", "Vàng nổi", "Chữ thường",
         "Đỏ · viền trắng", "Cam · viền trắng", "Xanh · viền trắng", "Lục · viền đen",
         "Trắng · nền tím", "Đen · nền vàng", "Trắng · nền đỏ", "Đen · nền trắng")
BASIC_LOOKS = LOOKS                                   # 13 kieu goc (tab Tao video tu dong dung bo nay)
PLAIN_LOOK = LOOKS[4]        # "Chữ thường": chu trang nguyen, khong vien / bong / nen -> kieu mac dinh cua chu them tay
BUNDLED_FONTS = {"Bangers":"Bangers-Regular.ttf","Be Vietnam Pro":"bevietnampro.ttf","Anton":"anton.ttf",
                 "Montserrat":"montserrat.ttf","Lato":"lato.ttf","Open Sans":"opensans.ttf","Barlow":"barlow.ttf",
                 "Lora":"lora.ttf","Lexend":"lexend.ttf","Nunito":"nunito.ttf","Oswald":"oswald.ttf",
                 "Montserrat Bold":"montserrat-bold.ttf","Montserrat ExtraBold":"Montserrat-ExtraBold.ttf","Oswald Bold":"oswald-bold.ttf","Barlow Bold":"barlow-bold.ttf","Barlow Italic":"barlow-italic.ttf","Barlow Bold Italic":"barlow-bold-italic.ttf",
                 "Paytone One":"paytoneone.ttf","Baloo 2 ExtraBold":"baloo2-extrabold.ttf","Grandstander ExtraBold":"grandstander-extrabold.ttf",
                 # 2.6.35: them phong mien phi (SIL OFL, Google Fonts) du dau tieng Viet — viet tay, thu phap, tieu de, hoat hinh
                 "Pacifico":"pacifico.ttf","Lobster":"lobster.ttf","Kanit Bold":"kanit-bold.ttf","Kanit Black":"kanit-black.ttf","Patrick Hand":"patrickhand.ttf","Itim":"itim.ttf","Pattaya":"pattaya.ttf","Sriracha":"sriracha.ttf","Charm Bold":"charm-bold.ttf","Mali Bold":"mali-bold.ttf","Chakra Petch Bold":"chakrapetch-bold.ttf","Bai Jamjuree Bold":"baijamjuree-bold.ttf","Prompt Bold":"prompt-bold.ttf","Prompt Black":"prompt-black.ttf","Mitr Medium":"mitr-medium.ttf","Coiny":"coiny.ttf","Bungee":"bungee.ttf","Lalezar":"lalezar.ttf","Chonburi":"chonburi.ttf","Srisakdi Bold":"srisakdi-bold.ttf","Pangolin":"pangolin.ttf","Philosopher Bold":"philosopher-bold.ttf","Sedgwick Ave":"sedgwickave.ttf","Dancing Script":"dancingscript.ttf","Comfortaa":"comfortaa.ttf","Playfair Display":"playfairdisplay.ttf","Roboto":"roboto.ttf","Inter":"inter.ttf","Exo 2":"exo2.ttf",
                 # 2.6.37: them font mien phi (SIL OFL, Google Fonts): tieng Viet, Thai, Trung, Nhat, Han, A Rap
                 "Alegreya Bold":"alegreya-bold.ttf","Allura":"allura.ttf","Amatic SC Bold":"amaticsc-bold.ttf","Andika Bold":"andika-bold.ttf","Archivo Bold":"archivo-bold.ttf","Arima Bold":"arima-bold.ttf","Asap Bold":"asap-bold.ttf","Athiti Bold":"athiti-bold.ttf","Baloo Bhai 2 Bold":"baloobhai2-bold.ttf","Barlow Condensed Bold":"barlowcondensed-bold.ttf","Bitter Bold":"bitter-bold.ttf","Black Han Sans":"blackhansans.ttf","Cabin Bold":"cabin-bold.ttf","Changa Bold":"changa-bold.ttf","Charmonman Bold":"charmonman-bold.ttf","Cormorant Garamond Bold":"cormorantgaramond-bold.ttf","Darumadrop One":"darumadropone.ttf","Dela Gothic One":"delagothicone.ttf","Do Hyeon":"dohyeon.ttf","Dosis Bold":"dosis-bold.ttf","EB Garamond Bold":"ebgaramond-bold.ttf","Encode Sans Bold":"encodesans-bold.ttf","Epilogue Bold":"epilogue-bold.ttf","Fahkwang Bold":"fahkwang-bold.ttf","Gaegu Bold":"gaegu-bold.ttf","Great Vibes":"greatvibes.ttf","Hepta Slab Bold":"heptaslab-bold.ttf","Inter Tight Bold":"intertight-bold.ttf","Josefin Sans Bold":"josefinsans-bold.ttf","Jua":"jua.ttf","K2D Bold":"k2d-bold.ttf","Kodchasan Bold":"kodchasan-bold.ttf","KoHo Bold":"koho-bold.ttf","Krub Bold":"krub-bold.ttf","Lemonada Bold":"lemonada-bold.ttf","Lexend Deca Bold":"lexenddeca-bold.ttf","Mada Bold":"mada-bold.ttf","Maitree Bold":"maitree-bold.ttf","Ma Shan Zheng":"mashanzheng.ttf","Mochiy Pop One":"mochiypopone.ttf","Montserrat Alternates Bold":"montserratalternates-bold.ttf","Mulish Bold":"mulish-bold.ttf","Nanum Pen Script":"nanumpenscript.ttf","Niramit Bold":"niramit-bold.ttf","Noto Sans Arabic Bold":"notosansarabic-bold.ttf","Noto Sans Display Bold":"notosansdisplay-bold.ttf","Noto Sans KR Bold":"notosanskr-bold.ttf","Noto Sans SC Bold":"notosanssc-bold.ttf","Noto Sans Thai Bold":"notosansthai-bold.ttf","Noto Serif Bold":"notoserif-bold.ttf","Onest Bold":"onest-bold.ttf","Petrona Bold":"petrona-bold.ttf","Playwrite VN":"playwritevn.ttf","Plus Jakarta Sans Bold":"plusjakartasans-bold.ttf","Podkova Bold":"podkova-bold.ttf","Prata":"prata.ttf","Quicksand Bold":"quicksand-bold.ttf","Rakkas":"rakkas.ttf","Raleway Bold":"raleway-bold.ttf","Rampart One":"rampartone.ttf","Reem Kufi Bold":"reemkufi-bold.ttf","Reggae One":"reggaeone.ttf","Rubik Bold":"rubik-bold.ttf","Saira Bold":"saira-bold.ttf","Saira Stencil One":"sairastencilone.ttf","Sarabun Bold":"sarabun-bold.ttf","Source Sans 3 Bold":"sourcesans3-bold.ttf","Space Grotesk Bold":"spacegrotesk-bold.ttf","Spectral Bold":"spectral-bold.ttf","Tajawal Bold":"tajawal-bold.ttf","Taviraj Bold":"taviraj-bold.ttf","Tektur Bold":"tektur-bold.ttf","Thasadith Bold":"thasadith-bold.ttf","Trirong Bold":"trirong-bold.ttf","Unbounded Bold":"unbounded-bold.ttf","Updock":"updock.ttf","Vujahday Script":"vujahdayscript.ttf","Wix Madefor Display Bold":"wixmadefordisplay-bold.ttf","Work Sans Bold":"worksans-bold.ttf","Yanone Kaffeesatz Bold":"yanonekaffeesatz-bold.ttf","Yeseva One":"yesevaone.ttf","Yusei Magic":"yuseimagic.ttf","ZCOOL KuaiLe":"zcoolkuaile.ttf","Zen Maru Gothic Bold":"zenmarugothic-bold.ttf"}
PALETTES = (
    ("#ffffff","#05070a",None,False),("#ffffff",None,None,True),
    ("#ffffff",None,"#222633",False),("#ffd752","#05070a",None,False),
    ("#ffffff",None,None,False),("#ff393a","#ffffff",None,False),
    ("#ff881e","#ffffff",None,False),("#24aaff","#ffffff",None,False),
    ("#26e67a","#07110b",None,False),("#ffffff",None,"#743ee0",False),
    ("#151515",None,"#ffda34",False),("#ffffff",None,"#db2751",False),
    ("#000000",None,"#ffffff",False),
)
# 2.6.35: hon 100 mau chu kieu CapCut (vien, bong do, nen chu, mau tuong phan) — tu tao tu bang mau, ghep sau 13 kieu goc
_COL = (("Trắng","#ffffff"),("Vàng","#ffd752"),("Vàng chanh","#e8ff3a"),("Cam","#ff8a1e"),("Đỏ","#ff3b3b"),("Hồng","#ff5fa8"),("Tím","#a46bff"),
        ("Xanh dương","#3aa8ff"),("Xanh ngọc","#22e0c8"),("Lục","#3ee07a"),("Nâu","#c98a4b"),("Xám","#c9ccd6"))
_BG = (("đen","#111318","#ffffff"),("xanh đậm","#1d3a8a","#ffffff"),("lục đậm","#145a32","#ffffff"),("cam","#ff7a1a","#ffffff"),("hồng","#ff3d8b","#ffffff"),
       ("tím","#6b2fd6","#ffffff"),("xanh trời","#36a9ff","#ffffff"),("nâu","#6b3e1f","#ffffff"),("xám","#3a3d46","#ffffff"),("vàng chanh","#e8ff3a","#111111"),
       ("trắng ngà","#f6efdf","#1a1a1a"),("ngọc","#22e0c8","#0b1b19"),("hồng phấn","#ffc4dd","#3a0d22"),("xanh nhạt","#bfe3ff","#0b2140"))
_PAIR = (("Vàng · viền đỏ","#ffd752","#d81e1e"),("Trắng · viền xanh","#ffffff","#1f6bff"),("Trắng · viền hồng","#ffffff","#ff3d8b"),("Trắng · viền tím","#ffffff","#7a3cff"),
         ("Vàng · viền tím","#ffd752","#5a21c9"),("Hồng · viền trắng","#ff5fa8","#ffffff"),("Tím · viền trắng","#a46bff","#ffffff"),("Ngọc · viền đen","#22e0c8","#05070a"),
         ("Đỏ · viền vàng","#ff3b3b","#ffd752"),("Xanh · viền vàng","#3aa8ff","#ffd752"),("Đen · viền trắng","#111111","#ffffff"),("Đen · viền vàng","#111111","#ffd752"),
         ("Cam · viền đen","#ff8a1e","#05070a"),("Lục · viền trắng","#3ee07a","#ffffff"),("Vàng chanh · viền đen","#e8ff3a","#05070a"),("Trắng · viền đỏ","#ffffff","#e02424"),
         ("Trắng · viền cam","#ffffff","#ff7a1a"),("Trắng · viền lục","#ffffff","#18a24a"),("Hồng · viền tím","#ff5fa8","#5a21c9"),("Xanh · viền trắng đậm","#1f6bff","#ffffff"))
_more = []
for n, c in _COL:
    _more.append((n + " · viền đen", (c, "#05070a", None, False)))
    _more.append((n + " · bóng đổ", (c, None, None, True)))
    _more.append((n + " · viền đen + bóng", (c, "#05070a", None, True)))
for n, c in _COL[1:]:
    _more.append((n + " · viền trắng mảnh", (c, "#ffffff", None, False)))
    _more.append((n + " · viền trắng + bóng", (c, "#ffffff", None, True)))
for n, bg, fg in _BG:
    _more.append(("Chữ · nền " + n, (fg, None, bg, False)))
for n, fg, ol in _PAIR:
    _more.append((n, (fg, ol, None, False)))
_seen = set(LOOKS)
_more = [(n, p) for n, p in _more if not (n in _seen or _seen.add(n))]
LOOKS = LOOKS + tuple(n for n, _ in _more)
PALETTES = PALETTES + tuple(p for _, p in _more)
ROUND_WHITE_LOOK = "Đen · nền trắng"

def palette(name):
    return PALETTES[LOOKS.index(name)] if name in LOOKS else PALETTES[0]

def txs(layer):
    """Tuy chinh rieng cua lop chu (kieu CapCut «Cơ bản»): fill, stroke, bg, shadow, shc, shd, glow, glw, rot, bub. {} neu khong co."""
    x=(layer or {}).get("txs")
    return x if isinstance(x,dict) else {}

def text_style(layer):
    """Dam / nghieng / gach chan / kieu hoa thuong / gian chu / gian dong / uon cong cua lop chu (kieu CapCut); gian tinh o khung cao 1080."""
    x=txs(layer)
    def num(key,lo,hi):
        try:v=float(x.get(key,0) or 0)
        except (TypeError,ValueError):return 0.
        return min(hi,max(lo,v)) if v==v else 0.
    case=x.get("case") if x.get("case") in ("upper","lower","title") else ""
    return {"b":bool(x.get("b")),"i":bool(x.get("i")),"u":bool(x.get("u")),"case":case,"ls":num("ls",-10,80),"lh":num("lh",0,120),"curve":num("curve",-180,180)}


def apply_case(text,case):
    text=unicodedata.normalize("NFC",str(text))
    if case=="upper":return text.upper()
    if case=="lower":return text.lower()
    if case=="title":return re.sub(r"\S+",lambda m:m[0][:1].upper()+m[0][1:].lower(),text)
    return text


def curve_layout(advances,degrees):
    """Xep cac chu len cung tron: tra ve [(x tam chu so voi giua khoi, y so voi giua khoi, goc xoay nguoc chieu kim)] theo be rong tung chu.
    degrees > 0: cong len (hinh cau vong); < 0: vong xuong."""
    total=float(sum(advances))
    arc=math.radians(abs(float(degrees)))
    out=[];at=0.
    if total<=0 or arc<1e-3:
        for a in advances:out.append((at+a/2-total/2,0.,0.));at+=a
        return out
    radius=total/arc;sag=radius*(1-math.cos(arc/2));up=1 if degrees>0 else -1
    for a in advances:
        phi=(at+a/2-total/2)/radius;at+=a
        out.append((radius*math.sin(phi),up*(radius*(1-math.cos(phi))-sag/2),-up*math.degrees(phi)))
    return out


def palette_of(layer):
    """(mau chu, mau vien|None, mau nen|None, co bong) = kieu chu + tuy chinh rieng cua lop."""
    fg,st,bg,sh=palette((layer or {}).get("look"))
    x=txs(layer)
    if x.get("fill"):fg=x["fill"]
    if "stroke" in x:st=x["stroke"] or None
    if "bg" in x:bg=x["bg"] or None
    if "shadow" in x:sh=bool(x["shadow"])
    return fg,st,bg,sh

BUBBLES=(("pill","Viên thuốc"),("speech","Khung thoại"),("square","Khung vuông"),("note","Ghi chú"))

def bubble_tail(w,h):
    """Duoi khung thoai (tam giac duoi goc trai), toa do theo hop nen w×h."""
    return [(w*.18,h-1),(w*.10,h+h*.45),(w*.34,h-1)]

def default_outline(look):
    return 3 if palette(look)[1] else 0


def caption_outline(layer,frame_height):
    """Stroke selected at a 1080px reference height, scaled with preview/export."""
    fg,color,bg,_=palette_of(layer)
    px=clamp(layer.get("outline_1080",default_outline(layer.get("look")) if "stroke" not in txs(layer) else (3 if txs(layer).get("stroke") else 0)),0,16)
    if not px:return None,0.
    if not color:
        r,g,b=(int(fg[i:i+2],16) for i in (1,3,5))
        color=fg if bg else ("#ffffff" if .2126*r+.7152*g+.0722*b<108 else "#05070a")
    return color,px*frame_height/1080


def bg_round(layer):
    return round(clamp(layer.get("bg_round",55 if layer.get("look")==ROUND_WHITE_LOOK else 0),0,100))


def custom_bg(layer):
    return bool(palette_of(layer)[2] and
                ("bg_round" in layer or "outline_1080" in layer or bool(txs(layer)) or backdrop_width(layer) is not None or layer.get("look")==ROUND_WHITE_LOOK))


def box_radius(width,height,percent):
    return max(0,min(width,height)*clamp(percent,0,100)/200)


@lru_cache(maxsize=1024)
def _caption_box(content, token, family, size, spacing=0., gap=0.):
    face=_wrap_face(token,family,size)
    lines=content.split("\n")
    ascent,descent=face.getmetrics()
    width=max(1,math.ceil(max((face.getlength(line)+spacing*len(line) for line in lines),default=0)+.55*size))
    height=max(1,math.ceil((ascent+descent)*max(1,len(lines))+gap*(len(lines)-1)+.12*size))
    return width,height


@lru_cache(maxsize=128)
def font_em(token,family):
    """libass / GDI coi co chu la CHIEU CAO DONG (winAscent + winDescent), Pillow coi la co em. Tra ve (em / co chu, vi tri chan chu / co chu)
    doc tu bang OS/2 cua dung tep phong se dung; khong doc duoc -> (1, .8)."""
    import struct
    try:
        path=str(_wrap_face(token,family,64).path)
        with open(path,"rb") as fh:data=fh.read()
        start=struct.unpack(">I",data[12:16])[0] if data[:4]==b"ttcf" else 0
        tables={}
        for i in range(struct.unpack(">H",data[start+4:start+6])[0]):
            tag,_,off,_=struct.unpack(">4sIII",data[start+12+16*i:start+28+16*i]);tables[tag]=off
        upm=struct.unpack(">H",data[tables[b"head"]+18:tables[b"head"]+20])[0]
        asc,desc=struct.unpack(">HH",data[tables[b"OS/2"]+74:tables[b"OS/2"]+78])
        if asc+desc<=0 or upm<=0:raise ValueError("metrics")
        return upm/(asc+desc),asc/(asc+desc)
    except (OSError,ValueError,KeyError,AttributeError,struct.error,TypeError):
        return 1.,.8


def backdrop_width(layer):
    """Optional fixed caption background width as a fraction of the full frame."""
    if layer.get("bg_width") is not None and palette_of(layer)[2]:
        return clamp(layer["bg_width"],.06,1.)
    return None


def backdrop_padding(layer):
    """Extra padding per side as a fraction of the frame, only for fit-to-text backgrounds."""
    if backdrop_width(layer) is not None or not palette_of(layer)[2]:
        return 0.
    return clamp(layer.get("bg_pad",0) or 0,0,.12)


def caption_box(layer,content,size,frame_width=None):
    st=text_style(layer);k=1.
    if st["ls"] or st["lh"]:                                    # gian chu / gian dong tinh o khung 1080: doi theo khung dang tinh (co chu / ty le chu)
        rel=clamp(layer.get("size",.048),.01,.32);k=size/rel/1080
    width,height=_caption_box(content,str(layer.get("font_file") or ""),str(layer.get("font") or "Arial"),size,st["ls"]*k,st["lh"]*k)
    fixed=backdrop_width(layer)
    if frame_width is not None:
        width=max(1,round(frame_width*fixed)) if fixed is not None else width+2*round(frame_width*backdrop_padding(layer))
    return width,height


def rounded_ass_path(w,h,r):
    """ASS vector path. Cubic control points approximate circular corners."""
    if r<=0:
        return f"m 0 0 l {w} 0 {w} {h} 0 {h} 0 0"
    # ASS's coordinates are integers; 0.55228 is the quarter-circle Bézier factor.
    k=r*.55228475
    points=[(r,0),(w-r,0),(w-r+k,0),(w,r-k),(w,r),(w,h-r),
            (w,h-r+k),(w-r+k,h),(w-r,h),(r,h),
            (r-k,h),(0,h-r+k),(0,h-r),(0,r),(0,r-k),(r-k,0),(r,0)]
    pt=lambda i:f"{round(points[i][0])} {round(points[i][1])}"
    return "m "+pt(0)+" l "+pt(1)+" b "+" ".join(pt(i) for i in (2,3,4))+" l "+pt(5)+" b "+" ".join(pt(i) for i in (6,7,8))+" l "+pt(9)+" b "+" ".join(pt(i) for i in (10,11,12))+" l "+pt(13)+" b "+" ".join(pt(i) for i in (14,15,16))


def bundled_fonts():
    folder=Path(__file__).resolve().parent/"edit_assets"
    return {k:v for k,f in BUNDLED_FONTS.items() if (v:=folder/f).is_file()}

def resolve_font(token):
    if str(token).startswith("@"):return bundled_fonts().get(str(token)[1:],Path("missing-bundled-font.ttf"))
    return Path(token)

@lru_cache(maxsize=96)
def _wrap_face(token, family, size):
    from PIL import ImageFont
    candidates = ([str(resolve_font(token))] if token else [])
    candidates += [str(resolve_font("@"+family)), str(resolve_font("@Be Vietnam Pro")), "DejaVuSans.ttf"]
    for path in candidates:
        try:return ImageFont.truetype(path,size)
        except (OSError,ValueError):pass
    return ImageFont.load_default(size=size)


def wrap_width(layer):
    return clamp(layer["wrap_width"],.06,1.5) if layer.get("wrap_width") is not None else None


@lru_cache(maxsize=512)
def _wrapped_text(content, token, family, size, limit, spacing=0.):
    face=_wrap_face(token,family,size)
    measure=(lambda s:face.getlength(s)+spacing*len(s)) if spacing else face.getlength
    result=[]
    for line in content.split("\n"):
        if measure(line)<=limit:
            result.append(line)
            continue
        current=""
        for word in line.split():
            next_line=f"{current} {word}" if current else word
            if measure(next_line)<=limit:
                current=next_line
                continue
            if current:result.append(current)
            current=""
            if measure(word)<=limit:
                current=word
                continue
            graphemes=[]
            for ch in word:
                if graphemes and unicodedata.combining(ch):graphemes[-1]+=ch
                else:graphemes.append(ch)
            for unit in graphemes:
                if current and measure(current+unit)>limit:
                    result.append(current);current=""
                current+=unit
        result.append(current)
    return "\n".join(result)


def wrapped_text(layer,w,h):
    """Shared explicit line breaks for preview and ASS export; source text is unchanged."""
    content=str(layer.get("text",""))
    st=text_style(layer)
    if st["case"]:content=apply_case(content,st["case"])
    if st["curve"]:return " ".join(content.split())                 # chu cong: mot dong
    width=wrap_width(layer)
    fixed=backdrop_width(layer)
    if fixed is not None:
        width=min(width,fixed) if width is not None else fixed
    if width is None:
        if not custom_bg(layer):return content
        width=.90
    size=max(1,round(clamp(layer.get("size",.048),.01,.32)*h))
    side=2*round(w*backdrop_padding(layer))
    return _wrapped_text(content,str(layer.get("font_file") or ""),str(layer.get("font") or "Arial"),
                         size,max(1,round(w*width)-round(size*(.55 if fixed is not None else .24))-side),st["ls"]*h/1080)


def ass_colour(rgb,alpha="00"):
    hx=(rgb or "#000000")[1:]
    return "&H"+alpha+hx[4:6]+hx[2:4]+hx[0:2]

def clamp(v,lo,hi):
    try: v=float(v)
    except (ValueError,TypeError): return lo
    return min(hi,max(lo,v)) if math.isfinite(v) else lo

def shell(ff,args,**kw):
    return subprocess.run([ff,*args], stdin=subprocess.DEVNULL, capture_output=True, creationflags=NOWIN, **kw)

def run(cmd,timeout=300):
    """Chay ffmpeg an cua so (Windows), loi -> ValueError co dong cuoi cua ffmpeg."""
    p=subprocess.run([str(x) for x in cmd],stdin=subprocess.DEVNULL,capture_output=True,creationflags=NOWIN,timeout=timeout)
    if p.returncode:
        tail=(p.stderr.decode("utf-8","replace").strip().splitlines() or ["ffmpeg lỗi"])[-1]
        raise ValueError(tail[:200])
    return p
SPEED_CURVES={                 # duong cong toc do co san (kieu CapCut): (vi tri 0..1 trong doan nguon, toc do x)
    "Dựng phim":((0,2.5),(.35,2.5),(.45,.5),(.55,.5),(.65,2.5),(1,2.5)),
    "Anh hùng":((0,1.2),(.4,1.2),(.5,.25),(.6,1.2),(1,1.2)),
    "Đạn bắn":((0,3),(.4,.2),(.6,.2),(1,3)),
    "Nhảy cảnh":((0,1),(.45,1),(.5,5),(.55,1),(1,1)),
    "Lướt vào":((0,5),(.4,1),(1,1)),
    "Lướt ra":((0,1),(.6,1),(1,5)),
    "Chậm dần":((0,2),(1,.4)),
    "Nhanh dần":((0,.4),(1,2)),
}
CURVE_MIN,CURVE_MAX=.1,10.
def curve_speed(points,u):
    pts=sorted((clamp(float(a),0,1),clamp(float(b),CURVE_MIN,CURVE_MAX)) for a,b in points)
    if not pts:return 1.
    if u<=pts[0][0]:return pts[0][1]
    for (a,va),(b,vb) in zip(pts,pts[1:]):
        if u<=b:return va+(vb-va)*(u-a)/max(1e-6,b-a)
    return pts[-1][1]
def curve_pieces(points,a,b,piece=.2):
    """[(giay dau, giay cuoi, toc do)] cua doan nguon a..b chia khuc nho, moi khuc toc do trung binh theo duong cong."""
    n=max(1,int(math.ceil((b-a)/piece)));out=[]
    for i in range(n):
        x0=a+(b-a)*i/n;x1=a+(b-a)*(i+1)/n
        um=((x0+x1)/2-a)/max(1e-6,b-a)
        out.append((x0,x1,curve_speed(points,um)))
    return out
def curve_length(points,a,b):
    return sum((x1-x0)/sp for x0,x1,sp in curve_pieces(points,a,b))
def curve_file(ff,src,dest,a,b,points,audio=True,progress=lambda f:None,cancel=lambda:False,batch=24):
    """Duong cong toc do (kieu CapCut): doan a..b cua video doi toc do theo duong cong; lam tung cum ~24 khuc nho (nhe RAM) roi noi lai.
    Tieng doi toc do giu cao do (atempo) cung tung khuc."""
    import tempfile
    tmp=Path(tempfile.mkdtemp(prefix="curve-"))
    try:
        msg=shell(ff,["-hide_banner","-i",os.fspath(src)],timeout=20).stderr.decode("utf-8","replace")
        m=re.search(r"(\d+(?:\.\d+)?) fps",msg);fps=float(m.group(1)) if m else 30.
        pieces=curve_pieces(points,a,b)
        groups=[pieces[i:i+batch] for i in range(0,len(pieces),batch)]
        parts=[]
        for gi,g in enumerate(groups):
            if cancel():raise InterruptedError("Đã dừng.")
            g0,g1=g[0][0],g[-1][1]
            fl=[];cat=[]
            for k,(x0,x1,sp) in enumerate(g):
                fl.append(f"[0:v]trim=start={x0-g0:.6f}:end={x1-g0:.6f},setpts=(PTS-STARTPTS)/{sp:.6f}[v{k}]")
                if audio:fl.append(f"[0:a]atrim=start={x0-g0:.6f}:end={x1-g0:.6f},asetpts=PTS-STARTPTS{tempo_chain(sp) or ''},aresample=48000[a{k}]")
                cat.append(f"[v{k}]"+(f"[a{k}]" if audio else ""))
            fl.append("".join(cat)+f"concat=n={len(g)}:v=1:a={1 if audio else 0}[cv]"+("[ca]" if audio else ""))
            fl.append(f"[cv]fps={fps:g},format=yuv420p[ov]")
            script=tmp/("g%04d.txt"%gi);script.write_text(";\n".join(fl),encoding="utf-8")
            out=tmp/("g%04d.mkv"%gi)
            cmd=[ff,"-hide_banner","-nostdin","-y","-loglevel","error","-ss","%.4f"%g0,"-t","%.4f"%(g1-g0+.05),"-i",os.fspath(src),
                 filter_file_option(ff),os.fspath(script),"-map","[ov]"]+(["-map","[ca]","-c:a","pcm_s16le","-ar","48000","-ac","2"] if audio else [])
            run(cmd+["-c:v","libx264","-preset","veryfast","-crf","16",os.fspath(out)],timeout=900)
            parts.append(out);progress((gi+1)/len(groups))
        lst=tmp/"list.txt";lst.write_text("".join("file '%s'\n"%p.name for p in parts),encoding="utf-8")
        run([ff,"-hide_banner","-nostdin","-y","-loglevel","error","-f","concat","-safe","0","-i",os.fspath(lst),"-c","copy",os.fspath(dest)],timeout=900)
        return dest
    finally:
        shutil.rmtree(tmp,ignore_errors=True)
def reverse_file(ff,src,dest,a,b,audio=True,piece=4.,progress=lambda f:None,cancel=lambda:False):
    """Phat nguoc doan a..b cua video (kieu CapCut «Đảo ngược»): cat tung khuc ~4 giay, dao tung khuc (it RAM, hop may 4 GB) roi noi lai theo thu tu nguoc."""
    import tempfile
    tmp=Path(tempfile.mkdtemp(prefix="rev-"))
    try:
        msg=shell(ff,["-hide_banner","-i",os.fspath(src)],timeout=20).stderr.decode("utf-8","replace")
        m=re.search(r"(\d+(?:\.\d+)?) fps",msg);fps=float(m.group(1)) if m else 30.
        piece=max(1,round(piece*fps))/fps                 # moi khuc dung so khung nguyen: noi lai khong lech tieng / hinh
        cuts=[];t=float(a)
        while t<b-.02:
            cuts.append((t,min(b,t+piece)));t+=piece
        parts=[]
        for i,(x0,x1) in enumerate(reversed(cuts)):
            if cancel():raise InterruptedError("Đã dừng.")
            out=tmp/("p%04d.mkv"%i)
            nf=max(1,round((x1-x0)*fps))
            cmd=[ff,"-hide_banner","-nostdin","-y","-loglevel","error","-ss","%.4f"%x0,"-t","%.4f"%(nf/fps+.5),"-i",os.fspath(src),
                 "-vf","trim=end_frame=%d,setpts=PTS-STARTPTS,reverse,setsar=1"%nf,"-c:v","libx264","-preset","veryfast","-crf","16","-pix_fmt","yuv420p","-r","%g"%fps]
            cmd+=(["-af","atrim=end=%.6f,asetpts=PTS-STARTPTS,areverse"%(nf/fps),"-c:a","pcm_s16le","-ar","48000","-ac","2"] if audio else ["-an"])
            run(cmd+[os.fspath(out)],timeout=600)
            parts.append(out);progress((i+1)/max(1,len(cuts)))
        lst=tmp/"list.txt";lst.write_text("".join("file '%s'\n"%p.name for p in parts),encoding="utf-8")
        run([ff,"-hide_banner","-nostdin","-y","-loglevel","error","-f","concat","-safe","0","-i",os.fspath(lst),"-c","copy",os.fspath(dest)],timeout=600)
        return dest
    finally:
        shutil.rmtree(tmp,ignore_errors=True)
def probe(ff,path):
    # AutoStudio's standard install can contain ffmpeg without ffprobe.
    p=shell(ff,["-hide_banner","-i",os.fspath(path)], timeout=20)
    msg=p.stderr.decode("utf-8","replace")
    match=re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)",msg)
    dur=sum(float(v)*r for v,r in zip(match.groups(),(3600,60,1))) if match else 0
    video=re.search(r"Stream .*Video: [^\r\n]+",msg)
    dims=re.search(r"(?<![\w])([1-9]\d{0,4})x([1-9]\d{0,4})(?![\w])",video.group()) if video else None
    if not video and not re.search(r"Stream .*Audio:",msg):
        raise ValueError("Không đọc được tệp: "+Path(path).name)
    vc=re.search(r"Video: (\w+)",video.group()) if video else None
    return {"dur":dur,"audio":bool(re.search(r"Stream .*Audio:",msg)),
            "size":tuple(map(int,dims.groups())) if dims else None,
            "vcodec":vc.group(1).lower() if vc else "",                                                        # av1 / h264 / hevc / vp9 ...: AV1 va 4K ton RAM giai ma nhat (xem edit_parallel.memory_plan)
            "deep":bool(video and re.search(r"p1[0-6]|1[026][lb]e",video.group()))}                           # 10 bit (yuv420p10le, p010): moi khung gap doi RAM

def timestamp(sec):
    c=max(0,round(sec*100)); return f"{c//360000}:{c//6000%60:02}:{c//100%60:02}.{c%100:02}"

def safe_ass(text):
    # Disarm user override syntax without affecting Vietnamese and line breaks.
    return str(text).replace("\\","＼").replace("{","｛").replace("}","｝").replace("\r","").replace("\n",r"\N")

def text_tags(o,x,y,size,w,h,st,en,alphas=None):
    """Cac the ghi de ASS cho chu: vao / lap / ra (chu khong co nay nhu nhan dan: khong lap nay hay truot xuong)."""
    D=max(.1,en-st)
    ti=min(clamp(o.get("anim_dur_in",.5),.1,3),D*.6); to=min(clamp(o.get("anim_dur_out",.4),.1,3),D*.5)
    a_in,a_loop,a_out=(o.get(k) or "Không" for k in ("anim_in","anim_loop","anim_out"))
    ms=lambda v:int(round(v*1000))
    pos=r"\pos(%d,%d)"%(x,y)
    extra=[];fin=fout=0;base_sp=round(text_style(o)["ls"]*h/1080)
    if a_in=="Mờ dần":fin=ms(ti)
    elif a_in=="Bật nảy":extra.append(r"\fscx1\fscy1\t(0,%d,\fscx118\fscy118)\t(%d,%d,\fscx100\fscy100)"%(ms(ti*.7),ms(ti*.7),ms(ti)))
    elif a_in=="Phóng to":extra.append(r"\fscx1\fscy1\t(0,%d,\fscx100\fscy100)"%ms(ti))
    elif a_in=="Xoay vào":extra.append(r"\fscx1\fscy1\frz-360\t(0,%d,\fscx100\fscy100\frz0)"%ms(ti))
    elif a_in in ("Trượt từ trái","Trượt từ phải","Trượt từ dưới","Rơi từ trên"):
        x0,y0={"Trượt từ trái":(x-int(w*.5),y),"Trượt từ phải":(x+int(w*.5),y),"Trượt từ dưới":(x,y+int(h*.25)),"Rơi từ trên":(x,y-int(h*.25))}[a_in]
        pos=r"\move(%d,%d,%d,%d,0,%d)"%(x0,y0,x,y,ms(ti));fin=ms(ti*.6)
    elif a_in=="Trượt từ trên":
        pos=r"\move(%d,%d,%d,%d,0,%d)"%(x,y-int(h*.12),x,y,ms(ti));fin=ms(ti*.6)
    elif a_in=="Phóng từ lớn":extra.append(r"\fscx220\fscy220\t(0,%d,\fscx100\fscy100)"%ms(ti));fin=ms(ti*.7)
    elif a_in=="Lật dọc vào":extra.append(r"\frx90\t(0,%d,\frx0)"%ms(ti));fin=ms(ti*.4)
    elif a_in=="Lật ngang vào":extra.append(r"\fry90\t(0,%d,\fry0)"%ms(ti));fin=ms(ti*.4)
    elif a_in=="Nhòe vào":extra.append(r"\blur18\t(0,%d,\blur0)"%ms(ti));fin=ms(ti*.6)
    elif a_in=="Giãn chữ vào":extra.append(r"\fsp%d\t(0,%d,\fsp%d)"%(base_sp+max(8,size//2),ms(ti),base_sp));fin=ms(ti*.6)
    elif a_in=="Xoay nghiêng vào":extra.append(r"\frz-18\fscx80\fscy80\t(0,%d,\frz0\fscx100\fscy100)"%ms(ti));fin=ms(ti*.5)
    elif a_in=="Nảy từ dưới":
        pos=r"\move(%d,%d,%d,%d,0,%d)"%(x,y+int(h*.1),x,y,ms(ti*.7));fin=ms(ti*.5)
        extra.append(r"\t(%d,%d,\fscy112)\t(%d,%d,\fscy100)"%(ms(ti*.7),ms(ti*.85),ms(ti*.85),ms(ti)))
    elif a_in=="Hiện dần sáng":extra.append(r"\blur6\fscx104\fscy104\t(0,%d,\blur0\fscx100\fscy100)"%ms(ti));fin=ms(ti)
    moving=pos.startswith(r"\move")
    if a_out in ("Mờ dần","Trượt xuống"):fout=ms(to)
    elif a_out=="Thu nhỏ":extra.append(r"\t(%d,%d,\fscx1\fscy1)"%(ms(D-to),ms(D)))
    elif a_out in ("Trượt lên","Trượt sang trái","Trượt sang phải"):
        fout=ms(to)
        if not moving:
            x1,y1={"Trượt lên":(x,y-int(h*.12)),"Trượt sang trái":(x-int(w*.4),y),"Trượt sang phải":(x+int(w*.4),y)}[a_out]
            pos=r"\move(%d,%d,%d,%d,%d,%d)"%(x,y,x1,y1,ms(D-to),ms(D))
    elif a_out=="Phóng to biến mất":extra.append(r"\t(%d,%d,\fscx180\fscy180)"%(ms(D-to),ms(D)));fout=ms(to)
    elif a_out=="Xoay ra":extra.append(r"\t(%d,%d,\frz200\fscx1\fscy1)"%(ms(D-to),ms(D)))
    elif a_out=="Nhòe ra":extra.append(r"\t(%d,%d,\blur18)"%(ms(D-to),ms(D)));fout=ms(to)
    elif a_out=="Lật ra":extra.append(r"\t(%d,%d,\frx90)"%(ms(D-to),ms(D)));fout=ms(to*.6)
    elif a_out=="Thu chữ lại":
        if base_sp and a_in!="Giãn chữ vào":extra.append(r"\fsp%d"%base_sp)
        extra.append(r"\t(%d,%d,\fsp%d)"%(ms(D-to),ms(D),base_sp-max(4,size//6)));fout=ms(to)
    t0=ms(ti) if a_in!="Không" else 0
    cycles=lambda step:range(t0,min(ms(D)-step,t0+60*step),step)
    if a_loop in ("Nhịp đập","Nảy lên xuống"):
        for a in cycles(700):extra.append(r"\t(%d,%d,\fscx108\fscy108)\t(%d,%d,\fscx100\fscy100)"%(a,a+350,a+350,a+700))
    elif a_loop in ("Lắc lư","Bồng bềnh"):
        for a in cycles(1000):extra.append(r"\t(%d,%d,\frz5)\t(%d,%d,\frz-5)\t(%d,%d,\frz0)"%(a,a+250,a+250,a+750,a+750,a+1000))
    elif a_loop=="Xoay chậm":extra.append(r"\t(0,%d,\frz%d)"%(ms(D),int(D*70)))
    elif a_loop in MARQUEE:                                                   # chu chay ngang / doc (kieu bang tin, cuon credit): tu ngoai mep nay qua het mep kia trong ca thoi gian chu hien
        (x0,y0),(x1,y1)=marquee_xy(o,x,y,w,h,size,a_loop)
        pos=r"\move(%d,%d,%d,%d,0,%d)"%(x0,y0,x1,y1,ms(D))
    elif a_loop=="Rung":
        for a in cycles(240):extra.append(r"\t(%d,%d,\frz2)\t(%d,%d,\frz-2)"%(a,a+120,a+120,a+240))
    elif a_loop=="Phát sáng":
        for a in cycles(1200):extra.append(r"\t(%d,%d,\blur6)\t(%d,%d,\blur0)"%(a,a+600,a+600,a+1200))
    elif a_loop=="Co giãn ngang":
        for a in cycles(900):extra.append(r"\t(%d,%d,\fscx112)\t(%d,%d,\fscx100)"%(a,a+450,a+450,a+900))
    elif a_loop=="Đập mạnh":
        for a in cycles(600):extra.append(r"\t(%d,%d,\fscx125\fscy125)\t(%d,%d,\fscx100\fscy100)"%(a,a+120,a+120,a+600))
    elif a_loop=="Đổi màu":
        cols=("&H3BD7FF&","&HFF8A3A&","&HA85FFF&","&H7AE03E&")
        for k,a in enumerate(cycles(500)):extra.append(r"\t(%d,%d,\1c%s)"%(a,a+250,cols[k%len(cols)]))
    elif a_loop=="Lấp lánh":
        back=r"\alpha&H00&" if not alphas else r"\1a&H%02X&\3a&H%02X&\4a&H%02X&"%(alphas[0],alphas[0],alphas[1])
        for a in cycles(300):extra.append(r"\t(%d,%d,\alpha&H60&)\t(%d,%d,%s)"%(a,a+150,a+150,a+300,back))
    elif a_loop=="Lắc ngang":
        for a in cycles(800):extra.append(r"\t(%d,%d,\fry18)\t(%d,%d,\fry-18)\t(%d,%d,\fry0)"%(a,a+200,a+200,a+600,a+600,a+800))
    elif a_loop=="Sóng nhẹ":
        for a in cycles(1400):extra.append(r"\t(%d,%d,\frx14)\t(%d,%d,\frx-14)\t(%d,%d,\frx0)"%(a,a+350,a+350,a+1050,a+1050,a+1400))
    elif a_loop=="Nhấp nháy":
        back=r"\alpha&H00&" if not alphas else r"\1a&H%02X&\3a&H%02X&\4a&H%02X&"%(alphas[0],alphas[0],alphas[1])
        for a in cycles(700):extra.append(r"\t(%d,%d,\alpha&HFF&)\t(%d,%d,%s)"%(a+200,a+350,a+350,a+500,back))
    level=(r"\1a&H%02X&\3a&H%02X&\4a&H%02X&"%(alphas[0],alphas[0],alphas[1])) if alphas else ""
    kfm=o.get("_kfmove")
    if kfm and not pos.startswith(r"\move"):                                 # khung hinh chinh: doan nay di tu diem dau toi diem cuoi, co chu doi deu
        pos=r"\move(%d,%d,%d,%d,0,%d)"%(kfm[0],kfm[1],kfm[2],kfm[3],ms(D))
        if abs(kfm[4]-kfm[5])>.005:extra.insert(0,r"\fscx%d\fscy%d\t(0,%d,\fscx%d\fscy%d)"%(round(kfm[4]*100),round(kfm[4]*100),ms(D),round(kfm[5]*100),round(kfm[5]*100)))
        elif abs(kfm[4]-1)>.005:extra.insert(0,r"\fscx%d\fscy%d"%(round(kfm[4]*100),round(kfm[4]*100)))
    return r"{\an5"+pos+r"\fs%d"%size+level+(r"\fad(%d,%d)"%(fin,fout) if fin or fout else "")+"".join(extra)+"}"

def marquee_x(o,w,size,kind):
    """(x dau, x cuoi) tam chu khi chay ngang: bat dau ngoai mep, ket thuc ngoai mep ben kia. Khung xem dung cung cong thuc."""
    lines=str(o.get("text","")).split("\n") or [""]
    tw=max(len(l) for l in lines)*size*.56
    a,b=w+tw/2,-tw/2
    return (round(a),round(b)) if kind=="Chạy ngang sang trái" else (round(b),round(a))
def marquee_xy(o,x,y,w,h,size,kind):
    """((x,y) dau, (x,y) cuoi) cua tam chu khi chay ngang / doc."""
    if kind in ("Chạy ngang sang trái","Chạy ngang sang phải"):
        a,b=marquee_x(o,w,size,kind);return (a,y),(b,y)
    lines=str(o.get("text","")).split("\n") or [""]
    th=len(lines)*size*1.25
    a,b=round(h+th/2),round(-th/2)
    return ((x,a),(x,b)) if kind=="Chạy dọc lên" else ((x,b),(x,a))
def char_timing(o,n_units):
    """(thoi gian vao, ra cua ca chu, buoc giua hai don vi vao, buoc ra) cho kieu chay tung chu / tung tu (giay)."""
    st=float(o.get("start",0));D=max(.1,float(o.get("end",st+1))-st)
    ti=min(clamp(o.get("anim_dur_in",.5),.1,3),D*.6);to=min(clamp(o.get("anim_dur_out",.4),.1,3),D*.5)
    n=max(1,n_units)
    span_in=min(D*.7,max(ti,.045*n));span_out=min(D*.4,max(to,.03*n))
    return D,span_in,span_in/n,span_out/n
def char_units(caption,by_word):
    """Tach chu thanh don vi chay: [(chu, la_dau_cach_hoac_xuong_dong)]; by_word: moi tu mot don vi."""
    out=[]
    for part in re.split(r"(\s+)",caption):
        if not part:continue
        if part.isspace():out.append((part,True))
        elif by_word:out.append((part,False))
        else:out.extend((ch,False) for ch in part)
    return out
_WORD_ANIMS=("Hiện từng từ","Từng từ mờ dần","Bung từng từ","Tắt từng từ","Nhòe từng từ")
def char_anims(o):
    a_in,a_loop,a_out=(o.get(k) or "Không" for k in ("anim_in","anim_loop","anim_out"))
    return (a_in if a_in in CHAR_ANIMS else None,a_loop if a_loop in CHAR_ANIMS else None,a_out if a_out in CHAR_ANIMS else None)
def char_state(o,rel,i,n,kind_in,kind_loop,kind_out):
    """Trang thai cua don vi thu i / n tai giay rel tinh tu dau chu: (do ro 0..1, he so co 0..2, mau ghi de hoac None).
    Khung xem va ban xuat (char_ass) dung cung moc thoi gian."""
    D,span_in,step,step_out=char_timing(o,n)
    a,sc,col=1.,1.,None
    if kind_in:
        order=i if kind_in!="Hiện từ giữa" else abs(i-(n-1)/2.)*2
        t0=order*step
        fade=.0 if kind_in=="Đánh máy" else min(.3,max(.06,step*3))
        u=1. if rel>=t0+fade else (0. if rel<t0 else (rel-t0)/max(1e-6,fade))
        if kind_in=="Đánh máy":u=1. if rel>=t0 else 0.
        a=min(a,u)
        if kind_in in ("Phóng từng chữ","Bung từng từ"):sc=u
        elif kind_in=="Nảy từng chữ":sc=(u*1.3 if u<.7 else 1.3-(u-.7)/.3*.3) if u<1 else 1.
        elif kind_in=="Sáng từng chữ" and u<1:col="#ffffff"
    if kind_loop:
        ph=rel*2.5-i*.25
        if kind_loop=="Sóng chữ":sc*=1+.18*max(0.,math.sin(ph*math.pi))
        elif kind_loop=="Nhảy từng chữ":sc*=1+.25*max(0.,math.sin(ph*math.pi*1.6))**4
        elif kind_loop=="Nhấp nháy từng chữ":a*=.35 if int(rel*6+i)%2 else 1.
        elif kind_loop=="Đổi màu từng chữ":col=("#ffd23b","#3a8aff","#ff5fa8","#3ee07a")[int(rel*3+i)%4]
        elif kind_loop=="Tô màu chạy" and rel>=D*i/n:col="#ffd23b"
    if kind_out:
        t0=D-step_out*(n-i)
        fade=0. if kind_out=="Xóa từng chữ" else min(.25,max(.05,step_out*3))
        u=0. if rel>=t0+fade else (1. if rel<t0 else 1-(rel-t0)/max(1e-6,fade))
        if kind_out=="Xóa từng chữ":u=0. if rel>=t0 else 1.
        a=min(a,u)
        if kind_out=="Thu nhỏ từng chữ":sc*=u
    return a,sc,col
def char_ass(o,caption,alphas=None):
    """Than ASS co the rieng cho tung chu / tung tu (kieu chay); None neu chu khong dung kieu chay nao."""
    ki,kl,ko=char_anims(o)
    if not (ki or kl or ko):return None
    by_word=any(k in _WORD_ANIMS for k in (ki,ko) if k)
    units=char_units(caption,by_word)
    n=sum(1 for _,sp in units if not sp)
    if not n or n>600:return None
    D,span_in,step,step_out=char_timing(o,n)
    ms=lambda v:max(0,int(round(v*1000)))
    show=(r"\1a&H%02X&\3a&H%02X&\4a&H%02X&"%(alphas[0],alphas[0],alphas[1])) if alphas else r"\alpha&H00&"
    hide=r"\alpha&HFF&"
    fg=ass_colour(palette_of(o)[0])[4:].upper()
    out=[];i=0
    for txt,sp in units:
        if sp:
            out.append(r"\N" if "\n" in txt else " ");continue
        tags=[]
        if ki:
            order=i if ki!="Hiện từ giữa" else abs(i-(n-1)/2.)*2
            t0=ms(order*step);fade=0 if ki=="Đánh máy" else ms(min(.3,max(.06,step*3)))
            tags.append(hide+r"\t(%d,%d,%s)"%(t0,t0+max(1,fade),show))
            if ki in ("Phóng từng chữ","Bung từng từ"):tags.append(r"\fscx0\fscy0\t(%d,%d,\fscx100\fscy100)"%(t0,t0+max(1,fade)))
            elif ki=="Nảy từng chữ":tags.append(r"\fscx0\fscy0\t(%d,%d,\fscx130\fscy130)\t(%d,%d,\fscx100\fscy100)"%(t0,t0+int(fade*.7),t0+int(fade*.7),t0+fade))
            elif ki in ("Nhòe từng chữ","Nhòe từng từ"):tags.append(r"\blur12\t(%d,%d,\blur0)"%(t0,t0+max(1,fade)))
            elif ki=="Lật từng chữ":tags.append(r"\frx90\t(%d,%d,\frx0)"%(t0,t0+max(1,fade)))
            elif ki=="Sáng từng chữ":tags.append(r"\1c&HFFFFFF&\t(%d,%d,\1c&H%s&)"%(t0,t0+max(1,fade),fg))
        if kl:
            cyc=[]
            if kl=="Sóng chữ":
                off=int(i*100)
                for a in range(off%800,ms(D),800):cyc.append(r"\t(%d,%d,\fscy118)\t(%d,%d,\fscy100)"%(a,a+200,a+200,a+400))
            elif kl=="Nhảy từng chữ":
                off=int(i*90)
                for a in range(off%1250,ms(D),1250):cyc.append(r"\t(%d,%d,\fscx125\fscy125)\t(%d,%d,\fscx100\fscy100)"%(a,a+120,a+120,a+260))
            elif kl=="Nhấp nháy từng chữ":
                for a in range((i%2)*167,ms(D),333):cyc.append(r"\t(%d,%d,\alpha&HA6&)\t(%d,%d,%s)"%(a,a+1,a+167,a+168,show))
            elif kl=="Tô màu chạy":
                a=ms(D*i/n);cyc.append(r"\t(%d,%d,\1c&H3BD2FF&)"%(a,a+1))
            elif kl=="Đổi màu từng chữ":
                cols=("&H3BD2FF&","&HFF8A3A&","&HA85FFF&","&H7AE03E&")
                for k,a in enumerate(range(0,ms(D),333)):cyc.append(r"\t(%d,%d,\1c%s)"%(a,a+1,cols[(k+i)%4]))
            tags.extend(cyc[:120])
        if ko:
            t0=ms(D-step_out*(n-i));fade=0 if ko=="Xóa từng chữ" else ms(min(.25,max(.05,step_out*3)))
            tags.append(r"\t(%d,%d,%s)"%(t0,t0+max(1,fade),hide))
            if ko=="Thu nhỏ từng chữ":tags.append(r"\t(%d,%d,\fscx0\fscy0)"%(t0,t0+max(1,fade)))
        out.append("{"+"".join(tags)+"}"+safe_ass(txt));i+=1
    return "".join(out)
def kara_times(o):
    """Phu de to sang chu dang doc (Tu dung): moc bat dau tung tu, tinh tu dau dong chu (giay). [] neu khong co."""
    out=[]
    for v in o.get("kara") or ():
        try:v=float(v)
        except (TypeError,ValueError):return []
        if v!=v:return []
        out.append(max(0.,v))
    return out
def kara_colour(o):
    c=str(o.get("hl") or "#ffd752")
    return c if re.fullmatch(r"#[0-9a-fA-F]{6}",c) else "#ffd752"
def kara_spoken(o,t):
    """So tu da doc toi giay t (tuyet doi tren timeline)."""
    ks=kara_times(o);rel=float(t)-float(o.get("start",0))
    return sum(1 for k in ks if k<=rel+1e-6)
def kara_ass(o,caption):
    """Chuoi ASS co the \\k: tu nao doc toi thi doi sang mau to sang (giu nguyen ngat dong cua caption). None neu so tu khong khop."""
    ks=kara_times(o)
    parts=re.split(r"(\s+)",caption)
    words=[x for x in parts if x and not x.isspace()]
    if not ks or len(words)!=len(ks):return None
    dur=float(o.get("end",0))-float(o.get("start",0))
    ends=ks[1:]+[max(ks[-1]+.05,dur)]
    out=["{\\k%d}"%round(ks[0]*100)] if ks[0]>.005 else []
    wi=0
    for x in parts:
        if not x:continue
        if x.isspace():
            out.append(r"\N" if "\n" in x else " ");continue
        out.append("{\\k%d}%s"%(max(1,round((ends[wi]-ks[wi])*100)),safe_ass(x)));wi+=1
    hl=ass_colour(kara_colour(o))[4:].upper();fg=ass_colour(palette_of(o)[0])[4:].upper()
    return "{\\1c&H%s&\\2c&H%s&}"%(hl,fg)+"".join(out)
def kf_end_tags(o,base_shadow):
    """\\t chay tu do mo / goc xoay dau doan toi cuoi doan (dat SAU the tinh cua chu de khong bi ghi de)."""
    op,rot,D=o["_kfend"];tags=""
    if abs(op-opacity(o))>.001:
        a,s=round((1-op)*255),round(255-(255-base_shadow)*op)
        tags+=r"\1a&H%02X&\3a&H%02X&\4a&H%02X&"%(a,a,s)
    if abs(rot-float(txs(o).get("rot") or 0))>.01:tags+=r"\frz%.2f"%(-rot)
    return r"{\t(0,%d,%s)}"%(max(1,round(D*1000)),tags) if tags else ""

def kf_text_events(items,w,h):
    """Chu co khung hinh chinh -> nhieu dong ASS noi tiep (moi khoang giua hai diem mot dong, \\move + co chu doi deu); hoat anh vao o dong dau, ra o dong cuoi."""
    out=[]
    for o in items:
        if o.get("kind")!="text" or not KF.visual(o):
            out.append(o);continue
        st=float(o.get("start",0));en=float(o.get("end",st));D=max(.01,en-st)
        base=clamp(o.get("size",.048),.01,.32)
        segs=KF.segments(o,D)
        for n,(a,b) in enumerate(segs):
            pa,pb=KF.apply_layer(o,a),KF.apply_layer(o,b)
            seg=dict(o,start=st+a,end=st+b,size=base)
            seg.pop("kf",None)
            if KF.keyed(o,"opacity"):seg["opacity"]=pa["opacity"]                  # doan bat dau tu do mo / goc xoay cua diem dau
            if KF.keyed(o,"rot"):seg["txs"]=pa["txs"]
            if n>0:seg["anim_in"]="Không"
            if n<len(segs)-1:seg["anim_out"]="Không"
            if seg.get("anim_loop") in MARQUEE:seg["anim_loop"]="Không"
            px=lambda v,s_:round(clamp(v,*TEXT_CENTER)*s_)
            seg["_kfmove"]=(px(pa.get("x",.5),w),px(pa.get("y",.88),h),px(pb.get("x",.5),w),px(pb.get("y",.88),h),clamp(pa.get("size",base),.01,.32)/base,clamp(pb.get("size",base),.01,.32)/base)
            if KF.keyed(o,("opacity","rot")):seg["_kfend"]=(opacity(pb),float(txs(pb).get("rot") or 0),b-a)
            out.append(seg)
    return out
def txs_tags(o,h):
    """The ASS ghi de cho tuy chinh rieng: mau chu, mau / co bong, xoay, dam / nghieng / gach chan, gian chu."""
    X=txs(o);t="";S=text_style(o)
    if S["b"]:t+=r"\b1"
    if S["i"]:t+=r"\i1"
    if S["u"]:t+=r"\u1"
    if S["ls"] and not (o.get("anim_in")=="Giãn chữ vào" or o.get("anim_out")=="Thu chữ lại"):t+=r"\fsp%.2f"%(S["ls"]*h/1080)
    if X.get("fill"):t+=r"\1c&H%s&"%ass_colour(X["fill"])[4:].upper()
    if X.get("shadow"):
        t+=r"\4c&H%s&\shad%.2f"%(ass_colour(X.get("shc") or "#000000")[4:].upper(),max(0.,float(X.get("shd",5) or 0))*h/1080)
    elif "shadow" in X:t+=r"\shad0"
    if X.get("rot"):t+=r"\frz%.2f"%(-float(X["rot"]))
    return "{"+t+"}" if t else ""

def curved_events(o,style,x,y,size,w,h,st,en,pal):
    """Cac dong Dialogue cua mot lop chu cong (hoat anh vao / ra ap cho tung chu; kieu chay tung chu va to sang khong di cung chu cong)."""
    X=txs(o);S=text_style(o)
    token=str(o.get("font_file") or "");family=str(o.get("font") or "Arial")
    face=_wrap_face(token,family,max(6,round(size*font_em(token,family)[0])))
    chars=list(wrapped_text(o,w,h))[:300]
    advs=[face.getlength(c)+S["ls"]*h/1080 for c in chars]
    turn=float(X.get("rot") or 0)                              # xoay ca khoi (do, theo chieu kim)
    cos,sin=math.cos(math.radians(turn)),math.sin(math.radians(turn))
    plain=dict(o,txs={k:v for k,v in X.items() if k not in ("rot","ls","curve")})
    times=f"{timestamp(st)},{timestamp(en)},{style},,0,0,0,,"
    out=[]
    for c,(dx,dy,rot) in zip(chars,curve_layout(advs,S["curve"])):
        if c.isspace():continue
        px,py=x+dx*cos-dy*sin,y+dx*sin+dy*cos
        tags=text_tags(plain,round(px),round(py),size,w,h,st,en,ass_alphas(o,0x55 if pal[3] else 0))+txs_tags(plain,h)
        tags+="{"+r"\frz%.2f"%(rot-turn)+"}"
        if "outline_1080" in o:
            color,bord=caption_outline(o,h)
            tags+="{"+r"\bord%.3f"%bord+((r"\3c&H%s&"%ass_colour(color)[4:].upper()) if color else "")+"}"
        body=safe_ass(c)
        if X.get("glow"):
            g=max(1.,float(X.get("glw",8) or 8))*h/1080
            out.append(f"Dialogue: 0,{times}{tags}"+"{"+r"\1a&HFF&\3c&H%s&\bord%.2f\blur%.2f\shad0"%(ass_colour(X["glow"])[4:].upper(),g,g*1.2)+"}"+body)
        out.append(f"Dialogue: {1 if X.get('glow') else 0},{times}{tags}{body}")
    return out


def make_ass(items,w,h):
    items=kf_text_events(items,w,h)
    head=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
"""

    # Dedupe native styles by font and look; only one subtitles pass even for thousands of cues.
    styles,events={},[]
    for o in items:
        if o.get("kind")!="text" or not str(o.get("text","")).strip(): continue
        font=re.sub(r"[,\r\n]", " ",str(o.get("font","Arial")))[:100]
        look=o.get("look",LOOKS[0]); i=LOOKS.index(look) if look in LOOKS else 0
        vector=custom_bg(o);pal=palette_of(o);X=txs(o)
        if text_style(o)["curve"]:vector,pal=False,(pal[0],pal[1],None,pal[3])      # chu cong khong co phong nen
        key=font,pal,vector
        if key not in styles: styles[key]=f"L{len(styles)}"
        size=round(clamp(o.get("size",.048),.01,.32)*h)
        x=round(clamp(o.get("x",.5),*TEXT_CENTER)*w); y=round(clamp(o.get("y",.87),*TEXT_CENTER)*h)      # chu keo ra sat / ra ngoai mep khung nhu CapCut (phan ra ngoai bi cat)
        S=text_style(o)
        if S["curve"]:                                            # chu cong: moi chu mot dong ASS dat tren cung tron
            st=clamp(o.get("start",0),0,1e7); en=clamp(o.get("end",st),st+.01,1e7+1)
            events.extend(curved_events(o,styles[key],x,y,size,w,h,st,en,pal));continue
        st=clamp(o.get("start",0),0,1e7); en=clamp(o.get("end",st),st+.01,1e7+1)
        tags=text_tags(o,x,y,size,w,h,st,en,ass_alphas(o,0x55 if pal[3] else 0))
        if X:tags+=txs_tags(o,h)
        if "_kfend" in o:tags+=kf_end_tags(o,0x55 if pal[3] else 0)
        if wrap_width(o) is not None or vector:tags+=r"{\q2}"
        caption=wrapped_text(o,w,h)
        times=f"{timestamp(st)},{timestamp(en)},{styles[key]},,0,0,0,,"
        if vector:
            bw,bh=caption_box(o,caption,size,w)
            bg=pal[2]
            path=rounded_ass_path(bw,bh,box_radius(bw,bh,bg_round(o)))
            if X.get("bub")=="speech":path+=" m "+" l ".join("%d %d"%(round(a),round(b)) for a,b in bubble_tail(bw,bh))
            rgb=ass_colour(bg)[4:].upper()
            vector_tags=r"{\bord0\shad0\1c&H%s&\p1}"%rgb
            events.append(f"Dialogue: 0,{times}{tags}{vector_tags}{path}")
        if "outline_1080" in o:
            color,px=caption_outline(o,h)
            stroke=(r"\3c&H%s&"%ass_colour(color)[4:].upper()) if color else ""
            tags+="{"+r"\bord%.3f"%px+stroke+"}"
        body=kara_ass(o,caption) or char_ass(o,caption,ass_alphas(o,0x55 if pal[3] else 0)) or safe_ass(caption)
        if S["lh"]:                                           # gian dong: chen mot dong trong co dung bang khoang gian
            body=body.replace(r"\N",r"\N{\fs%d}\h{\fs%d}\N"%(max(1,round(S["lh"]*h/1080)),size))
        if X.get("glow"):                                     # ruc sang: ban sao chu mo, vien day mau sang, nam duoi chu
            g=max(1.,float(X.get("glw",8) or 8))*h/1080
            events.append(f"Dialogue: {int(vector)},{times}{tags}"+"{"+r"\1a&HFF&\3c&H%s&\bord%.2f\blur%.2f\shad0"%(ass_colour(X["glow"])[4:].upper(),g,g*1.2)+"}"+body)
        top=int(vector)+(1 if X.get('glow') else 0)
        if S["b"] and not (kara_times(o) or any(char_anims(o))):        # chu dam that (dam hon \b1 cua libass): vien cung mau chu, giong khung xem
            color,px=caption_outline(o,h) if "outline_1080" in o else ((pal[1],3.) if pal[1] else (None,0.))
            token=str(o.get("font_file") or "")
            bold=size*font_em(token,str(o.get("font") or "Arial"))[0]/40
            fill=ass_colour(pal[0])[4:].upper()
            if color and px:
                events.append(f"Dialogue: {top},{times}{tags}"+"{"+r"\b0\bord%.2f\3c&H%s&"%(px+bold,ass_colour(color)[4:].upper())+"}"+body)
                events.append(f"Dialogue: {top+1},{times}{tags}"+"{"+r"\b0\bord%.2f\3c&H%s&\shad0"%(bold,fill)+"}"+body)
            else:events.append(f"Dialogue: {top},{times}{tags}"+"{"+r"\b0\bord%.2f\3c&H%s&"%(bold,fill)+"}"+body)
        else:events.append(f"Dialogue: {top},{times}{tags}{body}")
    # generate headers after gathering style keys
    for (font,pal,vector),name in styles.items():
        fg,stroke,bg,has_shadow=pal
        if vector:bg=None
        fill=ass_colour(fg);back=ass_colour("#000000","55" if has_shadow else "00")
        border,outline,shadow=(3 if bg else 1,7 if bg else (3 if stroke else 0),5 if has_shadow else 0)
        outcolour=ass_colour(bg or stroke)
        head+=f"Style: {name},{font},48,{fill},&H00FFFFFF,{outcolour},{back},0,0,0,0,100,100,0,0,{border},{outline},{shadow},5,0,0,0,1\n"
    return head+"\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"+"\n".join(events)+"\n"

_LOOPS={}
def loop_length(ff,path):
    """Do dai MOT vong lap cua GIF / APNG (giay), do bang chinh ffmpeg: doc 2 vong (chi sao chep goi, khong giai ma) roi lay moc thoi gian goi dau vong 2 — dung y so ffmpeg dung khi lap (-stream_loop). None = khong do duoc."""
    try:key=(str(path),os.path.getmtime(path))
    except OSError:return None
    if key in _LOOPS:return _LOOPS[key]
    T=None
    try:
        r=subprocess.run([ff,"-hide_banner","-nostdin","-loglevel","error","-stream_loop","1","-i",str(path),"-map","0:v:0","-c","copy","-f","framecrc","-"],capture_output=True,text=True,timeout=60,creationflags=NOWIN)
        tb=re.search(r"#tb 0: (\d+)/(\d+)",r.stdout)
        pts=[int(l.split(",")[2]) for l in r.stdout.splitlines() if l and not l.startswith("#")]
        n=len(pts)
        if tb and r.returncode==0 and n>=2 and n%2==0 and pts[n//2]>pts[n//2-1]>=pts[0]:
            T=(pts[n//2]-pts[0])*int(tb.group(1))/int(tb.group(2))
    except (OSError,ValueError,subprocess.SubprocessError):T=None
    _LOOPS[key]=T if T and T>.02 else None
    return _LOOPS[key]
LOOP_EXT=(".gif",".apng")
def anim_image(o,idx,w,h,fps,ww,hh,x,y,s,e,skip=0.,ph=None,until=None):
    """Nhan dan co hieu ung: tra ve (tham so dau vao ffmpeg, chuoi loc tao [assetX], bieu thuc x, bieu thuc y).
    Xuat tung khoang (song song): skip = so giay cua DONG THOI GIAN RIENG cua nhan dan bo qua (nhan dan da chay tu truoc khoang nay; dong ho rieng van lien tuc nen hieu ung vao / lap / ra khong chay lai); ph = vi tri trong mot vong GIF/APNG de tua toi
    (khong giai ma lai tu dau); until = moc tuyet doi het khoang xuat."""
    D=max(.2,e-s)
    ti=min(clamp(o.get("anim_dur_in",.5),.1,3),D*.6); to=min(clamp(o.get("anim_dur_out",.4),.1,3),D*.5)
    a_in,a_loop,a_out=(o.get(k) or "Không" for k in ("anim_in","anim_loop","anim_out"))
    sc,ang,xo,yo,fades=[],[],[],[],[]
    L="(t-%.4f)"%s                                  # thoi gian cuc bo trong ngu canh overlay (t la thoi gian video)
    def ease(T,d):return "(1-pow(1-min(1,max(0,%s/%.4f)),3))"%(T,d)
    if a_in=="Mờ dần":fades.append("fade=t=in:st=0:d=%.4f:alpha=1"%ti)
    elif a_in=="Bật nảy":sc.append("if(lt(t,%.4f),1+2.70158*pow(t/%.4f-1,3)+1.70158*pow(t/%.4f-1,2),1)"%(ti,ti,ti))
    elif a_in=="Phóng to":sc.append("min(1,t/%.4f)"%ti)
    elif a_in=="Xoay vào":
        sc.append("min(1,t/%.4f)"%ti);ang.append("0-6.2832*pow(1-min(1,t/%.4f),2)"%ti)
    elif a_in=="Trượt từ trái":xo.append("0-(1-%s)*(%d+%d)"%(ease(L,ti),x,ww))
    elif a_in=="Trượt từ phải":xo.append("(1-%s)*(%d-%d)"%(ease(L,ti),w,x))
    elif a_in=="Trượt từ dưới":yo.append("(1-%s)*(%d-%d)"%(ease(L,ti),h,y))
    elif a_in=="Rơi từ trên":yo.append("0-(1-%s)*(%d+%d)"%(ease(L,ti),y,hh))
    if a_out=="Mờ dần":fades.append("fade=t=out:st=%.4f:d=%.4f:alpha=1"%(D-to,to))
    elif a_out=="Thu nhỏ":sc.append("if(gt(t,%.4f),max(.02,(%.4f-t)/%.4f),1)"%(D-to,D,to))
    elif a_out=="Trượt xuống":yo.append("pow(min(1,max(0,(%s-%.4f)/%.4f)),2)*(%d-%d)"%(L,D-to,to,h,y))
    if a_loop=="Nhịp đập":sc.append("(1+.09*sin(10.5*t))")
    elif a_loop=="Lắc lư":ang.append(".22*sin(7.5*t)")
    elif a_loop=="Nảy lên xuống":yo.append("0-abs(sin(4.2*%s))*.14*%d"%(L,hh))
    elif a_loop=="Bồng bềnh":yo.append(".05*%d*sin(3.2*%s)"%(hh,L));xo.append(".02*%d*sin(1.7*%s)"%(ww,L))
    elif a_loop=="Xoay chậm":ang.append("1.4*t")
    chain=[f"fps={fps}"]
    if skip>0:chain.append("setpts=PTS+%.6f/TB"%skip)         # dong ho rieng cua nhan dan bat dau tu `skip` (truoc moi bo loc hieu ung dung t)
    chain+=[f"scale={ww}:{hh}:force_original_aspect_ratio=decrease","format=rgba"]
    op=opacity(o)
    chain.extend(fades)                                  # mo dan / nhap nhay dat TRUOC buoc doi kich thuoc: ffmpeg moi cam bo loc nao (ngoai scale) nhan khung doi kich thuoc giua chung
    if op<.999:chain.append("colorchannelmixer=aa=%.3f"%op)      # do ro rieng cua lop, nhan voi cac hieu ung ben duoi
    if a_loop=="Nhấp nháy":chain.append("colorchannelmixer=aa=.12:enable='lt(mod(t,.7),.3)'")
    if ang:chain.append("rotate=a='%s':c=black@0:ow='ceil(hypot(iw,ih))':oh='ceil(hypot(iw,ih))'"%"+".join(ang))
    if sc:chain.append("scale=w='max(2,trunc(iw*(%s)/2)*2)':h='max(2,trunc(ih*(%s)/2)*2)':eval=frame"%("*".join(sc),"*".join(sc)))
    chain.append("setpts=PTS+%.4f/TB"%s)
    need=D+.1 if until is None else min(D+.1,max(.2,until-s)+.5)
    length=max(.2,need-skip)
    if o["path"].lower().endswith(LOOP_EXT):pre=["-stream_loop","-1",*(["-ss","%.6f"%ph] if skip>0 and ph is not None else []),"-t","%.4f"%length,"-i"]
    else:pre=["-loop","1","-framerate",str(fps),"-t","%.4f"%length,"-i"]
    ex=lambda terms:("+"+"+".join(terms)) if terms else ""
    return pre,",".join(chain),f"{x}+({ww}-overlay_w)/2"+ex(xo),f"{y}+({hh}-overlay_h)/2"+ex(yo)

SPEED_MIN,SPEED_MAX=.1,4.        # toc do clip hinh (hang Video): 0,1x (cham) ... 4x. Anh tinh khong co toc do. Tu can giong dung muc cham toi da 0,1x nhu Tu can qua CapCut
def clip_speed(c):
    """Toc do phat cua clip hang Video (1 = nguyen goc). Anh tinh luon 1."""
    if str(c.get("path","")).lower().endswith(tuple(PICTURE)):return 1.
    return clamp(c.get("speed",1) or 1,SPEED_MIN,SPEED_MAX)
def src_amount(clip):
    """So giay cua TEP NGUON ma clip dung (out - in), khong tinh toc do."""
    return float(clip["out"])-float(clip.get("in",0))
def amount(clip):
    """Thoi luong cua clip tren TIMELINE = do dai nguon / toc do (toc do 0,5x -> dai gap doi)."""
    return src_amount(clip)/clip_speed(clip)
def tempo_chain(speed):
    """Doi toc do tieng GIU cao do; atempo chi an toan trong 0,5..2 nen xich nhieu bo loc. '' neu ~1x."""
    s=float(speed)
    if abs(s-1.)<.0005:return ""
    parts=[]
    while s<.5-1e-9:parts.append("atempo=0.5");s/=.5
    while s>2.+1e-9:parts.append("atempo=2.0");s/=2.
    parts.append("atempo=%.6f"%s)
    return ","+",".join(parts)
def cut_clip(clips,index,t,mode,fps=30):
    """Return a new sequential video track; audio and overlays are separate."""
    if not 0<=index<len(clips):raise ValueError("Chọn một clip trên hàng Video.")
    before=sum(amount(c) for c in clips[:index])
    old=clips[index]
    sp=clip_speed(old)
    delta=round((t-before)*fps)/fps
    a,b=old["in"],old["out"]
    cut=a+delta*sp                                         # vach phat tinh theo TIMELINE -> doi sang giay nguon theo toc do
    if min(cut-a,b-cut)/sp<.04:raise ValueError("Đặt vạch phát vào bên trong clip, không sát mép.")
    left=dict(old,**{"out":cut});right=dict(old,**{"in":cut})
    if KF.has(old):right=copy.deepcopy(right);KF.shift(right,delta)          # khung hinh chinh cua phan sau giu dung cho tren timeline
    left.pop("fo",None);right.pop("fi",None)
    left.pop("tro",None);left.pop("trod",None);right.pop("tr",None);right.pop("trd",None)        # hoat anh vao o dau clip, ra o cuoi: cat doi thi moi nua giu mot cai              # mo dan vao chi o dau clip, mo dan ra chi o cuoi: cat doi thi moi nua giu mot dau
    if mode=="head":pieces=[right];selected=index;playhead=before
    elif mode=="tail":pieces=[left];selected=index;playhead=before+delta
    elif mode=="split":pieces=[left,right];selected=index+1;playhead=before+delta
    else:raise ValueError("Lệnh cắt không hợp lệ.")
    return clips[:index]+pieces+clips[index+1:],selected,playhead

def base_length(p):
    return sum(amount(c) for c in p.get("clips",[]))
def length(p):
    return max(base_length(p),*( [float(m["end"]) for m in p.get("audio",[])] or [0] ))

LANE_FLAGS={0:("hide","lock","mute"),1:("hide","lock","mute"),2:("hide","lock"),3:("hide","lock"),4:("lock","mute")}   # hang timeline: 0 Video, 1 Anh/video chong, 2 Che mo, 3 Chu, 4 Am thanh -> cac nut dau hang (an / khoa / tat tieng) nhu CapCut


def lane_flag(p,r,flag):
    """Hang `r` (0..4) co dang bat `flag` (hide | lock | mute) khong. Cac nut khong co o hang do luon la False."""
    return bool(flag in LANE_FLAGS.get(r,()) and ((p.get("lanes") or {}).get(str(r)) or {}).get(flag))


def visible_project(p):
    """Ban dung da ap dung nut an / tat tieng cua tung hang, DUNG CHUNG cho xem thu, phat co tieng va xuat (khong sua `p`; khong co nut nao bat thi tra chinh `p`).
    - Hang Video an: hinh clip thanh den (tieng giu nguyen). Tat tieng: am goc = 0.
    - Hang Anh/video chong / Che mo / Chu an: bo han cac lop do (video chong bi an thi mat luon tieng). Tat tieng hang Anh/video: tieng video chong = 0.
    - Hang Am thanh tat tieng: moi cau giong / nhac nen giu nguyen cho (am luong 0) nen do dai ban dung khong doi.
    Hang bi khoa khong anh huong dau ra (chi chan sua tren timeline)."""
    if not any(lane_flag(p,r,f) for r in range(5) for f in ("hide","mute")):return p
    q=dict(p)
    if lane_flag(p,0,"hide"):q["clips"]=[dict(c,blank=True) for c in p.get("clips",[])]
    if lane_flag(p,0,"mute"):q["source_gain"]=0;q["clips"]=[dict(c,gain=0.) for c in q.get("clips",[])]      # tat tieng hang Video: ca am luong rieng cua tung clip
    hide={"image":lane_flag(p,1,"hide"),"video":lane_flag(p,1,"hide"),"blur":lane_flag(p,2,"hide"),"text":lane_flag(p,3,"hide")}
    mute1=lane_flag(p,1,"mute")
    layers=[]
    for o in p.get("layers",[]):
        if hide.get(o.get("kind")):continue
        if mute1 and o.get("kind")=="video":o=dict(o,gain=0)
        layers.append(o)
    q["layers"]=layers
    if lane_flag(p,4,"mute"):q["audio"]=[dict(a,gain=0) for a in p.get("audio",[])]
    return q


SUB_X, SUB_Y = .5, .86           # vi tri mac dinh cua mot dong phu de (cung la tam vung che mo mac dinh)


def place_on_blur(layers, targets=None):
    """Dat chu phu de len vung che mo (che sub cung cua video) de SRT moi hien ngay tren cho da che.
    Moi dong chu lay vung che trung thoi gian nhieu nhat; khong trung thi lay vung gan nhat ve thoi gian.
    targets: cac lop chu can dat (mac dinh: lop chu danh dau phu de `sub`, khong co thi tat ca lop chu). Tra ve so lop da dat."""
    blurs = [b for b in layers if b.get("kind") == "blur"]
    texts = [t for t in (layers if targets is None else targets) if t.get("kind") == "text"]
    if targets is None and any(t.get("sub") for t in texts):
        texts = [t for t in texts if t.get("sub")]
    if not blurs or not texts:
        return 0
    for t in texts:
        a, b = float(t.get("start", 0)), float(t.get("end", 0))
        def overlap(z):
            return min(b, float(z.get("end", 0))) - max(a, float(z.get("start", 0)))
        best = max(blurs, key=lambda z: (overlap(z), -max(0., float(z.get("start", 0)) - b, a - float(z.get("end", 0)))))
        t["x"], t["y"] = float(best.get("x", SUB_X)), float(best.get("y", SUB_Y))
    return len(texts)


SHARED_STYLE = ("font", "font_file", "anim_in", "anim_loop", "anim_out")
LINKED_STYLE = SHARED_STYLE + ("size", "look", "bg_round")      # «Liên kết» bat: doi them co chu / kieu chu o mot dong thi ca bai doi theo


def is_sub_line(l):
    """Lop chu la mot dong phu de (tu SRT / do sub / can giong: co `sub` hoac `cue`), khac chu them tay."""
    return l.get("kind") == "text" and bool(l.get("sub") or l.get("cue") is not None)


def linked_subs(layers, src):
    """Cac dong phu de di cung `src` khi «Liên kết» bat (gom ca `src`); chu them tay thi chi minh no."""
    if not is_sub_line(src):
        return [src]
    return [l for l in layers if l is src or is_sub_line(l)]


def share_sub_style(layers, src, keys, allowed=SHARED_STYLE):
    """Mot dong phu de vua doi font / hieu ung (+ co chu, kieu khi «Liên kết» bat: allowed=LINKED_STYLE) -> ap dung cho moi dong phu de khac.
    Chu them tay sau do khong co `sub` / `cue` nen chinh rieng. Tra ve so dong khac da doi."""
    keys = [k for k in keys if k in allowed]
    if not keys or not is_sub_line(src):
        return 0
    n = 0
    for l in layers:
        if l is src or not is_sub_line(l):
            continue
        before = dict(l)
        for k in keys:
            if k in src:
                l[k] = src[k]
            else:
                l.pop(k, None)
        n += l != before
    return n


OUT_VISIBLE=.2        # anh / logo / video chong keo ra ngoai khung: it nhat bay nhieu phan thanh (dung 20 %) con nam trong khung

TEXT_CENTER=(-.6,1.6)    # tam chu keo ra ngoai khung toi da bay nhieu (ti le khung); giao dien con gioi han them theo kich thuoc that cua chu (xem center_range)


def center_range(extent,inside=False):
    """Khoang toa do TAM (ti le khung 0..1) ma mot hop rong / cao `extent` (ti le khung) keo duoc ma van hop le.
    inside=False (chu, anh, nhan dan, logo, video chong): ra sat va ra ngoai mep, con it nhat OUT_VISIBLE cua hop trong khung -> hop theo sat con tro toi tan gioi han
    (khong co doan 'ket' phai keo qua moi bat dau di nguoc lai). inside=True (che mo): luon nam tron trong khung."""
    e=max(0.,float(extent))
    if inside:
        return min(.5,e/2),max(.5,1-e/2)
    k=(.5-OUT_VISIBLE)*e
    return -k,1+k


def clip_gain(c,base):
    """Am luong tieng goc cua MOT clip (nhan, 1 = nguyen goc): khoa `gain` cua clip neu co, khong thi am luong goc chung cua ban dung (`base`)."""
    return clamp(c.get("gain",base),0,VOICE_GAIN_MAX)

def rect(o,w,h,inside=True):
    """Hop cua lop. inside=True (che mo): luon nam trong khung. inside=False (anh / logo / video chong): duoc keo ra sat va ra ngoai mep
    nhu CapCut (logo co vien trong suot van ap sat mep duoc), chi giu lai >= OUT_VISIBLE cua hop trong khung."""
    ww=max(2,int(clamp(o.get("w",.8),.02,1)*w)//2*2)
    hh=max(2,int(clamp(o.get("h",.12),.02,1)*h)//2*2)
    if inside:
        x=int(clamp(o.get("x",.5)*w-ww/2,0,w-ww))//2*2
        y=int(clamp(o.get("y",.88)*h-hh/2,0,h-hh))//2*2
    else:
        x=int(clamp(o.get("x",.5)*w-ww/2,-ww*(1-OUT_VISIBLE),w-ww*OUT_VISIBLE))//2*2
        y=int(clamp(o.get("y",.88)*h-hh/2,-hh*(1-OUT_VISIBLE),h-hh*OUT_VISIBLE))//2*2
    return x,y,ww,hh

def overlay_ops(layers,w,h,duration):
    """Reuse the identical blur filter for consecutive auto masks with shared geometry."""
    pending={}
    def merge_spans(v):
        spans=[]
        for a,b in sorted(v):
            if spans and spans[-1][1]>=a:
                spans[-1][1]=max(spans[-1][1],b)
            else:spans.append([a,b])
        return spans
    def flush():
        for spec,spans in pending.values():
            for n in range(0,len(spans),72):  # Bound expression size for very long projects.
                yield spec,merge_spans(spans[n:n+72])
        pending.clear()
    for o in layers:
        start=clamp(o.get("start",0),0,duration)
        end=clamp(o.get("end",duration),start,duration)
        if end<=start:continue
        if o["kind"]=="blur" and o.get("ocr") and not o.get("kf"):
            key=(*rect(o,w,h),o.get("strength",16))
            pending.setdefault(key,(o,[]))[1].append((start,end))
        else:
            yield from flush()
            yield o,[(start,end)]
    yield from flush()

@lru_cache(maxsize=8)
def filter_file_option(ff):
    # The legacy flag was removed in FFmpeg 9. Older bundled releases do not
    # support the generic option-from-file syntax.
    try:
        q=shell(ff,["-hide_banner","-h","full"],timeout=8)
        options=q.stdout+q.stderr
        if b"-filter_complex_script" not in options and b"-filter_complex" in options:
            return "-/filter_complex"
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "-filter_complex_script"


def slice_clips(clips,a,b):
    """Cac clip hang Video cat vao khoang [a,b) cua ban dung (giay): clip nam tron / mot phan trong khoang, `in` / `out` tinh lai. Dung de xuat tung doan song song."""
    out=[];pos=0.
    for c in clips:
        d=amount(c);c0,c1=pos,pos+d;pos=c1
        lo,hi=max(a,c0),min(b,c1)
        if hi-lo<.001:continue
        sp=clip_speed(c)
        i0=float(c.get("in",0))+(lo-c0)*sp
        piece=dict(c,**{"in":i0,"out":i0+(hi-lo)*sp})
        if edit_adjust.has_fade(c) or lo-c0>1e-6 or c1-hi>1e-6:piece.update(_t0=lo-c0,_dur=d)      # mo dan / diem / hieu ung tinh theo ca clip, khong theo manh vua cat
        out.append(piece)
    return out

def window_frames(t0,t1,fps):
    """So khung hinh cua khoang [t0,t1) khi xuat song song theo khoang: round(t1*fps)-round(t0*fps) -> tong cac khoang = round(tong*fps), khong lech tich luy."""
    return max(1,round(t1*fps)-round(t0*fps))

CLIP_MAX=100       # toi da bay nhieu clip hinh trong MOT lenh ffmpeg (mo het cung luc, dong lenh Windows <= ~32k ky tu); nhieu hon thi edit_parallel chia theo cum clip
AUDIO_MAX=32       # toi da bay nhieu lop tieng truc tiep trong mot lenh; nhieu hon thi edit_premix tron san
def build(ff,p,tmp,encoder,output,opts=None,part="all",window=None,tag=""):
    """part: "all" (hinh + tieng, nhu cu) | "video" (chi hinh) | "audio" (chi tieng). window=(a,b): chi khoang [a,b) cua ban dung — thoi gian cac lop giu nguyen
    (tuyet doi): dong hinh duoc doi +a truoc khi chong lop / ghi chu, roi ve 0 truoc khi ma hoa. tag: hau to ten tep graph / phu de (nhieu lenh chay cung thu muc)."""
    opts=dict(opts or {})
    w,h=out_size(p,opts) if opts else SIZES[p["size"]]
    fps=int(opts.get("fps") or p.get("fps",30))
    if fps not in (24,25,30,50,60): raise ValueError("FPS không hợp lệ.")
    dur=length(p); base=base_length(p)
    if not 0<base<=dur: raise ValueError("Thêm ít nhất một clip hình có thời lượng hợp lệ.")
    if not window and len(p["clips"])>CLIP_MAX: raise ValueError("Quá nhiều clip hình cho một lệnh xuất; Edit tự chia theo cụm clip khi xuất, hãy xuất lại từ nút Xuất MP4.")
    if any(amount(c)<(.001 if c.get("gap") else .04) or c.get("in",0)<0 for c in p["clips"]): raise ValueError("Có đoạn cắt không hợp lệ.")
    full=dur                                              # do dai ca ban dung (cac lop tinh theo thoi gian nay)
    t0=0.
    clips=p["clips"];layers=p["layers"]
    if window:
        t0,t1=float(window[0]),float(window[1])
        if not 0<=t0<t1<=base+.001 or dur-base>.02:raise ValueError("Khoảng xuất song song không hợp lệ.")
        clips=slice_clips(p["clips"],t0,t1);dur=base=t1-t0
        layers=[o for o in p["layers"] if float(o.get("end",full))>t0-.05 and float(o.get("start",0))<t1+.05]
        if not clips:raise ValueError("Khoảng xuất song song không có hình.")
    layers=edit_shapes.materialize(layers,w,h,rect)          # hinh ve 2D: PNG dung kich thuoc luc xuat (net sac, day net theo chieu cao khung)
    want_v=part!="audio"
    silent=opts.get("audio")=="Không âm thanh" or part=="video"      # silent: khong tao day tieng (hoac chi xuat hinh)
    if not silent and len(p["audio"])>AUDIO_MAX: raise ValueError("Quá nhiều lớp tiếng cho một lệnh xuất (tối đa %d); Edit tự trộn sẵn giọng khi xuất, hãy xuất lại."%AUDIO_MAX)
    cmd=[ff,"-hide_banner","-nostdin","-y","-loglevel","error","-filter_complex_threads","2"]
    f=[]; idx=0
    gain=clamp(p.get("source_gain",.25),0,VOICE_GAIN_MAX)
    for i,c in enumerate(clips):
        # A silent source still contributes its exact duration; don't reopen
        # the video for an audio-only job just to synthesize that silence.
        cg=clip_gain(c,gain)                                   # am luong rieng cua clip (neu co) thay cho am luong goc chung
        if not want_v and not (c.get("audio") and cg>0):
            f.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={amount(c):.6f}[b{i}]")
            continue
        sp=clip_speed(c)
        if c.get("gap"):
            cmd+=["-f","lavfi","-i",f"color=c=black:s={w}x{h}:r={fps}:d={amount(c):.6f}"]
        else:
            if Path(c["path"]).suffix.lower() in PICTURE:
                cmd+=["-loop","1","-framerate",str(fps)]
            else:
                cmd+=["-ss",f"{max(0.,float(c.get('in',0))-(.0005 if window else 0)):.6f}"]
                if p.get("dec_threads"):cmd+=["-threads",str(int(p["dec_threads"]))]      # xuat theo cum clip: moi dau vao 1 luong giai ma (hang chuc bo giai ma cung mo: nhieu luong moi bo = het RAM, nhat la AV1 / 4K)
            cmd+=["-t",f"{src_amount(c):.6f}","-i",c["path"]]
        slow=f",setpts=(PTS-STARTPTS)/{sp:.6f}" if abs(sp-1.)>=.0005 else ""        # tocdo clip: keo gian / nen thoi gian hinh truoc khi lay mau lai theo fps
        blank=",drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill" if c.get("blank") else ""      # hang Video bi an: hinh den (tieng giu nguyen)
        flip=("hflip," if "h" in str(c.get("flip") or "") else "")+("vflip," if "v" in str(c.get("flip") or "") else "")        # lat ngang / doc (soi guong) truoc khi co khung
        place=xform_filter(w,h,c) if has_xform(c) and not KF.keyed(c,KF.CLIP_KEYS) else f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"      # hinh bi keo / co gian: dat theo (zoom, ox, oy); khong thi vua khung nhu cu
        pre=crop_filter(c)+stab_filter(c)+smooth_filter(c)+skin_filter(c,i)+edit_adjust.ffmpeg_pre(c,tmp)      # cat khung + chong rung + xoay + chinh mau / bo loc: truoc buoc dat hinh vao khung (thanh den hai ben khong bi doi mau)
        lo=float(c.get("_t0",0.));whole=float(c.get("_dur",amount(c)))       # doan xuat song song cat giua clip: mo dan van tinh theo ca clip
        fade=edit_adjust.ffmpeg_fade_video(c,whole,lo)
        mot=KF.clip_filter(w,h,c,lo,i)                                         # khung hinh chinh: thu phong / vi tri doi theo diem (kieu CapCut)
        mot+=(","+motion_filter(w,h,c,lo,whole,i)) if has_motion(c) else ""      # Tu dung: phong cham / giat zoom / lia ngang (sau khi dat hinh vao khung: khung luon kin)
        mot+=edit_vfx.ffmpeg(c,w,h,lo,i,tmp)                                     # hieu ung dong (rung, nhip phong, guong, chia o...): ca khung, cung cong thuc voi khung xem
        mot+=trans_filter(c,lo,w,h,i)                                        # chuyen canh vao: chop / phong / truot / quet / xoay... o dau canh
        mot+=edit_vfx.trans_out_ffmpeg(c,w,h,lo,i,whole)                     # hoat anh ra (kieu CapCut «Ra»): cung cong thuc, dem nguoc tu cuoi clip
        if want_v and blur_bg(c):                                            # nguyen hinh tren nen mo cua chinh no
            r=max(4,min(w,h)//24)
            f.append(f"[{idx}:v]{flip}{pre}split[bga{i}][bgb{i}]")
            f.append(f"[bga{i}]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur={r}:2,eq=brightness=-0.06[bgc{i}]")
            f.append(f"[bgb{i}]scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2[bgd{i}]")
            f.append(f"[bgc{i}][bgd{i}]overlay=(W-w)/2:(H-h)/2,setsar=1{blank}{slow},fps={fps},format=yuv420p{mot}{fade},setpts=PTS-STARTPTS[v{i}]")
        elif want_v:f.append(f"[{idx}:v]{flip}{pre}{place},setsar=1{blank}{slow},fps={fps},format=yuv420p{mot}{fade},setpts=PTS-STARTPTS[v{i}]")
        if want_v and edit_mask.get(c) and f and f[-1].endswith(f"[v{i}]"):      # mat na (kieu CapCut): ngoai mat na la den
            mk=edit_mask.ffmpeg(edit_mask.get(c),w,h,tmp,f"c{i}")
            f[-1]=f[-1][:-len(f"[v{i}]")]+f",format=rgba[mka{i}];movie={mk},format=gray[mkb{i}];[mka{i}][mkb{i}]alphamerge,premultiply=inplace=1,format=yuv420p[v{i}]"
        if silent:pass
        elif c.get("audio") and (cg>0 or KF.keyed(c,"gain")):
            f.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS{tempo_chain(sp)}{denoise_chain(c)},{KF.volume(c,lo,cg,VOICE_GAIN_MAX)}{edit_adjust.ffmpeg_fade_audio(c,whole,lo)},apad,atrim=duration={amount(c):.6f}[b{i}]")
        else:
            f.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={amount(c):.6f}[b{i}]")
        idx+=1
    nc=len(clips)
    if not want_v:f.append("".join(f"[b{i}]" for i in range(nc))+f"concat=n={nc}:v=0:a=1[bsum]")             # chi tieng (xuat song song)
    elif silent:f.append("".join(f"[v{i}]" for i in range(nc))+f"concat=n={nc}:v=1:a=0[vsum]")
    else:f.append("".join(f"[v{i}][b{i}]" for i in range(nc))+f"concat=n={nc}:v=1:a=1[vsum][bsum]")
    last="vsum"
    if want_v and t0>0:                                   # xuat tung khoang: thoi gian tuyet doi de enable / phu de ASS khop dung
        f.append(f"[vsum]setpts=PTS+{t0:.6f}/TB[vabs]");last="vabs"
    if want_v and dur-base>.02:
        f.append(f"[{last}]tpad=stop_mode=clone:stop_duration={dur-base:.6f}[extended]");last="extended"
    vsrc={}                                              # lop video chong -> chi so dau vao (de lay tieng cua no)
    def put(j,o,times):                                  # mot lop anh / video chong / che mo chong len [last]
        nonlocal idx,last
        kind=o["kind"]
        if kind not in ("blur","image","video"): return
        x,y,ww,hh=rect(o,w,h,kind=="blur")
        if kind=="image" and edit_mask.get(o) and not str(o.get("path","")).lower().endswith((".gif",".apng")):      # mat na tren anh: nuong vao ban PNG tam
            try:
                from PIL import Image as _I
                with _I.open(o["path"]) as im_:pic=im_.convert("RGBA")
                pic=edit_mask.apply(pic,edit_mask.get(o));mp=Path(tmp)/f"masked_{j}.png";pic.save(mp)
                o=dict(o,path=os.fspath(mp));o.pop("mask",None)
            except Exception:pass
        enable="enable='"+"+".join(f"between(t,{st:.6f},{en:.6f})" for st,en in times)+"'"
        turn=layer_turn(o) if kind!="blur" else 0.
        rot=f",rotate=a={math.radians(turn):.6f}:ow='rotw({math.radians(turn):.6f})':oh='roth({math.radians(turn):.6f})':c=black@0" if abs(turn)>.05 else ""
        def mix_alpha(st,en):                             # do mo: muc co dinh, hoac doi theo diem (lenh sendcmd theo tung khung)
            if not KF.keyed(o,"opacity"):
                return f",colorchannelmixer=aa={opacity(o):.3f}" if opacity(o)<.999 else ""
            name=f"op{j}";lines=[];prev=None
            for n in range(int((en-st)*fps)+2):
                v=clamp(KF.value(o,"opacity",n/fps),0,1)
                if prev is None or abs(v-prev)>=.002:
                    lines.append(f"{max(0.,st+(n-.5)/fps):.6f} colorchannelmixer@{name} aa {v:.4f};");prev=v
            (tmp/f"{name}{tag}.cmd").write_text("\n".join(lines)+"\n",encoding="ascii")
            return f",sendcmd=f={name}{tag}.cmd,colorchannelmixer@{name}=aa={clamp(KF.value(o,'opacity',0),0,1):.4f}"
        mode=edit_blend.get(o) if kind!="blur" else ""
        def stack(xy):                                   # dat [asset j] len hinh: thuong = overlay; co che do hoa tron = chuoi blend
            if mode:return edit_blend.chain(j,last,mode,xy,enable,(w,h),fps,t0,dur)
            return [f"[{last}][asset{j}]overlay={xy}:{enable}[over{j}]"]
        if kind=="blur":
            rad=min(max(1,int(o.get("strength",16))),max(1,min(ww,hh)//4-1))
            at=f"{x}:{y}";cut=at
            if KF.keyed(o,("x","y")):                     # che mo chay theo diem (vd. «Bám theo vật»): vung cat va cho dat doi theo tung khung
                T=f"(t-{clamp(o.get('start',0),0,full):.6f})"
                bx=f"2*trunc(max(0,min({w-ww},({KF.expr(o,'x',T)})*{w}-{ww/2:.1f}))/2)";by=f"2*trunc(max(0,min({h-hh},({KF.expr(o,'y',T)})*{h}-{hh/2:.1f}))/2)"
                cut=f"x='{bx}':y='{by}'";at=f"x='{bx}':y='{by}':eval=frame"
            f.extend((f"[{last}]split[keep{j}][patch{j}]",f"[patch{j}]crop={ww}:{hh}:{cut},boxblur={rad}:2[patchout{j}]",
                      f"[keep{j}][patchout{j}]overlay={at}:{enable}[over{j}]"))
        elif KF.visual(o) and not str(o.get("path","")).lower().endswith((".gif",".apng")):      # khung hinh chinh: vi tri / kich thuoc doi theo diem (kieu CapCut)
            st,en=times[0]
            T=f"(t-{st:.6f})"
            X,Y,WF,HF=(KF.expr(o,k,T) for k in ("x","y","w","h"))
            mix=mix_alpha(st,en)
            if kind=="video":
                skip=math.floor((t0-st-1.)*fps)/fps if window and t0-st>1. else 0.
                tail=min(en,t0+dur+.5)-st-skip if window else en-st
                cmd.extend(("-ss",f"{max(0.,float(o.get('in',0))+skip):.3f}","-t",f"{tail:.3f}","-i",o["path"]))
                head=f"[{idx}:v]setpts=PTS-STARTPTS+{st+skip:.6f}/TB,{chroma_filter(o)}"
                vsrc[id(o)]=idx
                mki=bgmask_input(o,skip,tail)
                if mki:
                    cmd.extend(mki);idx+=1
                    f.append(f"[{idx}:v]setpts=PTS-STARTPTS+{st+skip:.6f}/TB,format=gray[mkr{j}]")
                    f.append(f"[{idx-1}:v]setpts=PTS-STARTPTS+{st+skip:.6f}/TB,{chroma_filter(o)}format=rgba[vsr{j}]")
                    f.append(f"[mkr{j}][vsr{j}]scale2ref[mks{j}][vss{j}];[vss{j}][mks{j}]alphamerge[vam{j}]")
                    head=f"[vam{j}]"
            else:
                cmd.extend(("-loop","1","-framerate",str(fps),"-t",f"{max(.1,en-st)+.1:.3f}","-i",o["path"]))
                head=f"[{idx}:v]setpts=PTS-STARTPTS+{st:.6f}/TB,"
            k=f"min({w}*max(0.02,{WF})/iw,{h}*max(0.02,{HF})/ih)"
            if KF.keyed(o,"rot") or abs(turn)>.05:          # co xoay: phong toi co lon nhat truoc, xoay tren khung vuong co dinh, roi moi thu theo diem
                SW,SH=probe(ff,o["path"])["size"] or (w,h)
                fit=lambda wf,hf:min(w*max(.02,wf)/SW,h*max(.02,hf)/SH)
                top=max(fit(KF.value(o,"w",n/fps),KF.value(o,"h",n/fps)) for n in range(int((en-st)*fps)+2))
                A="(%s)*PI/180"%KF.expr(o,"rot",T) if KF.keyed(o,"rot") else "%.6f"%math.radians(turn)
                chain=(f"format=rgba,scale={max(2,round(SW*top/2)*2)}:{max(2,round(SH*top/2)*2)},"
                       f"rotate=a='{A}':ow='2*ceil(hypot(iw,ih)/2)':oh=ow:c=black@0")
                if KF.keyed(o,("w","h")):
                    F=f"min({w}*max(0.02,{WF})/{SW},{h}*max(0.02,{HF})/{SH})/{top:.8f}"
                    chain+=f",scale=w='max(2,trunc(iw*{F}/2)*2)':h='max(2,trunc(ih*{F}/2)*2)':eval=frame"
            else:chain=f"format=rgba,scale=w='max(2,trunc(iw*{k}/2)*2)':h='max(2,trunc(ih*{k}/2)*2)':eval=frame"
            f.extend((f"{head}{chain}{mix}[asset{j}]",
                      *stack(f"x='({X})*W-overlay_w/2':y='({Y})*H-overlay_h/2':eval=frame:eof_action=pass")))
            idx+=1
        elif kind=="video":                              # video chong (hinh trong hinh): doc tu diem `in`, hien tu `start` den `end`
            st,en=times[0]
            skip=math.floor((t0-st-1.)*fps)/fps if window and t0-st>1. else 0.        # khoang xuat song song: video chong da chay tu truoc -> tua thang toi do (khong giai ma tu dau)
            tail=min(en,t0+dur+.5)-st-skip if window else en-st
            cmd.extend(("-ss",f"{max(0.,float(o.get('in',0))+skip):.3f}","-t",f"{tail:.3f}","-i",o["path"]))
            mix=f",colorchannelmixer=aa={opacity(o):.3f}" if opacity(o)<.999 else ""
            key=chroma_filter(o)
            mki=bgmask_input(o,skip,tail)
            src_lbl=f"[{idx}:v]setpts=PTS-STARTPTS+{st+skip:.6f}/TB,"
            if mki:                                       # «Xóa nền người»: ghep video mat na lam kenh trong suot
                vsrc[id(o)]=idx
                cmd.extend(mki);idx+=1
                f.append(f"[{idx}:v]setpts=PTS-STARTPTS+{st+skip:.6f}/TB,format=gray[mkr{j}]")
                f.append(f"{src_lbl}{key}format=rgba[vsr{j}]")
                f.append(f"[mkr{j}][vsr{j}]scale2ref[mks{j}][vss{j}];[vss{j}][mks{j}]alphamerge[vam{j}]")
                src_lbl=f"[vam{j}]";key=""
            lm=edit_mask.get(o)
            if lm:                                        # mat na tren video chong: trong suot ngoai mat na
                mk=edit_mask.ffmpeg(lm,ww,hh,tmp,f"l{j}")
                f.append(f"{src_lbl}scale={ww}:{hh}:force_original_aspect_ratio=decrease,{key}format=rgba[asr{j}]")
                f.append(f"movie={mk},format=gray[mkm{j}];[mkm{j}][asr{j}]scale2ref[mkn{j}][asq{j}];[asq{j}][mkn{j}]alphamerge[asm{j}]")
                src_lbl=f"[asm{j}]";key=""
            f.extend((f"{src_lbl}"+("format=rgba"+mix if lm else f"scale={ww}:{hh}:force_original_aspect_ratio=decrease,{key}format=rgba{mix}")+rot+f"[asset{j}]",
                      *stack(f"x={x}+({ww}-overlay_w)/2:y={y}+({hh}-overlay_h)/2:eof_action=pass")))
            if not mki:vsrc[id(o)]=idx
            idx+=1
        elif has_anim(o) or o["path"].lower().endswith((".gif",".apng")):
            st,en=times[0]
            skip,ph=0.,None
            if window and t0-st>1.:                      # nhan dan chay tu truoc khoang nay: khong giai ma lai tu dau (GIF / APNG dai: hang chuc giay moi khoang), tua toi dung vi tri
                skip=math.floor((t0-st-1.)*fps)/fps
                if o["path"].lower().endswith(LOOP_EXT):
                    T=loop_length(ff,o["path"])
                    if T:ph=math.fmod(skip,T)
                    else:skip=0.
            pre,chain,xe,ye=anim_image(o,idx,w,h,fps,ww,hh,x,y,st,en,skip,ph,(t0+dur) if window else None)
            cmd.extend((*pre,o["path"]))
            f.extend((f"[{idx}:v]{chain}"+(",format=rgba"+rot if rot else "")+f"[asset{j}]",*stack(f"x='{xe}':y='{ye}'")))
            idx+=1
        else:
            cmd.extend(("-i",o["path"]))
            mix=f",colorchannelmixer=aa={opacity(o):.3f}" if opacity(o)<.999 else ""
            f.extend((f"[{idx}:v]scale={ww}:{hh}:force_original_aspect_ratio=decrease,format=rgba{mix}{rot}[asset{j}]",
                      *stack(f"x={x}+({ww}-overlay_w)/2:y={y}+({hh}-overlay_h)/2")))
            idx+=1
        last=f"over{j}"
    ops=list(enumerate(overlay_ops(layers,w,h,full))) if want_v else []
    on_top=lambda o:bool(o.get("top")) and o.get("kind") in ("image","video")       # anh / video «trên phụ đề»: chong SAU lop chu (giong khung xem)
    for j,(o,times) in ops:
        if not on_top(o):put(j,o,times)
    if want_v and any(o["kind"]=="text" for o in layers):
        (tmp/f"text{tag}.ass").write_text(make_ass(layers,w,h),encoding="utf-8")
        fontfiles=list(dict.fromkeys(o["font_file"] for o in layers if o.get("font_file")))
        if fontfiles:
            (tmp/"fonts").mkdir(exist_ok=True)
            for j,name in enumerate(fontfiles):
                src=resolve_font(name)
                if src.suffix.lower() not in (".ttf",".otf") or not src.is_file():raise ValueError("Không tìm thấy tệp font: "+src.name)
                shutil.copyfile(src,tmp/"fonts"/(str(j)+src.suffix.lower()))
        f.append(f"[{last}]ass=text{tag}.ass"+(":fontsdir=fonts" if fontfiles else "")+"[outv]");last="outv"
    for j,(o,times) in ops:
        if on_top(o):put(j,o,times)
    if want_v and t0>0:f.append(f"[{last}]setpts=PTS-STARTPTS[outt]");last="outt"             # ve 0 truoc khi ma hoa (khong de bo ma hoa chen khung de lap cho trong dau doan)
    nfr=None
    if want_v and window and part=="video":
        # Moi khoang hinh phai co DUNG so khung de cac khoang noi lai khong lech tich luy so voi tieng (truoc day `-t` lam tron LEN moi khoang ~0,5 khung: video dai lech vai giay o cuoi).
        # So khung cong don theo giay tuyet doi nen khoang ke tiep bat dau dung cho. Chi ap cho xuat tung khoang hinh; cac duong xuat khac giu nguyen nhu truoc.
        nfr=window_frames(t0,t1,fps)
        f.append(f"[{last}]tpad=stop_mode=clone:stop_duration=1[outn]");last="outn"
    tags=["[bsum]"]
    for j,a in enumerate(p["audio"]):
        if silent:break
        st=clamp(a.get("start",0),0,full); te=clamp(a["end"],st,full)-st
        if window and (st+te<=t0+.001 or st>=t0+dur-.001):continue            # xuat tung khoang: lop tieng khong cham toi khoang nay
        seek=0
        # Only seek the freshly premixed 48 kHz PCM (all speed, trim, pitch
        # and voice effects are already baked in). Ordinary user tracks and
        # source audio keep their previous path and filters. Seek in whole
        # 32-second blocks: divisible by WAV demuxer packet sizes up to
        # 4096 stereo samples at 48 kHz. Preserve packet boundaries through
        # the existing limiter; exact trim stays in the filter.
        if part=="audio" and window and a.get("_export_pcm48") and st==0:
            seek=max(0,((math.floor(t0)-1)//32)*32)
            if seek:
                cmd.extend(("-ss",str(seek)))
        cmd.extend(("-i",a["path"]))
        delay=round((st-t0)*1000) if window else round(st*1000)
        chain=f"[{idx}:a]{voice_filters(a)},atrim=duration={max(.01,te-seek):.6f},asetpts=PTS-STARTPTS"
        lo=0.
        if window and st<t0:chain+=f",atrim=start={t0-st-seek:.6f},asetpts=PTS-STARTPTS";delay=0;lo=t0-st
        f.append(f"{chain}{edit_adjust.ffmpeg_fade_audio(a,te,lo)},{KF.volume(a,lo,clamp(a.get('gain',1),0,VOICE_GAIN_MAX),VOICE_GAIN_MAX)},adelay={max(0,delay)}:all=1[voice{j}]")
        tags.append(f"[voice{j}]");idx+=1
    for j,o in enumerate(p["layers"]):                   # tieng cua video chong (mac dinh tat; dat Am luong > 0 de nghe)
        g=clamp(o.get("gain",0),0,2)
        if silent or o["kind"]!="video" or not o.get("audio") or (g<=.001 and not KF.keyed(o,"gain")) or id(o) not in vsrc:continue
        st=clamp(o.get("start",0),0,dur)
        f.append(f"[{vsrc[id(o)]}:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,{KF.volume(o,0.,g,2.)},adelay={round(st*1000)}:all=1[vox{j}]")
        tags.append(f"[vox{j}]")
    if not silent:                                      # khong am thanh: bo han day chuyen am (anullsink/apad de treo hoac loi o ffmpeg 7+)
        f.append("".join(tags)+f"amix=inputs={len(tags)}:duration=longest:normalize=0,alimiter=limit=0.95:level=0:latency=1,apad[outa]")
    (tmp/f"graph{tag}.txt").write_text(";\n".join(f),encoding="ascii")
    if part=="audio":                                    # chi tieng (xuat song song): AAC theo lua chon, khong co hinh; tung khoang cua ban dung dai thi ra WAV roi ghep + ma hoa AAC mot lan
        if str(output).lower().endswith(".wav"):codec=["-c:a","pcm_s16le"]
        else:
            kb=re.search(r"(\d+)",opts.get("audio","AAC 192 kbps"));codec=["-c:a","aac","-b:a",f"{kb.group(1) if kb else 192}k"]
        return cmd+[filter_file_option(ff),f"graph{tag}.txt","-map","[outa]","-t",f"{dur:.6f}",*codec,"-progress","pipe:1",str(output)]
    if opts:enc=video_args(encoder,opts.get("codec","H.264"),opts.get("quality","Được đề xuất"),opts.get("custom_mbps",10))
    else:enc=["-c:v","h264_nvenc","-preset","p3","-rc","vbr","-cq","20","-b:v","0"] if encoder=="nvenc" else ["-c:v","libx264","-preset","veryfast","-crf","20"]
    audio_opt=opts.get("audio","AAC 192 kbps")
    if audio_opt=="Không âm thanh":aud=["-an"];amap=[]
    else:
        kb=re.search(r"(\d+)",audio_opt);aud=["-c:a","aac","-b:a",f"{kb.group(1) if kb else 192}k"];amap=["-map","[outa]"]
    if opts.get("inter"):                                # tep trung gian cua xuat 2 buoc (ban dung nhieu clip + lop dong): H.264 chat luong cao + PCM, khong nen lai tieng
        enc={"nvenc":["-c:v","h264_nvenc","-preset","p4","-rc","vbr","-cq","15","-b:v","0"],"qsv":["-c:v","h264_qsv","-preset","veryfast","-global_quality","15"],
             "amf":["-c:v","h264_amf","-quality","speed","-rc","cqp","-qp_i","16","-qp_p","16","-qp_b","16"]}.get(encoder,["-c:v","libx264","-preset","veryfast","-crf","14"])
        if amap:aud=["-c:a","pcm_s16le"]
    if part=="video":                                    # mot khoang hinh (khong tieng) -> .mp4 rieng, ghep lai bang -c copy (mkv lam tron moc thoi gian ve mili giay -> lech khung)
        return cmd+[filter_file_option(ff),f"graph{tag}.txt","-map",f"[{last}]","-an","-t",f"{dur:.6f}",*(("-frames:v",str(nfr)) if nfr else ()),"-r",str(fps),
                    *enc,"-threads",str(encoder_threads()),"-pix_fmt","yuv420p","-progress","pipe:1",str(output)]
    return cmd+[filter_file_option(ff),f"graph{tag}.txt","-map",f"[{last}]",*amap,"-t",f"{dur:.6f}",*(("-frames:v",str(nfr)) if nfr else ()),"-r",str(fps),
                *enc,"-threads",str(encoder_threads()),"-pix_fmt","yuv420p",*aud,"-movflags","+faststart","-progress","pipe:1",str(output)]

class Done(tuple):
    """Ket qua xuat: (bo ma hoa, so giay) - van gom 2 phan tu nhu cu. `.fallbacks` = [(bo ma hoa da bi bo, ly do ngan)] de bao nguoi dung vi sao GPU khong duoc dung."""
    def __new__(cls,enc,sec,fallbacks=()):
        self=super().__new__(cls,(enc,sec));self.fallbacks=list(fallbacks);return self

def render(ff,p,dest,auto=True,notify=lambda s:None,cancel=None,opts=None):
    dest=Path(dest).resolve()
    if dest.suffix.lower() not in (".mp4",".mov"): raise ValueError("Tệp xuất cần có đuôi .mp4 hoặc .mov.")
    if opts and "Chỉ CPU" in str(opts.get("encoder","")):auto=False
    all_inputs=[Path(x["path"]).resolve() for x in [*p.get("clips",[]),*p.get("audio",[]),*(l for l in p.get("layers",[]) if l["kind"] in ("image","video") and not l.get("shape"))] if not x.get("gap")]
    for path in all_inputs:
        if path==dest: raise ValueError("Không thể ghi đè lên tệp nguồn.")
        if not path.is_file(): raise ValueError("Thiếu tệp: "+path.name)
    if os.name=="nt": ff=os.path.abspath(ff) if os.path.isfile(ff) else ff
    result,errors,fallbacks=None,[],[]
    import edit_premix,edit_parallel
    try:edit_parallel.clean_stale_temp(dest.parent)           # thu muc tam .autoedit-* cua lan xuat bi tat giua chung (cu hon 24 gio): don di cho do ton o dia
    except Exception:pass
    with tempfile.TemporaryDirectory(prefix=".autoedit-",dir=dest.parent) as dirname:
        folder=Path(dirname); out=folder/("video"+dest.suffix.lower())
        chunked=edit_parallel.need_chunks(p,opts,ff)
        windows=None;two_pass=False;floor=0
        if chunked:
            two_pass=not edit_parallel.layers_ok(p)         # co video chong / anh dong / GIF / doan duoi: ghep clip truoc (tep trung gian), roi MOT lenh cho moi lop
            opts=dict(opts or {})
            p=dict(p,dec_threads=1)                          # moi dau vao 1 luong giai ma (xem build): hang chuc bo giai ma cung mo
            per=int(opts.get("chunk_clips") or 0);jobs_cap=int(opts.get("jobs") or 0)       # tu dat thi giu nguyen; khong thi tinh theo RAM con trong + loai nguon (AV1 / 4K ton nhieu)
            if not per:
                try:per,jobs_cap=edit_parallel.memory_plan(ff,p,max(edit_parallel.chunk_jobs(e) for e in ("nvenc","qsv","amf","cpu")))
                except Exception:per,jobs_cap=edit_parallel.CHUNK_CLIPS,0
            windows=edit_parallel.clip_windows(p,per);shrinks=[0]
        need_bytes=int(est_size_mb(p,opts)*2.2*1024*1024+(length(p)*192000 if opts.get("audio")!="Không âm thanh" else 0)+(200<<20)) if chunked and opts else 0
        cache={}
        cur={"p":p}                                          # ban dung dang xuat (xuat 2 buoc: thay clip bang tep trung gian)
        def premixed(note=notify,gate=cancel):
            """Hang tram / nghin lop giong: tron san thanh 1 lop (lenh ffmpeg khong mo noi ngan dau vao). Chi lam mot lan (xuat song song roi quay ve cach cu dung lai)."""
            if "pr" not in cache:
                cache["pr"]=edit_premix.premixed_project(ff,cur["p"],folder,gate,note) if edit_premix.needed(cur["p"],opts) else cur["p"]
            return cache["pr"]
        encs=list(("nvenc","qsv","amf","cpu") if (auto and opts) else ("nvenc","cpu") if auto else ("cpu",))
        def drop(enc,why):
            """Bo mot bo ma hoa (vd. NVENC -> CPU): ghi LY DO vao nhat ky + bao tren thanh trang thai, de khong phai doan vi sao GPU khong chay."""
            reason=edit_parallel.short_reason(why)
            fallbacks.append((enc,reason));edit_parallel.log_fallback(enc,reason)
            nxt=[x for x in encs[encs.index(enc)+1:] if x!=enc]
            if nxt:notify("%s không dùng được (%s): chuyển sang %s…"%(enc.upper(),reason,nxt[0].upper()))
        def shrink(enc,e):
            """Chia theo cum clip bi loi GIAI MA / het RAM (nguon AV1 / 4K, may dang chay SmartCut...): cum nho hon + it lenh hon roi thu lai CHINH bo ma hoa nay (toi da 2 lan) thay vi bo sang bo ma hoa khac."""
            nonlocal per,jobs_cap,windows
            if not chunked or shrinks[0]>=2 or (opts or {}).get("chunk_clips") or not edit_parallel.decode_trouble(e) or (per<=2 and (jobs_cap or 2)<=1):return False
            shrinks[0]+=1
            per=max(2,per//2);jobs_cap=max(1,(jobs_cap or edit_parallel.chunk_jobs(enc))//2)
            windows=edit_parallel.clip_windows(p,per)
            notify("Lỗi giải mã hoặc thiếu RAM: giảm xuống %d clip mỗi lệnh, %d lệnh song song rồi thử lại %s…"%(per,jobs_cap,enc.upper()))
            encs.insert(encs.index(enc)+1,enc)
            return True
        def pause(sec):
            end=time.monotonic()+sec
            while time.monotonic()<end:
                if cancel and cancel.is_set(): raise InterruptedError("Đã dừng xuất.")
                time.sleep(min(.2,max(.0,end-time.monotonic())))
        for enc in encs:
            if cancel and cancel.is_set(): raise InterruptedError("Đã dừng xuất.")
            started=time.monotonic()
            out.unlink(missing_ok=True)
            try:free=shutil.disk_usage(folder).free
            except OSError:free=None
            n=edit_parallel.plan(p,opts,enc,free=free) if opts else 1
            if chunked:                                  # qua nhieu clip hinh cho mot lenh: xuat theo cum clip (khong co cach cu de quay ve)
                n=int((opts or {}).get("jobs") or 0) or (min(edit_parallel.chunk_jobs(enc),jobs_cap) if jobs_cap else edit_parallel.chunk_jobs(enc))
                if free is not None and free<need_bytes:raise ValueError("Ổ đĩa tạm không đủ chỗ để xuất theo cụm clip (cần khoảng %d MB trống)."%(need_bytes>>20))
            if n>1 and enc=="nvenc":n=edit_parallel.safe_jobs(ff,enc,n,notify)         # muon chay nhieu hon 3 lenh: thu that xem card cho may phien cung luc
            if two_pass:                                 # buoc 1: ghep clip -> tep trung gian (theo cum); buoc 2 la lenh don binh thuong ben duoi voi MOT clip
                try:
                    cache.clear();cur["p"]=p
                    base,bdur=edit_parallel.render_base(ff,p,folder,enc,opts,notify,cancel,n,windows)
                    cur["p"]=dict(p,clips=[{"path":str(base),"in":0.,"out":float(bdur),"max":float(bdur),"audio":True}],source_gain=1.0)
                    floor=45
                except edit_parallel.ParallelFailed as e:
                    errors.append(enc+" (ghép clip): "+str(e)[-900:]);edit_parallel.cleanup(folder)
                    if shrink(enc,e):continue
                    if enc!="cpu":drop(enc,str(e))
                    continue
            elif n>1 or chunked:                           # video dai + card do hoa: chia khoang xuat song song (loi bat ky -> thu lai cach cu)
                try:
                    edit_parallel.render(ff,p,folder,out,enc,opts,notify,cancel,premixed,n,windows=windows)
                    if cancel and cancel.is_set(): raise InterruptedError("Đã dừng xuất.")
                    result=enc,time.monotonic()-started
                    os.replace(out,dest)
                    break
                except InterruptedError:raise
                except edit_parallel.ParallelFailed as e:
                    errors.append(enc+(" (theo cụm clip): " if chunked else " (song song): ")+str(e)[-900:])
                    started=time.monotonic();out.unlink(missing_ok=True);edit_parallel.cleanup(folder)
                    if chunked:
                        if shrink(enc,e):continue
                        if enc!="cpu":drop(enc,str(e))
                        continue                         # thu bo ma hoa ke tiep (CPU)
            pr=premixed()
            cmd=build(ff,pr,folder,enc,out,opts)
            hev="HEVC" if opts and str(opts.get("codec","")).startswith("HEVC") else "H.264"
            notify({"nvenc":"Đang xuất bằng NVIDIA NVENC…","qsv":"Đang thử Intel Quick Sync…","amf":"Đang thử AMD AMF…"}.get(enc,f"Đang xuất bằng CPU ({hev})…"))
            tries=0;waits=edit_parallel.RETRY_DELAYS[:3]
            while True:
                out.unlink(missing_ok=True)
                with open(folder/"log.txt","w+b") as log:
                    proc=subprocess.Popen(cmd,cwd=folder,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=log,creationflags=NOWIN,text=True)
                    try:
                        for row in proc.stdout:
                            if cancel and cancel.is_set():
                                proc.kill()
                                raise InterruptedError("Đã dừng xuất.")
                            if row.startswith("out_time_us="):
                                try: notify(f"Xuất {min(99,floor+int(int(row[12:])/1e6/length(p)*(99-floor)))}% · {enc.upper()}")
                                except ValueError: pass
                        ret=proc.wait()
                    finally:
                        if proc.poll() is None: proc.kill();proc.wait()
                        proc.stdout.close()
                    if ret==0 and out.is_file() and out.stat().st_size>0:
                        if cancel and cancel.is_set(): raise InterruptedError("Đã dừng xuất.")
                        result=enc,time.monotonic()-started
                        os.replace(out,dest)
                        break
                    log.seek(0)
                    tail=log.read()[-1800:].decode("utf-8","replace")
                if tries<len(waits) and enc in edit_parallel.HW and edit_parallel.refused_text(tail):   # card dang ban tam thoi (vd. SmartCut dung GPU): cho roi thu lai CHINH bo ma hoa nay truoc khi bo
                    notify("%s đang bận (%s): chờ vài giây rồi thử lại, lần %d/%d…"%(enc.upper(),edit_parallel.short_reason(tail),tries+1,len(waits)))
                    pause(waits[tries]);tries+=1;continue
                errors.append(enc+": "+tail)
                if enc!="cpu":drop(enc,tail)
                break
            if result is not None:break
        if result is None: raise RuntimeError("Không xuất được video.\n"+"\n".join(errors))
    if opts:extras(ff,p,dest,opts,notify)
    return Done(result[0],result[1],fallbacks)

def save_frame(ff,p,t,dest):
    """Luu khung hinh tai giay `t` cua ban dung thanh anh PNG / JPG o do phan giai du an: dung dung chuoi loc cua ban xuat (chu, lop chong, hieu ung, che mo)."""
    dest=Path(dest).resolve();ext=dest.suffix.lower()
    if ext not in (".png",".jpg",".jpeg"): raise ValueError("Tệp ảnh cần có đuôi .png hoặc .jpg.")
    for x in [*p.get("clips",[]),*(l for l in p.get("layers",[]) if l["kind"] in ("image","video") and not l.get("shape"))]:
        if x.get("gap"):continue
        path=Path(x["path"]).resolve()
        if path==dest: raise ValueError("Không thể ghi đè lên tệp nguồn.")
        if not path.is_file(): raise ValueError("Thiếu tệp: "+path.name)
    base=base_length(p);fps=int(p.get("fps",30))
    if base<=0: raise ValueError("Thêm ít nhất một clip hình.")
    t0=max(0,min(int(t*fps+1e-6),int(base*fps+1e-6)-1))/fps          # dung khung dang xem; vach phat o doan duoi (chi con tieng) -> khung cuoi
    if os.name=="nt": ff=os.path.abspath(ff) if os.path.isfile(ff) else ff
    with tempfile.TemporaryDirectory(prefix="autostudio_khung_") as folder:
        out=Path(folder)/("frame"+ext)
        cmd=build(ff,dict(p,audio=[],dec_threads=1),Path(folder),"cpu",out,None,part="video",window=(t0,min(base,t0+.2)))
        cmd=cmd[:cmd.index("-an")]+["-an","-frames:v","1",*(["-q:v","2"] if ext!=".png" else []),"-update","1",str(out)]
        r=subprocess.run([str(x) for x in cmd],cwd=folder,stdin=subprocess.DEVNULL,capture_output=True,creationflags=NOWIN,timeout=300)
        if r.returncode or not out.is_file():
            raise ValueError((r.stderr.decode("utf-8","replace").strip().splitlines() or ["Không lưu được khung hình."])[-1][:200])
        shutil.move(os.fspath(out),os.fspath(dest))
    return dest

def mix_audio(ff,p,dest,start=0.,span=600.,cancel=None):
    """Tron rieng phan tieng cua ban dung (tieng clip + giong + video chong) tu giay `start`, dai toi da `span` giay,
    ra WAV de nghe thu trong khung xem. Chi mo cac nguon cat vao khoang can nghe, MOI NGUON DAT THEO GOC `start` (khong dem im lang tu giay 0):
    video dai nhieu gio va hang nghin cau giong van tron nhanh du dat vach o cuoi video."""
    total=length(p)
    if total<=0:raise ValueError("Chưa có gì để nghe.")
    start=clamp(start,0,max(0,total-.05));span=max(.2,min(span,total-start));end=start+span
    cmd=[ff,"-hide_banner","-nostdin","-y","-loglevel","error"]
    f=[];idx=0;pos=0.;real=False;tags=[]
    g=clamp(p.get("source_gain",.25),0,VOICE_GAIN_MAX)
    for i,c in enumerate(p["clips"]):
        d=amount(c);c0,c1=pos,pos+d;pos=c1
        cg=clip_gain(c,g)
        if c.get("audio") and (cg>0 or KF.keyed(c,"gain")) and Path(c["path"]).suffix.lower() not in PICTURE and c1>start and c0<end:
            a0,a1=max(c0,start),min(c1,end)                      # doan cua clip nam trong cua so nghe
            sp=clip_speed(c)
            cmd+=["-ss",f"{float(c.get('in',0))+(a0-c0)*sp:.6f}","-t",f"{(a1-a0)*sp:.6f}","-i",c["path"]]
            f.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS{tempo_chain(sp)}{denoise_chain(c)},{KF.volume(c,a0-c0,cg,VOICE_GAIN_MAX)},atrim=duration={a1-a0:.6f},adelay={round((a0-start)*1000)}:all=1[b{i}]")
            tags.append(f"[b{i}]");idx+=1;real=True
    for j,a in enumerate(p["audio"]):
        st=clamp(a.get("start",0),0,total);te=clamp(a["end"],st,total)-st
        if te<=0 or st+te<=start or st>=end or (clamp(a.get("gain",1),0,VOICE_GAIN_MAX)<=0 and not KF.keyed(a,"gain")):continue
        a0,a1=max(st,start),min(st+te,end)
        cmd.extend(("-i",a["path"]))
        f.append(f"[{idx}:a]{voice_filters(a)},atrim=start={a0-st:.6f}:duration={max(.01,a1-a0):.6f},asetpts=PTS-STARTPTS{edit_adjust.ffmpeg_fade_audio(a,te,a0-st)},{KF.volume(a,a0-st,clamp(a.get('gain',1),0,VOICE_GAIN_MAX),VOICE_GAIN_MAX)},adelay={round((a0-start)*1000)}:all=1[voice{j}]")
        tags.append(f"[voice{j}]");idx+=1;real=True
    for j,o in enumerate(p["layers"]):
        vg=clamp(o.get("gain",0),0,2)
        if o["kind"]!="video" or not o.get("audio") or (vg<=.001 and not KF.keyed(o,"gain")):continue
        st=clamp(o.get("start",0),0,total);en=clamp(o.get("end",total),st,total)
        if en<=st or en<=start or st>=end:continue
        a0,a1=max(st,start),min(en,end)
        cmd.extend(("-ss",f"{max(0.,float(o.get('in',0))+a0-st):.3f}","-t",f"{a1-a0:.3f}","-i",o["path"]))
        f.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,{KF.volume(o,a0-st,vg,2.)},adelay={round((a0-start)*1000)}:all=1[vox{j}]");idx+=1
        tags.append(f"[vox{j}]");real=True
    if not real:raise ValueError("Bản dựng chưa có tiếng nào để nghe.")
    f.append("".join(tags)+f"amix=inputs={len(tags)}:duration=longest:normalize=0,alimiter=limit=0.95:level=0:latency=1,apad,atrim=duration={span:.6f},asetpts=PTS-STARTPTS[outa]")
    folder=Path(dest).parent
    script=folder/(Path(dest).stem+".graph.txt");script.write_text(";\n".join(f),encoding="ascii")
    try:
        cmd+=[filter_file_option(ff),os.fspath(script),"-map","[outa]","-ac","2","-ar","44100","-c:a","pcm_s16le",os.fspath(dest)]
        proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=NOWIN)
        while True:
            try:
                _,err=proc.communicate(timeout=.3);break
            except subprocess.TimeoutExpired:
                if cancel and cancel.is_set():
                    proc.kill();proc.wait();raise InterruptedError("Đã dừng.")
        if proc.returncode!=0 or not Path(dest).is_file():
            raise RuntimeError("Không trộn được tiếng xem thử: "+(err or b"").decode("utf-8","replace")[-600:])
    finally:
        script.unlink(missing_ok=True)
    return end


def render_audio(ff,p,dest,notify=lambda s:None,cancel=None,opts=None):
    """Xuat RIENG am thanh cua ban dung (chi co tieng cung duoc) ra mp3 / aac / wav. Tron tung doan (du an nhieu cau giong van khong qua dai dong lenh)
    roi noi lien vao mot bo ma hoa duy nhat. Tra ve (dinh dang, so giay chay)."""
    import time, wave
    dest=Path(dest).resolve();ext=dest.suffix.lower().lstrip(".")
    if ext not in AUDIO_FORMATS:raise ValueError("Tệp âm thanh cần có đuôi .mp3, .aac hoặc .wav.")
    total=length(p)
    if total<=0 or not expected_audible(p):raise ValueError("Bản dựng chưa có tiếng nào để xuất.")
    items=[x for x in [*p.get("clips",[]),*p.get("audio",[]),*(l for l in p.get("layers",[]) if l.get("kind")=="video")] if x.get("path") and not x.get("gap")]
    for x in items:
        src=Path(x["path"]).resolve()
        if src==dest:raise ValueError("Không thể ghi đè lên tệp nguồn.")
        if not src.is_file():raise ValueError("Thiếu tệp: "+src.name)
    if os.name=="nt":ff=os.path.abspath(ff) if os.path.isfile(ff) else ff
    m=re.search(r"\d+",str((opts or {}).get("audio","")));rate=(m.group() if m else "192")+"k"
    codec={"mp3":["-c:a","libmp3lame","-b:a",rate,"-f","mp3"],"aac":["-c:a","aac","-b:a",rate,"-f","adts"],"wav":["-c:a","pcm_s16le","-f","wav"]}[ext]
    span=600. if len(items)<=120 else 90.
    t0=time.time()
    with tempfile.TemporaryDirectory(prefix=".autoedit-",dir=dest.parent) as dirname:
        folder=Path(dirname);out=folder/("audio."+ext);part=folder/"part.wav"
        with open(folder/"enc.log","w+b") as log:
            proc=subprocess.Popen([ff,"-hide_banner","-y","-loglevel","error","-f","s16le","-ar","44100","-ac","2","-i","pipe:0",*codec,os.fspath(out)],
                                  stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=log,creationflags=NOWIN)
            try:
                pos=0.
                while total-pos>1e-3:
                    if cancel and cancel.is_set():raise InterruptedError("Đã dừng.")
                    end=total if total-pos<=span*1.5 else pos+span
                    size=(round(end*44100)-round(pos*44100))*4
                    try:
                        mix_audio(ff,p,part,pos,end-pos,cancel)
                        with wave.open(str(part)) as w:data=w.readframes(size//4)
                    except ValueError as e:
                        if "chưa có tiếng nào" not in str(e):raise
                        data=b""                                     # ca doan nay im lang: van giu dung do dai
                    proc.stdin.write(data[:size].ljust(size,b"\0"))
                    pos=end
                    notify("Xuất âm thanh %d%%"%int(pos/total*100))
                proc.stdin.close()
                while proc.poll() is None:
                    if cancel and cancel.is_set():raise InterruptedError("Đã dừng.")
                    time.sleep(.1)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
            if proc.returncode!=0 or not out.is_file() or out.stat().st_size<=0:
                log.seek(0);raise RuntimeError("Không xuất được âm thanh: "+log.read().decode("utf-8","replace")[-600:])
        os.replace(out,dest)
    if (opts or {}).get("srt"):
        text=srt_text(p.get("layers",[]))
        if text:dest.with_suffix(".srt").write_text(text,encoding="utf-8-sig")
    return ext,time.time()-t0


def expected_audible(p,opts=None):
    """Ban dung nay co tieng nao duoc ky vong khi xuat khong (clip co tieng va am luong goc > 0, giong, video chong co tieng)."""
    if opts and opts.get("audio")=="Không âm thanh":return False
    base=clamp(p.get("source_gain",.25),0,VOICE_GAIN_MAX)
    if any(c.get("audio") and (clip_gain(c,base)>0 or KF.keyed(c,"gain")) and Path(c["path"]).suffix.lower() not in PICTURE for c in p.get("clips",[])):return True
    if any((clamp(a.get("gain",1),0,VOICE_GAIN_MAX)>0 or KF.keyed(a,"gain")) and a.get("end",0)>a.get("start",0) for a in p.get("audio",[])):return True
    return any(l.get("kind")=="video" and l.get("audio") and (clamp(l.get("gain",0),0,2)>0 or KF.keyed(l,"gain")) for l in p.get("layers",[]))


def check_output(ff,p,dest,opts=None):
    """Kiem tra tep vua xuat: doc duoc, dung thoi luong, co hinh, co tieng (neu ban dung co tieng) va tieng khong im lang.
    Tra ve danh sach van de (rong = on) de bao nguoi dung thay vi de ho mo ra moi biet video hong / mat tieng."""
    dest=Path(dest);problems=[]
    if not dest.is_file() or dest.stat().st_size<=0:return ["Tệp xuất không tồn tại hoặc rỗng."]
    try:info=probe(ff,dest)
    except Exception as e:return ["Không đọc được video vừa xuất: "+str(e).splitlines()[0]]
    exp=length(p)
    if opts and opts.get("gif") and not Path(os.fspath(dest.with_suffix(""))+".gif").is_file():problems.append("Chưa tạo được ảnh GIF đi kèm (video vẫn xuất xong).")
    if not info["size"]:problems.append("Video xuất ra không có luồng hình.")
    if info["dur"] and abs(info["dur"]-exp)>max(.6,exp*.02):problems.append(f"Thời lượng xuất {info['dur']:.1f}s khác dự kiến {exp:.1f}s.")
    if expected_audible(p,opts):
        if not info["audio"]:problems.append("Video xuất ra không có luồng âm thanh dù bản dựng có tiếng.")
        else:
            try:
                q=shell(ff,["-hide_banner","-nostdin","-i",os.fspath(dest),"-t","600","-vn","-af","volumedetect","-f","null","-"],timeout=300)
                m=re.search(r"max_volume:\s*(-?[\d.]+|-inf) dB",q.stderr.decode("utf-8","replace"))
                if m and (m.group(1)=="-inf" or float(m.group(1))<=-70):
                    problems.append("Âm thanh xuất ra im lặng (kiểm tra âm lượng gốc, giọng và bộ lọc).")
            except Exception:pass
    return problems


def extras(ff,p,dest,opts,notify=lambda s:None):
    """Tep di kem: anh bia JPG, phu de SRT, am thanh MP3, anh dong GIF (lam sau khi video xong)."""
    stem=dest.with_suffix("")
    if opts.get("cover"):
        notify("Đang lưu ảnh bìa…")
        t=clamp(opts.get("cover_t",0),0,max(0,length(p)-.05))
        shell(ff,["-hide_banner","-nostdin","-y","-loglevel","error","-ss",f"{t:.3f}","-i",os.fspath(dest),"-frames:v","1","-q:v","2",os.fspath(stem)+"_bia.jpg"],timeout=120)
    if opts.get("srt"):
        text=srt_text(p.get("layers",[]))
        if text:Path(os.fspath(stem)+".srt").write_text(text,encoding="utf-8-sig")
    if opts.get("mp3") and opts.get("audio")!="Không âm thanh":
        notify("Đang tách âm thanh MP3…")
        shell(ff,["-hide_banner","-nostdin","-y","-loglevel","error","-i",os.fspath(dest),"-vn","-c:a","libmp3lame","-b:a","192k",os.fspath(stem)+".mp3"])      # video dai bao nhieu cung tach du: khong dat han gio
    if opts.get("gif"):
        notify("Đang tạo ảnh GIF…")
        save_gif(ff,dest,os.fspath(stem)+".gif")

GIF_SECONDS, GIF_WIDTH, GIF_FPS = 60, 480, 12      # GIF rat nang: chi lay toi da 60 giay dau, canh dai 480

def save_gif(ff,source,dest):
    """Anh GIF tu video da xuat: tinh bang mau rieng cho ca doan (mau dep hon bang mau mac dinh), lap vo han."""
    vf=(f"fps={GIF_FPS},scale='if(gt(iw,ih),min({GIF_WIDTH},iw),-2)':'if(gt(iw,ih),-2,min({GIF_WIDTH},ih))':flags=lanczos,"
        "split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle")
    run=shell(ff,["-hide_banner","-nostdin","-y","-loglevel","error","-t",str(GIF_SECONDS),"-i",os.fspath(source),"-an","-filter_complex",vf,"-loop","0",os.fspath(dest)])
    if run.returncode!=0:Path(dest).unlink(missing_ok=True)      # loi thi khong de lai tep dở; check_output se bao thieu GIF
    return run.returncode==0



