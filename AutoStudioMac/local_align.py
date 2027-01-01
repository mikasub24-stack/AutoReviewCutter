"""Align translated narration against a local video; never touch a CapCut project."""
import math
import os
import re
from pathlib import Path

import align
import audio
import edit_render
import gop
from engine import TtsError

US = align.US


def probe(path):
    if not os.path.isfile(path):
        raise TtsError("Không tìm thấy video gốc.")
    ff = audio.ffmpeg()
    info = edit_render.probe(ff, path)
    if not info["size"] or not 0.1 < info["dur"] < 86400:
        raise TtsError("Không đọc được hình hoặc thời lượng video gốc.")
    w,h=info["size"]
    msg = edit_render.shell(ff,["-hide_banner","-i",path],timeout=20).stderr.decode("utf8","replace")
    stream=re.search(r"Stream .*Video: [^\r\n]+",msg)
    m=re.search(r"(\d+(?:\.\d+)?) fps",stream.group()) if stream else None
    fps=float(m.group(1)) if m else 30.
    rotation=re.search(r"rotation of (-?\d+(?:\.\d+)?) degrees",msg)
    if rotation and abs(round(float(rotation.group(1))/90)) % 2:
        w,h=h,w
    info["fps"]=fps
    info["size"]=(w,h)
    return info


def check_cues(cues, duration):
    starts = [c["start"] for c in cues if c["start"] >= duration - .03]
    if starts:
        raise TtsError("SRT có %d câu bắt đầu ngoài thời lượng video %.2f giây. Chọn đúng video/SRT rồi thử lại." % (len(starts), duration))


PAUSE = .2         # nghi giua hai cau lien nhau: file giong da cat sat hai dau (~0,01 s), cach 0,05 s thi duoi cau truoc dinh vao dau cau sau


def plan(placements, duration, min_speed=.1, late=0.):
    """Reuse the existing slowdown planner, with a sentinel for the last line."""
    c = sorted(placements, key=lambda p: (p["start"], p["n"]))
    check_cues(c, duration)
    seq = [dict(vs=p["start"], ve=min(p["end"], duration), dur=p["dur"],
                cue_start=p["start"], cue_end=min(p["end"], duration), snapped=False) for p in c]
    seq.append(dict(vs=duration, ve=duration+.2, dur=0., cue_start=duration, cue_end=duration+.2, snapped=False))
    align._settle(seq)
    blocks, _ = align.plan_blocks(seq, min_speed, late, PAUSE)
    edges = [(round(b["A"]*US), round(min(duration,b["B"])*US),
              round((min(duration,b["B"])-b["A"])*b["f"]*US))
             for b in blocks if min(duration,b["B"])-b["A"] >= .04]
    tmap = align.TimeMap(*(list(v) for v in zip(*edges))) if edges else align.TimeMap([],[],[])
    clip_end = round(duration*US)
    cur = 0
    items = []
    for a,b,n in edges:
        if a>cur:
            items.append((cur,a,1.))
        items.append((a,b,(b-a)/n))
        cur=b
    if cur<clip_end:
        items.append((cur,clip_end,1.))
    pos, end, pushed = {}, 0., 0
    for p in c:
        mapped = tmap(round(p["start"]*US))/US
        start = max(mapped,end + PAUSE if pos else 0.)
        pushed += start-mapped > late+.05
        end = start+p["dur"]
        pos[p["n"]] = start
    cues = [dict(n=p["n"], start=pos[p["n"]],
                 end=min(max(pos[p["n"]]+p["dur"],tmap(round(min(p["end"],duration)*US))/US),
                         pos[c[k+1]["n"]] if k+1<len(c) else max(end,tmap(clip_end)/US)),
                 text=p["text"]) for k,p in enumerate(c)]
    return dict(positions=pos,cues=cues,items=items,stretched=len(edges),
                duration=tmap(clip_end)/US,voice_end=end,pushed=pushed)


