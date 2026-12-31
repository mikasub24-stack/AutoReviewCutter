"""Windows-only AutoStudio tab: one video, one recipe, one final render."""
import copy
import io
import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageDraw, ImageFilter, ImageTk

import theme
import notifysound
import edit_export_ui
from edit_timeline import centre_snap
import appinfo, edit_render as core, edit_style, projects, speakers, suite, tabs, tools, voicefx
from .presets import Presets, remember_logo
from .source_lock import SourceLock
from .live import LiveView
from .stages import Stages
from . import choices
from .workflow import Workflow, atomic_json
from .cleanup import cleanup_completed

LABELS = {"extract":"Lấy sub", "fill":"Bù câu thiếu", "translate":"Dịch", "dub":"Tạo giọng và tự căn",
          "edit":"Áp logo, phụ đề và vùng che", "render":"Xuất MP4"}
METHODS = {"Quét hardsub (OCR)":"ocr","Jianying":"jianying","CapCut":"capcut","Bilibili (Bijian)":"bilibili"}
SAMPLE = "Phụ đề tiếng Việt"
SRT_MODES = ("Tự lấy phụ đề", "Có SRT gốc", "Có SRT đã dịch")

def prepare(app):
    if not suite.prepare():
        raise RuntimeError("Không mở được các chức năng Lấy sub / Dịch.")


