"""Windows-only AutoStudio tab: one video, one recipe, one final render."""
import copy
import io
import json
import os
import queue
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageDraw, ImageFilter, ImageTk

import theme
import appinfo, edit_render as core, edit_style, projects, speakers, suite, tabs, tools, voicefx
from .presets import Presets, remember_logo
from .stages import Stages
from .workflow import Workflow, atomic_json

LABELS = {"extract":"Lấy sub", "fill":"Bù câu thiếu", "translate":"Dịch", "dub":"Tạo giọng và tự căn",
          "edit":"Áp logo, phụ đề và vùng che", "render":"Xuất MP4"}
METHODS = {"Quét hardsub (OCR)":"ocr","Jianying":"jianying","CapCut":"capcut"}
SAMPLE = "Phụ đề tiếng Việt"

def prepare(app):
    if not suite.prepare():
        raise RuntimeError("Không mở được các chức năng Lấy sub / Dịch.")


class Page(tk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent)
        self.app = app
        self.root = Path(tabs.data_dir("autoplay"))
        self.store = Presets(self.root)
        self.layout = self.new_layout()
        self.settings = None
        self.saved_recipe = None
        self.source = ""
        self.q = queue.Queue()
        self.cancel = threading.Event()
        self.busy = False
        self.job = None
        self.review_page = None
        self.drag = None
        self.preview = None
        self.photo = None
        self.preview_id = 0
        self.status = tk.StringVar(value="Thêm video để xem vị trí logo và phụ đề.")
        self.filename = tk.StringVar(value="")
        self.name = tk.StringVar(value=self.store.data["last"] or "Kênh của tôi")
        self.method = tk.StringVar(value=next(iter(METHODS)))
        self.output = tk.StringVar(value=str(Path.home()/"Videos"))
        self.speed = tk.StringVar(value="1.0")
        self.fill = tk.BooleanVar(value=False)
        self.review = tk.BooleanVar(value=False)
        self.mask_on = tk.BooleanVar(value=False)
        self.caption = tk.StringVar(value=core.ROUND_WHITE_LOOK)
        self.fixed = tk.BooleanVar(value=False)
        self.selected = tk.StringVar(value="Phụ đề mới")
        self.rounding = tk.DoubleVar(value=55)
        self.logo_w = tk.DoubleVar(value=23)
        self.cover_strength = tk.DoubleVar(value=16)
        bar = ttk.Frame(self,padding=(10,8)); bar.pack(fill="x")
        self.btn(bar,"Thêm video",self.pick_video)
        ttk.Label(bar,textvariable=self.filename,width=39).pack(side="left",padx=4)
        self.presets = ttk.Combobox(bar,textvariable=self.name,width=20,values=list(self.store.data["items"]))
        self.presets.pack(side="left",padx=4)
        self.presets.bind("<<ComboboxSelected>>",lambda _:self.load_preset())
        self.btn(bar,"Lưu preset",self.save_preset)
        self.btn(bar,"Lấy cài đặt Lồng tiếng / Dịch",self.read_manual)
        bottom = ttk.Frame(self,padding=10); bottom.pack(fill="x",side="bottom")
        self.go = self.btn(bottom,"Tạo video",self.start)
        self.btn(bottom,"Dừng",self.stop)
        self.btn(bottom,"Tiếp tục",self.resume)
        self.btn(bottom,"Mở Edit xem trước",self.open_review)
        self.btn(bottom,"Xuất bản đang xem",self.approve)
        self.progressbar = ttk.Progressbar(self,maximum=6)
        self.progressbar.pack(fill="x",side="bottom",padx=10)
        ttk.Label(self,textvariable=self.status,wraplength=850).pack(fill="x",side="bottom",padx=10,pady=5)
        split = ttk.Panedwindow(self,orient="horizontal"); split.pack(fill="both",expand=True,padx=10)
        self.canvas = tk.Canvas(split,width=505,height=310,bg="#18191c",highlightthickness=1,highlightbackground=theme.PANEL_BORDER,highlightcolor=theme.PANEL_BORDER)
        split.add(self.canvas,weight=4)
        border=tk.Frame(split,bg=theme.PANEL_BORDER,padx=1,pady=1); split.add(border,weight=1)
        panel = ttk.Frame(border,padding=6); panel.pack(fill="both",expand=True)
        def row(label, control):
            line = ttk.Frame(panel); line.pack(fill="x",pady=2)
            ttk.Label(line,text=label,width=14).pack(side="left")
            control(line).pack(side="left",fill="x",expand=True)
        row("Nguồn sub",lambda f:ttk.Combobox(f,textvariable=self.method,values=list(METHODS),state="readonly",width=20))
        row("Tốc độ video",lambda f:ttk.Entry(f,textvariable=self.speed,width=10))
        row("Thư mục xuất",lambda f:ttk.Button(f,text="Chọn thư mục…",command=self.pick_output))
        for label,val in [("Bù câu thiếu từ hình",self.fill),("Xem trước khi xuất",self.review),("Che mờ sub cứng",self.mask_on)]:
            ttk.Checkbutton(panel,text=label,variable=val,command=self.paint).pack(anchor="w")
        row("Kiểu phụ đề",lambda f:ttk.Combobox(f,textvariable=self.caption,values=core.LOOKS,state="readonly",width=20))
        ttk.Checkbutton(panel,text="Nền rộng cố định (kéo hai đầu)",variable=self.fixed,command=self.paint).pack(anchor="w")
        row("Bo góc nền",lambda f:ttk.Scale(f,from_=0,to=100,variable=self.rounding,command=lambda _:self.paint()))
        row("Cỡ logo",lambda f:ttk.Scale(f,from_=2,to=100,variable=self.logo_w,command=lambda _:self.paint()))
        row("Độ mờ vùng che",lambda f:ttk.Scale(f,from_=1,to=35,variable=self.cover_strength,command=self.set_blur))
        line = ttk.Frame(panel); line.pack(fill="x",pady=2)
        self.btn(line,"Thêm logo",self.pick_logo)
        self.btn(line,"Bỏ logo",self.remove_logo)
        line = ttk.Frame(panel); line.pack(fill="x",pady=2)
        self.btn(line,"Thêm vùng che",self.add_mask)
        self.btn(line,"Bỏ vùng chọn",self.remove_mask)
        self.layers = ttk.Combobox(panel,textvariable=self.selected,state="readonly",width=23)
        self.layers.pack(fill="x",pady=2)
        self.layers.bind("<<ComboboxSelected>>",lambda _:self.select_layer())
        ttk.Label(panel,wraplength=235,text="Kéo lớp trên khung xem để đổi vị trí. Hai chấm bên hông chỉnh chiều rộng, không đổi cỡ chữ.").pack(anchor="w")
        self.caption.trace_add("write",lambda *_:self.paint())
        for event,fn in [("<Configure>",self.paint),("<Button-1>",self.press),("<B1-Motion>",self.move),("<ButtonRelease-1>",self.release)]:
            self.canvas.bind(event,fn)
        self.sync_layers()
        self.load_preset()
        self.after(150,self.poll)

    @staticmethod
    def btn(parent,label,command):
        b=ttk.Button(parent,text=label,command=command)
        b.pack(side="left",padx=2)
        return b

    @staticmethod
    def new_layout():
        return {"caption":{"x":.5,"y":.86,"size":.048},"masks":[],"logo":None}

    def pick_video(self):
        file = filedialog.askopenfilename(parent=self,title="Chọn video",filetypes=[("Video","*.mp4 *.mkv *.mov *.avi *.webm *.m4v"),("Tất cả","*.*")])
        if not file:
            return
        self.source = file
        self.filename.set(Path(file).name)
        self.preview = None
        self.preview_id += 1
        ident = self.preview_id
        ff = tools.find_ffmpeg(appinfo.APP_DIR)
        def worker():
            if not ff:
                return
            for seek in ("3","0"):
                try:
                    r=subprocess.run([ff,"-v","error","-ss",seek,"-i",file,"-frames:v","1","-vf","scale=720:-2",
                                      "-f","image2pipe","-vcodec","png","pipe:1"],capture_output=True,timeout=15,
                                      creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                    if r.stdout:
                        with Image.open(io.BytesIO(r.stdout)) as im:
                            self.q.put(("frame",(ident,im.convert("RGB"))))
                        return
                except (OSError,subprocess.SubprocessError):
                    return
        threading.Thread(target=worker,daemon=True).start()
        self.paint()

    def pick_output(self):
        p=filedialog.askdirectory(parent=self,title="Chọn thư mục xuất")
        if p:self.output.set(p);self.status.set("Xuất vào: "+p)

    def pick_logo(self):
        f=filedialog.askopenfilename(parent=self,title="Chọn ảnh logo",filetypes=[("Ảnh","*.png *.webp *.jpg *.jpeg")])
        if not f:return
        try: p=remember_logo(self.root,f)
        except Exception as e:return self.error(e)
        self.layout["logo"]={"path":p,"x":.84,"y":.15,"w":.23}
        self.logo_w.set(23);self.selected.set("Logo kênh")
        self.sync_layers();self.paint()

    def remove_logo(self):
        self.layout["logo"]=None;self.selected.set("Phụ đề mới");self.sync_layers();self.paint()

    def add_mask(self):
        self.layout["masks"].append({"x":.5,"y":.84+(len(self.layout["masks"])%2)*.08,"w":.68,"h":.075,"strength":16})
        self.mask_on.set(True);self.selected.set("Vùng che %d"%len(self.layout["masks"]))
        self.sync_layers();self.select_layer()

    def remove_mask(self):
        key=self.selected.get()
        if key.startswith("Vùng che "):
            self.layout["masks"].pop(int(key.split()[-1])-1);self.selected.set("Phụ đề mới")
            self.sync_layers();self.paint()

    def sync_layers(self):
        self.layers["values"]=["Phụ đề mới"]+(["Logo kênh"] if self.layout["logo"] else [])+["Vùng che %d"%(i+1) for i in range(len(self.layout["masks"]))]

    def select_layer(self):
        if self.selected.get().startswith("Vùng che "):
            self.cover_strength.set(self.current()["strength"])
        self.paint()

    def current(self):
        key=self.selected.get()
        if key=="Logo kênh":return self.layout["logo"]
        if key.startswith("Vùng che "):return self.layout["masks"][int(key.split()[-1])-1]
        return self.layout["caption"]

    def set_blur(self,val):
        if self.selected.get().startswith("Vùng che "):
            self.current()["strength"]=round(float(val))
            self.paint()

    def paint(self,*_):
        if not hasattr(self,"canvas"):
            return
        c=self.canvas; W=max(2,c.winfo_width()); H=max(2,c.winfo_height())
        c.delete("all")
        ar=self.preview.width/self.preview.height if self.preview else 16/9
        w=max(2,int(min(W,H*ar)));h=max(2,round(w/ar));x=(W-w)/2;y=(H-h)/2
        self.geom=x,y,w,h
        self.boxes=[]
        img=self.preview.resize((w,h)) if self.preview else Image.new("RGB",(w,h),"#262932")
        for i,m in enumerate(self.layout["masks"]):
            a,b,mw,mh=core.rect(m,w,h)
            if self.mask_on.get():
                tile=img.crop((a,b,a+mw,b+mh)).filter(ImageFilter.GaussianBlur(max(1,m["strength"]*.5)))
                img.paste(tile,(a,b))
            self.boxes.append(("Vùng che %d"%(i+1),(x+a,y+b,x+a+mw,y+b+mh)))
        if self.layout["logo"]:
            o=self.layout["logo"];o["w"]=self.logo_w.get()/100
            try:
                with Image.open(o["path"]) as logo:
                    lw=max(1,round(w*o["w"]));lh=max(1,round(lw*logo.height/logo.width))
                    a=round(o["x"]*w-lw/2);b=round(o["y"]*h-lh/2)
                    overlay=logo.convert("RGBA").resize((lw,lh))
                    img.paste(overlay,(a,b),overlay)
                self.boxes.append(("Logo kênh",(x+a,y+b,x+a+lw,y+b+lh)))
            except (OSError,ValueError):
                pass
        cap=self.layout["caption"];cap["look"]=self.caption.get();cap["bg_round"]=round(self.rounding.get())
        cap["bg_width"]=cap.setdefault("fixed_width",.55) if self.fixed.get() else None
        fs=max(6,round(h*cap["size"]))
        font=core._wrap_face(str(cap.get("font_file") or ""),str(cap.get("font") or "Arial"),fs)
        cw,ch=core.caption_box(cap,SAMPLE,fs,w)
        cx=round(w*cap["x"]);cy=round(h*cap["y"])
        colors=core.palette(cap["look"]);d=ImageDraw.Draw(img)
        if colors[2]:
            d.rounded_rectangle((cx-cw/2,cy-ch/2,cx+cw/2,cy+ch/2),radius=core.box_radius(cw,ch,cap["bg_round"]),fill=colors[2])
        d.text((cx,cy),SAMPLE,font=font,fill=colors[0],stroke_width=1 if colors[1] else 0,stroke_fill=colors[1],anchor="mm")
        self.boxes.append(("Phụ đề mới",(x+cx-cw/2,y+cy-ch/2,x+cx+cw/2,y+cy+ch/2)))
        self.photo=ImageTk.PhotoImage(img,master=c);c.create_image(x,y,image=self.photo,anchor="nw")
        for key,bb in self.boxes:
            if key!=self.selected.get():continue
            if key.startswith("Vùng che ") and not self.mask_on.get():continue
            a,b,d,e=bb
            c.create_rectangle(*bb,outline="#ffffff" if not key.startswith("Vùng") else "#f7ce68")
            if key=="Phụ đề mới" and not self.fixed.get():continue
            for ex in [a,d]:c.create_oval(ex-4,(b+e)/2-4,ex+4,(b+e)/2+4,fill="white")
            if key.startswith("Vùng"):
                for ey in [b,e]:c.create_oval((a+d)/2-4,ey-4,(a+d)/2+4,ey+4,fill="white")

    def press(self,e):
        for key,(a,b,c,d) in sorted(self.boxes,key=lambda z:z[0]==self.selected.get(),reverse=True):
            if key.startswith("Vùng che ") and not self.mask_on.get():continue
            if not(a-8<=e.x<=c+8 and b-8<=e.y<=d+8):continue
            self.selected.set(key);self.select_layer()
            obj=self.current()
            grip= ""
            if key!="Phụ đề mới" or self.fixed.get():
                if abs(e.y-(b+d)/2)<=12:
                    grip="east" if abs(e.x-c)<=8 else ("west" if abs(e.x-a)<=8 else "")
                if not grip and key.startswith("Vùng") and abs(e.x-(a+c)/2)<=12:
                    grip="south" if abs(e.y-d)<=8 else ("north" if abs(e.y-b)<=8 else "")
            self.drag=(e.x,e.y,dict(obj),grip)
            return

    def move(self,e):
        if not self.drag:return
        sx,sy,old,grip=self.drag
        _,_,w,h=self.geom; dx=(e.x-sx)/w;dy=(e.y-sy)/h
        obj=self.current();which=self.selected.get()
        if grip in ("east","west"):
            side=1 if grip=="east" else -1
            if which=="Phụ đề mới":
                obj["fixed_width"]=core.clamp(old.get("fixed_width",.55)+2*dx*side,.06,1)
            elif which=="Logo kênh":
                self.logo_w.set(core.clamp(old["w"]+2*dx*side,.02,1)*100)
            else:obj["w"]=core.clamp(old["w"]+2*dx*side,.02,1)
        elif grip in ("south","north"):
            obj["h"]=core.clamp(old["h"]+2*dy*(1 if grip=="south" else -1),.02,1)
        else:
            obj["x"]=core.clamp(old["x"]+dx,.01,.99);obj["y"]=core.clamp(old["y"]+dy,.01,.99)
        self.paint()

    def release(self,*_):
        self.drag=None

    def read_manual(self):
        try:
            self.settings=self.manual_options()
            self.saved_recipe=None
        except Exception as e:return self.error(e)
        self.status.set("Đã lấy giọng %s và kiểu chữ từ tab Lồng tiếng."%self.settings["voice_label"])

    def manual_options(self):
        a=self.app
        settings=a.common()
        voice,other=a.duo_plan() if a.duo_on() else (settings["voice"],{})
        if not voice:
            raise ValueError("Chọn giọng trong tab Lồng tiếng CapCut trước.")
        if any(speakers.is_clone(v) for v in [voice,*other.values()]):
            raise ValueError("Giọng clone cục bộ chưa hỗ trợ trong quy trình tự động này.")
        spd, db_t, db_s = a.audio_params()
        def numeric(widget, default, low, high):
            try:return core.clamp(float(widget.get().strip().replace(",",".")),low,high)
            except (TypeError,ValueError):return default
        style,_=edit_style.from_sub_style(dict(size=numeric(a.v_subsize,5,1,60),
            look=copy.deepcopy(a.tiles.selected()),pos=a.pos_dict(),font=a.font_member_of(a.v_font.get()) or None),a.v_font.get())
        return dict(voice=voice,voices=other,voice_label=a.v_voice.get(),voice_rate=spd,
            voice_gain=projects.db_to_vol(db_t),source_gain=projects.db_to_vol(db_s),trim=settings["trim"],
            pitch=settings["link"],filter=voicefx.for_output(a.vfx_items,settings["vfx"])[0],
            min_speed=numeric(a.v_minv,.1,.1,.95),late=numeric(a.v_late,0.,0.,5.),caption_style=style)

    def translation(self):
        from subvoice import store
        saved=store.load_config()
        prompts=store.load_prompts()
        prompt=next((it["text"] for it in prompts if it["name"]==saved.get("prompt")),prompts[0]["text"])
        return saved,prompt

    def recipe(self):
        import edit_export_ui
        cfg,prompt=self.translation()
        settings=copy.deepcopy(self.settings if self.settings is not None else self.manual_options())
        method=METHODS[self.method.get()]
        if not self.output.get().strip():
            raise ValueError("Chọn thư mục xuất video.")
        folder=Path(self.output.get()).expanduser()
        o=cfg.get("extract",{})
        a=cfg.get("asr",{})
        speed=float(self.speed.get().strip().replace(",","."))
        if not core.SPEED_MIN<=speed<=core.SPEED_MAX:
            raise ValueError("Tốc độ video nằm ngoài phạm vi của Edit.")
        ocr=dict(region=o.get("region") or (.1,.75,.9,.97),fps=o.get("fps",10),
            coverage=bool(o.get("cov")),rescan=bool(o.get("cov")),only_cjk=bool(o.get("only_cjk")),
            outline=not o.get("nooutline",False),thorough=bool(o.get("thorough")),hw=bool(o.get("hw")))
        self.paint()
        layout=copy.deepcopy(self.layout)
        layout["mask_on"]=bool(self.mask_on.get())
        caption=layout["caption"]
        style=settings.get("caption_style") or {}
        for field in ("font","font_file"):
            if style.get(field):caption[field]=style[field]
        export=edit_export_ui.load_settings()
        # Only MP4, video+audio; unrelated Edit sidecar settings must not leak into this export.
        export={k:export[k] for k in ("res","quality","custom_mbps","codec","encoder","fps","jobs") if k in export}
        if self.saved_recipe:
            export=copy.deepcopy(self.saved_recipe.get("export",export))
            ocr=copy.deepcopy(self.saved_recipe.get("ocr_opts",ocr))
        settings["translation_profile"] = ({k:cfg[k] for k in ("mode","api_kind","site","access","prompt","custom_url") if k in cfg}
            if not self.saved_recipe else copy.deepcopy(self.saved_recipe.get("translation_profile",{})))
        return dict(settings,method=method,video_rate=speed,output=str(folder),fill=bool(self.fill.get()) and method!="ocr",
            review=bool(self.review.get()),layout=layout,ocr_opts=ocr,extract_opts=ocr if method=="ocr" else
            dict(server=method,language=a.get("language","auto"),clean=bool(a.get("clean")),
                 fallback=False,gap_check=bool(a.get("gap")),gap_retry=False,deep=False,deep_long=False), export=export)

    def save_preset(self):
        if self.busy:return
        try:self.store.save(self.name.get(),self.recipe())
        except Exception as e:return self.error(e)
        self.presets["values"]=list(self.store.data["items"])
        self.status.set("Đã lưu preset: "+self.name.get())

    def load_preset(self):
        p=self.store.get(self.name.get())
        if not p:return
        self.store.use(self.name.get())
        self.saved_recipe=p
        self.settings={k:p[k] for k in ("voice","voices","voice_label","voice_rate","voice_gain","source_gain",
                                      "trim","pitch","filter","min_speed","late","caption_style") if k in p}
        self.layout=copy.deepcopy(p["layout"])
        self.method.set(next((k for k,v in METHODS.items() if v==p["method"]),next(iter(METHODS))))
        self.output.set(p["output"]); self.speed.set(str(p["video_rate"]))
        self.fill.set(p["fill"]);self.review.set(p["review"]);self.mask_on.set(p["layout"].get("mask_on",False))
        cap=self.layout["caption"]
        self.fixed.set(cap.get("bg_width") is not None);self.rounding.set(cap.get("bg_round",55))
        if self.layout["logo"]:self.logo_w.set(self.layout["logo"]["w"]*100)
        self.selected.set("Phụ đề mới");self.caption.set(cap.get("look",core.ROUND_WHITE_LOOK))
        self.sync_layers();self.paint()

    def privacy(self,recipe):
        method = recipe["method"]
        profile = recipe.get("translation_profile",{})
        keys = ("mode","api_kind","site","access","custom_url")
        providers = [method]+[profile.get(k) for k in keys]
        path=self.root/"allowed-services.json"
        try: existing=json.loads(path.read_text(encoding="utf-8")).get("profiles",[])
        except (OSError,ValueError): existing=[]
        if providers in existing:return True
        upload = ("Âm thanh gửi đến "+method.title()+" để nhận dạng. " if method!="ocr" else "OCR đọc chữ trên máy này. ")
        service=profile.get("api_kind") if profile.get("mode")=="api" else profile.get("site")
        agree=messagebox.askokcancel("Xác nhận lần đầu",
            upload+"Chữ phụ đề sẽ gửi đến "+str(service or "dịch vụ Dịch đang chọn")+"; chữ đã dịch gửi đến dịch vụ giọng CapCut. "
            "Chỉ bấm OK nếu anh đồng ý dùng các dịch vụ này mỗi lần bấm Tạo video. Không dùng cho video có dữ liệu riêng tư.",parent=self)
        if agree:atomic_json(path,{"profiles":existing+[providers]})
        return agree

    def start(self):
        if self.busy:return
        try:
            if not self.source:raise ValueError("Anh cần thêm video trước.")
            p=self.recipe()
            if not self.privacy(p):return
            Path(p["output"]).mkdir(parents=True,exist_ok=True)
            ff=self.ff()
            self.job=Workflow.create(self.root/"jobs",self.source,p)
            atomic_json(self.root/"last_job.json",{"folder":self.job.folder.name})
            self.begin(ff)
        except Exception as e:self.error(e)

    def ff(self):
        f=tools.find_ffmpeg(appinfo.APP_DIR)
        if not f:raise ValueError("Cài FFmpeg trong tab Tải dữ liệu cần thiết trước.")
        if not all(self.app.lic_ok(k) for k in ("tts","translate","extract")):
            raise ValueError("Cần quyền dùng các tab Lấy sub, Dịch và Lồng tiếng.")
        return f

    def begin(self,ff):
        cfg,prompt=self.translation()
        profile=self.job.state["preset"].get("translation_profile",{})
        cfg.update(profile)
        if profile.get("prompt"):
            from subvoice import store
            prompt=next((it["text"] for it in store.load_prompts() if it["name"]==profile["prompt"]),prompt)
        s=Stages(ff,cfg,prompt,lambda msg:self.q.put(("log",msg)))
        j=self.job
        self.cancel=threading.Event(); cancel=self.cancel
        self.busy=True;self.go.configure(state="disabled");self.review_page=None
        self.status.set("Đang chạy…")
        def run():
            try:
                r=j.run(s.adapters(),cancel,lambda step:self.q.put(("stage",step)))
                self.q.put(("done",r))
            except Exception as exc:
                self.q.put(("done",("stopped","") if cancel.is_set() else ("error",str(exc))))
        threading.Thread(target=run,daemon=True).start()

    def resume(self):
        if self.busy:return
        try:
            if self.job is None:
                token=json.loads((self.root/"last_job.json").read_text(encoding="utf-8"))["folder"]
                self.job=Workflow.load(self.root/"jobs"/Path(token).name)
            if "render" in self.job.state["steps"]:
                self.status.set("Đã xuất: "+self.job.state["steps"]["render"][0]);return
            self.begin(self.ff())
        except FileNotFoundError:self.error("Chưa có việc đang dở để tiếp tục.")
        except Exception as e:self.error(e)

    def open_review(self):
        if self.busy or self.job is None or "edit" not in self.job.state["steps"] or "render" in self.job.state["steps"]:
            return
        d=self.job.state["steps"]["edit"][0]
        self.app.show_tab("edit")
        view=self.app.views.get("edit")
        if view and view.page and view.page.open_aligned_draft(d):
            self.review_page=view.page
            self.status.set("Chỉnh logo, phụ đề hoặc vùng che trong Edit; quay lại tab này để xuất.")

    def approve(self):
        if self.busy or self.job is None or "edit" not in self.job.state["steps"] or "render" in self.job.state["steps"]:
            return
        try:
            path=None
            if self.review_page is not None:
                if self.review_page.is_busy():raise ValueError("Chờ Edit chạy xong trước khi xuất.")
                if self.review_page.src_path!=self.job.state["steps"]["edit"][0]:
                    raise ValueError("Bản dựng đang mở không phải video của tác vụ này.")
                path=self.job.folder/"đã-xem.autoedit.json"
                atomic_json(path,self.review_page.p)
            self.job.approve(path)
            self.begin(self.ff())
        except Exception as e:self.error(e)

    def poll(self):
        for _ in range(45):
            try:k,v=self.q.get_nowait()
            except queue.Empty:break
            if k=="frame":
                if v[0]==self.preview_id:self.preview=v[1];self.paint()
            elif k=="stage":
                self.progressbar["value"]=list(LABELS).index(v)+1
                self.status.set(LABELS[v]+"…")
            elif k=="log":self.status.set(v[:350])
            elif k=="done":
                self.busy=False;self.go.configure(state="normal")
                mode,info=v
                if mode=="review":self.status.set("Đã căn vào Edit. Bấm Mở Edit xem trước hoặc Xuất bản đang xem.")
                elif mode=="done":self.status.set("Đã xuất: "+info);self.progressbar["value"]=6
                elif mode=="stopped":self.status.set("Đã dừng. Bấm Tiếp tục để chạy từ bước còn dở.")
                else:self.status.set("Đã dừng: "+info);self.error(info)
        self.after(150,self.poll)

    def error(self,e):
        messagebox.showerror("Tạo video tự động",str(e)[:1800],parent=self)

    def is_busy(self):
        return self.busy

    def stop(self):
        if self.busy:self.cancel.set()

    def can_close(self):
        return not self.busy or messagebox.askyesno("Đang tạo video","Dừng bước hiện tại? Các bước xong vẫn được lưu.",parent=self)

    def shutdown(self):
        self.stop()
