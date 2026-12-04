"""AutoStudio local editor: original media and CapCut projects stay untouched."""
import copy, io, json, os, queue, threading, time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk, font
from PIL import Image, ImageTk, ImageFilter, ImageOps

import edit_render as core
import tools

BG="#171c25"; PANEL="#222938"; WHITE="#eef3ff"; MUTED="#9eaec7"; MINT="#49dbc0"
KINDS={"blur":"Che mờ","image":"Ảnh / logo","text":"Chữ / SRT","audio":"Âm thanh"}

class Page(tk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent,bg=BG)
        self.app=app; self.p={"clips":[],"audio":[],"layers":[],"size":next(iter(core.SIZES)),"fps":30,"source_gain":.25}
        self.sel=None; self.t=0.; self.drag=None; self.undo=[]; self.dirty=False
        self.frame=None;self.photo=None;self.frame_key=None;self.q=queue.Queue();self.busy_frame=False
        self.play_start=None;self.play_from=0.;self.cancel=None;self.rendering=False
        self.message=tk.StringVar(value="Thêm video hoặc chuyển giọng từ tab Lồng tiếng CapCut.")
        self.res=tk.StringVar(value=self.p["size"])
        self.fps=tk.StringVar(value="30")
        self.scale=tk.DoubleVar(value=0)
        self.fields={n:tk.StringVar() for n in ("text","font","look","start","end","speed","gain","strength")}
        self.pitch=tk.BooleanVar()
        head=tk.Frame(self,bg=BG);head.pack(fill="x",padx=10,pady=(8,4))
        for name,func in (("＋ Video",self.add_video),("＋ Ảnh/logo",self.add_image),("＋ Chữ",self.add_text),("＋ Che mờ",self.add_blur),("＋ Âm thanh",self.add_audio),("Nhập SRT",self.add_srt),("↶ Hoàn tác",self.do_undo)):
            ttk.Button(head,text=name,command=func).pack(side="left",padx=2)
        ttk.Button(head,text="Thiết lập MP4…",command=self.export).pack(side="right",padx=2)
        self.stop_btn=ttk.Button(head,text="Dừng xuất",command=self.stop,state="disabled");self.stop_btn.pack(side="right",padx=2)
        project=tk.Frame(self,bg=BG);project.pack(fill="x",padx=10)
        for name,func in (("Mở bản dựng",self.load),("Lưu bản dựng",self.save),("Âm lượng video…",self.source_gain)):
            ttk.Button(project,text=name,command=func).pack(side="left",padx=2)
        for var,values,width in ((self.res,list(core.SIZES),14),(self.fps,[24,25,30,60],4)):
            c=ttk.Combobox(project,textvariable=var,values=values,width=width,state="readonly");c.pack(side="left",padx=3)
            c.bind("<<ComboboxSelected>>",self.set_canvas)
        self.make_workarea()
        scr=tk.Frame(self,bg=BG);scr.pack(fill="x",padx=10,pady=(5,0))
        self.play=ttk.Button(scr,text="▶ Xem hình",command=self.toggle_play);self.play.pack(side="left")
        self.seek=ttk.Scale(scr,from_=0,to=1,variable=self.scale,command=self.scrub);self.seek.pack(side="left",fill="x",expand=True,padx=8)
        self.tc=tk.Label(scr,bg=BG,fg=WHITE,width=23,anchor="e");self.tc.pack(side="right")
        self.timeline=tk.Canvas(self,bg=PANEL,height=148,highlightthickness=0);self.timeline.pack(fill="x",padx=10,pady=(3,0))
        for event,callback in (("<Configure>",lambda e:self.draw_timeline()),("<ButtonPress-1>",self.t_press),("<B1-Motion>",self.t_motion),("<ButtonRelease-1>",self.release)):
            self.timeline.bind(event,callback)
        tk.Label(self,textvariable=self.message,bg=BG,fg=MUTED,anchor="w",justify="left",wraplength=980).pack(fill="x",padx=12,pady=4)
        self.clock()
    def make_workarea(self):
        main=tk.Frame(self,bg=BG);main.pack(fill="both",expand=True,padx=10,pady=(6,0))
        pane=tk.Frame(main,bg=PANEL,width=230);pane.pack(fill="y",side="right",padx=(5,0))
        self.preview=tk.Canvas(main,bg="#10141d",highlightthickness=0,width=520,height=290)
        self.preview.pack(fill="both",expand=True)
        for event,callback in (("<Configure>",lambda e:self.draw()),("<ButtonPress-1>",self.p_press),("<B1-Motion>",self.p_motion),("<ButtonRelease-1>",self.release)):
            self.preview.bind(event,callback)
        self.ins=tk.StringVar(value="Chọn lớp trên timeline")
        tk.Label(pane,textvariable=self.ins,bg=PANEL,fg=WHITE,anchor="w").pack(fill="x",padx=9,pady=(8,6))
        for name,caption in (("text","Nội dung chữ"),("font","Font cài trên máy"),("look","Hiệu ứng chữ"),("start","Bắt đầu (giây)"),("end","Kết thúc (giây)"),("speed","Tốc độ giọng (×)"),("gain","Âm lượng giọng (×)"),("strength","Độ mờ (1–35)")):
            r=tk.Frame(pane,bg=PANEL); r.pack(fill="x",padx=8,pady=2)
            tk.Label(r,text=caption,bg=PANEL,fg=MUTED,anchor="w",width=17).pack(side="left")
            options=sorted(set(font.families(self))) if name=="font" else core.LOOKS if name=="look" else None
            obj=ttk.Combobox(r,textvariable=self.fields[name],values=options,width=14,state="readonly" if name=="look" else "normal") if options is not None else ttk.Entry(r,textvariable=self.fields[name],width=16)
            obj.pack(side="right");obj.bind("<Return>",lambda e:self.apply())
            if options is not None:obj.bind("<<ComboboxSelected>>",lambda e:self.apply())
        tk.Checkbutton(pane,text="Đổi cao độ theo tốc độ",variable=self.pitch,bg=PANEL,fg=WHITE,selectcolor=BG,activebackground=PANEL,activeforeground=WHITE,command=self.apply).pack(anchor="w",padx=6,pady=4)
        for caption,action in (("Áp dụng",self.apply),("Thêm font TTF/OTF…",self.custom_font),("Chữ này cho tất cả phụ đề",self.style_all),("Xóa lớp/clip",self.remove),("Đưa clip trước",lambda:self.reorder(-1)),("Đưa clip sau",lambda:self.reorder(1))):
            ttk.Button(pane,text=caption,command=action).pack(fill="x",padx=8,pady=2)
    def ff(self):
        f=tools.find_ffmpeg(app_dir=getattr(self.app,"APP_DIR",None))
        if not f: raise ValueError("Chưa có FFmpeg. Vào Tải dữ liệu cần thiết để cài.")
        return f
    def checkpoint(self):
        self.undo.append(copy.deepcopy(self.p))
        if len(self.undo)>25:self.undo.pop(0)
        self.dirty=True
    def do_undo(self):
        if self.undo:
            self.p=self.undo.pop();self.sel=None;self.dirty=True
            self.res.set(self.p["size"]);self.fps.set(str(self.p["fps"]));self.refresh()
    def set_canvas(self,e=None):
        self.checkpoint();self.p.update(size=self.res.get(),fps=int(self.fps.get()));self.refresh()
    def ask_paths(self,title,exts,multiple=False):
        opts=dict(parent=self,title=title,filetypes=[("Tệp hỗ trợ"," ".join("*"+s for s in sorted(exts))),("Tất cả","*.*")])
        return filedialog.askopenfilenames(**opts) if multiple else filedialog.askopenfilename(**opts)
    def add_video(self):
        paths=self.ask_paths("Chọn video hoặc ảnh nền",core.VIDEO|core.PICTURE,True)
        if not paths:return
        try:
            new=[]
            for p in paths:
                info=core.probe(self.ff(),p)
                if not info["size"]:raise ValueError("Không phải video/ảnh: "+Path(p).name)
                new.append(dict(path=p,**{"in":0.,"out":info["dur"] or 5.},max=info["dur"] or 3600.,audio=info["audio"]))
            self.checkpoint();self.p["clips"].extend(new);self.sel=("clips",len(self.p["clips"])-len(new));self.refresh()
        except Exception as e:self.err(e)
    def layer(self,kind,record):
        self.checkpoint();self.p["layers"].append(dict(kind=kind,start=self.t,end=max(self.t+.2,core.base_length(self.p)),**record))
        self.sel=("layers",len(self.p["layers"])-1);self.refresh()
    def add_image(self):
        path=self.ask_paths("Chọn ảnh hoặc logo PNG nền trong",core.PICTURE)
        if path:
            try:
                with Image.open(path) as im:
                    im.verify()
                self.layer("image",dict(path=path,x=.85,y=.16,w=.23,h=.23))
            except Exception as e:self.err(e)
    def add_text(self):
        s=simpledialog.askstring("Chữ mới","Nhập chữ cần hiển thị:",parent=self)
        if s:self.layer("text",dict(text=s,font="Arial",look=core.LOOKS[0],x=.5,y=.86,size=.06))
    def add_blur(self):
        self.layer("blur",dict(x=.5,y=.88,w=.85,h=.12,strength=16))
    def add_audio(self):
        p=self.ask_paths("Chọn giọng hoặc nhạc",{".wav",".mp3",".aac",".m4a",".flac",".ogg"})
        if p:
            try:self.import_tts(p,start=self.t)
            except Exception as e:self.err(e)
    def import_tts(self,path,cues=None,source_gain=None,start=0,gain=1.):
        info=core.probe(self.ff(),path)
        if not info["audio"] or not info["dur"]:raise ValueError("Không đọc được file giọng.")
        self.checkpoint()
        if source_gain is not None:self.p["source_gain"]=core.clamp(source_gain,0,2)
        self.p["audio"].append(dict(kind="audio",path=path,start=start,end=start+info["dur"],raw=info["dur"],gain=core.clamp(gain,0,2),speed=1.,pitch=False))
        self.sel=("audio",len(self.p["audio"])-1)
        if cues:self.cue_layers(cues)
        self.refresh();self.message.set("Đã thêm giọng"+(" và phụ đề" if cues else "")+"; chọn clip video nếu chưa có hình.")
    def cue_layers(self,cues):
        self.p["layers"].extend(dict(kind="text",text=c["text"],start=c["start"],end=c["end"],x=.5,y=.86,font="Arial",look=core.LOOKS[0],size=.048) for c in cues)
    def add_srt(self):
        p=self.ask_paths("Chọn phụ đề",{".srt"})
        if p:
            try:
                import jobs
                cs=jobs.load_cues(p)
                if not cs:raise ValueError("Không có dòng phụ đề hợp lệ.")
                self.checkpoint();self.cue_layers(cs);self.sel=("layers",len(self.p["layers"])-len(cs));self.refresh()
            except Exception as e:self.err(e)
    def source_gain(self):
        f=simpledialog.askfloat("Âm gốc","Âm lượng video (0 tắt; 1 nguyên gốc; tối đa 2):",minvalue=0,maxvalue=2,initialvalue=self.p["source_gain"],parent=self)
        if f is not None:self.checkpoint();self.p["source_gain"]=f
    def current(self):
        return self.p[self.sel[0]][self.sel[1]] if self.sel else None
    def inspect(self):
        o=self.current()
        data={}
        if o is None:self.ins.set("Chọn lớp trên timeline")
        elif self.sel[0]=="clips":
            self.ins.set(Path(o["path"]).name[:36]);data=dict(start=o["in"],end=o["out"])
        else:
            self.ins.set(KINDS[o["kind"]]+(" · "+Path(o["path"]).name[:19] if "path" in o else ""))
            data=o
        for k,v in self.fields.items():
            value=data.get(k,"")
            v.set(round(value,3) if isinstance(value,float) else value)
        self.pitch.set(bool(data.get("pitch")))
    def apply(self):
        old=self.current()
        if old is None:return False
        o=copy.copy(old)
        try:
            if self.sel[0]=="clips":
                a=float(self.fields["start"].get());b=float(self.fields["end"].get())
                if not (0<=a<b<=o["max"]+.001 and b-a>=.04):raise ValueError("Mốc cắt phải nằm trong thời lượng tệp.")
                o.update({"in":a,"out":b})
            else:
                a=float(self.fields["start"].get());b=float(self.fields["end"].get())
                if not 0<=a<b<=86400:raise ValueError("Mốc kết thúc phải lớn hơn mốc bắt đầu.")
                o.update(start=a,end=b)
                if o["kind"]=="text":
                    o.update(text=self.fields["text"].get(),font=self.fields["font"].get() or "Arial",look=self.fields["look"].get() or core.LOOKS[0])
                    if o["font"]!=old["font"]:o.pop("font_file",None)
                if o["kind"]=="audio":
                    speed=float(self.fields["speed"].get());gain=float(self.fields["gain"].get())
                    if not .5<=speed<=2 or not 0<=gain<=2:raise ValueError("Tốc độ 0,5–2×; âm lượng 0–2×.")
                    if speed!=o["speed"] and abs(b-a-o["raw"]/o["speed"])<.04:o["end"]=a+o["raw"]/speed
                    o.update(speed=speed,gain=gain,pitch=self.pitch.get())
                if o["kind"]=="blur":
                    o["strength"]=round(core.clamp(int(self.fields["strength"].get()),1,35))
            if o!=old:
                self.checkpoint();self.p[self.sel[0]][self.sel[1]]=o;self.refresh()
            return True
        except Exception as e:self.err(e);return False
    def custom_font(self):
        if not self.sel or self.sel[0]!="layers" or self.current()["kind"]!="text":return self.err("Chọn lớp chữ trước.")
        p=self.ask_paths("Chọn font có quyền sử dụng",{".ttf",".otf"})
        if not p:return
        try:
            from PIL import ImageFont
            family=ImageFont.truetype(p,24).getname()[0]
            self.checkpoint();self.current().update(font=family,font_file=p);self.refresh()
        except Exception as e:self.err(e)
    def style_all(self):
        if self.sel and self.sel[0]=="layers" and self.current()["kind"]=="text" and self.apply():
            self.checkpoint();o=self.current()
            for x in self.p["layers"]:
                if x["kind"]=="text":
                    x.update({k:o[k] for k in ("x","y","size","font","look")})
                    if o.get("font_file"):x["font_file"]=o["font_file"]
                    else:x.pop("font_file",None)
            self.refresh()
    def remove(self):
        if self.sel:
            self.checkpoint();self.p[self.sel[0]].pop(self.sel[1]);self.sel=None;self.refresh()
    def reorder(self,offset):
        if self.sel and self.sel[0]=="clips":
            n=self.sel[1];i=n+offset;q=self.p["clips"]
            if 0<=i<len(q):
                self.checkpoint();q[n],q[i]=q[i],q[n];self.sel=("clips",i);self.refresh()
    def refresh(self,inspect=True):
        d=max(.1,core.length(self.p),max((o["end"] for o in self.p["layers"]),default=0))
        self.t=min(self.t,d);self.seek.configure(to=d);self.scale.set(self.t)
        if inspect:self.inspect()
        self.draw();self.draw_timeline()
    def scrub(self,x):
        self.t=float(x);self.draw_timeline();self.draw()
    def toggle_play(self):
        if self.play_start is None:
            if not self.p["clips"]:return
            if self.t>=core.length(self.p)-.05:self.t=0
            self.play_from=self.t;self.play_start=time.monotonic();self.play.configure(text="■ Dừng xem")
            self.message.set("Xem hình nhanh, không phát tiếng. MP4 xuất ra có âm thanh.")
        else:self.on_hide()
    def on_hide(self):
        self.play_start=None;self.play.configure(text="▶ Xem hình")
    def clock(self):
        if self.play_start is not None:
            self.t=min(self.play_from+time.monotonic()-self.play_start,core.length(self.p))
            self.scale.set(self.t);self.draw_timeline();self.draw()
            if self.t>=core.length(self.p):self.on_hide()
        while not self.q.empty():
            k,data=self.q.get_nowait()
            if k=="frame":
                self.busy_frame=False;key,pic,error=data
                if pic is not None:self.frame_key=key;self.frame=pic
                elif error:self.frame_key=key;self.frame=None;self.message.set(error)
                self.draw(request=False)
            elif k=="status":self.message.set(data)
            elif k=="finish":
                self.rendering=False;self.stop_btn.configure(state="disabled")
                if isinstance(data,Exception):
                    self.message.set(str(data).splitlines()[0])
                    if not isinstance(data,InterruptedError):self.err(data)
                else:
                    target,enc,sec=data
                    self.message.set(f"Đã lưu {Path(target).name} · {enc.upper()} · {sec:.1f} giây.")
                    if messagebox.askyesno("Đã xuất MP4",f"Đã lưu video ({enc.upper()}, {sec:.1f} giây). Mở video để xem?",parent=self):
                        try:self.open_file(target)
                        except Exception as e:self.err(e)
        self.after(45,self.clock)
    def geom(self):
        w,h=core.SIZES[self.p["size"]]
        c=self.preview; k=min(max(20,c.winfo_width()-12)/w,max(20,c.winfo_height()-12)/h)
        vw=max(2,int(w*k));vh=max(2,int(h*k))
        return (c.winfo_width()-vw)//2,(c.winfo_height()-vh)//2,vw,vh
    def frame_request(self,w,h):
        if not self.p["clips"]:self.frame=None;return
        q=self.p["clips"];t=self.t;c=q[-1];dt=max(0,core.amount(c)-.05)
        for clip in q:
            dur=core.amount(clip)
            if t<dur:c=clip;dt=t;break
            t-=dur
        video=Path(c["path"]).suffix.lower() not in core.PICTURE
        pos=max(0,c["in"]+dt)
        key=c["path"],int(pos*8)/8 if video else 0,w,h
        if self.busy_frame or key==self.frame_key:return
        self.busy_frame=True
        def work():
            try:
                if video:
                    p=core.shell(self.ff(),["-v","error","-ss",str(key[1]),"-i",key[0],"-vf",f"scale={w}:{h}:force_original_aspect_ratio=decrease","-frames:v","1","-c:v","mjpeg","-f","image2pipe","-"],timeout=7)
                    if not p.stdout:raise ValueError("Không đọc được khung video: "+Path(key[0]).name)
                    im=Image.open(io.BytesIO(p.stdout)).convert("RGB")
                else:
                    with Image.open(key[0]) as i:im=ImageOps.exif_transpose(i).convert("RGB")
                self.q.put(("frame",(key,ImageOps.contain(im,(w,h)),None)))
            except Exception as e:self.q.put(("frame",(key,None,str(e))))
        threading.Thread(target=work,daemon=True).start()
    def draw(self,request=True):
        c=self.preview; x,y,w,h=self.geom()
        if request:self.frame_request(w,h)
        c.delete("all")
        im=Image.new("RGB",(w,h),"black");boxes=[]
        if self.frame is not None:
            a=ImageOps.contain(self.frame,(w,h));im.paste(a,((w-a.width)//2,(h-a.height)//2))
        if not self.p["clips"]:
            c.create_text(x+w/2,y+h/2,text="Thêm video để bắt đầu",fill=MUTED,font=("Arial",14))
            if not self.p["layers"]:return
        show=lambda j,o:o["start"]<=self.t<o["end"] or self.sel==("layers",j)
        for j,l in enumerate(self.p["layers"]):
            if l["kind"]=="text" or not show(j,l):continue
            a,b,ww,hh=core.rect(l,w,h)
            if l["kind"]=="blur":
                patch=im.crop((a,b,a+ww,b+hh)).filter(ImageFilter.BoxBlur(max(2,l.get("strength",16)*w/core.SIZES[self.p["size"]][0])))
                im.paste(patch,(a,b))
            else:
                try:
                    with Image.open(l["path"]) as img:
                        p=ImageOps.contain(img.convert("RGBA"),(ww,hh));im.paste(p,(a+(ww-p.width)//2,b+(hh-p.height)//2),p)
                except (OSError,ValueError):pass
            boxes.append((j,(x+a,y+b,x+a+ww,y+b+hh)))
        self.photo=ImageTk.PhotoImage(im);c.create_image(x,y,image=self.photo,anchor="nw")
        if not self.p["clips"]:c.create_text(x+w/2,y+22,text="Thêm video để xuất MP4",fill=MUTED)
        for j,layer in enumerate(self.p["layers"]):
            if layer["kind"]!="text" or not show(j,layer):continue
            xx=x+layer["x"]*w;yy=y+layer["y"]*h;size=-max(9,round(h*layer["size"]))
            args=dict(text=layer["text"],font=(layer["font"],size),justify="center")
            look=layer["look"]
            if look=="Bóng đổ":c.create_text(xx+3,yy+3,fill="black",**args)
            if look in ("Vàng nổi","Viền đen"):
                for dx,dy in ((-2,0),(2,0),(0,-2),(0,2)):c.create_text(xx+dx,yy+dy,fill="black",**args)
            item=c.create_text(xx,yy,fill="#ffd752" if look=="Vàng nổi" else "white",**args)
            bb=c.bbox(item)
            if bb:
                if look=="Nền tối":
                    bg=c.create_rectangle(bb[0]-5,bb[1]-2,bb[2]+5,bb[3]+2,fill="#333333",outline="")
                    c.tag_lower(bg,item)
                boxes.append((j,bb))
        self.boxes=boxes
        for j,bb in boxes:
            if self.sel==("layers",j):
                a,b,d,e=bb;c.create_rectangle(a,b,d,e,outline=MINT,width=2);c.create_rectangle(d-6,e-6,d+6,e+6,fill=MINT,outline="")
    def draw_timeline(self):
        q=self.timeline; q.delete("all")
        span=max(.1,float(self.seek.cget("to"))); width=max(50,q.winfo_width()-92);self.tscale=width/span
        self.tboxes=[]
        for r,(label,colour) in enumerate((("Video","#287b85"),("Ảnh / logo","#6075b6"),("Che mờ","#8657a4"),("Chữ / SRT","#b56545"),("Âm thanh","#348370"))):
            yy=13+r*26
            q.create_text(6,yy+10,text=label,anchor="w",fill=WHITE);q.create_line(80,yy+24,q.winfo_width(),yy+24,fill="#35445b")
            values=[];pos=0
            if r==0:
                for i,o in enumerate(self.p["clips"]):
                    end=pos+core.amount(o);values.append((("clips",i),pos,end,Path(o["path"]).name));pos=end
            elif r==4:
                values=[(("audio",i),o["start"],o["end"],Path(o["path"]).name) for i,o in enumerate(self.p["audio"])]
            else:
                values=[(("layers",i),o["start"],o["end"],o.get("text",Path(o.get("path","Che mờ")).name)) for i,o in enumerate(self.p["layers"]) if o["kind"]==("image","blur","text")[r-1]]
            for key,a,b,s in values:
                x=82+a*self.tscale;y=max(x+2,82+b*self.tscale)
                q.create_rectangle(x,yy,y,yy+21,fill=colour,outline=MINT if key==self.sel else colour,width=2)
                count=max(0,int((y-x-8)/7))
                if count:q.create_text(x+4,yy+10,text=s.replace("\n"," ")[:count],anchor="w",fill=WHITE)
                self.tboxes.append((key,x,yy,y,yy+21))
        xx=82+self.t*self.tscale;q.create_line(xx,2,xx,145,fill=MINT,width=2)
        self.tc.configure(text=f"{self.t:.2f} s  /  {span:.2f} s")
    def t_press(self,e):
        self.on_hide()
        for key,x,y,x2,y2 in reversed(self.tboxes):
            if x<=e.x<=x2 and y<=e.y<=y2:
                self.sel=key;self.inspect();o=self.current()
                if key[0]!="clips":
                    self.drag=("timeline",e.x,e.y,copy.copy(o),abs(e.x-x2)<7)
                    self.t=o["start"];self.scale.set(self.t)
                else:
                    self.t=max(0,(x-82)/self.tscale);self.scale.set(self.t)
                self.draw_timeline();self.draw();return
        self.t=core.clamp((e.x-82)/self.tscale,0,float(self.seek.cget("to")));self.scale.set(self.t);self.draw_timeline();self.draw()
    def t_motion(self,e):
        if not self.drag or self.drag[0]!="timeline":return
        _,x,y,orig,resize=self.drag;delta=(e.x-x)/max(.01,self.tscale)
        self.drag_checkpoint(orig)
        r=self.current()
        if resize:r["end"]=max(r["start"]+.05,orig["end"]+delta)
        else:
            r["start"]=max(0,orig["start"]+delta);r["end"]=r["start"]+orig["end"]-orig["start"]
        self.inspect();self.draw_timeline();self.draw()
    def p_press(self,e):
        self.on_hide()
        for j,(x,y,x2,y2) in reversed(getattr(self,"boxes",[])):
            if x-6<=e.x<=x2+6 and y-6<=e.y<=y2+6:
                self.sel=("layers",j);self.inspect();self.draw_timeline()
                self.drag=("view",e.x,e.y,copy.copy(self.current()),abs(e.x-x2)<10 and abs(e.y-y2)<10)
                self.draw();return
    def p_motion(self,e):
        if not self.drag or self.drag[0]!="view":return
        _,x,y,orig,resize=self.drag;_,_,w,h=self.geom()
        dx=(e.x-x)/w;dy=(e.y-y)/h
        self.drag_checkpoint(orig);r=self.current()
        if resize:
            if r["kind"]=="text":r["size"]=core.clamp(orig["size"]+dy+dx/3,.012,.28)
            else:
                r["w"]=core.clamp(orig["w"]+2*dx,.02,1);r["h"]=core.clamp(orig["h"]+2*dy,.02,1)
        else:
            r["x"]=core.clamp(orig["x"]+dx,0,1);r["y"]=core.clamp(orig["y"]+dy,0,1)
        self.draw()
    def drag_checkpoint(self,orig):
        if not getattr(self,"drag_recorded",False):self.checkpoint();self.drag_recorded=True
    def release(self,e):
        self.drag=None;self.drag_recorded=False;self.refresh()
    def save(self):
        p=filedialog.asksaveasfilename(parent=self,defaultextension=".autoedit.json",filetypes=[("Bản dựng AutoStudio","*.autoedit.json")])
        if p:
            try:
                target=Path(p);tmp=target.with_suffix(".tmp")
                tmp.write_text(json.dumps(dict(version=1,**self.p),ensure_ascii=False,indent=1),encoding="utf-8")
                os.replace(tmp,target);self.dirty=False;return True
            except Exception as e:self.err(e)
        return False
    def load(self):
        if self.dirty and not messagebox.askyesno("Bản dựng chưa lưu","Bỏ thay đổi chưa lưu và mở bản khác?",parent=self):return
        p=self.ask_paths("Mở bản dựng",{".autoedit.json"})
        if p:
            try:
                d=json.loads(Path(p).read_text(encoding="utf-8"))
                if d.get("version")!=1 or d.get("size") not in core.SIZES or not all(isinstance(d.get(k),list) for k in ("audio","clips","layers")):raise ValueError("Bản dựng không đúng định dạng.")
                self.p=d;self.undo=[];self.dirty=False;self.t=0.;self.sel=None;self.res.set(d["size"]);self.fps.set(str(d["fps"]));self.refresh()
            except Exception as e:self.err(e)
    def export(self):
        if self.rendering:return
        if not self.p["clips"]:return self.err("Cần ít nhất một video hoặc ảnh nền.")
        end=core.length(self.p)
        if max((o["end"] for o in self.p["layers"]),default=0)>end+.05:
            if not messagebox.askyesno("Lớp nằm ngoài thời lượng","Một số lớp chữ/ảnh nằm sau điểm kết thúc video và âm thanh, sẽ không xuất phần đó. Tiếp tục?",parent=self):return
        opt=messagebox.askyesnocancel("Bộ mã hóa","Thử NVIDIA NVENC trước?\nCó: thử GPU, lỗi sẽ tự chuyển CPU.\nKhông: dùng CPU.\nHủy: không xuất.",parent=self)
        if opt is None:return
        dest=filedialog.asksaveasfilename(parent=self,defaultextension=".mp4",filetypes=[("Video MP4","*.mp4")])
        if not dest:return
        try: ff=self.ff()
        except Exception as e:return self.err(e)
        self.on_hide()
        p=copy.deepcopy(self.p);self.rendering=True;self.cancel=threading.Event();self.stop_btn.configure(state="normal")
        def work():
            try:
                enc,sec=core.render(ff,p,dest,opt,lambda s:self.q.put(("status",s)),self.cancel)
                self.q.put(("finish",(dest,enc,sec)))
            except Exception as e:self.q.put(("finish",e))
        threading.Thread(target=work,daemon=True).start()
    @staticmethod
    def open_file(path):
        if hasattr(os,"startfile"):os.startfile(path)
        else:
            import subprocess,sys
            subprocess.Popen(["open" if sys.platform=="darwin" else "xdg-open",path])
    def stop(self):
        if self.cancel:self.cancel.set()
    def is_busy(self):
        return self.rendering
    def can_close(self):
        if self.rendering:
            messagebox.showinfo("Đang xuất video","Dừng xuất hoặc chờ MP4 xong trước khi đóng.",parent=self);return False
        if not self.dirty:return True
        a=messagebox.askyesnocancel("Bản dựng chưa lưu","Lưu bản dựng trước khi thoát?",parent=self)
        return (self.save() if a else a is False)
    def err(self,e):
        messagebox.showerror("AutoStudio Edit",str(e)[:3000],parent=self)