class RoundedPanel(tk.Frame):
    """Use the app radius without changing borders outside the Automatic tab."""
    def __init__(self,parent,**kw):
        super().__init__(parent,bg=theme.BG,**kw)
        self.radius=theme.scaled_radius(12)
        inset=max(2,(self.radius+2)//3)
        self.outline=tk.Canvas(self,bg=theme.BG,highlightthickness=0,bd=0,takefocus=False)
        self.outline.place(x=0,y=0,relwidth=1,relheight=1)
        self.body=tk.Frame(self,bg=theme.PANEL)
        self.body.pack(fill="both",expand=True,padx=inset,pady=inset)
        self.bind("<Configure>",self.redraw)

    def redraw(self,e):
        self.outline.delete("all")
        if e.width>4 and e.height>4:
            theme.rrect(self.outline,.5,.5,e.width-1,e.height-1,self.radius,
                        fill=theme.PANEL,outline=theme.PANEL_BORDER,width=1,tags=("panel-border",))


class ExportNotice(tk.Toplevel):
    """Floating card (always on top, no title bar) when «Tạo video tự động» finishes exporting: chime + «Xem video», «Mở thư mục», «Đóng».
    It is its own window, so it shows over other tabs, other apps and a minimized AutoStudio. Non-modal: it never steals focus or blocks work."""
    WIDTH=360
    MARGIN=(24,76)                      # distance from the screen's right / bottom edge (leaves the taskbar free)
    def __init__(self, host, path, open_folder, show_error):
        super().__init__(host,bg=theme.PANEL,highlightthickness=1,highlightbackground=theme.PANEL_BORDER)
        self.withdraw()                 # build off-screen first, then place and show (no flash in the wrong corner)
        self.path=Path(path)
        for attempt in (lambda:self.overrideredirect(True),lambda:self.attributes("-topmost",True)):
            try:attempt()
            except tk.TclError:pass
        head=tk.Frame(self,bg=theme.PANEL)
        head.pack(fill="x",padx=14,pady=(11,2))
        tk.Label(head,text="✓  Xuất video xong",font=theme.FONTB,fg=theme.ACCENT,bg=theme.PANEL).pack(side="left")
        self.dismiss=theme.Btn(head,"Đóng",self.destroy,kind="soft",padx=8,pady=4,font=theme.FONTS)
        self.dismiss.pack(side="right",padx=(14,0))
        tk.Label(self,text=self.path.name,anchor="w",justify="left",wraplength=self.WIDTH-30,
                 font=theme.FONTS,fg=theme.MUTED,bg=theme.PANEL).pack(fill="x",padx=14,pady=(0,8))

        def run(target):
            try:open_folder(target)
            except OSError as exc:show_error(exc)

        row=tk.Frame(self,bg=theme.PANEL)
        row.pack(fill="x",padx=14,pady=(0,12))
        self.watch_button=theme.Btn(row,"▶  Xem video",lambda:run(self.path),kind="primary",padx=11,pady=6,font=theme.FONTS)
        self.watch_button.pack(side="left")
        self.open_folder_button=theme.Btn(row,"Mở thư mục",lambda:run(self.path.parent),kind="soft",padx=11,pady=6,font=theme.FONTS)
        self.open_folder_button.pack(side="left",padx=(8,0))
        self.update_idletasks()
        w=self.WIDTH;h=self.winfo_reqheight()
        x=max(0,self.winfo_screenwidth()-w-self.MARGIN[0]);y=max(0,self.winfo_screenheight()-h-self.MARGIN[1])
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.deiconify()
        self.lift()
        notifysound.chime(self)         # the sound never raises: a missing speaker must not hide the card or fail the export

    @classmethod
    def show(cls, host, value, open_folder, show_error):
        try:
            path=Path(value)
            if path.suffix.lower()!=".mp4" or not path.is_file():return None
            old=getattr(host,"_autoplay_export_notice",None)
            if old is not None and old.winfo_exists():
                if old.path==path:return old
                old.destroy()
            notice=cls(host,path,open_folder,show_error)
            host._autoplay_export_notice=notice
            return notice
        except Exception:
            # A notification must not change the render result or stop UI polling, whatever goes wrong inside it.
            return None


class Page(tk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent,bg=theme.BG)
        self.app = app
        self.root = Path(tabs.data_dir("autoplay"))
        self.store = Presets(self.root)
        self.layout = self.new_layout()
        self.settings = None
        self.saved_recipe = None
        self.source = ""
        self.srt_path = ""
        self.srt_mode = tk.StringVar(value=SRT_MODES[0])
        self.srt_name = tk.StringVar(value="Chưa chọn SRT")
        self.srt_video_retimed = tk.BooleanVar(value=False)
        self.source_lock = SourceLock()
        self.bind("<Destroy>",self._release_source_on_destroy,add="+")
        self.q = queue.Queue()
        self.cancel = threading.Event()
        self.busy = False
        self.job = None
        self.review_page = None
        self.drag = None
        self.guides = (False, False)
        self.preview = None
        self.live_view = self.live_frame = None          # khung xem chay theo cho dang lam
        self.live_id = 0
        self.photo = None
        self.preview_id = 0
        self.ocr_region = None
        self.ocr_mode = False
        self.ocr_origin = None
        self.ocr_draft = None
        self.seek_after = None
        self.preview_position=tk.DoubleVar(value=4.)
        self.status = tk.StringVar(value="Thêm video để xem vị trí logo và phụ đề.")
        self.filename = tk.StringVar(value="Chưa thêm video")
        self.name = tk.StringVar(value=self.store.data["last"] or "Kênh của tôi")
        self.method = tk.StringVar(value=next(iter(METHODS)))
        self.bili_workers = tk.StringVar(value="2")
        self.output = tk.StringVar(value=str(Path.home()/"Videos"))
        self.speed = tk.StringVar(value="1.0")
        self.fill = tk.BooleanVar(value=False)
        self.review = tk.BooleanVar(value=False)
        self.auto_cleanup = tk.BooleanVar(value=False)
        self.mask_on = tk.BooleanVar(value=False)
        self.caption = tk.StringVar(value=core.ROUND_WHITE_LOOK)
        self.fixed = tk.BooleanVar(value=False)
        self.selected = tk.StringVar(value="Phụ đề mới")
        self.rounding = tk.DoubleVar(value=55)
        self.stroke = tk.DoubleVar(value=0)
        self.caption_px = tk.DoubleVar(value=round(.048*1080))
        self.backdrop_w = tk.DoubleVar(value=55)
        self.backdrop_pad = tk.DoubleVar(value=0)
        self.logo_w = tk.DoubleVar(value=23)
        self.cover_strength = tk.DoubleVar(value=16)
        self.prompt_name = tk.StringVar()
        self.translate_source = tk.StringVar()
        self.ai_model = tk.StringVar()
        self._translator_map = {}
        self.font_name = tk.StringVar(value="Be Vietnam Pro")
        self.voice_name = tk.StringVar()
        self.voice_rate = tk.StringVar(value="1.00")
        self.voice_filter = tk.StringVar(value="Không")
        self.voice_pitch = tk.BooleanVar(value=False)
        self.export_vars={k:tk.StringVar() for k in ("res","quality","custom_mbps","codec","encoder","fps","jobs")}
        self.export_jobs=self.export_vars["jobs"]
        self.apply_export_options()
        self.stage_label = tk.StringVar(value="Sẵn sàng")
        self.progress_label = tk.StringVar(value="Chưa chạy")
        self._steps = list(LABELS)
        self._stage = None
        self._progress = 0
        self._voice_map = {}
        head = tk.Frame(self,bg=theme.BG)
        head.pack(fill="x",padx=14,pady=(8,3))
        self.label(head,"Tạo video tự động",font=(theme.FONT[0],16,"bold")).pack(side="left")
        self.label(head,"Lấy sub · Dịch · Lồng tiếng · Xuất MP4",fg=theme.MUTED).pack(side="left",padx=12)
        box=RoundedPanel(self);box.pack(fill="x",padx=14,pady=(2,7))
        bar=box.body
        self.btn(bar,"+ Thêm video",self.pick_video,"primary")
        self.remove_video_button=self.btn(bar,"Bỏ video",self.remove_video)
        self.remove_video_button.configure(state="disabled")
        tk.Label(bar,textvariable=self.filename,bg=theme.PANEL,fg=theme.MUTED,font=theme.FONTS,anchor="w",width=19).pack(side="left",fill="x",expand=True,padx=8)
        self.label(bar,"Preset kênh",fg=theme.MUTED).pack(side="left",padx=(3,6))
        self.presets = ttk.Combobox(bar,textvariable=self.name,width=18,values=list(self.store.data["items"]))
        self.presets.pack(side="left",padx=3)
        self.presets.bind("<<ComboboxSelected>>",lambda _:self.load_preset())
        self.save_preset_button = self.btn(bar,"Lưu preset",self.save_preset)
        self.preset_status = tk.StringVar()
        tk.Label(bar,textvariable=self.preset_status,bg=theme.PANEL,fg=theme.MUTED,font=theme.FONTS).pack(side="left",padx=(6,0))
        box=RoundedPanel(self);box.pack(fill="x",side="bottom",padx=14,pady=(6,10))
        bottom=box.body
        meter = tk.Frame(bottom,bg=theme.PANEL)
        meter.pack(fill="x",padx=12,pady=(8,0))
        tk.Label(meter,textvariable=self.stage_label,bg=theme.PANEL,fg=theme.TEXT,font=theme.FONTB,anchor="w").pack(side="left")
        tk.Label(meter,textvariable=self.progress_label,bg=theme.PANEL,fg=theme.MUTED,font=theme.FONTS,anchor="e").pack(side="right")
        self.progressbar = theme.GradBar(bottom,height=12,shine=True)
        self.progressbar.pack(fill="x",padx=12,pady=(5,3))
        self.status_label=tk.Label(bottom,textvariable=self.status,bg=theme.PANEL,fg=theme.MUTED,font=theme.FONTS,anchor="w",wraplength=790,justify="left")
        self.status_label.pack(fill="x",padx=12,pady=(1,3))
        paths=tk.Frame(bottom,bg=theme.PANEL);paths.pack(fill="x",padx=10,pady=(0,3))
        self.btn(paths,"Mở thư mục",self.open_output_folder).pack_configure(side="right")
        self.btn(paths,"Báo cáo bù",self.open_fill_report).pack_configure(side="right")
        self.label(paths,"Xuất vào:",fg=theme.MUTED).pack(side="left",padx=(2,5))
        self.output_label=tk.Label(paths,textvariable=self.output,bg=theme.PANEL,fg=theme.TEXT,
                                   font=theme.FONTS,anchor="w",justify="left")
        self.output_label.pack(side="left",fill="x",expand=True)
        def wrap_footer(e):
            self.status_label.configure(wraplength=max(200,e.width-34))
            self.output_label.configure(wraplength=max(100,e.width-270))
        bottom.bind("<Configure>",wrap_footer)
        actions=tk.Frame(bottom,bg=theme.PANEL);actions.pack(fill="x",padx=6,pady=(0,4))
        self.go = self.btn(actions,"▶ Tạo video",self.start,"primary")
        self.btn(actions,"Dừng",self.stop,"danger")
        self.btn(actions,"Tiếp tục",self.resume)
        self.btn(actions,"Xóa project",self.delete_completed_job)
        self.btn(actions,"Mở Edit xem trước",self.open_review)
        self.btn(actions,"Xuất bản đang xem",self.approve)
        self.btn(actions,"Tùy chọn xuất",self.show_export).pack_configure(side="right")
        split=tk.PanedWindow(self,orient=tk.HORIZONTAL,bd=0,bg=theme.BG,sashwidth=8,opaqueresize=True)
        split.pack(fill="both",expand=True,padx=14)
        self.preview_panel=RoundedPanel(split)
        split.add(self.preview_panel,minsize=270,stretch="always")
        preview=self.preview_panel.body
        preview_head=tk.Frame(preview,bg=theme.PANEL);preview_head.pack(fill="x",padx=12,pady=8)
        self.label(preview_head,"KHUNG XEM",font=theme.FONTB,fg=theme.ACCENT).pack(side="left")
        self.label(preview_head,"Kéo logo, chữ hoặc vùng che · Tự bám tâm",fg=theme.MUTED).pack(side="right")
        self.canvas = tk.Canvas(preview,width=405,height=230,bg=theme.INPUT,highlightthickness=0,bd=0)
        self.canvas.pack(fill="both",expand=True,padx=1,pady=(0,1))
        self.seekbar=tk.Frame(preview,bg=theme.PANEL)
        self.label(self.seekbar,"Tua tới cảnh có sub",fg=theme.MUTED).pack(side="left",padx=7)
        theme.SeekBar(self.seekbar,from_=0,to=99,variable=self.preview_position,
                      command=self.seek_ocr_frame,length=100,height=25).pack(side="left",fill="x",expand=True,padx=7)

        self.inspector_panel=RoundedPanel(split,width=344)
        split.add(self.inspector_panel,minsize=292,width=344,stretch="never")
        inspector=self.inspector_panel.body
        self.panel_scroll=theme.VScroll(inspector,bg=theme.PANEL)
        self.panel_scroll.pack(fill="both",expand=True,padx=9,pady=8)
        panel=self.panel_scroll.body
        def section(title):
            if panel.winfo_children():
                theme.separator(panel,pady=(7,4))
            self.label(panel,title,fg=theme.ACCENT,font=theme.FONTB).pack(anchor="w",pady=(4,5),padx=3)
        def row(label, control):
            line=tk.Frame(panel,bg=theme.PANEL);line.pack(fill="x",pady=2,padx=3)
            self.label(line,label,width=13,anchor="w",fg=theme.MUTED).pack(side="left")
            w=control(line);w.pack(side="left",fill="x",expand=True)
            return w
        def combo(f,var,choices):
            return ttk.Combobox(f,textvariable=var,values=choices,state="readonly",width=16)
        def spin(f,var,lo,hi):
            return ttk.Spinbox(f,textvariable=var,from_=lo,to=hi,increment=.1,width=10)
        def toggle(label,var):
            theme.Switch(panel,label,var,font=theme.FONTS).pack(anchor="w",pady=2,padx=4)
        def slider(f,var,lo,hi,call,unit=""):
            val=tk.Label(f,bg=theme.PANEL,fg=theme.TEXT,font=theme.FONTS,width=5,anchor="e")
            val.pack(side="right")
            def update(*_):val.configure(text=str(round(var.get()))+unit)
            var.trace_add("write",update);update()
            return theme.SeekBar(f,from_=lo,to=hi,variable=var,command=call,length=110,height=24)
        section("01  VIDEO & LẤY SUB")
        row("Đầu vào",lambda f:combo(f,self.srt_mode,SRT_MODES))
        srtbar=tk.Frame(panel,bg=theme.PANEL)
        self.btn(srtbar,"Chọn SRT…",self.pick_srt)
        tk.Label(srtbar,textvariable=self.srt_name,bg=theme.PANEL,fg=theme.MUTED,
                 font=theme.FONTS,anchor="w",width=17).pack(side="left",fill="x",expand=True,padx=4)
        retimed=theme.Switch(panel,"MP4 đã đổi tốc độ (dùng 1,00×)",self.srt_video_retimed,font=theme.FONTS)
        source_picker=row("Nguồn sub",lambda f:combo(f,self.method,list(METHODS)))
        bili_picker=row("Số luồng",lambda f:combo(f,self.bili_workers,("1","2","3")))
        self.bili_workers_row=bili_picker.master
        speed_picker=row("Tốc độ video",lambda f:spin(f,self.speed,core.SPEED_MIN,core.SPEED_MAX))
        def show_bili_workers(*_):
            if self.srt_mode.get()==SRT_MODES[0] and METHODS.get(self.method.get())=="bilibili":
                self.bili_workers_row.pack(fill="x",pady=2,padx=3,before=speed_picker.master)
            else:
                self.bili_workers_row.pack_forget()
        self.method.trace_add("write",show_bili_workers)
        show_bili_workers()
        toggle("Bù câu thiếu từ hình",self.fill)
        cropbar=tk.Frame(panel,bg=theme.PANEL);cropbar.pack(fill="x")
        self.ocr_button=self.btn(cropbar,"Chọn vùng OCR",self.toggle_ocr_region)
        self.ocr_note=tk.StringVar(value="Vùng OCR mặc định")
        tk.Label(cropbar,bg=theme.PANEL,fg=theme.MUTED,font=theme.FONTS,
                 textvariable=self.ocr_note,anchor="w").pack(side="left",fill="x",expand=True,padx=4)

        def show_srt_mode(*_):
            imported=self.srt_mode.get()!=SRT_MODES[0]
            source_picker.configure(state="disabled" if imported else "readonly")
            speed_picker.configure(state="disabled" if imported and self.srt_video_retimed.get() else "normal")
            if imported:
                srtbar.pack(fill="x",pady=2,padx=3,before=source_picker.master)
                retimed.pack(anchor="w",pady=2,padx=4,before=source_picker.master)
                self.status.set("File đã chỉnh tốc độ: tích ô 1,00×. File gốc: chọn đúng tốc độ lúc lấy SRT.")
            else:
                srtbar.pack_forget()
                retimed.pack_forget()
            show_bili_workers()
        self.srt_mode.trace_add("write",show_srt_mode)
        self.srt_video_retimed.trace_add("write",show_srt_mode)
        show_srt_mode()

        section("02  DỊCH PHỤ ĐỀ")
        self.translator_picker=row("Nguồn dịch",lambda f:combo(f,self.translate_source,()))
        self.translator_picker.bind("<<ComboboxSelected>>",lambda _:self.refresh_models(reset=True))
        self.model_picker=row("Model AI",lambda f:ttk.Combobox(f,textvariable=self.ai_model,state="normal",width=16))
        self.prompt_picker=row("Prompt dịch",lambda f:combo(f,self.prompt_name,()))
        self.prompt_picker.bind("<Button-1>",lambda _:self.refresh_prompts(),add="+")
        section("03  GIỌNG ĐỌC")
        self.voice_sex=tk.StringVar(value=speakers.SEX_CHOICES[0])
        row("Nam/Nữ",lambda f:combo(f,self.voice_sex,speakers.SEX_CHOICES)).bind("<<ComboboxSelected>>",lambda _:self.refresh_voices())
        self.voice_picker=row("Giọng đọc",lambda f:combo(f,self.voice_name,()))
        self.voice_picker.bind("<Button-1>",lambda _:self.refresh_voices(),add="+")
        self.voice_picker.bind("<<ComboboxSelected>>",lambda _:self.hear_voice())
        line=tk.Frame(panel,bg=theme.PANEL);line.pack(fill="x",pady=(0,2))
        self.btn(line,"▶ Nghe thử",self.hear_voice)
        self.btn(line,"＋ Thêm giọng clone",self.add_clone)
        row("Tốc độ giọng",lambda f:spin(f,self.voice_rate,.5,2.5))
        row("Bộ lọc giọng",lambda f:combo(f,self.voice_filter,core.VOICE_CHOICES))
        toggle("Đổi cao độ theo tốc độ",self.voice_pitch)
        line=tk.Frame(panel,bg=theme.PANEL);line.pack(fill="x",pady=(2,2))
        self.btn(line,"Lấy cài đặt Lồng tiếng / Dịch",self.read_manual)
        section("04  PHỤ ĐỀ, LOGO & CHE MỜ")
        bundled=core.bundled_fonts()
        from tkinter import font as tkfont
        from edit_fontpick import FontPicker
        self.font_picker=row("Font phụ đề",lambda f:FontPicker(f,self.font_name,
            list(bundled)+sorted(set(tkfont.families(self))-set(bundled)),files={k:str(v) for k,v in bundled.items()},
            command=self.paint))
        self.look_tiles(panel)
        self.caption_size_slider=row("Cỡ chữ phụ đề",lambda f:slider(f,self.caption_px,22,216,self.set_caption_size," px"))
        self.stroke_slider=row("Dày viền chữ",lambda f:slider(f,self.stroke,0,16,lambda _:self.paint()," px"))
        toggle("Nền rộng cố định",self.fixed)
        self.round_slider=row("Bo góc nền",lambda f:slider(f,self.rounding,0,100,lambda _:self.paint(),"%"))
        self.pad_slider=row("Đệm hai bên",lambda f:slider(f,self.backdrop_pad,0,12,self.set_backdrop_padding,"%"))
        self.width_slider=row("Rộng nền chữ",lambda f:slider(f,self.backdrop_w,6,100,self.set_backdrop_width,"%"))
        self.logo_slider=row("Cỡ logo",lambda f:slider(f,self.logo_w,2,100,lambda _:self.paint(),"%"))
        toggle("Che mờ sub cứng",self.mask_on)
        self.blur_slider=row("Độ mờ",lambda f:slider(f,self.cover_strength,1,35,self.set_blur))
        line=tk.Frame(panel,bg=theme.PANEL); line.pack(fill="x",pady=2)
        self.btn(line,"+ Logo",self.pick_logo);self.btn(line,"Bỏ logo",self.remove_logo)
        line=tk.Frame(panel,bg=theme.PANEL);line.pack(fill="x",pady=2)
        self.btn(line,"+ Vùng che",self.add_mask);self.btn(line,"Bỏ vùng chọn",self.remove_mask)
        self.layers=row("Lớp đang chọn",lambda f:combo(f,self.selected,()))
        self.layers.bind("<<ComboboxSelected>>",lambda _:self.select_layer())
        self.layers.bind("<BackSpace>",self.delete_selected_mask)
        section("05  XUẤT VIDEO · MP4")
        for key,title,values in (
            ("res","Độ phân giải",tuple(core.RES_SHORT)),
            ("quality","Chất lượng",core.QUALITY),
            ("fps","Khung hình/giây",tuple(map(str,core.FPS_CHOICES))),
            ("codec","Codec",core.CODECS),
            ("encoder","Mã hóa",core.ENCODERS),
            ("jobs","Luồng xuất hình",core.JOBS_CHOICES),
        ):
            control=row(title,lambda f,k=key,v=values:combo(f,self.export_vars[k],v))
            if key=="quality":
                custom=row("Bitrate (Mbps)",lambda f:theme.entry(f,self.export_vars["custom_mbps"],width=12))
                custom_line=custom.master
                def show_custom(*_):
                    if self.export_vars["quality"].get()==core.QUALITY[-1]:
                        custom_line.pack(after=control_quality.master,fill="x",pady=2,padx=3)
                    else:custom_line.pack_forget()
                control_quality=control
                self.export_vars["quality"].trace_add("write",show_custom)
                show_custom()
            if key=="jobs":self.export_jobs_picker=control
        def sync_encoder(*_):
            self.export_jobs_picker.configure(state="disabled" if self.export_vars["encoder"].get()==core.ENCODERS[1] else "readonly")
        self.export_vars["encoder"].trace_add("write",sync_encoder)
        sync_encoder()
        row("Thư mục xuất",lambda f:theme.Btn(f,"Chọn thư mục…",self.pick_output,padx=7,pady=4))
        toggle("Xem trước khi xuất",self.review)
        toggle("Tự dọn project sau khi xuất",self.auto_cleanup)
        for v in (self.fixed,self.mask_on,self.font_name):
            v.trace_add("write",lambda *_:self.paint())
        def look_changed(*_):
            self.stroke.set(core.default_outline(self.caption.get()))
            self.draw_look_tiles()
            self.paint()
        self.caption.trace_add("write",look_changed)
        for event,fn in [("<Configure>",self.paint),("<Button-1>",self.press),("<B1-Motion>",self.move),("<ButtonRelease-1>",self.release)]:
            self.canvas.bind(event,fn)
        self.canvas.bind("<BackSpace>",self.delete_selected_mask)
        self.refresh_prompts()
        self.refresh_translators()
        self.refresh_voices()
        try:
            self.apply_voice_settings(self.manual_options())
        except ValueError:
            pass
        self.sync_layers()
        self.load_preset()
        self.after(150,self.poll)

    @staticmethod
    def label(parent,text,**kw):
        opt=dict(text=text,bg=parent.cget("bg"),fg=theme.TEXT,font=theme.FONTS)
        opt.update(kw)
        return tk.Label(parent,**opt)

    @staticmethod
    def btn(parent,label,command,kind="soft"):
        b=theme.Btn(parent,label,command,kind=kind,padx=9,pady=5,radius=12,font=theme.FONTS)
        b.pack(side="left",padx=4,pady=4)
        return b

    def look_tiles(self,parent):
        frame=tk.Frame(parent,bg=theme.PANEL);frame.pack(fill="x",padx=3,pady=(4,5))
        self.tile_caption=self.label(frame,"",fg=theme.MUTED)
        self.tile_caption.pack(anchor="w",pady=(0,3))
        cells=tk.Frame(frame,bg=theme.PANEL);cells.pack(fill="x")
        self.tiles=[]
        for i,look in enumerate(core.BASIC_LOOKS):
            c=tk.Canvas(cells,height=27,width=27,bg=theme.PANEL,highlightthickness=0,bd=0,cursor="hand2",takefocus=True)
            c.grid(row=i//7,column=i%7,padx=2,pady=2,sticky="ew")
            cells.grid_columnconfigure(i%7,weight=1,uniform="caption-look")
            c.bind("<Configure>",lambda _:self.draw_look_tiles())
            for event in ("<Button-1>","<Return>","<space>"):
                c.bind(event,lambda _,key=look:self.caption.set(key))
            c.bind("<Enter>",lambda _,key=look:self.tile_caption.configure(text=key))
            c.bind("<Leave>",lambda _:self.tile_caption.configure(text=self.caption.get()))
            self.tiles.append((look,c))
        self.draw_look_tiles()

    def draw_look_tiles(self):
        selected=self.caption.get()
        self.tile_caption.configure(text=selected)
        for look,c in self.tiles:
            c.delete("all")
            w,h=max(27,c.winfo_width()),max(27,c.winfo_height())
            fg,outline,bg,shadow=core.palette(look)
            edge=theme.ACCENT_H if look==selected else theme.BORDER_HI
            theme.rrect(c,1,1,w-1,h-1,theme.scaled_radius(9),fill=bg or theme.SOFT_B,outline=edge,width=2 if look==selected else 1)
            opts=dict(text="Aa",font=(theme.FONT[0],10,"bold"))
            if shadow:c.create_text(w/2+1,h/2+1,fill="#080910",**opts)
            if outline:
                for x,y in ((-1,0),(1,0),(0,-1),(0,1)):
                    c.create_text(w/2+x,h/2+y,fill=outline,**opts)
            c.create_text(w/2,h/2,fill=fg,**opts)

    def set_backdrop_width(self,value):
        self.layout["caption"]["fixed_width"]=max(.06,min(1,float(value)/100))
        if not self.fixed.get():self.fixed.set(True)
        self.paint()

    def set_backdrop_padding(self,value):
        if self.fixed.get():self.fixed.set(False)
        self.paint()

    def on_wheel(self,event):
        root=event.widget
        while root is not None:
            if root is self.panel_scroll:
                return self.panel_scroll.on_wheel(event)
            root=getattr(root,"master",None)

    def on_show(self):
        self.refresh_prompts()
        self.refresh_translators()
        self.refresh_voices()

    @staticmethod
    def new_layout():
        return {"caption":{"x":.5,"y":.86,"size":.048},"masks":[],"logo":None}

    def pick_video(self):
        if self.busy:return
        file = filedialog.askopenfilename(parent=self,title="Chọn video",filetypes=[("Video","*.mp4 *.mkv *.mov *.avi *.webm *.m4v"),("Tất cả","*.*")])
        if not file or self.busy:
            return
        try:
            self.select_source(file)
        except OSError as e:
            return self.error("Không thể giữ file nguồn. Video đang chọn trước đó vẫn được giữ nguyên.\n"+str(e))
        if self.source_lock.protected:
            self.status.set("Đang giữ video nguồn. Bấm «Bỏ video» để mở khóa.")

    def pick_srt(self):
        if self.busy:return
        if not self.source:return self.error("Thêm video trước, sau đó chọn SRT khớp với video.")
        file=filedialog.askopenfilename(parent=self,title="Chọn SRT khớp với video",filetypes=[("Phụ đề SRT","*.srt")])
        if file and not self.busy:
            self.srt_path=file
            self.srt_name.set(Path(file).name)

    def clear_srt(self):
        self.srt_path=""
        self.srt_name.set("Chưa chọn SRT")

    def select_source(self,file):
        self.source_lock.replace(file)
        file=str(file)
        changed=not self.source or os.path.normcase(os.path.abspath(self.source))!=os.path.normcase(os.path.abspath(file))
        self.source=file
        self.filename.set(("🔒 " if self.source_lock.protected else "")+Path(file).name)
        self.remove_video_button.configure(state="normal")
        if changed:
            self.clear_srt()
            self.preview=None
            self.preview_position.set(4.)
            self.paint()
            self.request_preview()

    def remove_video(self):
        if self.busy or not self.source:return
        try:
            self.source_lock.close()
        except OSError as e:
            return self.error(e)
        self.source=""
        self.clear_srt()
        self.preview_id+=1
        self.preview=None
        self.filename.set("Chưa thêm video")
        self.remove_video_button.configure(state="disabled")
        self.paint()
        self.status.set("Đã mở khóa video nguồn. Project và file vẫn được giữ.")

    def _release_source_on_destroy(self,event):
        if event.widget is self:
            self.source_lock.close()

    def start_live(self,ff,video):
        self.stop_live()
        self.live_id+=1
        ident=self.live_id
        self.live_view=LiveView(ff,video,lambda item:self.q.put(("live",(ident,item))))

    def live_push(self,t,note,text="",project=None):
        view=self.live_view
        if view:view.push(t,note,text,project)

    def stop_live(self):
        if self.live_view:
            self.live_view.close()
            self.live_view=None
        if self.live_frame:
            self.live_frame=None
            self.paint()

    def paint_live(self,c,W,H):
        """Khung dang lam: khung xuat thi hien nguyen (da co phu de, logo); khung nguon thi ve them logo, che mo va cau dang xu ly."""
        item=self.live_frame;img=item["image"]
        ar=img.width/img.height
        w=max(2,int(min(W,H*ar)));h=max(2,round(w/ar));x=(W-w)/2;y=(H-h)/2
        img=img.resize((w,h))
        if not item["exact"]:
            for m in self.layout["masks"] if self.mask_on.get() else []:
                a,b,mw,mh=core.rect(m,w,h)
                img.paste(img.crop((a,b,a+mw,b+mh)).filter(ImageFilter.GaussianBlur(max(1,m["strength"]*.5))),(a,b))
            o=self.layout["logo"]
            if o:
                try:
                    with Image.open(o["path"]) as logo:
                        lw=max(1,round(w*o["w"]));lh=max(1,round(lw*logo.height/logo.width))
                        overlay=logo.convert("RGBA").resize((lw,lh))
                        img.paste(overlay,(round(o["x"]*w-lw/2),round(o["y"]*h-lh/2)),overlay)
                except (OSError,ValueError):pass
            if item["text"]:
                cap=self.layout["caption"]
                fs=max(9,round(h*cap.get("size",.048)))
                token=str(cap.get("font_file") or "");family=str(cap.get("font") or "Arial")
                text=core._wrapped_text(item["text"],token,family,fs,w*.9)
                face=core._wrap_face(token,family,fs)
                cw,ch=core.caption_box(cap,text,fs,w)
                cx=round(w*cap.get("x",.5));cy=min(round(h*cap.get("y",.86)),h-ch//2-2)
                colors=core.palette(cap.get("look",""));d=ImageDraw.Draw(img)
                if colors[2]:
                    d.rounded_rectangle((cx-cw/2,cy-ch/2,cx+cw/2,cy+ch/2),radius=core.box_radius(cw,ch,cap.get("bg_round",0)),fill=colors[2])
                stroke,px=core.caption_outline(cap,h)
                d.multiline_text((cx,cy),text,font=face,fill=colors[0],stroke_width=max(1,round(px)) if px else 0,stroke_fill=stroke,anchor="mm",align="center")
        self.photo=ImageTk.PhotoImage(img,master=c);c.create_image(x,y,image=self.photo,anchor="nw")
        badge=c.create_text(x+10,y+10,text="● "+item["note"],anchor="nw",fill="#ffffff",font=theme.FONTB)
        a,b,d2,e=c.bbox(badge)
        c.tag_lower(c.create_rectangle(a-6,b-4,d2+6,e+4,fill="#000000",outline=""),badge)

    def request_preview(self,percent=None):
        self.preview_id += 1
        ident = self.preview_id
        file=self.source
        ff = tools.find_ffmpeg(appinfo.APP_DIR)
        def worker():
            if not ff:
                return
            seeks=("3","0")
            if percent is not None:
                try:
                    from subvoice.videoinfo import probe
                    dur=float(probe(file)["duration"])
                    seeks=(str(min(max(0.,dur-.1),dur*percent/100)),)
                except Exception:
                    return
            for seek in seeks:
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
        if self.busy:return
        p=filedialog.askdirectory(parent=self,title="Chọn thư mục xuất")
        if p:self.output.set(p);self.status.set("Xuất vào: "+p)

    def open_local_path(self,path):
        if os.name=="nt":
            os.startfile(str(path))
        else:
            subprocess.Popen(["open" if sys.platform=="darwin" else "xdg-open",str(path)])

    def open_output_folder(self):
        value=self.output.get().strip()
        if not value or not Path(value).is_dir():
            self.status.set("Thư mục xuất chưa có. Chọn thư mục hoặc chạy xuất video trước.")
            return
        try:self.open_local_path(Path(value))
        except OSError as e:self.error(e)

    def read_last_job(self):
        return json.loads((self.root/"last_job.json").read_text(encoding="utf-8"))

    def delete_completed_job(self):
        if self.busy:return
        try:
            if self.job is not None:
                job=self.job
            else:
                last=self.read_last_job()
                folder=self.root/"jobs"/Path(last["folder"]).name
                if last.get("exported") and not folder.is_dir():
                    self.status.set("Project đã được dọn. Video đã xuất vẫn còn.");return
                job=Workflow.load(folder)
            if not job.state["steps"].get("render"):
                self.status.set("Chỉ xóa project sau khi đã xuất MP4 thành công.");return
        except (OSError,ValueError,KeyError,TypeError):
            self.status.set("Không có project đã xuất để xóa.");return
        name=Path(job.state["source"][0]).name
        if not messagebox.askyesno("Xóa project đã xuất",
            "Đưa dữ liệu tạm của «"+name+"» vào Thùng rác? Video gốc, MP4 đã xuất và preset được giữ nguyên.",
            parent=self):return
        self.busy=True;self.go.configure(state="disabled")
        self.status.set("Đang dọn project đã xuất…")
        def run():
            try:self.q.put(("cleanup_done",cleanup_completed(self.root,job)))
            except Exception as exc:self.q.put(("cleanup_failed",str(exc)))
        threading.Thread(target=run,daemon=True).start()

    def open_fill_report(self):
        from subvoice.hardfill import REPORT_DIR
        try:
            if self.job is not None:
                folder=self.job.folder
            else:
                last=self.read_last_job()
                if last.get("report") and Path(last["report"]).is_file():
                    self.open_local_path(Path(last["report"]));return
                folder=self.root/"jobs"/Path(last["folder"]).name
            reports=sorted((folder/REPORT_DIR).glob("* - câu bù.txt"),key=lambda path:path.stat().st_mtime,reverse=True)
            if reports:
                self.open_local_path(reports[0]);return
        except FileNotFoundError:
            pass
        except (OSError,ValueError,KeyError,TypeError) as e:
            self.error(e);return
        self.status.set("Công việc này chưa có báo cáo bù phụ đề.")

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
        if not key.startswith("Vùng che "):
            return False
        index=int(key.split()[-1])-1
        masks=self.layout["masks"]
        if not 0<=index<len(masks):
            return False
        masks.pop(index)
        self.drag=None
        self.selected.set("Phụ đề mới")
        self.sync_layers();self.paint()
        return True

    def delete_selected_mask(self,event):
        # Bind only to the preview and the read-only layer picker, not text inputs.
        if not self.busy and not self.ocr_mode and self.remove_mask():
            return "break"

    def set_caption_size(self,val):
        self.layout["caption"]["size"]=round(core.clamp(float(val),22,216)/1080,6)
        self.paint()

    def sync_layers(self):
        self.layers["values"]=["Phụ đề mới"]+(["Logo kênh"] if self.layout["logo"] else [])+["Vùng che %d"%(i+1) for i in range(len(self.layout["masks"]))]

    def effective_ocr_region(self):
        if self.ocr_region is not None:return self.ocr_region
        from subvoice import store
        cfg=store.load_config()
        return tuple(cfg.get("extract",{}).get("region") or (.1,.75,.9,.97))

    def toggle_ocr_region(self):
        if self.busy:return
        if not self.ocr_mode and self.preview is None:
            self.status.set("Thêm video và đợi hiện khung hình trước khi khoanh vùng OCR.")
            return
        self.ocr_mode=not self.ocr_mode
        self.ocr_origin=self.ocr_draft=None
        self.ocr_button.configure(text="Xong chọn vùng" if self.ocr_mode else "Chọn vùng OCR")
        if self.ocr_mode:
            self.seekbar.pack(fill="x",before=self.canvas,pady=(0,3))
            self.canvas.configure(cursor="crosshair")
            self.status.set("Tua đến cảnh có phụ đề, rồi kéo khoanh vùng chữ. Không chọn logo.")
        else:
            self.seekbar.pack_forget()
            self.canvas.configure(cursor="")
        self.paint()

    def seek_ocr_frame(self,pct):
        if self.seek_after is not None:self.after_cancel(self.seek_after)
        self.seek_after=self.after(280,lambda:self.request_preview(float(pct)) if self.ocr_mode else None)

    def draw_ocr_preview(self,c,img,x,y,w,h):
        self.photo=ImageTk.PhotoImage(img,master=c)
        c.create_image(x,y,image=self.photo,anchor="nw")
        a,b,d,e=self.ocr_draft or self.effective_ocr_region()
        left,top,right,bottom=x+a*w,y+b*h,x+d*w,y+e*h
        for ax,ay,bx,by in ((x,y,x+w,top),(x,bottom,x+w,y+h),(x,top,left,bottom),(right,top,x+w,bottom)):
            if bx>ax and by>ay:
                c.create_rectangle(ax,ay,bx,by,fill="black",stipple="gray50",outline="")
        c.create_rectangle(left,top,right,bottom,outline=theme.GUIDE,width=2,tags=("ocr-region",))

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
        if not hasattr(self,"canvas") or getattr(self,"_loading",False):
            return                                                      # dang nap preset: ve lai SAU KHI moi o da nhan gia tri, khong thi paint() ghi de layout bang gia tri cu cua cac o
        c=self.canvas; W=max(2,c.winfo_width()); H=max(2,c.winfo_height())
        c.delete("all")
        if getattr(self,"live_frame",None) and not self.ocr_mode:
            self.boxes=[]                                               # dang xem truc tiep: khong keo tha layout
            return self.paint_live(c,W,H)
        ar=self.preview.width/self.preview.height if self.preview else 16/9
        w=max(2,int(min(W,H*ar)));h=max(2,round(w/ar));x=(W-w)/2;y=(H-h)/2
        self.geom=x,y,w,h
        self.boxes=[]
        img=self.preview.resize((w,h)) if self.preview else Image.new("RGB",(w,h),theme.PANEL2)
        if self.ocr_mode:
            self.draw_ocr_preview(c,img,x,y,w,h)
            return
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
        family=self.font_name.get() or "Be Vietnam Pro"
        cap.update(font=family,font_file=choices.font_token(family,core.bundled_fonts()))
        cap["bg_width"]=cap.setdefault("fixed_width",.55) if self.fixed.get() else None
        cap["bg_pad"]=self.backdrop_pad.get()/100
        cap["outline_1080"]=round(self.stroke.get())
        fs=max(6,round(h*cap["size"]))
        font=core._wrap_face(str(cap.get("font_file") or ""),str(cap.get("font") or "Arial"),fs)
        cw,ch=core.caption_box(cap,SAMPLE,fs,w)
        cx=round(w*cap["x"]);cy=round(h*cap["y"])
        colors=core.palette(cap["look"]);d=ImageDraw.Draw(img)
        if colors[2]:
            d.rounded_rectangle((cx-cw/2,cy-ch/2,cx+cw/2,cy+ch/2),radius=core.box_radius(cw,ch,cap["bg_round"]),fill=colors[2])
        stroke,px=core.caption_outline(cap,h)
        d.text((cx,cy),SAMPLE,font=font,fill=colors[0],stroke_width=max(1,round(px)) if px else 0,stroke_fill=stroke,anchor="mm")
        self.boxes.append(("Phụ đề mới",(x+cx-cw/2,y+cy-ch/2,x+cx+cw/2,y+cy+ch/2)))
        self.photo=ImageTk.PhotoImage(img,master=c);c.create_image(x,y,image=self.photo,anchor="nw")
        if self.preview is None and w>200 and h>105:
            c.create_text(W/2,H/2-12,text="Chưa có video",fill=theme.TEXT,font=theme.FONTB)
            c.create_text(W/2,H/2+13,text="Bấm Thêm video để xem trước bản dựng.",fill=theme.MUTED,font=theme.FONTS)
        gx,gy=self.guides
        if gx:
            c.create_line(x+w/2,y,x+w/2,y+h,fill=theme.GUIDE,tags=("center-guide",))
        if gy:
            c.create_line(x,y+h/2,x+w,y+h/2,fill=theme.GUIDE,tags=("center-guide",))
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
        if self.ocr_mode:
            self.ocr_origin=(e.x,e.y)
            return
        for key,(a,b,c,d) in sorted(self.boxes,key=lambda z:z[0]==self.selected.get(),reverse=True):
            if key.startswith("Vùng che ") and not self.mask_on.get():continue
            if not(a-8<=e.x<=c+8 and b-8<=e.y<=d+8):continue
            if key.startswith("Vùng che "):self.canvas.focus_set()
            self.selected.set(key);self.select_layer()
            obj=self.current()
            grip= ""
            if key!="Phụ đề mới" or self.fixed.get():
                # Keep a draggable interior even for a very thin mask or a tiny logo.
                tx=min(8,(c-a)/3);ty=min(8,(d-b)/3)
                if abs(e.y-(b+d)/2)<=12:
                    grip="east" if abs(e.x-c)<=tx else ("west" if abs(e.x-a)<=tx else "")
                if not grip and key.startswith("Vùng") and abs(e.x-(a+c)/2)<=12:
                    grip="south" if abs(e.y-d)<=ty else ("north" if abs(e.y-b)<=ty else "")
            self.drag=(e.x,e.y,dict(obj),grip)
            return

    def move(self,e):
        if self.ocr_mode:
            if self.ocr_origin:
                self.ocr_draft=choices.ocr_drag_region(self.geom,self.ocr_origin,(e.x,e.y))
                self.paint()
            return
        if not self.drag:return
        sx,sy,old,grip=self.drag
        _,_,w,h=self.geom; dx=(e.x-sx)/w;dy=(e.y-sy)/h
        obj=self.current();which=self.selected.get()
        if grip in ("east","west"):
            side=1 if grip=="east" else -1
            if which=="Phụ đề mới":
                self.set_backdrop_width(100*core.clamp(old.get("fixed_width",.55)+2*dx*side,.06,1))
                self.backdrop_w.set(100*obj["fixed_width"])
            elif which=="Logo kênh":
                self.logo_w.set(core.clamp(old["w"]+2*dx*side,.02,1)*100)
            else:obj["w"]=core.clamp(old["w"]+2*dx*side,.02,1)
        elif grip in ("south","north"):
            obj["h"]=core.clamp(old["h"]+2*dy*(1 if grip=="south" else -1),.02,1)
        else:
            nx=core.clamp(old["x"]+dx,.01,.99)
            ny=core.clamp(old["y"]+dy,.01,.99)
            obj["x"],obj["y"],self.guides=centre_snap(nx,ny,w,h)
        self.paint()

    def release(self,e=None):
        if self.ocr_mode:
            if self.ocr_origin and e is not None:
                area=choices.ocr_drag_region(self.geom,self.ocr_origin,(e.x,e.y))
                if area is not None:
                    self.ocr_region=area
                    self.ocr_note.set("Đã khoanh vùng")
            self.ocr_origin=self.ocr_draft=None
            self.paint()
            return
        self.drag=None
        if any(self.guides):
            self.guides=(False,False)
            self.paint()

    def refresh_prompts(self, wanted=None):
        from subvoice import store
        rows=store.load_prompts()
        names=[row["name"] for row in rows]
        name=wanted if wanted is not None else (self.prompt_name.get() or store.load_config().get("prompt") or names[0])
        self.prompt_picker.configure(values=names)
        self.prompt_name.set(name)

    def refresh_translators(self, profile=None):
        from subvoice import apis, sites, store
        cfg=store.load_config()
        self._translator_map={
            **{"Web · "+sites.get(k,cfg.get("custom_url",""))["name"]:("web",k) for k in sites.ORDER},
            **{"API · "+p["name"]:("api",p["key"]) for p in apis.PROFILES},
        }
        self.translator_picker.configure(values=list(self._translator_map))
        old=self.translate_source.get()
        if profile is not None or old not in self._translator_map:
            d=profile or cfg; mode=d.get("mode","web")
            wanted=(mode,d.get("api_kind") if mode=="api" else d.get("site"))
            selected=next((name for name,tag in self._translator_map.items() if tag==wanted),next(iter(self._translator_map)))
            self.translate_source.set(selected)
            self.ai_model.set(str(d.get("model","")))
        self.refresh_models(reset=not self.ai_model.get())

    def translator_choice(self):
        try:return self._translator_map[self.translate_source.get()]
        except (KeyError,AttributeError):return (None,None)

    def refresh_models(self,reset=False):
        from subvoice import store
        mode,key=self._translator_map[self.translate_source.get()]
        default, models=choices.model_options(store.load_config(),mode,key)
        self.model_picker.configure(values=models)
        if reset:self.ai_model.set(default)

    def refresh_voices(self, prior=None):
        self._voice_map={name:v.voice_type for name,v in getattr(self.app,"_voice_by_label",{}).items()}
        saved=prior if prior and prior.get("voice") else self.settings
        if saved and saved.get("voice") and saved["voice"] not in self._voice_map.values():
            self._voice_map.setdefault(saved.get("voice_label") or saved["voice"],saved["voice"])
        want=self.voice_sex.get() if getattr(self,"voice_sex",None) else ""
        self.voice_picker.configure(values=speakers.voices_of_sex(self._voice_map,getattr(self.app,"_voice_sex",{}),want))

    def hear_voice(self):
        """Chon giong la nghe thu ngay, dung cung cach phat nhu tab Long tieng (cau mau co dinh, file thu tu xoa)."""
        code=self._voice_map.get(self.voice_name.get())
        if not code:
            self.status.set("Chọn giọng đọc rồi bấm Nghe thử.");return
        try:self.app.pick_preview(code,say=lambda text,*_:self.status.set(text))
        except Exception as e:self.error(e)

    def add_clone(self):
        try:
            name=self.app.add_clone_voice()
            if not name:return
            self.app.voices_changed()
            self.refresh_voices()
            label="★ "+name
            self._voice_map[label]=speakers.spec_of_clone(name)
            self.voice_picker.configure(values=speakers.voices_of_sex(self._voice_map,getattr(self.app,"_voice_sex",{}),self.voice_sex.get()))
            self.voice_name.set(label)
        except Exception as e:self.error(e)

    def local_voice_reader(self):
        import vieneu_voices
        return vieneu_voices.DubReader(self.app.clone_voices())

    def check_local_voice(self, p):
        # Bao loi ngay luc bam chay, dung de lay sub + dich xong moi phat hien may chua cai VieNeu.
        names=[speakers.clone_name(v) for v in [p.get("voice"),*(p.get("voices") or {}).values()] if speakers.is_clone(v)]
        if names:
            why=self.local_voice_reader().check(names)
            if why:raise ValueError(why)

    def apply_voice_settings(self, opts):
        self.refresh_voices(opts)
        name=opts.get("voice_label") or opts.get("voice","")
        code=opts.get("voice")
        if self._voice_map.get(name)!=code:              # preset cu luu nhan kem ma giong: doi sang nhan dang hien
            name=next((lab for lab,c in self._voice_map.items() if c==code),name)
        self.voice_name.set(name)
        self.voice_rate.set(f'{float(opts.get("voice_rate",1)):.2f}')
        self.voice_filter.set(opts.get("edit_voice_fx") or opts.get("filter") or "Không")
        self.voice_pitch.set(bool(opts.get("pitch",False)))
        cs=opts.get("caption_style") or {}
        if cs.get("font"):self.font_name.set(cs["font"])

    def read_manual(self):
        try:
            self.settings=self.manual_options()
            self.saved_recipe=None
            self.apply_voice_settings(self.settings)
            self.refresh_translators(profile=self.translation()[0])
            self.refresh_prompts(wanted=self.translation()[0].get("prompt"))
        except Exception as e:return self.error(e)
        self.status.set("Đã lấy cài đặt từ Lồng tiếng và Dịch. Có thể chỉnh trực tiếp tại đây.")

    def manual_options(self):
        a=self.app
        settings=a.common()
        voice,other=a.duo_plan() if a.duo_on() else (settings["voice"],{})
        if not voice:
            raise ValueError("Chọn giọng trong tab Lồng tiếng CapCut trước.")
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

    def show_export(self):
        self.panel_scroll.cv.yview_moveto(1.)

    def apply_export_options(self,saved=None):
        vals={**core.EXPORT_DEFAULTS,**edit_export_ui.load_settings(),**(saved or {})}
        allowed={"res":core.RES_SHORT,"quality":core.QUALITY,"fps":tuple(map(str,core.FPS_CHOICES)),
                 "codec":core.CODECS,"encoder":core.ENCODERS,"jobs":core.JOBS_CHOICES}
        for k,v in self.export_vars.items():
            value=str(vals[k])
            if k in allowed and value not in allowed[k]:
                value=core.JOBS_AUTO if k=="jobs" else str(core.EXPORT_DEFAULTS[k])
            v.set(value)

    def export_options(self):
        opts={k:v.get() for k,v in self.export_vars.items()}
        opts["fps"]=int(opts["fps"])
        opts["jobs"]=int(opts["jobs"]) if opts["jobs"] in core.JOBS_CHOICES[1:] and opts["encoder"]!=core.ENCODERS[1] else 0
        if opts["quality"]!=core.QUALITY[-1]:
            opts["custom_mbps"]=core.EXPORT_DEFAULTS["custom_mbps"]
        else:
            try:mbps=float(opts["custom_mbps"].strip().replace(",","."))
            except ValueError:mbps=0
            if not .5<=mbps<=200:
                raise ValueError("Nhập bitrate tùy chỉnh từ 0,5 đến 200 Mbps.")
            opts["custom_mbps"]=mbps
        return opts

    def recipe(self, for_run=False):
        imported = for_run and self.srt_mode.get() != SRT_MODES[0]
        translated = imported and self.srt_mode.get() == SRT_MODES[2]
        cfg,_=self.translation()
        label=self.voice_name.get()
        code=self._voice_map.get(label)
        if not code:
            raise ValueError("Chọn giọng đọc ở nhóm Giọng đọc trước.")
        if self.settings is not None:
            settings=copy.deepcopy(self.settings)
        else:
            try:settings=self.manual_options()
            except ValueError:
                settings=dict(voices={}, voice_gain=1.,source_gain=1., trim=True, min_speed=.1,late=0.,caption_style={})
        if settings.get("voice")!=code:
            settings["voices"]={}
        effect=self.voice_filter.get()
        if effect not in core.VOICE_CHOICES:
            raise ValueError("Chọn bộ lọc giọng trong danh sách.")
        rate=float(self.voice_rate.get().strip().replace(",","."))
        if not .5<=rate<=2.5:raise ValueError("Tốc độ giọng từ 0,50× đến 2,50×.")
        settings.update(voice=code,voice_label=label,voice_rate=rate,pitch=self.voice_pitch.get(),
                        filter=effect if effect=="Ngọt ngào" else "",edit_voice_fx=effect if effect in ("Ấm áp","Rõ lời") else "")
        method=METHODS[self.method.get()]
        if not self.output.get().strip():
            raise ValueError("Chọn thư mục xuất video.")
        folder=Path(self.output.get()).expanduser()
        o=cfg.get("extract",{})
        a=cfg.get("asrbili" if method=="bilibili" else "asr",{})
        speed=1.0 if imported and self.srt_video_retimed.get() else choices.display_speed(self.speed.get(),core.SPEED_MAX)
        ocr=dict(region=o.get("region") or (.1,.75,.9,.97),fps=o.get("fps",10),
            coverage=bool(o.get("cov")),rescan=bool(o.get("cov")),only_cjk=bool(o.get("only_cjk")),
            outline=not o.get("nooutline",False),thorough=bool(o.get("thorough")),hw=bool(o.get("hw")))
        self.paint()
        layout=copy.deepcopy(self.layout)
        layout["mask_on"]=bool(self.mask_on.get())
        caption=layout["caption"]
        family=self.font_name.get().strip() or "Be Vietnam Pro"
        caption["font"]=family
        caption["font_file"]=choices.font_token(family,core.bundled_fonts())
        export=self.export_options()
        if self.saved_recipe:
            ocr=copy.deepcopy(self.saved_recipe.get("ocr_opts",ocr))
        if self.ocr_region is not None:ocr["region"]=self.ocr_region
        if translated:
            settings["translation_profile"]={}
        else:
            mode,key=self._translator_map[self.translate_source.get()]
            name=self.prompt_name.get()
            self.prompt_text(name)
            settings["translation_profile"]=choices.profile_from_choices(cfg,mode,key,self.ai_model.get(),name)
        selected_workers=self.bili_workers.get()
        workers=int(selected_workers) if selected_workers in ("1","2","3") else 2
        extract_opts=dict(server=method,language=a.get("language","auto"),clean=bool(a.get("clean")),
                          fallback=False,gap_check=bool(a.get("gap")),gap_retry=False,deep=False,deep_long=False)
        if method=="bilibili":
            extract_opts["workers"]=workers
        return dict(settings,method=method,bili_workers=workers,video_rate=speed,output=str(folder),fill=bool(self.fill.get()) and method!="ocr",
            review=bool(self.review.get()),auto_cleanup=bool(self.auto_cleanup.get()),layout=layout,ocr_opts=ocr,
            extract_opts=ocr if method=="ocr" else extract_opts,export=export)

    def save_preset(self):
        # A running Workflow owns a separate snapshot; save only the next run's preset.
        self.preset_status.set("")
        try:
            name=self.name.get().strip()
            self.store.save(name,self.recipe())
        except Exception as e:
            self.preset_status.set("Chưa lưu")
            return self.error(e)
        self.name.set(name)
        self.presets["values"]=list(self.store.data["items"])
        self.preset_status.set("Đã lưu")

    def load_preset(self):
        p=self.store.get(self.name.get())
        if not p:return
        self.store.use(self.name.get())
        self.saved_recipe=p
        loaded=copy.deepcopy(p["layout"])                             # ban nguyen cua preset: paint() ghi de self.layout theo cac o giao dien nen khong doc lai tu self.layout
        self._loading=True
        try:
            area=(p.get("ocr_opts") or {}).get("region")
            self.ocr_region=tuple(area) if area is not None else None
            self.ocr_note.set("Vùng theo preset" if area is not None else "Vùng OCR mặc định")
            self.settings={k:p[k] for k in ("voice","voices","voice_label","voice_rate","voice_gain","source_gain",
                                          "trim","pitch","filter","edit_voice_fx","min_speed","late","caption_style") if k in p}
            self.apply_voice_settings(self.settings)
            self.layout=loaded
            cap=loaded["caption"]
            saved_stroke=cap.get("outline_1080")
            saved_look=cap.get("look",core.ROUND_WHITE_LOOK)
            profile=p.get("translation_profile") or self.translation()[0]
            self.refresh_translators(profile)
            self.refresh_prompts(profile.get("prompt"))
            self.apply_export_options(p.get("export"))
            if cap.get("font"):self.font_name.set(cap["font"])
            self.method.set(next((k for k,v in METHODS.items() if v==p["method"]),next(iter(METHODS))))
            workers=str(p.get("bili_workers",2))
            self.bili_workers.set(workers if workers in ("1","2","3") else "2")
            self.output.set(p["output"]); self.speed.set(str(p["video_rate"]))
            self.fill.set(p["fill"]);self.review.set(p["review"]);self.mask_on.set(loaded.get("mask_on",False))
            self.auto_cleanup.set(bool(p.get("auto_cleanup",False)))
            self.caption_px.set(round(1080*float(cap["size"])))
            self.backdrop_w.set(100*float(cap.get("bg_width") or cap.get("fixed_width") or .55))
            self.backdrop_pad.set(100*float(cap.get("bg_pad") or 0))
            self.fixed.set(cap.get("bg_width") is not None);self.rounding.set(cap.get("bg_round",55))
            if loaded["logo"]:self.logo_w.set(loaded["logo"]["w"]*100)
            self.selected.set("Phụ đề mới");self.caption.set(saved_look)
            if saved_stroke is not None:self.stroke.set(core.clamp(saved_stroke,0,16))
        finally:
            self._loading=False
        self.sync_layers();self.paint()

    def prompt_text(self,name):
        from subvoice import store
        row=next((p for p in store.load_prompts() if p["name"]==name),None)
        if row is None:raise ValueError("Prompt trong preset không còn. Chọn prompt khác ở nhóm Dịch phụ đề.")
        return row["text"]

    def privacy(self,recipe, imported=False, translated=False):
        method = recipe["method"]
        profile = recipe.get("translation_profile",{})
        keys = ("mode","api_kind","site","access","custom_url")
        providers = (["srt-translated"] if translated else
                     (["srt-import"] if imported else [method])+[profile.get(k) for k in keys])
        path=self.root/"allowed-services.json"
        try: existing=json.loads(path.read_text(encoding="utf-8")).get("profiles",[])
        except (OSError,ValueError): existing=[]
        if providers in existing:return True
        upload = ("Âm thanh gửi đến "+method.title()+" để nhận dạng. " if method!="ocr" else "OCR đọc chữ trên máy này. ")
        service=profile.get("api_kind") if profile.get("mode")=="api" else profile.get("site")
        use = "" if imported else upload
        if not translated:
            use += "Chữ phụ đề sẽ gửi đến "+str(service or "dịch vụ Dịch đang chọn")+". "
        use += "Chữ đã dịch gửi đến dịch vụ giọng CapCut. "
        agree=messagebox.askokcancel("Xác nhận lần đầu",use+
            "Chỉ bấm OK nếu anh đồng ý dùng các dịch vụ này mỗi lần bấm Tạo video. Không dùng cho video có dữ liệu riêng tư.",parent=self)
        if agree:atomic_json(path,{"profiles":existing+[providers]})
        return agree

    def start(self):
        if self.busy:return
        try:
            if not self.source:raise ValueError("Anh cần thêm video trước.")
            imported=self.srt_mode.get()!=SRT_MODES[0]
            translated=self.srt_mode.get()==SRT_MODES[2]
            if imported and not self.srt_path:raise ValueError("Chọn tệp SRT khớp với video.")
            p=self.recipe(for_run=True)
            p["prompt_text"]="" if translated else self.prompt_text(p["translation_profile"]["prompt"])
            self.check_local_voice(p)
            if not self.privacy(p,imported,translated):return
            Path(p["output"]).mkdir(parents=True,exist_ok=True)
            ff=self.ff()
            self.job=Workflow.create(self.root/"jobs",self.source,p,
                                     subtitle=self.srt_path if imported else None,translated=translated)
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
        p=self.job.state["preset"]
        if not self.job.state.get("input_srt") and p["method"]=="bilibili" and not self.app.lic_ok("asrbili"):
            raise ValueError("Cần quyền dùng tab Lấy sub Bilibili.")
        self.check_local_voice(p)
        profile=p.get("translation_profile",{})
        live=choices.follow_model_box(profile,*self.translator_choice(),self.ai_model.get())
        if live is not profile:                                       # Tiep tuc viec do: o Model dang hien thang model cu luu cung trong job (model cu co the khong con tren trang)
            profile=p["translation_profile"]=live
            self.job.save()
        cfg=choices.apply_translation_profile(cfg,profile)
        cfg["autoplay_model"]=profile.get("model","")
        if "prompt_text" in p:prompt=p["prompt_text"]
        elif profile.get("prompt"):prompt=self.prompt_text(profile["prompt"])
        s=Stages(ff,cfg,prompt,lambda msg:self.q.put(("log",msg)),measure=lambda pct,msg:self.q.put(("measure",(pct,msg))),local_reader=self.local_voice_reader,live=self.live_push)
        j=self.job
        # Resume/approve can point to a saved source even when no video is selected.
        self.select_source(j.state["source"][0])
        self._steps=list(j.stages())
        self.cancel=threading.Event(); cancel=self.cancel
        self.start_live(ff,j.state["source"][0])
        self.busy=True;self.go.configure(state="disabled");self.review_page=None
        self.status.set("Đang chạy…")
        def run():
            try:
                r=j.run(s.adapters(),cancel,lambda step:self.q.put(("stage",step)))
                if r[0]=="done" and p.get("auto_cleanup") is True and not cancel.is_set():
                    try:
                        summary=cleanup_completed(self.root,j)
                    except Exception as exc:
                        self.q.put(("done",r))
                        self.q.put(("cleanup_failed",str(exc)))
                    else:
                        self.q.put(("done",r))
                        self.q.put(("cleanup_done",summary))
                else:self.q.put(("done",r))
            except Exception as exc:
                self.q.put(("done",("stopped","") if cancel.is_set() else ("error",str(exc))))
        threading.Thread(target=run,daemon=True).start()

    def resume(self):
        if self.busy:return
        try:
            if self.job is None:
                last=self.read_last_job()
                folder=self.root/"jobs"/Path(last["folder"]).name
                if last.get("exported") and not folder.is_dir():
                    self.output.set(str(Path(last["exported"]).parent))
                    self.status.set("Đã xuất: "+last["exported"]);return
                self.job=Workflow.load(folder)
            self.output.set(self.job.state["preset"]["output"])
            if "render" in self.job.state["steps"]:
                self.status.set("Đã xuất: "+self.job.state["steps"]["render"][0]);return
            ff=self.ff()
            self.select_source(self.job.state["source"][0])
            checked=self.job.restored_candidate()
            if checked is not None:
                import local_align
                local_align.probe(checked[0])
                if not messagebox.askyesno("Nối lại video nguồn",
                        "Tên, đường dẫn và dung lượng giống file cũ; chỉ khác ngày sửa. "
                        "Nếu anh xác nhận đây là đúng video, dùng lại tiến độ cũ. "
                        "Không chọn nếu đã đổi tốc độ hoặc cắt ghép video. Tiếp tục?",parent=self):
                    return
                self.job.accept_restored_source(checked)
            self.begin(ff)
        except FileNotFoundError as e:
            if self.job and self.job.state.get("source"):
                self.error("Không tìm thấy video nguồn của project. Khôi phục file trước khi bấm Tiếp tục.\n"+str(e))
            else:
                self.error("Chưa có việc đang dở để tiếp tục.")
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

    def show_progress(self, pct=None):
        if self._stage is None:return
        if pct is not None:
            self._progress=max(self._progress,min(100,max(0,float(pct))))
        i=self._steps.index(self._stage)
        self.stage_label.set(f"{i+1}/{len(self._steps)} · {LABELS[self._stage]}")
        self.progress_label.set(f"{round(self._progress)}% bước này" if self._progress else "Đang xử lý")
        self.progressbar["value"]=100*(i+self._progress/100)/len(self._steps)

    def poll(self):
        for _ in range(45):
            try:k,v=self.q.get_nowait()
            except queue.Empty:break
            if k=="frame":
                if v[0]==self.preview_id:self.preview=v[1];self.paint()
            elif k=="live":
                if self.live_view and v[0]==self.live_id:
                    self.live_frame=v[1];self.paint()
            elif k=="stage":
                self._stage,self._progress=v,0
                self.show_progress()
                self.status.set(LABELS[v]+"…")
            elif k=="measure":
                self.show_progress(v[0])
                self.status.set(v[1][:350])
            elif k=="log":self.status.set(v[:350])
            elif k=="cleanup_done":
                self.busy=False;self.go.configure(state="normal")
                self.job=None;self.review_page=None
                self.status.set("Đã dọn project. MP4: "+v["exported"])
            elif k=="cleanup_failed":
                self.busy=False;self.go.configure(state="normal")
                self.status.set("MP4 đã xuất. Chưa dọn project: "+v)
            elif k=="done":
                if getattr(self,"live_view",None):self.stop_live()
                self.busy=False;self.go.configure(state="normal")
                mode,info=v
                self._stage=None
                if mode=="review":
                    self.stage_label.set("Chờ xem trước")
                    self.progress_label.set("Sẵn sàng xuất")
                    self.status.set("Đã căn vào Edit. Bấm Mở Edit xem trước hoặc Xuất bản đang xem.")
                elif mode=="done":
                    self.stage_label.set("Đã xuất MP4")
                    self.progress_label.set("100%")
                    self.status.set("Đã xuất: "+info)
                    self.progressbar["value"]=100
                    ExportNotice.show(self.winfo_toplevel(),info,self.open_local_path,self.error)
                elif mode=="stopped":
                    self.stage_label.set("Đã dừng")
                    self.progress_label.set("Có thể tiếp tục")
                    self.status.set("Đã dừng. Bấm Tiếp tục để chạy từ bước còn dở.")
                else:
                    self.stage_label.set("Chưa hoàn tất")
                    self.progress_label.set("")
                    self.status.set("Đã dừng: "+info);self.error(info)
                self.progressbar.stop()
        self.after(150,self.poll)

    def error(self,e):
        try:host=self.winfo_toplevel()                    # the tab may be hidden (the export notice shows on every tab): a hidden parent can leave the dialog behind the window
        except tk.TclError:host=self
        messagebox.showerror("Tạo video tự động",str(e)[:1800],parent=host)

    def is_busy(self):
        return self.busy

    def stop(self):
        if self.busy:self.cancel.set()

    def can_close(self):
        return not self.busy or messagebox.askyesno("Đang tạo video","Dừng bước hiện tại? Các bước xong vẫn được lưu.",parent=self)

    def shutdown(self):
        self.stop()
        if not self.busy:self.source_lock.close()
