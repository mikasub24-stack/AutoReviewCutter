"""Render the AutoStudio Edit timeline without opening or changing CapCut."""
import math, os, re, shutil, subprocess, tempfile, time
from functools import lru_cache
from pathlib import Path

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
VIDEO = {".mp4",".mov",".mkv",".m4v",".avi",".webm",".mts"}
PICTURE = {".png",".jpg",".jpeg",".webp",".bmp"}
SIZES = {"1920 × 1080": (1920,1080), "1080 × 1920": (1080,1920), "1080 × 1080": (1080,1080), "1280 × 720": (1280,720)}
LOOKS = ("Viền đen", "Bóng đổ", "Nền tối", "Vàng nổi", "Chữ thường",
         "Đỏ · viền trắng", "Cam · viền trắng", "Xanh · viền trắng", "Lục · viền đen",
         "Trắng · nền tím", "Đen · nền vàng", "Trắng · nền đỏ")
BUNDLED_FONTS = {"Bangers":"Bangers-Regular.ttf","Be Vietnam Pro":"bevietnampro.ttf","Anton":"anton.ttf",
                 "Montserrat":"montserrat.ttf","Lato":"lato.ttf","Open Sans":"opensans.ttf","Barlow":"barlow.ttf",
                 "Lora":"lora.ttf","Lexend":"lexend.ttf","Nunito":"nunito.ttf","Oswald":"oswald.ttf"}
PALETTES = (
    ("#ffffff","#05070a",None,False),("#ffffff",None,None,True),
    ("#ffffff",None,"#222633",False),("#ffd752","#05070a",None,False),
    ("#ffffff",None,None,False),("#ff393a","#ffffff",None,False),
    ("#ff881e","#ffffff",None,False),("#24aaff","#ffffff",None,False),
    ("#26e67a","#07110b",None,False),("#ffffff",None,"#743ee0",False),
    ("#151515",None,"#ffda34",False),("#ffffff",None,"#db2751",False),
)
def palette(name):
    return PALETTES[LOOKS.index(name)] if name in LOOKS else PALETTES[0]

def bundled_fonts():
    folder=Path(__file__).resolve().parent/"edit_assets"
    return {k:v for k,f in BUNDLED_FONTS.items() if (v:=folder/f).is_file()}

def resolve_font(token):
    if str(token).startswith("@"):return bundled_fonts().get(str(token)[1:],Path("missing-bundled-font.ttf"))
    return Path(token)

def ass_colour(rgb,alpha="00"):
    hx=(rgb or "#000000")[1:]
    return "&H"+alpha+hx[4:6]+hx[2:4]+hx[0:2]

def clamp(v,lo,hi):
    try: v=float(v)
    except (ValueError,TypeError): return lo
    return min(hi,max(lo,v)) if math.isfinite(v) else lo

def shell(ff,args,**kw):
    return subprocess.run([ff,*args], stdin=subprocess.DEVNULL, capture_output=True, creationflags=NOWIN, **kw)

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
    return {"dur":dur,"audio":bool(re.search(r"Stream .*Audio:",msg)),
            "size":tuple(map(int,dims.groups())) if dims else None}

def timestamp(sec):
    c=max(0,round(sec*100)); return f"{c//360000}:{c//6000%60:02}:{c//100%60:02}.{c%100:02}"

def safe_ass(text):
    # Disarm user override syntax without affecting Vietnamese and line breaks.
    return str(text).replace("\\","＼").replace("{","｛").replace("}","｝").replace("\r","").replace("\n",r"\N")

def make_ass(items,w,h):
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
        key=font,i
        if key not in styles: styles[key]=f"L{len(styles)}"
        size=round(clamp(o.get("size",.048),.01,.32)*h)
        x=round(clamp(o.get("x",.5),0,1)*w); y=round(clamp(o.get("y",.87),0,1)*h)
        st=clamp(o.get("start",0),0,86400); en=clamp(o.get("end",st),st+.01,86401)
        tags=r"{\an5\pos(%d,%d)\fs%d}"%(x,y,size)
        events.append(f"Dialogue: 0,{timestamp(st)},{timestamp(en)},{styles[key]},,0,0,0,,{tags}{safe_ass(o['text'])}")
    # generate headers after gathering style keys
    for (font,i),name in styles.items():
        fg,stroke,bg,has_shadow=PALETTES[i]
        fill=ass_colour(fg);back=ass_colour("#000000","55" if has_shadow else "00")
        border,outline,shadow=(3 if bg else 1,7 if bg else (3 if stroke else 0),5 if has_shadow else 0)
        outcolour=ass_colour(bg or stroke)
        head+=f"Style: {name},{font},48,{fill},&H00FFFFFF,{outcolour},{back},0,0,0,0,100,100,0,0,{border},{outline},{shadow},5,0,0,0,1\n"
    return head+"\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"+"\n".join(events)+"\n"