def finish(source, info, plan, folder, progress, cancel, offset=0., name="Video-da-can.mp4", speed=1.):
    """Produce a local aligned picture asset only when any video timing changed.
    offset: seconds into `source` where the plan's time 0 starts (a trimmed clip in Edit).
    speed: toc do video goc (x). Ke hoach `plan` tinh tren timeline DA doi toc do (thoi gian SRT / speed), nen moi manh doc nguon nhieu hon `speed` lan va chay voi toc do thuc = he so keo * speed."""
    w,h=info["size"]
    speed=float(speed or 1.)
    if not plan["stretched"]:
        return source, info
    fps=info["fps"]
    w,h=w-w%2,h-h%2
    target=os.path.join(folder,name)
    off=round(offset*US)
    cap=round(float(info["dur"])*US)
    items=[]
    for (a,b,f),start in _at(plan["items"]):
        ss=round(a*speed)+off
        sd=round((b-a)*speed)
        if abs(speed-1.)>.0005:
            sd=max(1,min(sd,cap+off-ss))                    # lam tron co the vuot cuoi tep nguon vai micro giay
        items.append(dict(path=source,ss=ss,sd=sd,ts=round(start*US),te=round((start+(b-a)/US/f)*US),eff=f*speed,tone=False,vol=1.))
    progress(90,"Đang căn hình theo lời…")
    done=gop.render_video(items,target,w,h,fps,{source:info["audio"]},
                          progress=lambda p: progress(90+.085*p,"Đang căn hình theo lời… %d%%" % p),cancel=cancel)
    return target,{"size":(w,h),"dur":done["dur_us"]/US,"audio":done["audio"],"fps":fps}


def _at(items):
    t=0.
    for a,b,speed in items:
        yield (a,b,speed),t
        t+=(b-a)/US/speed


def handoff_video(clips, source, speed=1., probe_video=None):
    """Apply the chosen absolute speed to a single full source, with no slicing/encoding."""
    rate=edit_render.clamp(speed,edit_render.SPEED_MIN,edit_render.SPEED_MAX)
    normal=abs(rate-1.)<.0005
    if not clips:
        if not source:return None,"absent"
        info=(probe_video or probe)(source)
        clip=dict(path=os.path.abspath(source), **{"in":0., "out":info["dur"]},
                  max=info["dur"], audio=info["audio"])
        if not normal:clip["speed"]=rate
        return [clip],"added"
    # 1× is also the UI default, so it must not reset an existing arrangement.
    if normal:return None,"unchanged"
    if len(clips)!=1:return None,"protected"
    clip=clips[0]
    if (source and os.path.normcase(os.path.realpath(source))!=os.path.normcase(os.path.realpath(clip["path"]))) or \
       Path(clip["path"]).suffix.lower() in edit_render.PICTURE:
        return None,"protected"
    if abs(edit_render.clip_speed(clip)-rate)<.0005:return None,"already"
    if "max" not in clip or abs(float(clip.get("in",0.)))>.025 or abs(float(clip["out"])-float(clip["max"]))>.025:
        return None,"protected"
    return [{**clip,"speed":rate}],"applied"


def handoff_voice(project, pieces, cues, source_gain, gain, style=None, voice_name=None, voice_rate=None):
    """Patch audio at SRT anchors without touching the video tracks or their timing."""
    from pathlib import Path
    if not pieces or any(not q.get("file") or not Path(q["file"]).is_file() for q in pieces):
        raise ValueError("Không tìm được các file giọng vừa tạo.")
    voice_gain = edit_render.clamp(gain, 0, edit_render.VOICE_GAIN_MAX)
    audio = [a for a in project.get("audio", []) if not a.get("tts_handoff")]
    for q in pieces:
        end = q["pos"] + q["dur"]
        audio.append(dict(kind="audio", role="voice", cue=q["n"], tts_handoff=True,
                          path=os.path.abspath(q["file"]), start=q["pos"], end=end, raw=q["dur"],
                          speed=1., pitch=False, gain=voice_gain,
                          label=" ".join(str(q.get("text", "")).split())[:300],
                          **({"tts_rate":edit_render.baked_voice_rate({"tts_rate":voice_rate})} if voice_rate is not None else {}),
                          **({"voice":str(voice_name)[:60]} if voice_name else {})))
    layers = project.get("layers", [])
    # Keep existing captions, including any individually tuned or repositioned ones.
    if cues and not any(edit_render.is_sub_line(l) or l.get("cue") is not None for l in layers):
        look=dict(x=.5,y=.86,font="Be Vietnam Pro",font_file="@Be Vietnam Pro",look=edit_render.LOOKS[0],size=.048)
        look.update({k:v for k,v in (style or {}).items() if k in look})
        layers = [*layers, *(dict(kind="text", sub=True, text=c["text"], start=c["start"],
                                end=c["end"], cue=c["n"], **look) for c in cues)]
    return dict(audio=audio, layers=layers,
                source_gain=edit_render.clamp(source_gain, 0, edit_render.VOICE_GAIN_MAX))


