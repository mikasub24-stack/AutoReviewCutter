"""Suggest time-limited masks for changing, near-centred hard subtitles."""
import difflib
import math
import subprocess
import tempfile

from edit_render import NOWIN, clamp

def _matching(current, other):
    return current == other or difflib.SequenceMatcher(None, current, other, autojunk=False).ratio() >= .79

def candidates(rows, width, height, crop_y):
    out=[]
    for item in rows:
        try:
            tx="".join(c for c in str(item["text"]).casefold() if c.isalnum())
            l,t,r,b=(float(v) for v in item["box"])
            l,t,r,b=l/width,(t+crop_y)/height,r/width,(b+crop_y)/height
            if len(tx)<2 or float(item["score"])<.46 or not (.02<=l<r<=.98 and .59<=t<b<=.965 and b-t<=.13):
                continue
            center=(l+r)/2
            if not .26<=center<=.74 or r-l<.052: continue
            out.append((l,t,r,b,tx))
        except (TypeError, ValueError, KeyError): continue
    return out

def propose(samples, duration, step, offset=0.):
    samples=list(samples)
    # Group similar readings by position, to reject stationary watermarks or labels.
    variants=[]; slots={}
    for i,(stamp,items) in enumerate(samples):
        for l,t,r,b,tx in items:
            band=round(((t+b)/2)/.048)
            possible=[]
            for k in (band-1,band,band+1):
                possible.extend(slots.get(k,[]))
            group=next((g for g in possible if abs(g[0]-((t+b)/2))<.035 and _matching(tx,g[1])),None)
            if group is None:
                group=[(t+b)/2,tx,{}]
                slots.setdefault(band,[]).append(group);variants.append(group)
            group[2][i]=(stamp,l,t,r,b)
    typical=[]
    for y,tx,seen in variants:
        if len(seen)<2:continue
        # A static line over most of a longer clip is too similar to a title/watermark.
        if duration>=4 and len(seen)>=max(3,math.ceil(len(samples)*.66)):continue
        # Split observations separated by blanks. A singleton doesn't establish a subtitle.
        runs=[];run=[]
        for i,(stamp,l,t,r,b) in sorted(seen.items()):
            if run and i>run[-1][0]+1:
                if len(run)>=2:runs.append(run)
                run=[]
            run.append((i,stamp,l,t,r,b))
        if len(run)>=2:runs.append(run)
        if runs:typical.append((y,tx,runs))
    if not typical:return []
    # Select the lower band with temporal support from changing text. Keep two-line captions.
    def rank(o):
        y=o[0];near=[q for q in typical if abs(q[0]-y)<=.11]
        frames={v[0] for q in near for run in q[2] for v in run}
        return (len(frames),len(near),y)
    anchor=max(typical,key=rank)[0]
    chosen=[run for y,tx,runs in typical if abs(y-anchor)<=.11 for run in runs]
    if duration>9 and len({tx for y,tx,runs in typical if abs(y-anchor)<=.11})<2:return []
    hits=sorted((max(0,run[0][1]-.35*step),min(duration,run[-1][1]+.55*step),run) for run in chosen)
    if not hits:return []
    groups=[]
    for a,b,frames in hits:
        if groups and a<=groups[-1][1]+.20*step:
            prev=groups[-1];prev[1]=max(b,prev[1]);prev[2]+=frames
        else:groups.append([a,b,list(frames)])
    if len(groups)>180:raise ValueError("Có quá nhiều đoạn chữ. Hãy chia clip thành đoạn ngắn hơn rồi dò lại.")
    # Quantize outward for stable geometry and reuse identical blur filters on export.
    result=[]
    for a,b,f in groups:
        l=max(.005,math.floor((min(v[2] for v in f)-.018)*48)/48)
        r=min(.995,math.ceil((max(v[4] for v in f)+.018)*48)/48)
        t=max(.52,math.floor((min(v[3] for v in f)-.013)*72)/72)
        z=min(.99,math.ceil((max(v[5] for v in f)+.013)*72)/72)
        result.append(dict(kind="blur",ocr=True,start=a+offset,end=b+offset,x=(l+r)/2,y=(t+z)/2,w=r-l,h=z-t,strength=18))
    return result

def scan(ff,path,begin,duration,aspect,offset=0.,notify=lambda s:None,cancel=None,backend=None):
    if duration<=.1:raise ValueError("Clip quá ngắn để dò phụ đề.")
    import numpy as np
    if backend is None:
        from subvoice.hardsub import get_backend
        backend=get_backend()
    step=max(.48,duration/1500.)
    w=max(160,min(720,int(720*aspect)))//2*2
    h=max(160,min(720,int(w/aspect)))//2*2
    crop_y=int(h*.55)//2*2; n=w*(h-crop_y)*3
    vf=f"fps={1/step:.8f}:round=near,scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,crop={w}:{h-crop_y}:0:{crop_y}"
    cmd=[ff,"-nostdin","-v","error","-ss",f"{begin:.6f}","-t",f"{duration:.6f}","-i",path,"-map","0:v:0","-an","-sn","-dn","-filter_threads","2","-vf",vf,"-pix_fmt","bgr24","-c:v","rawvideo","-threads","1","-f","rawvideo","-"]
    frames=[]
    with tempfile.TemporaryFile() as err:
        proc=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=err,creationflags=NOWIN)
        try:
            while True:
                if cancel and cancel.is_set(): raise InterruptedError("Đã dừng dò.")
                raw=proc.stdout.read(n)
                if not raw:break
                if len(raw)!=n:raise RuntimeError("Khung hình bị thiếu khi dò phụ đề.")
                i=len(frames)
                frame=np.frombuffer(raw,np.uint8).reshape((h-crop_y,w,3)).copy()
                rows=backend.ocr(frame)
                frames.append((min(duration,(i+.5)*step),candidates(rows,w,h,crop_y)))
                if i%6==0:notify(f"Đang dò chữ bằng OCR · {min(99,round(i*step/duration*100))}%")
            if proc.wait():
                err.seek(0)
                raise RuntimeError("Không đọc được clip để dò sub. "+err.read()[-900:].decode("utf8","replace"))
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
            proc.stdout.close()
    return propose(frames,duration,step,offset)