def amount(clip):
    return float(clip["out"])-float(clip.get("in",0))
def cut_clip(clips,index,t,mode,fps=30):
    """Return a new sequential video track; audio and overlays are separate."""
    if not 0<=index<len(clips):raise ValueError("Chọn một clip trên hàng Video.")
    before=sum(amount(c) for c in clips[:index])
    old=clips[index]
    delta=round((t-before)*fps)/fps
    a,b=old["in"],old["out"]
    cut=a+delta
    if min(cut-a,b-cut)<.04:raise ValueError("Đặt vạch phát vào bên trong clip, không sát mép.")
    left=dict(old,**{"out":cut});right=dict(old,**{"in":cut})
    if mode=="head":pieces=[right];selected=index;playhead=before
    elif mode=="tail":pieces=[left];selected=index;playhead=before+delta
    elif mode=="split":pieces=[left,right];selected=index+1;playhead=before+delta
    else:raise ValueError("Lệnh cắt không hợp lệ.")
    return clips[:index]+pieces+clips[index+1:],selected,playhead

def base_length(p):
    return sum(amount(c) for c in p.get("clips",[]))
def length(p):
    return max(base_length(p),*( [float(m["end"]) for m in p.get("audio",[])] or [0] ))

def rect(o,w,h):
    ww=max(2,int(clamp(o.get("w",.8),.02,1)*w)//2*2)
    hh=max(2,int(clamp(o.get("h",.12),.02,1)*h)//2*2)
    x=int(clamp(o.get("x",.5)*w-ww/2,0,w-ww))//2*2
    y=int(clamp(o.get("y",.88)*h-hh/2,0,h-hh))//2*2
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
        if o["kind"]=="blur" and o.get("ocr"):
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


def build(ff,p,tmp,encoder,output):
    w,h=SIZES[p["size"]]; fps=int(p.get("fps",30))
    if fps not in (24,25,30,60): raise ValueError("FPS không hợp lệ.")
    dur=length(p); base=base_length(p)
    if not 0<base<=dur<=86400: raise ValueError("Thêm ít nhất một clip hình có thời lượng hợp lệ.")
    if len(p["clips"])>100 or len(p["audio"])>32: raise ValueError("Tối đa 100 clip hình và 32 lớp tiếng trong bản này.")
    if any(amount(c)<.04 or c.get("in",0)<0 for c in p["clips"]): raise ValueError("Có đoạn cắt không hợp lệ.")
    cmd=[ff,"-hide_banner","-nostdin","-y","-loglevel","error","-filter_complex_threads","2"]
    f=[]; idx=0
    for i,c in enumerate(p["clips"]):
        if Path(c["path"]).suffix.lower() in PICTURE:
            cmd+=["-loop","1","-framerate",str(fps)]
        else:
            cmd+=["-ss",f"{c.get('in',0):.6f}"]
        cmd+=["-t",f"{amount(c):.6f}","-i",c["path"]]
        f.append(f"[{idx}:v]scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},format=yuv420p,setpts=PTS-STARTPTS[v{i}]")
        gain=clamp(p.get("source_gain",.25),0,2)
        if c.get("audio") and gain>0:
            f.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,volume={gain:.4f},apad,atrim=duration={amount(c):.6f}[b{i}]")
        else:
            f.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={amount(c):.6f}[b{i}]")
        idx+=1
    f.append("".join(f"[v{i}][b{i}]" for i in range(len(p["clips"])))+f"concat=n={len(p['clips'])}:v=1:a=1[vsum][bsum]")
    last="vsum"
    if dur-base>.02:
        f.append(f"[vsum]tpad=stop_mode=clone:stop_duration={dur-base:.6f}[extended]");last="extended"
    for j,(o,times) in enumerate(overlay_ops(p["layers"],w,h,dur)):
        kind=o["kind"]
        if kind not in ("blur","image"): continue
        x,y,ww,hh=rect(o,w,h)
        enable="enable='"+"+".join(f"between(t,{st:.6f},{en:.6f})" for st,en in times)+"'"
        if kind=="blur":
            rad=min(max(1,int(o.get("strength",16))),max(1,min(ww,hh)//4-1))
            f.extend((f"[{last}]split[keep{j}][patch{j}]",f"[patch{j}]crop={ww}:{hh}:{x}:{y},boxblur={rad}:2[patchout{j}]",
                      f"[keep{j}][patchout{j}]overlay={x}:{y}:{enable}[over{j}]"))
        else:
            cmd.extend(("-i",o["path"]))
            f.extend((f"[{idx}:v]scale={ww}:{hh}:force_original_aspect_ratio=decrease,format=rgba[asset{j}]",
                      f"[{last}][asset{j}]overlay=x={x}+({ww}-overlay_w)/2:y={y}+({hh}-overlay_h)/2:{enable}[over{j}]"))
            idx+=1
        last=f"over{j}"
    if any(o["kind"]=="text" for o in p["layers"]):
        (tmp/"text.ass").write_text(make_ass(p["layers"],w,h),encoding="utf-8")
        fontfiles=list(dict.fromkeys(o["font_file"] for o in p["layers"] if o.get("font_file")))
        if fontfiles:
            (tmp/"fonts").mkdir(exist_ok=True)
            for j,name in enumerate(fontfiles):
                src=resolve_font(name)
                if src.suffix.lower() not in (".ttf",".otf") or not src.is_file():raise ValueError("Không tìm thấy tệp font: "+src.name)
                shutil.copyfile(src,tmp/"fonts"/(str(j)+src.suffix.lower()))
        f.append(f"[{last}]ass=text.ass"+(":fontsdir=fonts" if fontfiles else "")+"[outv]");last="outv"
    tags=["[bsum]"]
    for j,a in enumerate(p["audio"]):
        cmd.extend(("-i",a["path"]))
        st=clamp(a.get("start",0),0,dur); te=clamp(a["end"],st,dur)-st
        delay=round(st*1000)
        rate=clamp(a.get("speed",1),.5,2)
        speed=f"asetrate={round(48000*rate)},aresample=48000" if a.get("pitch") else f"atempo={rate:.6f}"
        f.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,{speed},atrim=duration={max(.01,te):.6f},asetpts=PTS-STARTPTS,volume={clamp(a.get('gain',1),0,2):.4f},adelay={delay}:all=1[voice{j}]")
        tags.append(f"[voice{j}]");idx+=1
    f.append("".join(tags)+f"amix=inputs={len(tags)}:duration=longest:normalize=0,alimiter=limit=0.95:level=0:latency=1,apad[outa]")
    (tmp/"graph.txt").write_text(";\n".join(f),encoding="ascii")
    enc=["-c:v","h264_nvenc","-preset","p3","-rc","vbr","-cq","20","-b:v","0"] if encoder=="nvenc" else ["-c:v","libx264","-preset","veryfast","-crf","20"]
    return cmd+[filter_file_option(ff),"graph.txt","-map",f"[{last}]","-map","[outa]","-t",f"{dur:.6f}",
                *enc,"-threads","4","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-movflags","+faststart","-progress","pipe:1",str(output)]

def render(ff,p,dest,auto=True,notify=lambda s:None,cancel=None):
    dest=Path(dest).resolve()
    if dest.suffix.lower()!=".mp4": raise ValueError("Tệp xuất cần có đuôi .mp4.")
    all_inputs=[Path(x["path"]).resolve() for x in [*p.get("clips",[]),*p.get("audio",[]),*(l for l in p.get("layers",[]) if l["kind"]=="image")]]
    for path in all_inputs:
        if path==dest: raise ValueError("Không thể ghi đè lên tệp nguồn.")
        if not path.is_file(): raise ValueError("Thiếu tệp: "+path.name)
    if os.name=="nt": ff=os.path.abspath(ff) if os.path.isfile(ff) else ff
    result,errors=None,[]
    with tempfile.TemporaryDirectory(prefix=".autoedit-",dir=dest.parent) as dirname:
        folder=Path(dirname); out=folder/"video.mp4"
        for enc in (("nvenc","cpu") if auto else ("cpu",)):
            if cancel and cancel.is_set(): raise InterruptedError("Đã dừng xuất.")
            started=time.monotonic()
            out.unlink(missing_ok=True)
            cmd=build(ff,p,folder,enc,out)
            notify("Đang xuất bằng NVIDIA NVENC…" if enc=="nvenc" else "Đang xuất bằng CPU (H.264)…")
            with open(folder/"log.txt","w+b") as log:
                proc=subprocess.Popen(cmd,cwd=folder,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=log,creationflags=NOWIN,text=True)
                try:
                    for row in proc.stdout:
                        if cancel and cancel.is_set():
                            proc.kill()
                            raise InterruptedError("Đã dừng xuất.")
                        if row.startswith("out_time_us="):
                            try: notify(f"Xuất {min(99,int(int(row[12:])/1e6/length(p)*100))}% · {enc.upper()}")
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
                errors.append(enc+": "+log.read()[-1800:].decode("utf-8","replace"))
        if result is None: raise RuntimeError("Không xuất được video.\n"+"\n".join(errors))
    return result