def write_draft(folder, video, info, voice, voice_end, cues, source_gain, gain, pieces=None, style=None, voice_name=None, speed=1., stretch=None, voice_rate=None):
    """pieces: [dict(file, pos, dur, n)] -> moi cau 1 lop giong rieng (Edit co the tu can lai); khong co thi 1 file giong dai.
    stretch: plan["items"] cua plan() -> KHONG dung lai hinh (khong ma hoa Video-da-can.mp4): hang Video gom nhieu clip cung tep nguon, moi clip co diem vao / ra va toc do rieng
             (nhu «Tu can audio» trong Edit); hinh chi duoc ma hoa mot lan luc bam Xuat MP4. `speed` luc nay LA toc do video goc (cac clip nhan them he so keo cham).
    style: dict(font, font_file, look, size, x, y) cho lop chu (edit_style.from_sub_style); khong co thi dung kieu mac dinh."""
    import json
    w,h=info["size"]
    size="1080 × 1920" if h>w else ("1080 × 1080" if w==h else "1920 × 1080")
    fps=min((24,25,30,60),key=lambda x:abs(x-info.get("fps",30.)))
    look=dict(x=.5,y=.86,font="Be Vietnam Pro",font_file="@Be Vietnam Pro",look=edit_render.LOOKS[0],size=.048)
    look.update({k:v for k,v in (style or {}).items() if k in look})
    base=dict(path=os.path.abspath(video),**{"in":0.,"out":info["dur"]},max=info["dur"],audio=info["audio"],
              **({"speed":edit_render.clamp(speed,edit_render.SPEED_MIN,edit_render.SPEED_MAX)} if abs(float(speed or 1.)-1.)>.0005 else {}))
    if stretch:
        import edit_align
        clips=edit_align.stretch_clips(base,stretch)
    else:
        clips=[base]
    doc=dict(version=1,size=size,fps=fps,source_gain=edit_render.clamp(source_gain,0,edit_render.VOICE_GAIN_MAX),
             clips=clips,
             audio=([dict(kind="audio",path=os.path.abspath(q["file"]),start=q["pos"],end=q["pos"]+q["dur"],raw=q["dur"],
                          gain=edit_render.clamp(gain,0,edit_render.VOICE_GAIN_MAX),speed=1.,pitch=False,cue=q["n"],
                          **({"tts_rate":edit_render.baked_voice_rate({"tts_rate":voice_rate})} if voice_rate is not None else {}),
                          **({"label":" ".join(str(q["text"]).split())[:300]} if q.get("text") else {}),
                          **({"voice":str(voice_name)[:60]} if voice_name else {})) for q in pieces]
                    if pieces else
                    [dict(kind="audio",path=os.path.abspath(voice),start=0.,end=voice_end,raw=voice_end,
                          gain=edit_render.clamp(gain,0,edit_render.VOICE_GAIN_MAX),speed=1.,pitch=False)]),
             layers=[dict(kind="text",text=c["text"],start=c["start"],end=c["end"],**look,
                          **({"cue":c["n"]} if c.get("n") is not None else {})) for c in cues])
    f=Path(folder)/"Ban-dung-da-can.autoedit.json"
    import workdir
    workdir.mark(folder)                                  # danh dau thu muc do app tao -> Edit moi cho xoa sau khi xuat
    tmp=f.with_suffix(".part")
    tmp.write_text(json.dumps(doc,ensure_ascii=False,indent=1),encoding="utf8")
    os.replace(tmp,f)
    return str(f)
